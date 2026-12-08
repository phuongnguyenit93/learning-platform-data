# Saga as a Sequence of Local Transactions and Compensating Actions

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Distributed Transactions

## 1. Problem: a business process executed across multiple services

In a microservices architecture, each service typically has its own database, transactions, and business rules. Yet an order placement journey requires coordinating multiple services:

1. **Ordering** creates an order in the `PENDING` state.
2. **Inventory** reserves the required quantity of items.
3. **Payment** authorizes or captures payment.
4. **Ordering** confirms the order.
5. **Shipping** creates a delivery request once conditions are met.

If all changes lived in a single database, one ACID transaction could apply multiple updates and commit or roll back atomically. Once Inventory commits a reservation in its own database, however, a `ROLLBACK` in Ordering cannot automatically undo that reservation. If Payment declines after stock is reserved, the system can get stuck with stock still held and the order unconfirmed.

**Saga** is a pattern for managing a long-running business process as a **sequence of local transactions** across different services. Each step commits independently. When a step cannot complete, the system executes **compensating actions** or an exception-handling flow to bring participants to a valid business outcome.

Foundational point: **Saga does not create an ACID rollback across multiple databases**. It exposes intermediate states, accepts multiple independent commits, and manages the path to a final outcome that can be observed, recovered, and reconciled.

Example:

```text
T1 CreateOrder        -> COMMIT
T2 ReserveInventory   -> COMMIT
T3 AuthorizePayment   -> DECLINED
   |
   v
C2 ReleaseReservation -> COMMIT
C1 MarkOrderRejected  -> COMMIT
   |
   v
REJECTED
```

In this model, compensation may not mean "restoring every bit to its previous state," but rather executing a new business operation with its own audit trail and rules.

## 2. How do local transactions and compensations differ?

### 2.1. Local transaction

A local transaction is a sequence of changes within the scope of one transactional resource, such as Inventory's database. It enforces local invariants such as "do not reserve more stock than is available."

Illustrative SQL example:

```sql
BEGIN;

UPDATE stock
SET available = available - 2,
    reserved = reserved + 2
WHERE sku = 'SKU-17'
  AND available >= 2;

-- Only proceed if the UPDATE affected the expected number of rows.
INSERT INTO reservations (
    reservation_id, order_id, sku, quantity, state
) VALUES (
    'res-8042', 'ord-8042', 'SKU-17', 2, 'ACTIVE'
);

COMMIT;
```

Production code must check affected-row counts, concurrency, unique constraints, and transaction isolation. If stock cannot be reserved, the transaction must be handled consistently per domain rules rather than blindly inserting a record and hoping values stay valid.

Once committed, Inventory owns the truth that the reservation exists. Ordering or a Saga orchestrator can only invoke a **public API/command** to ask Inventory to perform a subsequent operation.

### 2.2. Compensation

Compensation is a business action used to offset or address the impact of an earlier step:

| Committed Step | Applicable Compensation or Remediation | Important Limitation |
| --- | --- | --- |
| ReserveInventory | ReleaseReservation | Only release an ACTIVE reservation; never increment stock repeatedly |
| AuthorizePayment | VoidAuthorization | Only possible to void when state and provider allow |
| CapturePayment | RefundPayment | Refund is not a rollback; may incur fees, delays, reconciliation |
| CreateShipmentDraft | CancelShipmentDraft | May no longer be valid if goods were handed over |
| CreateOrder | MarkOrderCancelled/Rejected | Do not delete transaction history just to "go back to the start" |
| SendNotification | Send a correction if needed | Cannot guarantee recall of an already-sent email |
| AllocateResource | DeallocateResource | Must verify whether the resource is actively in use |

A refund can take several days; a shipping label may already be accepted by the carrier; an email has left the system. **Compensation is not necessarily a perfect inverse function.** It is a new transaction that can be rejected, time out, or require manual approval.

### 2.3. Final outcomes must be domain-defined

Possible states include:

```text
COMPLETED
REJECTED
CANCELLED
COMPENSATED
COMPENSATION_PENDING
NEEDS_MANUAL_REVIEW
```

Do not mark `COMPENSATED` if `RefundService` has only accepted the refund request without confirming final business conditions. Nor should `PENDING` automatically turn into `FAILED` just because the caller stopped waiting.

## 3. Saga lacks global atomicity

Consider the flow:

```text
CreateOrder -> ReserveStock -> AuthorizePayment -> ConfirmOrder
```

After T2, another service can observe Inventory holding the stock while Ordering is still `PENDING`. This reservation data is genuinely committed—not a SQL dirty read. Yet it represents an **intermediate business state**.

The system must answer:

- Should clients see an order in `PENDING`?
- After which step is an "order confirmed" email sent?
- Can Shipping dispatch goods while the order is still `PENDING_PAYMENT`?
- Can a reservation be cancelled when payment does not yet have a definitive result?
- Which local transactions protect stock quantity rules?
- When a post-commit step fails, which states remain valid?

Sagas typically achieve **eventual consistency for the overall process**, rather than guaranteeing every service reflects the final state instantaneously. An application needing strong ACID for a very small invariant might belong in **the same bounded context or database**, rather than splitting too granularly and using a Saga to patch the aftermath.

## 4. Comparing Saga with other options

| Option | Mechanism | When to Consider |
| --- | --- | --- |
| Local ACID | Commit/rollback within one database | Invariants requiring atomic changes under one owner |
| 2PC/XA | Prepare then commit across multiple distributed-transaction-capable resources | Infrastructure supports it; coupling and availability/liveness risks are acceptable |
| Saga | Local commits and compensations | Long-running business transactions across multiple independent owners |
| TCC (Try–Confirm–Cancel) | Reserve/try then confirm or cancel | Participants are designed with resource-hold and expiration APIs |
| Outbox | Persist domain state and message-publish intent in the same local transaction | Shrinks the "committed but event lost" failure window |
| Read projection | Replicate data for fast reads after events | Cross-service queries, not a replacement for state-mutating workflows |

Saga is not automatically better than 2PC in every scenario; it is a different set of trade-offs. TCC relates to Saga but requires participants to support the Try/Confirm/Cancel protocol. Outbox solves part of message reliability, not the full compensation flow.

## 5. Identify business invariants before drawing the Saga

A checkout design might have these invariants:

1. Never ship if the Order has not met `CONFIRMED` conditions.
2. One order's payment intent must never be captured twice.
3. Inventory must never allow negative available quantities.
4. An `ACTIVE` reservation has a clear TTL, owner, and `RELEASE`/`CONSUME`/`EXPIRE` lifecycle.
5. Users can inspect a `PENDING` order rather than resubmitting with a new ID.
6. When funds are captured but delivery becomes impossible, a refund and reconciliation path exists.
7. Payment/Accounting history is preserved when compensation runs.

These invariants dictate step ordering. For instance, reserving stock before authorizing payment avoids charging when items are completely out of stock, while incurring reservation holds if Payment is slow. Capturing before or after creating a shipping draft brings distinct risks.

**Design around business outcomes and side-effect costs, not merely around "which service already has a REST endpoint."**

## 6. State machine for an order Saga

An illustrative state machine:

```text
NEW
 |
 v
ORDER_PENDING
 |
 v
RESERVATION_REQUESTED
 | InventoryReserved
 v
STOCK_RESERVED
 |
 v
PAYMENT_REQUESTED
 | PaymentAuthorized           | PaymentDeclined
 v                             v
CONFIRM_ORDER              RELEASE_RESERVATION
 |                             |
 v                             v
COMPLETED                   MARK_ORDER_REJECTED
                               |
                               v
                            REJECTED
```

Beyond the happy path and declined path, additional states are needed:

```text
PAYMENT_OUTCOME_UNKNOWN
RETRY_SCHEDULED
CANCELLATION_REQUESTED
COMPENSATION_PENDING
COMPENSATION_FAILED
MANUAL_REVIEW
```

The state machine must enforce **guards**:

- Never transition `PAYMENT_REQUESTED` to `CONFIRMED` unless the payment outcome is verified.
- Never transition `REJECTED` to `COMPLETED` due to a late reply.
- If cancellation has been accepted, a late payment reply must route through reconciliation.
- While compensation is running, never repeat the forward side-effect command with a new idempotency key.
- Reprocessing an event must never spawn new steps multiple times.

The Saga state machine and each individual aggregate's state are not identical. A Saga can be `COMPENSATION_PENDING` while Inventory is already `RELEASED` and Payment is still `REFUND_PENDING`.

## 7. Choreography Saga

In **choreography**, services react to each other's integration events:

```text
Ordering
  | OrderPlaced
  v
Inventory
  | InventoryReserved
  v
Payment
  | PaymentAuthorized
  v
Ordering
  | OrderConfirmed
  v
Shipping

PaymentDeclined
  |------> Inventory releases reservation
  '--> Ordering marks order rejected
```

No single coordinator issues commands for every step. The advantage is relative simplicity for short flows with clear events. Each service only needs to know the events it cares about and can deploy its own handling.

Trade-offs:

- Overall logic is spread across multiple codebases.
- One event can trigger multiple listeners and hard-to-observe compensation branches.
- Adding a new step may require modifying multiple consumers' behaviors.
- Late, duplicate, or out-of-order events can easily cause feedback loops.
- There is no obvious single place to answer "what step is this Saga currently on?" without dedicated tracking.
- Bounded contexts can become coupled through command-named events rather than business facts.

Using choreography does not mean the system needs no workflow ownership. You must define who reports the final outcome, who monitors stalled failures, and when a Saga is considered finished.

## 8. Orchestration Saga

In **orchestration**, a process manager tracks the entire flow and sends explicit commands:

```text
                    OrderSagaOrchestrator
                    /       |         \
                   /        |          \
             Ordering    Inventory     Payment
                |           |            |
                +------ step results -----+
```

Example:

```text
START
  -> CreateOrder
  -> ReserveInventory
  -> AuthorizePayment
  -> ConfirmOrder
  -> COMPLETED

If PaymentDeclined:
  -> ReleaseInventory
  -> MarkOrderRejected
  -> REJECTED
```

The orchestrator persists durable state:

```json
{
  "sagaId": "saga-8042",
  "orderId": "ord-8042",
  "state": "AUTHORIZING_PAYMENT",
  "completedSteps": [
    "CREATE_ORDER",
    "RESERVE_INVENTORY"
  ],
  "reservationId": "res-8042",
  "lastTransitionAt": "2026-11-11T09:02:00Z"
}
```

Pros: clear visibility into the state machine and compensations; centralized scheduling, timeouts, retries, and progress reporting. Trade-offs: the orchestrator needs durability, HA, idempotency, and versioning, and should not become a dumping ground duplicating all participants' business logic.

**The orchestrator coordinates; it does not directly `UPDATE` Payment's or Inventory's database.** Participants still own their business invariants and execute their own local transactions.

### 8.1. Choreography or orchestration?

| Criterion | Choreography | Orchestration |
| --- | --- | --- |
| Few steps, few branches | Often concise | May add an unnecessary coordinator |
| Many steps/conditions/timeouts | Hard to trace end-to-end | Easy to implement as a state machine |
| Complex compensation | Scattered across handlers | Centralized flow and state |
| Coupling | Through event semantics | Through command/result contracts |
| Recovery | Needs distributed state/observability | Coordinator holds durable state |
| Adding business branches | May touch multiple consumers | Updates process manager and contracts |
| Failure surface | Spread across consumers and broker | Coordinator must be resilient |

Either can be right. A system might use orchestration for checkout while post-confirmation tasks like analytics or notifications run via choreography after `OrderConfirmed`.

## 9. Compensatable, retryable, and pivot steps

**Compensatable step:** a local transaction with a defined business compensating action, e.g., `ReserveInventory` → `ReleaseReservation`.

**Retryable step:** an operation designed to be safely retried with idempotency without duplicating side effects. A `POST` call is not automatically retryable just because it failed with HTTP 503.

**Pivot step:** a major commitment point or step that cannot be compensated in the usual way. After the pivot, the system must focus on completing retryable steps or invoking special handling workflows.

For example, once a parcel is actually handed to the shipping carrier, `CancelShipmentDraft` is no longer a valid compensation. A recall or return workflow may be needed. Once an email is sent, no technology guarantees that "sending a cancel email command" removes the message from the recipient's inbox.

Try to place hard-to-reverse side effects **after** prerequisite conditions are met, unless the business explicitly accepts the risks, costs, and reconciliation procedures.

## 10. Command and event model for Saga

A **command** asks a service to perform an action; an **event** announces something that happened.

| Command | Possible Emitted Event/Result |
| --- | --- |
| CreateOrder | OrderCreated / OrderCreateRejected |
| ReserveInventory | InventoryReserved / InventoryReservationRejected |
| AuthorizePayment | PaymentAuthorized / PaymentDeclined |
| ConfirmOrder | OrderConfirmed / OrderConfirmationRejected |
| ReleaseReservation | InventoryReservationReleased / ReleaseFailed |
| VoidAuthorization | PaymentAuthorizationVoided / VoidFailed |

Example reserve command:

```json
{
  "messageId": "cmd-8042-reserve-a",
  "messageType": "inventory.reserve",
  "schemaVersion": 1,
  "sagaId": "saga-8042",
  "orderId": "ord-8042",
  "idempotencyKey": "ord-8042:reserve",
  "issuedAt": "2026-11-11T09:00:00Z",
  "data": {
    "items": [
      {"sku": "SKU-17", "quantity": 2}
    ]
  }
}
```

Result:

```json
{
  "eventId": "evt-8042-inventory-reserved",
  "eventType": "inventory.reserved",
  "schemaVersion": 1,
  "sagaId": "saga-8042",
  "causationId": "cmd-8042-reserve-a",
  "orderId": "ord-8042",
  "occurredAt": "2026-11-11T09:00:01Z",
  "data": {
    "reservationId": "res-8042",
    "state": "ACTIVE"
  }
}
```

Field meanings:

- **sagaId:** identifies a workflow instance.
- **messageId/eventId:** identifies a specific publication/message for deduplication.
- **idempotencyKey:** identifies a business intent to prevent duplicate side effects.
- **causationId:** links a result back to the preceding command.
- **schemaVersion:** manages message evolution.
- **business IDs:** enable participants to verify state and reconcile against authoritative sources.

Do not generate a new UUID on each retry as the idempotency key for the same intent. Nor should you stuff entire ORM objects or sensitive data into messages simply for serialization convenience.

## 11. Business failure results vs. unknown outcomes

Do not collapse every failure into a single `FAILED` status.

| Case | Meaning | Handling |
| --- | --- | --- |
| Inventory out of stock | Definitive business rejection | Mark order rejected, compensate prior successful steps if needed |
| Definitive payment decline | Declined | Release inventory, reject order |
| Payment timeout after command sent | Outcome **unknown** | Query/reconcile by key before deciding |
| Brief broker disconnect | Transient error | Bounded retries, durable queue/outbox |
| Schema-invalid message | Contract error / poison message | Quarantine/DLQ, alert; do not retry infinitely |
| Compensation timeout | Compensation outcome may be unclear | Query, retry with same key, preserve pending state |
| Insufficient permission to call service | Security/policy error | Stop, investigate; never bypass authorization |

A timeout only means the caller **did not receive a result in time**; it does not prove the receiver failed to commit.

### 11.1. A payment timeout scenario

```text
Orchestrator                     Payment
     | AuthorizePayment             |
     |----------------------------->|
     |                              | COMMIT AUTHORIZED
     |                              |
     |<---------- reply lost -------X
     |
     | Timeout
     v
AUTHORIZATION_OUTCOME_UNKNOWN
```

If the orchestrator rushes to create another authorization with a new key, it risks creating a duplicate transaction. A safer approach:

1. Persist durable state `UNKNOWN`.
2. Query Payment using the payment reference or idempotency key.
3. If already `AUTHORIZED`, proceed or compensate depending on current Saga state.
4. If definitively `DECLINED`, take the rejection path.
5. If still `UNKNOWN`, retry the query with backoff and a time limit; escalate if SLA is exceeded.

This is critical for payments, shipping, and third-party APIs.

## 12. Transactional outbox: never lose events after a local commit

A common failure window:

```text
1. Inventory commits Reservation ACTIVE.
2. Inventory intends to publish InventoryReserved.
3. Process crashes before publishing.
4. Orchestrator never receives the event.
```

A widely used mechanism is the **transactional outbox**. Within the same local DB transaction, the service applies the business change and writes the message to be published:

```sql
BEGIN;

-- Update stock and create reservation atomically.
UPDATE stock
SET available = available - 2,
    reserved = reserved + 2
WHERE sku = 'SKU-17' AND available >= 2;

INSERT INTO reservations (
  reservation_id, order_id, sku, quantity, state
) VALUES (
  'res-8042', 'ord-8042', 'SKU-17', 2, 'ACTIVE'
);

INSERT INTO outbox_events (
  event_id, event_type, aggregate_id, payload, created_at
) VALUES (
  'evt-8042-inventory-reserved',
  'inventory.reserved',
  'res-8042',
  '{...}',
  CURRENT_TIMESTAMP
);

COMMIT;
```

This SQL only illustrates the pattern and does not show full affected-row checks, constraints, or race handling. After commit, a separate publisher reads the outbox and emits the message via appropriate polling or CDC.

**Outbox does not automatically yield an exactly-once effect.** If the broker receives the event but the publisher crashes before recording it as published, the event can be sent again. Consumers and handlers must be idempotent.

### 12.1. Outbox at the orchestrator

When the state machine transitions from `STOCK_RESERVED` to `PAYMENT_REQUESTED`, the durable state update and the intent to send `AuthorizePayment` must be linked transactionally. Saving state and sending the message outside the transaction can leave the Saga stuck if a crash happens in between.

### 12.2. Inbox/dedup at participants

A participant can store processed-command/business keys in the same transaction that mutates state. When a command is repeated, it returns the confirmed result or an equivalent response per contract.

If a message is acknowledged before commit, a crash can lose the work. If committed and then crashing before ack, the message may be redelivered. Thus idempotency is not an optional "optimization"; it is a fundamental requirement of real-world delivery.

## 13. Idempotency of commands and compensations

A reserve command may arrive twice:

```text
ReserveInventory(orderId=8042, quantity=2, key=K)
ReserveInventory(orderId=8042, quantity=2, key=K)
```

Desired outcome: **one reservation**, not reserving 4 items. The participant can store key `K` with a unique constraint and its result; receiving `K` again looks up the committed state.

Compensations must also tolerate duplicates. Suppose `ReleaseReservation` is sent twice:

```text
ACTIVE -> RELEASED  (first time: restore stock)
RELEASED -> RELEASED (second time: no-op or return ALREADY_RELEASED)
```

Never write a handler that unconditionally adds stock back on every `ReleaseReservation` receipt.

### 13.1. Illustrative SQL for release

```sql
BEGIN;

-- Lock the reservation or use a conditional update guarding state.
SELECT state, sku, quantity
FROM reservations
WHERE reservation_id = 'res-8042'
FOR UPDATE;

-- Only if state=ACTIVE:
UPDATE reservations
SET state = 'RELEASED'
WHERE reservation_id = 'res-8042'
  AND state = 'ACTIVE';

-- Only restore quantity when ACTIVE -> RELEASED succeeds.
UPDATE stock
SET available = available + 2,
    reserved = reserved - 2
WHERE sku = 'SKU-17';

COMMIT;
```

The implementation must condition within the transaction so the `UPDATE stock` statement does not run when the reservation is already `RELEASED` or missing. The SQL here illustrates the idea and should be paired with application logic checking state and affected rows.

### 13.2. Idempotency keys need policies

- What scope is the key tied to (tenant, order, payment)?
- How long is the key retained?
- Does reusing the same key with a different payload return `CONFLICT` or an equivalent error?
- If the operation is `PENDING` and a duplicate request arrives, what status is returned?
- How is the outcome checked once the key expires?
- Can duplicate side effects at external providers be prevented?

Idempotency must be enforced at the owning participant, not just at a gateway. A gateway may replay requests when it misses a response, but it cannot independently know whether Payment committed.

## 14. Saga state and participant state must be persisted durably

An orchestrator should store state and step history sufficient to resume from the exact point on restart:

```sql
CREATE TABLE saga_instances (
    saga_id       VARCHAR(64) PRIMARY KEY,
    business_key  VARCHAR(128) NOT NULL,
    saga_type     VARCHAR(64) NOT NULL,
    state         VARCHAR(64) NOT NULL,
    version       BIGINT NOT NULL,
    updated_at    TIMESTAMP NOT NULL
);

CREATE TABLE saga_steps (
    saga_id       VARCHAR(64) NOT NULL,
    step_name     VARCHAR(64) NOT NULL,
    execution_id  VARCHAR(128) NOT NULL,
    state         VARCHAR(64) NOT NULL,
    attempts      INT NOT NULL,
    last_error    TEXT,
    PRIMARY KEY (saga_id, step_name, execution_id)
);
```

Depending on the flow, add deadlines, next retry times, compensation attempts, business refs, and metadata. Do not store raw tokens, PII, or unnecessary full provider responses in Saga payloads.

### 14.1. Optimistic concurrency for state transitions

If two workers simultaneously receive `PaymentAuthorized`, both might attempt to move the Saga to `CONFIRMING_ORDER`. Use a guarded update/version:

```sql
UPDATE saga_instances
SET state = 'CONFIRMING_ORDER',
    version = version + 1
WHERE saga_id = 'saga-8042'
  AND state = 'AUTHORIZING_PAYMENT'
  AND version = 8;
```

Only the worker updating exactly one row gains the right to emit the next intent. The other worker reloads state and handles it as a duplicate/out-of-order message without sending another `ConfirmOrder` under a new key.

### 14.2. Late events after terminal states

`PaymentAuthorized` may arrive after the user cancels and the Saga marks `CANCELLATION_REQUESTED`. Never automatically transition `CANCELLED` → `COMPLETED`. Cross-check authoritative Payment state and decide whether a void or refund is required.

**A valid event arriving late can still trigger an invalid state transition**, so check state and version rather than relying solely on event type.

## 15. Race conditions, reservation expiration, and cancellation

Consider this timeline:

```text
T0 ReserveInventory succeeds.
T1 AuthorizePayment command sent.
T2 User requests CancelOrder.
T3 Inventory reservation expires.
T4 PaymentAuthorized event arrives.
```

A naive design might confirm the order after T4 even though stock is no longer reserved.

Clear rules are needed:

1. In which states is `CancelOrder` accepted?
2. If in `PAYMENT_PENDING`, transition to `CANCELLATION_REQUESTED` or `CANCELLED` immediately?
3. Once a reservation is `EXPIRED`, can the order be confirmed? Usually re-verification is required.
4. If Payment is `AUTHORIZED`, void or refund based on actual state?
5. If user cancellation and `PaymentAuthorized` arrive concurrently, which guard decides the single transition?
6. Once shipped, does cancellation become a separate return/refund workflow?

A Saga can use a **semantic lock**, placing the order in `PENDING` or `CANCELLATION_REQUESTED` to stop other operations from treating it as confirmed. This is a business-state rule, not a database lock held for minutes across services.

## 16. Compensations can fail and require controlled completion

```text
PaymentDeclined
    |
    v
ReleaseInventory
    |
    +-- Success -> MarkOrderRejected -> REJECTED
    |
    '-- Timeout/Failure
            |
            v
     COMPENSATION_PENDING
            |
            +--> retry with same key
            +--> reconciliation
            '--> manual review if exceeds SLA
```

Logging an error and ignoring the failure is insufficient. Compensation needs:

- Durable state showing the pending step.
- Durable retry scheduler with backoff and jitter.
- A stable idempotency key.
- Quotas/rate limits to avoid overwhelming a degraded participant.
- A mechanism to query authoritative outcomes on timeout.
- Alerts when pending duration exceeds SLA.
- A manual review process with permissions and an audit trail.
- Terminal status only once business conditions are satisfied.

For example, Payment capture occurred but Shipping cannot deliver. The refund may sit in `REFUND_PENDING` for hours or days. The Saga must not report `COMPENSATED` until defined final conditions are met, or it must expose a status reflecting the remaining obligation.

## 17. Compensation must respect dependency ordering

In simple examples, compensations are shown in reverse order:

```text
T1 -> T2 -> T3
          T3 fails
     C2 -> C1
```

However, not every workflow should mechanically reverse a list.

For example:

```text
T1 ReserveInventory
T2 AuthorizePayment
T3 CreateShipmentDraft
```

If T3 fails, `VoidAuthorization` and `ReleaseInventory` may be independent. If a shipment has already started transit, cancelling the shipment may require carrier confirmation before deciding on a refund or releasing certain resources. Steps can run in parallel when **business invariants** allow, but dependencies must preserve ordering.

Do not fire off all compensations in bulk just to optimize latency and hope eventual consistency sorts it out.

## 18. Evolving Sagas while multiple versions are running

During rolling deployments, an orchestrator v2 may encounter Sagas created by code v1. Historical events may also be replayed. Manage:

- Versioning of the Saga definition/state machine.
- Schema versions of command/result events.
- Whether participants support both v1 and v2 commands during transition.
- Whether an in-flight Saga running v1 should be migrated to v2.
- Whether fields required by new steps exist in older Saga instances.
- Whether rolling back the orchestrator is safe after emitting new-version commands.

One approach is to **pin a Saga instance to its definition version** until completion, or apply tested state migrations. Never automatically run in-flight Sagas through a new state machine if business meanings and compensations have changed.

When removing fields or changing enum meanings, inspect all participants and unprocessed outbox messages. A schema registry can catch structural errors, not understand whether `PaymentAuthorized` is already used to trigger shipping.

## 19. Sagas running independent steps in parallel

Not every Saga is linear. When business rules permit:

```text
                 +--> ReserveInventory --+
CreateOrder -----|                      +--> ConfirmOrder
                 +--> ValidateVoucher --+
```

If `ValidateVoucher` fails while `ReserveInventory` already committed, `ReleaseInventory` is needed. If `ReserveInventory` times out, the outcome may be `UNKNOWN` and must be queried before deciding on compensation. If the two replies arrive in reverse order, the orchestrator must store **per-step results** and transition only when all required conditions are met.

Never let a duplicate reply count as two successful steps. Simply counting "received 2 messages" is wrong if both are the same event.

A parallel Saga may need to explicitly track a compensation dependency graph and the state of each branch. That is why durable per-step tracking is essential.

## 20. Pseudocode of a Saga orchestrator

```text
startOrderSaga(request):
    validateRequestAndAuthorization(request)
    saga = createDurableSaga(request.idempotencyKey)
    saveOutboxCommand(CreateOrder(saga.id, request))
    return PendingResponse(saga.id)

onStepResult(message):
    if messageAlreadyProcessed(message.id):
        acknowledgeAndReturn()

    saga = loadAndLockSaga(message.sagaId)

    if message == OrderCreated and saga.state == WAITING_ORDER:
        persistTransition(saga, RESERVING_INVENTORY)
        appendOutbox(ReserveInventory(saga.id, orderId))

    else if message == InventoryReserved and
            saga.state == RESERVING_INVENTORY:
        saveReservationId(message.reservationId)
        persistTransition(saga, AUTHORIZING_PAYMENT)
        appendOutbox(AuthorizePayment(saga.id, paymentIntent))

    else if message == PaymentAuthorized and
            saga.state == AUTHORIZING_PAYMENT:
        savePaymentId(message.paymentId)
        persistTransition(saga, CONFIRMING_ORDER)
        appendOutbox(ConfirmOrder(saga.id, orderId))

    else if message == PaymentDeclined and
            saga.state == AUTHORIZING_PAYMENT:
        persistTransition(saga, RELEASING_INVENTORY)
        appendOutbox(ReleaseInventory(saga.id, reservationId))

    else if message == InventoryReleased and
            saga.state == RELEASING_INVENTORY:
        persistTransition(saga, MARKING_REJECTED)
        appendOutbox(MarkOrderRejected(saga.id, orderId))

    else:
        classifyDuplicateStaleOrUnexpected(message, saga)

    recordProcessedMessage(message.id)
    commitLocalTransaction()
    acknowledgeBrokerMessage()
```

This is **pseudocode**, not copy-paste production code. Persisting transitions, inbox/dedup, and outbox commands must run inside an appropriate transaction with version/guard protection against concurrency. Acknowledging messages too early can lose work; acknowledging after commit can cause redelivery, so idempotency remains required.

A complete implementation also requires timeout watchers, `UNKNOWN` state handling, compensation retries, compensation history, cancellation branches, and reconciliation paths.

## 21. Java/Spring example: local transaction and outbox

Below is a simulation of a stock-reservation handler. Repositories and DTOs are hypothetical interfaces; concurrency checks, unique constraints, and transaction behavior must be added for production use.

```java
@Service
public final class InventoryHandler {
    private final StockRepository stocks;
    private final ReservationRepository reservations;
    private final OutboxRepository outbox;

    public InventoryHandler(
            StockRepository stocks,
            ReservationRepository reservations,
            OutboxRepository outbox) {
        this.stocks = stocks;
        this.reservations = reservations;
        this.outbox = outbox;
    }

    @Transactional
    public ReservationResult reserve(ReserveInventory command) {
        var previous = reservations.findByBusinessKey(
            command.idempotencyKey());

        if (previous.isPresent()) {
            return ReservationResult.from(previous.get());
        }

        boolean success = stocks.tryReserveAtomically(
            command.sku(), command.quantity());

        if (!success) {
            outbox.save(InventoryRejectedEvent.from(command));
            return ReservationResult.rejected("OUT_OF_STOCK");
        }

        var reservation = Reservation.active(
            command.reservationId(), command.orderId(),
            command.sku(), command.quantity(),
            command.idempotencyKey());

        reservations.save(reservation);
        outbox.save(InventoryReservedEvent.from(reservation, command));

        return ReservationResult.reserved(reservation.id());
    }
}
```

Issues to address in real code:

- Two threads could simultaneously observe the key missing. Enforce a unique constraint and handle insert conflicts.
- Stock updates must prevent negative balances under contention.
- Outbox must share the same database/transaction as the reservation.
- When a business key exists with a different payload, return a meaningful conflict error.
- If returning a rejection, decide whether the result is persisted for retries under the same key.
- Handlers invoked via broker/HTTP must preserve idempotency across all attempts.

### 21.1. Compensation handler

```java
@Transactional
public ReleaseResult release(ReleaseInventory command) {
    var reservation = reservations
        .findByIdForUpdate(command.reservationId())
        .orElse(null);

    if (reservation == null) {
        return ReleaseResult.notFoundOrAlreadyGone();
    }

    if (reservation.state() == ReservationState.RELEASED) {
        return ReleaseResult.alreadyReleased();
    }

    if (reservation.state() != ReservationState.ACTIVE) {
        return ReleaseResult.conflict(reservation.state());
    }

    reservation.release();
    stocks.restoreReservation(
        reservation.sku(), reservation.quantity());
    outbox.save(InventoryReservationReleasedEvent.from(
        command, reservation));

    return ReleaseResult.released();
}
```

Increment stock only when transitioning `ACTIVE` → `RELEASED` within the same transaction. For `CONSUMED` or `EXPIRED` states, compensation may need a different branch. Do not automatically treat `NOT_FOUND` as "released successfully" if the domain must verify prior existence.

## 22. API and UX while a Saga is running

An order request can be durably recorded and return:

```http
HTTP/1.1 202 Accepted
Location: /order-operations/saga-8042
Content-Type: application/json
```

```json
{
  "operationId": "saga-8042",
  "orderId": "ord-8042",
  "status": "PENDING"
}
```

`202` means **accepted per contract**, not that payment was captured or the order confirmed. The client can query:

```text
GET /order-operations/saga-8042
```

to check `PENDING`, `COMPLETED`, `CANCELLED`, `COMPENSATION_PENDING`, or other published statuses. In some use cases, an API may return synchronously if all steps finish within the deadline, but when the caller times out there must be a way to identify the same operation instead of spawning a new Saga every time.

When a step is `UNKNOWN`, the UI must not display "payment failed" or "succeeded" by guessing. It can show "verifying result" and guide the user through status checking.

Every endpoint reading Saga state must enforce tenant/user authorization; knowing a saga ID does not grant permission to read payment details or personal information.

## 23. A Saga does not need a single long-lived HTTP connection

A Saga can run for minutes, hours, or longer; client HTTP requests must not be held open for that duration.

Implementation approach:

- The API records the intent using a local transaction.
- Workers/coordinators read the outbox/queue and initiate steps.
- The process manager persists Saga state after each transition.
- Clients poll a status endpoint, receive webhooks, or get push updates.
- An HTTP timeout only bounds response waiting time, without terminating the durable workflow.
- Every business action still requires idempotency.

In a long-running Saga, holding a database transaction open across network calls is dangerous: long locks, pool exhaustion, deadlocks, and unpredictable rollbacks. Local DB transactions should be brief and protect only the relevant local changes.

## 24. Reconciliation: cross-checking when the system is uncertain

You cannot rely solely on "if event delivery works, the Saga will fix itself." You need a mechanism to detect and repair stuck workflows:

```text
Saga state: PAYMENT_OUTCOME_UNKNOWN
Payment:    AUTHORIZED
Inventory:  ACTIVE
Order:      PENDING
```

A reconciliation worker can:

1. Find Sagas past their deadline in a given state.
2. Query participants by ID/idempotency key.
3. Compare authoritative state against orchestrator state.
4. Classify duplicates, missing events, stale states, or pending compensations.
5. Choose the valid next step per the state machine.
6. Save the command intent in the outbox; retry safely.
7. Escalate cases that cannot be resolved automatically.
8. Record decision history and evidence.

For instance, if Payment is `AUTHORIZED` but the user already cancelled the Saga, do not confirm the order; you may need `VoidAuthorization` and `ReleaseReservation`. If Payment is `CAPTURED`, `RefundPayment` and reconciliation may be required.

### 24.1. Manual review needs clear ownership

A manual review case should contain `sagaId`, order/payment/reservation IDs, step states, sent commands, authoritative outcomes, reason for stalling, allowed actions, and an audit trail. Concurrency control is needed so two operators do not refund the same transaction concurrently.

A boolean field `needsManualReview` without a queue, permissions, SLAs, and escalation is not a recovery plan.

## 25. Saga observability must track business outcomes

A Saga can start via an API returning `202` successfully and then stall for hours. Thus HTTP `2xx` metrics are not enough to measure reliability.

Track:

| Category | Metrics / Events |
| --- | --- |
| Progress | Started, active, completed Sagas by type |
| Outcomes | COMPLETED, REJECTED, COMPENSATED, MANUAL_REVIEW |
| Duration | p50/p95/p99 duration from start to terminal state |
| Backlog | Count of Sagas per state and oldest Saga age |
| Steps | Step latency, error rate, timeouts, attempts |
| Messaging | Outbox backlog, publish lag, consumer lag |
| Duplicates | Duplicate commands/events, idempotency hits, conflicts |
| Compensation | Compensation attempts, pending age, failure rate |
| Business | Expired reservations, duplicate charges, pending refunds |
| Reconciliation | Mismatches between orchestrator and participants |

Use correlation ID/`sagaId` to correlate traces and logs. For long asynchronous flows, use trace links or correlate traces by business ID. Do not place PII, tokens, or raw provider payloads into span attributes or high-cardinality metric labels.

### 25.1. Useful alerts

- Saga in `AUTHORIZING_PAYMENT` exceeding its configured deadline.
- Compensation pending longer than SLA.
- Outbox consistently failing to publish.
- More authorizations/captures per order than policy allows.
- Active reservation on a `CANCELLED`/`REJECTED` Saga.
- Captured payment with an overdue pending refund after cancellation.
- Event consumer lag rising while the state machine stops advancing.

The purpose of alerts is to detect **unresolved business outcomes**, not merely count exceptions.

## 26. Failure injection testing across failure windows

Test these points rather than running only the happy path:

| Injection Point | What Must Be Verified |
| --- | --- |
| Crash before T1 commit | Never report accepted when intent was not saved |
| Crash after commit before publish | Outbox still delivers the event |
| T2 succeeds, reply lost | Retry does not create two reservations |
| T3 payment outcome unknown | Queries/reconciles instead of blindly issuing a new charge |
| Event delivered twice | Only one effective state transition |
| Compensation received repeatedly | Stock is not incremented twice |
| Refund provider unavailable | Durable pending state, retries, alerts, review |
| User cancels concurrently with PaymentAuthorized | Guard transitions correctly without invalid confirm |
| Event arrives after terminal state | Never reverts Saga back to an old state |
| Reservation expired | Never confirms based on an invalid reservation |
| Orchestrator restarts mid-step | Resumes accurately from durable state |
| New consumer reads old event | Version compatibility and replay correctness |
| Multiple orchestrator workers processing concurrently | Optimistic locks/unique constraints prevent races |

BDD examples:

```gherkin
Given order ord-8042 is in AUTHORIZING_PAYMENT
  And Inventory reservation res-8042 is ACTIVE
When PaymentAuthorized is received twice
Then the orchestrator transitions to CONFIRMING_ORDER only once
  And does not emit two distinct payment intents
  And the order state remains consistent with the workflow
```

And:

```gherkin
Given reservation res-8042 is ACTIVE
When ReleaseReservation is received twice
Then the reservation transitions to RELEASED exactly once
  And stock quantity is restored only once
  And the retry receives a valid outcome without extra side effects
```

Tests must verify database state, outbox entries, message processing, and real side effects in a suitable environment; checking mocked method call counts alone is insufficient.

## 27. Key misconceptions to avoid

1. **"A Saga is an ACID transaction across services."** False; each local transaction commits independently.
2. **"Compensation is a SQL rollback of the previous step."** False; refunds or resource releases carry new semantics and separate history.
3. **"A payment timeout means no money was charged."** False; the outcome may be `UNKNOWN`.
4. **"Outbox gives system-wide exactly-once delivery."** False; duplicates can still be published, so consumers must be idempotent.
5. **"The broker guarantees each event is processed once."** Not by default; redelivery and replay are normal occurrences.
6. **"A FAILED Saga means all side effects were undone."** Pending or irreversible compensations may still exist.
7. **"Compensations do not need retries/monitoring."** They can fail just like any other operation.
8. **"Receiving a success reply is enough to confirm regardless of current state."** Replies can arrive late after cancellation.
9. **"Generate a new idempotency key on every retry."** That defeats duplicate protection.
10. **"Choreography has zero coupling."** Event contracts and behavioral coupling still exist.
11. **"Orchestration having one coordinator means sharing a database."** No; each participant still owns its data.
12. **"Every Saga must be linear."** Steps can run in parallel if dependencies and compensations are designed.
13. **"Just log compensation failures."** Durable state, SLAs, alerts, and recovery paths are required.
14. **"Splitting services smaller to get more Sagas is always better."** That can signal poorly drawn domain boundaries.
15. **"We can ship right on OrderCreated."** Shipping must wait for a business event proving required conditions are met.
16. **"Delete failed orders to keep data clean."** Auditing, accounting, and reconciliation may require retaining history.

## 28. Step-by-step process for designing a new Saga

**Step 1 — Define business outcomes.** Specify criteria for success, rejection, cancellation, uncertainty, and manual review.

**Step 2 — Identify owners and local transactions.** Who owns each step? Which DB commits? What invariants are protected?

**Step 3 — List side effects.** Are there payment, shipment, email, or external partner calls? Which steps are hard to reverse?

**Step 4 — Choose step ordering.** Place easily compensatable steps earlier; guard pivot/irreversible actions with proper prerequisites.

**Step 5 — Define compensations.** Not just API names; define preconditions, idempotency, expected outcomes, and failure policies.

**Step 6 — Choose choreography vs. orchestration.** Weigh complexity, branching, observability, evolution, and overall accountability.

**Step 7 — Draw the state machine.** Include pending, success, definitive failure, unknown outcome, compensation pending, and terminal states.

**Step 8 — Define contracts.** Commands, events, IDs, versions, business keys, authorization, timeouts, retries, and compensation semantics.

**Step 9 — Ensure durability.** Local transactions, outbox, inbox/dedup, durable saga state, and scheduling.

**Step 10 — Design recovery.** Reconciliation, late events, cancel races, stale reservations, and manual review.

**Step 11 — Design API/UX.** When to report accepted, how status is queried, and what `PENDING`/`UNKNOWN` mean.

**Step 12 — Test failures and monitor.** Crashes, duplicates, compensation failures, concurrency, schema migration, and backlogs.

## 29. Applied exercise: Order Saga with inventory reservation and payment

An e-commerce platform has:

- Ordering creates an order in `PENDING`.
- Inventory holds two SKUs for 15 minutes.
- Payment authorizes the amount per a payment intent.
- Shipping may only start once the order is `CONFIRMED`.

Expected flow:

```text
CreateOrder
  -> ReserveInventory
  -> AuthorizePayment
  -> ConfirmOrder
  -> StartShipping
```

Answer the following:

1. In each service, what should the local transaction commit?
2. How do compensations for `ReserveInventory` and `AuthorizePayment` differ?
3. If `PaymentDeclined` is definitive, what are the compensation order and final outcome?
4. If Payment times out while actually `AUTHORIZED`, why must you not create another authorization?
5. When `ReleaseReservation` is delivered twice, how must Inventory protect stock?
6. If the user cancels after the payment command was sent, how should the state machine handle it?
7. If the reservation is `EXPIRED` when Payment succeeds, can `ConfirmOrder` proceed?
8. If Shipping has handed the parcel to the carrier, does cancelling a draft still apply?
9. If the coordinator crashes before publishing a command, how do outbox and durable state help?
10. If a consumer receives duplicate events, how do you ensure `ConfirmOrder` is not issued twice?
11. If a refund is not yet finished, what should the Saga and Payment states be?
12. Which independent steps could run in parallel, and what would the compensation graph look like?
13. How does the API return `PENDING`, and where do users retrieve the final status?
14. When the Saga version changes mid-rollout, what must be preserved so old instances do not break?
15. Which metrics reveal that the system is leaking reservations or risking duplicate captures?

**Reasoning hint:** Use stable reservation IDs and payment intent IDs, explicit `PENDING` statuses, an `UNKNOWN` outcome on timeouts, outbox to avoid lost messages, idempotency at every participant, a state machine with guarded transitions, and a reconciliation worker. Compensate according to true state: voiding an authorization differs from refunding a captured payment.

## 30. Key Takeaways

A Saga is **a distributed business workflow composed of multiple local transactions**, where each step commits independently and committed effects are adjusted via **compensating transactions** when the workflow fails or changes direction.

A reliable Saga requires:

- Proper business invariants and data ownership.
- Short local transactions with concurrency guards.
- Semantically meaningful compensations rather than pretending global rollback.
- Orchestration or choreography with clear accountability.
- Durable saga state, outbox/inbox, and idempotent participants.
- Distinguishing definitive failures from `UNKNOWN` outcomes.
- Bounded retries, reconciliation, and manual review when necessary.
- A guarded state machine protecting against duplicate messages, late events, and cancel races.
- APIs showing users `PENDING`/`COMPLETED`/`COMPENSATING` progress.
- Metrics and failure injection tests measuring business outcomes rather than HTTP statuses alone.

**Once a local transaction commits in another service, there is no free remote rollback. Compensation is a new transaction with its own preconditions, risks, and lifecycle.** Good Saga design accepts that reality and provides a verifiable, recoverable, and operable path to the final business outcome.

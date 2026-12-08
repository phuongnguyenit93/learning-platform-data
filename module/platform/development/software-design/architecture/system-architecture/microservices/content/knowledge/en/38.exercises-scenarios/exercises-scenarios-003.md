# Designing Order Placement, Inventory Reservation, and Payment Using a Saga

## 1. The Multi-Microservice Transaction Problem

An order placement flow typically updates multiple datasets belonging to different bounded contexts:
- Order service creates the order and manages order status.
- Inventory service checks and reserves stock quantities.
- Payment service asks the payment gateway to authorize or charge.
- Notification service sends email/SMS once the order reaches an appropriate state.
- Shipping/fulfillment service may create a delivery request after the order is confirmed.

If all data resided in one database, a single ACID transaction could span multiple tables. In a microservices architecture, however, each service typically owns its own database and commits transactions independently. You cannot assume a standard SQL transaction will roll back changes already committed in another service.

For example:
1. Order service creates the order.
2. Inventory service successfully reserves stock.
3. Payment service calls the payment gateway.
4. The payment gateway authorizes the payment, but the response times out.
5. Order service does not know whether payment succeeded.

At this point, the system may have a pending order, reserved stock, and a payment transaction in an unknown state. Blindly retrying or deleting the order record will cause data and side effects to diverge.

The **Saga pattern** orchestrates a long-lived business transaction as a sequence of local transactions across individual services. Each step commits inside the database of the service that owns the data. When a step cannot proceed, the Saga executes **compensating transactions** to bring the business state to an acceptable outcome.

A Saga is not a distributed ACID transaction, and compensation is not a physical rollback. A card charge that has already occurred cannot be "un-happened"; the system must execute a refund or corresponding compensating business action, which itself can fail and must be tracked.

This lesson builds an order placement, inventory reservation, and payment flow using a Saga, focusing on:
1. Decomposing business logic into local transactions and determining their order.
2. Choosing Saga orchestration or choreography.
3. Designing state machines, timeouts, retries, and compensation.
4. Ensuring idempotency, consistency, and handling unknown outcomes.
5. Using transactional outbox/inbox to prevent lost or duplicated events.
6. Implementing with Java/Spring Boot and a message broker.
7. Testing failure scenarios, observing progress, and operating recovery.

## 2. Business Model and Invariants

Before choosing a framework or broker, define what business correctness means.

An order is confirmed only when:
- The request is authenticated and valid.
- Price, currency, and selling terms are accepted per policy.
- Inventory has reserved sufficient quantity or holds a valid reservation.
- Payment has reached the authorization/capture state required by the business.
- Order service has persisted consistent state and transaction references.

Critical invariants:
- Do not oversell beyond allowed inventory under the reservation model.
- Do not double-charge for the same business intent.
- A reservation may only be released by the rightful owner/order and in a valid state.
- A payment may only be captured/refunded under valid rules and states.
- An order must not transition from `CANCELLED` back to `CONFIRMED` due to a late event.
- Every retryable step must be safe under repeated execution.
- Final states must be reconcilable across order, inventory, and payment records.

A simple conceptual state model:

~~~text
PENDING
  → INVENTORY_RESERVED
  → PAYMENT_AUTHORIZED
  → CONFIRMED

Failure branch:
  INVENTORY_RESERVED → PAYMENT_FAILED
  PAYMENT_FAILED → INVENTORY_RELEASED
  INVENTORY_RESERVE_FAILED → REJECTED

Unknown outcome:
  PAYMENT_PENDING → PAYMENT_UNKNOWN
  PAYMENT_UNKNOWN → RECONCILING
  RECONCILING → PAYMENT_AUTHORIZED or PAYMENT_FAILED
~~~

This is a conceptual state machine; real systems must explicitly define intermediate, terminal, retryable, and manual-intervention states. The `PAYMENT_UNKNOWN` state is crucial: a timeout does not prove the payment provider failed to process the request.

## 3. Local Transactions and Saga Transactions

A Saga consists of independently committed local transactions:

| Step | Owning Service | Local Transaction | Outcome |
| --- | --- | --- | --- |
| T1 | Order | Create order in `PENDING` state and persist Saga ID | Order exists, not yet confirmed |
| T2 | Inventory | Reserve quantity for order | Reservation `ACTIVE` or `REJECTED` |
| T3 | Payment | Authorize payment with idempotency key | Authorization succeeded/failed/unknown |
| T4 | Order | Transition order to `CONFIRMED` | Order confirmed |
| T5 | Notification | Send notification from `OrderConfirmed` event | Notification side effect |

Steps T1–T4 belong to the core Saga flow; notification is usually an asynchronous side effect after order confirmation. Do not hold the Saga in pending merely because the email provider is down, unless the business strictly requires email delivery as a precondition for order completion.

### 3.1. Why Not Hold One Open Transaction Across Services?

Keeping a DB transaction open while making HTTP calls to inventory/payment causes:
- Connections and locks to be held for a long time.
- Latency dependent on network/provider behavior.
- Unpredictable deadlocks and timeouts.
- Inability to roll back side effects already committed in other services.
- Poor scalability and recovery when a service goes down.

A Saga allows each service to commit briefly, release resources, and continue the next step via durable commands/events.

### 3.2. Sagas Do Not Guarantee ACID Isolation

While a Saga is in flight, users or other processes may observe intermediate states—for example, an order in `PENDING` while its reservation is already `ACTIVE`. This is workflow-level **eventual consistency**.

Designs must account for:
- Displaying clear status to clients.
- Preventing fulfillment before confirmation conditions are met.
- Expiry/leases on reservations.
- Clear pending/authorized/captured payment states.
- Serializing competing commands or protecting them with version/optimistic locking.
- Query/read models capable of representing in-progress transactions.

A Saga coordinates business state; it does not turn multiple databases into one atomic transaction.

## 4. Designing the Standard Order Placement Flow

A common sequence:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant I as Inventory Service
    participant P as Payment Service
    participant PG as Payment Provider
    participant B as Event Bus
    C->>O: CreateOrder (idempotency key)
    O->>O: Save PENDING + Saga + Outbox
    O-->>C: 202 Accepted / orderId
    O->>I: ReserveInventory
    I->>I: Commit reservation
    I-->>O: InventoryReserved
    O->>P: AuthorizePayment
    P->>PG: Authorize (provider idempotency key)
    PG-->>P: Authorized
    P->>P: Persist payment result + outbox
    P-->>O: PaymentAuthorized
    O->>O: Commit order CONFIRMED
    O->>B: Publish OrderConfirmed via outbox
~~~

This simplified diagram omits retries, timeouts, callbacks, and reconciliation. In a real design, commands/events should be durably persisted with IDs for safe retries.

### 4.1. Why Reserve Inventory Before Payment?

Reserving inventory first avoids authorizing payment for out-of-stock items. However, reservations can expire or payment can take longer. You need:
- TTL/lease on reservations.
- Controlled renewal if the workflow remains valid.
- Release when payment fails or the Saga is cancelled.
- Guarantees that a reservation is not released after the order is confirmed.
- Reconciliation if payment succeeds after the inventory reservation expired.

Some domains authorize payment first and reserve stock afterward, or perform a preliminary stock check before both. Ordering depends on the cost/reversibility of each side effect and provider contracts. No single order fits every business.

### 4.2. Authorize and Capture

In card payments, you can separate:
- **Authorize:** hold/authorize funds, not necessarily captured yet.
- **Capture:** settle/collect funds against an authorization.
- **Void/reversal:** cancel an authorization when possible.
- **Refund:** return funds after capture.

If fulfillment can start only after capture, the Saga must model the capture step and refund compensation. If authorization suffices to confirm the order and capture happens upon shipment, the state machine differs. Align semantics with the payment provider and finance team.

## 5. Choosing Orchestration vs. Choreography

### 5.1. Orchestration

A Saga orchestrator coordinates steps:
- Sends `ReserveInventory`.
- Awaits `InventoryReserved`/`Rejected`.
- Sends `AuthorizePayment`.
- Awaits `PaymentAuthorized`/`Failed`/`Unknown`.
- Updates Order or issues compensation commands.

Pros:
- Business flow is visible in one place.
- Ordering, timeouts, and compensation are explicit.
- Easy to audit progress and inspect Saga state.
- Well-suited to multi-step workflows with branching.

Cons:
- The orchestrator becomes a component requiring operations, scaling, and HA.
- Placing too much domain logic inside it risks turning it into a central monolith.
- Services must adhere to command/result contracts.
- Requires workflow versioning for in-flight Sagas during deployments.

### 5.2. Choreography

No central orchestrator; services react to events:
- Order service emits `OrderCreated`.
- Inventory service listens and emits `InventoryReserved`.
- Payment service listens to `InventoryReserved` and emits `PaymentAuthorized`.
- Order service listens to `PaymentAuthorized` and confirms the order.
- On `PaymentFailed`, a service emits a release reservation command/event.

Pros:
- Each service reacts to events within its own ownership scope.
- Eliminates a central coordination point.
- Can fit short flows with few branches and stable event contracts.

Cons:
- The overall flow is scattered across multiple consumers.
- Hard to tell which step a Saga is in without correlation/state tracking.
- Event cycles and dependencies are hard to observe.
- Timeouts/compensation are hard to coordinate consistently.
- Schema or event-ordering changes can break the flow.

### 5.3. Comparison Table

| Criterion | Orchestration | Choreography |
| --- | --- | --- |
| Coordination | One stateful orchestrator | Services react to events |
| End-to-end visibility | More centralized | Must stitch multiple logs/events |
| Initial complexity | Concentrated in workflow | Distributed across consumers |
| Best fit | Long flows, branching/compensation | Simple flows, few steps |
| Coupling | Orchestrator knows commands | Consumers know event contracts |
| Failure handling | Central place for timeout/state | Needs cross-service conventions |
| Versioning | Workflow versions and event contracts | Event contract/consumer compatibility |
| Risk | Orchestrator becomes central bottleneck | Event choreography becomes hard to debug |

### 5.4. Selection Criteria

Choose orchestration when:
- Workflows have multiple sequential and conditional steps.
- Stateful timeouts and compensation are required.
- Human intervention or reconciliation is involved.
- The business needs end-to-end order progress tracking.
- Audits must clearly show which step/actor decided a state.

Choose choreography when:
- Flows are short and naturally event-driven.
- Consumers are independent with minimal coordination conditions.
- No coordinator is needed to manage the overall transaction.
- Observability, event contracts, and ownership are mature.

Both can be combined: an orchestrator coordinates order/inventory/payment, while notifications, analytics, and search projections use choreography after `OrderConfirmed`.

## 6. Defining Compensation for Each Step

Compensation is a business action offsetting a previously committed local transaction. It does not necessarily restore exact historical state, but moves the system to a valid outcome.

| Forward Action | Compensation | Conditions/Limits |
| --- | --- | --- |
| Create pending order | Cancel/reject order | Do not delete audit history |
| Reserve inventory | Release reservation | Release only reservations belonging to the Saga/order |
| Authorize payment | Void authorization | Provider may not support void or authorization may already be captured |
| Capture payment | Refund payment | Refund is a new transaction; may pend or fail |
| Create shipment | Cancel shipment request | May already be packed or handed to carrier |
| Send email | Usually cannot recall | Can send a correction notice |
| Publish event | Emit correction/compensation event | Cannot erase messages already processed by consumers |

### 6.1. Compensation Must Be Idempotent

If `ReleaseInventory` is sent three times, the reservation must transition from `ACTIVE` to `RELEASED` only once for the same Saga ID. If `RefundPayment` retries, a provider idempotency key must prevent duplicate refunds.

Compensation should:
- Carry a unique command ID.
- Carry the Saga ID and business reference.
- Check state/version before mutating.
- Record outcome and audit trail.
- Retry with bounded attempts and backoff.
- Support `FAILED`/`REQUIRES_MANUAL_ACTION` states when automatic recovery cannot complete.

### 6.2. Compensation Is Not Reversing a Database Snapshot

Never "restore the database to before the Saga" because other independent transactions may have committed since. Compensation is a domain-specific operation on current data that preserves other concurrent transactions.

### 6.3. Compensation Can Fail

For instance, payment was captured, but the refund provider is unavailable. The order cannot simply be marked `CANCELLED` as if funds were returned. You may need states like `CANCEL_PENDING_REFUND` or `REFUND_PENDING`, alerts, and reconciliation until the refund completes.

A Saga may end in a state requiring manual intervention. What matters is that the state is explicit, has an owner, and supports resumption/reconciliation—never mask errors by marking rollback successful.

## 7. State Machine for the Order Saga

Illustrative model:

~~~text
PENDING
  ├── ReserveInventory command
  │     ├── RESERVED
  │     └── REJECTED → ORDER_REJECTED
  ├── AuthorizePayment command
  │     ├── AUTHORIZED
  │     ├── DECLINED → RELEASE_INVENTORY → ORDER_PAYMENT_FAILED
  │     └── UNKNOWN → RECONCILING
  └── CONFIRM_ORDER
        → CONFIRMED

Cancellation:
  CONFIRMED → CANCEL_REQUESTED
    → VOID/REFUND_PAYMENT
    → RELEASE/RETURN_INVENTORY (per fulfillment state)
    → CANCELLED or CANCEL_REQUIRES_ACTION
~~~

In practice, separate the states of Order, Saga, Inventory Reservation, and Payment. A single enum should not try to represent every domain. For example:
- Order status: `PENDING`, `CONFIRMED`, `CANCELLED`.
- Saga status: `RUNNING`, `COMPENSATING`, `COMPLETED`, `FAILED`, `MANUAL_ACTION`.
- Reservation status: `ACTIVE`, `RELEASED`, `EXPIRED`, `CONSUMED`.
- Payment status: `INITIATED`, `AUTHORIZED`, `CAPTURED`, `DECLINED`, `UNKNOWN`, `VOIDED`, `REFUNDED`.

State transitions must have guards and version checks. Do not let a stale event revert `PAYMENT_REFUNDED` to `PAYMENT_AUTHORIZED`.

## 8. Commands, Events, and Correlation

Distinguish:
- **Command:** asks a service to perform an action, e.g., `ReserveInventory`.
- **Event:** announces a fact that has happened, e.g., `InventoryReserved`.
- **Reply/result:** outcome of a command, e.g., `ReservationRejected`.

Command names are typically imperative; events use past tense and are emitted only after changes commit.

Example envelope:

~~~json
{
  "messageId": "msg-1001",
  "messageType": "InventoryReserved",
  "schemaVersion": 1,
  "occurredAt": "2026-11-12T10:00:00Z",
  "producer": "inventory-service",
  "sagaId": "saga-9001",
  "correlationId": "checkout-77",
  "causationId": "cmd-reserve-9001",
  "tenantId": "tenant-42",
  "aggregateId": "order-501",
  "aggregateVersion": 3,
  "data": {
    "orderId": "order-501",
    "reservationId": "reservation-501",
    "expiresAt": "2026-11-12T10:15:00Z"
  }
}
~~~

Illustrative payload. Do not include sensitive payment data, card numbers, or secrets in events. Consumers must verify the producer, validate schemas, enforce tenant scope, and never trust a payload solely because it arrived via the broker.

### 8.1. Saga ID and Correlation ID

- **Saga ID:** identifies a single execution of a distributed workflow.
- **Correlation ID:** links the originating request/business flow, potentially spanning multiple Sagas.
- **Causation ID:** the message/command that directly caused the current message.
- **Message ID:** unique identifier for one logical message delivery.
- **Aggregate ID/version:** identifies the entity and change order if needed.

Do not use `orderId` as `sagaId` if the same order can have multiple distinct Sagas such as create, cancel, and refund. They can be linked, but each workflow needs its own identifier.

## 9. Persisting Saga State and Recovery

The orchestrator must persist durable state:
- `saga_id`
- `order_id`
- `tenant_id`
- `workflow_type` and `workflow_version`
- `current_state`
- `status`
- `next_action`/`deadline`
- `retry_count`/attempt metadata
- `last_error_code`
- `correlation_id`
- `created_at`/`updated_at`
- `version`/optimistic lock
- compensation state and operator notes

Never store state solely in process memory. If the orchestrator restarts, in-flight Sagas must resume from the database or workflow engine.

### 9.1. Optimistic Locking

If a Saga receives duplicate events or two workers process it concurrently, state could be overwritten. Use a version column:

~~~sql
UPDATE order_sagas
SET state = :new_state,
    version = version + 1,
    updated_at = now()
WHERE saga_id = :saga_id
  AND version = :expected_version;
~~~

If affected rows equal 0, the worker must reload state and determine whether it was a duplicate, conflict, or stale event. Do not blindly retry updates with stale state.

### 9.2. Durable Timers and Timeout Events

A Saga may wait for a payment result for a bounded period. Timers must be durably persisted or managed by a workflow engine—not solely via an in-pod `ScheduledExecutorService`. When the orchestrator restarts, timeouts must still fire accurately.

A timeout command needs:
- `sagaId` and `stepId`.
- Deadline.
- Expected version/state.
- Idempotency key.
- Behavior when a response arrives after timeout.
- Rules for cancelling the timer when the step completes.

## 10. Transactional Outbox and Inbox

### 10.1. The Dual-Write Problem

If Order Service:
1. Commits the order to the database.
2. Publishes `OrderCreated` to the broker.

Two failure windows exist:
- DB commit succeeds, publish fails: consumers never learn the order was created.
- Publish succeeds, DB rolls back or process crashes before confirmation: consumers receive an event with no durable backing state.

**Transactional outbox** writes business data and the event record in the same local database transaction. A relay/CDC process publishes the event after commit.

~~~sql
BEGIN;

INSERT INTO orders(order_id, status, total_amount)
VALUES (:order_id, 'PENDING', :amount);

INSERT INTO outbox_events(
    event_id, aggregate_type, aggregate_id,
    event_type, payload, created_at
)
VALUES (
    :event_id, 'Order', :order_id,
    'OrderCreated', :payload, now()
);

COMMIT;
~~~

The relay reads the outbox and publishes. Duplicates can occur if the relay crashes after broker ack but before marking the row published; therefore, consumers still require idempotency.

### 10.2. Inbox/Deduplication

Consumers persist processed message IDs alongside local state updates:

~~~sql
BEGIN;

INSERT INTO inbox_messages(consumer_name, message_id, received_at)
VALUES (:consumer, :message_id, now())
ON CONFLICT DO NOTHING;

-- Execute business update only if the new insert succeeded.
-- Update reservation/payment/order state per contract.
-- Optionally write follow-up outbox events in the same transaction.

COMMIT;
~~~

In code, inspect the inserted/returned row count to distinguish new messages from duplicates. If duplicate, ACK safely once confirmed the prior execution committed. Never mark inbox processed before the business transaction completes.

### 10.3. Outbox Relay

Can use polling or CDC:
- Polling is simpler to start but requires locking/claiming/batching.
- CDC reduces polling overhead but adds connector/schema/offset operations.
- Partition by aggregate or key if ordering is needed.
- Retry publishing and track attempts.
- Clean up/archive outbox rows per retention after confirmation.
- Monitor oldest unpublished event age.

## 11. Inventory Reservation and Concurrency

Inventory is a contended dataset. Two orders reading `available=1` and then both writing reservations will oversell unless guarded atomically.

One modeling approach:
- `on_hand`: total recorded physical stock.
- `reserved`: quantity currently held for incomplete orders.
- `available`: `on_hand - reserved` (depending on model).
- `reservation`: order, SKU, quantity, status, expiry.

Example atomic update:

~~~sql
UPDATE inventory
SET reserved = reserved + :quantity,
    version = version + 1
WHERE sku = :sku
  AND on_hand - reserved >= :quantity;
~~~

If affected rows = 0, there is insufficient stock or a conflict; distinguish via appropriate queries/transactions. With multiple SKUs, use consistent lock ordering or deadlock-avoidance strategies.

### 11.1. Reservation Record

~~~sql
CREATE TABLE inventory_reservations (
    reservation_id UUID PRIMARY KEY,
    saga_id UUID NOT NULL,
    order_id UUID NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (saga_id, sku)
);
~~~

Illustrative schema; adapt composite keys for tenant, currency/warehouse, and multi-line reservation models. The unique constraint supports idempotency if the same Saga sends `ReserveInventory` multiple times.

### 11.2. Release and Consume Are Different

- **Release:** unholds stock when a Saga fails/cancels before fulfillment.
- **Consume/deduct:** reduces physical stock when fulfillment/dispatch conditions are met.
- **Expire:** reservation TTL lapses and is freed per policy.
- **Return/restock:** goods returned after fulfillment; not equivalent to releasing a reservation.

Do not reuse a single `ReleaseInventory` command across all states, as that could erroneously add stock back after items have already shipped.

### 11.3. Reservation Expiry Race

A payment authorization may arrive right as a reservation expires. Inventory service must decide atomically:
- If the reservation is still `ACTIVE` and unexpired: can confirm/consume per policy.
- If `EXPIRED`: must not treat payment as valid for fulfillment.
- If expiry job and confirm command race: use row locks/versions and transition guards.
- If payment authorized after reservation expired: the Saga must void authorization or run a re-reserve/reconcile flow.

## 12. Payment State and Unknown Outcomes

Payment service usually integrates with external providers. Outcomes can be:
- Clear authorized/declined result.
- Timeout before the provider received the request.
- Provider processed successfully, but the response was lost.
- Callback/webhook arrives before the synchronous response.
- Duplicate or out-of-order callbacks.
- Provider returns pending and decides later.

Never map every timeout to `PAYMENT_FAILED`. Use `UNKNOWN`/`PENDING_RECONCILIATION` to avoid double-charging.

### 12.1. Provider Idempotency Keys

Generate a stable key per business operation, e.g.:
`payment-authorize:<orderId>:<paymentAttempt>`.

Retries of the same attempt must reuse the same key. A new attempt may only be created after the prior attempt is confirmed failed/voided or per explicit rules. Persist provider references and request fingerprints.

### 12.2. Reconciliation

When a response is unknown:
1. Do not immediately issue a new authorization.
2. Query the provider by idempotency key/reference.
3. Wait for verified webhooks/callbacks.
4. Cross-check amount, currency, order, and merchant account.
5. Transition payment state via guarded transitions.
6. If already authorized while the Saga cancelled, execute a void.
7. If already captured, refund per workflow.
8. Record audit logs and emit result events.

Reconciliation requires schedules, alerts, and an owner. Some states may require waiting for provider settlement data to resolve.

## 13. Compensation and Rollback Ordering

Suppose the flow is:
1. Create pending order.
2. Reserve inventory.
3. Authorize payment.
4. Confirm order.

If payment is declined:
- Payment service records `DECLINED`.
- Saga transitions to `COMPENSATING`.
- Inventory service receives `ReleaseReservation`.
- Once release is confirmed, order transitions to `PAYMENT_FAILED`/`REJECTED` per policy.
- If release fails, the Saga continues retrying or escalates to manual action.

If order confirmation fails after payment is authorized:
- Retry the confirm step, as it is a local DB operation.
- If unrecoverable, void the payment authorization.
- Release inventory after payment compensation meets conditions.
- Finish the Saga only once compensations reach defined states or escalate to `MANUAL_ACTION`.

### 13.1. Compensation Order

Compensation often runs in reverse of forward steps, though it is not always a trivial reverse. Ordering must respect dependencies and safety:
- Do not release inventory before being certain the order cannot confirm or is cancelled.
- Do not refund before knowing whether payment was captured or only authorized.
- If payment is unknown, reconcile before deciding compensation.
- If fulfillment has started, cancellation may require a separate workflow.

### 13.2. Compensation Failure

A Saga can remain in `COMPENSATING` for an extended time. You need:
- Retries with backoff.
- Dead-letter/manual queues for compensations that cannot self-heal.
- Alerts on oldest Saga age and compensation failures.
- Per-step dashboards.
- Audited operator actions.
- Runbooks to retry/override after verifying external state.

Never automatically mark a Saga `COMPLETED` just because max retries were exhausted.

## 14. Orchestrator Implementation with Java/Spring Boot

You can implement a custom orchestrator or use a workflow engine. Either way, domain states and recovery semantics must be explicit.

### 14.1. Domain Model

~~~java
public enum OrderSagaState {
    STARTED,
    INVENTORY_PENDING,
    INVENTORY_RESERVED,
    PAYMENT_PENDING,
    PAYMENT_UNKNOWN,
    PAYMENT_AUTHORIZED,
    COMPENSATING,
    CONFIRMED,
    REJECTED,
    MANUAL_ACTION
}

public enum SagaStatus {
    RUNNING,
    COMPENSATING,
    COMPLETED,
    FAILED,
    MANUAL_ACTION
}

public record SagaCommand(
    UUID sagaId,
    UUID orderId,
    String tenantId,
    String idempotencyKey
) {}
~~~

Simplified example. A production state machine also needs step versions, deadlines, retry counts, failure reasons, and valid transitions.

### 14.2. Saga Entity and Persistence

~~~java
@Entity
@Table(name = "order_sagas")
public class OrderSaga {
    @Id
    private UUID sagaId;

    private UUID orderId;
    private String tenantId;

    @Enumerated(EnumType.STRING)
    private OrderSagaState state;

    @Enumerated(EnumType.STRING)
    private SagaStatus status;

    private long version;
    private Instant deadlineAt;
    private int retryCount;

    // getters, guarded transition methods, optimistic locking
}
~~~

`@Version` can provide optimistic locking. Never expose entities directly via APIs. All transitions should pass through methods/domain services that validate current state and command/event versions.

### 14.3. Starting the Saga in a Local Transaction

~~~java
@Transactional
public OrderCreatedResult createOrder(CreateOrderCommand command) {
    Order order = orderRepository.save(
        Order.pending(command.orderId(), command.tenantId())
    );

    OrderSaga saga = sagaRepository.save(
        OrderSaga.start(command.sagaId(), order.getId(),
                        command.tenantId())
    );

    outboxRepository.save(
        OutboxEvent.reserveInventory(saga.getSagaId(), order)
    );

    return new OrderCreatedResult(order.getId(), "PENDING");
}
~~~

Order, Saga, and command outbox commit in the same database transaction. The relay dispatches the command post-commit. If the API returns 202, the client can poll order/operation status.

### 14.4. Handling InventoryReserved

~~~java
@Transactional
public void onInventoryReserved(InventoryReserved event) {
    if (inboxRepository.existsByMessageId(event.messageId())) {
        return;
    }

    OrderSaga saga = sagaRepository.findByIdForUpdate(event.sagaId())
        .orElseThrow();

    if (saga.state() != OrderSagaState.INVENTORY_PENDING) {
        inboxRepository.record(event.messageId());
        return; // stale/duplicate event; production code logs outcome
    }

    saga.markInventoryReserved(event.reservationId());

    outboxRepository.save(
        OutboxEvent.authorizePayment(saga, event)
    );
    inboxRepository.record(event.messageId());
}
~~~

Illustrative pseudocode. Real code must ensure inbox recording, saga transition, and outbox insertion happen in the same transaction. For stale events, ACK only after confirming the stale decision is safe for the state/version; never silently discard events that might need reconciliation.

### 14.5. Consumer Transaction Boundary

Listeners should invoke application services with explicit transaction boundaries. Broker ACK/offset commits must align with DB transaction outcomes per framework semantics. If DB commits and ACK fails, the message is redelivered and the inbox deduplicates it. If ACK happens before DB commit, a crash can lose processing.

Do not blindly place `@Transactional` on private methods or self-invocations where Spring proxies do not apply. Verify actual propagation and transaction managers.

## 15. Inventory Service Command Handler

Example logic:

~~~java
@Transactional
public ReservationResult reserve(ReserveInventoryCommand command) {
    var existing = reservationRepository
        .findBySagaIdAndSku(command.sagaId(), command.sku());

    if (existing.isPresent()) {
        return ReservationResult.from(existing.get());
    }

    int updated = inventoryRepository.reserveIfAvailable(
        command.sku(), command.quantity()
    );

    if (updated == 0) {
        return ReservationResult.rejected("INSUFFICIENT_STOCK");
    }

    Reservation reservation = reservationRepository.save(
        Reservation.active(
            command.sagaId(),
            command.orderId(),
            command.sku(),
            command.quantity(),
            command.expiresAt()
        )
    );

    outboxRepository.save(
        OutboxEvent.inventoryReserved(command, reservation)
    );

    return ReservationResult.reserved(reservation.getId());
}
~~~

This example needs refinement to prevent races between checking existing rows and inserting a reservation: unique constraints on `(saga_id, sku)`, conflict handling, and transaction isolation must be verified. The atomic stock update and reservation insert must share the same transaction. If the insert fails due to a duplicate, the incremented quantity must not persist; the transaction must roll back or execute atomically.

### 15.1. Reserving Multiple SKUs

An order with multiple lines:
- Validate SKUs and quantities.
- Sort SKUs to reduce deadlocks when locking multiple rows.
- Reserve all within one local transaction if in the same database and scale permits.
- If any SKU is short, roll back the service's entire reservation and return a rejection.
- Or allow partial reservations if domain rules permit, provided the Saga tracks partial states and per-line compensation.

Do not hold a DB transaction open while waiting for payment. Local reservations commit quickly, and the Saga proceeds.

## 16. Payment Service Command Handler

Payment service must distinguish attempts from orders:
- One order can have multiple payment attempts.
- One attempt can have multiple network retries sharing the same idempotency key.
- Provider references must be stored.
- Amount/currency are validated from server-side data.
- Callbacks are verified and deduplicated.

Pseudo flow:

~~~text
AuthorizePayment(command):
  find payment attempt by sagaId/operationKey
  if terminal result exists:
      return saved result

  persist attempt = REQUESTED
  call provider with same idempotency key and timeout

  if provider says authorized:
      persist AUTHORIZED + providerReference + outbox event
  else if provider says declined:
      persist DECLINED + outbox event
  else if timeout/unknown:
      persist UNKNOWN + schedule reconciliation
~~~

Avoid holding DB transactions open during provider calls when unnecessary. Persist the attempt first, call the provider outside the transaction, and run a second transaction to persist the result/outbox. If a crash occurs between the call and persistence, reconciliation uses the idempotency key/provider reference to determine the outcome.

### 16.1. Webhooks and Callbacks

A webhook may arrive before the synchronous response is persisted. Payment service needs to:
- Verify signatures and timestamps.
- Enforce replay protection.
- Deduplicate by event ID.
- Correlate via provider reference and merchant account.
- Guard state transitions.
- Persist inbox/outbox in the same local transaction.
- Handle out-of-order events per policy.

## 17. Orchestrator Timeouts and Durable Schedulers

Each step has a deadline. For example:
- Inventory reservation deadline: 2 seconds.
- Payment authorization deadline: 15 seconds.
- Reconciliation window may be longer and run asynchronously.

Numbers must derive from provider SLAs and business requirements.

Do not run a plain `@Scheduled` job across all replicas without distributed locking/claim semantics; multiple pods could emit duplicate timeout commands. Options:
- Store `next_action_at` in the saga table.
- Workers claim rows via locks/leases and `SKIP LOCKED` where DB-supported.
- Use a workflow engine with durable timers.
- Include unique timeout command IDs and expected state versions.
- Retry workers after crashes.

Timeout events should carry Saga ID, step ID, deadline, and version. When a successful response arrives post-timeout, the state machine must handle it per policy:
- If compensation has not started: accept the result and continue.
- If compensation already ran: compensate the late side effect, e.g., void authorization.
- If state is unknown: reconcile before deciding.

## 18. Event Ordering, Duplicates, and Out-of-Order Delivery

Brokers typically guarantee ordering only within a partition/key scope, not across an entire topic or all services. Events may:
- Be delivered multiple times.
- Arrive late.
- Arrive out of order across partitions.
- Be replayed after deployments.
- Be processed concurrently.

You need:
- Partition keys aligned to aggregate/order ID.
- Aggregate versions/sequences.
- State transition guards.
- Inbox/dedup.
- Event schema versions.
- Idempotency for external side effects.
- Stale event handling and audits.
- Reconciliation when gaps are detected.

If `PaymentAuthorized` version 5 arrives after `PaymentRefunded` version 7, the consumer must not regress state. Stale events may be ignored, while recording evidence and checking whether any event gap matters.

## 19. Cancellation and Business Changes Mid-Saga

Users can cancel an order while payment is pending. Cancellation is a new command, not deleting the Saga record.

A flow:
1. Order service receives `CancelOrder` and checks policy.
2. Saga state moves to `CANCEL_REQUESTED` if permitted.
3. Prevent issuing new forward steps.
4. If inventory is reserved, send a release command.
5. If payment is not yet authorized, cancel the attempt or wait for outcome.
6. If payment was authorized, void it.
7. If payment was captured, refund it.
8. Once compensations meet conditions, order moves to `CANCELLED`.
9. If uncompensatable side effects remain, move to `MANUAL_ACTION`.

Handle races between `CancelOrder` and `PaymentAuthorized`. Both events can arrive nearly simultaneously. Use optimistic locking/row locks and state machines so only one valid transition wins; if payment authorized after cancellation, issue a void command against the payment reference.

## 20. Saga Versioning and Deployments

Sagas may run for minutes, hours, or days. When new code deploys, older Sagas may still be mid-flight.

You need:
- Persisted workflow versions.
- Compatible handlers/transitions for active versions.
- Versioned event/command schemas.
- Never alter old state meanings without migration.
- Strategies to migrate in-flight Sagas.
- Deploy compatible consumers before producers.
- Monitor Saga counts by workflow version and age.

If new code does not recognize a `PAYMENT_UNKNOWN` state created by an older workflow, deployment can stall transactions. Options include versioned orchestrator handlers or engine-level workflow definition versioning.

## 21. Choosing a Message Broker and Workflow Engine

Sagas can be implemented using:
- Kafka/RabbitMQ/cloud queues for commands/events.
- Database outbox/inbox.
- Custom orchestrator.
- Durable workflow engine/state machine.
- Managed workflow service.

Selection criteria:
- Durable state and timers.
- Retries/backoff/compensation.
- Never assume exactly-once across external side effects.
- Message ordering/partitioning.
- Schema registry and compatibility.
- Visibility into individual executions.
- Replay and auditability.
- In-flight workflow versioning.
- Operational cost, vendor lock-in, and team expertise.

A broker only transports messages; it does not provide business Saga semantics. A workflow engine manages state/steps, but you still need local transactions, idempotency, and domain compensation.

## 22. Testing the Saga via a Failure Matrix

Do not test only the happy path. At minimum:

| Failure Point | Simulated Condition | Expected Outcome |
| --- | --- | --- |
| Create order | API retry with same idempotency key | Single order/Saga |
| Reserve inventory | Insufficient stock | Order rejected, payment not called |
| Reserve inventory | Duplicate message | Single reservation |
| Reserve inventory | DB commit succeeds, ACK lost | Redelivery does not reserve twice |
| Payment | Declined | Reservation released |
| Payment | Timeout before provider processes | Reconcile or retry with same key |
| Payment | Provider authorizes, response lost | No double charge; query/callback confirms |
| Order confirm | Transient DB error | Idempotent local transition retry |
| Compensation | Release inventory fails | Saga `COMPENSATING`, retry/alert |
| Compensation | Refund fails | `REFUND_PENDING`/`MANUAL_ACTION` |
| Timeout | Payment result arrives post-timeout | Guarded transition/void/reconcile |
| Cancellation | Cancel races with payment success | Do not wrongly confirm; void/refund |
| Orchestrator | Pod restart | Saga resumes from persisted state |
| Broker | Consumer lag/DLQ | Alert, controlled replay |
| Deploy | Old Saga runs across new version | Compatible handler or migration |
| Event ordering | Stale event arrives after newer event | No state version rollback |

### 22.1. Contract Tests

Test command/event schemas between producers and consumers:
- Required/optional fields.
- Version compatibility.
- Unknown enum values.
- Amount/currency precision.
- Tenant and aggregate identities.
- Correlation/causation IDs.
- Backward/forward compatibility per policy.

### 22.2. Integration Tests

Use real test databases and brokers or compatible containers/emulators to verify:
- Transaction commit/outbox.
- Duplicate delivery.
- Inbox atomicity.
- Lock/version conflicts.
- Reservation concurrency.
- Timeouts and redelivery.
- Restarts between steps.

Mocks alone cannot prove database isolation, unique constraints, transaction semantics, or broker ACK behavior.

### 22.3. Chaos/Failure Injection

In a safe environment:
- Kill the orchestrator after committing outbox.
- Drop responses from the payment provider.
- Pause consumers to build backlog.
- Make the database unavailable.
- Delay webhooks.
- Duplicate/reorder events.
- Expire reservations while payment is pending.

Measure recovery time, count of Sagas requiring manual action, and reconciliation accuracy. Never run destructive tests in production without authorization, scope, and blast-radius controls.

## 23. Saga Observability and Operations

Every Saga should be queryable by:
- `sagaId`
- `orderId`
- `tenantId` (with access control)
- `workflow version`
- current `state`/`status`
- current step
- started/updated/deadline timestamps
- retry/compensation counts
- last error classification
- external payment/reservation references

Metrics:
- Sagas started/completed/failed.
- Saga duration p50/p95/p99.
- Running Saga age.
- Step duration and timeout rates.
- Compensation successes/failures.
- `PAYMENT_UNKNOWN` count/age.
- Reservation expiry count.
- DLQ depth/oldest message age.
- Manual action backlog.
- Duplicate event count.
- Order confirmation rate.

Do not place high-cardinality `orderId`, `sagaId`, or `userId` in metric labels; use access-controlled logs/traces and searchable structured fields instead.

### 23.1. State-Based Dashboards

A useful dashboard shows:
- Saga counts by state.
- Sagas exceeding age thresholds per step.
- `PAYMENT_UNKNOWN` awaiting reconciliation.
- `ACTIVE` reservations nearing expiry.
- Compensations currently retrying.
- DLQ and consumer lag.
- External provider availability/latency.
- Order confirmation rate.

### 23.2. Business-Impact Alerting

Do not page on a single duplicate event if deduplication works properly. Alert when:
- `PAYMENT_UNKNOWN` persists too long.
- Reservations are not released on time.
- Compensations fail repeatedly.
- Sagas are stuck past deadline.
- Confirmed orders lack payment references per invariants.
- Payment is captured while the order remains unconfirmed.
- DLQ grows or oldest age breaches SLA.

## 24. Security and Sensitive Data

Saga events and states may contain order details, tenants, payment references, and personal data. Enforce:
- Minimal event payloads.
- Tokenization/provider references instead of card data.
- TLS/mTLS and broker ACLs.
- Least-privilege IAM per producer/consumer.
- Tenant authorization when querying Saga status.
- Encryption at rest and key rotation.
- Retention/erasure policies for outbox, inbox, DLQ, and logs.
- Redaction in logs/traces.
- Audits for operator retries/compensations/overrides.

Do not let a client pass an arbitrary `sagaId` to read any Saga. `GET /orders/{id}/status` must enforce resource access control and tenant scoping.

## 25. Client Progress-Tracking API

If the flow does not finish within the HTTP deadline, return 202:

~~~http
POST /api/v1/orders
Idempotency-Key: create-order-tenant42-abc
Content-Type: application/json

{
  "items": [
    {"sku": "SKU-100", "quantity": 2}
  ],
  "currency": "VND"
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /api/v1/orders/order-501
Retry-After: 2
Content-Type: application/json

{
  "orderId": "order-501",
  "status": "PENDING",
  "sagaStatus": "RUNNING"
}
~~~

Clients can poll status or receive webhooks/notifications upon terminal state. Enforce polling rate limits, suitable cache policies, authorization, and contracts for intermediate/terminal states. Do not expose internal compensation details unless needed by the client.

## 26. Reconciliation and Manual Intervention

Not every failure self-heals. Providers may return unclear outcomes, refunds can be declined, inventory records can drift, or poison messages can appear.

A reconciliation job can:
1. Fetch Sagas/Payments/Reservations stuck in pending/unknown too long.
2. Query authoritative services/providers.
3. Compare amount, currency, order ID, and reservation ID.
4. Determine valid transitions.
5. Record audit entries and emit follow-up commands/events.
6. Never auto-correct when evidence conflicts; escalate to manual action.

Operator tooling should:
- Display full timelines and evidence.
- Require permissions/approvals for risky actions.
- Offer only state-valid actions.
- Log actor, reason, timestamp, and outcome.
- Provide dry-run/preview where possible.
- Prohibit direct database edits to "patch things up."

## 27. Common Design Mistakes

1. **Treating a Saga as a global ACID transaction:** ignoring intermediate states and compensation.
2. **Not persisting Saga state:** orchestrator restarts lose progress.
3. **Lacking idempotency:** duplicate events create duplicate reservations/charges.
4. **Assuming timeout = failure:** provider authorized payment, but service marks failed.
5. **Treating compensation as deleting records:** ignoring side effects that already occurred.
6. **No reservation expiry:** holding stock forever when Sagas stall.
7. **No reconciliation:** unknown states never resolve.
8. **Using local in-pod schedulers:** duplicate timeout commands across pods.
9. **ACKing before DB commit:** crashes lose message processing.
10. **Outbox without cleanup/monitoring:** unbounded table growth or stuck events.
11. **Unversioned workflows:** new deployments break in-flight Sagas.
12. **Blind compensation:** releasing consumed reservations or refunding wrong amounts.
13. **Conflating authorize and capture:** confirming orders at the wrong lifecycle point.
14. **Testing only the happy path:** missing timeouts, duplicates, crashes, and out-of-order messages.
15. **No manual-action owner:** failed transactions are forgotten.
16. **One enum for all domains:** entangling order, payment, and inventory states.
17. **Ignoring business outcomes:** consumers ACK successfully while orders remain stuck.
18. **Overstuffed events with sensitive data:** increasing blast radius if broker/DLQ is accessed.

## 28. Phased Implementation Plan

**Phase 1 — Lock business rules and state machines.** Define order, reservation, and payment states, invariants, authorize/capture semantics, timeouts, and terminal outcomes.

**Phase 2 — Lock contracts.** Design command/event schemas, Saga IDs, correlation/causation, idempotency keys, and version compatibility.

**Phase 3 — Build safe local transactions.** Atomic inventory reservation, payment attempt persistence, order state transitions, unique constraints, and optimistic locking.

**Phase 4 — Add outbox/inbox.** Prevent losing events/commands across DB commit and publish boundaries; deduplicate in consumers.

**Phase 5 — Build orchestrator/workflow.** Persist Saga state, durable timers, retries, timeouts, compensation, and workflow versioning.

**Phase 6 — Build reconciliation and operator paths.** Handle `UNKNOWN`, late responses, pending refunds, and compensation failures.

**Phase 7 — Observability/security.** Dashboards, traces, alerts, tenant authorization, audits, DLQ policies, and data retention.

**Phase 8 — Test the failure matrix.** Duplicates, out-of-order delivery, provider timeout after success, crashes, concurrent reservations, and deploying across in-flight Sagas.

**Phase 9 — Controlled rollout.** Run shadow/test flows, canaries, data reconciliation, monitor business metrics, and prepare rollback/forward-fix plans.

## 29. Complete Practical Exercise

An e-commerce platform must implement checkout with:
- `order-service` owning orders.
- `inventory-service` owning stock and reservations.
- `payment-service` integrating with the payment gateway.
- Kafka transporting commands/events.
- Separate PostgreSQL instances per service.
- Notification worker sending confirmation emails.

Design requirements:

### A. Business Model
- Define order, inventory reservation, and payment attempt.
- Specify invariants and state transitions.
- Finalize authorize/capture/refund semantics.

### B. Saga Design
- Choose orchestration or choreography and explain trade-offs.
- Draw the forward-path sequence diagram.
- Draw the compensation path on payment decline.
- Handle timeouts and `PAYMENT_UNKNOWN`.

### C. Persistence
- Design saga, reservation, and payment attempt tables.
- Select unique constraints/idempotency keys.
- Place outbox/inbox at proper transaction boundaries.
- Design optimistic locking and durable timers.

### D. Inventory
- Prevent overselling under concurrent orders.
- Reservation TTL, expiry, and races with payment callbacks.
- Distinguish release, consume, and return.

### E. Payment
- Retry with the same provider idempotency key.
- Handle duplicate/out-of-order callbacks.
- Reconcile lost provider responses.
- Void/refund compensation according to actual state.

### F. Operations
- Dashboards by Saga state.
- Alerts for stuck Sagas, `UNKNOWN` payments, failed compensations, and DLQ.
- Manual-action runbooks and audits.
- Track order confirmation rates and durations.

### G. Testing
- Write integration tests for duplicate events and DB commit/ACK gaps.
- Simulate provider authorizing successfully followed by response timeout.
- Simulate orchestrator restarts.
- Simulate cancellation racing with payment success.
- Verify no overselling and no duplicate charges/refunds.

### H. Migration/Rollout
- Maintain compatibility with existing APIs.
- Ensure event versioning and safe consumer rollout ordering.
- Define canary metrics, rollback constraints, and pre-traffic reconciliation.

A passing solution must demonstrate at each step **who owns the data, which local transaction commits, which event is emitted, how timeouts are handled, what compensation can do, and when to escalate to manual action**.

## 30. Self-Check Questions

1. Why are Sagas necessary when each microservice owns its own database?
2. How does a local transaction differ from a distributed ACID transaction?
3. How does compensation differ from a SQL rollback?
4. When is orchestration better suited than choreography?
5. Why does a payment timeout not imply payment failure?
6. What TTL and states does a reservation require?
7. How does releasing inventory differ from consuming inventory?
8. Why should authorize and capture be modeled separately?
9. How do Saga ID, correlation ID, and causation ID differ?
10. Which dual-write window does the transactional outbox solve?
11. Why can an outbox still publish duplicates?
12. How must an inbox commit alongside business state?
13. How do you prevent two workers from updating the same Saga state concurrently?
14. Why do timeout events need state/version guards?
15. What happens if a payment callback arrives after the Saga already began compensation?
16. How do you handle a provider side effect that succeeded whose response was lost?
17. Why can compensation fail and require manual action?
18. Why does a long-running Saga need workflow versioning?
19. Which metrics indicate a Saga is stuck?
20. How do you ensure retries do not create duplicate orders, reservations, or charges?
21. Why must broker ACKs coordinate with database commits?
22. When should you return `202 Accepted` instead of holding an HTTP request open?
23. How do you handle cancellation racing with payment success?
24. Which failure scenarios require integration tests?

## 31. Key Takeaways

- **Sagas split cross-service business transactions into local transactions**; each service commits data within its own ownership boundary.
- When a step cannot continue, a **compensating transaction** executes a compensating business action; it is not a physical rollback across all databases.
- Orchestration fits long/branching flows needing centralized tracking; choreography fits simple, independent event flows.
- Sagas need durable state, steps/versions, timeouts, and timers recoverable after restarts.
- **Duplicate delivery must be designed for**: commands, events, consumers, and compensations all require idempotency.
- Transactional outbox/inbox reduce lost-message and dual-write risks, but do not eliminate duplicates or external side-effect ambiguity.
- Inventory reservations require atomic concurrency control, TTLs, and clear distinction among release, consume, and return.
- `PAYMENT_UNKNOWN` must be reconciled; never treat timeouts as declines or blindly retry charges with new keys.
- Compensations can fail; provide retries, alerts, audits, and a manual-action owner.
- A Saga succeeds when business state is confirmed and reconcilable, not merely when every message is ACKed.
# Saga and Compensating Actions: Roles at Multi-Transaction Boundaries

In Domain-Driven Design (DDD), each bounded context owns its data and rules. When a use case must coordinate multiple contexts, each party typically performs changes inside its own **local transaction**. A Sales transaction may create an order; an Inventory transaction may reserve stock; a Payment transaction may record a payment. There is no single database transaction encompassing all of these systems.

A **Saga** is a pattern for coordinating a multi-step business workflow, where each step executes a local transaction and emits an outcome for the next step. If a step cannot proceed, the workflow can execute **compensating actions** to bring the business to an acceptable state. A compensating action is a new business action, not turning back time or restoring data verbatim as if earlier steps never happened.

Sagas are useful at multi-transaction boundaries, particularly when a use case spans multiple bounded contexts, external services, or steps that cannot share a single transaction. This lesson explains local transactions, the saga lifecycle, orchestration and choreography, how to design compensating actions, error and timeout handling, and an ordering example across Sales, Inventory, Payment, and Fulfillment.

## 1. Why Do We Need Sagas?

A business workflow often crosses the boundaries of multiple contexts. For example, to fulfill an online order, the system may need to:

1. Sales records the order request.
2. Inventory reserves stock for the order.
3. Payment authorizes or captures funds.
4. Sales confirms the order.
5. Fulfillment creates the packing and shipping order.
6. Notification sends an alert to the customer.

Each context has its own database, model, and rules. If Sales opens a database transaction and then calls Inventory, Payment, and Fulfillment over the network, the transaction can run long, hold locks for an extended time, and still fail to roll back effects already committed in other systems.

A network call can time out after the provider has finished executing. Payment may have captured funds even though Sales did not receive the response. Inventory may have reserved stock even though the caller thinks the request failed. Therefore, a local ACID transaction cannot by itself guarantee atomicity across an entire multi-context workflow.

A Saga splits the workflow into local transactions. Each step commits data inside its owning context and emits a signal for the saga to continue. If a failure occurs, the saga decides whether to proceed, retry, wait for reconciliation, or initiate appropriate compensating actions.

## 2. Local Transactions and Cross-Context Consistency

A local transaction modifies data within a single context or managed transactional resource. Examples:

- Sales creates `Order` in `PENDING` status.
- Inventory creates `Reservation` in `ACTIVE` status and updates reserved stock quantity.
- Payment creates `PaymentAttempt` in `AUTHORIZED` status.
- Fulfillment creates `Shipment` in `READY` status.

Each context protects its own invariants inside its local transaction. Sales does not directly edit inventory tables; Inventory does not directly edit order statuses; Payment does not directly update Sales aggregates.

### 2.1. There Is No Single Global ACID Transaction

A saga generally does not have an atomic rollback across all databases. If the third step fails, the first two steps may already have committed. The system must handle already-recorded state rather than assuming all changes will vanish.

### 2.2. Eventual Consistency

While a saga is running, contexts may observe different temporary states. The Order may be `PENDING`, the reservation `ACTIVE`, and the payment `AUTHORIZED`. After the saga completes or compensates, the contexts converge toward a business-acceptable state.

This latency must be modeled in states and user experience. Do not display "order completed" when the saga has only recorded the initial request.

### 2.3. Each Context Still Owns Its Own Rules

The Saga coordinates workflow ordering and progress. It does not replace the domain models of the contexts. Inventory still decides whether stock can be reserved; Payment still decides whether transactions are authorized/captured; Sales still decides order status according to sales policy.

## 3. What Is a Saga?

A Saga is a sequence of business steps, each performing a local transaction. When needed, each step can have a corresponding compensating action to handle cases where the workflow cannot continue.

A saga typically includes:

- **Step:** a business action executed within a context.
- **Local transaction:** modifies data and records outcomes in the owning context.
- **Outcome:** an event, response, or state indicating step success/failure.
- **Coordination:** decides the next step based on saga state.
- **Compensation:** a business action to handle the effects of completed steps when the workflow must stop or take another branch.
- **Saga state:** durable state to resume after restarts, retries, or timeouts.

Overview diagram:

```mermaid
flowchart TD
    A[Start Saga] --> B[Local Transaction 1]
    B --> C{Success?}
    C -->|Yes| D[Local Transaction 2]
    C -->|No| X[Handle Failure]
    D --> E{Success?}
    E -->|Yes| F[Local Transaction 3]
    E -->|No| Y[Compensate Step 1]
    F --> G{Success?}
    G -->|Yes| H[Complete Saga]
    G -->|No| I[Compensate Step 2]
    I --> J[Compensate Step 1]
    J --> K[Mark Compensated / Failed]
    Y --> K
    X --> K
```

This diagram illustrates only a simple branch. A real saga may include retries, timeouts, parallel steps, conditional branches, failed compensating actions, and states requiring human intervention.

## 4. Compensating Actions Are Not Rollbacks

This is the most important point when designing a saga. A database rollback restores uncommitted transaction state as if changes had never occurred. Compensation is a new business action, recorded after previous changes have already committed.

Examples:

- `ReserveStock` is compensated by `ReleaseReservation`.
- `AuthorizePayment` can be compensated by `VoidAuthorization`.
- `CapturePayment` may require `RefundPayment`.
- `CreateShipment` can be compensated by `CancelShipment` if the carrier still permits it.
- A sent email cannot be "recalled" from the recipient's inbox; the system can only send a correction notice if required by the business.

Compensation does not necessarily restore the exact initial data. For example, a refund creates a new refund transaction, and payment history still records both the capture and the refund. The final state may be `REFUNDED`, rather than deleting the `CAPTURED` transaction.

### 4.1. Compensation Has Business Semantics

A compensating action must be validated by domain experts:

- Is it actually feasible?
- Are there time or state limits?
- Does it incur new fees or side effects?
- Does it require human approval?
- If compensation fails, how does the workflow proceed?
- Must the customer be notified or an audit record written?

Do not derive compensating actions merely by inverting method names. `Charge` is not always compensated by `Uncharge`; if funds were captured, a refund may be required, whereas if only authorized, voiding authorization may suffice.

### 4.2. Not Every Step Is Compensable

Some actions cannot be fully reversed:

- Sent emails or SMS messages.
- Goods already handed over to a carrier.
- An externally published announcement.
- A legal decision or approval that has taken effect.
- A physical service already rendered.

For these steps, the workflow may require remediation, reimbursement, adjustments, or escalation to manual handling. Saga design must identify which point is still compensable and which point represents an irreversible commitment.

## 5. Step Classification: Compensatable, Pivot, and Retriable

A useful analysis technique splits saga steps into three categories:

- **Compensatable transaction:** a step that can be compensated by another business action. For example, reserved stock can be released.
- **Pivot transaction:** the decision point after which the workflow can no longer easily—or at all—revert to the prior branch. For example, goods handed over to shipping or funds captured under a policy that forbids voiding.
- **Retriable transaction:** a step following the pivot designed to be retried until completion, within policy limits. For example, creating an idempotent internal delivery record.

A saga generally tries to place compensatable steps before the pivot and retriable steps after the pivot. However, classification depends on the business; not every workflow has a single simple pivot.

Example in the ordering workflow:

| Step | Illustrative Classification | Reason |
|---|---|---|
| Create Pending Order | Compensatable | Can cancel a pending order |
| Reserve stock | Compensatable | Can release an active reservation |
| Authorize payment | Compensatable | Can void authorization if supported by provider and not yet captured |
| Capture payment | Pivot or compensatable | May require refund, creating a new transaction and associated costs |
| Create shipment label | Conditionally compensatable | Label can be cancelled prior to handover, depending on carrier |
| Hand over goods to carrier | Usually pivot | Cannot simply recall what occurred; requires reverse logistics if needed |

Classification helps teams decide step ordering, when to commit to the customer, and recovery strategies.

## 6. Orchestration and Choreography

There are two common ways to organize saga coordination.

### 6.1. Orchestration — Centralized Coordination

A coordinator (orchestrator/process manager) maintains saga state and sends commands to contexts. It receives outcomes and decides the next step or requests compensation.

```mermaid
flowchart TD
    O[Order Saga Orchestrator]
    S[Sales Context]
    I[Inventory Context]
    P[Payment Context]
    F[Fulfillment Context]
    O -->|Create Pending Order| S
    S -->|OrderCreated| O
    O -->|Reserve Stock| I
    I -->|StockReserved / Rejected| O
    O -->|Authorize Payment| P
    P -->|PaymentAuthorized / Failed| O
    O -->|Create Shipment| F
    F -->|ShipmentCreated / Failed| O
```

Advantages:

- Complete visibility of workflow status and ordering in one place.
- Retry, timeout, compensation, and error-branch rules are explicitly expressed.
- Easy to answer "which step is the order stuck on?" during operations.
- Suits workflows with many steps, branches, and audit requirements.

Trade-offs:

- The orchestrator can become overloaded with business logic if poorly designed.
- State management and availability of the coordinator must be handled.
- Contexts may become coupled to the orchestrator's command/result contracts.

The orchestrator should coordinate the workflow, not take over internal context rules like inventory calculation, payment validation, or shipping eligibility.

### 6.2. Choreography — Event-Driven Coordination

In choreography, each context reacts to events it cares about and emits subsequent events. There is no central orchestrator dictating the entire sequence.

```mermaid
flowchart LR
    S[Sales] -->|OrderSubmitted| B((Event Broker))
    B --> I[Inventory]
    I -->|StockReserved| B
    B --> P[Payment]
    P -->|PaymentAuthorized| B
    B --> F[Fulfillment]
    F -->|ShipmentCreated| B
```

Advantages:

- Contexts have less direct temporal coupling to one another.
- Easy to add new consumers for an already published event.
- Each context reacts according to its own model and responsibilities.

Trade-offs:

- Overall flow is hard to see when events and subscriptions are scattered.
- Coordination rules can become fragmented across many consumers.
- Hard to tell who is responsible for timeouts, compensation, and workflow completion.
- Risk of event loops or hard-to-trace dependency chains.

Choreography suits relatively simple workflows with independent reactions and few compensation branches. When workflows involve many steps, exceptions, or need global state visibility, orchestration is usually easier to control.

### 6.3. No Absolute Choice

A system may use orchestration for its core ordering workflow while using choreography for notifications, analytics, or read model synchronization. Choose based on coordination complexity and observability, not technology trends.

## 7. End-to-End Example: Ordering Across Multiple Bounded Contexts

Suppose a retail platform has these contexts:

- **Sales:** owns Order and order status.
- **Inventory:** owns Stock and Reservations.
- **Payment:** owns Payment Attempts, authorization, capture, and refunds.
- **Fulfillment:** owns Shipments and handover status.

The goal is to create an order, reserve stock, verify payment, and request shipment preparation. The workflow must handle failures at any step.

### 7.1. Happy Path

1. Sales creates Order in `PENDING` status.
2. Inventory receives `ReserveStock` command and creates a reservation.
3. Payment receives `AuthorizePayment` command and returns the authorization outcome.
4. Sales transitions Order to `CONFIRMED` per agreed policy.
5. Payment may capture funds at the step aligned with business commitments.
6. Fulfillment creates a shipment.
7. Saga transitions to `COMPLETED` once termination conditions are met.

The exact order depends on payment policies and delivery commitments. Some businesses authorize first and capture upon shipment preparation; others capture immediately upon confirmation. Do not treat a single sequence as right for every retail model.

### 7.2. Failure Flow and Compensating Actions

Suppose Inventory successfully reserves stock, but Payment declines authorization:

1. Saga receives `PaymentAuthorizationFailed`.
2. Saga asks Inventory to `ReleaseReservation`.
3. Sales transitions Order to `REJECTED` or `CANCELLED` per policy.
4. Saga terminates with `COMPENSATED` once compensating actions complete.

If releasing the reservation fails transiently, the saga retries. If the reservation already expired or was previously released, the command must be idempotent and return an appropriate result so no new error is raised.

### 7.3. Flow and Compensation Diagram

```mermaid
flowchart TD
    A[Create Pending Order] --> B[Reserve Stock]
    B --> C{Reserved?}
    C -->|No| X[Reject/Cancel Order]
    C -->|Yes| D[Authorize Payment]
    D --> E{Authorized?}
    E -->|No| F[Release Reservation]
    F --> G[Cancel Order]
    G --> H[Compensated]
    E -->|Yes| I[Confirm Order]
    I --> J[Create Shipment]
    J --> K{Shipment Created?}
    K -->|Yes| L[Complete Saga]
    K -->|No| M[Retry or Manual Handling]
```

In practice, if funds were already captured or goods handed over, the failure branch may require a refund, shipment cancellation, or return workflow. Compensation must be based on the actual state of each context.

## 8. Designing the State Machine for a Saga

A Saga needs durable state to know which steps completed, what it is waiting on, and what action to take next. Do not rely solely on in-memory variables of a process.

An illustrative state machine:

```text
STARTED
  -> ORDER_CREATED
  -> WAITING_FOR_STOCK
  -> STOCK_RESERVED
  -> WAITING_FOR_PAYMENT
  -> PAYMENT_AUTHORIZED
  -> WAITING_FOR_SHIPMENT
  -> COMPLETED

Failure branch:
  -> COMPENSATING
  -> COMPENSATED
  -> FAILED_REQUIRES_ATTENTION
```

States should express facts about progress, not merely technical message names. For instance, `WAITING_FOR_PAYMENT` can store `paymentAttemptId`, command dispatch time, and deadline. Upon receiving an event, the saga verifies whether the event matches the awaited operation.

### 8.1. Data a Saga Needs to Persist

A saga instance may need:

- `sagaId`: unique identifier of a workflow execution.
- `businessReference`: Order ID or relevant business identifier.
- `currentState`: current status.
- `completedSteps`: steps already completed that may need compensation.
- `pendingAction`: command awaiting response.
- `correlationId`/`causationId`: message linkage and tracing.
- `deadline`/`timeoutAt`: time limit for processing the current step.
- `attemptCount`: number of attempts.
- `lastFailure`: most recent error and error classification.
- `version`: version for saga concurrency control.
- `createdAt`, `updatedAt`, `completedAt`: lifecycle timestamps.

Store only the information necessary to resume and audit. Do not copy full data from other Aggregates into the saga unless needed; store IDs and minimal snapshots meaningful to the workflow.

### 8.2. Conditional State Transitions

Each event should only be applied when the saga is in an eligible state and references the right operation. For example, `PaymentAuthorized` arriving after the saga transitioned to `CANCELLING` should not automatically confirm the order. The saga must define how to resolve races between completion and cancellation.

Optimistic versioning or locking on the saga record prevents two consumers from updating a saga instance concurrently. Duplicate messages must be deduplicated by message ID or idempotency key.

## 9. Designing Compensating Actions

A compensating action must be designed as a genuine use case in the data-owning context.

### 9.1. Compensate Based on Actual State

Do not send `ReleaseReservation` just because the Payment step failed without knowing what state the reservation is in. Inventory must check the reservation:

- `ACTIVE`: can be released.
- `RELEASED`: already released; repeated calls can return a success outcome per idempotency.
- `EXPIRED`: already expired; no need to decrement reserved quantity further.
- `CONSUMED` or dispatched: requires a different workflow; cannot be released as an unused reservation.

Similarly, Payment must distinguish `AUTHORIZED`, `CAPTURED`, `VOIDED`, `REFUNDED`, and `UNKNOWN`. Compensation must choose the action matching the verified state.

### 9.2. Compensation Is Not Always Symmetric

A `CreateShipment` step may have `CancelShipment` as compensation, but cancellation may be rejected if the parcel was already picked up by the carrier. In that case, a different action is required, such as requesting an intercept, creating a return, or escalating to staff.

A send-email step generally cannot be compensated by deleting the email. Sending a correction email may be needed, which is a new action with its own costs and effects.

### 9.3. Compensation Must Be Idempotent

A saga may resend a compensating action due to timeouts or crashes. Therefore, `ReleaseReservation` must accept `ReservationId` and ensure repeated calls do not adjust stock levels multiple times. `RefundPayment` needs a refund operation ID so it does not refund twice.

The idempotency key of a compensating action must remain stable for the same compensation step. Do not generate a new key on every retry of the same compensation.

### 9.4. Compensation Can Fail

You cannot assume every compensating action will succeed. The saga must:

- Retry transient errors within bounds or per policy.
- Query status when the outcome is unknown.
- Distinguish business rejections from infrastructure errors.
- Record `COMPENSATION_FAILED` or `REQUIRES_MANUAL_ACTION`.
- Alert and provide tooling for staff to intervene.
- Record history of who intervened and what decision was made.

If compensation fails, do not mark the saga `COMPENSATED`. The final status must accurately reflect what happened.

## 10. Forward Recovery and Backward Recovery

When a step fails, a saga can choose one of two primary directions:

- **Backward recovery:** compensate previous steps to cancel or unwind the workflow per policy.
- **Forward recovery:** preserve current state and keep retrying the failed step until completion or switching to an alternative business path.

Examples:

- If stock is insufficient, cancel the order and release resources held in earlier steps: backward recovery.
- If the invoice-issuing service is temporarily unavailable after payment succeeded, retry issuing the invoice instead of cancelling the order and refunding: forward recovery.

Not every technical failure should trigger compensation. If a step can be retried safely and the business still wants to complete it, forward recovery is usually more sensible. If business conditions are rejected or the workflow cannot continue, compensation may be required.

## 11. Timeouts and Unknown Outcomes

Timeouts are an especially dangerous scenario in sagas. When a command times out, the saga does not know whether the consumer processed it or not. Sending compensation immediately risks compensating a step that never happened; resending a non-idempotent command risks creating duplicate effects.

A safe workflow:

1. Send the command with a stable `commandId` or idempotency key.
2. Persist waiting state and deadline.
3. On expiration, query operation status or resend with the same command ID.
4. If confirmed succeeded, advance to the next step.
5. If confirmed failed, choose retry or compensation.
6. If still undetermined, keep `UNKNOWN`/`RECONCILING` status and reconcile.

Never treat a timeout as proof of failure. This is especially critical for payments, shipping, and actions with physical impact.

## 12. Transactional Outbox and Inbox in Sagas

Sagas commonly communicate via a message broker. Two gaps must be addressed:

- A context commits data but fails to publish the message.
- A consumer processes a message but crashes before acknowledging, causing redelivery.

### 12.1. Producer-Side Outbox

The producer persists Aggregate changes and outbox events/commands in the same transaction. A publisher reads the outbox and sends messages. Thus, the intent to emit a message is durably stored alongside the business change.

### 12.2. Consumer-Side Inbox

The consumer stores the message ID in an inbox and applies Aggregate changes in the same transaction. A unique constraint on `(consumer, messageId)` ignores already-processed messages. This allows the system to handle at-least-once delivery with idempotent consumers.

### 12.3. Outbox Does Not Create End-to-End Exactly-Once

Outbox/inbox bridges the gap between database and broker, but does not turn an entire saga into an exactly-once cross-context transaction. Messages can still be redelivered; consumers and compensations still need idempotency. Design around retries, deduplication, and durable state.

## 13. Illustrative Java Orchestrator

The example below only illustrates how coordination decisions can be modeled. In a real application, dispatching commands and persisting saga state must be integrated with transactions/outbox; do not make network calls directly inside a transaction holding long locks.

```java
public enum OrderSagaState {
    STARTED,
    WAITING_FOR_STOCK,
    WAITING_FOR_PAYMENT,
    WAITING_FOR_SHIPMENT,
    COMPENSATING,
    COMPLETED,
    COMPENSATED,
    REQUIRES_MANUAL_ACTION
}

public record OrderSaga(
        String sagaId,
        String orderId,
        OrderSagaState state,
        String reservationId,
        String paymentAttemptId,
        long version
) {}
```

A handler receiving the stock reservation result:

```java
public void onStockReserved(StockReserved event) {
    OrderSaga saga = sagaRepository.getForUpdate(event.sagaId());

    if (saga.state() != OrderSagaState.WAITING_FOR_STOCK) {
        handleUnexpectedOrDuplicate(event, saga);
        return;
    }

    OrderSaga updated = saga.withReservation(event.reservationId())
            .withState(OrderSagaState.WAITING_FOR_PAYMENT);

    sagaRepository.save(updated);
    outbox.append(new AuthorizePayment(
            newCommandId(saga.sagaId(), "authorize-payment"),
            saga.sagaId(),
            saga.orderId()));
}
```

This snippet requires helper methods such as `withReservation`, `withState`, `getForUpdate`, and `outbox.append` defined by the application. `sagaRepository.save` and writing to the outbox must commit in the same transaction. Message reception should pass through inbox/deduplication before the handler updates the saga.

### 13.1. Handler When Payment Fails

```java
public void onPaymentAuthorizationFailed(PaymentAuthorizationFailed event) {
    OrderSaga saga = sagaRepository.getForUpdate(event.sagaId());

    if (saga.state() != OrderSagaState.WAITING_FOR_PAYMENT) {
        handleUnexpectedOrDuplicate(event, saga);
        return;
    }

    sagaRepository.save(saga.withState(OrderSagaState.COMPENSATING));
    outbox.append(new ReleaseReservation(
            newCommandId(saga.sagaId(), "release-reservation"),
            saga.sagaId(),
            saga.reservationId()));
}
```

Only upon receiving `ReservationReleased` does the saga transition to `COMPENSATED` and optionally emit a command updating the Order to cancelled. If release fails transiently, the saga stays in compensation-pending or requires intervention; never mark compensation successful prematurely.

## 14. Preventing Race Conditions Between Forward Progress and Compensation

A saga may receive outcomes nearly concurrently:

- The user requests order cancellation.
- The payment provider sends a success callback.
- The timeout handler thinks the payment step expired.
- A worker retries an old command.

Without control, the saga could both confirm the order and release the reservation, or both issue a refund and continue shipping.

Safeguards:

- Use conditional state transitions and version/optimistic locking on the saga record.
- Attach `sagaId`, `commandId`, `correlationId`, and business references to messages.
- Accept only events matching the current state and pending operation.
- Design intermediate states such as `CANCELLING`, `COMPENSATING`, `RECONCILING`.
- Explicitly define precedence between cancellation requests and late success outcomes.
- Ensure commands and compensations are idempotent.
- Query authoritative state at the owning context before making irreversible decisions.

Do not simply ignore late events. A `PaymentCaptured` arriving after the saga entered `CANCELLING` may indicate funds were actually collected; handle refunds or reconciliation instead of silently dropping the message.

## 15. Compensation and Business History

Because compensation is a new action, history must reflect both the initial action and the compensating action.

Example Payment history:

```text
PaymentAuthorizationRequested
PaymentAuthorized
PaymentVoidRequested
PaymentVoided
```

Or:

```text
PaymentCaptureRequested
PaymentCaptured
RefundRequested
RefundCompleted
```

Do not delete `PaymentCaptured` to pretend the transaction never happened. Preserving history supports reconciliation, auditing, customer explanations, and dispute handling.

Similarly, Inventory can record `StockReserved` followed by `ReservationReleased`. Both facts are true and meaningful. Current available quantity is computed from current state, while history shows what transpired.

## 16. When Should You Use a Saga and When Not?

A Saga is appropriate when:

- A use case spans multiple local transactions or bounded contexts.
- A distributed transaction cannot or should not be used.
- Intermediate states are acceptable to the business.
- Steps can be retried or have clear compensating/remediation actions.
- The workflow is long-running and must recover across restarts.
- Step-by-step progress and outcomes need auditing.

A Saga may be unnecessary when:

- All data belongs to the same bounded context and can change inside one local transaction.
- A simple read operation creates no cross-context side effects.
- The workflow consists of a single idempotent call and requires no separate state orchestration.
- Coordination, state storage, and operational costs outweigh benefits.

Do not apply sagas merely because a system uses microservices. If a use case can be handled cleanly inside a single context's local transaction, keep it simple.

## 17. Observing and Operating Sagas

A Saga is a long-lived process that can span multiple requests and deployments. It needs observability at the business-process level.

Metrics and details to monitor:

- Active sagas by type and state.
- Duration in each state and total completion time.
- Retry counts per command.
- Timeouts and operations with unknown outcomes.
- Successful vs. failed compensations.
- Sagas requiring manual intervention.
- Message backlogs, consumer lag, and DLQ counts.
- Overdue or stalled sagas.

Every log/message should carry `sagaId`, `orderId` or business reference, `commandId`, `eventId`, correlation/causation IDs, and step name. Avoid logging unnecessary personal data or sensitive payment details.

### 17.1. Operational Tooling

For critical workflows, an operational saga lookup screen may be needed so staff can:

- View completed steps and pending steps.
- View the latest error and retry history.
- Check actual state in the owning context.
- Trigger a safe retry of a step.
- Initiate an approved compensation.
- Flag for manual handling and record a reason.

Do not provide a "retry all" or "compensate all" button without understanding each context's state. Operational actions also require auditing and permissions.

## 18. Testing Sagas and Compensating Actions

Testing must not focus solely on the happy path. Failures occurring between local transactions are where sagas prove their value.

### 18.1. Testing the Happy Path

- Order is created in pending status.
- Reservation succeeds.
- Payment authorization succeeds.
- Order is confirmed.
- Shipment is created.
- Saga ends in `COMPLETED`.

### 18.2. Testing Failures at Each Step

For each step, verify:

- Business rejection.
- Transient error followed by successful retry.
- Timeout with unknown outcome.
- Consumer stops after committing but before acknowledging.
- Duplicate or out-of-order messages.
- Successful compensation and failed compensation.
- Saga restart mid-workflow.

### 18.3. Testing Idempotency

Send the same command or event multiple times and verify:

- No duplicate reservations or payment attempts are created.
- Compensation does not release or refund twice.
- Duplicate events do not move the saga into invalid states.
- Replay outcomes align with the contract.

### 18.4. Testing Races Between Cancellation and Completion

Deliver a payment success callback and a cancellation request nearly simultaneously. Verify conditional state transitions select one valid path; if funds were captured, the saga creates a refund or reconciliation request rather than simultaneously confirming shipping and releasing the reservation.

### 18.5. Testing Recovery

Restart the worker/orchestrator after every significant commit point. The saga must reload persisted state and resume from the right step without relying on in-memory variables or assuming exactly-once message delivery.

## 19. Common Mistakes When Designing Sagas

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating compensation as rollback | Incorrectly deletes or rewrites business history | Model compensation as a new action |
| Assuming every step is compensable | Workflow stalls on irreversible effects | Identify pivot steps and manual handling paths |
| Non-idempotent compensation | Retries can refund/release multiple times | Use operation IDs and check state at the owning context |
| Treating timeout as failure | May compensate a step that succeeded or repeat side effects | Query/reconcile state before deciding |
| Keeping saga state only in memory | Restarts lose progress | Persist state durably and update alongside outbox |
| Emitting events before commit | Other contexts react to changes that never persisted | Use transactional outbox |
| Consumers failing to deduplicate | Redelivered messages cause duplicate effects | Inbox and idempotent handlers |
| Orchestrator holding every context's rules | Breaks domain ownership and creates a god service | Orchestrator only coordinates; contexts decide their own rules |
| Overly scattered choreography | Hard to trace flow and handle error branches | Use a process manager when global state is needed |
| Infinite retries | Creates load and masks permanent errors | Bounded retries, DLQ, and manual intervention |
| Marking saga complete before compensation finishes | Misleading status reporting | Complete compensation only once all required steps are confirmed |
| Ignoring late-arriving events | Can miss real side effects like payment capture | Reconcile with the owning context and handle actual state |

## 20. Saga Design Checklist

Before putting a saga into production, check:

- [ ] Does the workflow genuinely cross multiple local transactions or bounded contexts?
- [ ] Does each step have a clear owning context and contract?
- [ ] Does each local transaction protect that context's invariants?
- [ ] Does the state machine have intermediate, success, failure, and compensation states?
- [ ] Was orchestration or choreography chosen based on complexity?
- [ ] Have compensatable, pivot, and retriable steps been identified?
- [ ] Does each compensation have business meaning validated by domain experts?
- [ ] Is compensation idempotent and based on actual state?
- [ ] Are timeouts distinguished from business failures, with reconciliation for unknown outcomes?
- [ ] Is saga state persisted durably with version/concurrency control?
- [ ] Do outbox/inbox protect database-messaging gaps where needed?
- [ ] Do commands/events have appropriate IDs, correlation, and causation?
- [ ] Do retries have bounds, backoff, DLQ, and intervention mechanisms?
- [ ] Are duplicate, out-of-order, and late events handled?
- [ ] Are there rules for resolving races between cancellation, completion, and compensation?
- [ ] Are metrics, tracing, dashboards, and auditing available by saga ID?
- [ ] Have per-step failures, crash recovery, and compensation failures been tested?

## 21. Connection to Other DDD Concepts

A Saga connects multiple Aggregates or bounded contexts while keeping data ownership inside each boundary. Aggregate Roots protect invariants within local transactions; Repositories persist Aggregates; Domain Events publish facts that occurred; Application Services or Process Managers coordinate workflow steps. Transactional Outbox and Inbox enable durable messaging and safe handling of redeliveries.

A Context Map helps clarify relationships between bounded contexts and integration contracts. A Saga is a way to implement business workflows across those boundaries when a single transaction cannot be used. It does not eliminate eventual consistency nor guarantee every step succeeds; instead, it makes state, continuation, compensation, and intervention explicit.

Good saga design starts with business questions: what happened, what can continue, what must be compensated, and what is irreversible? When each step has a clear owner, durable state, idempotency, and defined compensation, the system can coordinate multiple transactions in a controlled manner without pretending they are a single global transaction.

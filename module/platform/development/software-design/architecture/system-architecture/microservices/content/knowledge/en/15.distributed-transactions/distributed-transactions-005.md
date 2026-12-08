# Designing Business-Meaningful Compensating Actions in Distributed Transactions

> **Context:** Software Design Architecture → System Architecture → Microservices → Distributed Transactions.
>
> **Learning Objectives:** understand compensating actions in Sagas, distinguish business compensation from transaction rollback, design compensations for committed steps across multiple services, protect invariants, handle irreversible actions, prevent duplicate compensations, and implement retries, reconciliation, and investigation for uncertain outcomes.

## 1. Why do compensating actions exist?

In a local database transaction, the DBMS can roll back uncommitted changes. In microservices, however, each service typically owns its own database and transactions:

~~~text
Order Service       -> creates PENDING order
Inventory Service   -> reserves stock
Payment Service     -> authorizes/captures funds
Shipping Service    -> creates shipment
Notification        -> sends confirmation
~~~

Suppose Inventory has reserved stock and Payment has captured funds. Then Shipping rejects the delivery. If Order runs `ROLLBACK` on its own database, the committed transactions in Inventory and Payment **do not automatically revert to their initial states**. A standard rollback cannot cross multiple databases, networks, and external services.

Saga solves coordination via a sequence of **local transactions**. When the overall workflow cannot complete along the happy path, the system executes one or more business-meaningful **compensating actions**:

- `ReleaseReservation` to free reserved stock.
- `VoidAuthorization` when funds were authorized but not yet captured.
- `RefundCapture` when funds were actually collected.
- `CancelShipment` if the carrier has not started processing.
- `RequestReturn` if goods have already left the warehouse and the shipping event cannot be deleted.
- `SendCorrection` if an earlier notification already reached the customer.

**Compensation is not "undo via SQL" or reversing every side effect.** It is a new action, executed inside the authoritative owner's transaction, to bring the business to an acceptable final state.

### 1.1. Illustrative diagram

~~~text
Checkout Saga:
    T1: Order.CreatePending
     |
    T2: Inventory.ReserveStock
     |
    T3: Payment.Authorize
     |
    T4: Shipping.CreateBooking  ----> FAILED
                                      |
Compensate per business logic:        |
    C3: Payment.VoidAuthorization <---+
     |
    C2: Inventory.ReleaseReservation
     |
    C1: Order.MarkCancelled
~~~

Simply reversing step numbers from T4 down to T1 is not always correct. Compensation ordering depends on which steps actually completed and the business relationships among them. Some compensations can run in parallel, while others must wait for another step's outcome.

## 2. How does technical rollback differ from business compensation?

| Criterion | Local Transaction Rollback | Saga Compensation |
| --- | --- | --- |
| Scope | Data within one transaction before commit | Committed steps across multiple owners |
| Mechanism | DB engine restores transaction | New business command |
| Atomicity | Within the transaction boundary | Not atomic across the whole Saga by default |
| History | Uncommitted changes never become official results | Both original step and compensation can be audited |
| Speed | Typically within the same processing session | Can take seconds, minutes, or days |
| Failure of reversal step | Handled locally by DB engine | Compensation can time out, be rejected, require retries |
| External side effects | Cannot roll back external impacts | Needs void, refund, return, correction, or manual handling |
| Final state | As if the transaction never committed | Business-consistent, not necessarily matching old snapshot |

For example, a payment transaction captures 500,000 VND and then refunds 500,000 VND. The net monetary effect may return to 0, yet the ledger records both the capture and the refund; gateway fees may still apply, settlement timing may differ, and history cannot be deleted due to audit requirements.

Or suppose Inventory starts with 10 units, reserves 2 for Order A, and then reserves 3 for Order B. If Order A cancels, you must not reset quantity back to the old 10, as that would erase Order B's reservation. You must release **Order A's specific reservation ID** and let Inventory compute current state per its invariants.

## 3. Goal: business consistency, not byte-for-byte restoration

When designing compensation, ask:

1. What commitments were made to the end user?
2. What data or assets were held, transferred, charged, published, or consumed?
3. What subsequent states must be prevented after cancellation?
4. Did the original step definitely commit?
5. What action brings the business to a valid outcome?
6. Are there associated costs, fees, legal obligations, or notifications?
7. Which service has the authority to execute that action?

An order can end in `CANCELLED` with reservation `RELEASED` and refund `REFUNDED`. Yet Payment retains capture and refund history; Shipping retains booking/cancellation history; Notification retains records of sent messages. That can be **proper business consistency** even without returning to the exact physical state before the Saga started.

### 3.1. Invariants before choosing commands

Sample invariants:

- Inventory must never confirm reservations exceeding available stock per policy.
- One refund intent must never produce multiple refunds.
- Never mark an Order confirmed without evidence of mandatory prerequisites.
- Never revoke entry rights on a ticket that has already been scanned using a meaningless revoke command.
- Never transition a Shipment to `CANCELLED` solely because a cancel request was sent without a response.
- Never let a stale event move a `CANCELLED` Saga back to `CONFIRMED` in violation of the state machine.
- Every correction has audit evidence and an appropriate owner.

Compensation must respect the invariants of **the service owning the resource**, never letting a coordinator directly `UPDATE` tables belonging to another service.

## 4. Classify forward steps before designing compensation

### 4.1. Compensatable steps

Steps that can be meaningfully compensated while the resource remains in an eligible state:

- `HoldSeat` → `ReleaseSeatHold`.
- `ReserveStock` → `ReleaseReservation`.
- `AuthorizePayment` → `VoidAuthorization` if uncaptured and permitted by provider.
- `ReserveShippingSlot` → `CancelBooking` if the carrier has not processed it yet.
- `CreateDraftDocument` → `VoidDraft` if not yet officially issued.

Compensation does not necessarily succeed at all times. `ReserveStock` may have moved to `CONSUMED`; a shipment may be `PICKED_UP`; an authorization may have expired or been captured.

### 4.2. Retryable steps

A step that can be retried under **the same intent**, such as confirming an operation's status, updating a projection by event ID, or sending a command with a provider-supported idempotency key. Retryable does not mean every `POST` is safe to resend with a new key.

### 4.3. Pivot transactions

A commitment point beyond which the system should prioritize **forward recovery**, because direct compensation is difficult or no longer valid. Examples:

- Handing goods over to a carrier.
- A ticket scanned at a gate.
- Assets whose ownership has already transferred.
- An officially issued legal/financial document.
- A settled payment where reversal requires a separate refund instead of a void.

A pivot is not a rigid formula across every domain. Which step is the pivot depends on policy, partner contracts, and real-world state. Place hard-to-reverse side effects later after verifying preconditions, while still having failure paths after the pivot.

### 4.4. Irreversible steps

Sent emails, published data, delivered goods, or used tickets cannot be "erased from the past." They may require correction notices, separate recall workflows, returns, refunds, customer support, or incident handling. Never model them as a `DELETE` operation named `Undo`.

## 5. Mapping forward actions to compensations

| Forward Action | Success Evidence | Compensating Action | Conditions and Limits |
| --- | --- | --- | --- |
| ReserveStock | Reservation ID and RESERVED status | ReleaseReservation | Not yet consumed or fulfilled |
| HoldSeat | Seat hold ID, expiry | ReleaseSeatHold | Ticket not issued/scanned, hold still valid |
| AuthorizePayment | Authorization ID | VoidAuthorization | Not captured; gateway supports void |
| CapturePayment | Capture ID, amount, and currency | RefundCapture | Check refundable amount, fees, and policy |
| CreateShipment | Booking/shipment ID | CancelShipment | Carrier has not picked up or processed |
| HandOverParcel | Proof of carrier pickup | RequestIntercept/Return | May incur fees, immediate reversal not guaranteed |
| IssueTicket | Ticket ID/entitlement | RevokeTicket | Ticket unused and policy permits |
| SendEmail | Message accepted/delivered | SendCorrection | Cannot recall already-delivered email |
| PublishInvoice | Invoice number, issued status | Legal Adjustment/Void | Subject to tax and document regulations |
| GrantAccess | Access grant ID | RevokeAccess | Cannot un-show data the user already viewed |

Crucially, Payment may need **VoidAuthorization** or **RefundCapture** depending on state. A generic `cancelPayment` function covering all cases easily carries ambiguous semantics.

## 6. Start with a state machine

Compensations can take time and encounter errors. Do not rely on a simple boolean `success/failed`.

~~~text
Order
   NEW
    |
    v
  PENDING
   |   \
   |    \--- Forward step failed
   |                |
   v                v
CONFIRMED       COMPENSATING
                    |
          +---------+-----------+
          |                     |
          v                     v
       CANCELLED         COMPENSATION_FAILED
                                |
                                v
                           MANUAL_REVIEW
~~~

Detailed states may include:

- `CANCEL_REQUESTED`: customer or system requested cancellation.
- `CANCELLING`: compensations are running.
- `CANCELLATION_PENDING`: a service accepted the command but has not completed yet.
- `CANCELLED`: obligations required for cancellation have completion evidence.
- `REFUND_PENDING`: funds awaiting refund—must not be called `REFUNDED`.
- `COMPENSATION_UNKNOWN`: request timed out or uncertain whether it was processed.
- `MANUAL_REVIEW`: requires human investigation or an alternative resolution.

### 6.1. Forbid semantically invalid transitions

For example, if an Order is already `CANCELLED`, a late `PaymentAuthorized` event must never transition the Order to `CONFIRMED`. Transitions must rely on `sagaVersion`/`expectedState` and business rules, not merely message arrival order.

### 6.2. Separate each owner's state

An Order can be `CANCELLING` while:

~~~text
Inventory.Reservation = RELEASED
Payment.Refund        = PENDING
Shipping.Booking      = CANCELLED
~~~

The Order cannot claim "refund completed" until Payment has appropriate evidence. A status endpoint should clearly show which tasks are still pending rather than lumping everything into an inaccurate `CANCELLED`.

## 7. Inventory: `ReleaseReservation`, never blindly add stock back

A reservation should include:

- Independent `reservationId`.
- `orderId` and authorized principal.
- SKU, quantity, and policy.
- States `RESERVED`, `CONFIRMED`, `CONSUMED`, `RELEASED`, `EXPIRED`.
- Timestamps, expiry, version, and audit metadata.

Example:

~~~text
RESERVED
   | \
   |  \-- ReleaseReservation --> RELEASED
   |
   +-- ConfirmReservation --> CONFIRMED --> CONSUMED
~~~

When an Order fails before fulfillment, the coordinator calls `ReleaseReservation` with the original `reservationId`. Inventory verifies the transition is valid and restores the reserved quantity once.

### 7.1. Prevent duplicate releases

~~~text
Request 1: Release(res-8)
  RESERVED -> RELEASED
  Applies release once

Request 2: Release(res-8), same key
  RELEASED -> RELEASED
  Returns completed status, does not increment stock a second time
~~~

If the reservation is already `CONSUMED`, release must not be treated as a normal success. Depending on the business, a `ReturnToStock` workflow after goods return may be needed.

### 7.2. Never overwrite with an old snapshot

Wrong:

~~~sql
UPDATE stock SET available = 10 WHERE sku = 'SKU-7';
~~~

If other orders were placed while the Saga ran, that command corrupts current state. Instead, release the owned resource by reservation ID within Inventory's local transaction while preserving invariants.

## 8. Payment: void differs from refund

Example states:

~~~text
INITIATED
   |
   v
AUTHORIZED -------- VoidAuthorization ------> VOIDED
   |
   v
CAPTURED ---------- RefundCapture ----------> REFUND_PENDING
                                                    |
                                      +-------------+------------+
                                      |                          |
                                      v                          v
                                   REFUNDED                 REFUND_FAILED
~~~

Void typically applies to an uncaptured authorization if supported by the provider. Refund handles already-captured funds and can be asynchronous, incur fees, support partial refunds, or require reconciliation.

### 8.1. Refunds must reference the original transaction

A refund command might contain:

~~~json
{
  "refundId": "refund-order-729-v1",
  "captureId": "capture-729",
  "orderId": "order-729",
  "amount": "400000",
  "currency": "VND",
  "reason": "ORDER_CANCELLED"
}
~~~

Here `amount` is a string representing VND under an illustrative contract. In production, define exact currency units, rounding, scale, and gateway interactions; never apply the same currency rule uniformly to all currencies.

Payment must verify that `captureId` belongs to the right order, check remaining refundable balance, and sum prior refunds. If two refund requests arrive simultaneously, concurrency control is required so the total never exceeds the captured amount.

### 8.2. Refunds do not delete captures

In the ledger:

~~~text
T1: Capture +500000
T2: Refund  -400000
Net result = +100000 in this illustrative model
~~~

Never `DELETE` the capture row to issue a refund. Reporting, reconciliation, and audits require evidence of every transaction and associated fees.

### 8.3. `REFUND_ACCEPTED` differs from `REFUNDED`

A gateway may report `ACCEPTED`/`PENDING`, yet funds have not reached the customer's account. APIs and UIs must distinguish an accepted request from a completed refund. When callbacks are lost, Payment must query/reconcile with the provider.

## 9. Shipping: cancelling a booking differs from recalling shipped goods

Shipping states might be:

~~~text
DRAFT -> BOOKED -> PICKUP_SCHEDULED -> PICKED_UP -> IN_TRANSIT -> DELIVERED
           |            |
           +-- CANCEL --+
                                    |
                                    +--> RequestIntercept/Return
~~~

`CancelShipment` can succeed before pickup, but fail once the carrier has received the parcel. After `PICKED_UP`, compensation means requesting an intercept, return, or opening a support case. The system may need to record incurred fees and uncertain outcomes.

### 9.1. Do not mark `CANCELLED` just because of HTTP 202

A carrier may accept the request and process it later. Model it as:

~~~text
CANCEL_REQUESTED -> CANCELLING
   |                    |
   |              +-----+------+
   |              |            |
   v              v            v
PENDING        CANCELLED    CANCEL_REJECTED
~~~

A timeout after a cancel request may mean the request was accepted but the response was lost. Query by operation ID or wait for a webhook/event.

## 10. Tickets, notifications, and irreversible side effects

### 10.1. Event tickets

`HoldSeat` can be released before ticket issuance. `TicketIssued` may be revoked per policy before scanning; once scanned, a revoke command does not undo event attendance. Remediation may involve partial refunds or dispute handling.

### 10.2. Email, SMS, and push notifications

An email delivered to a recipient cannot be erased by deleting a Notification record. If details were wrong, `SendCorrection` with clear content is needed. Delay sending "OrderConfirmed" until the Saga passes required success criteria, or send an "order is processing" message if the outcome is uncertain.

### 10.3. Legal and financial documents

Issued invoices or official filings may require legal adjustment/cancellation documents per applicable regulations. Never "undo" via `DELETE` row, as that can violate audit rules. The business semantics of adjustments must be governed by the authoritative bounded context.

### 10.4. Provisioning

Reclaiming a created cloud resource may be possible, but accrued usage costs or accessed data do not vanish. Revoking access, recording usage, crediting balances, and purging data per policy may be required.

## 11. In what order should compensations run?

Completed steps are commonly compensated in reverse order:

~~~text
T1 ReserveStock
T2 AuthorizePayment
T3 BookShipping -> FAIL

C2 VoidAuthorization
C1 ReleaseReservation
~~~

However, reverse order is only a **heuristic**. Build a dependency graph:

- Cancel shipment before releasing inventory reservation if a carrier might still arrive to pick up items.
- Do not refund before verifying captured amount.
- If compensations are independent and idempotent, they can run in parallel.
- If a service returned `ACCEPTED` but not yet `COMPLETED`, track it before deciding the next step.
- With parallel branches, multiple forward steps may still be `PENDING` when an error occurs.

### 11.1. Compensate based on true state, not the list of sent commands

Sending `CapturePayment` and timing out **does not mean capture failed**. Possibilities include:

1. Request never reached Payment.
2. Payment is still processing.
3. Payment captured, response lost.
4. Payment declined, response lost.

The coordinator must query Payment by operation ID or wait for a verified event. Only after learning the true state should it choose void, refund, or no-op.

## 12. Compensations must be idempotent

Messages can be redelivered, HTTP retries can duplicate, and coordinators can crash and restart. A compensating action must take effect at most once for **the same intent**, even if received multiple times.

A stable key:

~~~text
sagaId           = saga-order-729
forwardStepId    = reserve-stock
reservationId    = res-729
compensationId   = saga-order-729-release-stock-v1
~~~

Never generate a new UUID on each retry. Keys must bind to the original operation with retention/uniqueness policies lasting through the full retry, replay, and recovery window.

### 12.1. Durable deduplication

A table can be used:

~~~sql
CREATE TABLE processed_compensation (
    compensation_id VARCHAR(160) PRIMARY KEY,
    resource_id VARCHAR(160) NOT NULL,
    result_state VARCHAR(50) NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL
);
~~~

This is an illustrative schema. In real code, recording `processed_compensation` and modifying the reservation must happen in the same local transaction or an equivalent atomic mechanism. Marking processed and crashing before releasing causes retries to be wrongly skipped.

### 12.2. Target state already reached

If `ReleaseReservation` already yielded `RELEASED`, a subsequent call can return `ALREADY_RELEASED` with evidence. The coordinator can treat that as completed if the resource and original intent match.

If it returns `CONSUMED` or `RESOURCE_MISMATCH`, do not treat it as success; transition to an alternative path or manual review.

## 13. Timeouts and unknown outcomes

Distinguish transport errors from business outcomes.

~~~text
Coordinator
   |
   | POST ReleaseReservation(key=K)
   v
Inventory
   | commit RELEASED
   X response lost

Coordinator sees timeout:
   Must not infer "not released".
   Query status or retry with same key K.
~~~

A handling flow:

~~~text
COMPENSATION_UNKNOWN
       |
       v
QueryOwner(resourceId/operationId)
       |
       +-- RELEASED ---------> COMPLETED
       |
       +-- RESERVED ---------> retry K if policy permits
       |
       +-- CONSUMED ---------> alternative workflow/manual review
       |
       +-- UNKNOWN/PENDING --> continue bounded reconciliation
~~~

`NOT_FOUND` does not always mean "resource never created." It can mean expired/purged or a wrong ID. Contracts must clarify these semantics.

### 13.1. Never retry a new refund on HTTP timeout

If a Payment refund committed with a lost response, resend with the same `refundId`/idempotency key and query status. Generating a new `refundId` can cause double refunds if the payment provider does not deduplicate by original intent.

## 14. Retries, backoff, and time limits

A 503 or timeout may stem from temporary downtime. Compensations should retry under strict controls:

- Max attempts or maximum duration per operation type.
- Exponential backoff with jitter so Sagas do not retry in lockstep.
- Respect `Retry-After` when meaningful.
- Rate limits/bulkheads to avoid crushing an already degraded service.
- Persist `nextRetryAt`/attempt count durably so restarts do not lose schedule state.
- Track total compensation duration against business SLAs.

Never retry infinitely on:

- Policy-rejected refunds.
- Resources already `CONSUMED` or tickets already `USED`.
- Carriers already `PICKED_UP` refusing cancellation.
- Invalid currency/amount or resource IDs not belonging to the Saga.
- Schema mismatches or permanent permission failures.

For terminal errors, switch to an alternative compensation path or `MANUAL_REVIEW`.

### 14.1. HTTP deadline differs from Saga completion deadline

Users may only wait 2 seconds on an API while a refund takes hours. Never keep an HTTP connection open across the compensation process. Return a status like `CANCELLATION_IN_PROGRESS` and a tracking ID, allowing status queries or result notifications.

~~~json
{
  "orderId": "order-729",
  "status": "CANCELLATION_IN_PROGRESS",
  "refundStatus": "PENDING",
  "trackingId": "saga-order-729"
}
~~~

## 15. Race conditions and guarded state transitions

Suppose Inventory has a `RESERVED` reservation. Two concurrent commands arrive:

~~~text
Worker A: ConfirmReservation
Worker B: ReleaseReservation
~~~

Without concurrency control, the system could both confirm and release the same stock. The owner needs transition guards by state or version.

~~~sql
UPDATE reservations
SET status = 'RELEASED',
    version = version + 1
WHERE id = :reservation_id
  AND status = 'RESERVED'
  AND version = :expected_version;
~~~

Check affected rows, reload state when 0 rows update, and handle accordingly. Zero rows does not automatically mean done: the resource may already be `CONSUMED`.

### 15.1. Late events

`PaymentAuthorized` can arrive after the Saga moves to `COMPENSATING`. If the coordinator reacts solely to the incoming event, the Order could be re-confirmed despite cancellation. Use `sagaVersion`/`expectedState` and decide based on invariants.

### 15.2. Fencing

With multiple coordinator instances or expired leases, a stale worker may send a delayed command. For high-race workflows, owners can require epoch/fencing tokens or sequence numbers to reject stale commands. The goal is preventing stale processes from altering state already decided by a newer coordinator.

## 16. Choreography and orchestration

### 16.1. Orchestration

A coordinator persists Saga progress and issues forward and compensation commands:

~~~text
             Checkout Saga Coordinator
                |       |       |
                v       v       v
           Inventory Payment Shipping
                \       |       /
                 \------v------/
                   Saga state
~~~

Pros: easy to pinpoint workflow ownership, track state and compensation criteria, retries, timeouts, and manual intervention.

Trade-off: the coordinator must remain available, persist durable state, support versioning, and be recoverable. It never has authority to directly edit other services' data.

### 16.2. Choreography

Services emit and consume events:

~~~text
OrderCreated
    -> Inventory Reserves
        -> StockReserved
            -> Payment Authorizes
                -> PaymentDeclined
                    -> Inventory Releases
                    -> Order Cancelled
~~~

No single service issues all commands, yet there must be a clear definition of **who detects stalled workflows**, triggers compensation when events go missing, aggregates outcomes, and preserves audits. Multi-branch flows become hard to observe if services listen and emit ad-hoc without a unified protocol.

### 16.3. Avoid dual compensation triggers

If both Payment and Order observe a payment failure and both emit `ReleaseStock`, idempotency stops double releases, yet the architecture should still designate who holds authority to decide compensation and how correlations bind to a Saga.

## 17. Durable Saga state and reliable command emission

A coordinator can crash right after saving `COMPENSATING` and before sending `ReleaseReservation`. Conversely, it can send the command successfully without recording that it sent it.

A common approach is the **transactional outbox**:

~~~text
Local transaction at Coordinator:
    update Saga -> COMPENSATING
    insert outbox command -> ReleaseReservation(key=K)
COMMIT

Dispatcher -> Inventory
Inventory handles idempotently
Inventory emits response/event
Coordinator updates Saga state
~~~

Outbox ensures state and message intent are committed in the same local transaction. It does not guarantee at-most-once command delivery; the dispatcher may retry, so consumers must deduplicate or execute idempotently.

### 17.1. Inbox and handled-operation records

Inventory can store `commandId` and the processing outcome in the same local transaction as the reservation update. On duplicate messages, return the stored result or current state per contract.

### 17.2. Correlation metadata

Include:

- `sagaId`, `stepId`, and `compensationId`.
- `originalOperationId` and `resourceId`.
- `causationId`, `eventId`, and `schemaVersion` when over a broker.
- `aggregateVersion`/`expectedState` or fencing token when required.
- Meaningful `ReasonCode` and trace context.

Do not include full customer data or secrets in messages merely for debugging convenience. Protect payload privacy and audit retention.

## 18. Business-meaningful compensation APIs

An API should express the action clearly:

~~~http
POST /inventory/reservations/res-729/release
Idempotency-Key: saga-729-release-v1
Content-Type: application/json

{
  "orderId": "order-729",
  "reason": "PAYMENT_DECLINED"
}
~~~

Response:

~~~json
{
  "reservationId": "res-729",
  "state": "RELEASED",
  "operationId": "release-op-729"
}
~~~

Document clearly:

| Outcome | What should the Coordinator do? |
| --- | --- |
| RELEASED | Mark compensation completed |
| ALREADY_RELEASED | Complete if operation/resource match |
| ACCEPTED/PENDING | Track progress, do not mark done |
| TEMPORARILY_UNAVAILABLE | Bounded retry with same key |
| CONSUMED/TOO_LATE | Pivot to alternative path or manual review |
| NOT_FOUND | Verify contract semantics and original operation |
| UNKNOWN | Query status/reconcile, do not guess |
| WRONG_OWNER/INVALID_STATE | Do not blindly retry; fix state or investigate |

Authenticate callers and verify resource ownership; never let a forged Saga release resources or refund another user's transaction.

## 19. Java example: compensation interfaces and outcomes

~~~java
public record ReleaseReservationCommand(
    String sagaId,
    String compensationId,
    String orderId,
    String reservationId,
    String reason
) {}

public enum CompensationState {
    COMPLETED,
    PENDING,
    RETRYABLE_FAILURE,
    REQUIRES_ALTERNATIVE,
    MANUAL_REVIEW
}

public record CompensationOutcome(
    CompensationState state,
    String operationId,
    String explanation
) {}
~~~

Gateway interface:

~~~java
public interface InventoryCompensationGateway {
    CompensationOutcome releaseReservation(
        ReleaseReservationCommand command
    );

    CompensationOutcome queryReleaseStatus(
        String compensationId
    );
}
~~~

Illustrative coordinator (application-layer pseudocode):

~~~java
public void resumeCompensation(Saga saga) {
    if (!saga.isCompensating()) return;

    var cmd = new ReleaseReservationCommand(
        saga.id(),
        saga.releaseCompensationId(),
        saga.orderId(),
        saga.reservationId(),
        "PAYMENT_DECLINED"
    );

    var outcome = inventory.releaseReservation(cmd);

    switch (outcome.state()) {
        case COMPLETED -> saga.markInventoryReleased();
        case PENDING -> saga.scheduleStatusCheck(outcome.operationId());
        case RETRYABLE_FAILURE -> saga.retryLaterWithSameKey();
        case REQUIRES_ALTERNATIVE -> saga.openAlternativeWorkflow();
        case MANUAL_REVIEW -> saga.flagForOperations();
    }

    sagaStore.saveWithExpectedVersion(saga);
}
~~~

This is structural illustration code, not production-ready implementation. Production requires transactions/outbox when persisting state and emitting commands, crash recovery, concurrency control, authorization checks, timeouts, retries, and integration tests. Never treat calling release over the network followed by saving state as atomic.

## 20. Invoice and accounting compensations

Financial transactions typically require documentary trails and compliance rules. An issued invoice cannot be treated like deleting an unpublished draft.

States may look like:

~~~text
DRAFT -> ISSUED -> ADJUSTMENT_REQUIRED -> ADJUSTED
   |       |
  VOID    (accounting entry or adjustment document
           per applicable regulations)
~~~

Compensations may be `VoidDraft`, `CreateCreditNote`, `IssueAdjustmentDocument`, or posting a ledger entry; there is no universal `DELETE` for every document type. Because tax laws and accounting standards vary by jurisdiction and industry, the Billing service must own specific policies and stay aligned with current regulations.

## 21. Unexecutable compensations: forward recovery

When a side effect has passed the point of direct reversal, design forward steps to resolve it:

- Goods `IN_TRANSIT` → `RequestIntercept` or Return Merchandise Authorization.
- Ticket `USED` → handle claim/refund per policy, never pretend to revoke usage.
- Email `DELIVERED` → `SendCorrection`, never delete records and act as if unsent.
- Funds `SETTLED` → Refund or adjustment, not an authorization void.
- Resource consumed → revoke remaining access and adjust obligations/credits appropriately.

This may incur costs or wait on human action. The architectural goal is **transparency about outstanding obligations** and driving the system to a compliant outcome, not creating an illusion of all-or-nothing.

## 22. When to keep a local transaction instead of using a Saga?

If two tables jointly protect an immediate invariant—such as `StockBalance` and `Reservation`—splitting them into two microservices and forcing a Saga to compensate back and forth makes the problem harder. Keeping them under the same Inventory owner/transaction may be better.

Ask yourself:

1. Which invariant requires an atomic commit across these actions?
2. Can they live inside the same bounded context?
3. Could a network glitch between the two parts cause overselling/overcharging?
4. Is there a valid, acceptable business compensation?
5. Can the process transition to `PENDING` without breaking user promises?
6. Is the cost of a workflow engine, observability, and reconciliation worth the gain in independent deployability/scaling?

Sagas fit when local transactions belong to distinct business capabilities whose ownership cannot or should not be merged, and the business process supports partial progress via explicit states.

## 23. Observability and operating compensations

A Saga can compensate long after the initial HTTP request ended, so dedicated metrics/audits are essential:

| Category | Information | Value |
| --- | --- | --- |
| Saga lifecycle | `STARTED`, `COMPLETED`, `COMPENSATING`, `COMPENSATED` | Know where workflows actually sit |
| Duration | Saga age, `PENDING` compensation age | Detect stalls |
| Attempts | Retry count, `nextRetryAt`, last error | Control retries |
| Unknown outcome | Undetermined operations | Trigger reconciliation |
| Terminal errors | `TOO_LATE`, `POLICY_REJECTED`, `INVALID_STATE` | Select alternative path |
| Payment | Capture/refund amounts, pending refunds | Prevent duplicate refunds/charges |
| Inventory | Stuck reservations, release rate | Protect held stock |
| Event pipeline | Outbox backlog, consumer lag, DLQ | Spot stuck messages |
| Manual review | Open cases, age, SLA | Ensure ownership |
| Customer impact | Delayed refunds, delayed cancellations | Transparent communication |

Link logs/traces via `sagaId`, `operationId`, and `causationId`. Do not attach `orderId`, `paymentId`, or emails directly as unbounded-cardinality metric labels. Audit records require access control, PII masking, and appropriate retention.

### 23.1. Reconciliation is essential

Scan overdue Sagas:

~~~text
Scheduler:
    Find Saga WHERE state IN (COMPENSATING, UNKNOWN)
       AND next_check_at <= now
    -> Query Inventory/Payment/Shipping by operation ID
    -> Update state with version guard
    -> Retry/alternative/manual review
~~~

Never create a new compensation command with a new key simply because the previous worker timed out. Look up the outcome and reuse the original intent.

## 24. Manual intervention does not mean bypassing principles

Some cases require an operator to confirm carrier pickup, payment settlement, or customer receipt. Manual workflows should include:

- List of completed forward/compensation steps.
- Operation IDs and verification evidence.
- Latest authoritative source states.
- Attempts, errors, and retry schedules.
- Domain-specific command choices with permission checks.
- Audit of who decided, when, and why.
- Alerts for remaining unresolved obligations.
- Protection against an automated worker retrying after an operator already compensated differently.

Operators should not edit stock quantities directly or issue fresh refunds via raw SQL while a compensation is still `PENDING`. Use admin APIs with idempotency and state guards to prevent double effects.

## 25. Step-by-step design process

### Step 1 — Define final commitments

For example: on checkout failure, never hold stock indefinitely, never double-charge, inform customers accurately, and ensure valid refund procedures.

### Step 2 — List forward steps and transaction owners

For each step, document the command, owning service, resource ID, commit timing, intermediate states, and success evidence.

### Step 3 — Classify reversibility

Compensatable, retryable, pivot, or irreversible. Define time limits, state preconditions, and costs.

### Step 4 — Choose compensations by business semantics

`ReleaseReservation`, `VoidAuthorization`, `RefundCapture`, `CancelShipment`, `RequestReturn`, `RevokeTicket`, or `SendCorrection`.

### Step 5 — Design the state machine

Include `PENDING`, `COMPLETED`, `UNKNOWN`, `COMPENSATING`, `COMPENSATED`, `MANUAL_REVIEW`, and allowed transitions. Avoid boolean success flags for long-running work.

### Step 6 — Design idempotency/correlation

Stable per-step keys, operation status queries, durable deduplication, and version/fencing guards where races exist.

### Step 7 — Choose ordering and parallelism

Follow the business dependency graph, not blind reversal. Parallelize only where invariants remain intact.

### Step 8 — Choose orchestration/choreography

Designate the owner of the final decision, wait limits, and responsibility for detecting stuck workflows.

### Step 9 — Persist state and emit commands reliably

Use transactional outbox/inbox or a workflow engine with equivalent semantics. Accept duplicates and handle idempotently.

### Step 10 — Design retries, reconciliation, and manual review

Separate transient errors from terminal business errors, with runbooks when compensation is impossible.

### Step 11 — Design user-visible statuses

`CANCELLING` differs from `CANCELLED`; `REFUND_PENDING` differs from `REFUNDED`; an `ACCEPTED` response differs from a `COMPLETED` operation.

### Step 12 — Test under network and downstream faults

Include lost response after commit, duplicates, out-of-order events, crash/restart, concurrent confirm/release, pivots, and manual operations.

## 26. Practice exercise: event ticket booking

A workflow:

~~~text
T1 HoldSeat
T2 AuthorizePayment
T3 IssueTicket
T4 CapturePayment
T5 SendTicketEmail
T6 Ticket scanned at gate
~~~

**Exercise 1:** Build a forward/compensation table. For T2, use Void or Refund? What changes after T4? Can T5 and T6 be reversed?

**Exercise 2:** T3 fails after T2 succeeds. Design the ordering of `VoidAuthorization` and `ReleaseSeatHold`, stable keys, and displayed booking status.

**Exercise 3:** T4 capture succeeds, but the response is lost. Where should the coordinator query, how should `UNKNOWN` be handled, and when is a refund appropriate?

**Exercise 4:** A ticket is `ISSUED` and a revoke command is in flight; concurrently, the check-in scanner reports `USED`. Design state guards so revoke never falsely reports success.

**Exercise 5:** A user buys three tickets and then cancels one. Design partial refunds, amounts, ticket entitlements, and protections against duplicate refunds.

**Exercise 6:** An external payment provider stops responding for 24 hours. Define retry policy, escalation, dashboards, customer communication, and reconciliation.

Expected deliverables: state diagram, compensation command table, contract IDs, retry/non-retry rules, recovery plan, and test plan.

## 27. Critical test scenarios

### 27.1. Forward commit, response lost

Inventory reserved, but the coordinator times out. Verify the system queries status before deciding to release.

### 27.2. Compensation commit, response lost

`ReleaseReservation` committed, response lost. Retrying with the same key must not increment stock again.

### 27.3. Duplicate command

Two workers receive the same `ReleaseReservation`. Unique operation IDs and state transition guards apply the effect only once.

### 27.4. Out-of-order event

`PaymentAuthorized` arrives while the Saga is `COMPENSATING`. Prevent transitioning Order back to `CONFIRMED` against policy.

### 27.5. Confirm vs. release race

One worker runs `ConfirmReservation` while another runs `ReleaseReservation` concurrently. Verify only one transition commits.

### 27.6. Pivot already occurred

Shipment `PICKED_UP`. `CancelShipment` is rejected; workflow opens Return/Intercept instead of marking compensation succeeded.

### 27.7. Partial refund

Two concurrent refund requests arrive. Total refunded must not exceed allowed amount; idempotency binds properly to each intent.

### 27.8. Coordinator restart

Crash between saving state and dispatching compensation. Outbox recovers without losing the command, even if delivered twice.

### 27.9. Broker outage

Events or results are delayed. Coordinator keeps recognizing `PENDING`/`UNKNOWN`, never prematurely assuming permanent failure.

### 27.10. Manual vs. automatic retry

An operator processes a compensation while a scheduled retry fires. Both use state guards/idempotency so no double effect occurs.

### 27.11. Retry storm

Thousands of Sagas fail simultaneously during a Payment outage. Retries use backoff, jitter, and rate limits to avoid taking down other services.

### 27.12. User-facing correctness

Customers see "refund in progress" while Payment is `PENDING`; only upon `REFUNDED` evidence does the UI show completion.

## 28. Common mistakes

### Mistake 1 — Compensation is a reverse SQL statement

False. It must evaluate the current resource, state, and invariants. Never overwrite data using an old snapshot.

### Mistake 2 — `DELETE` record equals business undo

False. Deleting ledger/invoice/shipment rows does not erase external impacts. Reversals, refunds, returns, or corrections are needed.

### Mistake 3 — Timeout means transaction failed

False. The server may have committed. Query by operation ID and use idempotency.

### Mistake 4 — Every step has a Cancel command regardless of state

False. A picked-up shipment or used ticket can no longer be directly cancelled.

### Mistake 5 — Compensation runs only once

False. Networks, brokers, and coordinators can duplicate deliveries; compensations must be idempotent and durable.

### Mistake 6 — Having an outbox gives system-wide exactly-once

False. Outbox guarantees publish intent alongside the local transaction; duplicate deliveries still require handling.

### Mistake 7 — Mechanical reverse ordering

False. The business dependency graph determines ordering and parallelization eligibility.

### Mistake 8 — Refund means deleting charge history

False. Captures and refunds carry distinct history, fees, settlement, and obligations.

### Mistake 9 — Retrying a permanent error infinitely

False. Switch to an alternative workflow or manual review.

### Mistake 10 — Marking `CANCELLED` before obligations finish

False. Separate requested/processing/completed states and communicate honestly with users.

### Mistake 11 — Splitting every invariant across microservices and patching with Sagas

False. Atomic invariants may belong inside a single owner/transaction; Sagas do not replace proper boundary design.

## 29. Pre-production checklist

| Question | Required Answer |
| --- | --- |
| Did the forward step commit? | Evidence / operation status |
| Who is the owner? | Service and transaction boundary |
| What does compensation mean? | Release, void, refund, return, correction |
| What state preconditions apply? | State guards, expiry, policy |
| Is there a pivot? | Point of no direct reversal |
| Are resource IDs stable? | Original operation/resource reference |
| Is compensation idempotent? | Durable keys and deduplication |
| How are unknown outcomes handled? | Status queries and reconciliation |
| Are retries bounded? | Backoff, jitter, terminal errors |
| Are races/out-of-order handled? | Versions, optimistic locking, fencing |
| Does the Saga have an owner? | Orchestrator/choreography responsibility |
| Are state/messages durable? | Outbox, inbox, or workflow engine |
| Is the UI honest? | `PENDING` distinct from `COMPLETED` |
| Is manual recovery ready? | Roles, actions, audits, and SLAs |
| Are metrics/tests in place? | Pending, retries, refunds, fault injection |

## 30. Self-check questions

1. Why is compensation not the same as transaction rollback?
2. How does compensation differ from "reverting to an old snapshot"?
3. Why must you not `SET` inventory quantity back to its pre-reservation value?
4. When do you use `VoidAuthorization` vs. `RefundCapture`?
5. Why can a sent email not be compensated by `DELETE` notification?
6. How does a pivot transaction change failure handling?
7. If Payment capture times out, can you conclude no funds were collected?
8. Which IDs must be persisted to retry compensation safely?
9. Why is generating a new idempotency key per retry dangerous?
10. How can a late event break a state machine?
11. When two workers release a reservation concurrently, how must concurrency be controlled?
12. Why must a `PENDING` refund never display as `REFUNDED`?
13. What problem does Outbox solve, and what does it not solve?
14. Must compensations always execute in exact reverse order?
15. When a compensation is permanently rejected by policy, how should the system respond?
16. Which cases should stay in a local transaction rather than using a Saga?
17. Which metrics indicate Sagas are stuck?
18. Why must manual interventions go through idempotent commands rather than direct SQL?
19. Why is recovering delivered goods a return business process rather than a rollback?
20. Can business consistency be achieved while capture/refund history and sent notifications remain?

## 31. Summary

- **Compensation is a new business command**, not a remote SQL rollback or history erasure.
- **Design around invariants, state machines, and original resources.** `ReleaseReservation`, `VoidAuthorization`, `RefundCapture`, and `RequestReturn` are not interchangeable operations.
- **Not all side effects are reversible.** After a pivot, forward recovery, corrections, or manual review are needed.
- **Timeouts do not prove the server failed to commit.** Query status/reconcile before concluding, and reuse stable idempotency keys.
- **Compensations can also fail**; bounded retries, terminal-error handling, and escalation are necessary.
- **Compensation ordering follows business dependencies**, often reversing completed steps, though never mechanically.
- **Use outbox/inbox or equivalent durable mechanisms** so crash recovery preserves progress while handling duplicates.
- **Protect against races and late events** with expected states, versions/fencing, and clear ownership.
- **Distinguish user-visible statuses:** cancellation requested differs from cancelled; refund pending differs from refunded.
- **Observe and test real failure modes**: duplicates, lost responses, coordinator restarts, payment uncertainty, shipments too late to cancel, and manual conflicts.

**Closing question:** Once Payment has collected funds, Shipping has received the parcel, and a confirmation email has gone out, what must your system do if the customer requests cancellation? A sound design answers with policy-compliant refunds, returns, or corrections backed by evidence and trackable states—never with "just roll everything back."

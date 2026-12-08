# Recovery and Reconciliation on Partial Workflow Failure

In a system with multiple Bounded Contexts, a business workflow may need to coordinate multiple services and multiple databases. For example, confirming an order may reserve inventory, authorize payment, create a delivery request, and send notifications. Each context owns its own data and transactions. If one step succeeds and the next fails, no single database rollback command can undo the entire workflow.

Domain-Driven Design (DDD) requires each context to protect the invariants within its ownership boundary. When a workflow spans multiple contexts, teams must model intermediate states, compensating actions, retries, idempotency, and reconciliation. **Recovery** moves a workflow from an error or unknown-outcome state to a state where it can safely continue or terminate. **Reconciliation** compares states and evidence across systems to detect, explain, and resolve discrepancies.

The goal is to ensure the system can resume after process crashes, timeouts, duplicate messages, provider outages, or human errors—while retaining sufficient audit trails to know what happened and what action to take next.

## 1. Why Can a Cross-Context Workflow Partially Fail?

Suppose a customer places an order. The workflow includes:

1. Sales creates the order in `PENDING` status.
2. Inventory reserves stock quantities.
3. Payment authorizes payment.
4. Shipping creates a delivery request.
5. Sales transitions the order to `CONFIRMED`.

Each step may commit in its context's own database. If Inventory reserved stock and Payment authorized funds, yet Shipping fails to create a shipment, the workflow is in a partially succeeded state.

Common causes include:

- A service or database stops after a local transaction committed.
- An upstream request times out; the caller does not know whether the operation committed.
- A message is sent, but the publisher receives no confirmation, triggering a resend.
- A consumer processes successfully, but stops before acknowledging the message.
- An external provider responds slowly or returns an ambiguous outcome.
- A step is rejected because business state changed in the meantime.
- Compensation fails or completes only partially.
- Data between two contexts updates at different times.
- Operations staff edit data directly without updating the associated workflow.

### 1.1. Do Not Equate Timeouts with Failure

A timeout only means the caller did not receive a response within the expected window. It does not prove the operation on the receiving side never occurred.

For instance, Payment successfully authorized a transaction, but the response was lost on the network. If Sales treats the timeout as a confirmed failure and sends a new authorization request with a different identifier, the customer could have funds held twice.

Therefore, distinguish the observed outcomes:

| Observed Outcome | Meaning | Appropriate Action |
|---|---|---|
| Confirmed success | Receiver confirms operation completed | Record outcome and advance workflow |
| Business rejection | Receiver understood request and rejected per rules | Take rejection or compensation branch |
| Clear technical failure before processing | Evidence exists that operation was not executed | Can retry according to policy |
| Timeout / connection reset | Unknown whether operation committed | Query by operation ID or retry idempotently |
| Invalid / uninterpretable response | Business outcome cannot be determined | Hold unknown state, investigate, or reconcile |

Do not flip an `UNKNOWN` status to `FAILED` merely because a timeout elapsed. Unknown-outcome states must be persisted and handled as a distinct situation.

## 2. Local Consistency and Cross-Context Consistency

Each Bounded Context should protect its data and invariants with local transactions. For instance, Inventory can update available quantity and create a reservation in the same database transaction. Payment can persist authorization state along with an outbox record in Payment's transaction.

When a workflow spans multiple contexts, overall behavior typically achieves **eventual consistency**: contexts may temporarily observe differing states, while workflows and recovery mechanisms bring them into compatible states per business rules.

```mermaid
flowchart LR
    subgraph SALES[Sales Context]
        O[Order: PENDING]
    end
    subgraph INVENTORY[Inventory Context]
        R[Reservation: HELD]
    end
    subgraph PAYMENT[Payment Context]
        P[Payment: AUTHORIZED]
    end
    subgraph SHIPPING[Shipping Context]
        S[Shipment: NOT_CREATED]
    end
    O --> R
    R --> P
    P --> S
```

The diagram illustrates a snapshot mid-workflow. This state is not necessarily wrong: the order may simply be awaiting the Shipping step. It only becomes a problem requiring intervention if the workflow cannot proceed, exceeds its deadline, or threatens a business invariant.

### 2.1. Eventual Consistency Does Not Mean Accepting Corrupt Data

Certain intermediate states are allowed to exist, such as `PAYMENT_PENDING` or `INVENTORY_RESERVED`. However, you must define:

- Which intermediate states are permitted?
- How long can they remain at most?
- Which resources are held and when do they expire?
- What conditions permit transitioning to the next step?
- When is compensation or operational intervention required?
- What state do users see while waiting?

Without answers to these questions, eventual consistency easily becomes an excuse to ignore lingering discrepancies.

### 2.2. Each Context Is the Authoritative Source for Its Data

Sales owns sales order status; Inventory owns stock levels and reservations; Payment owns payment transaction status; Shipping owns shipments and delivery progress. Sales can keep a copy of payment status for display, but that copy should not be treated as authoritative to mutate Payment data.

During reconciliation, determine the authoritative source for each event and data field. Do not take whichever system has the newest timestamp and overwrite all other systems.

## 3. Modeling a Recoverable Workflow

A multi-step workflow needs a stable identifier and durable state to resume after process restarts.

For example, `OrderFulfillmentProcess` or `OrderSaga` may persist:

- `processId` or `orderId` as the workflow identifier.
- Current status.
- Completed steps and their outcomes.
- Operation IDs for reservation, payment authorization, and shipment.
- Start time, deadline, and most recent retry time.
- Last failure and attempt count.
- Compensations requested or completed.
- Correlation ID for cross-context tracing.

Do not store only the order's final status and guess earlier steps. When a step fails, the system must know exactly which reservation was created, which transaction was authorized, and which compensations remain outstanding.

### 3.1. Illustrative Workflow States

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> INVENTORY_HELD: InventoryReserved
    PENDING --> FAILED: InventoryRejected
    INVENTORY_HELD --> PAYMENT_AUTHORIZED: PaymentAuthorized
    INVENTORY_HELD --> COMPENSATING: PaymentRejected
    PAYMENT_AUTHORIZED --> SHIPMENT_CREATED: ShipmentCreated
    PAYMENT_AUTHORIZED --> COMPENSATING: ShipmentRejected
    SHIPMENT_CREATED --> COMPLETED: OrderConfirmed
    COMPENSATING --> COMPENSATED: All compensations complete
    COMPENSATING --> RECOVERY_REQUIRED: Compensation failed
    RECOVERY_REQUIRED --> COMPENSATING: Retry / operator action
    COMPENSATED --> [*]
    COMPLETED --> [*]
    FAILED --> [*]
```

State names and transitions must reflect actual business behavior. `RECOVERY_REQUIRED` is not a normal terminal state; it signals the workflow requires controlled retries or intervention.

### 3.2. Process Manager or Saga Coordinator

A **Saga/Process Manager** can coordinate a sequence of local transactions. It receives outcomes from each context, updates workflow state, and decides the next step.

Sagas can follow two styles:

- **Orchestration:** a coordinator sends commands to contexts and tracks outcomes. Control flow is centralized and overall status is easy to inspect, though the coordinator must be built durably.
- **Choreography:** contexts react to each other's domain/integration events. Less reliance on a central coordinator, though dependency flows can become hard to trace as steps grow.

Choose based on complexity and observability. For workflows with many branches, timeouts, compensations, and explicit operational requirements, orchestration usually makes progress easier to see. Choreography suits simple reaction chains with minimal need for centralized coordination.

## 4. Compensation: Business Actions to Offset Committed Effects

In a database transaction, rollback undoes uncommitted changes. In a Saga, a step committed in another context cannot be rolled back by the coordinator's local transaction. Instead, the system executes a **compensating action**.

Examples:

| Executed Step | Possible Corresponding Compensation |
|---|---|
| Reserve stock in Inventory | Cancel reservation and return quantity to available |
| Authorize payment | Void authorization if supported by provider |
| Capture funds | Create refund, potentially as a new financial transaction |
| Create uncollected shipment | Cancel shipment request |
| Send confirmation email | May send a correction notice; cannot recall sent email |

Compensation does not necessarily return the system to the exact prior historical state. For instance, a refund is a new transaction with an audit trail; a sent email cannot vanish. Compensation moves the business to a policy-acceptable state.

### 4.1. Define Compensation Before Implementing the Forward Step

For each step in the workflow, answer:

- Is this step reversible?
- What is the compensating action and which context owns it?
- Can the compensation fail or be delayed?
- Is there a time limit on compensating?
- If the step progressed too far, is a different workflow required instead of cancellation?
- Who is responsible when automatic compensation fails?

For example, a shipment handed over to a carrier may no longer be cancellable. In that case, the workflow must request a recall or handle a return rather than calling `cancelShipment()` and assuming success.

### 4.2. Compensation Must Be Idempotent

A compensation may be sent multiple times due to timeouts or worker restarts. `ReleaseInventoryReservation` needs `reservationId` and must transition `HELD` to `RELEASED` only once. If the reservation was already released, repeated calls should return an already-completed outcome rather than adjusting stock a second time.

Pseudo-code example:

```java
public ReleaseResult release(ReservationId id) {
    Reservation reservation = reservations.findById(id)
        .orElseThrow(() -> new ReservationNotFoundException(id));

    if (reservation.status() == ReservationStatus.RELEASED) {
        return ReleaseResult.alreadyReleased(id);
    }
    if (reservation.status() != ReservationStatus.HELD) {
        return ReleaseResult.notReleasable(id, reservation.status());
    }

    reservation.release();
    inventoryRepository.restoreAvailable(reservation.sku(), reservation.quantity());
    reservations.save(reservation);
    return ReleaseResult.released(id);
}
```

In a real implementation, changing reservation status and inventory quantities must share the same local transaction or be protected by an equivalent mechanism. The pseudo-code conveys intent rather than replacing atomicity and concurrency design.

### 4.3. Compensation May Need Further Compensation or Recovery

A refund may be declined or the payment provider may fail to respond. Do not treat compensation errors as an excuse to erase traces or mark the workflow complete. Record `COMPENSATION_PENDING` or `RECOVERY_REQUIRED`, store the operation ID, and schedule retries/reconciliation.

## 5. Outbox and Inbox: Ensuring Messages Are Neither Lost Nor Processed Twice

A common failure occurs when a database update commits while publishing the event fails, or publishing succeeds and the database transaction rolls back. Database and message broker operations usually do not share an atomic transaction.

### 5.1. Transactional Outbox

Outbox writes business changes and outgoing events within the same local transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE id = :order_id;

INSERT INTO outbox_event (
    event_id, aggregate_id, event_type, payload, occurred_at
) VALUES (
    :event_id, :order_id, 'OrderConfirmed', :payload, CURRENT_TIMESTAMP
);

COMMIT;
```

A publisher reads unsent outbox records, publishes to the broker, and marks them sent. If the publisher crashes after the broker receives the message but before marking the outbox, the message may be resent. Thus, outbox typically provides at-least-once delivery rather than guaranteeing consumers receive a message strictly once.

### 5.2. Consumer-Side Inbox and Deduplication

Consumers can receive the same event multiple times. An inbox or processed-message table stores processed `eventId` values with a unique constraint. The consumer records the processed event in the same transaction as its domain changes.

```text
BEGIN
  INSERT INTO inbox(event_id, received_at)
  if unique conflict: event already processed, exit safely
  apply domain behavior
  save aggregate and next outbox event if any
COMMIT
ACK message
```

If the consumer commits successfully and stops before ACK, the broker may redeliver. The inbox recognizes the duplicate event on the next attempt and prevents repeating side effects.

### 5.3. Idempotency Keys for Commands and External APIs

For commands such as `AuthorizePayment`, use a stable operation ID—such as `paymentAuthorizationId` or an idempotency key tied to the order/process. When retrying, send the exact same key and logical payload.

If the same key arrives with a different payload, the system should reject or flag a conflict rather than treating it as the same operation. Define key uniqueness scope, retention window, and how prior outcomes are retrieved.

Idempotency must be enforced where the side effect executes. Storing a key only inside the coordinator without enforcing it at the Payment provider/adapter is insufficient to stop duplicate execution at the provider.

## 6. Retries: Retrying the Right Work at the Right Time

Retries fit when failures are likely transient and operations can execute safely multiple times. Not every failure should be retried.

### 6.1. Classify Errors Before Retrying

| Error Type | Example | Usually Appropriate Action |
|---|---|---|
| Transient technical failure | Connection reset, 503, broker unavailable | Retry with backoff and bounds |
| Throttling | HTTP 429, quota exceeded | Honor `Retry-After`, slow down |
| Business rejection | Out of stock, insufficient credit limit | Do not retry same input infinitely; take business branch |
| Permanent contract/data error | Invalid schema, unsupported currency | Quarantine/DLQ and fix data or contract |
| Unknown outcome | Timeout after sending command | Query by operation ID or retry idempotently |
| Concurrency conflict | Optimistic lock conflict | Reload state and re-evaluate business rules; bounded retry |

### 6.2. Exponential Backoff and Jitter

Immediate continuous retries can overwhelm an upstream dependency while it is recovering. Exponential backoff increases the wait interval after each attempt; jitter adds randomized offset so multiple workers do not retry in lockstep.

Illustrative configuration:

```text
attempt 1: 1 second
attempt 2: 2 seconds
attempt 3: 4 seconds
attempt 4: 8 seconds
maximum attempts: 5
```

Real parameters depend on SLAs, timeouts, business deadlines, and dependency capacity. Use full jitter or equal jitter; avoid fixed retry schedules synchronized across all clients.

### 6.3. Retries Must Have Deadlines

A reservation may only hold for 15 minutes; retrying shipment creation for 2 hours makes no sense once the order expires. Every workflow should have a deadline or expiry policy. When a deadline expires, transition to compensation or a recovery queue per policy.

Do not let infinite retries consume resources, build queues, and mask chronic errors.

### 6.4. Circuit Breakers Do Not Replace Recovery

A circuit breaker temporarily halts calls to a failing dependency to protect the system and let the dependency recover. It does not determine whether a prior command succeeded, compensate side effects, or reconcile data. Pair circuit breakers with operation IDs, durable workflow state, and retry policies.

## 7. What Is Reconciliation and When Is It Needed?

**Reconciliation** is the process of comparing states, records, or outcomes across related systems to detect discrepancies and determine corrective actions.

Reconciliation is needed when:

- An API timeout leaves an operation's outcome unknown.
- A message lands in dead-letter or goes unprocessed by consumers.
- A workflow stays in a waiting state too long.
- Compensation fails.
- A provider sends callbacks late or multiple times.
- Internal records and provider statements disagree.
- Manual edits or batch imports occurred outside the standard workflow.

Reconciliation should not be a blind statement forcing statuses to match. It must identify which data is the authoritative source, what the discrepancy means, and which actions are permitted.

### 7.1. Choosing the Authoritative Source per Data Domain

Examples:

| Data to Reconcile | Typical Authoritative Source |
|---|---|
| Reservation status and reserved quantity | Inventory Context |
| Authorization, capture, refund | Payment Context or official evidence from payment provider per ownership model |
| Shipment, tracking, and delivery outcome | Shipping Context / verified carrier evidence |
| Sales order status and customer commitments | Sales Context |
| Overall workflow state | Saga/Process Manager, based on confirmed outcomes from each context |

Authoritative sources must be defined in design. For example, Payment Context owns internal payment records, yet when reconciling transactions against a provider, the provider's settlement statement or lookup API may serve as external evidence to reconcile against. Do not overwrite internal data solely from an unverified callback.

### 7.2. Common Types of Discrepancies

- **Missing record:** provider has a transaction, but the internal system has no matching record.
- **Orphan record:** internal system has an operation, yet the provider cannot find it.
- **Status mismatch:** one side reports `CAPTURED`, the other still shows `AUTHORIZED`.
- **Amount mismatch:** amounts or currencies differ.
- **Duplicate operation:** a single intent produced multiple transactions.
- **Stale projection:** a read model has not received recent events.
- **Incomplete compensation:** reservation was released, yet the workflow never recorded it; or vice versa.
- **Unprocessed message:** an event sits in the DLQ or incomplete in the inbox.

### 7.3. Automated vs. Manual Reconciliation

Automated reconciliation suits discrepancies with clear repair rules and low risk—for example, updating a projection from confirmed events or retrying a safe status query.

Manual reconciliation fits when:

- Multiple valid outcomes exist and an authorized person must choose.
- Monetary amounts are high or financial actions are not easily reversible.
- Evidence from sources conflicts.
- No authoritative source can be determined.
- Compensation could affect customer entitlements.

Manual actions must record the operator, reason, timestamp, before/after data, and approvals if required. Do not edit the database directly without creating an audit trail.

## 8. Designing a Reconciliation Workflow

A reconciliation job typically follows these steps:

1. **Select scope:** time window, tenant, provider, operation type, or workflow states to inspect.
2. **Collect data:** retrieve internal records and external evidence via APIs/files/statements.
3. **Normalize:** standardize currencies, timezones, references, statuses, and formats.
4. **Match:** pair using operation ID, provider reference, order ID, or defined composite business keys.
5. **Classify discrepancies:** missing, duplicate, status mismatch, amount mismatch, or stale state.
6. **Evaluate action:** retry query, replay event, trigger compensation, update projection, or escalate for review.
7. **Execute under control:** every action carries an idempotency key, authorization check, and bounds.
8. **Record outcome:** store report, audit, correlation ID, and resolution status.
9. **Track exceptions:** route unresolved cases to an operational queue.

Do not match solely by customer name or nearby timestamps when stable identifiers exist. Multiple transactions can share the exact same amount and timestamp.

### 8.1. Reconciliation Reports

A reconciliation record may contain:

```text
reconciliationRunId
sourceSystem
targetSystem
periodStart / periodEnd
internalOperationId
externalReference
internalStatus / externalStatus
internalAmount / externalAmount / currency
discrepancyType
resolutionAction
resolutionStatus
resolvedBy / resolvedAt
correlationId
```

Saving reports lets operations teams see what was compared and why the system executed a corrective action. For sensitive data, store only required fields and apply appropriate access/retention policies.

## 9. End-to-End Example: Ordering, Inventory, Payment, and Shipping

Suppose an order is worth 2,000,000 VND. The workflow involves Sales, Inventory, Payment, and Shipping.

### 9.1. Happy Path

```mermaid
sequenceDiagram
    participant S as Sales
    participant I as Inventory
    participant P as Payment
    participant H as Shipping
    S->>I: ReserveStock(orderId, reservationId)
    I-->>S: InventoryReserved
    S->>P: AuthorizePayment(orderId, paymentOperationId)
    P-->>S: PaymentAuthorized
    S->>H: CreateShipment(orderId, shipmentRequestId)
    H-->>S: ShipmentCreated
    S->>S: Order -> CONFIRMED
```

Each command carries a stable operation ID; each context persists local state and emits results via events or responses. Sales updates overall state based on confirmed outcomes.

### 9.2. Shipping Rejects After Payment Was Authorized

Suppose Shipping rejects because the delivery address is outside the service area. The Saga can:

1. Mark workflow `COMPENSATING`.
2. Send `VoidPaymentAuthorization` to Payment using the operation ID tied to the original authorization.
3. Send `ReleaseInventoryReservation` to Inventory using the reservation ID.
4. Wait for each compensation outcome.
5. Once both complete, transition the order to `FAILED` or `CANCELLED` in Sales's ubiquitous language.
6. If either compensation fails, transition to `RECOVERY_REQUIRED`, retain evidence, and schedule retries/reconciliation.

```mermaid
flowchart TD
    A[Shipment rejected] --> B[Workflow: COMPENSATING]
    B --> C[Void payment authorization]
    B --> D[Release inventory reservation]
    C --> E{Payment void confirmed?}
    D --> F{Inventory release confirmed?}
    E -->|Yes| G[Record payment compensated]
    E -->|No / Unknown| H[Recovery required]
    F -->|Yes| I[Record inventory compensated]
    F -->|No / Unknown| H
    G --> J{All compensations complete?}
    I --> J
    J -->|Yes| K[Order cancellation/failure complete]
    J -->|No| H
    H --> L[Retry or reconciliation]
```

### 9.3. Timeout When Voiding Payment

If Payment does not respond, Sales cannot conclude whether the authorization still stands or was voided. The workflow saves `paymentCompensationStatus = UNKNOWN` and retains the operation ID. A recovery worker queries status by provider reference or retries with the same idempotency key.

- If the provider confirms void succeeded, record compensation complete.
- If the provider confirms authorization is still active, resend void per policy.
- If the provider reports authorization was already captured, that is a different state; trigger a refund workflow or appropriate financial handling.
- If the provider still cannot determine status, route to reconciliation/manual review.

Do not send a brand-new payment request to "fix" an unknown state. Query and resolve the original operation itself.

### 9.4. Periodic Reconciliation

A scheduled job can compare:

- Internal payment operations stuck in `PENDING`, `UNKNOWN`, or `COMPENSATION_PENDING`.
- Transactions and statuses reported by the provider.
- Reservations still `HELD` even though the workflow has ended.
- Workflows marked `COMPLETED` that are missing a shipment reference.
- Outbox/inbox events unprocessed past deadlines.

The job classifies discrepancies and creates actions or operational cases. It should not automatically fix everything by writing provider status directly into Sales; each context must still update data it owns via valid commands/contracts.

## 10. Message Replay and Recovery

Replay means re-emitting stored events or commands to resume processing. Replay is useful once a consumer bug is fixed, a mapping is updated, or a dependency recovers.

### 10.1. Replay Is Not Arbitrary Resending

Before replaying, check:

- Was the message partially processed already?
- Does the consumer have inbox/deduplication?
- Can earlier side effects repeat?
- Is the schema version still supported?
- Does event order matter?
- Does the current aggregate state still permit the old event?

An `OrderConfirmed` event replayed after the order was cancelled may no longer be valid for creating a shipment. Consumers must still validate the current state machine and policies; replay does not bypass domain rules.

### 10.2. Dead-Letter Queue

A DLQ holds messages that could not be processed after bounded retries or due to permanent/contract errors. A DLQ needs:

- Failure reason and attempt count.
- Original message, headers, and event ID.
- Correlation ID and receipt timestamp.
- Access-controlled inspect/replay tooling.
- Procedures to fix data or contracts before replaying.
- Retention policies and alerts when counts rise.

Do not continuously auto-replay a DLQ if the root cause is an unsupported schema or invalid business data. Doing so only adds load and log noise.

### 10.3. Replay Must Preserve Operation Identity

When replaying an old event, keep the original `eventId` so the inbox recognizes duplicates if already processed. When creating a new command after a human decision to repair a workflow, use a new command ID while linking back to the original event/process via `causationId` or `correlationId`.

## 11. Observing and Operating Recovery

A workflow is recoverable only when operations teams can see where it stands and why it stopped.

Information to monitor:

- Workflow counts by state.
- Workflows waiting longer than SLAs or deadlines.
- Retry counts and retry age.
- Compensation success/failure counts.
- Operations in `UNKNOWN` state.
- Outbox backlogs, consumer lag, and DLQ counts.
- Expired reservations not yet released.
- Reconciliation discrepancies by type and age.
- Time elapsed from failure detection to recovery.

### 11.1. Correlation ID and Operation ID

Every workflow should carry a `correlationId` across contexts. Every side effect should have its own stable `operationId`. These two IDs solve different needs:

- Correlation ID links logs/events belonging to the same workflow.
- Operation ID identifies a specific action for idempotent retries or status lookups.

Do not reuse a single generic ID for everything if it obscures the relationship between the overall workflow and individual operations.

### 11.2. Recovery Dashboard

A useful operational screen displays:

- Process ID, order reference, and current state.
- Completed, pending, failed, or unknown steps.
- Operation IDs and provider references.
- Last failure, next retry, and deadline.
- Completed vs. outstanding compensations.
- Related reconciliation cases.
- Allowed actions: retry, query status, replay, cancel, or escalate.

Manual actions must be guarded by appropriate permissions, require a reason, and write audit trails. Do not provide a "force complete" button without business rules and supporting evidence.

## 12. Designing Safe Manual Operations

Not every discrepancy can be fixed automatically. Operations staff sometimes need to decide whether to proceed, cancel, refund, or ask a provider to investigate.

A manual operation should capture:

- Authenticated actor and authorized role.
- Related case ID and workflow.
- Pre-action state and reviewed evidence.
- Specific action and reason.
- Additional approval for high-risk actions.
- Idempotency/operation ID to prevent accidental double clicks.
- Outcome, timestamp, and audit trail.

Do not edit the database directly to force two contexts into matching states. Send commands or execute administrative use cases owned by the data-owning context so invariants and audits remain enforced.

## 13. Testing Recovery and Reconciliation

Happy-path tests are insufficient for a distributed workflow. Failure points after every side effect and resumption from persisted state must be verified.

### 13.1. Per-Step Fault Injection

For the Sales–Inventory–Payment–Shipping workflow, simulate:

- Inventory commits successfully, but response is lost.
- Payment provider authorizes, but HTTP times out.
- Publisher sends event and stops before marking outbox.
- Consumer commits without acknowledging the message.
- Shipping rejects after payment was authorized.
- Void authorization times out or is declined by provider.
- Inventory release is delivered twice.
- Workflow worker restarts between two steps.
- DLQ replays a previously processed event.
- Reconciliation detects provider vs. internal state or amount mismatch.

### 13.2. Verifying Final Invariants

After each scenario, verify:

- No duplicate reservations or negative stock.
- No duplicate authorizations/captures for the same payment intent.
- Every side effect has an operation ID and queryable status.
- The workflow never reports `COMPLETED` while mandatory steps remain unconfirmed.
- Compensation is recorded and repeated executions cause no extra side effects.
- Unresolved discrepancies appear in recovery/reconciliation queues.
- Audit trails accurately reflect the sequence of actions.

### 13.3. Restart Recovery Tests

Restart the process manager/worker after a step commits. Upon restart, it must load persisted workflow state and resume from the right step without blindly re-executing every side effect.

### 13.4. Contract and Provider Sandbox Tests

For payment/shipping providers, use sandboxes or contract tests to verify idempotency keys, timeout states, late callbacks, error codes, and operation query APIs. Do not mock only happy-path responses; test unknown states and duplicate callbacks.

## 14. Common Mistakes

**Treating timeouts as definite failures.** The operation may have committed on the receiving side. Query by operation ID or retry idempotently.

**Treating Sagas as distributed rollbacks.** Compensation is a new business action, can fail, and does not necessarily restore identical historical state.

**Not persisting durable workflow state.** After a restart, the coordinator does not know which steps finished and may repeat side effects.

**Retrying all errors.** Business rejections and contract errors do not vanish on retry. Classify errors, bound retries, and set deadlines.

**Lacking idempotency for compensations.** Repeated releases or refunds can create larger discrepancies than the original failure.

**Using Outbox while ignoring Inbox.** Publishers can redeliver; consumers need deduplication and local-transaction side-effect handling.

**Reconciling by overwriting state by timestamp.** Each context owns its own data. Identify authoritative sources and act through contracts/use cases.

**Replaying DLQs without checking current state.** Old events may no longer be valid. Consumers must enforce state machines and idempotency.

**Omitting deadlines for reservations and retries.** Resources can stay locked indefinitely and workflows can wait forever.

**Marking completed before compensation finishes.** Overall state must reflect confirmed mandatory steps.

**Allowing manual database edits.** Changes outside the domain can break invariants and lose audits. Use operational tooling that invokes controlled commands.

**Lacking workflow observability.** Without visibility into retry age, UNKNOWN states, DLQs, and compensation backlogs, incidents can linger unnoticed.

## 15. Process for Designing Recovery and Reconciliation

1. **Map the workflow and identify owners.** List contexts, authoritative data, and local transactions.
2. **Define durable states.** Include pending, success, rejection, unknown, compensating, and recovery required where needed.
3. **Assign operation IDs to side effects.** Every external command needs a stable identifier for lookups and retries.
4. **Define compensations.** Specify compensating actions, permitted conditions, limits, and irreversible cases.
5. **Design outbox/inbox.** Ensure events emit in the same transaction and consumers handle redelivery safely.
6. **Classify errors and retries.** Separate transient, permanent, business rejection, and unknown outcomes; set backoff, bounds, and deadlines.
7. **Design reconciliation.** Pick authoritative sources, matching rules, discrepancy types, and permitted actions.
8. **Create manual handling paths.** Include permissions, reasons, audits, and risk-tiered approvals.
9. **Add observability.** Track workflow age, retries, compensations, DLQs, and mismatches.
10. **Test failures at every boundary.** Kill processes, drop responses, redeliver messages, replay, and recover after restarts.

## 16. Evaluation Checklist

Before releasing a cross-context workflow, verify:

- Does each context have clear local transactions and data ownership?
- Does the workflow persist durable state and resume after restarts?
- Is `UNKNOWN` state distinguished from success/failure?
- Does every side effect have a stable operation ID or idempotency key?
- Are compensations defined, tested, and executed idempotently?
- Do irreversible steps have dedicated business handling branches?
- Do outbox and inbox handle duplicate publishing/consumption?
- Do retries have error classification, backoff, jitter, bounds, and deadlines?
- Does the DLQ have controlled inspect, repair, and replay workflows?
- Does reconciliation define clear authoritative sources and matching rules?
- Are financial/resource discrepancies escalated for review when needed?
- Do manual actions capture permissions, reasons, and audit trails?
- Do correlation IDs and operation IDs enable cross-context tracing?
- Do dashboards/alerts detect stalled workflows, failed compensations, and mismatches?
- Do integration/fault-injection tests cover critical failure points?

## 17. Self-Check Questions

1. Why does a timeout not prove a command was never executed?
2. Distinguish a transaction rollback from a compensating action in a Saga.
3. Why does a workflow need an `UNKNOWN` state and stable operation IDs?
4. What gap does Transactional Outbox solve, and why can it still send duplicate events?
5. With what changes must Inbox/deduplication commit to prevent duplicate processing?
6. When should you retry, and when should you route business rejections or contract errors to another branch?
7. How does reconciliation differ from retry?
8. Why must you identify the authoritative source for each piece of data before reconciling?
9. When can compensation not restore the initial state, requiring a different business workflow instead?
10. What fault-injection scenarios are needed to verify workflow recovery across restarts?

## Conclusion

Cross-context workflows must be designed to tolerate partial failures. Each context protects its own data with local transactions; Sagas or Process Managers persist workflow progress and coordinate subsequent steps; compensation handles already-committed side effects; outbox/inbox and idempotency allow messages and commands to be retried safely. Retries require error classification, bounds, and deadlines. Reconciliation compares evidence from authoritative sources to detect and resolve discrepancies, backed by audits and manual intervention when needed. When workflow states, operation IDs, and recovery processes are explicitly modeled, the system can resume after failures without hiding unknown outcomes or violating any context's invariants.

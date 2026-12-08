# Saga Failure Recovery and Managing Long-Running Processes

## 1. Problem: a business process spanning multiple local transactions

In a microservices architecture, a business operation may involve multiple services, each owning its own database and transactions. For example, a customer places an order on an e-commerce platform:

1. Order Service records the order.
2. Inventory Service reserves stock.
3. Payment Service executes or verifies payment.
4. Shipping Service prepares shipment.
5. Notification Service sends a confirmation.

You cannot assume the entire chain is protected by a single ACID transaction. Order may commit while Payment times out; Inventory may reserve stock while the coordinating service restarts; a `PaymentSucceeded` event may arrive late after cancellation has already begun.

**Saga** is a design pattern for coordinating a sequence of **local transactions** and **compensating actions** when recovery is needed or the workflow takes an unsuccessful branch. A Saga does not turn independent databases into a single global atomic transaction. Instead, the system persists state and manages progress so steps can resume, retry safely, cancel per business rules, or route into reconciliation when outcomes are unknown.

This lesson focuses on what is usually harder than drawing a Saga diagram: **when a step fails, times out, receives duplicate events, or a process crashes, how does the system know what to do next without losing business obligations?**

Key topics:

- Distinguishing technical errors, business failures, and undetermined states.
- Identifying who owns Saga progress, deadlines, and final outcomes.
- Persisting state machines, step executions, timers, and operation IDs durably.
- Recovering from crashes at the boundaries among commit, publish, ACK, and external side effects.
- Designing retries, idempotency, compensation, reconciliation, and manual intervention.
- Managing Sagas spanning minutes, hours, or days.
- Testing failures via failure matrices, fault injection, and production observability.

## 2. How does a Saga differ from local transactions and distributed transactions?

### 2.1. Local transaction

A SQL transaction in Order Service can ensure order headers and order lines are created atomically:

~~~sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES ('O-8421', 'PENDING');

INSERT INTO order_items(order_id, sku, quantity)
VALUES ('O-8421', 'SKU-1', 2);

COMMIT;
~~~

If a statement fails before `COMMIT`, the database rolls back the transaction via its engine mechanisms. However, this transaction **does not automatically include** Inventory Service reserving stock or a Payment Provider collecting funds.

### 2.2. Distributed transaction / two-phase commit

Some architectures use distributed transaction protocols like two-phase commit (2PC) to coordinate multiple resources in a shared commit. This approach imposes specific requirements on resources, coordinators, availability, and failure handling; not every broker, REST API, or payment provider can participate.

In microservices involving diverse systems and external APIs, trying to hold a resource-locking transaction across multiple services can introduce heavy coupling, latency, and operational risk.

### 2.3. Saga

A Saga splits the process into local transactions:

~~~text
T1: Create order in PENDING state
T2: Reserve inventory
T3: Initiate / verify payment
T4: Finalize order CONFIRMED

If T3 definitively fails:
C2: Release inventory hold
C1: Cancel order or transition to appropriate state
~~~

`T` and `C` are **business operations**, not automatic rollback statements. "Releasing inventory" can itself be an asynchronous request that times out or requires retries. "Refunding" is a separate transaction that does not erase the fact that funds were once collected.

**Key point:** A Saga does not require every step to have a perfect compensating action. Some steps are irreversible (sending an email, delivered shipments, settled payments), requiring different handling policies such as refunds, returns, manual review, or accepting a controlled exception state.

## 3. Two Saga coordination styles: orchestration and choreography

### 3.1. Orchestration

A **Saga orchestrator / process manager** maintains overall workflow state and sends commands to services:

~~~mermaid
flowchart LR
    U["Client"] --> O["Order Saga Orchestrator"]
    O --> I["Inventory Service"]
    O --> P["Payment Service"]
    O --> S["Shipping Service"]
    O --> D[("Saga State Store")]
~~~

The orchestrator knows the current step, recorded outcomes, retry counts, and the next step. It can be implemented in code, a workflow engine, or a dedicated coordination service.

**Advantages:** state and execution paths are easy to inspect; straightforward to configure timers, coordinate compensations, emit alerts, and enforce business deadlines.

**Trade-off:** the orchestrator can become a coupling point or bottleneck if poorly designed; it must itself have durable storage, failover capability, and concurrency protection. Never hold Saga state solely in a single instance's memory.

### 3.2. Choreography

Services emit and consume events; downstream steps react to what occurred:

~~~mermaid
flowchart LR
    O["OrderCreated"] --> I["Inventory Service"]
    I --> IR["InventoryReserved"]
    IR --> P["Payment Service"]
    P --> PR["PaymentSucceeded"]
    PR --> OC["OrderConfirmed"]
~~~

**Advantages:** services may have less direct dependency on a coordinator; event flows leverage messaging infrastructure.

**Trade-off:** if events are delayed, lost due to misconfiguration, or fail processing, it becomes difficult to tell who is accountable for driving the order to a final outcome. As processes lengthen with more compensation branches and timers, distributed logic gets harder to reason about.

Choreography **does not mean no owner is needed**. You must define which service owns order status, which discovers overdue pending operations, and who has authority to trigger compensation.

### 3.3. How to choose?

| Criterion | Orchestration | Choreography |
| --- | --- | --- |
| Multi-step, multi-branch workflows | Easy to visualize in one place | Logic easily scatters |
| Timers, timeouts, escalation | Usually centralized | Requires clear ownership conventions |
| End-to-end observability | Single saga state as anchor | Needs correlation and aggregated projections |
| Coupling | Coordinator knows step contracts | Consumers know event contracts |
| Adding independent consumers | Possible via external events | Natural with events |
| Complex compensations | Typically easier to manage | Prone to hard-to-trace event loops |
| Risks | Coordinator must be durable and scalable | Ambiguous workflow owner, hard-to-debug event chains |

There is no absolute winner. A system can use **an orchestrator for the core transaction** while emitting domain events for notifications and analytics.

## 4. Classify failures before deciding to retry or compensate

You cannot use a single `catch(Exception)` block to decide every Saga must roll back.

| Situation Type | Example | What Is Known for Certain | Preferred Handling |
| --- | --- | --- | --- |
| Clear business failure | Inventory reports `OUT_OF_STOCK` | Cannot reserve requested stock | Execute rejection/compensation path |
| Validation failure | Malformed payment amount | Invalid command | Fix logic/data; do not retry blindly |
| Transient technical failure | Service temporarily returns 503 | Potentially recoverable | Bounded retries if safe |
| Timeout after sending command | Payment has not responded | **Unknown** whether processed or not | Query status / idempotency / reconciliation |
| Process crash | Orchestrator dies awaiting event | State must survive in store | Restart and resume from durable state |
| Duplicate delivery | Broker redelivers `PaymentSucceeded` | Repeated event | Idempotent transition |
| Out-of-order event | Failed arrives after Success | Reordered | Version/state guards and policy |
| Permanent infrastructure issue | Wrong credentials/configuration | Fast retries will not fix it | Alert, pause, fix, then resume |
| Business deadline expired | Reservation hold expired | Business time limit ended | Expiration/compensation per state |
| Compensation failure | Release inventory times out | Compensation not confirmed | Retry/query/escalate; do not mark cancelled |

**A timeout is not proof that a step failed at the business level.** A Saga may have to enter `UNKNOWN` or `WAITING_CONFIRMATION` rather than jumping straight to `COMPENSATING`.

## 5. Progress ownership and final outcomes

Each step has a local owner, yet the overall Saga must have a **workflow owner**.

Example:

| Component | Owned Data / Outcome |
| --- | --- |
| Order Service | Order aggregate, order state, and order invariants |
| Inventory Service | Reservations, stock movements, expirations |
| Payment Service | Payment intents, charge/refund statuses |
| Shipping Service | Shipment orders, carrier responses, delivery status |
| Saga Orchestrator | Progress, step outcomes, timers, retry/compensation state, workflow outcome |
| Reconciliation Worker | Inspects undetermined operations under delegated authority |
| Ops/Support | Handles cases that cannot be verified automatically |

The Saga owner must not unilaterally declare payment succeeded simply because it sent the command. It receives outcomes **from authoritative sources** and decides workflow transitions according to invariants.

Distinguish:

- **Technical response deadline:** how long the client waits for a call.
- **Step timeout:** how long a command waits for a response.
- **Business expiration:** how long a reservation/quote/offer remains valid.
- **Workflow completion deadline:** how long a Saga may stay pending before retrying/escalating.
- **Operational escalation deadline:** when on-call staff and manual review must be notified.

These deadlines do not have to match. An HTTP request timing out after 3 seconds does not automatically terminate a 10-minute Saga.

## 6. Durable Saga state machine model

A Saga should never rely on a single boolean `success` flag. With distributed steps, define explicit states:

- `NEW`: not yet started.
- `RUNNING`: active work needs execution.
- `WAITING`: awaiting an event/outcome for an `operationId`.
- `RETRY_SCHEDULED`: scheduled for retry at a future time.
- `CONFIRMATION_REQUIRED`: side-effect outcome is uncertain.
- `COMPENSATING`: executing compensating actions.
- `COMPLETED`: business reached a successful final outcome.
- `COMPENSATED`: required compensations verified per policy.
- `FAILED_TERMINAL`: ended in a handled business failure with no remaining workflow obligations.
- `NEEDS_MANUAL_REVIEW`: cannot finalize automatically; needs an owner and support process.

Names are illustrative. Define precisely what constitutes a terminal state. A Saga that "could not complete" while holding an unverified charge **must not** be marked fully compensated.

### 6.1. Illustrative state diagram

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> RUNNING: Persist saga & start
    RUNNING --> WAITING: Send command / await outcome
    WAITING --> RUNNING: Step succeeded
    WAITING --> RETRY_SCHEDULED: Transient error
    RETRY_SCHEDULED --> WAITING: Retry same operation
    WAITING --> CONFIRMATION_REQUIRED: Ambiguous timeout
    CONFIRMATION_REQUIRED --> RUNNING: Outcome verified success
    CONFIRMATION_REQUIRED --> COMPENSATING: Outcome verified failure
    RUNNING --> COMPENSATING: Business rejection
    COMPENSATING --> COMPENSATED: Compensations verified
    COMPENSATING --> NEEDS_MANUAL_REVIEW: Cannot reconcile
    CONFIRMATION_REQUIRED --> NEEDS_MANUAL_REVIEW: Exceeds reconciliation policy
    RUNNING --> COMPLETED: All required steps confirmed
    COMPLETED --> [*]
    COMPENSATED --> [*]
~~~

A production state machine may add per-step sub-states, `cancel requested`, expiry, and late-event handling. Diagrams must tie to business invariants rather than merely reacting to "received event X."

### 6.2. Every transition needs a guard

Receiving `PaymentSucceeded` twice must not confirm the order twice with duplicate side effects. An expiration timer firing after the order completed must not overwrite `COMPLETED` with `FAILED`.

In relational databases, protect via optimistic locking:

~~~sql
UPDATE sagas
SET state = 'WAITING_PAYMENT',
    version = version + 1,
    updated_at = now()
WHERE saga_id = 'S-8421'
  AND version = 7
  AND state = 'WAITING_INVENTORY';
~~~

If affected rows = 0, the handler must read the latest state and check whether the transition is still valid. Never drop the version check and overwrite in event arrival order.

## 7. What data must a Saga persist?

A minimal durable model can include three groups: Saga instance, step execution, and event/timer metadata.

~~~sql
CREATE TABLE saga_instances (
    saga_id TEXT PRIMARY KEY,
    business_key TEXT NOT NULL UNIQUE,
    saga_type TEXT NOT NULL,
    state TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    current_step TEXT,
    business_deadline_at TIMESTAMPTZ,
    next_action_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ,
    last_error_code TEXT
);

CREATE TABLE saga_steps (
    saga_id TEXT NOT NULL,
    step_name TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    state TEXT NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_attempt_at TIMESTAMPTZ,
    confirmed_at TIMESTAMPTZ,
    result_reference TEXT,
    PRIMARY KEY (saga_id, step_name),
    UNIQUE(operation_id)
);

CREATE TABLE saga_inbox (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

This schema is illustrative. A Saga might execute the same step name multiple times within one workflow (e.g., shipment retries with distinct operations); in that case, the primary key needs a **step instance ID** or domain-appropriate attempt/sequence rather than `(saga_id, step_name)` alone.

Fields to persist:

- `sagaId` and stable `businessKey` to prevent duplicate Sagas.
- Saga type and **definition version** when workflows can evolve mid-flight.
- Current state and `version` for concurrency control.
- Step name/instance ID/`operationId`, verified outcome, and timestamps.
- Retry count, `nextActionAt`, deadline, and error context sufficient for recovery.
- References to `paymentId`, `reservationId`, `shipmentId` without necessarily copying full sensitive payloads.
- Executed/pending compensations and business outcome.
- Audit trail or event history for explainability and compliance.

**Never store passwords, tokens, card data, or full sensitive payloads in Saga state** just for debugging convenience. Store references and necessary metadata; encrypt and restrict access to sensitive fields if required.

### 7.1. Why is a definition version needed?

A Saga may start today and finish tomorrow while a new code version deploys. If the workflow changed step ordering or semantics, resuming with new code could take the wrong branch.

Persist `sagaDefinitionVersion` and maintain a migration/completion policy for older instances. You do not have to keep every version forever, yet you need a **compatibility strategy for in-flight Sagas**.

## 8. Never keep progress solely in memory or on the call stack

Anti-pattern:

~~~text
POST /checkout
  reserveInventory()
  chargePayment()
  scheduleShipment()
  return success
~~~

If the process dies after `reserveInventory()` and before `chargePayment()`, the system has no record that stock was reserved or needs continuation. A client retry can start a brand-new flow and reserve even more stock.

Better approach:

1. Durably persist the Saga instance and operation ID.
2. Write the command-send intent to an outbox when needed.
3. Workers execute steps based on committed state.
4. On receiving results, write the state transition and outbox event in a transaction.
5. On restart, workers scan `RUNNING`/`WAITING`/`RETRY_SCHEDULED` Sagas that are due and resume.

**An HTTP request does not own the lifespan of a long-running workflow.** A user closing a tab, gateway timeout, or instance restart does not cancel the obligation to complete or reconcile.

## 9. Starting a Saga safely with idempotency

If a client sends `POST /orders` and disconnects before receiving `operationId`, the client may retry. The system must avoid creating two orders and two Sagas.

Example:

~~~http
POST /v1/orders
Idempotency-Key: checkout-session-8421
Content-Type: application/json

{
  "cartId": "CART-17",
  "paymentMethodId": "PM-Token"
}
~~~

Order Service must store the idempotency key scoped by account/tenant along with the acceptance outcome. Within one local transaction, create the `PENDING` Order, Saga instance, and outbox record. Re-sending the same key and payload must return the existing `operationId`/order or current status per contract.

Reusing the same key with a different payload (e.g., different amount or cart) must return a conflict per policy rather than silently treating it as the same request.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order API
    participant D as Database
    C->>O: POST order, idempotency key K
    O->>D: Transaction: check K, persist order+saga+outbox
    D-->>O: Commit, operationId=S-8421
    O--xC: Response lost
    C->>O: Retry same key K
    O->>D: Lookup K
    D-->>O: Existing operationId=S-8421
    O-->>C: Return existing operation/status
~~~

Idempotency keys must bind to the **business intent**, not a random UUID regenerated on every network attempt.

## 10. Transactional Outbox: never lose commands after commit

A very common failure:

~~~text
1. COMMIT Saga state = WAITING_INVENTORY
2. Publish ReserveInventory command
3. Process crashes between 1 and 2
~~~

The Saga waits on Inventory, yet the command was never sent. Without recovery, the workflow stalls indefinitely.

**Transactional Outbox** saves the state transition and a record representing the command/event publish intent in the same transaction as Saga state:

~~~sql
BEGIN;

UPDATE saga_instances
SET state = 'WAITING',
    current_step = 'RESERVE_INVENTORY',
    version = version + 1
WHERE saga_id = 'S-8421'
  AND version = 0;

INSERT INTO outbox (
    event_id, event_type, aggregate_id, payload, created_at
)
VALUES (
    'cmd-reserve-8421',
    'ReserveInventory',
    'S-8421',
    '{"sagaId":"S-8421","operationId":"reserve-8421"}',
    now()
);

COMMIT;
~~~

A publisher reads the outbox and forwards it to the broker or API as designed. After publishing successfully yet before marking sent, the publisher can crash and **re-send**. Hence receiving services must handle commands idempotently.

### 10.1. Inbox on the receiving side

Inventory Service can store `commandId`/`operationId` in its database within the same transaction that creates the reservation:

~~~text
Receive ReserveInventory(operationId)
BEGIN Inventory DB
  Check / insert unique operationId
  If already processed: return stored outcome
  Else validate available quantity
       create reservation atomically
       persist outcome
COMMIT
Emit InventoryReserved or InventoryRejected
~~~

If the message ACK is lost, replaying the same `operationId` will not create a second reservation. Merely putting an idempotency key in a header **does not** make logic idempotent; storage on the receiver must guard concurrency.

### 10.2. Outbox does not guarantee publish-once

An outbox publisher usually provides at-least-once publication. Business correctness comes from **stable identities, local transactions, business constraints, and idempotent consumers**. Never claim Outbox turns the whole Saga into a single transaction.

## 11. Recovering a Saga after process crashes

When the orchestrator restarts, it must not simply rerun all steps from the beginning.

### 11.1. Resume procedure

1. Load Saga state and version from durable storage.
2. Identify the current step, last confirmed outcome, and commands written to the outbox.
3. Check timers/`nextActionAt` and business deadlines.
4. If a step has not been sent yet while outbox still has it pending, continue publishing.
5. If a step was sent and the outcome is unclear, **query state at the owner** or retry with the same `operationId` when contract permits.
6. If step success is verified, advance to the next step via a guarded transition.
7. If a business failure is definitive, plan the appropriate compensations.
8. If unable to verify, transition to reconciliation/manual review and alert.
9. Record audit/tracing/metrics for recovery actions.

### 11.2. Likely crash points

| Crash Point | Data Already Persisted | Appropriate Recovery |
| --- | --- | --- |
| Before Saga is persisted | No Saga created | Client retries with same idempotency key |
| After Saga saved, before publish | Saga/outbox committed | Outbox publisher emits after restart |
| After publish, before mark-sent | Broker may have received | Re-publish same `commandId`; recipient deduplicates |
| After Inventory commits, before response | Reservation may exist | Query by `reservationId`/`operationId` |
| After Saga receives event, before state commit | Event may redeliver | Inbox/state transaction reprocesses safely |
| After state commit, before broker ACK | New state persisted | Redelivery hits inbox marker and no-ops |
| After compensation succeeds, before confirmation | Compensation may have run | Query or retry with same compensation ID |
| During manual review | No automatic outcome yet | Authorized staff handles per audit/runbook |

**Restarts must resume strictly from persisted state**, verifying uncertain external side effects. Never treat pre-crash in-memory state as proof of commit.

## 12. Duplicate, late, or out-of-order events

A Saga can receive:

~~~text
InventoryReserved(saga=S-8421,eventId=E10)
InventoryReserved(saga=S-8421,eventId=E10)   // redelivery
PaymentFailed(saga=S-8421,eventId=E12)
PaymentSucceeded(saga=S-8421,eventId=E11)    // late
~~~

Processing blindly in arrival order could push the workflow into both `COMPENSATING` and `COMPLETED`, or compensate wrongly.

### 12.1. Deduplication by `eventId`

An inbox marker prevents the same `eventId` from being applied twice:

~~~sql
BEGIN;

INSERT INTO saga_inbox(consumer_name,event_id)
VALUES ('order-saga', 'E10')
ON CONFLICT DO NOTHING;

-- If already present, no-op. If new, check state/version and update.

COMMIT;
~~~

The marker and state update must share **the same transaction**. Writing the marker first and crashing before the business state update causes redeliveries to be skipped and stalls the workflow.

### 12.2. Business operation idempotency

Two different `eventId`s can still describe the same operation. Thus the Saga also needs stable `paymentId`, `reservationId`, or step instance IDs to avoid accepting two conflicting outcomes for the same command.

### 12.3. State/version guards

The Saga should accept `PaymentSucceeded` only when its current state and business conditions allow it. When an event arrives after timeout/expiry, apply a **late-result policy**, rather than blindly ignoring it or completing blindly.

For example:

- Saga in `WAITING_PAYMENT`: record success and verify Inventory is still valid.
- Saga in `COMPENSATING`: record late success and decide refund/investigation.
- Saga already `COMPENSATED`: spawn a refund or new exception flow if needed; never silently rewrite history.
- Saga `COMPLETED`: duplicate events are no-ops; conflicting events require audit/escalation.

**"At-least-once delivery" is a normal operating condition**, so duplicates, retries, and reordering must be designed in from day one.

## 13. Timeouts: waiting for a result is not concluding an outcome

Suppose Payment Service receives `ChargePayment`, submits it to the provider, and collects funds. The response is lost, and the Saga hits a 2-second timeout.

The Saga knows:

- Confirmation did not arrive in time.
- It does not know whether the provider processed it.
- It must not generate a new `paymentId` to retry the same intent.
- It must not immediately run a refund without evidence a charge exists, unless policy and provider API support idempotent compensation on a known operation.

A sound flow:

~~~mermaid
flowchart TD
    A["Payment command sent"] --> B{"Response received?"}
    B -- "Success confirmed" --> C["Record success and continue"]
    B -- "Definitive business failure" --> D["Plan compensation"]
    B -- "Timeout / connection lost" --> E["PAYMENT_OUTCOME_UNKNOWN"]
    E --> F["Query provider / payment service using same operationId"]
    F --> G{"Authoritative outcome?"}
    G -- "Succeeded" --> C
    G -- "Failed" --> D
    G -- "Still unknown" --> H["Schedule bounded reconciliation"]
    H --> F
    H --> I["Escalate when policy exceeded"]
~~~

`UNKNOWN`/`PENDING_CONFIRMATION` can outlast HTTP deadlines, yet it must have **a recheck schedule, an owner, and escalation**. Never leave a Saga stuck in `WAITING` forever just because a callback failed to arrive.

## 14. Retries must be bounded and reuse the same operation

A brief 503 can recover on retry, yet retries must not overload the system further.

Retry policies need:

- Classification of potentially transient errors.
- Max attempts or a retry budget.
- Exponential backoff and jitter.
- Overall workflow/step deadline.
- The same idempotency key for the same business operation.
- Concurrency and queue limits.
- Preventing gateway, SDK, and Saga worker from each retrying excessively on their own.
- Transitioning to reconciliation/manual review when retries no longer make sense.

Illustrative formula:

~~~text
rawDelay = min(maxDelay, baseDelay × 2^(attempt - 1))
wait = random(0, rawDelay)    // full jitter example
~~~

No single configuration fits every system. A status-lookup API retries differently from a payment charge or inventory release.

### 14.1. Retry amplification

If the orchestrator retries 3 times, the downstream SDK retries 3 times, and a proxy retries 3 times, one business operation could fire up to 27 times in the worst case. Designate which layer owns retries and cap the total.

### 14.2. When retrying is unsafe, query status

If an operation has side effects without an idempotency contract, blind retries risk duplicating effects. In those cases, the Saga must query authoritative status, stay pending, and escalate rather than issuing a new command automatically.

### 14.3. Retry exhaustion is not a default terminal failure

Exhausting 5 retries does not prove the business operation `FAILED`. If the outcome is uncertain, the accurate state is `NEEDS_RECONCILIATION`; if failure is verified, transition to `COMPENSATING`.

## 15. Compensation: a new business operation

Sagas are often depicted as:

~~~text
T1 -> T2 -> T3
If T3 fails:
C2 -> C1
~~~

In practice, C2 and C1 are not rollbacks of T2/T1 transactions. They are **new local transactions**, each needing its own ID, state, retries, deadlines, and recovery.

For example:

- T2: reserve 2 items (`InventoryReserved`).
- C2: release reservation (`InventoryReleased`).
- T3: charge 250,000 VND (`PaymentSucceeded`).
- C3: refund 250,000 VND (`RefundSucceeded`).

A refund can take days or stay `processing` per provider. Never delete `PaymentSucceeded` from history as if funds were never collected.

### 15.1. Compensation is often reverse order, not strictly so

When T1, T2, and T3 have dependencies and side effects, compensations usually run in reverse order to minimize conflicts. Depending on the domain, however, some compensations can run in parallel or conditionally.

For example, once an email is sent, there is no reliable "unsend email" command. A correction email can be sent, which is another side effect. Once goods are handed to the carrier, cancellation may become a return process.

### 15.2. Compensations need idempotency

A `ReleaseReservation` can be delivered twice due to a lost response. Inventory must recognize the same compensation operation and never add stock back twice.

~~~json
{
  "sagaId": "S-8421",
  "operationId": "release-reservation-8421",
  "reservationId": "R-8421",
  "reason": "PAYMENT_DECLINED"
}
~~~

A stable `commandId` across retries and a constraint on reservation state prevent duplicate releases.

### 15.3. Compensations can fail

If releasing inventory hits a database error, the Saga cannot optimistically record `COMPENSATED`. It must remain `COMPENSATING` with a retry/query schedule and escalation criteria. An order shown as "cancelled" in the UI may still need to show "refund in progress" if refund is a separate unfinished workflow.

## 16. Classifying operations by ease of compensation

| Operation | Possible Compensation | Limitations |
| --- | --- | --- |
| Reserve stock | Release reservation | Must prevent duplicate releases or releasing after shipping |
| Temporary hold | Cancel reservation | May incur fees or expire per provider |
| Create `PENDING` order | Mark `CANCELLED` | Never delete audit trails or other side effects |
| Charge funds | Refund | Refund does not erase the original charge |
| Send email | Send correction/apology email | Cannot remove an email from a recipient's inbox |
| Create shipment label | Cancel label | May not be cancellable after handover |
| Grant access | Revoke permission | Usage may have already occurred prior to revocation |
| Transfer data externally | Request deletion/adjustment | Subject to retention and compliance constraints |

Workflow design should classify steps:

1. **Compensatable:** has a corresponding compensating action.
2. **Retryable:** can be retried safely via idempotency.
3. **Pivot / irreversible:** beyond this point, the workflow must drive forward or handle exceptions rather than simply reverting to the initial state.

These terms describe design thinking—not every use case fits one rigid formula.

## 17. Long-running processes: minutes, hours, and days

Some business processes cannot finish inside one request-response:

- Payments awaiting reconciliation or manual approval.
- Loan approvals across multiple departments.
- Multi-vendor travel bookings.
- Refund and merchandise return requests.
- B2B customer onboarding workflows.
- Large report generation, data imports, or video processing.
- Fulfilling deliveries and documents across milestones.

For these Sagas, separate:

- **HTTP response deadline**: how long the client waits.
- **Business deadline**: how long the task remains valid.
- **Step SLA/timeout**: how long to wait on one party before investigating.
- **Escalation SLA**: when human intervention is required.
- **Retention**: how long workflow state and audits are kept.

Never hold an HTTP connection open for hours. Return **`202 Accepted` + `operationId` + status URL**, then update via polling, webhooks, SSE/WebSockets, or events depending on the product. Notification channels never replace persistent state.

### 17.1. API example for a long-running Saga

~~~http
POST /v1/checkouts
Idempotency-Key: checkout-8421
Content-Type: application/json

{"cartId":"C-8421","paymentMethodId":"PM-17"}
~~~

Response once operation is durably persisted:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/S-8421
Retry-After: 3
Content-Type: application/json

{
  "operationId": "S-8421",
  "status": "WAITING_PAYMENT",
  "terminal": false,
  "statusUrl": "/v1/operations/S-8421"
}
~~~

Afterward, the client calls `GET /v1/operations/S-8421` to monitor progress and the final outcome.

**Never return 202 unless the Gateway has proof the operation was durably received/saved.** A timeout where it is unknown whether the request reached the server must follow the idempotency/status-lookup contract rather than falsely claiming acceptance.

### 17.2. Sample status response

~~~json
{
  "operationId": "S-8421",
  "orderId": "O-8421",
  "status": "NEEDS_RECONCILIATION",
  "terminal": false,
  "currentStep": "VERIFY_PAYMENT",
  "lastUpdatedAt": "2026-11-11T10:46:00Z",
  "nextSuggestedPollSeconds": 10
}
~~~

Never expose stack traces, tokens, card details, or internal hosts in public statuses. `OperationId` does not replace authentication/authorization: one user must never read another user's order status by guessing IDs.

## 18. Durable timers and schedulers

Long-running Sagas often need timers:

- Check payment status after 30 seconds.
- Expire a reservation after its business TTL.
- Remind an approver after one day.
- Escalate to manual review if unverified within the deadline.
- Retry compensation after a transient failure.

**An in-memory timer inside one instance is not a durable timer.** Instance restarts wipe out callbacks. Persist `nextActionAt` in the database or use a persistent workflow/timer service.

### 18.1. Scheduler scanning due states

~~~text
Every polling interval:
  find sagas where next_action_at <= now()
    and state in (WAITING, RETRY_SCHEDULED,
                  CONFIRMATION_REQUIRED, COMPENSATING)
  claim a bounded batch
  process each claimed saga idempotently
  update state and next_action_at in transaction
~~~

Workers can use leases/row claims/locks and cap concurrent jobs. Synchronize clocks across nodes and measure durations carefully. Never promise a timer fires at an exact millisecond if scheduler lag can occur.

### 18.2. Timers can double-fire or fire late

A scheduler may dispatch the same job twice after lost acknowledgments or failovers. Workers must read current state and verify guards. If the Saga already `COMPLETED` before the expiration timer ran, the timer no-ops. If payment just succeeded, the timer must not mark `FAILED` from a stale snapshot.

### 18.3. Business expiry differs from retry delays

A reservation expiring at 10:15 is a domain rule. A 10-second retry delay is a technical schedule. Never extend a reservation merely because a retry ran late; extending requires an authorized business operation checking availability.

## 19. Multiple workers, leases, and fencing

If two instances recover Saga `S-8421` concurrently, they can emit duplicate commands or overwrite each other's state. Ownership must be bounded during execution.

Mechanisms can be combined:

- **Optimistic locking** on `saga.version`.
- **Database row locks** inside short state-update transactions.
- **Leases** with expiration, owner ID, and reclaimability after crashes.
- **Fencing tokens / generations** so an old worker cannot write after its lease passed to a new worker.
- **Step-recipient idempotency** as the final line of defense.

### 19.1. Why a lease alone is not enough

Worker A holds a lease, pauses for a long GC/network stall, and its lease expires. Worker B acquires the lease. Then A wakes up and still tries to send a command or write state.

Checking only local variables lets both A and B act. Version/fencing catches stale A at the DB. For external side effects, however, DB fencing at the orchestrator **does not guarantee** the external target won't receive two requests; the same `operationId`/idempotency key at the receiver remains mandatory.

### 19.2. Claiming batches safely

In PostgreSQL, row locking and `SKIP LOCKED` work well for a job queue pattern:

~~~sql
BEGIN;

SELECT saga_id
FROM saga_instances
WHERE next_action_at <= now()
  AND state IN ('RETRY_SCHEDULED', 'COMPENSATING')
ORDER BY next_action_at
FOR UPDATE SKIP LOCKED
LIMIT 50;

-- Claim/assign lease or update selected rows.
COMMIT;
~~~

This is an outline, not complete claiming SQL. In production, track owner, lease expiry, and fencing generation, bound transaction duration, and handle retries when the database is unavailable.

## 20. Orchestrator restarts must not duplicate side effects

Concrete failure-matrix example:

~~~text
Saga S-8421:
  currentStep = CHARGE_PAYMENT
  operationId = pay-8421-1
  state = WAITING_PAYMENT
~~~

Process A sends `ChargePayment`. Payment Service commits successfully, then the response is lost. Process A crashes. Process B picks up the Saga to resume.

**Unsafe behavior:** B generates a new `paymentId` `pay-8421-2` and re-sends charge.

**Safer behavior:** B uses the original `paymentId` `pay-8421-1` to:

1. Query Payment Service by `operationId`.
2. If Payment is `SUCCEEDED`, record state and proceed.
3. If definitively `FAILED`, move to compensation.
4. If Payment is `PENDING`, schedule a timer to re-check.
5. If unknown and the provider supports idempotency, retry with the same key per policy.
6. If unverifiable, escalate; never declare failure just to create a new charge.

This shows why Saga recovery requires **persistent business identities**, not just a `currentStep` variable.

## 21. Reconciliation: closing the gap after timeouts

**Reconciliation** cross-checks internal state against another authoritative source to resolve uncertain cases.

For example, Payment Service has payment `P-8421` in `UNKNOWN`. The provider may offer a transaction lookup API or batch settlement report. A reconciliation worker can:

1. Fetch payments unverified past a threshold.
2. Query the provider using the stable operation/provider reference.
3. Verify fields: amount, currency, merchant, status, reference.
4. Compare with stored state.
5. Apply a valid, idempotent transition.
6. Emit `PaymentSucceeded`/`Failed` if a committed change occurred.
7. Record audit, owner, and reconciliation timestamp.
8. If still inconclusive, stay pending or route to manual review.

Never guess payment `FAILED` simply because the provider temporarily failed to respond. Conflicts between callbacks and query responses must follow **contracts, versions, and source trustworthiness**.

### 21.1. Multi-layer reconciliation

You may need:

- Reconciliation between Saga ↔ each step owner.
- Payment Service ↔ payment provider.
- Inventory Service ↔ reservation state.
- Order Service ↔ verified outcomes.
- Ledger ↔ actual financial/accounting entries when required.

Each layer has different authoritative data. Never let the orchestrator directly edit Payment Service records without authority and evidence.

### 21.2. Manual review is an owned state

A `NEEDS_MANUAL_REVIEW` record should hold:

- Business ID, `sagaId`, step/`operationId`.
- Reason automatic verification failed.
- Verified states, timestamps, and sources.
- Assigned person/team and priority.
- Due date / escalation date.
- Permitted actions and audit/approval requirements.
- How to re-enter the workflow once resolution conditions are met.

Manual review must never be a graveyard for unfinished Sagas.

## 22. Practical Saga pattern: Order, Inventory, and Payment

**Business assumptions:**

- Order starts `PENDING`.
- Inventory holds stock for 15 minutes.
- Payment may respond instantly or slowly.
- Order moves to `CONFIRMED` only when reservation is valid and payment is verified succeeded.
- When Payment declines, reservation must be released.
- When payment succeeded yet the order cannot complete, refund per policy.

### 22.1. Happy path

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Saga
    participant I as Inventory
    participant P as Payment
    C->>O: Checkout(idempotencyKey)
    O->>O: Persist order PENDING and saga
    O->>I: Reserve(orderId, operationId)
    I-->>O: InventoryReserved(reservationId)
    O->>P: Charge(paymentId, same stable key)
    P-->>O: PaymentSucceeded(paymentId)
    O->>O: Verify reservation validity
    O->>O: Commit order CONFIRMED + outbox
    O-->>C: Final status or status URL
~~~

Outcome: Order `CONFIRMED`, Inventory holds matching reservation, Payment holds verified result. Every step persists durable state with IDs enabling replay/recovery.

### 22.2. Inventory out of stock

~~~text
T1 Order PENDING -> committed
T2 Inventory rejects OUT_OF_STOCK (definitive)
Order records rejection
Order transitions REJECTED or CANCELLED according to domain
No charge command is sent
Saga closes with a terminal business rejection
~~~

No "refund" is needed when no charge was ever made. Do not schedule compensation for steps that had no side effect.

### 22.3. Payment definitively declined

~~~text
InventoryReserved confirmed
PaymentDeclined confirmed
Saga enters COMPENSATING
ReleaseReservation command (stable compensation ID)
InventoryReleased confirmed
Order CANCELLED/REJECTED according to policy
Saga COMPENSATED
~~~

If `ReleaseReservation` times out, the Saga must remain `COMPENSATING` or `CONFIRMATION_REQUIRED`, never moving to `COMPENSATED` before confirming release completed.

### 22.4. Payment times out after provider charge

~~~text
InventoryReserved confirmed
ChargePayment sent
Provider charge succeeded
Response lost
Saga times out waiting
Saga marks PAYMENT_OUTCOME_UNKNOWN
Reconciliation queries Payment using paymentId
PaymentSucceeded verified
If reservation remains valid -> continue confirmation
Else -> compensation/refund policy
~~~

If the reservation expired before Payment was verified, do not assume stock is still available. Rely on Inventory owner state and late-success policy.

### 22.5. Saga restarts mid-flow

~~~text
Order persisted Saga + outbox
Outbox publisher sent ReserveInventory
Inventory persisted reservation
Orchestrator crashed before consuming InventoryReserved
Event may be redelivered; or worker queries reservation by operationId
Saga resumes from WAITING_INVENTORY
Receives authoritative outcome, then proceeds to Payment
~~~

Never restart from `CreateOrder` when an existing `sagaId`/`businessKey` already exists.

## 23. Rules for handling late outcomes

A Saga needs explicit rules for **late outcomes**:

| Current Saga State | Late Event | Handling |
| --- | --- | --- |
| `WAITING_PAYMENT` | `PaymentSucceeded` | Proceed if business conditions remain valid |
| `COMPENSATING` | `PaymentSucceeded` | Record reality; determine refund/cancel path |
| `COMPENSATING` | `InventoryReleased` | Complete compensation step if `operationId` matches |
| `COMPENSATED` | `PaymentSucceeded` | Open follow-up refund/compensation or escalate |
| `COMPLETED` | Duplicate `PaymentSucceeded` | Idempotent no-op and audit if needed |
| `COMPLETED` | Conflicting `PaymentFailed` | Investigate source and state; never overwrite blindly |
| `NEEDS_MANUAL_REVIEW` | Verified `PaymentSucceeded` | May resume via controlled transition |
| `CANCEL_REQUESTED` | `ShipmentCreated` | Apply cancellation/shipping/return policy |

There is no blanket rule to "drop all events once Saga is terminal." For late-discovered financial side effects, the system must preserve evidence and run consequence workflows.

## 24. Java/Spring Boot: durable Saga persistence outline

A simple implementation can use Spring Boot, Spring Data JPA/JDBC, and a message broker. The snippets below illustrate **transaction boundaries**, not production-ready artifacts.

### 24.1. Service starting the Saga

~~~java
@Service
public class CheckoutSagaService {

    private final SagaRepository sagas;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public CheckoutSagaService(
            SagaRepository sagas,
            OrderRepository orders,
            OutboxRepository outbox) {
        this.sagas = sagas;
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public String start(CheckoutCommand command, String idempotencyKey) {
        String businessKey = command.tenantId() + ":" + idempotencyKey;
        var existing = sagas.findByBusinessKey(businessKey);

        if (existing.isPresent()) {
            // Production: also check payload compatibility and authorization.
            return existing.get().getSagaId();
        }

        String sagaId = UUID.randomUUID().toString();
        String orderId = UUID.randomUUID().toString();

        orders.save(Order.pending(orderId, command));
        sagas.save(SagaInstance.waitingInventory(
            sagaId, businessKey, orderId
        ));

        outbox.save(OutboxMessage.reserveInventory(
            "reserve-" + sagaId, sagaId, orderId,
            command.items()
        ));

        return sagaId;
    }
}
~~~

**Additional production requirements:**

- `findByBusinessKey` followed by `save` is **not enough against concurrent races**; enforce a database `UNIQUE` constraint, atomic insert, and transactional conflict handling.
- Store a payload fingerprint to block reusing the same idempotency key with different data.
- Order, Saga, and Outbox must genuinely share the same local transaction.
- Validate permissions, data, and business invariants.
- Never store sensitive credit card data inside Saga/outbox tables.
- Never invoke HTTP Inventory inside this transaction while assuming local rollback can undo Inventory.

### 24.2. Event handler with inbox

~~~java
@Service
public class InventoryEventHandler {

    private final SagaRepository sagas;
    private final InboxRepository inbox;
    private final OutboxRepository outbox;

    public InventoryEventHandler(
            SagaRepository sagas,
            InboxRepository inbox,
            OutboxRepository outbox) {
        this.sagas = sagas;
        this.inbox = inbox;
        this.outbox = outbox;
    }

    @Transactional
    public void onInventoryReserved(InventoryReserved event) {
        boolean newEvent = inbox.tryInsert(
            "checkout-saga", event.eventId()
        );
        if (!newEvent) {
            return;
        }

        SagaInstance saga = sagas.lockById(event.sagaId());

        if (!saga.canAcceptInventoryReserved(event.operationId())) {
            saga.recordIgnoredOrLateEvent(event.eventId());
            return;
        }

        saga.confirmInventoryReservation(event.reservationId());

        String paymentOperationId = "payment-" + saga.getSagaId();
        outbox.save(OutboxMessage.chargePayment(
            paymentOperationId,
            saga.getSagaId(),
            saga.getOrderId()
        ));
    }
}
~~~

Key point: inbox marker, guarded Saga state update, and outbox record live inside one database transaction. The listener commits broker offset/ACK only after local commit succeeds per framework integration.

Production also needs:
- Proper transaction isolation/locking and `UNIQUE` constraints.
- Duplicate handling via `operationId` and business keys.
- Error classification rather than swallowing exceptions.
- Event schema, version, and caller permission checks.
- Secret-free logging/tracing.
- Handling events arriving after compensation or terminal completion.

### 24.3. Do not rely on `@Transactional` for external APIs

If a `@Transactional` method calls a Payment Provider, SQL transaction rollback **cannot undo the provider's charge** when Java throws an exception. Split operation state and external calls into workflow steps using provider idempotency and reconciliation.

## 25. Recovery worker in pseudocode

~~~text
function recoverSaga(sagaId):
    claimLeaseOrLock(sagaId)
    saga = loadDurableState(sagaId)

    if saga is terminal:
        return

    if saga has unresolved external side effect:
        outcome = queryAuthoritativeOwner(
            saga.currentOperationId
        )

        if outcome == CONFIRMED_SUCCESS:
            applyGuardedSuccessTransition(saga, outcome)
            return

        if outcome == CONFIRMED_FAILURE:
            planRequiredCompensations(saga)
            return

        scheduleNextReconciliation(saga, backoffWithJitter())
        return

    if saga.state == RETRY_SCHEDULED:
        if businessDeadlineAllowsRetry(saga):
            publishSameOperationIdViaOutbox(saga)
        else:
            applyExpirationPolicy(saga)
        return

    if saga.state == COMPENSATING:
        findNextUnconfirmedCompensation(saga)
        dispatchOrQueryWithSameCompensationId()
        return

    if saga.state == WAITING:
        if stepDeadlineExceeded(saga):
            markForOutcomeVerification(saga)
        else:
            maintainDurableTimer(saga)
        return

    alertOwnerIfNoSafeAutomaticAction(saga)
~~~

**Pseudocode is a decision skeleton**, not copy-paste production code. Workers must wrap state transitions and outbox writes in transactions, release leases cleanly, guard against stale workers after lease expiry, and never issue side effects under a new operation ID.

### 25.1. Schedulers must not scan full tables continuously

With millions of Sagas, index on `(state, nextActionAt)` and bound batches. Partition historical instances, archive terminal records, and use an appropriate job queue. Avoid N+1 queries, full table scans, and giant recovery locks.

### 25.2. Backpressure and concurrency limits

If 100,000 Sagas need resumption after a broker outage, workers must not fire 100,000 concurrent payment requests. Enforce rate limits, per-tenant fairness, max concurrent operations, retry budgets, and priority by business deadline.

## 26. Correctness under concurrency and failover

Three layers of defense are typically needed:

1. **Workflow level:** only one valid state transition commits per `version`/`currentState`.
2. **Message level:** inbox/`eventId` blocks re-applying the same event.
3. **Business side-effect level:** `operationId`/business unique keys or provider idempotency prevent duplicate effects.

No single layer replaces all others.

For example, two events with distinct `eventId`s can both report `PaymentSucceeded` for the same `paymentId`. Inbox will not catch them as duplicates, yet step identity/`paymentId` and state guards prevent confirming twice.

### 26.1. Source of truth when conflicts arise

If Saga state says `PaymentPending` while Payment Service returns `Succeeded`, Payment Service owns payment outcomes; Saga should record the verified result and evaluate Order preconditions. Never edit Payment data directly from Saga.

If a late `PaymentFailed` callback arrives after `PaymentSucceeded`, consult the payment state machine and provider contract—never pick "last event arrives wins." An authoritative source and version/sequence resolve it.

### 26.2. Split-brain and fencing

When two orchestrators believe they own the same Saga due to a network partition, storage constraints must ensure only one transition wins. Leases reduce contention yet do not guarantee single external effects; idempotency at Payment/Inventory remains the crucial last line of defense.

## 27. Managing cancellations in long-running Sagas

A user clicking "Cancel order" does not mean all side effects vanish immediately.

States can include:

- `CANCEL_REQUESTED`: cancellation intent recorded.
- `CANCELLING`: stop unstarted steps, emit compensations for executed steps.
- `WAITING_REFUND`: charge occurred, awaiting refund.
- `CANCELLED`: cancellation conditions satisfied per contract.
- `NEEDS_REVIEW`: cannot verify or compensate automatically.

### 27.1. Cancellation race

Suppose `PaymentSucceeded` arrives concurrently with `CANCEL_REQUESTED`. Both handlers must read state/version and apply a deterministic policy:

- If not yet charged, stop the step.
- If already charged, refund or handle via exception workflow.
- If fulfillment already handed over, a return workflow may be needed.
- If unclear whether the provider processed it, query before concluding.

Never set order `CANCELLED` upfront and ignore all subsequent financial events.

### 27.2. Order cancellation and refund are two workflows

An Order can be `CANCELLED` while its refund remains `PENDING`. API/UI must state refund status accurately without claiming funds have already been returned. Refunds themselves need `operationId`, idempotency, retries, and reconciliation.

## 28. API and UX for long-running processes

Long-running workflows need clear communication contracts so users do not resubmit operations thinking the system hung.

An API might support:

| Endpoint | Meaning |
| --- | --- |
| `POST /orders` | Idempotent intake returning `orderId`/`operationId` |
| `GET /operations/{id}` | Authorized Saga status lookup |
| `POST /operations/{id}/cancel` | Records cancellation request; not necessarily instant cancellation |
| `GET /orders/{id}` | Returns business state of the order |
| Webhook / SSE / WebSocket | Pushes updates, backed by fallback polling |

Responses should distinguish:
- Accepted / In progress.
- Waiting for provider.
- Needs user action.
- Cancellation pending.
- Completed / rejected.
- Manual review / reconciliation pending.

Never expose internal exceptions, stack traces, queue names, or retry counts in public responses unnecessarily. Keep operational details in secure logs/metrics.

### 28.1. Polling needs backoff

Clients can honor `Retry-After` or suggested intervals, cap polling, and stop on terminal states. If real-time connections drop, status queries provide the reliable resync path rather than assuming push delivery alone.

### 28.2. Never create unauthenticated status URLs

`OperationId` is not an authentication token. Every status/cancel `GET` or `POST` must authenticate and authorize by tenant/customer, guarding against resource enumeration and data leaks.

## 29. Observability: measuring workflow health

Beyond CPU, HTTP latency, or broker lag, measure the Saga's business state.

| SLI / Metric | Meaning |
| --- | --- |
| Saga started/completed/compensated | Completion rates and outcome distribution |
| Saga time-to-terminal p50/p95/p99 | Time required to reach final outcomes |
| Saga pending by state and age | Which steps workflows stall in |
| Step success/failure/timeout rate | Which dependency is degraded |
| Step retry count / retry budget | Whether retry storms are occurring |
| Compensation success/lag | Whether reversal obligations are finishing |
| Unknown external operations | Unverified payments/shipments |
| Reconciliation success/age | Whether reconciliation closes stuck states |
| Durable timer lag | Whether schedulers run on time |
| Outbox backlog oldest age | Unpublished commands/events |
| Inbox duplicate count | Redeliveries intercepted |
| Lease contention/fencing conflicts | Workers competing for ownership |
| Manual review queue age | Whether exception cases are neglected |
| Late event count | Outcomes arriving past deadlines |
| Business anomalies | Duplicate charges, stuck holds, overdue refunds |

Some Sagas naturally last days per business rules; never alert merely on "not terminal after 1 minute." Set thresholds per **saga type and awaiting step**, accounting for business calendars, partner SLAs, and business expirations.

### 29.1. Correlation IDs and tracing

Maintain:

- `sagaId` across the entire workflow.
- `orderId`/`paymentId`/`reservationId` and `operationId` per step.
- `eventId`/`commandId` per message.
- `traceId` per technical execution.
- Structured logs capturing transitions, attempts, statuses, and sources.

A long Saga spans many traces; **`traceId` does not replace `sagaId`**. Traces/logs must exclude secrets and unnecessary personal data. Support staff can query using authorized public `operationId`s.

### 29.2. Audit trail

For critical transactions, audits should record:

- From-state and to-state transitions.
- Triggering actor or event.
- Timestamp and version.
- Side-effect `operationId`.
- Verified evidence/outcomes.
- Reason for compensation/manual override.
- Links to separate compensation/refund workflows.

This explains why an order was cancelled despite a late `PaymentSucceeded`, or why a refund was triggered.

## 30. SLOs for long-running Sagas

Illustrative example, not a universal standard:

~~~text
Over a 30-day window:
- 99.5% of accepted checkout sagas reach a terminal state
  or an owned exception state within 15 minutes.
- 99% of automatic compensations are verified within 10 minutes
  when dependencies meet availability assumptions.
- Zero UNKNOWN payment operations exceed threshold
  without an assigned owner/escalation.
~~~

Define clearly:
- Which workflows count.
- Time windows and exclusions.
- Which states are genuinely terminal.
- What "compensated" means while refunds are still pending.
- Business calendars and external provider downtimes.
- Whether measurement starts at `ACCEPTED` or first event.

An SLO tracking only "HTTP 200 rate" fails to verify business completion. Measure **time-to-terminal**, pending age, and actual business outcomes.

## 31. Reliability and infrastructure

### 31.1. Backup, restore, RPO, and RTO

Saga state is critical data. Losing 30 minutes of Saga DB state can lose records of commands already sent to Payment. Align RPO/RTO policies with business risk, using backups/PITR and restore drills.

Replication is not backup: accidental deletes or corrupt writes replicate to standbys. After any restore, **reconcile against external systems** instead of assuming the database holds all truth.

### 31.2. Broker retention and event replay

If a broker retains events for 3 days while Sagas run for 30 days, never design recovery around re-reading events from day one. Persist durable state or maintain archive/replay policies.

Event replays must avoid re-triggering unintended external side effects. Distinguish projection rebuilds, same-operation retries, and new commands.

### 31.3. Upgrading workflow versions

In-flight Sagas may follow older definitions. During deployments:
- Retain ability to read older state/event schemas during transitions.
- Persist the Saga definition version.
- Provide migration plans or let older Sagas finish under matching logic.
- Test restarts, rollbacks, and rolling deployments.
- Avoid renaming states/steps incompatibly without migrating stored data.

## 32. Common anti-patterns

**1. Saga existing only inside an HTTP request.**  
A crash mid-step loses progress. Persist durable workflow state.

**2. Timeout equals roll back everything.**  
Timeouts only mean the caller missed the outcome; side effects may have committed.

**3. Retrying with a new `operationId`.**  
The same business intent can execute twice.

**4. Treating compensation as SQL rollback.**  
Refunds, stock releases, and shipment cancellations are separate business operations that can fail.

**5. Routing every error to `COMPENSATING`.**  
Transient errors can retry; `UNKNOWN` outcomes must be verified before deciding.

**6. Acknowledging events before committing Saga state.**  
Crashing after ACK and before commit can drop workflow steps.

**7. Storing only `lastStep` and a boolean `success`.**  
Insufficient to know which commands were sent, side effects executed, or compensations remain pending.

**8. Updating state + publishing without an outbox.**  
You can commit state and lose the outbound command/event.

**9. Having an inbox without business idempotency.**  
Distinct `eventId`s can still represent the same business operation.

**10. Choreography without a workflow owner.**  
When events delay or vanish, nobody handles overdue pendings.

**11. Timer fires and immediately writes `FAILED`.**  
Timers must read current state and verify authoritative outcomes.

**12. Worker lease expires while still sending commands.**  
Use versions/fencing and idempotent recipients.

**13. Ignoring late `PaymentSucceeded` because Saga is `CANCELLED`.**  
Drops captured funds and refund obligations.

**14. Missing retry budgets.**  
Causes retry storms during dependency outages.

**15. No manual escalation path.**  
Some provider outcomes cannot be resolved automatically; an owner is required.

**16. Using `traceId` instead of business `operationId`.**  
One Saga spans many requests/traces; traces do not guard side effects.

**17. Relying on a single callback.**  
Callbacks can delay, duplicate, or drop; critical flows need queries/reconciliation.

**18. Marking `COMPENSATED` as soon as a release command is emitted.**  
Must verify compensation completion per policy.

**19. Never testing replay after restart.**  
Happy paths do not prove recoverability.

**20. Not persisting workflow definition versions.**  
Rolling deploys can alter logic under in-flight Sagas.

## 33. Failure-injection and integration tests

Test a Saga system across transaction, message, and side-effect boundaries.

| Test Scenario | What to Verify |
| --- | --- |
| Crash before Saga commit | Client retry with same idempotency key creates no second order |
| Crash after Saga/outbox commit, before publish | Publisher resumes sending the command |
| Crash after publish, before mark-sent | Recipient deduplicates by `operationId` |
| Inventory commits reservation, response lost | Query/retry does not reserve stock twice |
| Payment charge succeeds, response lost | Saga stays `UNKNOWN` and reconciles; no double charge |
| Consumer crashes after Saga commit, before ACK | Redelivery no-ops via inbox/version |
| Two orchestrators claim the same Saga | One transition commits; stale worker cannot overwrite |
| Scheduler timer fires after Saga `COMPLETED` | Timer no-ops |
| `PaymentSucceeded` arrives after compensation starts | Applies late-outcome/refund policy |
| `ReleaseReservation` succeeded, response lost | Compensation retry/query does not increment stock twice |
| Extended broker outage | Pending outbox never drops; alerts/backpressure engage |
| Database restart | Durable Sagas resume cleanly |
| DLQ poison message | Assigned owner and exception path exist |
| New workflow version deployed | Old Sagas resume per contract |
| Client closes browser tab | Workflow continues or finishes per business policy |
| Manual override racing with late event | State guards and audits preserve invariants |

### 33.1. Test: crash between commit and ACK

~~~text
Given:
  Saga S-8421 in WAITING_INVENTORY
  Command reserve-8421 already processed by Inventory

When:
  InventoryReserved E10 is processed by consumer,
  Saga DB COMMITS to WAITING_PAYMENT and writes outbox
  Consumer crashes before broker ACK
  Broker redelivers E10

Then:
  Inbox prevents applying E10 a second time
  Saga retains a single current payment operation
  No new payment command with a new ID is created
  Outbox can safely re-publish the same stable command ID
~~~

### 33.2. Test: timeout after side effect

~~~text
Given:
  Payment provider recorded charge P-8421

When:
  Response is lost
  Saga exceeds step timeout
  Orchestrator restarts

Then:
  Saga does not record PaymentFailed solely from timeout
  Recovery queries P-8421 and verifies outcome
  Never creates charge P-8422 to retry
  State proceeds or compensates per reservation/business policy
~~~

### 33.3. Concurrency tests

Run two workers simultaneously with differing events/timers. Verify optimistic locking/row locks protect transitions and all side effects share the same operation IDs. Mocked unit tests fail to simulate locking, isolation, and broker ACKs; test critical paths against real-like databases and brokers.

### 33.4. Recovery-time tests

Do not test data correctness alone. Measure time to detect stuck Sagas, scheduler resumption time, backlog drain rate, and p95/p99 time-to-terminal post-outage. If recovery causes a 10x traffic spike, tune rate limits and retry budgets.

## 34. Incident playbook for stuck Sagas

Suppose thousands of checkout Sagas sit overdue in `WAITING_PAYMENT`.

**Step 1 — Scope the incident.** When did pendings rise? Is it tied to a region, release, provider, or broker?

**Step 2 — Classify states and operations.** How many payments are genuinely `UNKNOWN`, how many succeeded with delayed events, and how many definitively rejected?

**Step 3 — Protect the system.** Dampen retry storms, cap recovery concurrency, and prevent duplicate charges.

**Step 4 — Cross-check sources of truth.** What does Payment Service/provider report for each `operationId`?

**Step 5 — Recover in controlled batches.** Resume Sagas from durable state using idempotency and fencing.

**Step 6 — Execute compensations.** For charged orders that cannot complete, run refund workflows per policy; for stuck holds, release safely.

**Step 7 — Escalate exceptions.** Unverifiable operations need owners; never delete or mark `FAILED` arbitrarily.

**Step 8 — Verify invariants.** No double charges, no double stock holds, no conflicting order statuses.

**Step 9 — Monitor recovery.** Watch backlog, time-to-terminal, compensation lag, pending age, and errors.

**Step 10 — Postmortem.** Document root cause, failure window, affected records, remediation, new tests, and updated runbooks.

Avoid "quick fixes" that reset all Sagas to `NEW` or rerun steps without reconciling prior side effects.

## 35. Designing transaction boundaries in a Saga

A clean architecture diagram:

~~~mermaid
flowchart TD
    A["API accepts checkout"] --> B[("Order DB: order+saga+outbox transaction")]
    B --> C["Outbox Publisher"]
    C --> D[("Broker")]
    D --> E["Inventory Consumer"]
    E --> F[("Inventory DB: reservation+inbox transaction")]
    F --> G["Inventory outcome event"]
    G --> H["Saga event handler"]
    H --> I[("Saga DB: state+inbox+outbox transaction")]
    I --> J["Next command / timer"]
~~~

The boundaries:

- **Order DB transaction**: creates order, Saga, and outbox.
- **Inventory DB transaction**: persists reservation and dedup marker.
- **Saga DB transaction**: updates guarded state, inbox, and next outbox command.
- **Provider API**: external side effect with its own contract requiring idempotency/lookup.
- **Broker delivery**: can redeliver; does not replace business transactions.

No magic wire merges everything into one commit. Recovery relies on **durable intents + replay-safe operations + authoritative status verification**.

## 36. Costs and trade-offs of long-running Sagas

Sagas unlock multi-service workflows, at real costs:

- Saga state tables, outbox/inbox, schedulers, retention.
- Volume of events/commands and retries.
- Managing step versions, migrations, and long-lived instances.
- Tracing across multiple requests/traces.
- Compensation/reconciliation and manual operations.
- Transaction guards, locks, duplicate handling.
- Provider integrations and business deadline rules.
- On-call load, runbooks, fault-injection testing.

### 36.1. Do not use a Saga when one local transaction suffices

If a business invariant updates two tables inside the same service/database, a local transaction is simpler and stronger than an unnecessary Saga.

If two services must constantly call each other to enforce an indivisible invariant, re-evaluate **bounded contexts and service boundaries** instead of adding another coordinator to patch a misplaced boundary.

### 36.2. When is a workflow engine helpful?

An engine with durable execution, timers, and state history cuts boilerplate for schedulers, retries, versioning, and observability—yet inspect its exact contract, operational model, and limits carefully.

An engine **does not automatically make external payments idempotent**, replace business compensation design, or decide whether a refund settled.

Teams should weigh:
- Building a Saga state machine with database + outbox + scheduler.
- Using a workflow orchestration platform.
- Event-driven choreography paired with lightweight process managers for tracked flows.

Choose based on workflow complexity, volume, SLAs, operational cost, and team skill—not novelty count.

## 37. ADR template for Saga recoverability

~~~markdown
# ADR: Durable checkout Saga and timeout recovery

Status: Accepted (example)
Owner: Order Team

## Context
- Checkout spans Order, Inventory, Payment.
- Each service has its own local transactions.
- Payment provider may return delayed outcomes.
- Duplicate charges or orphaned reservations are unacceptable.
- Sagas may outlive HTTP deadlines.

## Decision
- Order Service owns checkout workflow state.
- Persist sagaId, businessKey, step operation IDs, state,
  version, nextActionAt, deadline, and compensation outcomes.
- Write Saga transitions and outbox commands in one local transaction.
- Receiving services handle commands idempotently by stable operationId.
- Retries use backoff/jitter/budget; timeouts after side effects become UNKNOWN.
- Reconciliation workers query authoritative owners.
- Use optimistic locking and leases/fencing for concurrent workers.
- Never move Saga to terminal until mandatory compensations are verified.

## Non-guarantees
- No ACID transaction across all services.
- External provider APIs do not roll back via SQL transactions.
- Events can arrive duplicated, late, or out of order.
- Compensations do not necessarily restore the world untouched.

## Verification
- Crash after commit before ACK/publish.
- Lost payment success response.
- Duplicate/late events.
- Compensation timeouts.
- Concurrent timer vs. callback.
- Restarts, recovery lag, DLQs, and manual escalation.

## Review triggers
- Time-to-terminal breaches SLO.
- Compensation backlog grows.
- Recovery/on-call cost becomes excessive.
- Workflow complexity outgrows maintainability.
~~~

ADRs clarify **real guarantees and boundaries**, not just pattern names.

## 38. Checklist for implementing a recoverable Saga

- [ ] Saga has a clear owner and defined business outcomes.
- [ ] Every step has a stable `operationId` and side-effect contract.
- [ ] State machine enforces transition guards and terminal semantics.
- [ ] Saga state persists durably prior to dispatching commands.
- [ ] Outbox or equivalent prevents losing publish intents.
- [ ] Consumers have inbox/dedup and business uniqueness constraints.
- [ ] Broker ACK/offset commits only after durable transaction success.
- [ ] Side effects are never retried with a fresh `operationId`.
- [ ] Timeouts after dispatch become `UNKNOWN` when execution is possible.
- [ ] Status queries/reconciliation exist for undetermined outcomes.
- [ ] Compensations carry dedicated `operationId`, state, retries, and audits.
- [ ] Saga never claims compensated until verified.
- [ ] Durable timers, business expirations, and escalation deadlines exist.
- [ ] Multiple workers are guarded by locks/versions/leases/fencing.
- [ ] Late, duplicate, and out-of-order events are handled.
- [ ] Workflow definition versioning and migration policies exist.
- [ ] Retention, backups, restore drills, and RPO/RTO fit business risk.
- [ ] Authorized `GET` status/notifications exist for clients.
- [ ] Dashboards track pending age, time-to-terminal, and retry/compensation lag.
- [ ] Manual review owners and runbooks are established.
- [ ] Fault-injection tests cover crashes, timeouts, restarts, duplicates, and late events.
- [ ] Sagas are not used where a single local transaction suffices.

## 39. Case exercises

### Exercise A — Payment succeeded, Saga lost the response

Order Saga emits `ChargePayment(P-8421)`. The provider records the charge, Payment Service emits the event, yet the broker fails and Saga misses it. After 20 seconds, a timer fires.

Design:
1. Which state the Saga should persist.
2. Which `operationId` must stay unchanged.
3. Which authoritative source verifies it.
4. How to decide retry/query and when to escalate.
5. If the inventory hold expired, how to handle refund/compensation.
6. Which test proves no duplicate charge occurs.

### Exercise B — Orchestrator crashes after publish

Saga writes `WAITING_INVENTORY`, publishes `ReserveInventory`, and crashes before marking outbox sent. On restart, the publisher re-sends the same command.

Explain how Inventory deduplicates, how Saga handles duplicate `InventoryReserved`, and why you never need to assume the broker delivers messages once.

### Exercise C — Cancellation race

User requests cancellation just as `PaymentSucceeded` and an expiration timer arrive concurrently. Define the state machine, transition guards, compensation, and how to prevent overwriting a validly committed outcome.

### Exercise D — 3-day workflow

A B2B onboarding Saga involves document verification, manual approval, provisioning access, and sending emails. Define business deadlines, durable timers, waiting states, manual approval, cancellation, and resumption across rolling deployments.

### Exercise E — 100,000 stuck Sagas after an outage

The broker is down 30 minutes; upon recovery, 100,000 Sagas are due for retry. Design batch claiming, priority, rate limits, backpressure, retry jitter, recovery SLOs, and monitoring to avoid overwhelming downstream services.

### Exercise F — Compensation failure

Inventory release executed yet its response was lost; concurrently, Payment refund is pending. Show why Saga cannot yet report "all compensations completed," how to query each owner, and design an honest status API.

## 40. Self-check questions

1. Why is a Saga not like a global ACID transaction?
2. When should you pick orchestration over choreography?
3. Why does choreography still require a workflow owner?
4. What durable data must a Saga persist to resume cleanly?
5. How does a step timeout differ from business expiration?
6. Why does a timeout after `ChargePayment` not prove payment failed?
7. Which boundary failure does Transactional Outbox solve?
8. Why can an outbox publisher emit duplicate commands?
9. How should inbox markers and business state be committed?
10. How do `eventId` and `operationId` serve different deduplication purposes?
11. If a Saga process dies after Inventory commits, what should recovery do?
12. Why is compensation not identical to SQL rollback?
13. Do `ReleaseReservation` and `Refund` require idempotency?
14. Why can a `COMPENSATING` Saga remain running for a long time?
15. When `PaymentSucceeded` arrives after Saga is `CANCELLED`, what must happen?
16. How does a durable timer differ from an in-memory `setTimeout`?
17. Why must timers read current state before transitioning?
18. How can lease expiration cause two workers to act concurrently?
19. What does optimistic locking protect, and what does it not protect?
20. Which authoritative sources should reconciliation query?
21. Is retry exhaustion a terminal business failure?
22. When is manual review required, and what audit data must accompany it?
23. How must workflow definition versions behave during rolling deployments?
24. Which SLIs measure Saga health beyond HTTP 200?
25. How can you accurately test crashing between `COMMIT` and `ACK`?
26. Why should you not replay a Saga from step one after restart?
27. How does cancelling a Saga differ from aborting an HTTP request?
28. When should you use a local transaction instead of a Saga?
29. What does a workflow engine solve, and what remains business responsibility?
30. How do you prove a long-running Saga is never abandoned after an outage?

## 41. Conclusion

**A reliable Saga knows more than the happy path; it knows where to resume after crashes, what to wait for when outcomes are uncertain, and how to compensate without duplicating side effects.**

In distributed transactions, timeouts, late events, message redeliveries, duplicate timers, and instance restarts are normal conditions that must be modeled explicitly. Persist Saga state durably, give every step a stable operation ID, guard every state transition, publish commands/events safely, and make every receiver idempotent.

When an external side effect may have occurred, **never guess the outcome from a network error**: query authoritative sources, reconcile, and preserve explicit intermediate states with clear owners. Compensations must be verified like new business operations, not treated as magical rollbacks. For long-running processes, durable timers, schedulers, retry budgets, manual escalation, audits, metrics, and time-to-terminal SLOs ensure work is never forgotten.

The ultimate goal is not "Sagas always finish instantly," but **every accepted Saga has a verifiable path to a valid outcome or managed exception state, even across failures and multiple recoveries**.

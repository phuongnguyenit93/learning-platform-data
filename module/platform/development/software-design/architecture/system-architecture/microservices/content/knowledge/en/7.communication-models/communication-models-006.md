# Ownership of Processing Deadlines and Final Outcomes

## 1. The Core Problem in Distributed Communication

In microservices systems, an invocation raises more than “which service performs this task?”—it raises two even more important questions:

1. **Who decides how long the caller waits?**
2. **Who is responsible for determining and persisting the final business outcome, even after the caller has stopped waiting?**

These two responsibilities are related but **not identical**. An HTTP client might enforce an 800 ms request timeout, while a payment workflow may need seconds or minutes to obtain a final outcome from the provider. A client stopping its wait after 800 ms does not automatically cancel a payment transaction that was already sent or processed.

For example, Order Service asks Payment Service to collect payment. After 1 second, Order times out. There are at least four possibilities:

- Payment never received the request.
- Payment received it but has not processed it yet.
- Payment sent the command to the payment gateway; the result is still pending.
- Payment persisted a successful outcome, yet the response was delayed or lost on the network.

From Order’s perspective, all four cases produce the same timeout error. Therefore, **a timeout is an outcome of waiting, not necessarily the outcome of the business operation**.

A reliable communication design must clearly assign:

- **Deadline owner:** the component that sets time bounds and decides when to stop waiting or stop work.
- **Operation owner:** the component responsible for identifying, executing, and persisting an operation’s state.
- **Final outcome owner:** the component with authority to record and serve the terminal state of a business workflow.
- **Recovery owner:** the component that keeps checking, retrying, reconciling, or compensating when outcomes remain uncertain.

One component may hold multiple roles, yet work must never be left “floating” because each service assumed another service would take responsibility.

## 2. Distinguishing Four Commonly Conflated Time Concepts

| Time concept | Question answered | Example | Typical decision owner |
| --- | --- | --- | --- |
| Request timeout | How long does a caller wait for a single exchange? | HTTP client waits 900 ms for Payment | Caller, within system policy bounds |
| End-to-end deadline | How much useful time remains for the entire synchronous operation? | Checkout API must reply within 2 seconds | Request originator or coordinating application |
| Business expiration | Until when is a business object valid? | Stock reservation expires after 15 minutes | Service owning the business rules |
| Workflow completion deadline | How long does the workflow have to reach a final state or exception handling? | Payment reconciliation within a committed window | Workflow/process owner and business policy |

These numbers are illustrative only. No single default timeout or TTL fits every system.

### 2.1. Request timeout does not equal business expiration

Suppose a customer clicks “Place Order” and the browser waits up to 5 seconds. That wait serves user experience. If a stock reservation has a 15-minute expiration, that is an **inventory business rule**—there is no reason for it to equal 5 seconds.

Likewise, if a payment needs reconciliation over 10 minutes, terminating an HTTP request after 5 seconds **does not** erase the 10-minute reconciliation duty.

A common mistake is using an HTTP timeout timestamp to immediately mark an order FAILED while Payment or Inventory may have succeeded. That leaves order state inconsistent with the real world.

### 2.2. End-to-end deadline does not equal per-layer timeout

A request often traverses multiple layers:

~~~text
Client -> Gateway -> Order -> Payment -> Payment Provider
          1.8 s      1.4 s    0.9 s
~~~

If every layer grants a fresh 2-second budget downstream, work can run far longer than the original limit and waste resources. The **overall deadline** should be propagated or recalculated into a **remaining budget**, accounting for validation, queuing, serialization, and local overhead.

A connection timeout only bounds establishing a connection. A read timeout in a particular library may only bound waiting between packets rather than the entire request duration. When designing, know the exact semantics of your HTTP/RPC client.

### 2.3. Wall-clock time, duration, and clock skew

Deadlines can be represented as an **absolute timestamp** or a **remaining duration**. Both carry risks:

- Absolute timestamps must account for clock skew across machines.
- Remaining durations must subtract elapsed time spent crossing gateways, queues, and services.
- Database timestamps need reliable clocks, uniform time zones, and consistent comparison rules.
- In-process timeouts should rely on monotonic clocks where supported by the runtime so system clock adjustments do not distort duration measurements.

Never blindly trust deadlines supplied by external clients: a client might request excessively long deadlines or manipulate headers to tie up resources. The server must enforce a **system-controlled upper bound**.

## 3. Who Owns Each Responsibility?

A pragmatic assignment:

| Component | Appropriate responsibility | Should not assume |
| --- | --- | --- |
| Browser/mobile | Choose UI wait limits; store operationId; re-query when needed | Closing a tab cancels the transaction |
| API Gateway/BFF | Bound edge resources; authenticate; propagate deadlines and correlation context | Gateway timeout is the final business outcome |
| Caller service | Set call timeouts/retry budgets; handle errors/unknowns per contract | Authority to declare another service’s operation unexecuted |
| Operation-owning service | Execute and persist operation state, prevent duplicates, expose status | Returning a success response completes all downstream tasks |
| Saga/workflow coordinator | Maintain workflow state, schedule next/compensating steps, decide defined transitions | HTTP thread is the sole place holding progress |
| Database/broker | Durably store data and deliver messages per contract | Deciding on its own whether an order is confirmed |
| Reconciliation job | Find overdue pending items and drive them to clear states or exception queues | Unilaterally writing FAILED before real money outcome is known |
| Operations team | Monitor SLOs, handle exceptions, remediate incidents, and audit | Compensating for missing state ownership in system design |

Example in an e-commerce platform:

- **Payment Service** owns the outcome of a payment attempt and interactions with the payment provider.
- **Inventory Service** owns stock reservation, release outcomes, and inventory rules.
- **Order Service** or a designated workflow coordinator owns the **final order status** based on verified results.
- **Gateway** owns how the client is answered within the permitted HTTP wait window.

Do not lump every “owner” into a single generic concept. Owning a payment outcome differs from owning an order outcome.

## 4. Data Ownership Is the Foundation of Outcome Authority

To determine final outcomes accurately, establish the **authoritative source of truth** for each state:

- Order Service decides whether an order is PENDING, CONFIRMED, CANCELLED, or FAILED according to the order state machine.
- Payment Service decides whether a payment attempt is verified as SUCCEEDED, FAILED, or still UNKNOWN/PENDING.
- Inventory Service decides whether a reservation is ACTIVE, RELEASED, or EXPIRED.
- Other services receive information via APIs or events instead of arbitrarily updating the owner’s tables.

For instance, Payment reporting SUCCEEDED does not automatically mean Order becomes CONFIRMED. Order must still check reservation conditions, business deadlines, and other invariants. Conversely, if an Order already expired, a late payment-success event may trigger a **refund or exception workflow** rather than overturning a closed decision.

**There is no single “shared final state” across all aggregates.** The system must clearly define each operation’s final outcome and how it contributes to the broader workflow.

### 4.1. Decider vs. notifier

An outcome-owning service can emit an event, e.g.:

~~~json
{
  "eventId": "evt-pay-102",
  "eventType": "PaymentSucceeded",
  "schemaVersion": 1,
  "paymentId": "pay-8421-1",
  "orderId": "8421",
  "occurredAt": "2026-11-11T10:45:00Z"
}
~~~

The event states what Payment recorded under its contract. Order receives the event, inspects order status, and applies transition rules. **Events should not be commands forcing every consumer to mutate data regardless of current state.**

To prevent invalid updates, services can use versions, expected-state checks, unique constraints, optimistic locking, and idempotent event handling.

## 5. Distinguishing “Accepted”, “In Progress”, and “Completed”

A communication contract should distinguish at least three outcomes:

1. **Accepted:** a valid request was received and persisted durably enough to continue; work may still be unfinished.
2. **In progress / pending:** the system is executing or awaiting external results, with a tracking mechanism.
3. **Terminal outcome:** a final state machine outcome determined and durably recorded—such as SUCCEEDED, FAILED, or CANCELLED with explicit business semantics.

Never return “payment succeeded” just because a message entered a queue. Never treat a request timeout as “order failed” when a transaction might already have committed.

### 5.1. Interpreting HTTP 200/201/202 by contract

- **200 OK** may carry current status; whether it means “completed” or “processing” is defined in the response contract.
- **201 Created** usually confirms a resource was created; that resource may still have an ongoing workflow.
- **202 Accepted** fits when a request was accepted for deferred processing and the final outcome is not ready yet. Return an operationId and status tracking path.
- **4xx/5xx** describe HTTP processing outcomes per contract; they do not automatically determine whether side effects happened in every dependency.

Example checkout submission from UI:

~~~http
POST /v1/orders
Idempotency-Key: checkout-session-321
Content-Type: application/json

{
  "cartId": "cart-321",
  "paymentMethodId": "pm-token-7"
}
~~~

When the workflow has not finished yet but is safely persisted, a response can be:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-operations/op-8421
Retry-After: 2
Content-Type: application/json

{
  "operationId": "op-8421",
  "orderId": "8421",
  "status": "PENDING",
  "statusUrl": "/v1/order-operations/op-8421"
}
~~~

Specific header and payload usage must follow product contracts. Retry-After is only a hint for when to check again; the system must enforce polling rate limits.

When the client queries status:

~~~http
GET /v1/order-operations/op-8421
~~~

Example response:

~~~json
{
  "operationId": "op-8421",
  "orderId": "8421",
  "status": "CONFIRMED",
  "terminal": true,
  "completedAt": "2026-11-11T10:46:20Z"
}
~~~

Here, the operation-owning service guarantees the meaning of **terminal=true**. Do not rely solely on status strings in the UI without server-side business rules and persistence.

## 6. Designing State Machines So Outcomes Are Never Abandoned

A workflow should not have only SUCCESS/FAILURE if distributed steps can finish late.

Illustrative order state machine:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> RESERVING
    RESERVING --> AWAITING_PAYMENT: Stock reserved
    RESERVING --> REJECTED: Out of stock
    AWAITING_PAYMENT --> CONFIRMED: Payment succeeded, order valid
    AWAITING_PAYMENT --> CANCEL_REQUESTED: Expired/customer cancelled
    CANCEL_REQUESTED --> CANCELLED: Compensation completed
    AWAITING_PAYMENT --> FAILED: Payment explicitly failed
    CANCEL_REQUESTED --> NEEDS_RECONCILIATION: Outcome unclear
    NEEDS_RECONCILIATION --> CANCELLED: Reconciled and compensated
    NEEDS_RECONCILIATION --> CONFIRMED: Valid outcome per policy
    CONFIRMED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
    FAILED --> [*]
~~~

This is an educational example, not a mandatory state machine. States, transition conditions, and late-payment rules must reflect real business policies.

### 6.1. What does “terminal” mean?

**Terminal state** usually means the workflow reached a defined conclusion and will not continue along normal forward transitions. However, real life can still bring refunds, chargebacks, returns, or subsequently discovered errors.

Instead of rewriting a historical transaction from SUCCEEDED to “never succeeded”, a model can record a **separate compensating event** like REFUND_SUCCEEDED while preserving audit history. Exact modeling must follow accounting and product rules.

### 6.2. State transitions must be guarded

When callbacks, pollers, retry workers, and timeout handlers can run concurrently, you need:

- One authoritative data store owning the state.
- Transitions validated against **current state**, not message arrival order.
- Idempotency for repeated events/commands.
- Versioning or optimistic locking to prevent concurrent handlers from overwriting each other.
- Audit logging capturing operationId, cause, actor, and timestamp.
- Handling for late-arriving events, including after terminal states.

For instance, a timeout handler must never move an order to FAILED just because it executed later than a PaymentSucceeded callback that already confirmed success.

## 7. Allocating Deadlines Across a Call Chain

Suppose a system commits to returning an API response within 1,500 ms at a specified load. An illustrative budget could be:

| Step on critical path | Budget |
| --- | ---: |
| Gateway and authentication | 100 ms |
| Order validation and state persistence | 160 ms |
| Inventory reserve | 300 ms |
| Payment init | 500 ms |
| Network, serialization, headroom | 240 ms |
| Safety buffer and response | 200 ms |
| **Total** | **1,500 ms** |

This is a hypothetical budget, not a standard SLO. If payment takes longer, Order can return **202 + operationId** and continue processing durably instead of exceeding the wait limit. Clearly communicate whether the user sees an order that is **accepted** versus **confirmed**.

### 7.1. Division of rules between caller and callee

The **caller** decides how long it is willing to wait and how many resources to dedicate to one call. The **callee** decides how to handle the request within its capacity and contract. If the callee cannot finish within the deadline, it may:

- Reject immediately if the request will lose value and no side effects occurred yet.
- Accept the request and return an **operationId** under an explicit async contract.
- Return current status along with lookup details and business deadlines.
- Safely abort cancellable portions of work while retaining duty to reconcile any side effects already triggered.

The caller must not treat its own timeout as a direct command deleting business state owned by the callee. Nor should the callee hold synchronous requests indefinitely when it can proactively reject, durably queue, or report pending.

### 7.2. Deadline propagation and authority to cap limits

gRPC supports propagating deadlines and cancellation metadata. REST can use client timeouts plus remaining-time metadata across trusted internal hops. A practical rule:

~~~text
effectiveDeadline = min(
    upstreamDeadline,
    localMaximumDeadline,
    businessCutoffIfApplicable
)
~~~

If downstream receives no valid deadline, apply a safe internal default. Subtract elapsed time at each hop. Never let an external header extend execution time indefinitely.

Do not force every asynchronous message to share an HTTP wait-time deadline. Durable workflows maintain their own expiration schedules and slow-path handling.

## 8. Who Owns Cancellation Authority?

**Cancel request** and **cancel completed** are two different events.

- A user clicking “Cancel” may represent **intent to cancel**, not confirmation that all side effects have been compensated.
- A caller timeout stops waiting for a response, yet committed work in the callee is not automatically erased.
- If a step has not started, the system can usually abort it.
- If an external provider was already called, clarify whether the provider supports cancellation or requires refund/compensation.
- If an Order is CONFIRMED and already shipped, “cancelling the order” may become a separate returns workflow.

A safe API can return:

~~~json
{
  "orderId": "8421",
  "status": "CANCEL_REQUESTED",
  "terminal": false,
  "message": "Cancellation request accepted and is being processed"
}
~~~

Only once required steps finish does Order report CANCELLED per domain definition. Avoid displaying “Fully cancelled” while funds are still unrefunded or stock remains held without explaining the state.

### 8.1. Cancellation and race conditions

Suppose two processes run close together:

~~~text
T1: Payment callback reports success
T2: Timer sees order expired and proposes cancellation
T3: Callback handler and timer both read PENDING
T4: Both attempt to write a new state
~~~

Unconditional updates let one handler overwrite the other. Design **compare-and-set on version/state**, verify invariants, and define late-arrival rules.

A transition failing because version changed is not necessarily a system error: the handler should reload current state and re-evaluate rules rather than forcing an overwrite.

## 9. Final Outcomes Must Have an Accountable Owner

A workflow often spans multiple services. If each party simply fires and forgets, unfinished operations can linger indefinitely.

Two common organizational styles:

**Orchestration:** a workflow coordinator holds end-to-end process state and directs steps. For example, Order Process Manager requests stock reservation, initiates payment, tracks outcomes, runs compensations, and finalizes the order. It is accountable for workflow completion while each service still owns its local transactions.

**Choreography:** services react to events. For example, InventoryReserved triggers PaymentRequested, and PaymentSucceeded leads to OrderConfirmed. A central coordinator directing every step is not mandatory, yet **you must still designate who owns final state and handles missing events**.

Choreography does not mean ownerless. If an event fails or arrives late, something must know which orders are stalled, who acts, and who has authority to settle the outcome.

### 9.1. Workflow owner vs. step owner

| Scope | Step owner | Workflow owner |
| --- | --- | --- |
| Stock hold | Inventory Service | Order/Saga tracking outcome to advance |
| Payment collection | Payment Service | Order/Saga waiting or reconciling before confirming order |
| Send email | Notification Service | Workflow may confirm order without waiting for email |
| Finalize order | Order Service | Order or authorized coordinator |
| Refund | Payment Service | Order/Returns workflow tracking policy completion |
| Pending recovery | Each service handles its own part | Workflow owner locates and resolves open operations |

Confirm which business steps are **mandatory** for terminal state. For example, an email delivery failure should not alter the fact that payment was captured and the order confirmed.

### 9.2. Workflows should not live only inside an HTTP request

If a coordinator keeps progress solely in RAM or on an HTTP thread’s call stack, a single restart loses state and abandons work. For workflows that span time or cause side effects:

- Persist **operationId and state** durably.
- Record completed steps and verified outcomes.
- Run reliable timers/job schedulers to detect expirations.
- Support idempotent replay after restarts.
- Store enough evidence for lookup, reconciliation, and compensation.
- Enforce appropriate data retention and audit policies.

This separates an API that merely “accepted work” from a system truly **accountable for finishing or handling exceptions**.

## 10. End-to-End Example: Order Creation, Stock Reservation, and Payment

Suppose a customer places order 8421 requiring stock reservation and payment. Participants are Client, Gateway, Order, Inventory, Payment, and the Payment Provider.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant G as Gateway
    participant O as Order/Workflow Owner
    participant I as Inventory
    participant P as Payment
    participant X as Payment Provider
    U->>G: POST /orders, idempotencyKey
    G->>O: Submit order (remaining deadline)
    O->>O: Persist order PENDING + operationId
    O->>I: Reserve(orderId, reservationKey)
    I-->>O: Reservation ACTIVE
    O->>P: Authorize(paymentId, paymentKey)
    P->>X: Request payment
    Note over U,O: HTTP deadline may expire while Payment is still processing
    O-->>G: ACCEPTED + status URL
    G-->>U: 202 PENDING
    X-->>P: Provider result
    P->>P: Persist payment outcome
    P-->>O: PaymentSucceeded event
    O->>O: Verify inventory and transition CONFIRMED
    U->>O: GET /operations/{operationId}
    O-->>U: CONFIRMED (terminal)
~~~

In the diagram, returning 202 depends on the deadline and real-time progress; it is not mandatory on every run. If the final result finishes within the allowed wait window, the API may return the final outcome directly per contract.

### 10.1. Identifiers that must stay distinct

| Identifier | Purpose | Suggested scope |
| --- | --- | --- |
| orderId | Business order identity | Across order lifecycle |
| operationId | Tracked request/workflow identity | Across retries, polling, and recovery |
| paymentId | Payment attempt or payment intent identity | Payment Service and provider |
| reservationId | Stock hold identity | Inventory Service |
| idempotencyKey | Prevents duplicate effects of the same request | Per operation contract |
| traceId | Links spans for diagnostics | Across instrumented technical hops |
| eventId | Prevents duplicate event handling and aids audit | Broker/consumer and storage |

**traceId does not replace idempotencyKey.** One workflow can span multiple requests, retries, and scheduled jobs—each with a distinct traceId yet sharing the same operationId.

### 10.2. Success path

1. Order persists the PENDING order with an operationId.
2. Inventory confirms reservationId.
3. Payment verifies the transaction and persists SUCCEEDED.
4. Order receives the trusted result, checks state and business conditions.
5. Order transitions to CONFIRMED inside its transaction and emits needed events.
6. Client polls or receives notifications and observes the terminal outcome.

Each service decides local state; Order owns the terminal outcome of the **order**.

### 10.3. Timeout path right after Payment processes

1. Order calls Payment with a fixed paymentId.
2. Payment persists a successful payment outcome.
3. Network drops before Order receives the response.
4. Order hits its wait deadline.
5. Order records a pending-verification state and returns PENDING or a clear contractual status.
6. A worker queries Payment by paymentId, or awaits a verified callback/event.
7. Once evidence is sufficient, Order applies the appropriate state transition.

**Key takeaway:** a response-transmission error is not proof that money was not collected. Never generate a new paymentId just to retry quickly.

### 10.4. Expired order with late payment success

An order’s stock reservation may expire before Payment confirms. When PaymentSucceeded arrives late, Order must apply pre-agreed rules:

- If still valid and completable, finalize per approved policy.
- If the order cannot be completed, request a refund/compensation.
- If provider status is unclear, set NEEDS_RECONCILIATION.
- Write an audit record explaining why the final outcome was chosen.
- Never silently drop a payment-success event merely because the order was CANCELLED.

Refunds have their own state and owner; an order being CANCELLED does not prove the refund completed.

### 10.5. Duplicate or out-of-order callbacks

Payment providers can send multiple callbacks. Payment Service must verify signatures, event IDs, manage states per provider contract, and ignore or flag invalid transitions.

Order receiving PaymentSucceeded twice must process idempotently. If an older event arrives after a newer one, Order must not overwrite terminal state purely based on arrival order.

## 11. Who Owns Retries and Post-Retry Outcomes?

A caller can retry a network request, but the **side-effect owner** must ensure the same operation is not executed twice unintentionally.

A minimal retry policy needs:

- Classification of retryable vs. non-retryable errors per contract.
- Caps on attempts, backoff, jitter, and deadlines.
- Stable idempotencyKeys for side-effecting operations.
- Avoiding uncoordinated retries across gateway, SDK, and services simultaneously.
- Never generating a new operationId when retrying an existing operation.
- Recording states and attempts for reconciliation.

For example, Gateway retrying 3 times and Order retrying Payment 3 times can produce up to 9 Payment calls for a single inbound request. That creates **retry amplification** risk when dependencies are overloaded. Designate which layer owns retries and share an overall budget.

### 11.1. Retrying does not extend business deadlines

Suppose a reservation is valid only until 10:15. If a retry begins at 10:16, it must not automatically extend the reservation simply because an HTTP client wants to finish. **Business deadlines** must be enforced by Inventory/Order according to contract.

Likewise, a payment may require continued reconciliation after an HTTP timeout, yet it still should not run indefinitely without termination conditions, alerts, or an accountable owner.

### 11.2. Error groups requiring different handlers

| Event | Meaning | Primary handler |
| --- | --- | --- |
| Invalid request | Fails input contract | Caller fixes request |
| Explicit business rejection | E.g., out of stock or card clearly declined | Domain owner records outcome; workflow reacts |
| Retryable network error | Potentially recoverable on retry | Caller performs bounded retry with idempotency |
| Ambiguous after side effect | Unclear whether transaction executed | Operation owner provides status; workflow reconciles |
| Business expiry | Business validity window ended | Domain/workflow owner applies state transition |
| Missing callback | Final information has not arrived | Payment/provider adapter and recovery worker |
| Poison message | Event fails repeatedly | Consumer owner and dead-letter process |
| Unverifiable final state | Exception needing investigation | Workflow owner, operations, and business team |

Do not lump everything into a generic TIMEOUT error and mark the workflow FAILED.

## 12. Channels for Delivering Final Outcomes

A workflow may outlast HTTP wait times. Common delivery patterns include:

### 12.1. Status polling

The client keeps operationId and periodically calls GET. The API returns current status, a terminal flag, update timestamp, classified error codes if any, and reasonable polling guidance.

Pros: simple to implement, survives closing browser tabs. Cons: extra traffic and notification delay between polls. Enforce rate limits/backoff; avoid tight polling loops with tiny intervals.

### 12.2. Webhook/callback

A service or provider calls a registered endpoint to notify completion. Pros: reduces polling, delivers outcomes close to completion time. Cons: callbacks can be delayed, duplicated, temporarily dropped, or arrive out of order.

Receivers must verify origin authenticity, prevent replays, process idempotently, and maintain fallback reconciliation when callbacks never arrive. **Callbacks are not always the ultimate source of truth; check the owner’s contract and state.**

### 12.3. Events/messages

The owner emits an event upon state transitions. Consumers handle them using eventId and version. A transactional outbox reduces the risk of DB commit succeeding while publish fails. Events can arrive late or be replayed, so consumer state must be guarded.

### 12.4. SSE/WebSocket

Real-time UIs can receive status pushes via SSE or WebSocket. Still, when connections drop or clients go offline, implement **reconnect and state reload from the authoritative source**. Real-time channels only distribute notifications; they should not be the sole storage of outcomes.

### 12.5. Combining multiple channels

A practical design can use:

- GET status as the reliable contract for recovery.
- Events/webhooks to minimize outcome discovery delay.
- Fallback polling when events/webhooks are delayed.
- Reconciliation jobs to sweep stalled operations.

Multiple channels may deliver the same outcome more than once; consumers must treat that as normal.

## 13. Durable State and Timers So Work Is Never Forgotten

Long-running workflows must not rely solely on a process’s memory or an in-memory timer in a single instance.

Illustrative logical state table:

~~~text
order_operations
-------------------------
operation_id        PK
order_id
status
version
business_expires_at
next_check_at
created_at
updated_at
last_error_code
retry_count
~~~

This illustrates the structure; production systems can split event histories, payment states, and audit logs into suitable tables.

A scheduled worker can:

1. Select non-terminal operations whose next_check_at is due.
2. Claim work using leases/locks so duplicate workers do not process simultaneously.
3. Query the owner’s state for the awaited step.
4. Apply valid transitions, updating attempt count and next check time.
5. If past business deadline, execute expiration or compensation workflows.
6. If unverifiable, transition to an exception state with alerting.
7. Record metrics and audit logs, avoiding infinite retries.

### 13.1. A firing timer is not an unconditional FAILED command

Suppose an expiration timer is scheduled for 10:15. At 10:15:01, a payment-success callback arrives too. The worker must evaluate current state and transition rules at execution time, not rely on a stale snapshot.

In relational databases, use **conditional updates**, optimistic locking, or appropriate transactions so only one valid transition commits. Upon conflict, the worker reloads the latest state and decides next steps.

### 13.2. Connection loss while persisting outcomes

If a worker commits a terminal state and then receives a network error from the database, the worker itself faces an ambiguous result. It must re-read by operationId or use idempotent commands to verify. The rule “timeout does not prove unexecuted” also applies between workers and databases.

### 13.3. Recovery after restarts

After an instance crashes and restarts, PENDING operations must be discoverable from durable storage. Schedulers/workers can re-run, provided every step blocks duplication. That is why holding state purely in HTTP threads or RAM variables is inadequate for workflows with real-world effects.

## 14. Transactional Outbox, Inbox, and Consistency

A common risk:

~~~text
Order COMMITS CONFIRMED state
Order intends to publish OrderConfirmed
Process crashes before sending the message
~~~

If publishing is a separate call outside the transaction, notifications can be lost. **Transactional Outbox** writes business state and an outbox row in the same local transaction, and a publisher relays the event to the broker afterward.

~~~text
BEGIN TRANSACTION
  UPDATE orders SET status = CONFIRMED
  INSERT INTO outbox(event_id, order_id, event_type, payload)
COMMIT

Publisher:
  read outbox -> publish to broker -> mark published

Consumer:
  deduplicate event_id -> process -> write checkpoint/inbox
~~~

The publisher can resend events if acknowledgments are lost. Thus consumers need idempotent duplicate handling; an **Inbox/deduplication table** tracks processed events. Exact designs must specify appropriate transaction and storage boundaries.

Outbox/Inbox does not guarantee end-to-end “exactly once” across external non-DB side effects. You still must manage local transactions, payment provider semantics, idempotency, and reconciliation.

## 15. Compensation, Refunds, and Layered Final Flows

In an order, **a completed step is not necessarily erased from history when the broader workflow fails**.

Examples:

- Inventory reserved stock; Payment explicitly declined -> release reservation.
- Payment captured funds, but Order cannot confirm -> initiate refund or alternative business resolution.
- Refund API timed out -> refund state is unknown and must be queried; do not declare refund failed or succeeded without proof.
- Notification email failed -> retry email without altering payment or order outcomes.

A **Saga** can coordinate local steps and compensating actions. However, compensation is not an atomic cross-system rollback; refunds and shipments carry distinct legal, financial, and operational consequences.

Define separately:

1. When is the order workflow terminal?
2. What states belong to the refund/return workflow?
3. What status does the user see while a refund is pending?
4. Who gets alerted if a refund misses its deadline?
5. How is audit history stored?

If product policy closes an Order as CANCELLED before the refund completes, the API/UI must clearly communicate **refund in progress** so users are not misled into thinking funds have already returned.

## 16. Designing a Status API Shared Across Channels

An operation-tracking API might expose a contract like:

~~~http
GET /v1/operations/op-8421
Accept: application/json
~~~

~~~json
{
  "operationId": "op-8421",
  "kind": "PLACE_ORDER",
  "resourceId": "8421",
  "status": "AWAITING_PAYMENT",
  "terminal": false,
  "businessExpiresAt": "2026-11-11T11:00:00Z",
  "nextSuggestedPollSeconds": 3,
  "updatedAt": "2026-11-11T10:46:20Z"
}
~~~

Once closed:

~~~json
{
  "operationId": "op-8421",
  "kind": "PLACE_ORDER",
  "resourceId": "8421",
  "status": "CANCELLED",
  "terminal": true,
  "outcomeCode": "PAYMENT_NOT_CONFIRMED_BEFORE_EXPIRY",
  "completedAt": "2026-11-11T11:00:10Z",
  "relatedProcess": {
    "kind": "REFUND",
    "status": "IN_PROGRESS"
  }
}
~~~

This sample illustrates a contract; it does not claim every timeout must end in CANCELLED. **OutcomeCode must have defined semantics and must never contradict verified payment outcomes.**

### 16.1. Useful fields

- operationId stable across retries.
- Clear status, with terminal flag derived from the state machine.
- Stable business outcome codes for clients to branch on.
- Meaningful timestamps without exposing unnecessary internal server times.
- Optional authorized links to related resources.
- Retry-After or bounded polling hints.
- Version/ETag if supporting conditional requests.
- Separate compensation status when side effects require reversal.

### 16.2. Securing the status API

An operationId does not grant access permission. The API must authenticate and authorize callers so one user cannot view another customer’s transaction status or data. Never embed card numbers, secrets, or tokens in operationIds, URLs, logs, or callback payloads.

Webhooks must verify signatures, timestamps, and replay protection per provider contract. Broker events require producer/consumer ACLs, sensitive-data protection, and secret rotation mechanisms.

## 17. Java/Spring Boot Code Example: Separating Acceptance From Completion

In Spring Boot, an endpoint can persist an operation and return 202. The following is **responsibility-illustrating code**, not a full application:

~~~java
@RestController
@RequestMapping("/v1/order-operations")
class OrderOperationController {

    private final OrderOperationService service;

    OrderOperationController(OrderOperationService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<OperationAccepted> start(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody CreateOrderCommand command) {
        OperationAccepted accepted = service.accept(key, command);
        return ResponseEntity
            .accepted()
            .location(URI.create("/v1/order-operations/"
                    + accepted.operationId()))
            .body(accepted);
    }

    @GetMapping("/{operationId}")
    OperationView status(@PathVariable String operationId) {
        return service.getAuthorizedView(operationId);
    }
}

record OperationAccepted(
        String operationId,
        String orderId,
        String status) {}

record OperationView(
        String operationId,
        String orderId,
        String status,
        boolean terminal) {}
~~~

In production, request acceptance must pair with authentication/authorization, validation, durable transactions, idempotency-key race prevention, and rate limits. **Accepting a request and spawning a non-durable background task** is insufficient for financially impactful workflows.

A service can expose business boundaries like:

~~~java
interface OrderWorkflow {
    OperationAccepted accept(String idempotencyKey,
                             CreateOrderCommand command);

    void onInventoryReserved(String operationId,
                             String reservationId);

    void onPaymentSucceeded(String operationId,
                            String paymentId);

    void onPaymentFailed(String operationId,
                         String reasonCode);

    void reconcilePending(String operationId);

    OperationView getAuthorizedView(String operationId);
}
~~~

These methods only denote use cases. Correct implementation still requires:

- Transactions saving state and outbox rows.
- Transition guards checking current state and version.
- Handling duplicate messages/callbacks.
- Scheduled timers and reconciliation.
- Authorization checks on reads and writes.
- Handling late callbacks and compensation.
- Observability via operationId and traceId.

Do not assume having these method signatures makes a workflow durable; durability lives in the **storage contract and state machine rules**.

## 18. Pseudocode for Competing Callbacks and Timers

Example PaymentSucceeded handler:

~~~text
onPaymentSucceeded(event):
    verifyEventSourceAndSchema(event)

    if inboxAlreadyProcessed(event.eventId):
        return ACK

    transaction:
        markEventForDeduplication(event.eventId)
        op = loadOperationForUpdate(event.operationId)

        if op.status == CONFIRMED:
            recordDuplicateAsNoop()
            commit
            return ACK

        if op.status is still eligible for confirmation
           and inventory reservation is valid:
            transition(op, CONFIRMED)
            appendOutbox(OrderConfirmed)

        else:
            recordLatePaymentOutcome(op, event)
            startCompensationOrEscalationAccordingToPolicy(op)

    commit
    return ACK
~~~

Example expiration timer:

~~~text
onBusinessExpiry(operationId):
    transaction:
        op = loadOperationForUpdate(operationId)

        if op is terminal:
            return NOOP

        if currentTime < op.businessExpiresAt:
            scheduleNextCheck(op)
            return

        if payment result is definitely failed:
            transition(op, CANCELLATION_IN_PROGRESS)
            scheduleInventoryRelease(op)

        else if payment result is unknown:
            transition(op, NEEDS_RECONCILIATION)
            schedulePaymentStatusCheck(op)

        else:
            applyExplicitLateSuccessPolicy(op)

    commit
~~~

The pseudocode emphasizes: **verify conditions at commit time**, rather than treating a timeout event as a command to write FAILED. If a callback and a timer race, only transitions valid under the lock/version can commit.

## 19. “No Final Outcome Yet” Is an Operational State to Manage

A workflow must never hang indefinitely without visibility. Define **alert thresholds and exception paths**:

| Abnormal state | Metric | Action |
| --- | --- | --- |
| Payment pending longer than expected | Pending count and age | Query provider, reconcile, alert |
| Reservation held while order stalls | Hold duration and open reservation count | Inspect workflow, release per policy |
| Events unprocessed by consumers | Broker lag, DLQ, retry count | Recover consumer / idempotent replay |
| Refund pending beyond committed SLA | Refund count and state age | Reconcile with provider, escalate |
| Outcome cannot be verified | NEEDS_MANUAL_REVIEW queue | Route to authorized person/team |
| Operation terminal yet late event arrives | Late-event count and type | Log audit, evaluate compensation |
| Repeated creation of same operation | Idempotency hit/conflict rate | Check client retries and duplicate risk |

A **manual review** state must never become a “forgotten bin” in the system. It needs an owner, creation timestamp, priority, supporting evidence, and resolution steps.

### 19.1. SLIs/SLOs for business completion

Beyond HTTP latency and error rates, measure:

- Percentage of operations reaching a terminal state within target time.
- p95/p99 duration from ACCEPTED to terminal outcome.
- Count of non-terminal operations grouped by age.
- Percentage requiring reconciliation or manual review.
- Duplicate side effects prevented vs. slipped through.
- Compensation/refund completion duration.
- Frequency of clients seeing states inconsistent with the owner.

Hypothetical example: “99% of accepted orders reach a terminal state or enter an owned exception workflow within 10 minutes.” Define scope, measurement windows, and business criteria before adopting. Never copy illustrative targets blindly into production SLOs.

## 20. When to Return Results Synchronously vs. Hand Off Tracking?

| Scenario | Typically suitable approach | Reason |
| --- | --- | --- |
| Reading product information | Synchronous GET with timeout | Result needed immediately with no side effects |
| Simple data validation | Synchronous if fast and stable | Client gets clear answer within deadline |
| Generating long reports | 202 + operationId + status API | Exceeds HTTP wait limits |
| Sending emails | Background worker/event | Should not block primary workflow |
| Third-party payments | Bounded sync attempt, then pending + reconciliation | Outcomes may arrive late or responses get lost |
| Checkout stock reservation | Depends on invariants; sync or workflow | Must separate reserved from pending |
| Large batch imports | Durable acceptance, progress tracking, terminal result | Can take minutes or hours |
| Cancelling a shipped order | State/policy-driven cancellation workflow | Cancel request does not mean all effects reversed |

These are guidelines; no single protocol is optimal everywhere. Choose based on **what the business must confirm, tolerable latency, operational cost, and reliability needs**.

## 21. Common Mistakes

**Mistake 1 — “Caller timed out, so the transaction failed.”**  
A timeout only means the caller ran out of wait time. Query the owner or wait for outcomes to verify actual business effects.

**Mistake 2 — “Client closing the tab cancels the order.”**  
HTTP cancellation does not roll back databases or external APIs. Use an explicit cancellation workflow with states and contracts.

**Mistake 3 — “Event published means the job is done.”**  
Broker acknowledgments have bounded meaning; consumers may not have run yet. Distinguish event written, broker accepted, consumer processed, and business terminal.

**Mistake 4 — “Every service decides the order’s outcome.”**  
A payment success does not mean all Order preconditions hold. Only the order aggregate owner executes order state transitions per business rules.

**Mistake 5 — “Using choreography means no workflow owner is needed.”**  
Even without a central coordinator, you still need a place tracking progress, handling timeouts, running compensations, and catching pending flows missing events.

**Mistake 6 — “Expiration means pending data can be deleted.”**  
A late side effect can still arrive. Retain operationIds and history long enough for reconciliation, auditing, and security needs.

**Mistake 7 — “Retrying with a new ID to clear errors faster.”**  
Creating a new ID creates a new operation and risks duplicate side effects. Retrying the same intent must obey the idempotency contract.

**Mistake 8 — “Using one timeout value for everything.”**  
Socket waits, HTTP deadlines, stock hold expirations, and reconciliation windows serve different purposes. Equating them arbitrarily creates bugs.

**Mistake 9 — “Simply ignore late events.”**  
If an event represents real money, ignoring it loses track of refund obligations. Track state and handle compensation or escalation.

**Mistake 10 — “GET status needs no authorization because operationId is hard to guess.”**  
OperationIds do not replace authentication/authorization. Order and payment statuses are sensitive data.

**Mistake 11 — “HTTP 202 guarantees eventual success.”**  
202 only signifies acceptance for processing, not guaranteed final success. Contracts need status lookup and failure handling.

**Mistake 12 — “With callbacks, polling or reconciliation isn’t needed.”**  
Callbacks can fail to arrive, duplicate, or lag; fallback status checks remain valuable for critical workflows.

## 22. Step-by-Step Implementation Approach

**Step 1: Identify aggregates and owners.** Who has write authority over order, payment, and reservation states? Which invariants belong to each service?

**Step 2: Define terminal outcomes.** Which states are terminal? Which failures are final business outcomes vs. merely unknown? Are separate compensations needed?

**Step 3: Lock down deadline types.** What is the max sync wait; what is business expiry; within what timeframe must workflows reconcile?

**Step 4: Assign IDs and persist durably.** Create operationId, idempotency keys, state, and required evidence before returning accepted.

**Step 5: Design progress channels.** Status API, events/callbacks, or real-time push; include recovery after disconnects.

**Step 6: Design failure paths.** Post-commit timeouts, duplicate callbacks, late events, provider outages, worker restarts, and expired pending rows.

**Step 7: Implement transition guards.** Validate versions/current state inside transactions; prevent blind overwrites by competing handlers.

**Step 8: Establish reconciliation and operational ownership.** Workers sweeping pending operations, alerts, escalations, and runbooks.

**Step 9: Test and measure.** Load tests, fault injection, status API verification, audits, and post-failure business outcomes.

**Step 10: Document decisions.** For key choices on deadlines, terminal states, and compensations, write a brief ADR covering context, trade-offs, and review triggers.

You do not need a massive workflow engine from day one. For modest requirements, an in-service state machine, durable operation table, scheduler, and outbox suffice. Increase complexity only when real risks and scale demand it.

## 23. Essential Test Scenarios

| Scenario | Expected state |
| --- | --- |
| Server never received request, client times out | Retryable per contract; does not create two operations |
| Server committed accepted, response lost | Client reusing same idempotency key gets original operationId |
| Payment succeeded, callback arrives late | Order reconciles per policy; timeout not treated as payment failure |
| Expiration timer and success callback race | Guarded transition; only one valid path commits |
| Broker delivers duplicate event twice | Idempotent consumer; no duplicate side effects |
| Worker restarts mid-workflow | Workflow resumes from durable state instead of blindly restarting |
| Provider returns unclear outcome | Keep pending/unknown state and re-query |
| Order cancelled, late payment success arrives | Compensate or manual review per policy; never lose track of funds |
| Client reopens app an hour later | Can query operationId/status under authorization |
| Same idempotency key with different payload | Rejected per contract; never returns wrong outcome |
| No outcome past processing deadline | Alert/escalation with owner; never silently hangs |
| GET status from another account | Rejected by authorization |

A thorough test verifies **persisted state, audits, events, side effects, and client notifications**, not merely HTTP status codes.

## 24. Scenario Exercises

### Exercise A — Checkout exceeding wait time

Client timeout is 3 seconds. The payment provider usually responds in 1–8 seconds and occasionally sends late callbacks. Design:

1. Order’s initial response if Payment has not finished after 3 seconds.
2. How operationId, paymentId, and idempotency keys are generated/retained.
3. Who owns the request deadline, payment outcome, and order terminal state.
4. State machine and status API for user tracking.
5. Handling callbacks arriving after business expiry, including compensation needs.
6. Metrics and alerts for overly long pending durations.

### Exercise B — Competing timer and callback

An order’s stock hold expires at 10:15. A payment success callback and the expiration worker execute nearly simultaneously. Write a transition guard preventing the order from ending up both CONFIRMED and CANCELLED; determine when a refund is required and why you cannot rely solely on event arrival order.

### Exercise C — Coordinatorless choreography

Inventory emits InventoryReserved, Payment emits PaymentSucceeded, and Notification listens to OrderConfirmed. After a broker outage, several events are delayed. Identify the source of truth for each state and the service responsible for finding overdue PENDING orders. Why is making every consumer idempotent still insufficient to ensure workflows are never forgotten?

### Exercise D — Asynchronous contract design

A report export takes 20 minutes. Propose POST operation creation, GET status, cancellation, terminal states, result security, and expired-artifact cleanup. Distinguish post-completion download expiry from job execution deadline.

## 25. Self-Check Questions

1. Why cannot an HTTP timeout be treated as a failed payment command?
2. How do request timeout, end-to-end deadline, business expiry, and workflow deadline differ?
3. Who should own the order’s terminal state when Payment and Inventory maintain their own states?
4. Why must operationId be durably persisted before returning 202?
5. Does sending a callback prove the consumer processed it and the Order reached terminal state?
6. Does client cancellation automatically roll back all server side effects?
7. How must a late PaymentSucceeded arriving after an order is CANCELLED be handled?
8. Why are optimistic locking or transition guards required when timers and callbacks compete?
9. How do orchestration and choreography differ in coordination, and what still requires an owner?
10. Which risk does Transactional Outbox solve, and why is consumer deduplication still necessary?
11. How does traceId differ from operationId and idempotencyKey?
12. Why are retries with backoff alone insufficient to guarantee business correctness?
13. Which SLIs reflect whether workflows reach terminal outcomes on time?
14. When should an API return 202 instead of waiting to return a final outcome?
15. A service emitted payment success while Order stays pending: which data sources and recovery mechanisms should you inspect?

## 26. Conclusion

**Processing deadline ownership** determines how long a call or workflow is awaited and executed. **Final outcome ownership** determines who holds authority to record completed business state and who must keep resolving uncertain results.

Both responsibilities must stay distinct in distributed systems: callers have the right to stop waiting, yet **no right to assume the receiver’s transaction did not run**; the executing service owns local operation outcomes, while the workflow owner is accountable for driving the overall process to a valid conclusion or an owned exception state.

A sound communication model requires **bounded deadlines, stable operationIds, idempotency, durable state, guarded state machines, result tracking channels, timers/reconciliation, and observability**. When these mechanisms are designed explicitly, timeouts, late responses, restarts, and duplicate events become expected cases the system handles gracefully—instead of hanging orders or corrupted transactions.
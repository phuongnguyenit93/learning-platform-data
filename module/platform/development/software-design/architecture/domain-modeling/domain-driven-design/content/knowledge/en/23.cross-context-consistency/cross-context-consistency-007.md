# Intermediate States and How to Reflect Them to Users

In Domain-Driven Design (DDD), a business workflow may traverse multiple Bounded Contexts before completion. For instance, confirming an order may require checking customer eligibility, reserving stock in Inventory, authorizing payment in Payment, and finally confirming the order in Order Management. When steps are coordinated asynchronously, the user may receive a response stating the request was received while the final outcome is still pending.

The system must model intermediate states explicitly and communicate them in language users understand. **Received**, **in progress**, **awaiting payment**, **completed**, and **unable to complete** are distinct outcomes. Do not display success merely because a command was accepted, a message was sent, or a single step in the workflow finished.

## 1. Why Are Intermediate States Necessary?

In a simple synchronous operation, the server can finish processing before returning a response. However, a cross-context workflow may take anywhere from a few seconds to hours or days because:

- A context must process asynchronously via a message broker.
- An external system needs time to confirm payment or shipping.
- The workflow must wait for staff approval or additional information.
- A step must retry after a transient failure.
- Contexts update projections under eventual consistency.
- The workflow may pause, be rejected, be cancelled, or require intervention.

For example, when a user places an order, the system may accept the command and create a processing request. That alone does not prove stock was reserved or payment was authorized. If the interface immediately displays "Order placed successfully," the user may assume the order is confirmed and take subsequent actions based on incorrect information.

Intermediate states enable the system to state accurately what is known at the present moment while telling users whether they should wait, check back, or take another action.

## 2. Distinguishing Request Acceptance from Business Completion

An accepted command only means the system received the request at a given boundary. It does not mean all business conditions have been satisfied.

| Outcome | Meaning | Example Message |
| --- | --- | --- |
| Received / Accepted | The system recorded the request and will process it | "Your order request has been received" |
| In progress | The workflow is executing one or more steps | "Checking inventory and payment" |
| Waiting | The workflow is awaiting a condition or another party | "Awaiting payment confirmation" |
| Completed | The final business outcome has been achieved | "Your order has been confirmed" |
| Rejected | The request was rejected under business rules | "Cannot confirm order because the quote has expired" |
| Failed | The workflow cannot continue after an error | "Unable to complete your request at this time" |
| Cancelled | The workflow was cancelled under permitted rules | "The request has been cancelled" |

An HTTP `202 Accepted` is often appropriate when the server has accepted an asynchronous processing request without a final outcome yet. The API should return an operation identifier for the client to poll or look up status. If the server already completed the business work within the request, it can return the corresponding completion response instead of a pending state.

## 3. Modeling Workflow States

Do not use a single boolean flag like `done` to describe a workflow with multiple steps and multiple outcomes. A state model must capture progress and possible outcomes.

For example, an order confirmation workflow might use these states:

| State | Meaning |
| --- | --- |
| `RECEIVED` | Processing request recorded |
| `VALIDATING` | Checking facts and conditions |
| `RESERVING_INVENTORY` | Requesting stock reservation |
| `AUTHORIZING_PAYMENT` | Requesting payment authorization |
| `AWAITING_CONFIRMATION` | Awaiting response or required confirmation |
| `COMPLETED` | Order has been confirmed |
| `REJECTED` | Rejected under business rules |
| `FAILED` | Cannot proceed due to unrecoverable error |
| `CANCELLED` | Workflow validly cancelled |

These states are examples for a specific workflow. Do not create a single global enum forced across every bounded context. Payment, Inventory, and Order Management have their own lifecycles; a process manager or coordinating context can maintain an aggregated workflow status for the overall process.

## 4. Per-Context State and Overall State

Each context is responsible for business state within its scope. Inventory knows whether a reservation is held, confirmed, or released. Payment knows whether a transaction is pending, authorized, declined, or refunded. Order Management knows whether an order is awaiting confirmation, confirmed, or cancelled.

The overall state is the coordination outcome of steps under workflow rules. It must not replace or overwrite internal states of participating contexts.

Example:

| Context | Local State | Meaning to the Workflow |
| --- | --- | --- |
| Customer Management | `ELIGIBLE` | Customer is eligible to place an order |
| Inventory | `RESERVED` | Stock has been reserved |
| Payment | `AUTHORIZATION_PENDING` | Awaiting payment gateway |
| Order Management | `PENDING_CONFIRMATION` | Order is not yet finally confirmed |
| Process Manager | `AWAITING_PAYMENT_RESULT` | Workflow is awaiting the payment outcome |

The process manager can maintain a summary status for the UI to read. It has no authority to directly edit internal data in Inventory or Payment. When changes are needed, it sends commands through the owning context's contract.

## 5. Multi-Step Workflows and Process Managers

When multiple contexts participate in a long-running workflow, a Saga or Process Manager can track progress and decide the next step. The Process Manager persists coordination state, receives results from contexts, and emits the next command.

```mermaid
flowchart TD
    A["Request received"] --> B["Check customer"]
    B --> C{"Eligible?"}
    C -->|"No"| R["Reject"]
    C -->|"Yes"| D["Request stock reservation"]
    D --> E{"Stock reserved?"}
    E -->|"No"| R
    E -->|"Yes"| F["Request payment authorization"]
    F --> G{"Payment authorized?"}
    G -->|"Pending"| W["Wait for payment result"]
    W --> G
    G -->|"Declined"| CXL["Release reservation"]
    CXL --> R
    G -->|"Yes"| H["Confirm order"]
    H --> S["Complete"]
```

The Process Manager must persist the current step, identifiers of related operations, received results, and information needed to continue or compensate. If the process manager restarts, it must recover progress from durable storage rather than relying on in-memory state.

## 6. State Models Need Valid Transitions

Not every state can transition to any arbitrary state. For example, `COMPLETED` is a terminal state; a completed workflow must not revert to `AUTHORIZING_PAYMENT` simply because a duplicate message arrived.

| Current State | Event/Outcome | Next State |
| --- | --- | --- |
| `RECEIVED` | `CustomerEligibilityConfirmed` | `RESERVING_INVENTORY` |
| `RECEIVED` | `CustomerEligibilityRejected` | `REJECTED` |
| `RESERVING_INVENTORY` | `InventoryReserved` | `AUTHORIZING_PAYMENT` |
| `RESERVING_INVENTORY` | `InventoryReservationRejected` | `REJECTED` |
| `AUTHORIZING_PAYMENT` | `PaymentAuthorizationPending` | `AWAITING_PAYMENT_RESULT` |
| `AWAITING_PAYMENT_RESULT` | `PaymentAuthorized` | `CONFIRMING_ORDER` |
| `AWAITING_PAYMENT_RESULT` | `PaymentDeclined` | `COMPENSATING_INVENTORY` |
| `CONFIRMING_ORDER` | `OrderConfirmed` | `COMPLETED` |
| `COMPENSATING_INVENTORY` | `InventoryReleased` | `REJECTED` |

Transitions must be validated against the current state and workflow identifier. Out-of-order or duplicate messages should be ignored, logged for handling, or routed to reconciliation according to defined policy.

## 7. Designing User-Facing Display States

Internal states may be more granular than UI states. Users generally do not need to see queue names, service names, exceptions, or topic names. The UI should translate technical and business states into concise, accurate, and actionable messages.

| Internal State | Display State | Suggested Action |
| --- | --- | --- |
| `RECEIVED` | Received | You may leave this page and track using the request code |
| `VALIDATING` | Verifying details | Wait for result |
| `RESERVING_INVENTORY` | Checking and reserving stock | Wait for result |
| `AWAITING_PAYMENT_RESULT` | Awaiting payment confirmation | Check your payment method if prompted |
| `COMPENSATING_INVENTORY` | Finalizing steps after payment was declined | Wait for final result |
| `COMPLETED` | Completed | Open order details |
| `REJECTED` | Unable to fulfill request | Display business reason and next steps |
| `FAILED` | Processing error occurred | Retry if permitted or contact support |

Messages must be grounded in known facts. If you only know the command was accepted, display "Request received." Do not use "Success" or "Order confirmed" until Order Management has actually confirmed the order.

## 8. Distinguishing Business State from Technical State

Business state describes what users care about: whether the order is confirmed, whether payment is authorized, whether goods are shipped. Technical state describes what the system is doing: a message is in a queue, a worker is retrying, an API timed out, or a database is under maintenance.

| Business State | Possible Accompanying Technical State |
| --- | --- |
| Awaiting payment | Command published, waiting for callback from payment gateway |
| Reserving stock | Worker is processing reservation message |
| Outcome not yet available | Partner API timed out, outcome unknown |
| Completed | Event saved and waiting to be published to consumers |

Do not let transient technical errors automatically turn into business failures. For instance, a timeout calling a payment gateway does not prove payment was declined. The system may need to query transaction status or await a callback before concluding.

Detailed technical information belongs in logs, traces, or operational dashboards. End users should receive only the information needed to understand status and next actions.

## 9. Designing an Operation Resource for Client Polling

For asynchronous workflows, the API can create an operation resource representing the processing request. The client receives an `operationId` and uses it to look up status.

Example response upon acceptance:

```http
HTTP/1.1 202 Accepted
Location: /operations/op-7f31
Retry-After: 2
Content-Type: application/json

{
  "operationId": "op-7f31",
  "status": "RECEIVED",
  "statusUrl": "/operations/op-7f31"
}
```

The status resource can return:

```json
{
  "operationId": "op-7f31",
  "status": "AWAITING_PAYMENT_RESULT",
  "displayStatus": "Awaiting payment confirmation",
  "currentStep": "PAYMENT",
  "updatedAt": "2026-11-18T03:20:00Z",
  "retryable": false,
  "resultUrl": null,
  "failure": null
}
```

Upon completion, the response can include `resultUrl` or the identifier of the created business resource. Upon failure, expose only a stable `failureCode` and a safe message; never leak stack traces, SQL, or sensitive data.

An operation resource is a workflow tracking contract. It can be persisted by the Process Manager or coordinating application context. It does not replace the Aggregates of participating contexts.

## 10. Polling, Server-Sent Events, and WebSockets

Clients have several ways to receive updates:

| Mechanism | How It Works | Suitable When |
| --- | --- | --- |
| Polling | Client periodically calls `GET /operations/{id}` | Simple, moderate operation volume and update frequency |
| Long polling | Request stays open until a change occurs or timeout | Wanting fewer requests without needing a bidirectional connection |
| Server-Sent Events (SSE) | Server pushes one-way events over HTTP | Tracking progress from server to browser |
| WebSocket | Persistent bidirectional connection | Application needs real-time two-way interaction |

You do not need WebSockets for every workflow. Polling may suffice for tasks lasting a few seconds or minutes. SSE is useful when pushing status updates from server to client without needing a reverse channel.

Polling should use sensible intervals, honor `Retry-After`, back off when nothing changes, and stop when a terminal state is reached. Avoid polling every few dozen milliseconds, which creates unnecessary load.

SSE or WebSocket connections can drop. Clients need a way to reconnect and read current state from the operation resource so updates are not missed. Push notifications are update signals; durable state from the API remains the reliable lookup source.

## 11. When Is Percentage Progress Meaningful?

Not every workflow can calculate accurate percentage progress. If steps have highly variable durations or external dependencies, displaying `73%` creates false precision.

Display percentages only when:

- Total work units or step weights are well defined.
- The system can reliably measure completed work.
- The percentage does not move backward or jump erratically outside explained rules.
- Users understand what work the percentage reflects.

If unmeasurable, show the current step instead, such as "Reserving stock," "Awaiting bank confirmation," or "Preparing shipment." An accurate message is usually more helpful than a guessed number.

If a step may take a long time, provide the last updated timestamp or an estimated time only when well-founded. Do not present a speculative ETA as a promise.

## 12. Data Model for Workflow State

An operation may require these fields:

| Field | Purpose |
| --- | --- |
| `operationId` | Unique identifier of the workflow |
| `businessReference` | Related order, application, or transaction ID |
| `status` | Current workflow state |
| `currentStep` | Step currently awaited or executing |
| `version` | Detects stale or duplicate updates |
| `createdAt` | Operation creation timestamp |
| `updatedAt` | Timestamp of most recent state change |
| `completedAt` | Completion timestamp if applicable |
| `failureCode` | Stable reason code if ended in failure |
| `retryable` | Indicates whether retry is allowed under workflow rules |
| `resultReference` | Reference to the resulting resource if any |

You do not have to store all fields in a single table or expose all of them to clients. The persistence model can differ from the Operation DTO. Store enough facts to recover the workflow, display status, and support reconciliation.

## 13. Java Example: Operation State

A minimal model:

```java
public enum OperationStatus {
    RECEIVED,
    IN_PROGRESS,
    WAITING,
    COMPLETED,
    REJECTED,
    FAILED,
    CANCELLED
}

public final class CrossContextOperation {
    private final OperationId id;
    private OperationStatus status;
    private String currentStep;
    private String failureCode;
    private Instant updatedAt;

    public CrossContextOperation(OperationId id, Instant receivedAt) {
        this.id = Objects.requireNonNull(id);
        this.status = OperationStatus.RECEIVED;
        this.updatedAt = Objects.requireNonNull(receivedAt);
    }

    public void startStep(String step, Instant now) {
        requireNonTerminal();
        this.status = OperationStatus.IN_PROGRESS;
        this.currentStep = Objects.requireNonNull(step);
        this.updatedAt = Objects.requireNonNull(now);
    }

    public void waitFor(String step, Instant now) {
        requireNonTerminal();
        this.status = OperationStatus.WAITING;
        this.currentStep = Objects.requireNonNull(step);
        this.updatedAt = Objects.requireNonNull(now);
    }

    public void complete(Instant now) {
        requireNonTerminal();
        this.status = OperationStatus.COMPLETED;
        this.currentStep = null;
        this.updatedAt = Objects.requireNonNull(now);
    }

    public void reject(String reasonCode, Instant now) {
        requireNonTerminal();
        this.status = OperationStatus.REJECTED;
        this.failureCode = Objects.requireNonNull(reasonCode);
        this.updatedAt = Objects.requireNonNull(now);
    }

    private void requireNonTerminal() {
        if (status == OperationStatus.COMPLETED
                || status == OperationStatus.REJECTED
                || status == OperationStatus.FAILED
                || status == OperationStatus.CANCELLED) {
            throw new IllegalStateException("Operation is already terminal");
        }
    }
}
```

This is a simplified example illustrating that state changes through behavioral methods rather than public setters. A real model must validate specific transitions, workflow identifiers, cancellation permissions, retries, version concurrency, and change history persistence. `FAILED` and `CANCELLED` also need corresponding methods aligned with business rules.

## 14. Updating State from Events and Guarding Against Stale Messages

Process Managers typically receive Integration Events from contexts. Messages can be duplicated, delayed, or arrive out of order. Therefore, state updates must be conditional.

For instance, if an operation has already transitioned to `COMPLETED`, a late-arriving `PaymentAuthorizationPending` message must not pull it back to `WAITING`. You can use:

- `eventId` to detect already-processed messages.
- `aggregateVersion` or sequence to detect stale messages.
- `operationId` and `correlationId` to target the right workflow.
- State transition rules to reject invalid transitions.
- Optimistic locking on the operation to handle concurrent consumers.

If an event does not match the expected state, do not silently ignore every case. Use structured logging, route to an error queue, or trigger reconciliation depending on severity. Consumers must distinguish ignorable duplicates from messages indicating the workflow missed a step.

## 15. Errors, Timeouts, and Unknown Outcomes

A timeout is not always a business failure. For instance, Order Management sends a payment authorization request but receives no response in time. The Payment Provider may have succeeded while the callback was delayed.

Do not immediately transition the operation to `FAILED` or ask the user to pay again. A state like `WAITING_FOR_PAYMENT_RESULT` or `RECONCILING_PAYMENT` accurately shows the system does not yet know the final outcome.

The workflow can:

1. Record the timeout as a technical condition.
2. Query transaction status using a reference/idempotency key.
3. Wait for a callback or confirmation event.
4. Safely retry the status query if needed.
5. Conclude `COMPLETED`, `REJECTED`, or `FAILED` only with appropriate evidence.

A user-facing message might be "Verifying payment result. Please do not resubmit your request." Content must reflect the system's real capabilities and avoid making promises before results are confirmed.

## 16. Cancelling a Workflow and Compensating Actions

Users may request cancellation while a workflow is running. Whether cancellation is allowed depends on the current step and each context's rules.

Examples:

- Before reserving stock, the operation can be cancelled immediately.
- After reserving stock, Inventory must be asked to release the reservation.
- After payment is authorized, voiding authorization may be required.
- After goods have shipped, the order cannot simply become `CANCELLED`; a return/refund workflow is needed.

Thus, a `CancelOperation` command may be accepted, yet the operation is not considered `CANCELLED` until required steps complete. During compensation, the status can be `CANCELLING` or `COMPENSATING`.

Messages should distinguish "Processing cancellation request" from "Cancelled." If a step cannot be compensated automatically, the operation can transition to `NEEDS_ATTENTION` for support staff to resolve.

## 17. Crafting Clear, Actionable Notification Copy

A good status message answers three questions:

1. **What happened?** Was the request received, is it awaiting payment, or has it completed?
2. **What is the system currently doing or waiting for?** Checking inventory, waiting for the bank, or releasing a reservation?
3. **What should the user do next?** Wait, update payment method, reload, provide info, or contact support?

Examples:

| Scenario | Recommended Message |
| --- | --- |
| Just received | "Your request has been received. Tracking ID: OP-1234." |
| In progress | "Checking inventory for your order." |
| Waiting on external party | "Awaiting bank confirmation for payment. You do not need to resubmit." |
| Rejected | "Unable to confirm order because the quote expired. Please create a new quote." |
| Transient error | "We haven't received a result yet. We are checking again." |
| User action required | "Please update your payment method to continue." |
| Completed | "Your order has been confirmed. View order details." |

Avoid vague messages like "Error occurred," "Running," or "Success" if they omit the subject and next step. Also never expose exception codes, microservice names, stack traces, or internal data to end users.

## 18. Avoiding Fake Progress and Unbounded Waiting

An operation must not stay `IN_PROGRESS` forever without a deadline or recovery mechanism. Define:

- Expected processing duration if grounded in data.
- Per-step timeouts and overall workflow timeouts.
- Retry counts and wait intervals.
- When to move to a status requiring reconciliation or intervention.
- When it is considered finally failed.
- How to recover operations after worker or process manager restarts.

If no reliable ETA exists, display the last updated time or state that the system will deliver the result once finished. Do not show a steadily climbing percentage bar solely to create the illusion of progress.

Long-running workflows need monitoring for overdue operations. Stuck operations may require retries, re-querying related contexts, or routing to a manual handling queue.

## 19. Securing Access to Operation Status

`operationId` should not be treated as a secret sufficient to grant anyone read access to status. Lookup endpoints must authenticate and authorize that the user is allowed to view the operation or related business resource.

Keep in mind:

- Associate operations with the appropriate tenant, user, or business owner.
- Prevent users from guessing sequential IDs to view someone else's operations.
- Exclude unnecessary personal info, payment data, or internal errors from status DTOs.
- Apply retention and deletion policies to status data per business requirements.
- Control permissions for cancelling or retrying; not every viewer should be allowed to mutate the operation.

Aggregated status can also leak third-party details. Expose only facts necessary for the authorized user and role.

## 20. Testing Intermediate States and User Experience

Tests should cover both state transitions and displayed messages:

| Scenario | Expected Outcome |
| --- | --- |
| Command accepted but other contexts have no result yet | Displays "Received," does not display success |
| Inventory reserved, Payment still pending | Operation is in awaiting payment state |
| Payment declined | Workflow runs compensation and only finishes after required results |
| Event delivered twice | State transition is not applied twice |
| Event arrives out of order | Already achieved state does not regress |
| Polling API returns terminal state | Client stops polling |
| SSE connection drops | Client can reconnect and read current state |
| Payment times out | Does not conclude payment failed before verifying |
| Unauthorized user | Does not disclose another user's operation |
| Cancellation request is compensating | Displays "Processing cancellation request," not yet "Cancelled" |

Alongside unit tests for the state machine, write integration tests for duplicate/out-of-order messages, process restarts, timeouts, and operation projection synchronization. UI tests should confirm displayed messages match actual states.

## 21. Process for Designing Intermediate States

1. **Define the business workflow:** describe the starting point, steps, success outcomes, and failure outcomes.
2. **Identify each step's owner:** each Bounded Context holds its own state and invariants.
3. **Design Process Manager/Saga:** store current step, correlation, and facts needed to continue or compensate.
4. **Define the state machine:** list states, valid transitions, and terminal states.
5. **Separate business and technical states:** timeouts, retries, or queue lag do not automatically equal business failure.
6. **Design the Operation Resource:** provide ID, status, current step, last updated timestamp, and result references.
7. **Design user-facing copy:** map internal states to accurate, clear messages with next steps.
8. **Choose client update mechanisms:** polling, long polling, SSE, or WebSockets based on real needs.
9. **Protect messages and transitions:** idempotency, versions, deduplication, and out-of-order event handling.
10. **Handle timeouts, cancellations, and recovery:** define retries, compensations, intervention states, and overdue operation monitoring.
11. **Test the entire workflow:** verify intermediate states, final outcomes, messaging, and access control.

## 22. Review Checklist

- Can users distinguish an accepted request from completed business work?
- Does overall status accurately reflect outcomes from participating contexts?
- Does each state have clear meaning and valid transitions?
- Does the Process Manager persist progress durably and recover cleanly?
- Are timeouts distinguished from business failures?
- Does operation status have a stable lookup API?
- Do clients have an appropriate update mechanism and stop upon reaching terminal states?
- Do messages clearly explain what happened and what to do next?
- Are percentages/ETAs grounded in reliable data?
- Can duplicate or out-of-order events corrupt state?
- Does workflow cancellation complete compensation before reporting cancelled?
- Do status endpoints enforce access control and limit exposed data?
- Are there alerts, retries, or intervention mechanisms for stuck operations?

## 23. Key Principle to Remember

In a cross-context workflow, accepting a command does not mean the business work is complete. Model intermediate workflow states with a state machine or Process Manager, keep each Bounded Context's internal state under its own ownership, and aggregate outcomes via contracts/events.

The UI should display accurately what the system knows: received, processing, waiting, action required, completed, or unable to complete. Provide an operation ID for lookup, choose polling or push as needed, handle timeouts and cancellations explicitly, and avoid ungrounded percentages or premature success messages. When intermediate states are modeled and communicated faithfully, users can trust what the system tells them even when workflows take time to finish.

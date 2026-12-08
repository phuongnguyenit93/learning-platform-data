# Coordinating Long-Running Processes with a Process Manager When Needed

In a DDD system with multiple bounded contexts, a business workflow may span minutes, hours, or days. Order fulfillment may require reserving inventory, authorizing payment, packing, and handing off to shipping. Opening a credit account may require due diligence, approval, contract signing, and activating credit limits. Each step belongs to an aggregate or bounded context with its own rules and lifecycle.

You cannot assume the entire workflow will fit inside a single database transaction. Steps may run asynchronously, responses may arrive late, messages may be redelivered, or a step may fail after a preceding step has completed. The system must remember where the workflow stands, which events have occurred, what command comes next, and when to handle timeouts or compensation.

A **Process Manager** is a stateful coordination component that tracks a business process across multiple steps and decides the next command based on received events or outcomes. It persists the state of the process itself so it can resume after application restarts, handle late-arriving events, and coordinate independent bounded contexts.

A Process Manager is useful when a flow has multiple steps, branching, waiting periods, or requires error handling and compensation. Not every workflow needs one. For a simple reaction to an event, an event handler or policy may suffice. This lesson explains how to recognize the need, model state, identify process instances, dispatch commands, handle timeouts/retries, compensate, and test a Process Manager.

## 1. Why Do Long-Running Workflows Need Coordination?

Consider an online order fulfillment workflow:

1. Customer submits an order request.
2. Sales accepts the order in a pending state.
3. Inventory checks and reserves stock.
4. Payment authorizes or captures funds.
5. Warehouse prepares the package.
6. Shipping accepts the parcel and schedules delivery.
7. The order is marked ready or completed according to the workflow.

Each step may belong to a different bounded context. Inventory should not directly modify the `Order` aggregate; Payment should not update the orders table; Shipping does not need to know the internal structure of the sales aggregate. Contexts communicate via commands and events according to defined contracts.

If you only string together isolated event handlers, the flow can become hard to understand once error branches arise. For example:

- Out of stock: the order must be rejected and other holds may need to be released.
- Payment declined after inventory reserved stock: inventory must be asked to release the stock.
- Payment captured but shipping cannot accept the parcel: a refund or manual intervention may be required.
- A response does not arrive before a deadline: the process must time out, retry, or transition to a state awaiting intervention.
- An event is redelivered: the system must not charge funds or request shipment multiple times unintentionally.

The workflow needs a place to track progress and coordinate subsequent steps. That is the problem a Process Manager solves.

## 2. What Is a Process Manager?

A **Process Manager** is a component that coordinates a multi-step business process, typically interacting with multiple aggregates or bounded contexts. It receives events or outcomes from steps, updates process state, and emits the next command.

A Process Manager typically has:

- **Process identity:** a dedicated identifier for one execution of the process.
- **State:** current status, necessary data, and outcomes of completed steps.
- **Event handlers:** receive events relevant to the process.
- **Decision logic:** decides the next step based on current state and the incoming event.
- **Commands:** request other aggregates or contexts to perform behaviors.
- **Timeout/deadline:** waiting time limits for a step if required by the business.
- **Persistence:** saves progress so it can resume after restarts and handle asynchronous messages.

The Process Manager does not own the business data of every context. It owns **coordination state**: which process is running, which steps are done, what it is waiting on, and what to do next. The `InventoryItem` aggregate still owns stock quantities; the `Payment` aggregate still owns transaction state; the `Order` aggregate still owns order state.

### 2.1. A Process Manager Is Not a Service Calling Every System Sequentially

A class named `OrderWorkflowService` that makes synchronous HTTP calls to inventory, payment, and shipping in sequence is not necessarily a Process Manager. If it holds the request open throughout the workflow, does not persist waiting state, and cannot recover after a process crash, it has not solved the long-running coordination problem.

A Process Manager must be able to record progress, receive outcomes at a later time, and resume from persisted state. It typically operates via asynchronous messages/events, with each handler execution performing a short step in its own transaction.

### 2.2. A Process Manager Is Stateful, but Does Not Replace Business Aggregates

A Process Manager can be stored as a process instance or a coordinating aggregate. However, it should not become a container for all invariants of orders, inventory, and payments. It decides which command to send; the receiving aggregate enforces its own invariants.

## 3. Process Manager, Saga, and Choreography

These terms are related and are sometimes used differently across literature or platforms. In this lesson, Process Manager refers to the stateful coordination component; **Saga orchestration** is a way of organizing a saga where an orchestrator/process manager decides the next step. **Choreography** is an approach where participants react to each other's events without a central coordinator directing the entire flow.

| Approach | How It Works | Suitable When | Risks to Watch |
| --- | --- | --- | --- |
| Simple event handler | One event triggers one independent action | A short reaction with few branches and no progress tracking needed | Chained handlers can obscure the overall flow |
| Choreography | Each context emits events and others react independently | Few steps, simple reactive relationships, and loosely coupled participants | Overall flow is scattered, making progress ownership unclear |
| Process Manager / Saga orchestration | A process instance persists state and emits commands based on outcomes | Multiple steps, branches, timeouts, retries, or compensation | Orchestrator may bloat if it absorbs logic belonging to other contexts |

### 3.1. Choreography

In choreography, the inventory context receives `OrderPlaced`, reserves stock, and emits `StockReserved`. The payment context receives `StockReserved`, processes payment, and emits `PaymentAuthorized`. The shipping context receives `PaymentAuthorized` and proceeds.

This approach has no central coordinator. However, when error branches, retries, timeouts, and compensations multiply, relationships between handlers become hard to trace. There is no clear single place to answer "which step is this order workflow waiting on?"

### 3.2. Orchestration with a Process Manager

The Process Manager receives `OrderPlaced`, creates a process instance, and sends `ReserveStock`. Upon receiving `StockReserved`, it sends `AuthorizePayment`. Upon receiving `PaymentAuthorized`, it sends `ArrangeShipment`. If `StockReservationRejected` or `PaymentDeclined` occurs, it selects the appropriate handling branch.

The overall flow is represented in a stateful model. Participants still own their rules and simply receive commands according to contracts.

### 3.3. Neither Option Is Universally Better

A simple three-step workflow without branching or long waits can use choreography. An approval workflow spanning multiple days with repeated document submissions and response deadlines usually needs a Process Manager. Choose based on actual coordination complexity, not simply because the architecture uses a message broker.

## 4. When Should You Use a Process Manager?

A Process Manager is usually valuable when one or more of the following signs appear:

- A workflow involves multiple steps across different aggregates or bounded contexts.
- A subsequent step can only run after receiving the outcome of a preceding step.
- There are success, rejection, expiration, or manual handling branches.
- The workflow can run for a long time and must resume after application restarts.
- Progress needs to be tracked by a process ID.
- There are timeouts, retries, reminder schedules, or business deadlines.
- Compensating actions are needed when a later step fails.
- You need to clearly answer what the process is waiting for and who is responsible for the next step.

Suitable examples:

- Order fulfillment across inventory, payment, and shipping.
- Account opening across identity verification, risk assessment, approval, and activation.
- Claims processing across intake, assessment, approval, and payout.
- Partner onboarding across contract signing, verification, provisioning, and data sync.
- Refunds across eligibility checks, transaction reversal, and payment gateway confirmation.

### 4.1. When a Process Manager Is Not Yet Needed

You do not necessarily need a Process Manager when:

- One command updates one aggregate and completes within one transaction.
- One event only needs to trigger a single independent action.
- There is no need to persist progress or resume after a waiting period.
- There are no significant branches, deadlines, or compensating actions.
- A short application service can coordinate clearly within a single synchronous use case.

Introducing a Process Manager too early adds tables, events, states, and operational overhead without commensurate value.

## 5. Modeling the Process as a State Machine

A Process Manager should be described with explicit states and transitions. Each event accepted in a given state produces a deterministic outcome: updating state, emitting commands, setting deadlines, or ending the process.

Example order fulfillment process:

```mermaid
stateDiagram-v2
    [*] --> AwaitingStock
    AwaitingStock --> AwaitingPayment: StockReserved
    AwaitingStock --> Rejected: StockReservationRejected
    AwaitingPayment --> AwaitingShipment: PaymentAuthorized
    AwaitingPayment --> CompensatingStock: PaymentDeclined
    CompensatingStock --> Rejected: StockReleased
    AwaitingShipment --> Completed: ShipmentScheduled
    AwaitingShipment --> CompensatingPayment: ShipmentRejected
    CompensatingPayment --> CompensatingStock: PaymentVoidedOrRefunded
    CompensatingStock --> Failed: StockReleased
    Completed --> [*]
    Rejected --> [*]
    Failed --> [*]
```

This is an illustrative state machine. Actual states and compensation order must follow business policy. For instance, if payment is only authorized it can be voided; if already captured, it may require a refund. Do not use a generic `PaymentFailed` state that hides distinct outcomes.

### 5.1. States Must Describe What Is Being Awaited

A state name like `PROCESSING` is too generic. States such as `AWAITING_STOCK`, `AWAITING_PAYMENT`, and `AWAITING_SHIPMENT` indicate what outcome the process is waiting for. This helps operations, timeout handling, and customer support.

You do not need a state for every line of code. Persist states that matter when the process pauses, waits for external systems, or must resume after a restart.

### 5.2. Valid Events Depend on State

`PaymentAuthorized` should only be accepted if the process is awaiting payment or in another defined compatible state. If the event arrives after the process was cancelled, the Process Manager must determine whether it is a late event, a duplicate event, or a situation requiring compensation.

Do not handle every event by simply overwriting the latest status with whatever event arrived last. Check state transitions and sequence/version when ordering matters.

## 6. Process Identity and Message Correlation

A workflow may produce many commands and events, multiple aggregate IDs, and multiple message IDs. A dedicated identifier is needed for the workflow execution, commonly called `processId` or `sagaId`.

Identifiers serve distinct roles:

| Identifier | Meaning |
| --- | --- |
| `processId` / `sagaId` | A single execution of a long-running process |
| `orderId` | Order aggregate |
| `paymentId` | Payment aggregate or transaction |
| `eventId` | A specific event |
| `commandId` | A specific command |
| `correlationId` | Groups messages belonging to the same high-level business flow |
| `causationId` | The message that directly caused the current message |

Do not use `orderId` as `processId` if a single order can launch multiple distinct processes—such as a fulfillment process and a refund process. If each order has strictly one execution of that process type, a natural key combining process type may be used, provided the semantics are clear.

### 6.1. Attaching Process ID to Commands and Events

When the Process Manager sends `ReserveStock`, the command should carry `processId` so the inventory context includes that ID in the resulting `StockReserved` or `StockReservationRejected` event. That allows the Process Manager to look up the right process instance when the event returns.

Do not correlate solely by an optional field like `orderId` if multiple processes can track the same order. Use a sufficiently precise correlation key with appropriate uniqueness constraints.

### 6.2. Separating Correlation from Business Identity

A Correlation ID links message flows; it does not replace aggregate identity. One correlation may contain multiple aggregates and multiple events. Consumers still need business IDs to know which domain object to act upon.

## 7. What State Should the Process Manager Persist?

A Process Manager must store enough data to resume the process without guessing from other systems. A process instance may contain:

- Process ID and process type.
- Related aggregate/business IDs.
- Current status.
- Completed steps and necessary outcomes.
- Commands or actions awaiting response.
- Start, update, deadline, and completion timestamps.
- Correlation/causation metadata.
- Version for concurrency control.
- Failure reason or information needed for manual handling.

It is unnecessary to store the full payload of every event. Keep only the data needed to decide the next step, handle retries, explain status, or meet audit requirements. Large or sensitive data can be referenced by ID or stored in a datastore with separate access policies.

### 7.1. Process State Is Not a Replica of Every Aggregate

The Process Manager may store `orderId`, `reservationId`, `paymentId`, and `shipmentId`, but should not copy all stock quantities, payment balances, and order details. The owning aggregates own that data and expose outcomes through events or appropriate queries.

### 7.2. Store Step Outcomes to Avoid Unnecessary Re-Querying

If the next step's decision depends on a confirmed outcome, store minimal snapshots such as `reservationId`, `authorizedAmount`, or `shipmentReference`. Do not re-query current state and assume it reflects the exact outcome at the time of the event if the data could have changed.

## 8. Workflow Example: Order Fulfillment

Suppose the workflow has the following participants:

- **Sales:** owns the `Order` aggregate.
- **Inventory:** owns stock and reservations.
- **Billing:** owns payment transactions.
- **Shipping:** owns shipments.
- **Order Fulfillment Process Manager:** coordinates the workflow among participants.

Happy path:

1. Sales emits `OrderPlaced` after recording the order.
2. Process Manager creates `FulfillmentProcess` in `AWAITING_STOCK` and sends `ReserveStock`.
3. Inventory processes the command and emits `StockReserved` with the reservation reference.
4. Process Manager stores the reservation outcome, transitions to `AWAITING_PAYMENT`, and sends `AuthorizePayment`.
5. Billing processes it and emits `PaymentAuthorized` with the payment reference.
6. Process Manager transitions to `AWAITING_SHIPMENT` and sends `ArrangeShipment`.
7. Shipping emits `ShipmentScheduled`.
8. Process Manager transitions to `COMPLETED` and sends a command to update the order's fulfillment status if required by the use case.

```mermaid
sequenceDiagram
    participant S as Sales
    participant PM as Fulfillment Process Manager
    participant I as Inventory
    participant B as Billing
    participant H as Shipping
    S->>PM: OrderPlaced
    PM->>I: ReserveStock(processId, orderId)
    I-->>PM: StockReserved(reservationId)
    PM->>B: AuthorizePayment(processId, orderId)
    B-->>PM: PaymentAuthorized(paymentId)
    PM->>H: ArrangeShipment(processId, orderId)
    H-->>PM: ShipmentScheduled(shipmentId)
    PM->>PM: Mark process COMPLETED
    PM->>S: MarkFulfillmentReady(orderId)
```

The Process Manager does not reserve stock, capture funds, or create shipments by modifying participant databases directly. It sends commands; participants validate conditions and execute behaviors under their ownership.

## 9. Modeling Commands and Events Between Contexts

A command expresses a request to perform an action; an event expresses an outcome or fact that has occurred. A Process Manager uses both:

| Command Sent by Process Manager | Event Returned by Participant |
| --- | --- |
| `ReserveStock` | `StockReserved` or `StockReservationRejected` |
| `AuthorizePayment` | `PaymentAuthorized` or `PaymentDeclined` |
| `ArrangeShipment` | `ShipmentScheduled` or `ShipmentRejected` |
| `ReleaseStock` | `StockReleased` or `StockReleaseFailed` |
| `VoidPayment` | `PaymentVoided` or `PaymentVoidFailed` |
| `RefundPayment` | `PaymentRefunded` or `PaymentRefundFailed` |

### 9.1. Commands Need Sufficient Data and Correlation

A command should include command ID, process ID, relevant business IDs, and the data needed for the participant to process it. Do not send the entire process state or internal object graph to participants.

### 9.2. Events Need to Indicate Outcome and Source

A response event needs event ID, process/correlation ID, participant aggregate identity, and necessary outcome data. For instance, `StockReserved` should indicate which reservation was created and for which request.

### 9.3. Do Not Send Commands to Another Context by Calling Its Repository

A Process Manager should not directly access `InventoryRepository` or `PaymentRepository` if those repositories belong to other contexts. Use messages/ports or participant application contracts. This keeps ownership and invariants inside the proper bounded contexts.

## 10. Java Example: Process State and Transition Decisions

Process state can be modeled as a dedicated data type. The following example illustrates decision logic without tying to a specific message broker or framework.

```java
public enum FulfillmentStatus {
    AWAITING_STOCK,
    AWAITING_PAYMENT,
    AWAITING_SHIPMENT,
    COMPENSATING_STOCK,
    COMPENSATING_PAYMENT,
    COMPLETED,
    REJECTED,
    FAILED
}

public record FulfillmentProcessId(UUID value) {}
public record OrderId(UUID value) {}
public record ReservationId(String value) {}
public record PaymentId(String value) {}
public record ShipmentId(String value) {}

public final class FulfillmentProcess {
    private final FulfillmentProcessId id;
    private final OrderId orderId;
    private FulfillmentStatus status;
    private ReservationId reservationId;
    private PaymentId paymentId;
    private ShipmentId shipmentId;

    public FulfillmentProcess(
            FulfillmentProcessId id,
            OrderId orderId
    ) {
        this.id = Objects.requireNonNull(id);
        this.orderId = Objects.requireNonNull(orderId);
        this.status = FulfillmentStatus.AWAITING_STOCK;
    }

    public Command on(StockReserved event) {
        requireStatus(FulfillmentStatus.AWAITING_STOCK);
        this.reservationId = event.reservationId();
        this.status = FulfillmentStatus.AWAITING_PAYMENT;
        return new AuthorizePayment(id, orderId, reservationId);
    }

    public Command on(StockReservationRejected event) {
        requireStatus(FulfillmentStatus.AWAITING_STOCK);
        this.status = FulfillmentStatus.REJECTED;
        return new RejectOrder(orderId, event.reason());
    }

    public Command on(PaymentAuthorized event) {
        requireStatus(FulfillmentStatus.AWAITING_PAYMENT);
        this.paymentId = event.paymentId();
        this.status = FulfillmentStatus.AWAITING_SHIPMENT;
        return new ArrangeShipment(id, orderId, reservationId);
    }

    public Command on(PaymentDeclined event) {
        requireStatus(FulfillmentStatus.AWAITING_PAYMENT);
        this.status = FulfillmentStatus.COMPENSATING_STOCK;
        return new ReleaseStock(id, reservationId);
    }

    private void requireStatus(FulfillmentStatus expected) {
        if (status != expected) {
            throw new InvalidProcessTransitionException(status, expected);
        }
    }
}
```

Command/event types are abbreviated to focus on state transitions. In a real implementation, you must define how to handle duplicates, late-arriving events, timeouts, terminal states, compensation errors, versions, and transactions. Do not let a generic exception cause messages to retry infinitely if an event is invalid because the process has already ended.

### 10.1. Separating Decisions from Message Sending

The `on(event)` method can return a command or a list of actions to execute. The application/worker layer is responsible for saving state and writing commands to the outbox. This separation enables pure testing of decisions and avoids sending messages before state is committed.

### 10.2. Multiple Commands Can Be Emitted

One event may require multiple independent actions—for example, `OrderCancelled` causing the process manager to emit `ReleaseStock` and `VoidPayment`. If actions have ordering dependencies, model them as separate states and steps rather than emitting them concurrently without coordination.

## 11. Compensation: Compensation Is Not Rollback

A long-running workflow cannot generally keep a database transaction open across multiple steps. When one step commits and a later step fails, the system cannot roll back the earlier transaction as if all operations were inside a single ACID transaction.

Instead, the workflow can execute a **compensating action** to bring the business to an acceptable state.

Examples:

- Stock was reserved, but payment was declined: send `ReleaseStock`.
- Payment was authorized, but shipment cannot be created: send `VoidPayment` if the transaction has not been captured.
- Payment was captured, but delivery cannot proceed: send `RefundPayment` per policy.
- Part of a record was created, but final approval was rejected: close or revoke the created parts according to the workflow.

### 11.1. Compensation Is a New Business Behavior

Compensation does not erase the history of the previous step. `StockReserved` remains a fact that occurred; subsequently `StockReleased` records releasing the reservation. `PaymentCaptured` still exists; `PaymentRefunded` records the refunded amount.

Therefore, compensation needs its own commands, events, permissions, and outcomes. It can fail or complete only partially. The Process Manager must track compensation states as well.

### 11.2. Not Every Failure Requires Compensation

Some errors can retry the same step, some require routing to manual handling, and some can proceed along an alternative branch. Compensate only when the business requires cancelling or reversing prior effects.

### 11.3. Compensation Does Not Necessarily Restore the Exact Initial State

A refund may incur fees, waiting times, or create a new transaction. Releasing stock might not guarantee the product is still available. Compensation brings the workflow to a business-acceptable state; it does not always undo every physical effect.

## 12. Timeouts and Deadlines for Pending Steps

In a long-running workflow, an expected event may never arrive. For example, inventory may not respond to a reservation within the allowed time, or a payment partner may fail to return an outcome.

The Process Manager can store the current step's deadline and rely on a scheduler or delayed-message mechanism to emit `StepTimedOut` upon expiration.

Examples:

| State | Waiting On | Deadline | Action on Timeout |
| --- | --- | --- | --- |
| `AWAITING_STOCK` | Stock reservation result | 2 minutes | Retry per policy or cancel hold request |
| `AWAITING_PAYMENT` | Payment outcome | 5 minutes | Reconcile transaction status before retrying |
| `AWAITING_SHIPMENT` | Parcel pickup confirmation | 30 minutes | Resend request or route to manual handling |

These deadlines are examples only. Actual durations must be based on SLAs and business policies.

### 12.1. A Timeout Does Not Prove the Operation Failed

A request timeout can occur after the participant succeeded while the response was lost. If the Process Manager blindly resends a command, it could create duplicate reservations or payment transactions.

On timeout, determine whether the step is idempotent, whether status can be queried by operation ID, or whether a reconciliation command is needed. For payments, do not attempt to charge again merely because no response was received; check whether the transaction was already recorded by the provider.

### 12.2. Use Durable Timers

Do not use `Thread.sleep()` or in-memory timers as timeout mechanisms for long-running processes. Processes can restart, instances can be replaced, or messages may be processed on another node. Deadlines must be durably persisted or managed by a recoverable scheduler.

## 13. Retries, Idempotency, and Duplicate Messages

Messaging systems can often deliver an event multiple times, especially when a consumer finishes processing before acknowledging. A Process Manager must tolerate duplicate delivery.

A common design:

- Each event has a stable `eventId`.
- The consumer stores processed event IDs in an inbox or deduplication table.
- Update process state and record the processed event in the same transaction.
- Outgoing commands have a stable command ID or idempotency key.
- Participants handle duplicate commands with idempotent semantics or return the existing result.

### 13.1. Idempotent Event Handlers

If `StockReserved` is redelivered, the Process Manager must not send `AuthorizePayment` again if the payment step was already created. It can recognize the event ID as processed or recognize that the current state has moved past that step.

Do not simply ignore every event when the process is not in the expected state. The event might be a valid late-arriving response requiring compensation—for example, `PaymentAuthorized` arriving after the process was cancelled. Distinguish duplicates from late events.

### 13.2. Bounded Retries

Retries should have a maximum attempt count, backoff, and error classification. Transient errors such as network unavailability can be retried; business errors such as insufficient stock should generally not retry the same command indefinitely.

When the limit is exceeded, the process should transition to an explicit state such as `REQUIRES_MANUAL_REVIEW` or `FAILED`, store the reason, and trigger an operational alert.

## 14. Transactional Outbox and Inbox

A Process Manager frequently updates process state and needs to emit commands at the same time. If committing state succeeds but sending the message fails, the workflow can get stuck. If sending the message succeeds but the transaction saving state rolls back, a participant may execute a step that the Process Manager never recorded.

**Transactional Outbox** solves the state-and-message write issue by storing both in the same database transaction:

1. Receive event and begin transaction.
2. Check for duplicates and load process instance.
3. Update process state.
4. Write outgoing commands/events into the outbox.
5. Commit transaction.
6. A separate publisher reads the outbox and sends messages.
7. Mark messages sent or retry as needed.

**Inbox** helps consumers record received/processed messages. Storing the inbox record and updating process state in the same transaction reduces the risk of processing the same message multiple times.

Outbox does not guarantee the consumer receives a message only once. The publisher may resend if it does not know whether the previous send succeeded. Consumers still need idempotency.

## 15. Concurrent Updates on the Same Process Instance

A process instance may receive two events nearly simultaneously. For example, `PaymentAuthorized` and `ShipmentRejected` may arrive close together; or two copies of the same event may be processed on two consumer instances.

If both read process version 5, each may compute a different new state and overwrite the other. Therefore, process state also requires concurrency control.

Common approaches:

- Optimistic locking using a version column on the process instance.
- Partitioning messages by `processId` so the same process is handled sequentially on the assigned consumer.
- Short pessimistic locks inside the transaction when needed.
- Inbox unique constraints to prevent the same event from being applied multiple times.

Mechanisms can be combined. Partitioning reduces contention but does not replace version checks if the same process can still be handled across multiple nodes or from multiple sources.

### 15.1. Out-of-Order Events

If the process is `AWAITING_PAYMENT` and receives `StockReserved` again, it may be a duplicate. If `COMPLETED` and a duplicate `ShipmentScheduled` arrives, it can be ignored after verification. However, if the process is already `CANCELLED` and `PaymentAuthorized` arrives, rules for compensation or reconciliation are required.

The state machine should clearly define which events are accepted, ignored, buffered, or routed to error handling in each state.

## 16. Persistence, Recovery, and Process Manager Lifecycle

A Process Manager must outlive a single request or application instance. Process state must be persisted durably so the system can resume after restarts.

A process instance table may have these fields:

| Field | Purpose |
| --- | --- |
| `process_id` | Process identifier |
| `process_type` | Workflow type |
| `business_reference` | Main business object, e.g., order ID |
| `status` | Current state |
| `state_data` | Minimal IDs/outcomes needed for the next step |
| `deadline_at` | Deadline of the pending step |
| `version` | Optimistic concurrency version |
| `started_at` | Start timestamp |
| `updated_at` | Most recent update timestamp |
| `completed_at` | Completion timestamp if applicable |
| `failure_code` | Structured failure reason if needed |

`state_data` can be stored as columns or JSON depending on needs. Do not turn it into an arbitrary dumping ground containing all data from other contexts.

### 16.1. Terminal States

States such as `COMPLETED`, `REJECTED`, `CANCELLED`, or `FAILED` may be terminal states. Once a process is terminal, new events must be handled according to late-event rules rather than automatically reopening the process.

Some workflows may be reopened via a new process instance or a dedicated business behavior. Do not silently move an old process from a terminal state back to a running state.

### 16.2. Storing Transition History When Needed

Storing only the current state may suffice for simple workflows. If auditing or investigation is needed, store process history including incoming events, before/after states, emitted commands, and outcomes. Consider storage size, retention, and sensitive data.

## 17. Failures, Dead-Letters, and Manual Intervention

Not every step can self-recover. A partner may go down, a refund may be rejected, or reference data may no longer be valid.

The Process Manager must distinguish:

- **Transient failures:** can retry with backoff.
- **Business rejections:** conditions unmet; requires rejection or compensation branch.
- **Unknown outcomes:** timeout leaves it uncertain whether the participant executed; requires reconciliation.
- **Operational failures:** retry limit exceeded; message moves to dead-letter queue or requires authorized human intervention.

A `REQUIRES_MANUAL_REVIEW` status may be appropriate if an operator needs to inspect the workflow. Operational UIs should display the process ID, business reference, pending step, last attempt, error, and allowed actions.

Do not allow staff to directly edit the `status` column in the database to "unstick" a process. Use audited, authorized operational commands with invariant checks, such as `ResumeProcess`, `RetryPaymentReconciliation`, or `ApproveManualContinuation`.

## 18. Process Observability and Tracing

When a workflow spans multiple contexts, individual service logs are insufficient to understand the entire flow. Carry `processId`, `correlationId`, `causationId`, and business IDs across commands and events.

Useful tracking details:

- Process ID and process type.
- Related aggregate IDs.
- Current state and transition timestamps.
- Commands sent, retry counts, and outcomes.
- Events received and event IDs.
- Deadlines, wait durations, and completion times.
- Reason for transitioning to failed or manual review.

Metrics can include active processes per state, average time per step, timeout counts, retry counts, compensation failure rates, and overdue processes. Avoid logging sensitive payloads or tokens.

## 19. Security and Data Ownership

A Process Manager often coordinates data across multiple contexts, but that does not grant it unrestricted access to all data. It should store only the minimal IDs and outcomes needed for coordination.

Determine:

- Which context owns each piece of data and decision.
- Which snapshots the Process Manager is allowed to store.
- Who is authorized to initiate, cancel, or intervene in a process.
- Which events/commands may contain personal or financial data.
- How long process data is retained and whether anonymization is required.
- Whether operational actions are audited.

If process state stores personal data, retention and erasure requirements must apply across process records, messages, outbox, inbox, and logs according to confirmed policy.

## 20. Evolving In-Flight Processes

A Process Manager can live across multiple deployments. Some processes created under an older version of logic may still be waiting for events. If a new version with a different state machine is deployed, older processes may no longer be interpreted correctly.

For instance, version 1 had state `AWAITING_PAYMENT`; version 2 splits it into `AWAITING_AUTHORIZATION` and `AWAITING_CAPTURE`. Old processes may still store the old state.

The team needs a strategy:

- Persist `processVersion` or `workflowVersion` when creating an instance.
- Continue handling old processes with compatible logic until completion.
- Migrate old states to new states using validated migrations.
- Run multiple handlers/versions in parallel during transition periods.
- Do not silently change the semantics of old events or commands.

If in-flight processes must be migrated, test intermediate states and late-arriving events. This is schema/workflow evolution, not merely changing an enum in code.

## 21. Testing a Process Manager

A Process Manager contains state transition and command emission logic, so it can be tested at multiple levels.

### 21.1. Unit Testing State Transitions

For each state, test valid events and expected commands/outcomes. For example:

| Previous State | Event Received | Next State | Command |
| --- | --- | --- | --- |
| `AWAITING_STOCK` | `StockReserved` | `AWAITING_PAYMENT` | `AuthorizePayment` |
| `AWAITING_STOCK` | `StockReservationRejected` | `REJECTED` | `RejectOrder` |
| `AWAITING_PAYMENT` | `PaymentAuthorized` | `AWAITING_SHIPMENT` | `ArrangeShipment` |
| `AWAITING_PAYMENT` | `PaymentDeclined` | `COMPENSATING_STOCK` | `ReleaseStock` |
| `AWAITING_SHIPMENT` | `ShipmentScheduled` | `COMPLETED` | `MarkFulfillmentReady` |

### 21.2. Testing Duplicate and Late Events

Test the same event ID delivered multiple times, out-of-order events, events arriving after terminal states, and responses arriving after timeouts. Verify no duplicate side effects occur and the process does not revert to invalid states.

### 21.3. Testing Compensation

Test both successful and failed compensation paths. For example, if payment is declined, release stock; if releasing stock fails, the process must stay in compensation status or route to manual review.

### 21.4. Testing Timeouts and Retries

Test deadline expiration, retries within limits, exhausted retry limits, and timeout scenarios where the participant actually succeeded.

### 21.5. Testing Persistence and Concurrency

Start a process, persist state, restart the worker, and handle the next event. Send two concurrent events for the same process ID to confirm versions/inbox/partitions protect state.

### 21.6. Integration Testing with Participants

Verify command/event contracts, correlation IDs, idempotency, and participant behavior. Use test brokers or appropriate integration environments. Do not test only the happy path.

## 22. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Using a Process Manager for every event | Adds unnecessary complexity | Use only when multi-step workflows require persisted state |
| Process Manager directly modifies another context's database | Breaks bounded context ownership and invariants | Send commands through the participant's contract |
| Not persisting process state | Cannot reliably resume after restarts | Persist process instances and versions |
| Using a generic `PROCESSING` state | Unclear which step is awaited or where timeouts occur | Model meaningful states |
| Using business ID as process ID in all cases | Multiple processes on the same business object collide | Create dedicated process identity or composite keys with clear semantics |
| Treating compensation as rollback | Loses history or fails to handle committed side effects | Record compensating actions as new behaviors |
| Retrying commands without idempotency | Creates duplicate reservations, charges, or shipments | Use command IDs/idempotency keys and idempotent participants |
| Treating timeout as proof of failure | Re-executes operations that succeeded but lost their response | Reconcile by operation reference before retrying |
| Keeping a transaction open across the workflow | Long locks, timeouts, and poor scalability | Short transactions for each event/command handling |
| Ignoring late-arriving events | State or side effects are left mishandled | Define late-event and compensation policies |
| Not controlling concurrency on process instances | Two events overwrite state simultaneously | Versions, partitions, short locks, and inbox |
| Putting every context's rules into the orchestrator | Process Manager bloats and violates boundaries | Participants protect their invariants; orchestrator only coordinates |
| Not monitoring overdue processes | Workflows stall silently without anyone noticing | Metrics, deadlines, alerts, and manual review |
| Deploying a new state machine without handling old processes | In-flight instances cannot continue | Version workflows and plan migrations |

## 23. Process Manager Design Process

When a workflow requires coordinating multiple steps, the team can follow these steps.

### Step 1: Describe Process Goal and Boundaries

Define the triggering event, success outcome, failure outcomes, requesting actor, and participating bounded contexts. Do not lump processes with distinct lifecycles into a single process merely because they share an entity.

### Step 2: List Participants and Ownership

For each step, identify which aggregate/context owns the data and invariants. The Process Manager only coordinates via commands/events without assuming ownership.

### Step 3: Map Happy Paths and Failure Branches

List events, commands, rejections, timeouts, retries, compensations, and manual interventions. Do not design only the success path.

### Step 4: Define the State Machine

Select meaningful states where the process waits or must resume. Define valid events, transitions, and terminal states.

### Step 5: Define Process Identity and Correlation

Create a dedicated process ID, define business references, correlation/causation, and how participants return IDs in events.

### Step 6: Define Process State to Persist

Store only data needed for the next decision, reconciliation, and operations. Avoid copying entire aggregates from other contexts.

### Step 7: Define Command/Event Contracts

Each command states the requested action; each event states the outcome that occurred. Define IDs, schemas, versions, and idempotency.

### Step 8: Design Timeouts, Retries, and Compensation

For each waiting step, define deadlines, retry limits, transient vs. business errors, and compensating actions. Distinguish unknown outcomes caused by timeouts from confirmed failures.

### Step 9: Design Persistence and Concurrency

Persist process state durably, use versioning or appropriate serialization, inbox for deduplication, and outbox for reliable command/event emission.

### Step 10: Design Observability and Operations

Define logs/traces/metrics, overdue states, dead-letters, manual review, and audited operational commands.

### Step 11: Test All Important Branches

Test happy paths, rejections, duplicates, late events, timeouts, retries, compensations, process restarts, concurrency, and participant contracts.

### Step 12: Plan for Evolution

Define how running processes are handled when state machines or schemas change. Version processes and maintain compatible logic or controlled migrations.

## 24. Practical Principles

When using a Process Manager to coordinate long-running workflows, keep in mind:

- **Use only when stateful coordination is needed.** A simple event handler may suffice for short flows.
- **Process Manager owns process state.** Aggregates still own their business data and invariants.
- **Model the state machine explicitly.** Each state indicates what the process is awaiting or has completed.
- **Use a dedicated process identity.** Do not confuse process ID with aggregate ID, event ID, or correlation ID.
- **Send commands, receive events.** Participants decide themselves whether they can execute the requested behavior.
- **Keep transactions short and durable.** Persist state alongside appropriate outbox/inbox records to resume after restarts.
- **Treat compensation as a new behavior.** Never assume an entire distributed system can be rolled back.
- **Design timeouts and retries knowingly.** A timeout does not prove the participant failed; use idempotency and reconciliation.
- **Handle duplicate, late, and out-of-order events.** Define clear semantics in every state.
- **Protect process state against concurrency.** Use versions, partitions, or short locks appropriately.
- **Track progress.** Have metrics, deadlines, alerts, and manual intervention paths.
- **Version workflows.** Running processes can span multiple deployments.
- **Preserve bounded context boundaries.** The orchestrator coordinates; participants enforce their own rules.

A Process Manager provides a stateful place to track and coordinate business workflows spanning multiple aggregates or bounded contexts. When state machines, process identity, command/event contracts, timeouts, retries, and compensation are clearly designed, the system can resume progress across restarts and handle failures without needing a single transaction spanning all services. The value of a Process Manager lies in making the overall workflow observable, recoverable, and explainable; introduce it only when coordination complexity genuinely demands it.

## 25. Self-Check Questions

1. What problem does a Process Manager solve in a business workflow spanning multiple bounded contexts?
2. Distinguish Process Manager, Saga orchestration, and choreography as used in this lesson.
3. What signs indicate a workflow needs a Process Manager instead of simple event handlers?
4. Why does a Process Manager persist process state without owning the invariants of Inventory, Payment, or Order?
5. Distinguish process ID, aggregate ID, event ID, command ID, and correlation ID.
6. How does a state machine help handle out-of-order events or events arriving after terminal states?
7. Why is compensation not the same as a database transaction rollback?
8. When a payment times out, why shouldn't you immediately resend the charge command without reconciling?
9. What risks do Inbox and Outbox solve when updating process state and sending messages?
10. What mechanisms help protect a process instance when two events arrive concurrently?
11. Why must workflows be versioned when process instances can run across multiple deployments?
12. Design a Process Manager for an account opening or claims processing workflow: identify participants, states, events/commands, timeouts, compensations, and testing approach.

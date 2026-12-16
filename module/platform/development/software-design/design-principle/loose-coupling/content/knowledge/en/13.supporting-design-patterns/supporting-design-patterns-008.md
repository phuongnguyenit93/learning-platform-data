# Command for Representing Requests and Decoupling Execution Timing

This lesson belongs to the `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING` module, in the **Supporting Design Patterns** chapter. The module guides learners in designing loosely coupled components to reduce ripple effects when implementations change while preserving clear collaboration contracts. Learners identify tight coupling, apply encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson presents the Command pattern as a way to encapsulate a request as named data so the sender does not need to know directly who will handle it or whether it runs immediately, enters a queue, or is scheduled for later.

## 1. The Problem with Calling Behavior Directly

In a simple design, one component directly calls a method on another component:

```ts
await paymentService.charge(orderId, amountMinor, currency);
```

This call style works well when the caller knows the collaborator directly and wants an immediate result. However, the caller becomes coupled to the service name, method signature, and execution timing. If the request later needs to be recorded first, queued, scheduled, or routed to another worker, the caller may have to change to match the new execution mechanism.

Several common requirements arise:

- Recording a request and processing it after the HTTP request has finished.
- Placing work into a queue so workers process it according to available capacity.
- Scheduling execution for a specific point in time.
- Retrying on transient errors without holding open the caller's connection.
- Recording an audit trail of requested actions and who initiated them.
- Persisting requests so processing can resume after a process restart.
- Allowing handlers to change without modifying the component originating the request.

The **Command pattern** addresses this coupling by representing the intent to perform work as a structured object or message. The sender constructs a command and passes it to a receiving endpoint; the handler is selected on the execution side. A command can be handled immediately or stored for later execution.

## 2. What Is a Command?

A Command is an explicit request, usually expressed by an action name and the data required to perform that action. For example:

- `CreateOrder`: create an order.
- `CancelOrder`: request cancellation of an order.
- `ReserveInventory`: reserve an inventory quantity.
- `SendInvoice`: send an invoice.
- `RebuildSearchIndex`: request rebuilding a search index.

A command typically has these traits:

1. **Expresses intent:** the command name states what the sender wants the system to do.
2. **Carries input data:** contains the information needed for the handler to process the request.
3. **Dispatched to a handler:** the caller does not need to invoke a concrete implementation directly.
4. **Can be recorded:** the command can be persisted, queued, or forwarded.
5. **Has execution semantics:** a command requests a state change or side effect; it does not merely query data.

Commands are often represented as immutable objects or message DTOs. For example:

```ts
type ReserveInventoryCommand = Readonly<{
  commandId: string;
  orderId: string;
  sku: string;
  quantity: number;
  requestedAt: string;
}>;
```

This object describes the request to reserve stock for an order. It has not performed the reservation yet. The handler will validate the data, check business rules, and call the component owning inventory.

## 3. Roles in the Command Pattern

A command flow typically includes these components:

| Role | Responsibility |
| --- | --- |
| Sender / caller | Creates the command from user intent or another workflow |
| Command | Encapsulates the action name and input data |
| Invoker / command bus | Accepts the command and routes it to the appropriate handler |
| Handler | Executes one command type and coordinates required business logic |
| Receiver | Component performing concrete work, such as a repository or gateway |
| Queue / scheduler | Stores or defers the command for later execution, if needed |
| Result / status store | Stores results or status for callers to look up in asynchronous execution |

```mermaid
flowchart LR
    A[Sender] --> B[Command]
    B --> C[Invoker / Command Bus]
    C --> D[Command Handler]
    D --> E[Receiver / Ports]
    C -. deferred dispatch .-> Q[(Queue / Scheduler)]
    Q --> D
    D --> R[(Result / Status Store)]
```

In a small application, the invoker can invoke the handler immediately in the same process. In a distributed system, the invoker can write the command to a broker for a worker to handle later. The Command pattern does not require a queue, broker, or microservices; the core principle is separating the request from the object that executes it.

## 4. How Command Decouples the Sender from the Handler

If a caller invokes `PaymentService.charge()` directly, the caller must know that service exists and depend on its signature. With a command, the caller only builds a request matching a published contract:

```ts
type SubmitPaymentCommand = Readonly<{
  commandId: string;
  orderId: string;
  amountMinor: number;
  currency: string;
}>;

interface CommandBus {
  dispatch(command: SubmitPaymentCommand): Promise<void>;
}

class CheckoutController {
  constructor(private readonly commands: CommandBus) {}

  async confirmPayment(order: Order): Promise<void> {
    await this.commands.dispatch({
      commandId: crypto.randomUUID(),
      orderId: order.id,
      amountMinor: order.total.amountMinor,
      currency: order.total.currency,
    });
  }
}
```

`CheckoutController` depends on `CommandBus`, not directly on `PaymentService` or `PaymentGateway`. Application configuration decides which handler receives the command and which adapter the handler uses.

Command does not automatically eliminate all dependencies. The caller still depends on the command's schema and semantics. Therefore, a command needs stable naming, data, and semantics suited to the sender's responsibilities.

## 5. Command and Command Handler

Typically, each command type has a dedicated handler owning its execution. The handler receives the command, validates input, invokes required ports, and returns a result or raises an error.

```ts
type ChargePaymentCommand = Readonly<{
  commandId: string;
  orderId: string;
  amountMinor: number;
  currency: string;
  idempotencyKey: string;
}>;

type ChargePaymentResult = Readonly<{
  paymentId: string;
  status: "authorized" | "declined";
}>;

interface PaymentPort {
  charge(input: {
    orderId: string;
    amountMinor: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<ChargePaymentResult>;
}

class ChargePaymentHandler {
  constructor(private readonly payment: PaymentPort) {}

  async handle(command: ChargePaymentCommand): Promise<ChargePaymentResult> {
    if (!Number.isInteger(command.amountMinor) || command.amountMinor <= 0) {
      throw new Error("INVALID_PAYMENT_AMOUNT");
    }

    if (!command.orderId || !command.currency || !command.idempotencyKey) {
      throw new Error("INVALID_PAYMENT_COMMAND");
    }

    return this.payment.charge({
      orderId: command.orderId,
      amountMinor: command.amountMinor,
      currency: command.currency,
      idempotencyKey: command.idempotencyKey,
    });
  }
}
```

The handler depends on `PaymentPort`, not directly on a payment provider's SDK. The production adapter implements the port; tests can inject a fake. The command describes the request, the handler orchestrates, and the port represents the external capability.

For commands with significant side effects, the handler must also check permissions, business state, and validity at execution time. Having accepted a command earlier does not mean underlying state remained unchanged since dispatch.

## 6. Separating Dispatch Time from Execution Time

Command allows the sender to create a request at one point in time and the handler to execute it at another. Common execution models include:

| Execution Mode | When Does the Handler Run? | How Does the Caller Receive the Result? |
| --- | --- | --- |
| Synchronous in-process | Immediately during the `dispatch` call | Awaits result or error within the same request |
| Asynchronous via queue | When a worker pulls the message | Receives command ID / accepted status, checks result later |
| Scheduled | At a configured time or condition | Receives schedule/command ID and pending status |
| Batch | When enough work accumulates or on schedule | Looks up results per command or batch |

```mermaid
sequenceDiagram
    participant U as Caller
    participant I as Invoker
    participant Q as Queue
    participant W as Worker
    participant H as Handler
    U->>I: Submit Command
    I->>Q: Persist / enqueue
    Q-->>I: Accepted
    I-->>U: commandId + accepted
    Note over Q,W: Wait time may vary
    W->>Q: Receive command
    W->>H: Handle command
    H-->>W: Result or error
    W->>Q: Acknowledge / retry
```

In an asynchronous model, `accepted` only means the system received the request per contract. It does not prove the business action completed. Callers need a way to look up status or receive outcome notifications.

## 7. Distinguishing Command Acceptance from Command Completion

When a command is queued, the response may return an identifier and initial status:

```json
{
  "commandId": "cmd-8f42",
  "status": "accepted",
  "statusUrl": "/commands/cmd-8f42"
}
```

Subsequently, state may transition through stages:

```mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Pending
    Pending --> Running
    Running --> Succeeded
    Running --> RetryScheduled
    RetryScheduled --> Running
    Running --> Failed
    Pending --> Cancelled
    Accepted --> Rejected
```

Systems do not necessarily use these exact state names. What matters is defining them clearly:

- `accepted`: the request passed intake checks and was recorded.
- `pending`: waiting for a worker or scheduled execution time.
- `running`: the handler is currently processing it.
- `succeeded`: the business action completed successfully.
- `retry_scheduled`: a transient error occurred and it will be retried per policy.
- `failed`: stopped after a non-retryable error or exhausting the retry budget.
- `cancelled`: the request was cancelled before starting or per defined cancellation rules.
- `rejected`: the request was rejected at intake.

Do not reuse a single `success` status for both successful enqueuing and business completion. Those two milestones mean very different things to callers and operations.

## 8. Command vs. Query and Event

Command, Query, and Event can all be represented as objects/messages, but they carry distinct semantics:

| Kind | Meaning | Side-Effect Expectation | Example |
| --- | --- | --- | --- |
| Command | Request that the system perform an action | May mutate state | `CancelOrder` |
| Query | Request to read data or compute a result | Does not mutate business state | `GetOrderDetails` |
| Event | Notification that a fact has occurred | Past fact; consumers react as needed | `OrderCancelled` |

Command names usually use imperative verbs: `Create`, `Approve`, `Reserve`, `Cancel`. Events typically describe something that happened: `OrderCreated`, `PaymentAuthorized`, `InventoryReserved`.

A command may be accepted without being executed yet; an event describes what already happened. Never emit `OrderCreated` merely because `CreateOrder` was received. Only emit the event once the order has actually been created according to business rules.

A command can return a result in a synchronous flow. A query returns data. An event typically does not require the producer to wait for consumers to finish. This is a semantic difference, not merely a class-naming convention.

## 9. Synchronous Commands Inside an Application

The Command pattern can be used without a queue. An in-process command bus receives a command and invokes the matching handler, returning the result to the caller:

```ts
type CreateOrderCommand = Readonly<{
  customerId: string;
  items: ReadonlyArray<{ sku: string; quantity: number }>;
}>;

type CreateOrderResult = Readonly<{ orderId: string }>;

interface CreateOrderHandler {
  handle(command: CreateOrderCommand): Promise<CreateOrderResult>;
}

class CreateOrderUseCase {
  constructor(private readonly handler: CreateOrderHandler) {}

  execute(command: CreateOrderCommand): Promise<CreateOrderResult> {
    return this.handler.handle(command);
  }
}
```

The caller sends a structured request while the handler is injected from outside. In larger applications, a command bus can look up handlers by command type and apply middleware such as logging, authorization, validation, or transactions.

If there is only one handler and no dynamic dispatch is needed, a concrete use-case interface can be simpler than a generic command bus. Do not introduce a bus merely to add an extra forwarding layer without boundary or coordination benefits.

## 10. Asynchronous Commands via a Queue

To execute later, a command must be represented as serializable, storable data. An envelope typically includes:

- `type`: command type.
- `schemaVersion`: payload structure version.
- `commandId`: unique request identifier.
- `createdAt`: timestamp when the request was created.
- `correlationId` or `causationId`: workflow linking metadata, if needed.
- `payload`: business data of the command.

Example:

```json
{
  "type": "ChargePayment",
  "schemaVersion": 1,
  "commandId": "cmd-8f42",
  "createdAt": "2026-12-11T09:00:00.000Z",
  "correlationId": "checkout-92a1",
  "payload": {
    "orderId": "order-2048",
    "amountMinor": 250000,
    "currency": "VND",
    "idempotencyKey": "pay-order-2048"
  }
}
```

The sender does not need to know which worker will process it or which machine the worker runs on. The queue retains the message under its persistence and delivery policies. The worker receives the envelope, validates the schema, converts it into a typed command, and invokes the handler.

Commands stored in a queue should use simple, stable, serializable data. Never place objects containing connections, callbacks, closures, runtime-bound class instances, or references to sender memory inside the payload.

## 11. Scheduled Execution and Meaningful Timing

Commands can be saved to execute at a future time, such as sending an invoice on a scheduled date or closing an order after a payment window expires.

A scheduling request must specify:

- Absolute timestamp vs. relative duration.
- Time zone and daylight saving rules if using local time.
- Creation time, planned execution time, and final deadline.
- Behavior when the scheduler runs late or workers are down.
- Whether a scheduled command can be modified or cancelled.
- If the command arrives late, whether the handler acts on current state or the creation-time snapshot.

For instance, "send at 9 AM tomorrow in Hanoi" must be converted into an explicit timestamp with time zone. Storing a string like `"tomorrow 9 AM"` can be misinterpreted when workers run in a different time zone or process data days later.

The command can carry `executeAt` or the scheduler can store execution timing in separate metadata. Either way, semantics must be clear so handlers do not guess timing.

## 12. Handling Duplicate Commands and Idempotency

Queues can often redeliver messages when a worker crashes, loses connectivity, or fails to acknowledge in time. Consequently, the same command may be processed multiple times. Never assume a command is delivered exactly once.

**Idempotency** is the ability to handle the same repeated request without producing extra side effects beyond the intended result. `commandId` or `idempotencyKey` can be used to detect previously processed requests.

A typical flow includes:

1. The handler receives the command and checks an inbox/deduplication table by `commandId`.
2. If the command already completed, return the stored result or confirm prior processing.
3. If not yet processed, apply business changes and record the command and result within the same transaction whenever possible.
4. After the transaction commits, acknowledge the message to the broker.

If side effects occur in an external system, a local transaction alone cannot guarantee the entire operation happens once. Pass an idempotency key to the provider if supported, store processing state, and maintain reconciliation workflows when outcomes are uncertain after timeouts.

## 13. Retries, Errors, and Dead-Letter Queues

Handlers may encounter transient errors like timeouts, dropped connections, or rate limits; they may also encounter errors unrecoverable by retrying, such as invalid data, insufficient permissions, or disallowed business states.

The processing contract should distinguish:

- **Retryable error:** likely to resolve upon retry, with explicit backoff and caps.
- **Permanent error:** invalid or rejected request; mark failed/rejected and record the reason.
- **Unknown outcome:** external system may have executed the side effect while the response was lost; requires idempotency or reconciliation before retrying.

After exhausting attempts, messages can be routed to a dead-letter queue for investigation. A dead-letter queue is not a place to forget data; store the command ID, error type, delivery count, timestamps, and correlation metadata sufficient for investigation without exposing secrets.

Never retry indefinitely. Retry budgets, deadlines, backoff, jitter, and operational alerts help bound load and surface stuck commands.

## 14. Preventing Lost Commands Between Data Writes and Message Dispatch

A common bug is updating the database and publishing a command/event to a broker as two separate operations:

1. Writing the order to the database succeeds.
2. The process crashes before sending the message.

Then the order state is saved, yet the worker never receives the follow-up request. Conversely, if the message is sent first and the database rolls back, a worker may process a command for an uncommitted change.

**Transactional Outbox** closes this gap by writing both the business change and an outbox record within the same database transaction. A publisher reads the outbox, dispatches the message to the broker, and then marks the record as published. Because the publisher may send duplicates if interrupted mid-flight, consumers still need idempotency.

Outbox guarantees that commands/events to be emitted are durably stored alongside data changes within a local transaction. It does not by itself guarantee exactly-once end-to-end delivery.

## 15. Security and Data Inside Commands

Commands may sit on disk, in queues, logs, or observability tools for extended periods. Therefore, payloads should contain only the data strictly needed for processing.

- Do not put passwords, access tokens, private keys, or secrets inside commands.
- Do not trust `actorId`, `tenantId`, or permissions supplied arbitrarily by clients; establish them from authenticated context at a trusted boundary.
- Handlers must verify permissions and business state at execution time, as permissions may be revoked after a command is enqueued.
- Minimize personal data in payloads and logs; use reference IDs where possible.
- Validate schemas, sizes, enums, and input bounds before processing.
- Define retention, encryption, and access control policies for queues and dead-letter queues.

The fact that a command was accepted does not guarantee permission to act remains valid forever. For sensitive operations, handlers must re-validate context and preconditions before causing side effects.

## 16. Command Versioning and Compatibility

Commands can remain in queues longer than a single deployment cycle. A newer producer may send payloads an older worker does not yet understand; a newer worker may receive messages generated by an earlier version.

Manage:

- Schema versions or message types.
- Required fields, optional fields, and defaults.
- How unknown fields or enum values are handled.
- Rules for upcasting/transforming old payloads into current internal commands.
- Support windows for old versions and draining backlogged messages.
- Safely running multiple worker versions concurrently.

Do not serialize internal class names directly as durable contracts. Use explicit message types and versioned schemas, with adapters translating envelopes into internal command types. This allows refactoring classes without breaking stored messages.

## 17. Can Commands Be Cancelled or Undone?

An already-created command is not always cancellable or undoable. This depends on execution state and business rules.

- If the command is still pending, the scheduler or queue may support cancelling it before a worker claims it.
- If the handler has already started, cancellation may only be cooperative; the handler must check a cancellation token at safe checkpoints.
- Once side effects have committed, deleting a command cannot be assumed to restore prior state.
- In distributed workflows, a **compensating command** such as `RefundPayment` or `ReleaseReservation` may be required to offset an action that already took place.

Command history aids auditing and investigation, but by itself does not provide safe undo. Explicitly document semantics for cancellation, rollback, compensation, and irreversible states.

## 18. Testing Commands and Handlers

The Command pattern establishes clear boundaries for layered testing:

| Test Layer | What to Verify | Appropriate Dependencies |
| --- | --- | --- |
| Command validation | Payload types, value ranges, and input rules | Raw data directly |
| Handler unit test | Business rules, permissions, requested side effects | Fakes/stubs for ports |
| Command bus test | Command types route to the right handler; middleware order | Fake handlers or test registry |
| Serialization contract | Envelope encode/decode preserves schema and version | Actual serializer |
| Queue integration | Ack, retry, visibility timeout, dead-letter, redelivery | Test broker or compatible environment |
| Outbox integration | Business changes and outbox commit/rollback together | Database test |
| End-to-end | Intake, execution, and status-lookup flow | Integrated components |

For example, a handler unit test can inject a fake `PaymentPort` to verify a valid command passes the right amount and idempotency key. A separate integration test verifies the payment adapter maps provider responses, errors, and timeouts according to the contract.

For asynchronous commands, test duplicate delivery, worker crashes prior to acknowledgment, transient handler errors, expired commands, and legacy schema versions. Tests should verify recorded business outcomes and states, not merely that a handler function was invoked.

## 19. Common Anti-Patterns

**Commands that are meaningless wrappers:** if an object merely wraps one argument and immediately calls a single method without creating a boundary or coordination capability, a command adds classes without benefit.

**Commands carrying behavior and infrastructure dependencies:** stuffing database connections, HTTP clients, or callbacks into a command makes it non-serializable and tied to its creation environment. Commands should describe requests as data.

**Using commands for pure queries:** queries have read-only semantics; naming a read-only operation as a command obscures intent and creates confusion about side effects.

**Treating enqueuing as completion:** an `accepted` response does not prove the handler ran. Provide status tracking and result lookup.

**Assuming messages are processed once:** redelivery can occur. Design idempotent handlers and manage side effects.

**Retrying all errors:** permanent errors or unknown outcomes can produce duplicate side effects. Classify errors, bound retries, and use reconciliation where necessary.

**Putting sensitive data in payloads:** queues, logs, and dead-letter queues may persist data for a long time. Minimize data, enforce authorization, and set retention policies.

**Unversioned schemas:** backlogged messages may be incompatible with newer workers. Use schema versioning and migrations/adapters.

**Overusing a generic command bus:** a bus with heavy layers of registries, reflection, and middleware without real need obscures control flow. Start with simple contracts and expand as needed.

## 20. Process for Applying the Command Pattern

When decoupling the sender from execution timing or location, proceed as follows:

1. **Define intent:** state the action requested by the caller and desired outcome.
2. **Design command data:** choose naming, fields, identifiers, timestamps, and semantics; keep payloads minimal.
3. **Identify the handler owner:** pick the module owning the rules and state to be modified.
4. **Define ports:** have the handler depend on abstractions for required databases, APIs, or brokers.
5. **Choose execution timing:** synchronous, queued, scheduled, or batch based on latency and durability needs.
6. **Define outcomes:** distinguish accepted, running, succeeded, failed, retry, and cancelled.
7. **Guard against duplicate processing:** command IDs, idempotency keys, inbox/outbox, or side-effect reconciliation.
8. **Manage errors and versions:** retry policies, dead-letter handling, schema versions, and support windows.
9. **Test boundaries:** test handlers, buses, serializers, queues, and adapters at the appropriate layers.
10. **Monitor operations:** track queue depth, command age, processing duration, retries, failures, and dead-letter queues.

Do not choose asynchronous processing merely because a queue is available. If the caller needs an immediate answer and the workflow is short, an in-process synchronous command may suffice. Separate execution timing only when there is a clear requirement for durability, load leveling, retries, scheduling, or ownership.

## 21. Self-Review Checklist

Before introducing a command into the system, verify:

- [ ] Does the command name express a specific business intent?
- [ ] Does the payload contain only necessary data and remain serializable if stored or transmitted?
- [ ] Does the caller depend on the command contract or bus abstraction without knowing the concrete handler?
- [ ] Does a dedicated handler own execution and business rules?
- [ ] Does the handler depend on ports instead of SDKs or direct infrastructure details?
- [ ] Has synchronous, asynchronous, scheduled, or batch execution been explicitly chosen?
- [ ] Is acceptance status distinguished from completion status?
- [ ] Is there a command ID/idempotency strategy for redelivery and retries?
- [ ] Are transient errors, permanent errors, and unknown outcomes handled distinctly?
- [ ] Are schemas versioned with compatibility policies for backlogged messages?
- [ ] Are permissions and business state verified at execution time appropriately?
- [ ] Are payloads, logs, and dead-letter queues free of secrets or unnecessary sensitive data?
- [ ] Do tests cover handlers, contracts, queues/outbox, and duplicate delivery?
- [ ] Are metrics and procedures in place for stuck or failed commands?

## 22. Conclusion

Command encapsulates a request as named data with an explicit contract. The sender creates the command; the invoker or command bus routes it to a handler; the handler executes through the ports it needs. This organization reduces direct coupling between callers and implementations while allowing flexible execution timing.

Commands can run immediately in-process, be queued, or be scheduled. When separating dispatch time from execution time, the system must explicitly define accepted vs. completed states, schema versions, retries, idempotency, security, and status lookup. When these semantics are published and tested at the right boundaries, the Command pattern enables components to collaborate over stable contracts and evolve implementations independently.

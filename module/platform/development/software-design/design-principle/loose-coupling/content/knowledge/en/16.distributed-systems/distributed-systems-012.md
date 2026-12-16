# Choosing Synchronous or Asynchronous Communication Based on Concrete Trade-Offs

When one component needs a capability owned by another, the team must choose an appropriate interaction style. A synchronous request can answer immediately so the caller decides the next step. An asynchronous message or event can decouple processing timing, reduce dependence on consumer availability, and absorb bursty load. Each approach creates distinct forms of coupling, costs, and failure-handling demands.

**Choosing synchronous or asynchronous communication based on concrete trade-offs** means starting from business requirements, tolerable latency, required consistency, fault tolerance, and operational ownership; only then choosing request/response, commands, events, queues, or workflows. Never assume synchronous is always simpler or asynchronous always scales better.

In loose coupling design, collaboration contracts must specify who needs the outcome, when it becomes available, which states are published, how errors are handled, and which component owns advancing the workflow. An asynchronous system can still be tightly coupled if consumers depend on internal schemas, message ordering, or an unowned event chain. A synchronous call can still maintain low coupling if it crosses a stable contract, enforces clear timeouts, and avoids leaking implementation details.

## 1. Two Communication Styles Address Two Different Needs

**Synchronous communication** occurs when the caller sends a request and waits for the operation's outcome before continuing. HTTP request/response, RPC, or method calls behind an abstraction can all carry synchronous semantics.

Example: Checkout calls Payment to authorize funds. Checkout needs to know whether payment is approved or declined to decide whether order confirmation can proceed.

**Asynchronous communication** occurs when the caller dispatches a message or initiates work and continues without waiting for the consumer to finish processing. The consumer processes later and may return outcomes via events, callbacks, workflow state, or a query API.

Example: after an order is confirmed, Order emits `OrderConfirmed`. Notification receives the event and sends an email when ready. Order does not need to wait for email delivery before confirming the order.

| Aspect | Synchronous | Asynchronous |
|---|---|---|
| Response | Outcome returned in the same wait flow | Outcome may arrive later or be queried |
| Time dependence | Caller depends on provider availability during call | Caller usually needs only the broker or receiver to accept the message |
| Consistency | Easy to obtain latest decision from owner when API guarantees it | May incur update lag and eventual consistency |
| Errors | Returned immediately in call or timeout | Errors surface later; requires retries, dead-letter, and monitoring |
| Coordination | Typically lives in call stack or request workflow | Requires managing messages, states, and correlation |
| Load | Caller holds connections/resources while waiting | Queues absorb bursts and pace consumers |
| Coupling | Temporal and availability coupling | Coupling to schemas, event semantics, ordering, and lifecycles |
| Observability | Direct request-response traces | Requires correlation across multiple messages and steps |
| User experience | Fits when immediate feedback is required | Fits when pending states or deferred completion are acceptable |

Neither option wins in every scenario. Choose based on what the caller truly needs to know and when the business needs to know it.

## 2. Start from Business Requirements, Not Technology

Before picking HTTP, a message broker, or an event bus, answer:

1. Does the caller need the provider's result to finish the current decision?
2. Can the user or calling system tolerate a pending state?
3. If the provider is temporarily unavailable, can the workflow safely proceed?
4. How fresh must the data being read be?
5. Does the work have side effects or require idempotency?
6. Does processing order carry business meaning?
7. Is a per-request reply needed, or only notification that a fact occurred?
8. Who is responsible for retries, tracking, and handling failed work?
9. What are the maximum wait time and latency budget?
10. Must the operation be cancelable if the caller loses interest?

Examples:
- Checking access permissions before returning data usually requires synchronous results because the system must decide immediately whether access is permitted.
- Sending a confirmation email after placing an order can usually be asynchronous because sending email does not decide whether the order was accepted.
- Reserving stock before confirming an order needs an authoritative response from Inventory, yet can sit inside an asynchronous workflow if the business allows orders in a processing state.
- Generating a large report can return a job ID immediately while a worker builds the file and updates status.
- Updating a search index can usually follow events because search data tolerates bounded lag.

A single capability can need both styles. Payment can offer a synchronous `authorize` command for fast outcomes while also emitting `PaymentSettled` events to report settlement arriving later.

## 3. When Should You Use Synchronous Communication?

Synchronous fits when the caller needs an authoritative outcome before making its next decision.

Common cases:

- Permission or policy checks that must run before returning data.
- Validating inputs required to proceed with an operation.
- Querying data that must be fresh under the owner's guarantees.
- A command needing an immediate accept/reject response.
- Users expecting instant feedback and the operation fits the latency budget.
- Short tasks with clear resource limits and stable provider capacity.

Authoritative inventory check example:

~~~ts
type Availability = Readonly<{
  productId: string;
  availableQuantity: number;
  version: number;
}>;

interface InventoryQueries {
  getAvailability(productId: string): Promise<Availability>;
}

class AddToCartHandler {
  constructor(private readonly inventory: InventoryQueries) {}

  async execute(productId: string, quantity: number): Promise<void> {
    const availability = await this.inventory.getAvailability(productId);

    if (availability.availableQuantity < quantity) {
      throw new InsufficientStockError();
    }

    // Add to cart; this operation does not reserve stock yet.
  }
}
~~~

This is a query for display or preliminary checks. It does not guarantee stock will still exist at checkout because state can change afterward. If the business requires holding stock, call an authoritative `reserve` command; never treat a read response as a reservation.

Synchronous is often simpler when an immediate decision is needed, yet each additional dependency increases latency and failure probability. Bound hop counts and wait durations.

## 4. When Should You Use Asynchronous Communication?

Asynchronous fits when the caller does not need to wait for the final outcome or when work can finish after the initial request.

Common cases:

- Sending notifications, search indexing, analytics, or syncing read models.
- Processing files, reports, videos, or long-running tasks.
- Work that can be queued for load smoothing.
- One fact needing broadcast to multiple independent consumers.
- Multi-step workflows requiring state persistence and failure recovery.
- Providers with uneven availability whose work can wait.
- Callers needing rapid release and able to check outcomes later.

Submitting a report generation request:

~~~ts
type ReportJobAccepted = Readonly<{
  jobId: string;
  status: "queued";
}>;

interface ReportJobs {
  submit(command: CreateReportCommand): Promise<ReportJobAccepted>;
  getStatus(jobId: string): Promise<ReportJobStatus>;
}
~~~

The API can return HTTP `202 Accepted` with a job ID. Workers process later. Clients poll status, receive webhooks, or subscribe to notifications when the report is ready.

Crucial distinction: `202` means the request was accepted under contract, not that the job finished. The system must publish states (`queued`, `running`, `succeeded`, `failed`, or `cancelled`) and result retention windows.

Asynchrony does not eliminate errors. It shifts errors into a separate lifecycle requiring retries, observability, dead-letter handling, and recovery procedures.

## 5. Distinguishing Commands, Queries, and Events

Three message types are frequently confused:

- **Query:** requests data and expects a result. Usually synchronous request/response, though it can spawn an async query job for large or slow results.
- **Command:** asks an owner to execute an action. Can be synchronous if the caller needs the result immediately, or asynchronous if pending is acceptable.
- **Event:** announces a fact that occurred. Usually emitted asynchronously and may have multiple consumers.

Examples:

| Message | Meaning | Usually Suitable Style |
|---|---|---|
| `GetAvailability` | Query available stock | Synchronous query |
| `ReserveItems` | Ask Inventory to hold stock | Command; sync or async depending on workflow |
| `InventoryReserved` | Announce reservation was created | Asynchronous event |
| `SendOrderEmail` | Request sending email | Asynchronous command |
| `OrderConfirmed` | Announce order was confirmed | Asynchronous event |
| `GetReportStatus` | Query job status | Synchronous query |

An event is not a renamed command. An event describes what happened; a command describes what the caller wants an owner to do. If an event triggers a consumer to act, that consumer still decides its own command or policy.

## 6. Latency and User Experience Trade-Offs

With sequential synchronous call chains, end-to-end latency approaches the sum of step times plus overhead:

\[
T_{total} \approx T_1 + T_2 + \dots + T_n + T_{network}
\]

If steps are independent and called in parallel, latency approaches the slowest step plus overhead, though load and dependency count remain.

Asynchrony can shorten initial response time because the caller only waits for message acceptance. However, business completion time still exists, and users may still wait for the final state.

Example:
- Synchronous: user clicks "Confirm", system waits for Payment and Inventory, then returns the outcome.
- Asynchronous: system creates a workflow, returns "processing", then updates once Payment and Inventory finish.

Measure two distinct times:
- **Response latency:** time until the caller receives a response.
- **Completion latency:** time until the full business work finishes.

Optimizing response latency by returning pending can improve UX when the UI clearly explains status. If users need immediate certainty, returning pending with no tracking mechanism worsens UX.

## 7. Availability and Failure Propagation Trade-Offs

In synchronous calls, providers must be available while the caller waits. If a caller depends on three mandatory providers, an outage or timeout in any one can fail the request.

A rough estimate: if dependencies are independent and each has availability \(A_i\), a request needing all dependencies has availability roughly equal to the product of \(A_i\). Independence rarely holds completely, yet the calculation shows how adding mandatory dependencies lowers completion odds.

Asynchrony reduces dependence on immediate consumer availability when a message broker can durably accept and store messages. Still:
- The broker becomes a critical dependency.
- Queues can fill up or build backlogs.
- Consumers can stay down for long periods.
- Poison messages or unprocessable payloads can arise.
- Systems can acknowledge accepting messages yet never finish work if monitoring is missing.

Define the point of accountability:
- If an API returns success after writing to an outbox/broker, it commits that the message is durably stored under defined guarantees.
- If an API returns success after merely placing a message in memory, a process crash can lose the request.
- While consumers have not processed yet, the business must represent pending status rather than claiming completion.

## 8. Temporal and Availability Coupling

Synchronous communication creates **temporal coupling**: caller and provider must be available together during request execution. Callers are also bound by provider timeouts, connection pools, and capacity.

Asynchrony can reduce temporal coupling since publishers and consumers need not run simultaneously. However, it introduces other forms of coupling:
- Message schemas and versions.
- Event semantics and workflow states.
- Ordering, partition keys, and delivery guarantees.
- Retention, replay, and dead-letter policies.
- Consumer groups and subscription ownership.
- Processing deadlines and completion SLAs.

For example, Order emits `OrderPlaced`. Inventory consumers depend on the event schema and semantics of `orderId`, `items`, and `quantity`. If the publisher changes the meaning of `quantity` without versioning the contract, consumers remain coupled despite asynchronous communication.

A stable, versioned message contract is essential so asynchronous communication reduces coupling rather than merely shifting it from API calls to message schemas.

## 9. Data Consistency and Freshness

Synchronous calls do not automatically guarantee consistency; that depends on contracts and storage semantics. However, a synchronous query to the owner can supply fresh data under the owner's consistency guarantees.

Asynchrony typically introduces eventual consistency: the publisher emits an event, consumers process later, and projections update after some delay.

Define:
- Is data read from the authoritative source or a read model?
- How much lag can projections tolerate?
- Do consumers need `version` or `updatedAt`?
- Is displaying stale data acceptable?
- If events are delayed or lost, what reconciles them?
- Can a business decision safely rely on an old snapshot?

Examples:
- Search indexes can lag a few seconds acceptably.
- Account balances deciding transactions may need synchronous checks at the owner.
- Reporting dashboards usually accept eventual consistency.
- Stock reservations need authoritative operations rather than relying solely on potentially stale stock projections.

Do not replace a query needing fresh data with events if the business cannot tolerate stale reads. Conversely, do not synchronously query every source just to build a dashboard when data can be aggregated and updated via events.

## 10. Impact on Transactions and Atomicity

A local database transaction ensures multiple updates commit or roll back together within one database. A synchronous call chain across services does not automatically become a distributed transaction. If service A commits and service B fails, A's state has already changed.

Asynchrony does not solve transactions by itself either. A publisher can commit data and crash before publishing the event, or publish the event and then roll back the transaction.

A common pattern is transactional outbox:
1. Within one database transaction, save business changes and an outbox record.
2. A worker reads the outbox and publishes messages.
3. After publishing succeeds, mark or record sent status.
4. Consumers process idempotently.

~~~text
Application command
       |
       v
+------------------------+
| One database transaction|
| - update business data  |
| - insert outbox record  |
+------------------------+
       |
       v
Outbox publisher
       |
       v
Message broker
       |
       v
Consumer
~~~

Outbox closes the gap between committing data and emitting messages, yet publishers can send duplicates if they crash after publishing before marking sent. Consumers still need idempotency.

When workflows span multiple owners, consider Sagas or process managers. Each step commits locally and has compensating actions if later steps fail. Compensation is not atomic rollback; it is a new business action that can itself fail and requires monitoring.

## 11. Error Handling in Synchronous Communication

A synchronous contract must clearly specify:
- Overall timeout and per-hop timeouts.
- Deadlines propagated across requests.
- Which errors are validation, business rejection, provider unavailable, or protocol errors.
- Whether retries are allowed and max attempt counts.
- Idempotency keys for commands with side effects.
- Circuit breakers or bulkheads during prolonged provider outages.
- Fallback behavior if any.
- Cancellation when the caller stops waiting.

Do not retry every error. Validation and business rejections are generally non-retryable. Timeouts after dispatching a command can leave unknown outcomes; look up by idempotency key or operation ID before resending.

~~~ts
type ReserveResult =
  | { status: "reserved"; reservationId: string }
  | { status: "rejected"; reason: "insufficient-stock" }
  | { status: "unknown"; operationId: string };

interface InventoryCommands {
  reserve(command: {
    orderId: string;
    items: readonly { productId: string; quantity: number }[];
    idempotencyKey: string;
  }): Promise<ReserveResult>;
}
~~~

The union result clarifies that timeouts or lost connections do not mean reservation failed. Consumers can look up `operationId` or idempotency keys to determine the outcome.

## 12. Error Handling in Asynchronous Communication

An asynchronous consumer needs a lifecycle policy:
- Bounded retries with backoff.
- Classification of retryable vs. non-retryable errors.
- Dead-letter queues or quarantine for unprocessable messages.
- Idempotency when messages are redelivered.
- Handling delayed or out-of-order messages.
- Tracking backlog, age of oldest message, and consumer lag.
- Reconciliation when events are lost or state diverges.
- Safe replay procedures.
- Owners for poison messages and alerts.

Delivery semantics are typically described as:
- **At-most-once:** messages are not redelivered, yet may be lost.
- **At-least-once:** messages may be delivered multiple times; consumers must be idempotent.
- **Effectively-once:** achieves near-once effect through deduplication, idempotency, and appropriate state persistence; never assume brokers automatically guarantee end-to-end exactly-once for the entire business process.

Idempotent consumer example:

~~~ts
interface ProcessedMessages {
  hasProcessed(eventId: string): Promise<boolean>;
  markProcessed(eventId: string): Promise<void>;
}

class OrderConfirmedHandler {
  constructor(
    private readonly processed: ProcessedMessages,
    private readonly notifications: NotificationSender
  ) {}

  async handle(event: OrderConfirmed): Promise<void> {
    if (await this.processed.hasProcessed(event.eventId)) {
      return;
    }

    await this.notifications.sendOrderConfirmation(event.orderId);
    await this.processed.markProcessed(event.eventId);
  }
}
~~~

This snippet illustrates the concept yet leaves a window if the notification sends and the process crashes before `markProcessed`. Production code needs idempotency at the notification provider or recoverable send-state tracking. Persist deduplication records alongside side effects in transactions/outbox/inbox wherever possible.

## 13. Timeouts, Deadlines, and Cancellation

In synchronous calls, timeouts limit caller wait duration. Deadlines mark the latest point in time an entire operation remains meaningful. If every hop sets an independent timeout without propagating deadlines, total elapsed time can exceed the caller's budget.

Example request with a 2-second deadline:
- Gateway uses 200 ms.
- Checkout uses at most the remaining time.
- Payment receives the remaining deadline rather than a fresh 2 seconds.
- Retries run only while sufficient budget remains.

Timeouts do not prove providers stopped. When callers stop waiting while providers proceed with side effects, the system requires idempotency and operation state.

In asynchronous communication, timeouts apply to:
- Time waiting for broker acknowledgment.
- Deadline for consumers to begin processing.
- Workflow completion SLAs.
- Worker lease/visibility timeouts.
- Business expirations, such as reservation expiry.

Cancellation needs explicit semantics: canceling waiting, requesting work cancellation, or confirming work was canceled. Never treat those three as equivalent.

## 14. Backpressure and Load Regulation

Synchronous calls push pressure back to callers: slow providers cause callers to hold connections, threads, or request slots longer. Unbounded, one slow provider can exhaust resources across consumers.

Asynchrony uses queues to absorb bursts, yet queues do not create infinite capacity. When publish rates exceed consume rates, backlogs grow.

Monitor:
- Publish and consume rates.
- Queue depth and oldest message age.
- Consumer lag.
- Retry and dead-letter counts.
- Concurrency and resource limits.
- Completion times per workload type.

Regulation measures:
- Bound worker concurrency.
- Batch messages with appropriate sizes.
- Rate-limit per provider.
- Pause or throttle publishers when needed.
- Isolate queues for workloads with different SLAs.
- Set retry budgets and backoff.
- Use bulkheads so one workload cannot starve workers.

Do not treat queues as infinite storage. Enforce retention, quotas, backlog alerts, and procedures for consumer outages.

## 15. Ordering and Causality

Synchronous request/response typically preserves order within a single caller flow when awaiting each step. Yet concurrent requests can still finish out of order.

Asynchrony demands explicit ordering rules:
- Must order be preserved per aggregate or entity?
- Can different entities process in parallel?
- Do events carry versions or sequence numbers?
- How do consumers handle stale events?
- Can duplicate events arrive?
- Which chains do correlation IDs and causation IDs trace?

For example, `OrderUpdated` version 8 arrives before version 7. A projection consumer may skip version 7 if version 8 was already applied, or store full history depending on purpose. Rules must be explicit and tested.

Never rely on global broker ordering when the broker only guarantees per-partition ordering. Choose partition keys by aggregate when ordering within that scope is needed.

## 16. Observing and Diagnosing Both Styles

Synchronous calls usually yield a trace linking the request and downstream spans. Asynchrony must stitch traces across producers, brokers, and consumers, even when processing happens minutes later.

Include:
- Correlation ID for the use case or workflow.
- Causation ID for the message triggering the current message.
- Message/event ID for deduplication.
- Aggregate ID and version where applicable.
- Producer, consumer, and contract version.
- Created, received, and processed timestamps.
- Retry counts and dead-letter reasons.
- Workflow/job ID and status.

Synchronous metrics:
- p50/p95/p99 latency.
- Timeout and error rates.
- Connection pool saturation.
- Retry counts and circuit breaker states.
- Dependency availability.

Asynchronous metrics:
- Queue depth.
- Age of oldest message.
- Consumer lag.
- Processing duration.
- Retry/dead-letter rates.
- End-to-end completion latency.
- Count of overdue pending workflows.

Do not log secrets or full sensitive payloads. Use filtered metadata for tracing and govern business data under retention policies.

## 17. Security and Access Control

Both synchronous and asynchronous paths require authentication and authorization, though enforcement points may differ.

Synchronous:
- Authenticate callers and audiences.
- Enforce permissions at the authoritative owner.
- Bound payloads, request rates, and timeouts.
- Never trust unverified caller-asserted headers or identities.

Asynchronous:
- Authenticate publishers and topic/queue publish permissions.
- Consumers verify origin, schema, and tenant context.
- Never equate ability to send a message with authorization to perform every action.
- Secure message brokers, encryption, and retention.
- Guard against replay attacks and forged messages.
- Avoid placing credentials or unnecessary PII inside events.

Events often live longer than HTTP requests, may be replayed, and may be read by many consumers. Minimize included data, enforce topic permissions, and define deletion/retention policies.

## 18. Combining Synchronous and Asynchronous in One Workflow

Many real systems combine both. A workflow can accept a command synchronously to acknowledge receipt, then process asynchronously and emit events upon completion.

Order creation example:
1. Synchronous API validates the request and creates the Order in `pending` state.
2. In the same transaction, persist Order and the `OrderSubmitted` outbox event.
3. Workers process credit checks and stock reservations.
4. Steps emit `CreditApproved` or `InventoryReserved` outcomes.
5. Workflow updates Order to `confirmed` or `rejected`.
6. Query API or notification informs the client of the outcome.

~~~text
Client
  |
  | POST /orders
  v
Order API
  |
  | transaction: Order(pending) + Outbox
  v
Outbox Publisher ---> Broker
                         |
                         v
                   Order Workflow
                    |          |
                    v          v
                  Credit    Inventory
                    |          |
                    +----+-----+
                         |
                         v
                 Order status update
                         |
                         v
                Query / notification
~~~

The API can return `202` with `orderId`. Contracts must specify:
- When is an order considered accepted?
- How long can pending last?
- When does it transition to confirmed/rejected?
- Which endpoint does the client poll?
- If the workflow fails, who retries or handles manually?
- If the user cancels while processing, what are the semantics?

Never return `200` meaning "order confirmed" when in reality the request was merely enqueued.

## 19. Quick Decision Table by Requirement

| Requirement | Commonly Suitable Choice | Required Conditions |
|---|---|---|
| Need immediate access-control decision | Synchronous | Short timeout, authoritative owner |
| Need fresh data query before continuing | Synchronous | Explicit consistency contract |
| Post-transaction email delivery | Asynchronous | Retries, idempotency, and delivery status |
| Generating long-running reports | Asynchronous | Job ID, status query, retention |
| Updating search indexes | Asynchronous | Tolerated lag and replay/rebuild |
| Reserving stock to confirm an order | Synchronous command or async workflow | Defined reservation, expiry, and compensation |
| Payment needing authorization before proceeding | Usually sync for authorize, events for later settlement | Idempotency and unknown outcome |
| Broadcasting updates to many consumers | Asynchronous event | Versioned schemas and consumer ownership |
| Multi-step, long-running workflows | Asynchronous/process manager | Durable state, retries, and compensation |
| Reading small, stable data within a use case | Synchronous | Latency and availability within budget |

This table is a starting point. Final decisions must rest on business semantics and SLAs, not merely operation category.

## 20. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using async for every call | Unnecessary workflow complexity, pending states, and eventual consistency | Use async only with clear benefits |
| Using sync for every step | Callers hold resources and depend on all providers' availability | Split out work not needing immediate outcomes |
| Treating events as commands | Consumers unsure whether messages announce facts or demand action | Distinguish events and commands |
| Returning success on enqueue without saying so | Callers mistakenly assume work completed | Return accepted/pending and job IDs |
| Skipping idempotency | Duplicate messages or requests trigger duplicate side effects | Use operation IDs, deduplication, and idempotent handlers |
| Retrying every error | Amplified load, duplicate transactions | Classify errors and enforce retry budgets |
| Timing out without checking outcome | Callers resend commands that may already have succeeded | Use unknown state and query by idempotency key |
| Missing dead-letter/reconciliation | Failed messages vanish silently | DLQs, alerts, and replay workflows |
| Emitting unversioned events | Old consumers break when publishers change payloads | Version contracts and compatibility tests |
| Relying on global ordering | Races when brokers guarantee ordering only per partition | Partition by aggregate and use versions |
| Unbounded queues | Backlogs grow until storage or SLAs fail | Quotas, backpressure, and alerts |
| Using async to hide broken ownership | Multiple consumers decide or write data | Keep write authority at the owner |
| Measuring response latency while ignoring completion latency | UX looks fast while business work stalls | Track both milestones |

## 21. Selection and Verification Process

When designing a new communication boundary, follow these steps:

1. **Describe the business decision:** what must the caller know to proceed?
2. **Identify the owner:** which component holds authority for the data or action?
3. **Set SLAs:** response latency, completion latency, availability, and deadlines.
4. **Define consistency:** how fresh must data be, and are pending/stale states acceptable?
5. **Choose interaction style:** query, command, or event; sync or async.
6. **Design error handling:** timeouts, unknown outcomes, retries, idempotency, cancellation, and compensation.
7. **Design lifecycle:** if async, who monitors jobs, queues, dead-letters, and statuses?
8. **Define the contract:** schemas, versions, ordering, ownership, and compatibility.
9. **Test:** contract tests, failure paths, duplicates, late messages, and timeouts.
10. **Observe:** traces, correlation IDs, queue lag, latency, and completion rates.
11. **Evaluate post-deployment:** compare SLAs and failure rates against targets.
12. **Adjust:** switch sync to async or vice versa when evidence shows trade-offs have shifted.

Document the rationale behind choosing the interaction style. For example: "Notifications run asynchronously because email delivery does not decide order state; the API commits only that the event is durably persisted, consumers retry, and delivery status is monitored." A statement like that is far clearer than "use a queue to scale."

## 22. Review Checklist

Before accepting a communication contract, ask:

- [ ] Does the caller need an immediate result to make a business decision?
- [ ] Can pending states be represented without corrupting semantics?
- [ ] Are owner and write authority clear?
- [ ] Do response latency and completion latency have separate SLAs?
- [ ] Are consistency levels and freshness published?
- [ ] Do synchronous calls have timeouts, deadlines, and retry limits?
- [ ] Do async messages have schema versions, idempotency, and ordering policies?
- [ ] Are duplicates, late messages, poison messages, and dead-letters handled?
- [ ] Are outbox/inbox or durability mechanisms needed?
- [ ] Do workflows have states, owners, timeouts, and compensations?
- [ ] Do queues have backpressure, quotas, and backlog alerts?
- [ ] Do correlation IDs and traces stitch across all steps?
- [ ] Are authorization and sensitive data protected at both publishers and consumers?
- [ ] Do contract tests and failure-path tests cover the critical trade-offs?
- [ ] Are response time, completion time, availability, and operational costs all measured?

## Conclusion

Synchronous communication fits when callers need authoritative outcomes immediately to keep deciding; asynchronous communication fits when work can finish later, absorb bursts, or decouple consumer availability and lifecycles. Choices must be grounded in latency, consistency, failure propagation, transactions, backpressure, ordering, observability, and user experience. Synchronous calls create temporal coupling; asynchronous messaging shifts coupling toward message schemas, workflow state, and delivery semantics. Both require stable contracts, clear owners, thorough error handling, and testing. Pick interaction styles based on explainable, measurable business trade-offs, and monitor both response time and completion time to confirm the design truly meets requirements.

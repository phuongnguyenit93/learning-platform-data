# Choosing Synchronous or Asynchronous Integration Based on Business Requirements

In Domain-Driven Design (DDD), each **bounded context** owns its own model, rules, and language. When a use case needs information or actions from another context, the parties must choose an appropriate communication approach. Two common approaches are **synchronous integration**, in which the caller waits for a response, and **asynchronous integration**, in which the sender continues its work after the message is accepted and the result may arrive later.

Neither option is always better. Synchronous communication fits when a use case needs an immediate result to make the next decision, such as checking and reserving stock before confirming an order. Asynchronous communication fits when work can complete later, needs to absorb load spikes, fans out information to multiple consumers, or must coordinate a long-running process across multiple contexts. The decision should start from the business commitment regarding response timing, consistency level, resilience, and user experience.

This lesson explains both integration styles, their trade-offs, how to distinguish commands from events, how to ensure reliability using outbox/inbox, retries, and idempotency, as well as how to combine synchronous and asynchronous communication within a single DDD workflow.

## 1. What Are Synchronous and Asynchronous Integration?

### 1.1. Synchronous Integration

In synchronous integration, the caller sends a request and waits for a result from the provider before continuing the current processing step. Common protocols include HTTP request/response, REST, gRPC, or in-process calls through a public interface.

Example:

1. Sales Context sends a request to reserve 2 products to Inventory Context.
2. Inventory checks available stock and executes the reservation decision.
3. Inventory returns an `Accepted` or `Rejected` result.
4. Sales uses the result to proceed with or reject order confirmation.

The caller receives a response within the same interaction flow. This is convenient when the user or use case needs to know the result immediately. In return, the caller depends on the provider's response time and availability.

### 1.2. Asynchronous Integration

In asynchronous integration, the sender publishes or sends a message via a broker, queue, event stream, or other messaging mechanism. The sender does not need to wait for the entire work on the receiving side to complete. The result may be communicated through another message or event.

Example:

1. Sales emits `StockReservationRequested` or sends a `ReserveStock` command.
2. The broker accepts the message and acknowledges receipt according to its delivery guarantees.
3. Sales may return a `Pending` status to the user.
4. Inventory processes the message and emits `StockReserved` or `StockReservationRejected`.
5. Sales consumes the result and updates the order status.

An acknowledgment from the broker that it received the message does not mean the stock reservation business operation succeeded. It only confirms that the message was accepted according to the messaging system's guarantees. The business outcome appears after the consumer processes it.

### 1.3. "Synchronous" Does Not Mean "Strongly Consistent"

A synchronous HTTP call does not automatically create an atomic transaction across multiple bounded contexts. The provider may commit its data and then the caller hits a timeout before receiving the response. A successful response may also only reflect state at a point in time, without guaranteeing that read models in other contexts have been updated.

Similarly, asynchronous does not necessarily mean high latency. A consumer may process a message in a few milliseconds, yet the caller still does not wait for the result within the same request. The primary distinction lies in the waiting relationship and response contract, not merely actual execution speed.

## 2. Start from Business Requirements

Before choosing REST, gRPC, a queue, or an event broker, clarify what the use case needs to commit to.

Key questions:

- Does the user or caller need to know the final outcome immediately within the same interaction?
- Can the system return a `Pending` status and notify the result later?
- At what point does the decision require the most up-to-date data?
- Can a temporary state of unsynchronized data across contexts be tolerated?
- If the provider is unavailable, can the business proceed, wait, reject, or store the request for later processing?
- Can the side effect be safely retried?
- Does one message need to be processed by multiple consumers?
- Can the work be long-running or depend on humans or external systems?
- Are processing ordering, auditing, or historical replay required?

Do not choose asynchronous just because the system already uses a message broker, and do not choose synchronous just because an HTTP API is easy to implement. Define the business commitment first, then choose the communication style that satisfies it.

## 3. When Should You Choose Synchronous Integration?

Synchronous integration is generally suitable when the caller needs an immediate decision or data to complete the current business step.

### 3.1. Immediate Feedback Needed to Proceed

Examples:

- Checking authentication credentials before granting access.
- Calculating a quoted price immediately on the checkout screen.
- Checking remaining credit or quota before accepting a request.
- Reserving a seat or stock and needing to know the result before confirming the next step.
- Checking permissions or the status of a resource before allowing an operation.

Without a response, the caller cannot decide on the current step. A request/response API can clearly express both outcomes and business errors.

### 3.2. Small Results and Predictable Processing Time

Synchronous calls are usually easier to manage when:

- The operation completes quickly.
- The number of dependencies is small.
- Request payloads and responses are bounded in size.
- The provider has an SLA aligned with the caller's user experience.
- Timeouts can be set explicitly.

If a use case needs to call multiple slow services sequentially, total latency grows with each dependency's processing time. In that case, consider batching queries, caching, safe parallelization, or moving part of the workflow to asynchronous processing.

### 3.3. Early Rejection Based on Authoritative Rules

When a context owns the decision rules, a caller can invoke that context's API to get an answer. For example, Inventory owns stock quantities and reservation rules; Sales should not read inventory tables directly to decide whether stock can be reserved.

A synchronous call to Inventory allows Sales to receive a result from the authoritative owner. However, if the operation must protect an invariant, Inventory must check and record the decision within a transaction using concurrency control—not merely return an availability check and let Sales assume the stock is held.

## 4. Trade-offs of Synchronous Integration

### 4.1. Temporal and Availability Coupling

The caller can only complete the current step when the provider responds. If the provider is slow or unavailable, the caller may also become slow or fail.

A chain of synchronous calls can create a cascading effect:

```mermaid
flowchart LR
    U[User Request] --> A[Sales API]
    A --> B[Inventory API]
    B --> C[Pricing API]
    C --> D[Customer API]
```

If each dependency has its own latency or failure rate, the entire flow is affected by every dependency on the critical path. Calling multiple contexts sequentially also increases total response time.

### 4.2. Timeouts Create Unknown Outcomes

A timeout only indicates that the caller did not receive a response within the allotted time. It does not prove that the provider failed to perform the action.

For example, Inventory may have created and committed the reservation, but the response was lost. Sales times out and retries. If the command is not idempotent, the system could create two reservations.

Therefore, write operations need an operation identifier or idempotency mechanism. Callers must also distinguish between:

- An explicit business rejection.
- Provider unavailability before processing.
- A timeout with an unknown outcome.
- Data or contract errors that should not be retried.

### 4.3. Coupling Between Contexts

The caller depends on the endpoint, contract, timeout, availability, and error-handling behavior of the provider. Contract changes must be managed and communicated. If the caller knows too much about the provider's internal model, bounded context boundaries erode.

Communicate through deliberate APIs or a Published Language, and use an Anti-Corruption Layer (ACL) when the caller's model differs from the provider's language.

### 4.4. Safeguards

- **Timeout/deadline:** bound wait times for each individual call and for the overall request.
- **Circuit breaker:** temporarily stop calling a consistently failing dependency to avoid amplifying incidents.
- **Bulkhead:** isolate resources allocated per dependency so one provider cannot exhaust all threads or connections.
- **Controlled retry:** retry only transient errors and operations that can be safely re-executed; use backoff and a retry limit.
- **Fallback:** use only when an alternative outcome is acceptable to the business; never assume stale data is always safe.
- **Idempotency:** protect write commands against retries or timeouts with unknown outcomes.

Do not use retries to handle business rejections such as out-of-stock or insufficient quota. Retrying continuously while a provider is overloaded can worsen an incident.

## 5. When Should You Choose Asynchronous Integration?

Asynchronous integration fits when the caller does not need the final outcome within the same request or when work should be processed independently of the send time.

### 5.1. Long-Running or Multi-Step Work

Examples:

- Processing payments through an external provider.
- Reconciling transactions.
- Creating and tracking delivery batches.
- Issuing electronic invoices.
- Running approval workflows requiring human action.
- Computing reports or processing large datasets.

The caller can receive an operation ID and an `Accepted`/`Pending` status, then poll or receive a notification when the workflow completes.

### 5.2. Avoiding Caller Dependency on Consumer Uptime

A broker can store messages for consumers to process when ready, depending on durability configuration and retention policies. The producer does not need to hold a connection to the consumer open throughout processing.

This reduces temporal coupling, though it does not eliminate dependencies entirely: the producer still depends on the broker, the contract, and the consumer's eventual ability to process messages. If the broker fails or storage quotas are exceeded, the producer still has to handle that situation.

### 5.3. One Event with Multiple Consumers

When a business event is meaningful to multiple contexts, publishing an event lets each consumer react according to its own needs.

For example, after an order is confirmed:

- Inventory updates its allocation plan.
- Fulfillment prepares the order fulfillment workflow.
- Notification sends an email or alert.
- Analytics updates its reporting model.

Sales does not need to call each context one by one and wait for all of them to finish. It publishes the `OrderConfirmed` event; each consumer subscribes and processes it independently.

### 5.4. Load Leveling and Decoupling Producer/Consumer Throughput

A queue can act as a buffer when producers generate work faster than consumers can process it. Consumers can scale out workers or process in batches. However, backlogs must still be bounded and monitored; a broker does not make processing capacity infinite.

## 6. Trade-offs of Asynchronous Integration

### 6.1. Delayed Results and Eventual Consistency

After an event is emitted, other contexts may not update immediately. During that window, read models may display stale data or a `Pending` status.

The business must accept this delay and define an appropriate user experience: showing a processing indicator, allowing status checks, notifying upon completion, or permitting next actions within safe bounds.

### 6.2. Harder to Trace Than a Direct Call

A message may pass through a broker, multiple consumers, and multiple retries. Logs from a single HTTP request are not enough to understand the full workflow. Correlation IDs, causation IDs, message IDs, tracing, and operation state are required.

### 6.3. Consumers Must Tolerate Duplicates and Out-of-Order Delivery

Many brokers provide at-least-once delivery or may redeliver when a consumer fails to acknowledge. Consumers must be idempotent. Message ordering may only be guaranteed within a specific partition, queue, or key; do not assume global ordering unless the broker guarantees it.

### 6.4. Error and Backlog Management Required

Messages can fail repeatedly due to invalid schemas, outdated data, or consumer bugs. Bounded retries, a dead-letter queue (DLQ), controlled replay capabilities, and manual intervention procedures are needed.

### 6.5. Harder to Provide an Immediate Answer

If users need to know immediately whether an action was accepted or rejected, pure asynchronous processing can make the experience ambiguous. This can be addressed by returning `202 Accepted` with an operation ID and clear status, provided the business accepts that the final outcome arrives later.

## 7. Distinguishing Commands and Events in Integration

Commands and events often travel over the same message broker, yet they carry different meanings.

| Aspect | Command | Event |
|---|---|---|
| Meaning | Requests a party to perform an action | Announces something that has already happened |
| Naming | Imperative, e.g., `ReserveStock` | Past tense, e.g., `StockReserved` |
| Receiver | Typically has a single owner responsible for handling it | May have multiple interested consumers |
| Outcome | Can be accepted, rejected, or processed later | A recorded fact, not a request to be rejected |
| Contract | States the request, data, and preconditions | States the fact, timestamp, and semantics |

Example:

- `ReserveStock`: asks Inventory to reserve stock.
- `StockReserved`: Inventory announces that the reservation succeeded.
- `StockReservationRejected`: announces that the reservation request was rejected.

Do not emit `StockReserved` immediately upon receiving `ReserveStock`. Emit the event only after the reservation decision has been successfully recorded. If the command fails, the resulting event must accurately reflect the failure or rejection.

## 8. Combining Synchronous and Asynchronous Styles in One Use Case

A system does not need to pick only one style. A single use case can use synchronous calls for decisions needing immediate feedback and asynchronous messaging for downstream post-processing.

Checkout example:

1. Web Shop calls Sales to submit an order placement request.
2. Sales calls Inventory synchronously to create a time-limited reservation because it needs to know immediately whether stock reservation succeeds.
3. Sales records the order in the appropriate status and commits.
4. Sales emits `OrderSubmitted` via an outbox.
5. Payment Context processes the payment asynchronously.
6. Payment emits `PaymentRecorded` or `PaymentFailed`.
7. Sales receives the outcome and transitions the order to the next state.
8. Fulfillment and Notification react to the corresponding events.

Diagram:

```mermaid
sequenceDiagram
    participant Web as Web Shop
    participant Sales as Sales Context
    participant Inv as Inventory Context
    participant Pay as Payment Context
    participant Ful as Fulfillment Context

    Web->>Sales: SubmitOrder
    Sales->>Inv: ReserveStock (sync)
    Inv-->>Sales: ReservationAccepted / Rejected
    Sales-->>Web: OrderAccepted / Rejected
    Sales-->>Pay: OrderSubmitted (event)
    Pay->>Pay: Process payment asynchronously
    Pay-->>Sales: PaymentRecorded / PaymentFailed
    Sales-->>Ful: OrderReadyForFulfillment (event)
```

This is a conceptual example. The `OrderAccepted` status must be clearly defined: it may mean Sales accepted the order and successfully reserved stock, not necessarily that payment is complete. If payment is a prerequisite for accepting an order, the status name and state transitions must accurately reflect that commitment.

## 9. Example: Designing a Synchronous API for a Business Decision

Suppose Sales needs to ask Inventory to reserve stock and receive an immediate result.

Request:

```http
POST /inventory/reservations
Idempotency-Key: 1b2d4e...
Content-Type: application/json

{
  "orderReference": "ORD-7821",
  "locationId": "WH-HCM-01",
  "items": [
    { "sku": "SKU-RED-42", "quantity": 2, "unit": "piece" }
  ],
  "expiresAt": "2026-11-18T03:45:00Z"
}
```

Response when accepted:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "RES-1042",
  "status": "ACTIVE",
  "expiresAt": "2026-11-18T03:45:00Z"
}
```

Response when stock is insufficient can be a structured business error, such as `409 Conflict` or a domain error code mapped per the API contract. The provider must clearly define error codes and meanings rather than forcing callers to parse message strings.

### 9.1. The API Must Execute an Authoritative Action

Do not expose a `GET /availability` API and let Sales decide on its own that stock is reserved. Between reading availability and Sales writing the order, another order could reserve the remaining quantity. If the business requires a resource commitment, the API must perform the reservation atomically inside Inventory and return the result.

Query APIs remain useful for displaying estimated stock. However, distinguish between "currently displayed quantity" and "quantity reserved for an order."

## 10. Example: Asynchronous Integration for a Long-Running Process

Suppose Payment Context must call an external payment provider. Database transactions should not be held open while waiting on the provider.

A possible flow:

1. Sales emits an `InitiatePayment` command with a payment reference and idempotency key.
2. Payment Context receives the command, records a `Payment` in `PENDING` status along with an outbox record in a transaction.
3. A worker reads the outbox and calls the payment provider.
4. The provider responds synchronously or sends a callback later.
5. Payment Context updates the Payment Aggregate and emits `PaymentRecorded` or `PaymentFailed`.
6. Sales consumes the event and updates the order status.

The caller receives confirmation that the payment request was accepted, not confirmation that funds were captured. The API can return `202 Accepted` and an operation/payment ID for the client to track.

### 10.1. Process State Must Be Modeled

Example Payment states:

```text
CREATED -> PENDING -> AUTHORIZED -> CAPTURED
                   -> FAILED
                   -> UNKNOWN -> RECONCILING -> CAPTURED / FAILED
```

This is only an example; actual states depend on the payment model. The `UNKNOWN` state is useful when a timeout prevents the system from knowing whether the provider executed the side effect. The workflow must query or reconcile before deciding to retry a new charge.

## 11. Ensuring Messages Are Not Lost: Transactional Outbox

A common issue occurs when an application updates the database and publishes an event separately. If the database commit succeeds but publishing fails, other contexts never receive the event. If publishing succeeds but the database transaction rolls back, consumers receive an event for a change that never occurred.

The Transactional Outbox solves this gap by saving Aggregate changes and the outbox record within the same database transaction:

```mermaid
flowchart LR
    A[Application Use Case] --> B[Database Transaction]
    B --> C[Save Aggregate]
    B --> D[Save Outbox Record]
    D --> E[Outbox Publisher]
    E --> F[Message Broker]
    F --> G[Consumer]
```

A separate worker reads the outbox, publishes the message, and marks it as sent. If the worker stops after publishing but before marking it sent, the message may be sent again. Therefore, the outbox typically provides at-least-once delivery; consumers still need idempotency.

The outbox guarantees that database changes and the intent to emit an event are stored together. It does not turn the database and the broker into a single distributed transaction.

## 12. Safe Consumer Message Processing with Inbox and Idempotency

A consumer may receive the same message multiple times. An inbox or processed-message table with a unique constraint on consumer and message ID helps identify already-processed messages.

Typical sequence:

1. Start a transaction in the consumer.
2. Insert the message ID into the inbox.
3. If the message ID already exists, skip the business side effect and finish safely.
4. If it does not exist, invoke the Aggregate behavior and save changes.
5. Commit the inbox record and Aggregate changes together.
6. Acknowledge the message after the transaction commits.

If the inbox record is written first in a separate transaction and then the consumer crashes before updating the Aggregate, a redelivered message could be skipped even though the business side effect never happened. Thus, the inbox record and business changes should share the same transaction when using the same database.

An idempotency key on an incoming API and a message ID in an inbox protect two different boundaries. A client-supplied key does not automatically deduplicate every downstream event.

## 13. Retries, Backoff, and Dead-Letter Queues

Retries are necessary for transient failures such as broker disconnections, database failovers, or brief dependency outages. However, retries must be bounded and based on error type.

### 13.1. Retries with Backoff

Wait times can increase between attempts, typically with jitter so multiple workers do not retry simultaneously:

```text
attempt 1: retry after 1s + jitter
attempt 2: retry after 2s + jitter
attempt 3: retry after 4s + jitter
then: move to DLQ or mark for intervention
```

These numbers are illustrative; configure them according to SLA, message type, and dependency recovery characteristics.

### 13.2. Do Not Retry Business Errors Indefinitely

A stock reservation request rejected due to insufficient stock will not become valid merely by resending it immediately. Consumers must distinguish:

- Transient errors that can be retried.
- Business rejections, which are valid processing outcomes.
- Malformed messages or missing data requiring handling/quarantine.
- Repeated code bugs requiring a DLQ and alerting.

### 13.3. Dead-Letter Queue

A DLQ holds messages that could not be processed after the retry policy is exhausted. Operations teams need to know the failure reason, relevant payload/reference, attempt count, and how to replay safely. Replaying should not bypass idempotency checks or re-run an already-completed side effect.

## 14. Message Ordering and Partitioning

Some workflows require events to be processed in order—for example, `ReservationCreated` must be processed before `ReservationReleased` for the same reservation. A broker may guarantee ordering within a partition or queue, though not necessarily system-wide.

Determine:

- At what scope ordering must be guaranteed: aggregate, order, customer, or entire stream?
- Which Aggregate ID or business key should be the partition key?
- Can consumers process messages with different keys in parallel?
- Is there a version or sequence number to detect stale/late messages?
- If a message arrives out of order, does the consumer wait, ignore, or rebuild state?

Do not demand global ordering if the business only requires ordering per Aggregate. Broader ordering guarantees typically restrict scalability.

## 15. Eventual Consistency and User Experience

With asynchronous integration, one context may have committed changes while another context has not yet updated. This is a temporary state that must be reflected in the model and UI.

For example, after a user submits a payment request:

- The UI displays "Processing payment".
- The API returns an operation ID.
- The client polls a status endpoint or receives a push notification.
- When Payment Context emits `PaymentRecorded`, Sales updates the order.
- The UI displays "Paid" upon receiving the new status.

Do not display "Payment succeeded" as soon as the broker accepts the command. Status labels must reflect what has actually been confirmed. If users can take follow-up actions while pending, define which actions are allowed and how to handle cases where the final outcome fails.

### 15.1. Read-Your-Writes and Read Models

After a command succeeds, users generally expect to see their own changes. If read models update asynchronously, you may need to:

- Return a response containing the new state from the write model.
- Read directly from the authoritative source for a brief window.
- Return a version or operation ID and inform the client that the read model is updating.
- Use polling or push notifications once the projection has caught up.

Do not assume that publishing an event means all projections have finished updating.

## 16. Saga or Process Manager for Multi-Context Workflows

When a use case spans multiple bounded contexts, you cannot rely on a single database transaction. A Saga or Process Manager tracks workflow state, sends subsequent commands upon receiving events, and initiates compensating actions when needed.

Order placement example:

1. Sales creates an Order in `PENDING` status.
2. Sales asks Inventory to reserve stock.
3. Upon `StockReserved`, Sales asks Payment to process payment.
4. Upon `PaymentRecorded`, Sales confirms the order and asks Fulfillment to prepare delivery.
5. If Payment fails, Sales asks Inventory to release the reservation and transitions the order to an appropriate status.

Compensation is not rewinding time. If money has been captured or goods shipped, past events cannot be erased; a compensating business action such as a refund or return is required.

A Saga needs durable state storage, duplicate event handling, timeouts, retries, and manual intervention workflows. Do not place all orchestration inside a stateless consumer.

## 17. Combining Synchronous and Asynchronous Step by Step

A practical decision can use both styles:

| Step | Integration Style | Reason |
|---|---|---|
| Local input validation | Synchronous within context | Needs immediate feedback, no network hop |
| Stock reservation request | Synchronous or async with operation state | Depends on whether the user needs reservation result immediately or accepts waiting |
| Recording order and outbox | Local transaction | Saves state and event-emission intent atomically |
| Sending payment request | Asynchronous | May depend on external provider and slow callbacks |
| Email notification | Asynchronous | Does not need to block business confirmation |
| Querying order status | Synchronous query | User needs to view current status |
| Updating reports | Asynchronous event/projection | Can tolerate latency |

The decision point is not "does this context use sync or async for every API?" Choose per use case and per business step.

## 18. Comprehensive Comparison

| Criterion | Synchronous | Asynchronous |
|---|---|---|
| Response | Within the same interaction | After processing or via operation status |
| Temporal coupling | Caller depends on provider availability | Producer and consumer depend less on running at the exact same time |
| Consistency | Can obtain decisions directly from provider, but does not automatically create cross-context transactions | Typically accepts eventual consistency and intermediate states |
| Caller latency | Includes time waiting on the provider | Typically only waits for message/operation acceptance |
| Failure handling | Timeouts, circuit breakers, fallbacks, and unknown outcomes | Retries, DLQ, replay, backlog, and reconciliation |
| Duplicates | Needs idempotency for command retries | Needs idempotent consumer/inbox and potentially idempotency keys |
| Ordering | Call order follows the caller's flow | Must define partition/ordering guarantees |
| Fan-out | Caller typically must call multiple dependencies | One event can have multiple consumers |
| Observability | Request/response tracing | Correlation, message tracing, consumer lag, and operation state |
| Best suited for | Fast decisions needing immediate results | Long-running processes, post-processing, fan-out, load leveling |

## 19. Decision Tree for Choosing an Integration Style

```mermaid
flowchart TD
    A[Define use case and business commitment] --> B{Does caller need final result immediately?}
    B -->|Yes| C{Can provider respond quickly and reliably?}
    C -->|Yes| D[Prefer synchronous request/response]
    C -->|No| E{Does the business accept Pending?}
    E -->|Yes| F[Async command + operation status]
    E -->|No| G[Revisit workflow, SLA, or decision ownership]
    B -->|No| H{Long-running work, fan-out, or load absorption?}
    H -->|Yes| I[Async message/event]
    H -->|No| J[Choose simplest mechanism meeting the contract]
    D --> K[Design timeouts, idempotency, and error handling]
    F --> L[Design states, retries, outbox/inbox]
    I --> L
    J --> M[Verify consistency and failure semantics]
```

This decision tree is only a guide. If the business cannot accept pending states yet the provider cannot meet the SLA, the team needs to renegotiate the workflow or product commitments; that conflict cannot be solved simply by switching protocols.

## 20. Common Mistakes When Choosing

| Mistake | Consequence | Improvement |
|---|---|---|
| Choosing async assuming it always scales better | Adds eventual consistency and operational complexity unnecessarily | Start from response and consistency requirements |
| Choosing sync for every step | Dependency chains increase latency and amplify failures | Offload post-processing or long-running workflows to async |
| Treating broker ack as business success | Caller reports success before consumer has processed | Distinguish accepted, processed, and completed |
| Using GET availability to commit resources | Stock may change before the order is written | Use a reservation command in the context owning stock |
| Calling multiple contexts sequentially in one request | Increases latency and failure probability | Reduce dependencies or move non-immediate steps to async |
| Retrying all errors | Causes heavy load and duplicate side effects | Classify errors, use backoff and idempotency |
| Publishing events before committing | Consumers receive events for nonexistent changes | Use a transactional outbox |
| Assuming messages arrive only once | Duplicates cause repeated side effects | Use inbox/deduplication and idempotent consumers |
| Not defining message ordering | Incorrect state when events arrive late | Partition keys, versions, and out-of-order rules |
| No DLQ or replay procedure | Failed messages get stuck or lost | Design operations and manual intervention procedures |
| Holding transactions open during external calls | Long locks, connection exhaustion, and deadlocks | Commit intent/outbox then process outside the transaction |
| Exposing provider's domain model in caller | Creates tight coupling between bounded contexts | Clear contracts and ACL when needed |

## 21. Design Checklist for Integration Between Two Bounded Contexts

Before implementation, verify:

- [ ] The context owning the data and rules has been identified.
- [ ] Whether the use case requires immediate feedback or accepts pending states is clear.
- [ ] Required consistency levels and acceptable delays have been agreed upon.
- [ ] Commands and events are semantically distinguished.
- [ ] The Contract/Published Language has a clear schema and definitions.
- [ ] Timeouts, deadlines, and behavior when the provider is unavailable are documented.
- [ ] Write commands have appropriate idempotency or business uniqueness protection.
- [ ] Async consumers have retries, backoff, DLQ, and idempotency.
- [ ] Outbox/inbox patterns are used where atomic persistence of changes and messages is needed.
- [ ] Message ordering and partition keys align with invariants.
- [ ] Operation states and how final outcomes are communicated are clear.
- [ ] Sagas/process managers have durable state, timeouts, and compensation for multi-step workflows.
- [ ] Correlation IDs, tracing, backlog metrics, and alerts are in place.
- [ ] Contract tests and integration tests cover timeouts, duplicates, out-of-order delivery, and provider unavailability.
- [ ] Callers do not directly access another context's database or internal models.

## 22. Connection to Context Maps and DDD Patterns

A Context Map describes the relationships between bounded contexts and each side's influence. Synchronous or asynchronous integration is part of implementing those relationships, though it does not replace defining the relationship and ownership.

- With **Customer-Supplier**, the two sides can agree on API or event contracts; the supplier must understand downstream needs.
- With **Conformist**, the consumer accepts the upstream contract and builds an appropriate adapter.
- With an **Anti-Corruption Layer**, the caller translates the provider's data and semantics into its internal model.
- With an **Open Host Service**, the provider publishes an interface accessible to multiple consumers.
- With a **Published Language**, parties agree on message/API schemas and semantics.
- With **Separate Ways**, two contexts may avoid integrating if coordination cost exceeds value.

A synchronous call does not mean the caller is allowed to share the provider's entities or repositories. An asynchronous event also does not mean every consumer must share a single domain model. Each context continues to own its own model and exchanges information through deliberate contracts.

## 23. Conclusion

Synchronous integration fits when a use case needs an immediate result or decision, the operation has predictable processing time, and the caller accepts depending on the provider during the request. Asynchronous integration fits when work can complete later, requires fan-out, absorbs load, or coordinates a long-running workflow. Each choice brings distinct requirements for error handling, consistency, idempotency, observability, and operations.

In DDD, integration decisions must respect bounded context ownership. Providers protect their own models and invariants; consumers interact through published APIs, commands, or event contracts. Many use cases combine both styles: synchronous for immediate decisions, asynchronous for subsequent steps. A good design accurately reflects business commitments and recovers gracefully when the network, broker, or a context fails.

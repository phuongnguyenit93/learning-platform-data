# Evaluating Data Consistency and Cross-Service Transactions

## Learning Objectives

After this lesson, you will be able to:

- Distinguish consistency within a single database from consistency across multiple services.
- Identify strong consistency, eventual consistency, read-your-writes, monotonic reads, and causal consistency.
- Determine which service owns which data and invariants.
- Evaluate trade-offs among distributed transactions, Sagas, transactional outbox, and compensating actions.
- Design idempotent consumers, control conflicts with versioning, and handle retries safely.
- Test timeouts, duplicates, delayed messages, and partial workflow failures.

## 1. Why Is Cross-Service Consistency Harder Than Local Transactions?

In a service backed by a single relational database, a transaction can group multiple reads and writes into a single commit or rollback unit. The database takes responsibility for enforcing ACID guarantees within the scope of transactions it supports.

When a business workflow spans multiple services, each service typically owns its own data and transactions. For example, an order placement workflow may involve:

- Order Service creating the order.
- Inventory Service reserving or deducting stock.
- Payment Service requesting payment.
- Shipping Service creating a shipment request.

No local transaction automatically covers all of those databases. One service may commit successfully while the next service times out or rejects the request. Network connectivity may drop after an operation executes, leaving the caller unaware of the final outcome.

Consequently, cross-service consistency is a problem of **data ownership, when states become observable, multi-step coordination, and recovery when part of a workflow fails**.

A good design must answer:

1. Which business invariants must always hold?
2. Which service holds authority to decide and update each piece of data?
3. How long can consumers observe temporary states?
4. If a step fails after a prior step has committed, will the system continue, compensate, or require intervention?
5. How do you distinguish a new request from a retry of a prior request?

Do not pick technologies before clarifying these questions. The same workflow may need strong consistency for certain invariants while accepting eventual consistency for summary screens or notifications.

## 2. Distinguishing Atomicity, Consistency, Isolation, and Durability

The ACID properties are often mentioned together yet solve distinct problems.

### 2.1. Atomicity

Atomicity ensures a group of operations within the same transaction commits as one unit or rolls back per the storage engine's mechanism. It does not automatically extend across services with independent databases.

For example, a transaction inside Order Service can create an order and insert an outbox record together. That transaction cannot automatically roll back a payment already accepted by Payment Service.

### 2.2. Consistency

Consistency in ACID refers to a transaction moving data from one valid state to another valid state according to constraints enforced by the database and application.

At the business level, an invariant may involve multiple services. For example, "do not ship unless the order is paid or approved under credit policy." This invariant must be expressed as a coordination rule; you cannot assume each individual database transaction protects it.

### 2.3. Isolation

Isolation describes how concurrent transactions affect each other within a storage system. It does not guarantee that all services observe the same state at the same instant.

A screen might read a confirmed order while the inventory projection has not yet received the corresponding event. This can be a valid temporary state if the workflow is designed for eventual consistency and the UI clearly displays progress.

### 2.4. Durability

Durability ensures committed data is persisted reliably according to the system's guarantees. In distributed systems, durability in one service does not mean other services have processed the event or updated their projections.

An event written to an outbox may be durable in the producer's database yet not delivered by the broker. Replay mechanisms and backlog monitoring are required to complete information propagation.

## 3. Common Consistency Models

### 3.1. Strong Consistency

Strong consistency generally describes the ability to read the latest result according to a consistent ordering promised by the system, such as a read following a successful write seeing the newly written value within a defined scope.

This is a critical choice when a decision cannot rely on stale data. For instance, confirming the last remaining reservation must prevent two customers from simultaneously claiming an exclusive resource.

Achieving this guarantee may require a single write coordinator, transactions with suitable isolation, or compare-and-set mechanisms. The cost can be higher latency, reduced availability during network partitions, or lower throughput.

Never use the term "strong" without specifying the scope: a record, a partition, a database, an aggregate, or multiple services.

### 3.2. Eventual Consistency

Eventual consistency means replicas or projections can temporarily differ, yet if no new updates arrive and change propagation/application continues succeeding, they will converge to matching states.

For example, Order Service commits `OrderConfirmed`, then emits an event. Analytics Service consumes the event and updates summary tables a few seconds later. During that window, the analytics page may not show the new order yet.

Eventual consistency does not mean "the system fixes itself regardless of what happens." Convergence depends on messages not being permanently lost, consumers being able to process, retries or replays working, and conflicts being resolved under explicit rules.

Appropriate for:

- Dashboards and reports.
- Search indexes and read models.
- Asynchronous notifications.
- Projections serving queries.
- Data synchronization where brief lag is acceptable.

Unsuitable if consumers must make immediate decisions grounded in an invariant where a stale projection could violate correctness.

### 3.3. Read-Your-Writes

Read-your-writes guarantees that a user or session sees changes they just wrote, even when other replicas have not converged yet.

For example, after a user updates their shipping address, the order detail page should show the new address. If the page reads from an asynchronous projection, it may need to read from the write source briefly or carry the operation's version to wait until the projection catches up.

### 3.4. Monotonic Reads

Monotonic reads guarantee a client will not observe state revert to an older version after having seen a newer version. If a first read observes order version 8, a subsequent read should not return version 6 within the guaranteed context.

One implementation passes a version or consistency token with the client and routes reads to replicas/projections at least at that version.

### 3.5. Causal Consistency

Causal consistency preserves causal ordering between operations. If action B is caused by A, consumers should not observe B without context A within the system's guarantee scope.

For example, `PaymentCaptured` occurs after `OrderConfirmed`. A consumer displaying transaction history needs to understand that the payment belongs to a confirmed order. Aggregate versions, correlation IDs, causation IDs, or ordering keys can track this relationship.

### 3.6. Choosing Guarantees Per Use Case

| Need | Guarantee That May Be Needed | Example |
| --- | --- | --- |
| Do not oversell available stock | Atomic or concurrency control at the stock owner | Reserving the last unit in stock. |
| Show state just updated by the user | Read-your-writes | Seeing the new address right after editing it. |
| Reports tolerating a few seconds of lag | Eventual consistency | Total revenue on a dashboard. |
| History never reverts to an older version | Monotonic reads | Tracking order processing status. |
| Preserve order of causally related changes | Appropriate causal/ordering guarantee | Creating an order before recording its payment. |

Not the entire system has to use one model. Define guarantees per dataset and per action.

## 4. Define Data Ownership Before Coordinating

A service should be the authority for the data and rules it owns. Other services can hold copies for querying, but must treat them as projections or caches rather than independent write sources.

For example:

- Order Service owns order lifecycle states.
- Inventory Service owns available quantities and reservations.
- Payment Service owns transaction statuses with the payment provider.
- Shipping Service owns shipment statuses.

If multiple services write directly to the same table or independently decide the final state of a concept, ownership blurs. Schema or rule changes then ripple across many places.

### 4.1. Do Not Use a Shared Database as the Default Integration Contract

Letting multiple services read and write each other's tables directly looks simple, yet creates coupling to schemas, foreign keys, transactions, and internal update rules. One service can inadvertently bypass an invariant the owner enforces.

Prefer APIs or event contracts published by the owner. If consumers need efficient queries, the owner can expose a read API or a published projection with explicit commitments on freshness and schema.

### 4.2. Projections Are Not Sources of Truth

Consumers can build dedicated read models from events to optimize queries. Projections can be rebuilt from event logs or resynchronized from the owner source per policy.

When a projection is stale or damaged, consumers need to know how to evaluate data. Do not use a projection to decide an invariant-sensitive action if update lag is uncontrolled.

## 5. Local Transactions and Their Limits

Each service should generally protect internal invariants with local transactions. For instance, Order Service can:

1. Validate order confirmation conditions.
2. Transition order status from `PENDING` to `CONFIRMED`.
3. Write the `OrderConfirmed` event to the outbox.
4. Commit both the order change and the outbox record in the same transaction.

This guarantees the Order Service database never ends up with a confirmed order missing a durable outbox record for its event, or vice versa, within that transaction's scope.

However, a local transaction does not guarantee Inventory, Payment, and Shipping have completed. That requires a cross-service workflow with its own state and recovery policies.

## 6. Two-Phase Commit and Distributed Transactions

Two-phase commit (2PC) is a protocol coordinating transactions across multiple participants supporting prepare/commit mechanics.

### 6.1. Two Phases

1. **Prepare:** the coordinator asks participants to prepare to commit and hold necessary resources/locks. Each participant replies whether it can commit.
2. **Commit or abort:** if all participants are ready, the coordinator instructs commit; if any participant vetoes, the coordinator instructs abort.

2PC can provide atomicity across a set of resource managers supporting the protocol and participating in the transaction. It is not a general solution for wrapping arbitrary HTTP APIs or external providers into one transaction.

### 6.2. Trade-offs

- Participants may hold locks and resources while waiting on the coordinator.
- Coordinator or network failures can leave transactions blocked awaiting a decision.
- Latency and operational complexity rise as more participants join.
- Not every database, broker, or external service supports 2PC.
- Availability can suffer when a participant cannot participate.

2PC can fit controlled environments where participants support the protocol and atomic commits are genuinely required. For independent services, external APIs, or long-running workflows, Sagas generally fit better.

### 6.3. Do Not Confuse 2PC with Sagas

2PC attempts to decide commit/abort for one distributed transaction. A Saga consists of multiple independently committed local transactions linked by subsequent steps or compensating actions. A Saga does not provide a global atomic rollback.

## 7. Sagas: Coordinating Multiple Local Transactions

A Saga is a sequence of business steps. Each step executes a transaction in the service owning the data. If a step cannot proceed, the workflow executes compensating actions to bring the system to an acceptable business state.

Order placement workflow example:

1. Order Service creates an order in `PENDING` state.
2. Inventory Service reserves items.
3. Payment Service requests authorization or capture per policy.
4. Order Service transitions the order to `CONFIRMED`.
5. Shipping Service creates a shipment request.

If payment fails after inventory was reserved, the system can ask Inventory Service to release the reservation. If creating shipment fails after payment was captured, the workflow may need to cancel the shipment and issue a refund, depending on business policy.

### 7.1. Choreography

In choreography, each service reacts to events from the preceding service and emits the next event. No central coordinator drives every step.

Pros:

- Services remain independent and only need to know the event contracts they care about.
- Fits short flows with few branches and clear causal links.
- Reduces reliance on a single workflow coordinator.

Trade-offs:

- Business flow can be hard to see when logic is scattered across many subscribers.
- Event loops or cyclic dependencies can be hard to spot.
- Tracking progress and handling failures require strong correlation, state, and observability.
- Adding branches or reordering steps can impact multiple consumers.

### 7.2. Orchestration

In orchestration, an orchestrator coordinates steps by sending commands or invoking each service's capabilities and tracking outcomes.

Pros:

- Business flow and failure branches are readable in one place.
- Timeouts, retries, deadlines, and compensations can be managed centrally.
- Fits long workflows, many conditions, or cases needing clear progress state.

Trade-offs:

- The orchestrator can become a hub accumulating excessive business logic.
- Services depend on the workflow's command/event contracts.
- Resilience and scaling of the orchestrator itself must be designed.

### 7.3. Choosing a Coordination Style

| Criterion | Choreography | Orchestration |
| --- | --- | --- |
| Simple flows, few branches | Usually suitable | Can be an unnecessary extra layer. |
| Many branches and conditions | Harder to observe when scattered | Easier to express progress. |
| Long-running workflows | Requires strict correlation and state tracking | Often convenient for managing lifecycle. |
| Independence across services | Consumers react to events | Orchestrator needs to know participants' capabilities. |
| Debugging and progress auditing | Requires stitching traces/events | Can centralize workflow state. |

Neither option is universally better. Choose based on step count, branching, observability, audit requirements, and business ownership.

## 8. Compensation Is Not Rollback

A compensating action is a new business action aimed at reducing or reversing the impact of a previously committed step. It does not erase history and does not guarantee returning every system to the exact initial byte state.

Examples:

- Releasing an inventory reservation after a subsequent step fails.
- Issuing a refund request after a payment was captured.
- Canceling a shipment if the carrier permits.
- Emitting an event notifying that the order was canceled.

A refund is not like rolling back a payment capture: it can take time, incur fees, be rejected, or require manual handling. A sent email cannot be "un-sent" like rolling back a database row. Therefore, compensations must be designed around real capabilities and business policies.

### 8.1. Define Compensations Before Implementation

For each committed step, establish:

- Does a compensating action exist?
- How many times can it execute without causing duplicate side effects?
- Are there time limits or conditions under which compensation becomes invalid?
- If compensation fails, will the workflow retry, enter a manual-intervention state, or use an alternative action?
- Which intermediate states must users see?

### 8.2. Not Every Step Is Fully Compensable

Some side effects such as sending emails, SMS messages, or partner notifications cannot be recalled. You can send a correction notice or follow-up event, but that is a new action.

A Saga should classify steps:

- Automatically compensable.
- Partially compensable.
- Non-compensable, requiring a follow-up policy.

## 9. Transactional Outbox: Keeping Changes and Events Consistent Within a Service

A common bug is committing a database update while failing to publish the event, or publishing the event and then rolling back the database transaction.

Transactional outbox closes this gap by writing business changes and a message record to publish within the same local transaction.

~~~mermaid
flowchart TD
    A[Business command] --> B[Local database transaction]
    B --> C[Update business state]
    B --> D[Insert outbox record]
    C --> E[Commit]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Message broker]
    G --> H[Consumer]
~~~

A background publisher reads the outbox and dispatches messages. After sending, it marks the record processed or updates a checkpoint per design.

### 9.1. What Does Outbox Solve?

- Business state and the intent to emit an event commit together.
- If the process stops after commit but before publish, the record remains for redelivery.
- Publishing can be retried without losing track of events that must go out.
- Producers do not need to keep database transactions open across network calls to the broker.

### 9.2. Outbox Does Not Automatically Guarantee Exactly-Once Delivery

A publisher may dispatch a message successfully yet stop before marking the outbox record as sent. Upon restart, it can resend the same message.

Therefore, outbox generally enables at-least-once delivery. Consumers must still handle duplicates via event IDs or idempotency keys. Do not rely on a generic "exactly once" claim without verifying the actual scope and guarantees of the broker, producer, and consumer.

## 10. Inbox and Consumer-Side Idempotency

Consumers receiving messages may encounter retries, redeliveries, or the same event emitted multiple times. An idempotent operation for a given business key produces the same observable result when executed repeatedly.

### 10.1. Inbox Pattern

An inbox records identifiers of processed messages in the same transaction as the consumer's business changes. Upon receiving the same event ID again, the consumer sees the message has already been applied and skips repeating side effects.

~~~sql
BEGIN;

INSERT INTO processed_messages (consumer_name, event_id)
VALUES (:consumer_name, :event_id)
ON CONFLICT DO NOTHING;

-- Only apply changes if the INSERT just created a record.
-- Update projections or business state within the same transaction.

COMMIT;
~~~

The SQL snippet is illustrative; exact syntax and row-count checking depend on the database. What matters is that recording completion and applying business changes share appropriate transaction boundaries.

### 10.2. Idempotency Keys for Commands

For a command such as `CapturePayment`, a client or orchestrator can send a stable idempotency key for the same business intent. Payment Service stores the outcome by key so retries never trigger an extra capture.

Idempotency keys must be bound to valid scope and payloads. If the same key is reused with different contents, the service should reject or handle it per explicit contract.

### 10.3. Idempotency Is Not "Ignore Every Identical Request"

Two requests with identical content may represent two distinct valid intents. Do not deduplicate solely because two payloads look alike. Use a stable identifier representing a single business intent, such as a command ID or event ID.

## 11. Conflict Control with Versioning and Optimistic Concurrency

Multiple updates to the same logical resource can cause lost updates or processing based on stale data. When data belongs to an owner, the owner must protect mutations with transactions, versions, or compare-and-set.

For example, an inventory item has `availableQuantity` and `version`. When reserving stock, the service only updates if the version matches the value read and sufficient stock remains:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity,
    version = version + 1
WHERE sku = :sku
  AND version = :expected_version
  AND available_quantity >= :quantity;
~~~

If zero rows are updated, data changed or quantity is insufficient. The service can re-read and re-evaluate, or return a conflict result per contract.

Optimistic concurrency fits when conflicts are relatively rare and holding long locks is undesirable. If conflicts happen frequently, partitioning, per-key queues, owner-side locking, or alternative designs may be needed.

Do not let multiple services directly update the inventory row. Inventory Service must be the authority deciding whether a reservation succeeds or fails.

## 12. Handling Timeouts and Uncertain Outcomes

A timeout is not synonymous with operation failure. The caller may time out after the provider already committed while the response was in flight.

For example, Payment Service sends a capture request to a payment gateway. The gateway captures funds yet the response is lost. If Payment Service immediately sends a new capture with a different idempotency key, the customer can be charged twice.

A safe workflow needs:

1. Send commands with a stable idempotency key.
2. On timeout, mark the outcome as `UNKNOWN` or `PENDING_RECONCILIATION`, never concluding failure.
3. Query status by key or provider reference.
4. Retry with the same key if the provider contract permits.
5. Reconcile uncertain transactions and emit events once outcomes are determined.

Similarly, consumers processing events can time out. Know whether side effects committed before retrying. Inboxes, idempotency keys, and durable processing states resolve uncertainty.

## 13. Designing States for Cross-Service Workflows

A long-running workflow should not have only "succeeded" and "failed" states. Intermediate states are needed to represent what completed and which step is pending.

For example:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> INVENTORY_RESERVED
    INVENTORY_RESERVED --> PAYMENT_PENDING
    PAYMENT_PENDING --> PAYMENT_CONFIRMED
    PAYMENT_PENDING --> COMPENSATING
    PAYMENT_CONFIRMED --> CONFIRMED
    COMPENSATING --> CANCELLED
    COMPENSATING --> MANUAL_REVIEW
    CONFIRMED --> [*]
    CANCELLED --> [*]
    MANUAL_REVIEW --> [*]
~~~

State names should reflect confirmed facts. For instance, `PAYMENT_PENDING` does not mean funds were collected; `PAYMENT_UNKNOWN` may be necessary when it is unknown whether the provider executed the operation.

Persisting workflow state durably enables:

- Resuming after process restarts.
- Avoiding re-running completed steps without idempotency.
- Tracking deadlines and timeouts.
- Knowing which compensations already ran.
- Supporting operations and manual intervention.

Never keep workflow state solely in the orchestrator's memory if workflows can span deployments or process crashes.

## 14. Choosing Coordination Mechanisms by Required Consistency

| Scenario | Suitable Approach | What to Control |
| --- | --- | --- |
| Multiple changes inside one database | Local ACID transaction | Isolation, constraints, and transaction duration. |
| Multiple 2PC-capable resource managers needing atomic commit | Distributed transaction/2PC | Blocking, coordinator failures, and participant support. |
| Business workflow across services with compensating steps | Saga | State machines, compensations, timeouts, and retries. |
| Database commit and event publish must stay consistent | Transactional outbox | Publisher retries and duplicate delivery. |
| Consumer must avoid applying duplicate events | Inbox/idempotency | Recording marker and business changes in one transaction. |
| Concurrent updates competing on one record | Versioning/optimistic concurrency or owner locking | Conflict handling, retries, and invariants. |
| Dashboards tolerating lag | Eventual consistency/read models | Freshness, lag monitoring, and replay. |

Approaches can be combined. For example, each Saga step uses local transactions and outbox; consumers use an inbox; an inventory owner uses optimistic concurrency to protect quantities.

## 15. Practical Scenario: Ordering, Reserving Inventory, and Payment

Suppose customers order a product with one unit left in stock. Two requests arrive nearly simultaneously, and payment runs through an external provider.

### 15.1. Define Invariants

- Never confirm two orders holding the same last unit of stock.
- Never record a successful payment without a confirmed result from Payment Service/provider.
- A retry must never create duplicate reservations or captures.
- If the workflow cannot finish, order state must clearly reflect what occurred and what compensation remains needed.

### 15.2. Assign Ownership

- Inventory Service decides whether reservations succeed.
- Payment Service decides payment status and manages idempotency with the provider.
- Order Service owns the overall state of the order workflow.
- Shipping Service creates a shipment only upon receiving a valid contracted request.

### 15.3. A Processing Flow Using a Saga

1. Order Service creates a `PENDING` order and persists command/workflow state.
2. The Saga asks Inventory Service to reserve using `orderId` and an idempotency key.
3. If the reservation is rejected, the order transitions to rejected or out-of-stock.
4. If the reservation succeeds, the Saga asks Payment Service to authorize/capture per policy.
5. If payment succeeds, Order Service transitions the order to `CONFIRMED` and emits events via outbox.
6. If payment definitely fails, the Saga asks Inventory Service to release the reservation.
7. If payment times out with an unclear outcome, the Saga stays in awaiting reconciliation, without rushing to release or re-capture with a new key.
8. Once the outcome is determined, the workflow continues or compensates per policy.

### 15.4. Considering Temporary States

While the workflow runs, users may see "Confirming order" or "Processing payment." These are meaningful intermediate states. Do not display "Paid" merely because the command was dispatched.

Analytics dashboards may update a few seconds later. That is acceptable provided the UI or reports are not used to decide stock allocation or payment collection.

### 15.5. Handling Partial Failures

If payment was captured yet creating shipment fails, capture cannot be rolled back via a database transaction. The Saga requires a policy: retry shipment creation, move to manual handling, or request a refund. The policy must account for refunds taking time or potentially failing.

This scenario illustrates why cross-service consistency must be designed around invariants and compensating actions, not merely by wrapping HTTP calls in a transaction.

## 16. Observing and Operating Distributed Consistency

A design may work under normal conditions yet be hard to recover without operational telemetry.

Monitor:

- **Workflow age:** how long a workflow has stayed in pending state.
- **Event lag:** gap between emission time and consumer processing time.
- **Outbox backlog:** count or age of unpublished messages.
- **Retry rate:** share of commands/messages retried.
- **Duplicate rate:** how often consumers receive already-processed events.
- **Compensation rate:** frequency of compensation per step.
- **Unknown outcome count:** count of operations with uncertain results.
- **Projection freshness:** timestamp of the read model's latest update.
- **Manual intervention queue:** workflows awaiting operator handling.

Use correlation IDs and causation IDs to link logs, traces, commands, and events of the same workflow. Avoid putting secrets or unnecessary PII into logs and traces.

Set deadlines and alerts for stuck workflows. Infinite retries can amplify load and mask permanent failures. Use backoff, retry caps, dead-letter queues, or awaiting-intervention states per policy.

## 17. Testing Cross-Service Consistency and Transactions

Per-service unit tests are necessary yet insufficient for verifying multi-step workflows.

### 17.1. Testing Invariants at the Owner

Send multiple concurrent requests to reserve the same resource. Verify only valid quantities are reserved and remaining requests receive explicit rejections.

### 17.2. Testing Duplicates and Idempotency

Resend the same command or event ID multiple times. Verify no unintended extra payment captures, reservations, or shipments occur.

### 17.3. Testing Mid-Step Failures

Simulate Inventory succeeding while Payment fails; Payment timing out after the provider processed it; publisher crashing after broker acknowledgment; consumer crashing after commit before acknowledgment. Verify the workflow resumes or reconciles without duplicating side effects.

### 17.4. Testing Compensations

Verify each compensation:

- Is triggered properly when failure conditions happen.
- Is idempotent under retries.
- Does not corrupt state that has already progressed further in the workflow.
- Transitions to a clear error state if unable to complete.

### 17.5. Testing Eventual Consistency

Measure time from producer commit until consumer projections update. Verify the system can replay or rebuild projections after consumer downtime. Confirm UIs and APIs do not claim higher freshness than actual guarantees.

### 17.6. Testing Cross-Service Contracts

Verify commands, events, and APIs share matching semantics for states, versions, errors, retries, and idempotency. A syntactically valid schema can still fail semantically.

## 18. Common Mistakes

**Assuming local transactions protect the entire workflow.** Transactions cover only resources enrolled in that transaction. Other services require separate coordination mechanisms.

**Using 2PC for arbitrary HTTP calls.** Standard APIs do not participate in prepare/commit protocols. 2PC has strict support requirements and operational trade-offs.

**Treating Sagas as global rollbacks.** Compensations are new business actions that may fail or may not fully reverse side effects.

**Failing to persist workflow state durably.** Process restarts can lose progress and cause completed steps to re-execute.

**Retrying commands with new idempotency keys.** An operation with an uncertain outcome can execute twice. Retries for the same intent must reuse the same key.

**Treating timeouts as guaranteed failures.** Providers may have committed. Use unknown states and reconciliation.

**Letting multiple services write the same data.** Ambiguous ownership makes invariants and schema evolution hard to protect. Keep write decisions with one owner.

**Using stale projections for decisions needing strong consistency.** Query read models do not substitute for authoritative write sources.

**Believing outbox creates exactly-once delivery.** Publishers can deliver duplicates. Consumers still need an inbox or idempotency.

**Having no policy for failed compensations.** Workflows can remain stuck indefinitely. Require bounded retries, manual-review states, and intervention mechanisms.

## 19. Review Checklist

- Are cross-service business invariants written down clearly?
- Does each dataset have one owner holding decision and update authority?
- Have you identified where strong consistency is required and where eventual consistency is acceptable?
- Do consumers require read-your-writes, monotonic reads, or causal ordering?
- Do local transactions cover the necessary business data and outbox records?
- Is 2PC genuinely supported by participants and suited to requirements?
- Does the Saga have durable state machines and clear orchestration/choreography policies?
- Does every step have appropriate timeouts, retries, idempotency, and compensations?
- Can compensations fail or be only partially reversible?
- Are timeouts distinguished from confirmed failures?
- Do outbox and inbox handle duplicates and crash windows?
- Do versioning or concurrency controls protect concurrent updates?
- Do projections publish freshness and support replay/rebuild?
- Do logs, traces, and metrics suffice to track workflows without exposing sensitive data?
- Do integration tests cover mid-step failures, duplicates, delayed messages, and restarts?

Cross-service consistency must be designed from invariants and data ownership. Local transactions guard individual steps; Sagas coordinate committed steps; outbox/inbox and idempotency support repeatable message delivery and processing; versioning and concurrency controls protect data at the owner. When accepting eventual consistency, systems must publish intermediate states, monitor lag, and provide clear recovery paths. When strong atomicity is genuinely needed, verify that participants actually support distributed transactions and clearly understand their operational costs.

# Strong Consistency and Eventual Consistency by Business Requirement

In Domain-Driven Design (DDD), each bounded context owns its model, data, and business rules. A large workflow may span multiple contexts, such as Sales, Inventory, Payment, and Shipping. When one context changes state, other contexts may need to know in order to continue their work. The key question is: **must those changes be mutually accurate immediately, or can the system accept intermediate states and converge later?**

This is a consistency decision, and it must stem from business consequences. An account balance, the redemption of a single-use discount code, or reserving the last unit of stock may require decisions based on authoritative state at the time of writing. Conversely, search indexes, dashboards, notifications, and aggregated shipping statuses can usually be updated with latency within acceptable limits.

**Strong consistency** is commonly used in application design to indicate that an operation is only considered complete when the authoritative state has been updated and related reads see the result according to the chosen guarantee. **Eventual consistency** allows replicas or other contexts to temporarily lag behind a change, but if no new updates occur and messages are processed successfully, they will converge to an appropriate state.

Both choices carry costs. Strong consistency may require transactions, locks, or synchronous coordination, increasing latency and availability dependencies. Eventual consistency helps contexts remain independent and more fault-tolerant, but requires pending states, retries, idempotency, compensating actions, operational observability, and ways to explain lagging data to users.

## After This Lesson

You will be able to:

- Distinguish strong consistency from eventual consistency in a business context.
- Avoid confusing consistency with atomicity, isolation, durability, or all replicas always being identical.
- Identify which invariants must be protected immediately and which data can be updated with latency.
- Choose consistency boundaries aligned with aggregates and bounded contexts.
- Design local transactions, reservations, Domain Events, Integration Events, and Sagas.
- Handle intermediate states, timeouts, retries, duplicate messages, and compensating actions.
- Ensure read models are not misused as sources of decision when data has not yet updated.
- Set latency targets, reconciliation, and monitoring for cross-context workflows.

## 1. Consistency Is a Business Requirement Before a Technical Choice

Consider the order placement workflow. Sales receives the purchase request, Inventory reserves stock, Payment authorizes the charge, and Shipping prepares delivery. Once the order is confirmed, each context may update its data at different times.

Several questions must be answered before choosing an architecture:

- If two customers attempt to buy the last unit of an item simultaneously, are both allowed to succeed?
- If payment has been authorized but Inventory has not yet confirmed stock reservation, what status should the user see?
- If the order is confirmed but the dashboard does not update for a few seconds, does that cause harm?
- If the confirmation email is delayed, does the business logic break?
- If a step fails after a preceding step succeeded, what business action can compensate for it?
- Is it acceptable to wait for the data-owning system to respond, or must a decision be made immediately?

You should not choose consistency solely because a technology supports transactions or a message broker. You need to identify what must always be true, who has authority to decide, and the consequences if data has not yet converged.

### Some Examples

| Scenario | Common Requirement | Reason |
| --- | --- | --- |
| Debiting and crediting in a ledger | Strong within the financial transaction boundary | Cannot create half a transaction or violate total balance invariants. |
| Reserving the last unit of inventory | Strong in the Inventory context | Two competing requests must not consume the same unit of stock. |
| Redeeming a single-use coupon | Strong where redemption is owned | Prevent applying the same benefit multiple times. |
| Revenue dashboard | Eventual is usually acceptable | Short delay does not alter the source transaction. |
| Product search index | Eventual is usually acceptable | Index can be updated after the source data. |
| Order confirmation email | Asynchronous is usually appropriate | Sending email should not hold the order placement transaction open. |
| Aggregated shipping status | Eventual is usually appropriate | Carrier events may arrive late or across multiple steps. |

These are common guidelines, not absolute rules. For example, a ticketing system may require strong consistency for remaining seats; a retail system may allow overselling by policy and resolve it afterward. Domain experts must confirm that policy.

## 2. Understanding Strong Consistency Properly

In business applications, strong consistency generally means that critical decisions are made against authoritative state and results are committed within a defined atomic boundary. After an operation reports success, reads through the same consistent source must observe the result according to the system's guarantees.

In distributed systems theory, a stronger guarantee is **linearizability**: each read/write operation can be viewed as occurring at a single point in time between its start and completion, while respecting the real-time order of completed operations. Not every database transaction or every read from a replica automatically provides linearizability.

Therefore, when saying "strong consistency," the team must specify what is being required:

- Must a transaction commit all changes or roll back all of them?
- Must competing operations be serialized to protect an invariant?
- After a successful write, reads from which endpoints must see the new data?
- Is reading from a lagging replica or cache permitted?
- Is global ordering required, or only within a single aggregate/account/order?

### Atomicity Is Not Synonymous with All Consistency Guarantees

ACID stands for Atomicity, Consistency, Isolation, and Durability. Atomicity ensures a transaction is applied in full or not at all. Isolation determines how concurrent transactions interact. Database consistency in ACID states that a transaction must move data from one valid state to another according to defined constraints.

An atomic transaction can still yield an incorrect business result if the application reads stale data, uses insufficient isolation, or omits necessary constraints. Database consistency must also be distinguished from multiple bounded contexts or read replicas updating simultaneously.

### Inventory Reservation Example

Suppose `InventoryItem` has 5 available units. Two requests arrive simultaneously asking to reserve 4 units each. If both read the quantity 5 and update by overwriting, both may believe the operation succeeded and create a total reserved quantity of 8.

The aggregate must protect the invariants:

\[
available = onHand - reserved
\]

and:

\[
reserved + requested \leq onHand
\]

However, checking in Java alone is insufficient if two transactions run concurrently. Persistence mechanisms are needed, such as optimistic locking, pessimistic locking, conditional atomic updates, or a reservation record with an appropriate unique constraint.

Domain behavior example:

```java
public final class InventoryItem {
    private final ProductId productId;
    private int onHand;
    private int reserved;

    public Reservation reserve(Quantity requested, ReservationId reservationId) {
        if (requested.isZeroOrNegative()) {
            throw new InvalidReservationQuantityException(requested);
        }
        if (reserved + requested.value() > onHand) {
            throw new InsufficientStockException(productId, requested);
        }

        reserved += requested.value();
        return new Reservation(reservationId, productId, requested);
    }
}
```

This is a simplified example assuming `Quantity` uses integer units appropriate for the product. In a real system, the `reserve` operation must be persisted using a transaction with concurrency control; `ReservationId` must also be handled idempotently so a retried command does not reserve stock a second time.

## 3. Understanding Eventual Consistency Properly

Eventual consistency allows components with replicas or separate read models to update at different times. After a change is committed at the authoritative source, synchronization events or data propagate to consumers. If processing continues to be retried and no permanent errors remain, related models will converge.

Example:

1. Sales saves the order in status `PENDING_ALLOCATION`.
2. Sales publishes `OrderPlaced` via an outbox.
3. Inventory receives the corresponding event or command and reserves stock.
4. Inventory publishes `StockReserved`.
5. The process manager continues by requesting Payment to authorize.
6. When payment succeeds, the order transitions to the next status.

During the interval between steps, contexts may display different states. This is not necessarily a bug if intermediate states are modeled and accepted by the business.

### Eventual Consistency Does Not Mean "Just Wait and It Will Be Right"

The system needs mechanisms to converge:

- Events are durably recorded following the source transaction.
- Publishers can retry when the broker fails.
- Consumers process idempotently so duplicate messages do not cause duplicate effects.
- Non-retryable errors are routed to a dead-letter queue or handling workflow.
- Timeouts and compensating actions exist for incomplete steps.
- Reconciliation detects and repairs remaining discrepancies.
- Monitoring indicates whether projections or consumers are lagging or stuck.

If messages are permanently lost, consumers fail continuously, or no one handles dead-letter messages, the system may never converge. "Eventually" is a conditional target that must be backed by operations.

### Eventual Consistency Does Not Specify a Fixed Duration

A projection may lag by a few milliseconds under normal conditions but lag by several minutes under heavy load or broker outages. Therefore, business and engineering teams should define freshness targets or SLOs—for example, 95% of updates within a few seconds and 99.9% within one minute—along with escalation procedures when thresholds are breached.

Specific numbers must be based on business needs and system capacity; there is no single universal deadline for every bounded context.

## 4. Consistency Boundary: Aggregate and Bounded Context

An aggregate defines a consistency boundary within the domain model. The aggregate root protects the invariants of the objects inside it. A transaction typically updates one aggregate to keep boundaries small; occasionally, multiple aggregates may be updated in the same local transaction if required by the business and the scope is controlled.

A bounded context defines model boundaries and data ownership. When two contexts have independent databases or services, each context typically commits changes in its own transaction. A workflow spanning multiple contexts therefore does not automatically have a single ACID transaction encompassing all of them.

### Place Invariants at the Authoritative Owner

If the invariant is "do not reserve more than available stock," the Inventory context must be the authority that checks and records reservations. Sales may hold a read model of available quantities for display, but should not decide to reserve stock based on that copy.

If the invariant is "a coupon can only be redeemed once," the context owning coupons/redemptions must atomically check and record the redemption. Another context cannot protect this invariant merely by reading a coupon projection.

### When an Invariant Appears to Span Multiple Contexts

If the business requires two contexts to always change atomically, re-examine the model:

- Do the two pieces of data truly belong to two different bounded contexts?
- Can ownership of the invariant be moved to a single authoritative context?
- Can a single aggregate or a single transactional resource be used for the part that must be immediately consistent?
- Can reservations or pending states be used to split the workflow into steps?
- If a distributed transaction is needed, is the business benefit large enough to accept the coupling and availability impact?

You should not split data across multiple contexts and expect a simple transaction to protect every invariant across them. Conversely, you should not merge everything into one context just to avoid coordination if the models and ownership are genuinely distinct.

## 5. Choosing Consistency Based on Business Consequences

A practical decision can use the following matrix:

| Question | If the Answer Is "Yes" | Design Direction to Consider |
| --- | --- | --- |
| Can two concurrent requests cause unacceptable loss? | Yes | Decide at the authoritative source with strong transaction/concurrency control. |
| Is there an invariant that must always hold after every operation reported as successful? | Yes | Place the invariant inside the appropriate aggregate/transaction boundary. |
| Is the data only for display or analytics? | Yes | Projections and eventual consistency are usually appropriate. |
| Can a step wait for another system to respond? | Yes | Model pending states and asynchronous workflows. |
| Is there a meaningful business compensating action? | Yes | A Saga/process manager may be appropriate. |
| Is compensation impossible if a later step fails? | Yes | Stronger confirmation is needed before the irreversible step occurs. |
| Does the user need to see the result immediately after the operation? | Yes | Return the result from the write side or support read-your-writes. |

### Evaluating the Cost of Incorrect State

Ask about the consequences if data lags or two decisions both succeed:

- Is money, inventory, entitlement, or legal data lost?
- Can it be corrected by an auditable business action?
- Can the user continue acting based on stale state?
- Can discrepancies be detected automatically?
- Must new operations be blocked until the preceding step completes?

If the consequences are severe and cannot be compensated, strong consistency is needed at the decision point. If temporary discrepancies are acceptable, observable, and repairable, eventual consistency can significantly reduce coupling.

## 6. Example: Ordering, Inventory Reservation, and Payment

Suppose the order workflow involves three bounded contexts:

| Context | Owned Data | Authoritative Decision |
| --- | --- | --- |
| Sales | Orders, order lines, order status | Can the order be confirmed/cancelled according to the order lifecycle? |
| Inventory | Physical quantities, reservations | Can the requested quantity be reserved? |
| Payment | Authorization, capture, refund | Can the transaction be authorized/captured/refunded? |

### Parts Requiring Strong Consistency

In Inventory, the reservation operation must check current quantities and record the reservation atomically. In Payment, a payment operation requires idempotency and authoritative transaction state so it does not capture twice.

### Parts That Can Be Eventual

Sales may not immediately know the reservation or payment result. The order is created in `PENDING_FULFILLMENT` or `AWAITING_PAYMENT`. Dashboards, emails, and search indexes can update later.

### Happy Path Flow

```mermaid
sequenceDiagram
    participant Sales as Sales
    participant Stock as Inventory
    participant Pay as Payment
    Sales->>Sales: Save Order = PENDING_ALLOCATION
    Sales-->>Stock: ReserveStock (via event/command)
    Stock->>Stock: Atomically check and reserve stock
    Stock-->>Sales: StockReserved
    Sales-->>Pay: AuthorizePayment
    Pay->>Pay: Authorize with idempotency key
    Pay-->>Sales: PaymentAuthorized
    Sales->>Sales: Order = CONFIRMED
```

Each context commits within its own local transaction. Coordination between them is eventual; every critical decision is still enforced strongly within the context that owns the data.

### Failure Flow and Compensating Actions

If Inventory rejects the reservation, Sales can reject the order or ask the customer to choose another option. If stock was reserved but payment is declined, the workflow can send `ReleaseStock` to release the reservation and transition the order to `PAYMENT_REJECTED`.

If payment times out, do not assume by default that the transaction failed. The provider may have authorized it while the response was lost. The process manager must query status by payment reference or retry with the same idempotency key before deciding to release stock.

### Intermediate States Must Be Modeled

An order may pass through:

```text
PENDING_ALLOCATION
    -> AWAITING_PAYMENT
        -> CONFIRMED
        -> PAYMENT_REJECTED
    -> STOCK_REJECTED
    -> REQUIRES_REVIEW
```

State names and transitions must reflect what actually happened. Do not mark an order `CONFIRMED` immediately upon receiving the request if stock has not yet been reserved or payment has not met policy conditions.

## 7. Local Transactions and Distributed Transactions

### Local Transactions

A local transaction protects changes residing within a single transactional resource or a transaction boundary controlled by the system. For example, updating the `InventoryItem` aggregate and creating a `StockReservation` within the same database transaction.

Advantages:

- Clear atomicity and rollback within the transaction scope.
- Can leverage database constraints and concurrency control.
- Easier to test and recover than a transaction spanning multiple systems.

Limitations:

- Does not automatically ensure changes in other contexts commit together.
- Transactions should not be held open while waiting on networks or users.
- Isolation level and locking must still be chosen according to invariants.

### Distributed Transactions / Two-Phase Commit

Some infrastructure supports distributed transactions such as XA/two-phase commit to coordinate multiple resources. This approach can provide atomic commit across supporting participants and coordinators, but couples systems to a shared protocol, increases resource lock duration, and can reduce availability when a participant or coordinator fails.

This is not the default choice for every cross-context workflow. Consider it only when the business truly requires atomic commit across multiple resources, participants support the protocol, and operational costs are acceptable. For long-running workflows or external partners, a Saga is usually more practical.

### Do Not Call a Saga a Distributed Rollback

A Saga splits a workflow into multiple local transactions. If a step fails, the system executes compensating actions. Compensation is a new business action; it does not erase history that already occurred.

For example, `RefundPayment` does not delete the capture transaction; `ReleaseStock` does not pretend the reservation never existed. Compensating actions themselves can fail and require retries or manual intervention.

## 8. Saga and Process Manager

A Saga/process manager orchestrates a long-running workflow spanning multiple aggregates or bounded contexts. It tracks completed steps, pending steps, timeouts, and compensating actions.

A process manager for order placement may track:

- `orderId`, `reservationId`, `paymentId`.
- Number of reservations to complete and the outcome of each reservation.
- Payment authorization status.
- Sent commands and received events.
- Start time, deadlines, and retry counts.
- Compensations executed or pending.
- Final outcome or `REQUIRES_REVIEW` status.

### Process Manager Does Not Replace Aggregates

The process manager decides the next step of the workflow. The Inventory aggregate still checks whether stock can be reserved; the Payment aggregate still checks whether funds can be captured/refunded; the Sales aggregate still checks whether the order can be confirmed/cancelled.

Do not pull all context invariants into the process manager. It is a coordinator, not a giant aggregate replacing the owning models.

### Choosing Choreography or Orchestration

- **Choreography:** contexts react to each other's events. Suitable for flows with few steps, few branches, and no need for a single place holding complex workflow state.
- **Orchestration:** a process manager sends commands and tracks results. Suitable for workflows with many branches, timeouts, retries, and compensations.

There is no universally right choice. When choreography accumulates too many event handlers and it becomes unclear who is responsible for the next step, an explicit orchestrator can make the flow easier to understand.

## 9. Outbox, Inbox, and Delivery Guarantees

When a context commits a change and needs to emit an Integration Event, it should not perform two independent operations—"write to database" then "send to broker"—without a coordination mechanism. If the database commits but publishing fails, other contexts will not know the change occurred.

### Transactional Outbox

Within the same transaction, the context writes the aggregate and an outbox record. A publisher reads the outbox after commit and sends the message. If the broker experiences a temporary error, the publisher retries.

The outbox solves the dual-write problem between database and broker on the producer side, but does not guarantee exactly-once delivery. The publisher may resend the same message if it does not know whether the previous attempt was received by the broker.

### Inbox / Deduplication

The consumer stores the processed `eventId` in the same transaction as its aggregate change. When receiving the same event again, the consumer recognizes it and avoids repeating side effects.

### Idempotency Key for Commands

For commands with side effects such as reserving stock or authorizing payment, use a stable idempotency key/reference. Resending the same request must return the existing result or continue the same operation without unintentionally creating a new reservation/payment.

### Idempotent Consumer Example

```java
public void handle(StockReserved event) {
    transactions.required(() -> {
        if (inbox.wasProcessed(event.eventId())) {
            return;
        }

        OrderProcess process = processes.findById(event.orderId())
            .orElseThrow(() -> new ProcessNotFoundException(event.orderId()));

        process.recordReservation(event.reservationId());
        processes.save(process);
        inbox.markProcessed(event.eventId());
    });
}
```

This example assumes the Inbox and process state are stored in the same transactional resource. If both operations cannot commit together, an equivalent idempotency mechanism is needed to avoid marking the event processed without updating the process, or updating the process and reprocessing the event causing duplicate effects.

## 10. Read Models, Caches, and Stale Data

Read models can be updated asynchronously. This works well for lookup screens or dashboards, but carries risk if lagging projections are used to make decisions requiring authoritative data.

For example, a product page displays "1 item remaining" from cache. Two customers click buy at the same time. Both orders must not be confirmed based solely on the cache. The `ReserveStock` command must be sent to the Inventory context to check and reserve stock against the latest state.

### Read-Your-Writes

After a command succeeds, users typically expect to see the result of their own operation. Several approaches support this:

- Return the new state from the write side in the command response.
- Return an `operationId` for the UI to track the in-progress workflow.
- Return an aggregate version or projection position and let the query side wait until it catches up.
- Query the authoritative source directly for certain screens that require immediate reads.
- Optimistically update the UI while clearly displaying a syncing status.

### Monotonic Reads and Causal Consistency

In some experiences, users must not see data revert to an older version after already seeing a newer one. It may be necessary to guarantee monotonic reads or pass a version/cursor so the query side does not return stale results.

Causal consistency ensures causally related changes are observed in an appropriate order. These are additional guarantees that can be useful in distributed systems, but must be stated concretely rather than loosely saying "strong" or "eventual."

## 11. Timeouts, Retries, and Unknown Outcomes

A timeout does not prove the operation failed at the target system. The request may have been processed while the response was lost on the way back.

For example, a Payment Provider receives an authorize request and succeeds, but the client times out before receiving the response. Sending a new request with a different idempotency key could create a second authorization.

A safe workflow requires:

1. Using a stable idempotency key for the same business operation.
2. Querying status by reference when the outcome is unknown.
3. Bounded retries with backoff for transient errors.
4. Not retrying data or business rule errors indefinitely.
5. Routing unprocessable messages to a dead-letter queue.
6. Having an operational process to investigate and replay in a controlled manner.

### Outcome Classification

| Outcome | Meaning | Common Handling |
| --- | --- | --- |
| Success | Target system confirms execution | Record event/result and continue. |
| Business rejection | Business conditions not met | Do not retry mechanically; take rejection or compensation branch. |
| Transient error | May be due to network, broker, or database | Bounded, idempotent retry. |
| Unknown | Timeout or lost response; uncertain whether operation succeeded | Query status or retry with the same idempotency key. |
| Permanent/schema error | Consumer cannot understand payload or data is invalid | Dead-letter, alert, and fix contract/mapping. |

## 12. Reconciliation: Detecting and Repairing Discrepancies

Even with outbox, retries, and idempotency, distributed systems still need ways to detect stuck processes or non-converging data.

Reconciliation is the process of comparing state across authoritative sources and detecting discrepancies that need handling. Examples:

- An order remains in `PENDING_ALLOCATION` past its deadline with no reservation result.
- A reservation holds stock, but the order was rejected and stock has not been released.
- Payment was authorized, but the process manager did not receive the event.
- The outbox has unpublished messages older than a threshold.
- A projection has not updated its version for an abnormal period.

### Reconciliation Does Not Blindly Auto-Fix Every Discrepancy

A reconciliation job must understand data ownership and valid states. It can:

- Query state from the authoritative context.
- Resend an idempotent command.
- Replay an event from the outbox/archive.
- Create a defined compensation request.
- Mark `REQUIRES_REVIEW` for staff handling.

Do not directly edit another context's tables or force a final state just because a comparison detected a difference.

### Audit and Traceability

Storing correlation ID, causation ID, event ID, aggregate ID, operation ID, and timestamps helps link steps within a workflow. For financial or entitlement domains, store sufficient data to explain decisions and trace compensating actions.

## 13. Setting SLOs and Observing Consistency

When choosing eventual consistency, the team must define "fast enough" in business terms and monitor it. Useful metrics include:

- Age of the oldest unpublished outbox record.
- Latency from `occurredAt` to when the consumer applies the event.
- Consumer lag and number of pending messages.
- Retry counts by error type.
- Number of messages in the dead-letter queue.
- Number of process managers stuck in pending states past deadline.
- Number of reservations or payments requiring reconciliation.
- Rate at which projection versions catch up with write-side versions.

An SLO might specify that most events must be applied within a few seconds and any overdue process must trigger an alert. Exact thresholds must be agreed upon by product and operations. Do not measure only broker throughput while ignoring how long users wait for a workflow to complete.

## 14. When Should Consistency Boundaries Change?

If multiple use cases repeatedly need to update two aggregates or two contexts atomically, current boundaries may not accurately reflect invariant ownership.

Consider:

- Do the two pieces of data share a lifecycle and business owner?
- Is there an invariant that must always hold between them after every command?
- Was context separation based on genuine model differences or merely team/database structure?
- Can a decision be moved to the authoritative context and exposed via a command/reservation?
- If merged, would the aggregate or context become too large and hard to change?

Sometimes the right solution is changing the model or ownership rather than adding more retries and sagas to compensate for a wrong boundary. Still, do not merge contexts just to make everything synchronous if the models have independent languages and lifecycles.

## 15. Testing Consistency and Cross-Context Workflows

Unit tests for individual aggregates are not enough to prove a cross-context workflow converges. Happy paths, failure paths, and recovery must all be tested.

### Testing Strong Transactions

- Two competing requests reserving the same stock do not exceed inventory.
- Two simultaneous coupon redemptions do not create two redemptions.
- Optimistic locking detects updates from stale versions.
- Rollback leaves no partial changes or invalid outbox records.

### Testing Eventual Consistency

- Outbox republishes after broker errors.
- Consumer receives the same event multiple times but applies the effect only once.
- Late or out-of-order events do not regress state.
- Restarted process manager resumes at the correct step.
- Timeouts are queried using operation reference or idempotency key.
- Compensation succeeds or transitions to a state requiring human handling.
- Reconciliation detects stuck processes.

### Contract and Integration Testing

- Integration Events have schemas compatible with consumers.
- Consumers do not depend on producer internal classes.
- New versions are handled or isolated according to policy.
- Transactional Outbox and Inbox commit at the right boundaries.
- Correlation IDs enable tracing the entire workflow.

### Latency Testing

Simulate slow brokers, stopped consumers, database timeouts, or message backlogs to verify the system displays pending states accurately and alerts when SLOs are breached.

## 16. Common Mistakes

- **Requiring strong consistency for all data:** creates synchronous coupling and reduces availability even when many views only need delayed updates.
- **Using eventual consistency for unbreakable invariants:** stale read models can lead to overselling or duplicate transactions.
- **Assuming ACID transactions automatically solve all consistency:** isolation, constraints, and read sources still must be defined.
- **Reading from cache/replica to make authoritative decisions:** data may already be stale.
- **Placing cross-context invariants without an owner:** each context assumes another context will enforce the check.
- **Calling a Saga a rollback:** compensation is a new business action and can fail.
- **Failing to model intermediate states:** users cannot tell whether a workflow is pending, failed, or stuck.
- **Treating timeout as failure:** retrying with a new key can create duplicate effects.
- **Omitting outbox/inbox or equivalent mechanisms:** messages can be lost or cause duplicate effects.
- **Retrying all errors indefinitely:** data and schema errors do not disappear on their own, causing backlogs to grow continuously.
- **Lacking reconciliation:** stuck processes persist unnoticed.
- **Not measuring consistency latency:** product teams do not know whether stale states exceed acceptable limits.
- **Directly modifying another context's data:** breaks ownership and corrupts the authoritative source.
- **Merging all contexts to avoid eventual consistency:** creates oversized models and transaction boundaries.

## 17. Consistency Decision Process for a Use Case

When designing a workflow that spans multiple aggregates or bounded contexts, follow these steps:

1. **Describe the business outcome:** what must be true when the use case reports success?
2. **List invariants:** which rules cannot be violated, and which context owns each rule?
3. **Assess consequences:** what is the cost of invalid state, stale data, or duplicate operations?
4. **Choose the authoritative source:** which context/service is permitted to make the final decision?
5. **Choose consistency boundaries:** aggregate, local transaction, or multi-step workflow?
6. **Define read guarantees:** which endpoints need read-your-writes, and which data can come from lagging projections?
7. **Choose coordination mechanisms:** local transactions, commands/events, choreography, process manager, or distributed transactions when truly necessary.
8. **Design intermediate states:** pending, rejected, timed out, compensated, and manual review.
9. **Design reliability:** outbox, inbox, idempotency, retries, versions, and dead-letter queues.
10. **Design compensation:** which actions are reversible in business terms, and which are not?
11. **Set SLOs and reconciliation:** how quickly must state converge, and how are stuck processes detected?
12. **Test concurrency and failures:** duplicate messages, out-of-order delivery, timeouts, restarts, and concurrent updates.

## Review Checklist

- [ ] Each invariant has a clear owning aggregate/context.
- [ ] Strong consistency is applied only to decisions that truly need immediate authoritative state.
- [ ] Transaction boundaries and concurrency control are clearly defined.
- [ ] Atomicity, isolation, and linearizability are not confused.
- [ ] Display data is allowed to update eventually if acceptable to the business.
- [ ] Lagging read models/caches are not used as sources for critical write decisions.
- [ ] Pending states and transitions are clearly defined.
- [ ] Cross-context workflows have an appropriate process manager or choreography.
- [ ] Outbox/inbox and idempotency protect against duplicate messages/commands.
- [ ] Timeouts and unknown outcomes have safe lookup mechanisms.
- [ ] Compensations have business meaning and can be retried.
- [ ] Dead-letter handling, manual review, and reconciliation are in place.
- [ ] Consistency latency SLOs are defined and monitored.
- [ ] Tests cover concurrency, network failures, event ordering, and recovery.

## Conclusion

Strong consistency and eventual consistency are not binary choices applied to an entire system; they can coexist at different boundaries. Protect invariants immediately at the aggregate or bounded context owning the authoritative data, use transactions and concurrency control for decisions that cannot be wrong, and allow projections and related contexts to update with latency when the business permits. For multi-step workflows, model intermediate states and use events/outbox, idempotency, Sagas, compensation, and reconciliation so the system can converge and recover. Good consistency decisions start from business consequences, ownership, and acceptable latency, before selecting technical mechanisms.

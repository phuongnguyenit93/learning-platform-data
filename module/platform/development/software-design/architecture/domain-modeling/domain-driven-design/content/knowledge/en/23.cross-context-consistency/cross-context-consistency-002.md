# Distinguishing Local Invariants from Cross-Context Commitments

In Domain-Driven Design (DDD), each Aggregate protects a set of invariants that must hold immediately after a business operation completes. However, a business journey can span multiple Bounded Contexts owned by different teams or systems. In that case, you cannot assume all rules can be checked and committed within a single transaction.

For example, Sales receives an order, Inventory reserves stock, Billing validates payment, and Delivery plans shipping. Each context owns its own data and rules. Sales can ensure an order has at least one order line and the total is calculated according to sales pricing policy. Inventory is responsible for not allocating beyond reservable stock. Billing decides whether a payment is authorized. Yet the commitment "an order is only confirmed when stock has been reserved and payment is approved" depends on the outcomes of multiple contexts.

Two scopes must be distinguished: **local invariants** are protected within a single Aggregate or consistency boundary; **cross-context commitments** are fulfilled through a coordinated workflow, typically involving intermediate states, events, retries, and compensating actions. Confusing these two scopes easily leads to oversized transactions, cross-context dependencies, or unexplainable business states.

This lesson explains how to identify the owner of each rule, design time-bounded commitments, choose orchestration or choreography, and operate an eventually consistent workflow while preserving the boundaries of each Bounded Context.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish local invariants from commitments requiring multiple Bounded Contexts to participate.
- Identify which Aggregate or context owns the data and business decisions.
- Explain why you should not enforce a global invariant by reading data from multiple contexts and then updating independently.
- Design intermediate states and time-bounded commitments such as reservations or payment authorizations.
- Choose between orchestration and choreography for a multi-step workflow.
- Use Sagas and compensating actions to handle failures after a step has committed.
- Combine Integration Events, Outbox, Inbox, idempotency, and optimistic concurrency.
- Handle timeouts, retries, late-arriving events, deadlines, and stuck processes.
- Decide when strong consistency is required and when eventual consistency is appropriate.
- Design user experience and tests for the consistency window.

## 1. Local Invariants and Cross-Context Commitments Are Different Scopes

### Local Invariants

A local invariant is a condition that must hold within the scope controlled by a single Aggregate or a single context. It is checked and enforced alongside state changes within the corresponding write boundary.

Examples in Sales:

- An Order must have at least one OrderLine before confirmation.
- The quantity of each order line must be greater than 0.
- Order lines within the same Order use a consistent currency.
- A shipped Order cannot return to DRAFT status.

Examples in Inventory:

- A SKU must not be allocated beyond the reservable quantity under inventory policy.
- A Reservation can only be released when in an eligible state.
- An expired reservation cannot be confirmed as if it were still valid.

These rules belong to the data-owning context and are protected using Aggregates, local transactions, unique constraints, optimistic locking, or equivalent mechanisms.

### Cross-Context Commitments

A cross-context commitment is a business outcome that depends on decisions or actions from multiple contexts. No single Aggregate has sufficient authority and data to guarantee the entire commitment on its own.

Examples:

- An Order only transitions to CONFIRMED when Inventory has reserved sufficient stock and Billing has authorized payment.
- A delivery trip is only scheduled when the order is ready and the shipping address is verified.
- A contract is only activated after customer due diligence is completed and the initial payment is recorded.

This commitment requires a workflow to track progress, intermediate states, and handling when a step does not succeed.

| Criterion | Local Invariant | Cross-Context Commitment |
| --- | --- | --- |
| Scope | One Aggregate or one context's consistency boundary | Multiple Aggregates/contexts |
| Owner | A single defined domain model | Each context owns its part; workflow coordinates results |
| Enforcement | Checked within a local transaction | Through messages, responses, states, and retries |
| State | Typically committed atomically in a single write | May have PENDING/WAITING/COMPENSATING states |
| On failure | Local transaction rolls back or rejects | Retry, timeout, compensation, or escalation to manual handling |
| Example | Order is non-empty upon confirmation | Order completes only after stock reservation and payment authorization |

### Do Not Turn Every Rule into a Global Commitment

If a rule only involves data inside Order, keep it inside Order. There is no need to call Inventory or Billing just to check an invariant that Sales can enforce independently.

Conversely, Sales should not decide actual stock availability by reading a replica of Inventory data. Sales does not own that truth. It can store reservation results or a reservation reference, but deciding how much stock can be reserved belongs to Inventory.

## 2. Identifying Data and Decision Owners

Each Bounded Context needs clear decision authority over its data and rules. Another context may need information for coordination, but should not directly modify internal data or re-implement the owning context's rules.

Examples:

| Concept | Owning Context | What Other Contexts May Know |
| --- | --- | --- |
| Selling price and discounts | Sales/Pricing | Accepted price in the Order |
| Order status | Sales | Order placed, pending, confirmed, or cancelled |
| Reservable stock quantity | Inventory | Reservation outcome and expiration |
| Payment authorization/capture | Billing/Payments | Payment outcome and payment reference |
| Delivery route | Delivery | Delivery status and shipment code |

One context should not directly access another context's database to check and then update data based on its own decision. Doing so creates schema coupling, bypasses the owner's rules, and allows two teams to overwrite each other.

### Sharing Information Does Not Mean Sharing Ownership

Sales may receive an Integration Event InventoryReserved and store the reservationId along with workflow state. This does not make Sales the owner of the Reservation. When a reservation needs to be cancelled, Sales sends a request to Inventory or emits a command through the integration mechanism. Inventory validates whether that operation is legal.

Similarly, Billing may emit PaymentAuthorized with a payment reference and authorized amount. Sales uses this result to advance the workflow, but does not directly modify transaction state inside Billing.

### Distinguishing Domain Events from Integration Events

A Domain Event expresses a fact within a single context's domain model. An Integration Event is a published contract so other contexts can react. Integration Events are typically designed to be more stable, versioned, and contain only the data that needs to be shared.

External consumers should not be forced to depend on internal classes or the entire object graph of a Domain Event. The publishing context is responsible for translating it into an appropriate integration contract.

## 3. Why Can't a Global Commitment Be Checked with Two Independent Reads?

Suppose Sales reads Inventory and sees 5 units available. Before Sales creates the order, another order reserves all 5 units. If Sales still confirms based on the stale read, the system may oversell.

This separated check-then-act flow has a race condition:

```mermaid
sequenceDiagram
    participant SalesA as Sales Request A
    participant Inventory
    participant SalesB as Sales Request B
    SalesA->>Inventory: Read available = 5
    SalesB->>Inventory: Read available = 5
    SalesA->>SalesA: Accept order for 4
    SalesB->>SalesB: Accept order for 4
    SalesA->>Inventory: Reserve 4
    SalesB->>Inventory: Reserve 4
    Note over Inventory: Without atomic control,<br/>total reservations can exceed allowed quantity
```

The issue is that two reads do not establish a commitment. Only Inventory can perform the reserve operation atomically within its data boundary.

Instead of asking "is stock available?" and deciding on its own, Sales sends a request to reserve a specific quantity. Inventory checks and creates the Reservation in the same local transaction. The outcome is returned via response or Integration Event.

### Check-Then-Act Cannot Replace Conditional Operations

An API like `getAvailableQuantity()` only provides information at a point in time. It does not guarantee that quantity will still remain when the caller acts.

An API like `reserve(sku, quantity, reservationId, expiresAt)` can guarantee:

- Available reservable quantity is sufficient according to policy.
- No duplicate reservation exists for the same request.
- The Reservation is created or rejected atomically.
- The result includes an identifier and status for the caller to track.

This is the difference between reading a fact and asking the owner to create a commitment.

## 4. Reservations and Time-Bounded Commitments

A common way to coordinate multiple contexts is creating temporary, time-bounded commitments. A Reservation holds a resource for a period of time; a Payment Authorization holds the ability to capture funds within the provider's limits and terms.

A Reservation does not mean the order is complete. It is an intermediate state with an expiration and release rules.

Example reservation lifecycle:

- REQUESTED: the request has been received.
- RESERVED: the resource is held until expiresAt.
- CONFIRMED: the commitment has been converted into a formal allocation per policy.
- RELEASED: the resource has been released.
- EXPIRED: the deadline has passed and the reservation is no longer valid.

Not every system needs all of these states. Choose the minimal state machine that fits the business.

### Deadlines Must Have Business Meaning

If a reservation expires after 15 minutes, the workflow needs to specify:

- When the expiration clock starts.
- Which context owns expiresAt.
- Under what circumstances it can be extended.
- Upon expiration, how Inventory releases the resource.
- How consumers react to late-arriving events.
- If Billing already authorized payment but the Reservation expired, whether to void the authorization or trigger a different handling workflow.

Sales should not directly modify expiresAt inside Inventory. Sales can request an extension; Inventory decides whether to accept it.

### Time-Bounded Commitments Reduce the Need to Hold Long Transactions

Instead of holding a database transaction open throughout payment and stock reservation, each context commits a local step. Reservations and authorizations protect resources or execution rights for a period of time. The workflow combines outcomes and decides the next step.

This fits workflows with network latency, retries, or multiple independent systems.

## 5. Eventual Consistency and the Consistency Window

Eventual Consistency means replicas or related states may temporarily differ after a change, but if messages are processed without prolonged failures, they converge according to the designed rules.

For example, after Sales creates an Order in PENDING_CONFIRMATION:

- Sales already knows the order was accepted.
- Inventory may not have processed the reservation request yet.
- Billing may not have received the authorization request yet.
- Aggregate screens may not have received the new Integration Event yet.

The interval between when a change is committed and when related contexts reflect it is called the consistency window. The system must make pending states clear so users do not mistakenly believe the order is already confirmed.

### Eventual Consistency Does Not Mean Accepting Corrupt Data

Each context must still protect its local invariants. Eventual consistency only allows cross-context states to not converge instantaneously; it does not allow Inventory to over-allocate or Billing to record an invalid amount.

A well-designed workflow defines:

- Observable intermediate states.
- Conditions for step transitions.
- Deadlines or timeouts.
- Retry behavior.
- Compensating actions if unable to proceed.
- Reconciliation methods if messages are lost or state is unclear.

### Do Not Use Lagging Read Models to Protect Critical Invariants

A dashboard may display stock levels based on an asynchronously updated projection. That value is useful for quick user viewing, but is not the final authority for allocating stock. Reservation decisions must be checked by Inventory at write time.

Similarly, a payment report may lag by a few seconds; do not use it in place of an official authorization outcome for a step requiring an immediate decision.

## 6. Designing Sagas for Multi-Step Commitments

A Saga is a workflow consisting of multiple local transactions. Each step commits in the data-owning context; subsequent steps are triggered via commands or events. If a step fails after a previous step committed, the workflow can execute compensating actions to bring the business to an acceptable state.

A Saga is not a distributed database transaction. Nor is compensation a technical rollback: it is a new business action that can fail and require retries.

### Order Placement Workflow Example

A simple workflow might be:

1. Sales creates the Order in PENDING_CONFIRMATION.
2. Sales emits OrderPlaced.
3. Inventory receives the request and reserves stock.
4. If reservation succeeds, Billing requests authorization.
5. If authorization succeeds, Sales transitions the Order to CONFIRMED.
6. If a step fails, the workflow requests releasing the reservation and/or voiding the authorization according to completed steps.
7. Sales updates the Order to REJECTED or CANCELLED depending on the final outcome.

```mermaid
flowchart TD
    A["OrderPlaced"] --> B["Reserve Inventory"]
    B --> C{"Reserved?"}
    C -->|No| R1["Reject Order"]
    C -->|Yes| D["Authorize Payment"]
    D --> E{"Authorized?"}
    E -->|No| F["Release Reservation"]
    F --> R2["Reject Order"]
    E -->|Yes| G["Confirm Order"]
    G --> H["Publish OrderConfirmed"]
```

The diagram is a simplified example. If the confirm step in Sales fails due to a version conflict or because the order was already cancelled, the workflow must recheck state and may need to void the authorization, release the reservation, or route to exception handling. Never assume the final step will always succeed just because prior steps succeeded.

### Ordering Steps by Risk and Compensation Cost

Whether to reserve first or authorize first depends on cost, expiration, and compensability:

- Reserving stock first may create temporary holds that must be released if payment is declined.
- Authorizing payment first may create authorizations that need to be voided if stock runs out.
- Capturing funds usually has a stronger impact than authorization; capture can be deferred until other conditions are met.

Choose the order based on business policy and provider semantics, not merely on the number of API calls.

## 7. Orchestration and Choreography

Two common ways to coordinate a Saga are orchestration and choreography.

### Orchestration: A Coordinator Manages Progress

An orchestrator tracks Saga state, sends commands to each context, receives results, and decides the next step.

Advantages:

- Centralized business flow, making steps and error branches easy to see.
- A single place to manage deadlines, retries, and compensation.
- Easy to query overall workflow status.

Trade-offs:

- The orchestrator must be designed and operated as a stateful component.
- If too many context rules are pulled into the coordinator, it can become a hub of domain logic it does not own.
- Coordinator restarts, replays, and duplicate command handling must be addressed.

### Choreography: Contexts React to Events

Each context emits events when a local fact occurs. Other contexts subscribe and react according to integration contracts.

Example:

- Inventory emits InventoryReserved.
- Billing receives the event and emits PaymentAuthorized.
- Sales receives PaymentAuthorized and confirms the Order.

Advantages:

- Contexts have less direct coupling to a coordinator.
- Producers do not need to know all consumers.
- Fits relatively independent event reactions.

Trade-offs:

- Overall flow becomes hard to observe as the number of contexts and branches grows.
- Event loops or implicit dependencies can emerge.
- Hard to determine who is responsible for timeouts, compensation, and final progress state.

| Criterion | Orchestration | Choreography |
| --- | --- | --- |
| Coordination | Coordinator sends commands | Contexts react to events |
| Overall flow | Centralized and explicit | Distributed across subscriptions |
| Suitable for | Multi-step workflows with complex deadlines and compensation | Independent reactions with few branches |
| Progress tracking | State at the orchestrator | Requires correlation and cross-service observability |
| Risk | Bloated coordinator | Implicit flows and event coupling |

Neither option is always right. Choose based on workflow complexity and operational capability.

## 8. Compensation Is Not Rollback

Once a local transaction commits, another transaction cannot simply roll back that change as if it never happened. Compensation is a new business action aimed at restoring an acceptable state.

Examples:

- Inventory reserved stock; compensation is ReleaseReservation.
- Billing authorized payment; compensation is VoidAuthorization.
- Delivery created a shipment; compensation may be CancelShipment if the shipment has not yet been handed over.
- A sent email cannot be technically "recalled"; a corrective notice or support handling may be needed.

Compensation may not completely reverse the original effect. A captured payment may require a refund, incurring fees or processing time. Therefore, a Saga must distinguish between succeeded, failed, compensating, and needing manual intervention states.

### Compensation Must Be Idempotent

If the workflow sends ReleaseReservation twice due to a timeout, Inventory must not release twice or alter another reservation. Compensating commands need stable identifiers and idempotent handling.

Similarly, VoidAuthorization must reference the exact authorizationId and be able to return the previous result if the command is resent.

### Compensation Can Also Fail

If a provider is unavailable when voiding an authorization, the Saga may enter COMPENSATION_PENDING. Bounded retries, operational alerts, and reconciliation workflows are needed. Do not mark a Saga complete simply because a compensating command was sent; confirm the outcome or explicitly record the incomplete state.

## 9. Outbox, Inbox, and Idempotency in Each Context

A multi-context workflow relies on messages being reliably published and received. However, database commit and message publish are two operations across two different systems.

### Outbox on the Publishing Side

The context writes Aggregate changes and Integration Events to an Outbox in the same local transaction. A publisher reads the Outbox and sends messages to the broker. This prevents the scenario where the database commits but the event is lost because the publisher crashes immediately afterward.

The Outbox does not guarantee a message is published only once. The publisher may send successfully and crash before marking the record sent, leading to a republish. Therefore, events need a stable eventId and consumers must deduplicate.

### Inbox on the Receiving Side

The consumer records the eventId in an Inbox in the same transaction as its local data changes. A unique constraint or atomic insert prevents two workers from applying the same event.

If the event has already been processed, the consumer can return the previous result or ignore the effect per contract. If the transaction rolls back, the Inbox record must also roll back so the event can be retried.

### Idempotency Keys for Commands

When an orchestrator sends a command to another context, the command should carry a stable commandId or idempotency key. If a timeout occurs and the orchestrator retries, the context recognizes it as the same request.

A context should not derive idempotency solely from the Aggregate ID because the same Aggregate can validly receive many different commands.

## 10. Workflow State and Deadlines

A cross-context workflow must persist enough state to resume after a process restart. Do not rely on in-memory variables of a worker or transient callback chains.

Example states of an Order Fulfillment Saga:

- STARTED: workflow has begun.
- INVENTORY_PENDING: awaiting stock reservation outcome.
- PAYMENT_PENDING: awaiting authorization.
- CONFIRMING_ORDER: prerequisites met, confirming the Order.
- COMPLETED: commitment completed.
- COMPENSATING: executing compensating actions.
- REJECTED: workflow rejected and required resources released.
- MANUAL_REVIEW: unable to converge automatically; human intervention required.

Not every workflow needs all these states. Name them using the workflow's ubiquitous language.

### Deadlines and Timeouts

A business deadline differs from a technical timeout:

- A timeout is the wait limit for a single call or processing attempt.
- A deadline is the business time limit by which a commitment must complete—for example, a reservation only holds until 14:30.

When a deadline expires, the workflow must decide according to policy: cancel the reservation, void authorization, proceed with manual approval, or transition to another state. Do not merely log a timeout in a message consumer and forget the commitments already created in other contexts.

### Storing State and History

Consider storing:

- sagaId/processId.
- business reference such as orderId.
- current state.
- completed steps and outcomes.
- command/event IDs processed.
- deadline and next retry timestamp.
- failure reason or compensation info.
- correlationId and causation metadata.

It is not necessary to store full sensitive payloads of every message. You can store references, codes, and metadata needed to resume or investigate.

## 11. Handling Late, Duplicate, or Out-of-Order Events

In an asynchronous environment, an outcome may arrive after the workflow has transitioned to a different state.

Example:

1. Saga sends ReserveInventory.
2. User cancels the order while waiting.
3. Sales transitions the Order to CANCELLED.
4. InventoryReserved arrives late.

The consumer or orchestrator must check the current state. If the reservation was created after the order was cancelled, the workflow must emit ReleaseReservation. It must not apply the stale event to revert the Order back to awaiting confirmation.

Key rules:

- Every message has a stable identifier.
- Every transition checks current state/version.
- Duplicate events cause no duplicate effects.
- Late events are handled by the state machine, not merely by chronological order.
- If a result is missing, the workflow can query state from the owning context or retry per policy.
- Do not let stale events overwrite newer state.

### Version Checks

If Order is at version 12 and receives a result associated with version 10, the application can recognize the result is stale. However, versions are only useful when their meaning and scope are clearly defined. Order's version is not Inventory's or Billing's sequence.

Each context maintains its own version for its Aggregates. Correlation IDs link the steps of a Saga; they do not establish a global ordering.

## 12. When Is Strong Consistency Needed?

Eventual consistency is not appropriate for every rule. Some decisions must be confirmed immediately at write time.

Examples:

- Inventory must not reserve beyond allocatable stock.
- A coupon code can only be redeemed once by policy.
- An account must not spend beyond a limit protected by a transaction.
- Certain payment operations require provider confirmation before returning a synchronous result.

The solution is placing decisions requiring atomicity in the context that owns them. If a rule requires data from multiple contexts and cannot tolerate intermediate states, re-evaluate the model and boundaries:

1. Do those pieces of data truly belong to the same business capability and should they reside in the same context/Aggregate?
2. Can the rule be transformed into a local reservation or authorization?
3. Can a PENDING state and asynchronous completion be accepted?
4. Is a synchronous operation with the owning context needed to get an immediate decision?
5. If a distributed transaction is mandatory, are the operational costs and failure modes of distributed transactions acceptable?

Do not use eventual consistency to dodge a critical invariant. Nor should you merge independent contexts just to avoid every waiting state. Identify what must be true immediately and what can become a commitment in progress.

### Cross-Context Reads Do Not Grant Cross-Context Write Authority

An aggregation service may read projections from multiple contexts to display status. However, those projections may lag. When an important decision is needed, send a command to the owning context and receive the outcome from it.

### Synchronous Does Not Mean a Shared Transaction

A use case may synchronously call `Inventory.reserve()` over an API and wait for a response. This indicates Inventory accepted or rejected the reservation at that moment. However, if Sales subsequently fails when saving the Order, Inventory still has a committed reservation. The workflow still needs release/compensation or a coordinated process. A synchronous call does not automatically turn multiple databases into a single atomic transaction.

## 13. Java Example: An Idempotent Stock Reservation Step

The following example illustrates Inventory as the context owning Reservation. Inventory's Application Service receives a command, validates, and creates a reservation in a local transaction. Repositories and domain types are simplified.

```java
public record ReserveStockCommand(
    UUID commandId,
    UUID orderId,
    String sku,
    int quantity,
    Instant expiresAt,
    String requestFingerprint
) {}

public sealed interface ReserveStockResult
    permits StockReserved, StockUnavailable, ReservationAlreadyExists,
            ReservationRequestInProgress {}

public record StockReserved(
    UUID reservationId,
    UUID orderId,
    Instant expiresAt
) implements ReserveStockResult {}

public record StockUnavailable(
    String sku,
    int requestedQuantity
) implements ReserveStockResult {}

public record ReservationAlreadyExists(
    UUID reservationId
) implements ReserveStockResult {}

public record ReservationRequestInProgress(UUID commandId)
    implements ReserveStockResult {}

public interface ProcessedCommandStore {
    // Atomic insert protected by a unique key. Reusing commandId with a
    // different fingerprint must raise an idempotency-key reuse error.
    boolean tryClaim(UUID commandId, String requestFingerprint);
    Optional<ReserveStockResult> findResult(
        UUID commandId,
        String requestFingerprint
    );
    void store(UUID commandId, String requestFingerprint,
               ReserveStockResult result);
}

public final class ReserveStockUseCase {
    private final InventoryRepository inventory;
    private final ReservationRepository reservations;
    private final ProcessedCommandStore processedCommands;
    private final Clock clock;

    public ReserveStockUseCase(
        InventoryRepository inventory,
        ReservationRepository reservations,
        ProcessedCommandStore processedCommands,
        Clock clock
    ) {
        this.inventory = inventory;
        this.reservations = reservations;
        this.processedCommands = processedCommands;
        this.clock = clock;
    }

    @Transactional
    public ReserveStockResult handle(ReserveStockCommand command) {
        var previous = processedCommands.findResult(
            command.commandId(), command.requestFingerprint());
        if (previous.isPresent()) {
            return previous.get();
        }
        if (!processedCommands.tryClaim(
                command.commandId(), command.requestFingerprint())) {
            return processedCommands.findResult(
                    command.commandId(), command.requestFingerprint())
                .orElseGet(() ->
                    new ReservationRequestInProgress(command.commandId()));
        }

        var existing = reservations.findByOrderId(command.orderId());
        if (existing.isPresent()) {
            var result = new ReservationAlreadyExists(existing.get().id());
            processedCommands.store(
                command.commandId(), command.requestFingerprint(), result);
            return result;
        }

        if (!command.expiresAt().isAfter(clock.instant())) {
            throw new IllegalArgumentException("Reservation deadline has passed");
        }

        InventoryItem item = inventory.findBySku(command.sku())
            .orElseThrow(() -> new UnknownSku(command.sku()));

        if (!item.canReserve(command.quantity())) {
            var result = new StockUnavailable(
                command.sku(),
                command.quantity()
            );
            processedCommands.store(
                command.commandId(), command.requestFingerprint(), result);
            return result;
        }

        Reservation reservation = item.reserve(
            command.orderId(),
            command.quantity(),
            command.expiresAt()
        );

        inventory.save(item);
        reservations.save(reservation);

        var result = new StockReserved(
            reservation.id(),
            command.orderId(),
            command.expiresAt()
        );
        processedCommands.store(
            command.commandId(), command.requestFingerprint(), result);
        return result;
    }
}
```

This example illustrates responsibilities rather than a complete implementation. In a real system:

- `commandId` must be claimed atomically via a unique constraint or equivalent mechanism; if the key is currently being processed, return an in-progress status instead of executing a second time.
- Idempotency outcomes and Inventory/Reservation changes must share the same transaction.
- Checking available quantity and creating the reservation must be protected by transaction isolation, optimistic/pessimistic locking, or conditional updates to prevent overselling.
- Reservation must validate status and expiration across every transition.
- Integration Event `InventoryReserved` must be written to the Outbox in the same transaction.
- The same `commandId` with a different payload must be rejected via fingerprint, rather than blindly returning the old result. The fingerprint must be computed on the receiving side from canonicalized command fields.
- An expired reservation must be released via a mechanism that recovers across restarts.

### Why Doesn't Sales Decrement Stock Directly?

Sales sends a command and awaits the outcome. Inventory checks the stock invariant itself and commits the Reservation. Sales only stores the reservationId and workflow state. This keeps ownership and responsibilities clear.

## 14. Observing and Reconciling Cross-Context Workflows

A workflow can get stuck because a message was not published, a consumer stopped running, a provider timed out, or compensation failed. Looking only at individual service logs makes it hard to know which step an order is waiting on.

Cross-workflow observability is needed:

- Number of Sagas in each state.
- Age of the oldest waiting Saga.
- Reservations expiring soon or already expired.
- Payment authorizations not yet captured/voided per policy.
- Message retries, DLQ counts, and event lag.
- Pending or failed compensations.
- Conversion rates of Orders from PENDING to CONFIRMED, REJECTED, or MANUAL_REVIEW.
- Duplicate commands/events and version conflicts.

Periodic reconciliation can compare shared references against states returned by the owning contexts. For example, the workflow can verify whether a reservationId is still RESERVED or already EXPIRED. Reconciliation must use the owning context's API or integration contract, not read its internal tables directly.

A recovery workflow should support replaying or resending commands with the same identifier, logging operator actions, and preserving decision history.

## 15. Common Mistakes

- **Using one transaction for an entire multi-context workflow:** holds locks for a long time and cannot roll back effects that occurred at external providers.
- **Allowing one context to write directly to another context's database:** violates ownership and bypasses domain rules.
- **Using lagging read model data to decide reservations:** check-then-act can cause overselling.
- **Treating PENDING status as an error:** waiting states are a valid part of asynchronous workflows.
- **Treating a published event as completed work:** consumers may not have processed it yet or may reject it.
- **Treating compensation like rollback:** compensating actions are new business operations and can fail.
- **Not setting deadlines on reservations:** resources can be held indefinitely.
- **Failing to make commands/events idempotent:** retries can create duplicate reservations, payments, or notifications.
- **Not checking state on late events:** workflows can transition backward or confirm an already cancelled order.
- **Putting all logic in the orchestrator:** the coordinator becomes a centralized domain model encroaching on context ownership.
- **Choreography without correlation or monitoring:** hard to locate stuck processes and determine the next step.
- **Using correlationId as a global version:** correlation only links a journey; it does not define ordering or concurrency.
- **Assuming synchronous calls create atomic consistency:** the called context may commit even if the caller fails afterward.

## 16. Process for Designing Cross-Context Commitments

When designing a workflow spanning multiple Bounded Contexts, follow this sequence:

1. **Describe the final outcome.** Define what counts as a completed commitment for the user or partner.
2. **List local invariants.** Identify which conditions must always hold within each Aggregate/context.
3. **Specify owners.** For each piece of data and decision, identify the responsible context.
4. **Define intermediate states.** Use PENDING, RESERVED, AUTHORIZED, or equivalent meaningful domain states.
5. **Design command/event contracts.** Include stable IDs, correlation, causation, version, and deadlines where needed.
6. **Choose orchestration or choreography.** Determine where progress tracking, retries, and compensation live.
7. **Design compensating actions.** Identify which steps are reversible via business actions and which require manual handling.
8. **Protect delivery.** Use Outbox/Inbox and idempotency at each context as appropriate.
9. **Define the consistency window.** Specify how long waiting states may last and when alerts should fire.
10. **Design timeouts and recovery.** Include deadlines, retry policies, DLQs, replays, and reconciliation.
11. **Test failure paths.** Include duplicate events, late delivery, post-commit timeouts, compensation failures, and restarts.
12. **Communicate state to the caller.** Distinguish accepted, in progress, completed, rejected, and requiring intervention.

Review checklist:

- [ ] Does every invariant have a clear owning Aggregate/context?
- [ ] Does no context directly write to another context's database?
- [ ] Are critical decisions made in the context owning the data?
- [ ] Has check-then-act been replaced with an atomic command at the owner?
- [ ] Are intermediate states and consistency windows defined?
- [ ] Do reservations/authorizations have deadlines and release policies?
- [ ] Does orchestration/choreography have a clear progress owner?
- [ ] Is compensation a business action that can be retried and tracked?
- [ ] Do Outbox/Inbox/idempotency protect the necessary boundaries?
- [ ] Are late, duplicate, and out-of-order events handled by a state machine?
- [ ] Are observability, reconciliation, and manual intervention mechanisms in place?
- [ ] Do users know whether the work has completed or has only been accepted?

## Conclusion

Local invariants and cross-context commitments must be designed at two distinct scopes. Aggregates and Bounded Contexts protect the data and rules they own within local transactions. A commitment spanning multiple contexts is fulfilled through a coordinated workflow, intermediate states, Integration Events, retries, and compensating actions.

Let each context make decisions over its own data, use reservations or authorizations when temporarily holding a resource, and choose orchestration or choreography according to workflow complexity. Eventual consistency requires clear deadlines, observability, and recovery paths. When a condition must hold immediately, enforce it at the owning context or reconsider model boundaries; do not rely on a stale cross-context read to make a commitment the system has not truly secured.

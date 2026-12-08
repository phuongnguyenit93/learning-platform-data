# State Transitions, Ending Lifecycles, and Storing History

## Why must lifecycles be explicitly modeled?

A domain object typically exists across multiple stages. An order is created, placed, processed, shipped, and completed; an account is opened, temporarily locked, reactivated, or closed; a contract becomes effective, gets renewed, expires, or is terminated. These changes are not merely updating a `status` field. Each transition represents a meaningful business event, is subject to specific conditions, and may create subsequent obligations.

In Domain-Driven Design (DDD), the lifecycle of an entity or aggregate should be expressed through behaviors named in the business language. The Aggregate Root checks the current state, transition conditions, and invariants before changing. When state changes, the system can record history to explain who did what, when, and why.

Ending a lifecycle also needs to be understood from a business perspective. A completed order is not necessarily deleted; a closed account may still need to retain transaction history; an expired record may be moved to archive. **Ending business activity, preserving history, and physically deleting data are three separate decisions.**

After this lesson, learners will be able to:

- Describe the lifecycle of an entity or aggregate using valid states and transitions.
- Place state transition conditions into the appropriate domain behaviors and protect them through the Aggregate Root.
- Distinguish current state, state transition history, audit log, and domain events.
- Design behaviors for completion, cancellation, expiration, closing, or archiving aligned with business policies.
- Distinguish soft delete, archive, anonymization, and physical deletion.
- Determine what historical data must be kept, when to store it, and how to query it again.

## States and state transitions

### What does state represent?

State describes an object's current condition that carries meaning for the business. State should help answer: what stage is the object currently in, and what actions are allowed next?

For example, an order can have these states:

- `DRAFT`: the order is being drafted; lines can be added or modified.
- `PLACED`: the order has been placed and accepted according to rules.
- `FULFILLING`: the order is being prepared or undergoing delivery.
- `COMPLETED`: the order has finished according to business definition.
- `CANCELLED`: the order has been cancelled.
- `EXPIRED`: the order became invalid because conditions were not completed within the deadline.

State names and counts must reflect how the business operates. Some systems use `PAID` as a separate payment state, while others manage payment with another aggregate. Do not cram all information into a single order status enum. If an order can be in delivery while payment has been partially refunded, a single status field may not capture all business dimensions.

### State is not an arbitrary label

Do not allow any component to call `setStatus(...)` with an arbitrary value. That approach lets an object jump from `DRAFT` to `COMPLETED` while skipping order placement, payment, or delivery conditions.

Instead, express intent through behavior:

- `place()` places the order.
- `beginFulfillment()` starts processing the order.
- `complete()` completes the order.
- `cancel(reason)` cancels the order with a permitted reason and conditions.
- `expire(now)` marks the order expired when overdue.

Each behavior knows which states are allowed as source states, what additional conditions apply, and what outcomes are produced. Method names express intent; state is the result of behavior.

### State transition table

A state transition table helps domain experts and the development team agree on valid flows. Order example:

| Current state | Action | Next state | Illustrative conditions |
|---|---|---|---|
| `DRAFT` | Place order | `PLACED` | At least one order line; required information is valid |
| `DRAFT` | Cancel order | `CANCELLED` | Requester has permission to cancel draft |
| `PLACED` | Begin fulfillment | `FULFILLING` | Order is accepted and can be fulfilled |
| `PLACED` | Cancel order | `CANCELLED` | Not past non-cancellable point; meets policy |
| `PLACED` | Expire | `EXPIRED` | Past confirmation or payment deadline per policy |
| `FULFILLING` | Complete | `COMPLETED` | Shipping/delivery steps are confirmed complete |
| `FULFILLING` | Cancel or halt | Per exception workflow | Only when policy permits and goods/funds are handled accordingly |
| `COMPLETED` | No standard transition | — | May trigger a separate return or complaint workflow |
| `CANCELLED` | No standard transition | — | If reopening is allowed, must have dedicated behavior and clear conditions |
| `EXPIRED` | No standard transition | — | Create a new order or extend according to policy |

This is an example table, not a universal standard workflow for every business. For instance, an order already out for delivery may not be directly cancellable; instead, the business creates a recall or return request. Model exceptions using real business language and responsibilities.

### Lifecycle diagram

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PLACED: place / conditions met
    DRAFT --> CANCELLED: cancel
    PLACED --> FULFILLING: beginFulfillment
    PLACED --> CANCELLED: cancel / still permitted
    PLACED --> EXPIRED: expire / overdue
    FULFILLING --> COMPLETED: complete / delivery confirmed
    FULFILLING --> CANCELLED: exception handling if policy permits
    COMPLETED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

The diagram focuses on the main order states. Processes such as refunds, returns, complaints, or redeliveries can have their own lifecycles and link to the order via identifier. Do not force all of them into additional statuses on `Order` if they have independent rules and lifecycles.

## Protecting state transitions inside the Aggregate Root

### Checking source state and business conditions

The Aggregate Root is where aggregate invariants are protected. State-transitioning behavior needs to check at least:

1. Does the current state permit the action?
2. Are the business preconditions before transitioning satisfied?
3. Is there data or evidence that must be recorded alongside the decision?
4. How should the new state and change history be updated?
5. Are there domain events that need to be created after a valid change?

Do not let callers set the new state themselves and hope other data stays consistent. Behaviors on the aggregate must protect all invariants within its boundary.

### Java example: Order managing lifecycle and history

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

enum OrderStatus {
    DRAFT,
    PLACED,
    FULFILLING,
    COMPLETED,
    CANCELLED,
    EXPIRED
}

record StatusChange(
        OrderStatus from,
        OrderStatus to,
        Instant changedAt,
        UUID actorId,
        String reason
) {}

public final class Order {
    private final UUID id;
    private OrderStatus status;
    private final List<OrderLine> lines = new ArrayList<>();
    private final List<StatusChange> history = new ArrayList<>();

    public Order(UUID id) {
        this.id = Objects.requireNonNull(id, "id");
        this.status = OrderStatus.DRAFT;
    }

    public void addLine(OrderLine line) {
        requireStatus(OrderStatus.DRAFT);
        lines.add(Objects.requireNonNull(line, "line"));
    }

    public void place(UUID actorId, Instant now) {
        requireStatus(OrderStatus.DRAFT);
        if (lines.isEmpty()) {
            throw new IllegalStateException("An order needs at least one line");
        }
        transitionTo(OrderStatus.PLACED, actorId, now, "Customer placed order");
    }

    public void beginFulfillment(UUID actorId, Instant now) {
        requireStatus(OrderStatus.PLACED);
        transitionTo(OrderStatus.FULFILLING, actorId, now, "Fulfillment started");
    }

    public void complete(UUID actorId, Instant now) {
        requireStatus(OrderStatus.FULFILLING);
        transitionTo(OrderStatus.COMPLETED, actorId, now, "Order completed");
    }

    public void cancel(UUID actorId, Instant now, String reason) {
        if (status != OrderStatus.DRAFT && status != OrderStatus.PLACED) {
            throw new IllegalStateException("Order can no longer be cancelled");
        }
        if (reason == null || reason.isBlank()) {
            throw new IllegalArgumentException("Cancellation reason is required");
        }
        transitionTo(OrderStatus.CANCELLED, actorId, now, reason.trim());
    }

    private void transitionTo(OrderStatus next, UUID actorId,
                              Instant now, String reason) {
        Objects.requireNonNull(next, "next");
        Objects.requireNonNull(actorId, "actorId");
        Objects.requireNonNull(now, "now");
        if (!isAllowed(status, next)) {
            throw new IllegalStateException(
                    "Transition is not allowed: " + status + " -> " + next);
        }
        history.add(new StatusChange(status, next, now, actorId, reason));
        status = next;
    }

    private boolean isAllowed(OrderStatus current, OrderStatus next) {
        return switch (current) {
            case DRAFT -> next == OrderStatus.PLACED
                    || next == OrderStatus.CANCELLED;
            case PLACED -> next == OrderStatus.FULFILLING
                    || next == OrderStatus.CANCELLED
                    || next == OrderStatus.EXPIRED;
            case FULFILLING -> next == OrderStatus.COMPLETED;
            case COMPLETED, CANCELLED, EXPIRED -> false;
        };
    }

    private void requireStatus(OrderStatus expected) {
        if (status != expected) {
            throw new IllegalStateException(
                    "Expected " + expected + " but was " + status);
        }
    }

    public OrderStatus status() {
        return status;
    }

    public List<StatusChange> history() {
        return List.copyOf(history);
    }
}
```

The example focuses on protecting state transitions. `OrderLine` types and persistence are omitted. An `expire()` method can be added to allow expiration only while the order is still `PLACED` and overdue; current time should be passed in from the application layer via `Clock` for testability.

In a real system, consider how to persist history durably. The in-memory `history` list on the aggregate is only illustrative. If history is an audit requirement or needs long-term querying, state transition records must be saved in the same transaction as the state change or through a reliable outbox/audit mechanism.

### Do not allow state transitions via setters

A setter like `setStatus(OrderStatus status)` lets callers bypass the meaning and conditions of the action. If there is a special administrative behavior allowing state adjustments, give it an explicit name such as `reopenAfterReview()` or `restoreFromSuspension()`, and protect permissions, reason, conditions, and change history.

Do not create a public `transitionTo()` method accepting any status if it enables callers to request arbitrary transitions. A generic transition helper can be a private detail called by business behaviors after validation.

## Ending the business lifecycle

### Ending does not only mean deleting

An object can cease active operation in several ways:

- **Completed:** work finished according to business criteria.
- **Cancelled:** work aborted before completion.
- **Expired:** right or request became invalid due to deadline.
- **Closed:** account, contract, or record closed per a business decision.
- **Archived:** data moved out of regular operational areas yet retained for lookup per policy.
- **Deleted:** data removed according to retention rules and applicable obligations.

These states are not interchangeable. A completed order is a business outcome; a cancelled order is a different outcome; archiving is a data management approach; deletion is a data lifecycle operation. An order can be `COMPLETED` and months later moved to archive storage while its business state remains `COMPLETED`.

### Ending behaviors should record reason and timestamp

For high-impact actions, record data that explains the decision:

- Start and end timestamps.
- Initiating actor or system.
- Reason or reason code.
- Before and after states.
- Reference to the related request or evidence.
- Version or command ID if operation tracing is needed.

Not every data type needs all fields above. Determine audit, customer support, reconciliation, and operational requirements before deciding on the history schema.

### Cancellation, closing, and expiration behaviors

Cancellation is a business action, often requiring a reason and potentially triggering compensating steps. For instance, cancelling an order with reserved goods may require releasing inventory; cancelling a paid order may require creating a refund request. Do not simply change `status = CANCELLED` and consider the entire workflow finished.

Closing an account may require checking balances, pending transactions, access rights, and remaining obligations. Expiration can be triggered by a scheduler, yet the scheduler is only a technical driver; the aggregate still needs to verify the deadline and current state before transitioning.

Termination commands should be safe when resent. If a cancellation request has already been processed, a repeat request can return the current result or an idempotent outcome per the use case contract. If a repeat request could create a second refund or release resources twice, use a command ID/idempotency key and control side effects.

## Storing history: current state and the past

### Current state does not tell the whole story

A `status` column only reveals the current state. If you need to answer "when was the order cancelled?", "who moved the order into processing?", or "why was the account closed?", the system needs change history or an audit trail.

A state history table might have this structure:

```sql
CREATE TABLE order_status_history (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    sequence_no BIGINT NOT NULL,
    from_status VARCHAR(30),
    to_status VARCHAR(30) NOT NULL,
    changed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    actor_id UUID,
    reason TEXT,
    command_id UUID,
    CONSTRAINT uq_order_status_sequence
        UNIQUE (order_id, sequence_no)
);
```

This is a SQL example using PostgreSQL syntax. `from_status` can be null for the initial creation; if you want to require a source status, you can record a dedicated creation event row. `sequence_no` helps order changes within an order even if two timestamps share the same resolution. `changed_at` stores the business timestamp recorded according to system convention.

### Writing state and history in the same transaction

If updating `orders.status` succeeds while inserting history fails, current state and history will contradict each other. Conversely, history could record a transition that never committed. If both belong to the same storage boundary, write them in the same transaction:

```java
@Transactional
public void cancelOrder(CancelOrderCommand command) {
    Order order = orderRepository.get(command.orderId());
    order.cancel(command.actorId(), clock.instant(), command.reason());
    orderRepository.save(order);
    statusHistoryRepository.append(order.historyChanges());
}
```

The code is a sketch illustrating the concept; the way new changes are retrieved must avoid rewriting the entire history on every save. You can use a change set, domain events generated inside the aggregate, or appropriate persistence mapping. If history is saved within the same aggregate table/transaction, the repository can handle writing related changes. If writing to another system, use an outbox or delivery guarantee mechanism.

### Distinguishing four types of information

| Concept | Purpose | Example |
|---|---|---|
| Current state | Know where the object currently sits in its lifecycle | `Order.status = FULFILLING` |
| State transition history | Know state changes and their context | `PLACED -> FULFILLING`, timestamp, actor, reason |
| Audit log | Record who performed what action on data/system for traceability | Administrator modified account information |
| Domain event | Express meaningful occurrences so the model or other components react | `OrderPlaced`, `OrderCancelled` |

These concepts can share a data source, yet they are not synonymous. Domain events are typically named after what happened and carry domain meaning; audit logs can also record technical or access operations; state history focuses on the sequence of states. Do not rely on standard application logs as the sole source of business history if logs can rotate, lack structure, or lack retention guarantees.

### Domain Event does not equal Event Sourcing

An aggregate can emit `OrderCancelled` to announce that cancellation occurred while saving current state in the `orders` table. History can be stored in a separate audit table. This is using domain events in a conventional architecture, not Event Sourcing.

In **Event Sourcing**, the sequence of events is the primary data source used to rebuild aggregate state. This approach provides historical reconstruction and time-travel analysis, yet requires managing event schemas, versioning, projections, snapshots, replay, and sensitive data handling. Do not choose Event Sourcing merely because you need to store state transition history; a history or audit table is usually simpler.

## Archive, soft delete, and physical deletion

### Archive: moving data out of regular operations

Archiving is typically used when data is rarely accessed in daily workflows but is still needed for lookup, reconciliation, or reporting. Data can be moved to an archive table, separate schema, older partition, or dedicated archive store.

Before archiving, determine:

- When is data eligible for archiving?
- Which relationships must be preserved to look up the record?
- Is historical access needed in the same UI or via a separate tool?
- What is the procedure for restoring or exporting data on request?
- How are indexes, partitions, and access permissions managed?

Archiving does not necessarily change business state. An expired contract can be archived while keeping its `EXPIRED` state and all related history.

### Soft delete: marking no longer visible or active

Soft delete typically adds a flag or timestamp like `deleted_at` or `is_deleted` so the application hides the record from standard queries. It is useful when recovery is needed or to avoid immediately deleting related data.

However, soft delete is not data deletion. The record still exists, may still contain personal or sensitive data, and still needs protection under access/retention policies. Unique constraints, foreign keys, and queries must be designed to handle records marked as deleted. Do not use soft delete in place of business states like `CANCELLED` or `CLOSED`.

### Physical deletion and anonymization

Physical deletion removes data from primary storage, though copies may still remain in backups, logs, replicas, or downstream systems. A clear process is needed to define deletion scope and when copies expire per policy.

Anonymization alters or removes personally identifiable information while retaining the portion of data needed for statistics or business history. This is not always equivalent to deletion; if data can still be linked back to identify an individual, it is not truly anonymized for the intended purpose. Pseudonymization or separating identifying details from transaction data may be required.

Retention and deletion must follow processing purposes, legal obligations, contracts, and organizational policies. Do not invent a universal retention period for all data types. Clarify with authorized stakeholders and keep only necessary data for the permitted duration.

### Comparing options

| Approach | Data remains in operational system? | Queryable? | Primary purpose |
|---|---|---|---|
| Keep terminal state | Yes | Yes | Record business outcome |
| Archive | May move to separate storage area | Yes, via archive access flow | Reduce active data load while preserving history |
| Soft delete | Yes, usually hidden from default queries | Yes, with appropriate permissions and queries | Mark as no longer displayed/active |
| Anonymization | Keeps data with identifiers removed | Possibly, depending on purpose | Retain analytical value while reducing identifiability |
| Physical deletion | Record removed from primary store | Not via standard flow; copies may remain per policy | Remove data once eligible |

## Lifecycle and history design process

### Step 1: Identify starting and ending points

Ask which action creates the object, when it takes effect, and which conditions end its lifecycle. Distinguish successful completion, cancellation, expiration, closing, and revocation if they carry different meanings.

### Step 2: List meaningful states

Only create states that help the business make decisions or express a real stage. If two states do not differ in allowed actions, responsibilities, or outcomes, evaluate whether separating them is necessary. If one field mixes multiple dimensions like order status and payment status, consider separate models.

### Step 3: Map transitions and conditions

For each pair of states, document the action, actor, preconditions, required data, post-state, and side outcomes. Also ask about failure cases, duplicate commands, and late requests.

### Step 4: Place behaviors on the Aggregate Root

Create methods expressing intent such as `place`, `cancel`, `close`, or `expire`. The root validates source state and invariants. Do not expose arbitrary state setters.

### Step 5: Determine history to keep

Ask who needs to know what happened, why, and for how long. Distinguish needs for auditing, state history, domain events, reporting, and state reconstruction. Choose storage structures aligned with real goals.

### Step 6: Define data end-of-life policy

After business activity ends, where will data continue to be accessed? Are archive, soft delete, anonymization, or physical deletion needed? Which relationships and copies are affected? Who has approval authority?

### Step 7: Check concurrency and operations

Two concurrent transition commands may read the same source state. Use version/optimistic locking, appropriate locks, or conditional updates so only one transition succeeds. Define retry handling, idempotency, outbox, alerting, and reconciliation.

## Concurrency during state transitions

Suppose two staff members cancel an order simultaneously, or one cancels while another process begins delivery. Both may load `Order` in the `PLACED` state and then each executes a different behavior. Without concurrency control, the later change can overwrite the earlier one or history will mismatch the final state.

A common approach is optimistic locking with a version:

```java
@Entity
public class OrderRecord {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Version
    private long version;
}
```

When two transactions both read version 7, only the first transaction updates successfully and increments version to 8. The other transaction cannot update against version 7 and receives a conflict error. The application reloads state and decides whether to return an error, retry, or confirm that the action has already been performed.

If two identical commands are resent, an idempotency key or command ID helps detect duplicate requests. If two different commands compete, business rules must decide which action is permitted. Do not automatically retry a `cancel` command after an order has transitioned to `FULFILLING` if policy forbids cancellation at that stage.

State history needs to be written in the same transaction as the aggregate update or via a consistency-guaranteeing mechanism. If publishing events to a message broker, a Transactional Outbox prevents the situation where state commits while the event is lost. Consumers also need to be idempotent because messages may be redelivered.

## Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Allowing arbitrary `setStatus()` | Can bypass business conditions and steps | Use named state-transitioning behaviors |
| Creating too many technical states | Hard-to-understand model mixing internal and business states | Keep only states meaningful to domain decisions |
| Using one status field for multiple lifecycles | Cannot express independent processes | Separate order, payment, and delivery states when needed |
| Storing only current state | Cannot explain who changed it and why | Store appropriate history/audit records |
| Confusing domain event with audit log | Missing traceability info or events bloated with technical data | Define distinct purposes and schemas |
| Thinking history requires Event Sourcing | Adds unnecessary complexity | Consider history or audit tables first |
| Cancelling merely by changing status | Fails to release inventory, handle funds, or related obligations | Model the cancellation workflow and compensating steps |
| Treating archive or soft delete as deletion | Data still exists but is unmanaged | Define access, retention, and deletion policies |
| Writing state and history in two independent transactions | Two sources can contradict | Write in the same transaction or use an outbox |
| Not controlling concurrent transitions | Two actions can overwrite or produce wrong history | Use version, locks, or conditional updates |
| Failing to define retention policies | Keeping too long or deleting too early | Confirm purpose, obligations, and retention limits with data owners |

## Lifecycle review checklist

Before finalizing the model, verify:

- [ ] Starting point, initial state, and terminal states are clearly defined.
- [ ] Each transition has a valid action and conditions.
- [ ] Aggregate Root protects source state and invariants before transitioning.
- [ ] No public setters allow arbitrary state changes.
- [ ] Cancellation, expiration, closing, reopening, or reversal cases are clearly described.
- [ ] Independent lifecycles such as order, payment, and delivery are not arbitrarily merged.
- [ ] History records timestamp, actor, before/after state, and reason as required.
- [ ] State and history are persisted consistently.
- [ ] Domain event, audit log, and Event Sourcing are distinguished for their proper purposes.
- [ ] Archive, soft delete, anonymization, and physical deletion policies are defined.
- [ ] Retention periods and access permissions are confirmed with data owners.
- [ ] Concurrent state transitions have version, locks, or equivalent mechanisms.
- [ ] Repeated commands, retries, and duplicate messages do not cause repeated side effects.

## Conclusion

The lifecycle of an entity or aggregate should be modeled with meaningful states and controlled transition behaviors. The Aggregate Root protects transition conditions, while history explains the change process and supports auditing, operations, or reconciliation. At end of life, distinguish business outcomes from archiving, soft deletion, anonymization, and physical deletion. Combining the domain model, consistent history persistence, and concurrency control enables the system to maintain both accurate current state and a trustworthy trail of what happened.

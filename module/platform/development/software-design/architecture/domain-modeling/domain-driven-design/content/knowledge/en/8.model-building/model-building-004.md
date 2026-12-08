# Modeling State and Valid Transitions

In Domain-Driven Design (DDD), a domain object often has a lifecycle: it is created, goes through a series of actions, and eventually reaches a terminal state. Not every action is valid at every moment. A draft order can be edited, whereas a shipped order cannot revert to draft; a refund request can only be accepted when the transaction meets specific conditions.

State modeling makes that lifecycle explicit. The model must identify business-meaningful states, which actions are allowed in each state, preconditions for transitioning, and which events are recorded after a successful transition. When rules are placed in the right spot, the system prevents invalid states and helps readers understand domain behavior directly from the code.

## 1. What Does State Represent?

State describes the current condition of an object or process from a business perspective. It indicates which stage the object is currently in and which actions can occur next.

For example, an order may pass through these states:

- `DRAFT`: the order is being prepared and can still be edited.
- `PENDING_CONFIRMATION`: the order has been submitted and is waiting for confirmation conditions to complete.
- `CONFIRMED`: the order has been confirmed.
- `FULFILLED`: fulfillment and delivery of the order are complete.
- `CANCELLED`: the order has been cancelled.

State differs from descriptive data. `customerName`, `shippingAddress`, or `createdAt` are attributes of the order, not necessarily lifecycle states. `OrderStatus` is significant because it determines which actions are allowed and which rules apply.

States also need clear definitions. For example, `CONFIRMED` might mean the order passed quote validation, inventory has been reserved, and payment has been authorized. If each team interprets this status differently, even clear names fail to create a consistent model.

## 2. Distinguishing State, Action, and Event

These three concepts often appear together yet serve distinct roles:

| Concept | Meaning | Example |
| --- | --- | --- |
| State | Current condition of the object | `PENDING_CONFIRMATION` |
| Command / Action | Request to perform an action that may change state | `ConfirmOrder` |
| Domain Event | Business occurrence that has happened after an action succeeds | `OrderConfirmed` |

For example, `ConfirmOrder` is a request to confirm an order. If the quote has expired or payment has not been authorized, the request can be rejected and the state remains `PENDING_CONFIRMATION`. Only when conditions are met and the order genuinely transitions to `CONFIRMED` does the system record `OrderConfirmed`.

Do not emit a success event as soon as a command is received. Doing so misleads other components into believing a change occurred even though the operation may fail.

## 3. Finding States from the Business Lifecycle

Do not start by listing enum values that developers think might be needed. Discover states from real workflows and how business staff describe the object.

For each stage, ask:

1. What do business participants call this situation?
2. What happened for the object to enter this situation?
3. Which actions are allowed and which actions are forbidden?
4. Which person or system is authorized to perform the next action?
5. Which conditions must be true before moving to another stage?
6. Can it revert to a previous state? If so, under what conditions?
7. Does this state end the lifecycle, or is it an intermediate step?

For instance, “submitted order” and “confirmed order” may sound similar, yet they are two distinct stages. A submitted order might still be waiting for checks or payment. Collapsing them into `ACTIVE` makes it hard for the system to express allowed actions accurately.

A state should reflect a distinction meaningful to the business. Avoid creating separate states for every technical step like `VALIDATING`, `SAVING`, or `SENDING_HTTP_REQUEST` unless business users need to recognize and act upon that condition.

## 4. Defining Valid Transitions

A state transition occurs when an object moves from its current state to a new state after an action is accepted and required conditions are satisfied.

For the order example, a transition table might look like:

| Current State | Action | Condition | Next State |
| --- | --- | --- | --- |
| `DRAFT` | `submit` | At least one line, valid quote, inventory reserved | `PENDING_CONFIRMATION` |
| `DRAFT` | `cancel` | Authorized person requests cancelling the draft | `CANCELLED` |
| `PENDING_CONFIRMATION` | `confirm` | Payment authorized and reservation still valid | `CONFIRMED` |
| `PENDING_CONFIRMATION` | `cancel` | Order has not yet been confirmed | `CANCELLED` |
| `CONFIRMED` | `markFulfilled` | Order fulfillment is complete | `FULFILLED` |

Transitions absent from the table are rejected. For example, you cannot call `confirm` on a `DRAFT` order, cannot edit lines after the order has been submitted, and cannot transition a `CANCELLED` order to `FULFILLED`.

A diagram helps visualize the lifecycle and terminal states:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_CONFIRMATION: submit
    DRAFT --> CANCELLED: cancel
    PENDING_CONFIRMATION --> CONFIRMED: confirm
    PENDING_CONFIRMATION --> CANCELLED: cancel
    CONFIRMED --> FULFILLED: markFulfilled
    FULFILLED --> [*]
    CANCELLED --> [*]
```

This model illustrates one specific workflow. If the business allows cancelling after confirmation, further discovery is needed regarding conditions, cancellation fees, delivery status, and compensating actions. Never add a `CONFIRMED -> CANCELLED` arrow on your own before knowing those rules.

## 5. Protecting Transitions in the Domain Model

The object or aggregate owning the state should verify transition conditions before changing state. Avoid letting multiple controllers or services assign `status` directly, as each place may apply different rules.

Condensed Java example:

```java
public enum OrderStatus {
    DRAFT,
    PENDING_CONFIRMATION,
    CONFIRMED,
    FULFILLED,
    CANCELLED
}
```

The `Order` aggregate controls actions that alter its lifecycle:

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;
    private QuoteId quoteId;
    private ReservationId reservationId;
    private PaymentAuthorizationId paymentAuthorizationId;

    public Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
    }

    public void addLine(OrderLine line) {
        requireStatus(OrderStatus.DRAFT);
        lines.add(Objects.requireNonNull(line));
    }

    public void submit(Quote quote, InventoryReservation reservation, Instant now) {
        requireStatus(OrderStatus.DRAFT);

        if (lines.isEmpty()) {
            throw new OrderCannotBeSubmitted("Order must contain at least one line");
        }
        if (!quote.isValidAt(now)) {
            throw new OrderCannotBeSubmitted("Quote has expired");
        }
        if (!reservation.isHeldFor(id)) {
            throw new OrderCannotBeSubmitted("Inventory is not reserved for this order");
        }

        quoteId = quote.id();
        reservationId = reservation.id();
        status = OrderStatus.PENDING_CONFIRMATION;
        registerEvent(new OrderSubmitted(id, quoteId, reservationId, now));
    }

    public void confirm(
        PaymentAuthorization payment,
        InventoryReservation reservation,
        Instant now
    ) {
        requireStatus(OrderStatus.PENDING_CONFIRMATION);

        if (!reservation.isHeldFor(id)) {
            throw new OrderCannotBeConfirmed("Inventory reservation is no longer valid");
        }
        if (!payment.isAuthorizedFor(id)) {
            throw new OrderCannotBeConfirmed("Payment is not authorized for this order");
        }

        paymentAuthorizationId = payment.id();
        status = OrderStatus.CONFIRMED;
        registerEvent(new OrderConfirmed(id, paymentAuthorizationId, now));
    }

    public void cancel(CancellationReason reason, Instant now) {
        if (status != OrderStatus.DRAFT && status != OrderStatus.PENDING_CONFIRMATION) {
            throw new OrderCannotBeCancelled("Order can no longer be cancelled at this stage");
        }

        status = OrderStatus.CANCELLED;
        registerEvent(new OrderCancelled(id, reason, now));
    }

    public void markFulfilled(Shipment shipment, Instant now) {
        requireStatus(OrderStatus.CONFIRMED);

        if (!shipment.isFor(id)) {
            throw new IllegalArgumentException("Shipment belongs to another order");
        }

        status = OrderStatus.FULFILLED;
        registerEvent(new OrderFulfilled(id, shipment.id(), now));
    }

    private void requireStatus(OrderStatus expected) {
        if (status != expected) {
            throw new InvalidOrderTransition(status, expected);
        }
    }

    private void registerEvent(DomainEvent event) {
        // Store domain event for the application layer to publish after the aggregate is saved.
    }
}
```

The snippet is condensed to focus on state transitions; imports and supporting type definitions are omitted. Types like `Quote`, `InventoryReservation`, `PaymentAuthorization`, `Shipment`, and the events represent simplified domain concepts or contracts. In real systems, data from other bounded contexts is typically passed via integration contracts; an aggregate should not directly access another context's repository or database.

The key point in the example is the absence of a public setter for `status`. The methods `submit`, `confirm`, `cancel`, and `markFulfilled` express business actions and enforce transition rules.

## 6. Invariants Must Hold Before and After Transitions

A valid state is more than an enum value. An object must also satisfy invariants involving its data and relationships among attributes.

For example:

- A `DRAFT` order can be edited; a submitted order no longer allows direct modification of order lines.
- A `PENDING_CONFIRMATION` order must have a valid quote and reservation.
- A `CONFIRMED` order must be linked to a valid payment authorization result per workflow rules.
- A `FULFILLED` order must have corresponding fulfillment or delivery evidence.
- A `CANCELLED` order cannot continue with actions intended for active orders.

A transition must guarantee three things:

1. The current state allows the action.
2. The business conditions for the action are satisfied.
3. The new state and associated data together form a valid condition.

Do not update the status first and check the remaining conditions afterward. If a check fails, the object could be persisted in a half-updated state. Check preconditions first, then update related attributes together in one consistent operation.

## 7. Terminal States and Compensating Actions

Some states end an object's lifecycle. In the example, `FULFILLED` and `CANCELLED` are terminal states: normal actions like editing, confirming, or shipping again are no longer valid.

However, a terminal state does not mean the business can do nothing further. A delivered order can trigger a return or refund request. Those activities usually have their own lifecycles—such as `ReturnRequest` or `Refund`—rather than rolling the order back to an earlier state.

Similarly, cancelling an order after payment has been authorized may require releasing the reservation or voiding the payment authorization. These actions can be coordinated via policies or a process manager. Cancelling the order and completing compensation are two distinct events that should be tracked separately.

## 8. Avoid Using Too Many Booleans Instead of Explicit State

A design using multiple booleans can create invalid combinations:

```java
boolean isSubmitted;
boolean isConfirmed;
boolean isCancelled;
boolean isFulfilled;
```

Four booleans yield $2^4 = 16$ combinations, whereas the business allows only a handful of valid situations. For instance, `isCancelled = true` alongside `isFulfilled = true` may make no sense.

An explicit enum or state type constrains the value space and makes valid transitions clearer:

```java
OrderStatus status;
```

However, not every boolean attribute needs to become a state machine. `isGiftWrapped` may be an independent option rather than a lifecycle stage of the order. Only combine attributes into a state when they describe one shared lifecycle and have mutually exclusive combinations.

## 9. When There Are Multiple Independent State Dimensions

A large object or process may have multiple distinct state dimensions. An order has order-processing state, payment state, and fulfillment state. Packing all of them into a single enum like `PAID_RESERVED_CONFIRMED` causes state combinations to explode rapidly and becomes hard to maintain.

For example:

| State Dimension | Sample Values |
| --- | --- |
| Order lifecycle | `DRAFT`, `PENDING_CONFIRMATION`, `CONFIRMED`, `CANCELLED` |
| Payment lifecycle | `NOT_STARTED`, `AUTHORIZED`, `CAPTURED`, `REFUNDED`, `DECLINED` |
| Fulfillment lifecycle | `NOT_STARTED`, `PICKING`, `PACKED`, `SHIPPED`, `DELIVERED` |

These dimensions may belong to different bounded contexts and be linked by identifiers, contracts, or events. Order Management should not own the entire payment status lifecycle if the Payment context is responsible for transactions. Likewise, shipping statuses can belong to Fulfillment.

If state dimensions have dependencies among them, express those dependencies through policies or coordination rules. For example, an order is confirmed only when payment is authorized and the reservation remains valid. There is no need for a giant enum representing every combination.

## 10. Choosing Enum, State Pattern, or Another Model?

For lifecycles with a finite set of states and relatively straightforward transition rules, an enum paired with business methods is usually clear enough. Each method checks the current state and preconditions before applying changes.

The State pattern can be useful when each state has substantially different behaviors, transition logic is complex, and cramming every conditional into one class hurts readability. Each state can then be represented by a separate object exposing only valid behaviors.

Do not adopt the State pattern simply because an object has a few states. Many state classes can increase complexity and force readers to trace through multiple files to understand a single transition. Start with a simple model, and split out state behaviors only when differences across states become genuinely significant.

## 11. Concurrency, Duplicate Commands, and Consistency

In multi-user applications or distributed systems, two commands can target the same object simultaneously. For example, a cancellation request and a confirmation request may arrive almost at the same time.

In-memory state checks are necessary but insufficient. When persisting data, the system needs consistency safeguards such as optimistic locking with an aggregate version or appropriate transactions. If a command was evaluated against a stale version, saving must detect the conflict so the application can reload and re-evaluate the action.

In addition, messages or commands can be delivered more than once. Identify which actions can be made idempotent, use command IDs or idempotency keys where appropriate, and avoid emitting duplicate domain events for an already completed transition. A retried request must never accidentally confirm or charge an order twice.

## 12. Testing State Machines

Once states and transitions are clearly specified, tests can be built directly from the transition table rather than testing only a few happy paths.

Verify that:

- Every valid transition moves the object to the exact expected new state.
- Every invalid transition is rejected and leaves data unchanged.
- Unmet preconditions do not emit success events.
- Events are recorded only after a valid transition.
- Terminal states reject actions incompatible with the lifecycle.
- Duplicate or concurrent commands do not violate invariants.

Sample test cases:

| Initial State | Action | Expected Outcome |
| --- | --- | --- |
| `DRAFT` | `submit` with valid data | `PENDING_CONFIRMATION` and `OrderSubmitted` emitted |
| `DRAFT` | `confirm` | Rejected, state remains `DRAFT` |
| `PENDING_CONFIRMATION` | `confirm` when payment is not authorized | Rejected, no `OrderConfirmed` emitted |
| `PENDING_CONFIRMATION` | `cancel` | `CANCELLED` and `OrderCancelled` emitted |
| `CONFIRMED` | `markFulfilled` with valid shipment | `FULFILLED` and `OrderFulfilled` emitted |
| `CANCELLED` | `submit` or `confirm` | Rejected, state remains `CANCELLED` |

With a small state space, every state-and-action pair can be checked. With large workflows, prioritize critical transitions, high-impact invariants, and branches that have caused real bugs.

## 13. Common Mistakes When Modeling State

**Allowing arbitrary state updates.** Public setters like `setStatus()` let callers bypass rules anywhere. Provide business methods that check preconditions.

**Using overly generic states.** `ACTIVE`, `INACTIVE`, or `PROCESSING` can hide distinct stages. Use terms that express distinctions the business cares about.

**Creating states for technical details.** Steps like `CALLING_PROVIDER` or `SAVING_DATABASE` usually belong to internal execution unless they carry business meaning and a lifecycle the business needs to track.

**Using booleans for a multi-stage lifecycle.** Multiple independent flags easily yield invalid combinations. Use an explicit state when values represent mutually exclusive stages.

**Merging multiple state dimensions.** Order, payment, and delivery statuses may belong to separate responsibilities. Keep them in their respective owning models and coordinate via explicit rules.

**Emitting events before a transition succeeds.** Consumers will receive an untrue fact. Record events after conditions and state changes are confirmed; external publishing must be coordinated consistently with persistence.

**Ignoring duplicate or concurrent commands.** Two requests can both pass validation if the system relies only on in-memory state. Protect at the persistence boundary and design appropriate idempotency.

## 14. Process for Building a State Model

Apply these steps to an entity or aggregate:

1. **Choose the object and lifecycle scope:** identify which object needs state management and which context owns it.
2. **Gather business terminology:** ask domain experts what they call each stage and the outcomes of actions.
3. **List meaningful states:** define each state using verifiable conditions.
4. **List actions:** record commands or actions that can change the object.
5. **Build a transition table:** specify current state, action, preconditions, and next state.
6. **Document invariants:** state what must always hold true before and after each transition.
7. **Identify events:** choose domain events reflecting facts that actually happened.
8. **Handle terminal states and compensation:** clarify actions allowed after the main lifecycle ends.
9. **Check concurrency and duplicates:** define how conflicts, duplicate messages, and out-of-order commands are handled.
10. **Write tests:** test both allowed transitions and forbidden transitions.

## 15. Principles to Remember

A good state model describes a lifecycle recognized by the business, constrains allowed actions, and protects key invariants. Discover states from real workflows, construct a transition table, place rules in the model owning the state, and record events only when a change actually occurs.

Keep each state dimension within its rightful responsibility, handle duplicate and concurrent commands at the persistence boundary, and test both valid paths and paths that must be rejected. The goal is to ensure software state always reflects a meaningful, explainable business condition.

# Modeling Lifecycles and Explicit State Transitions

In a software system, many operations are valid only at a specific point in an object's lifecycle. An order can be shipped only after it is confirmed; a payment can be refunded only after it has been captured; a reservation can be released only while it is still active; a request can be closed only after it has been processed or rejected.

If preconditions about operation ordering exist only in the caller's memory or in scattered conditional statements, components become coupled across time. Callers must know which method to invoke first, how long to wait, when to retry, and which state permits the next step. This is a form of **temporal coupling**.

Modeling lifecycles and explicit state transitions brings these rules into the contract. The object or component that owns the lifecycle publishes valid states, transition conditions, side effects, and outcomes. Collaborators can rely on explicit states and events instead of guessing internal sequencing.

This lesson explains how to model lifecycles with state machines, design guarded transitions, protect invariants, handle timeouts and expiration, coordinate asynchronous operations, control duplicate requests and concurrent updates, and test both valid and invalid paths.

## 1. What Is a Lifecycle?

A lifecycle describes the stages an object, workflow, or resource passes through from creation until completion, cancellation, or expiration. Each stage indicates what the system knows about the object and which actions remain permitted.

Examples:

- An order is created, awaiting payment, confirmed, being fulfilled, shipped, and completed.
- A payment is initiated, pending authorization, authorized, captured, and partially or fully refunded.
- A reservation is created, active, confirmed, released, or expired.
- A login session is created, active, expired, or revoked.
- A background job is scheduled, queued, running, completed, failed, or cancelled.

A lifecycle is more than a `status` column in a database. It encompasses:

- the set of states the object can occupy;
- the conditions for moving from one state to another;
- the actions allowed in each state;
- the actors authorized to request transitions;
- the timing and events that trigger transitions;
- the side effects to execute;
- how errors, timeouts, retries, and contention are handled;
- the conditions for terminating or archiving the object.

### 1.1. Why Model Lifecycles Explicitly?

If a lifecycle is not represented explicitly, callers often have to memorize the sequence:

~~~python
order.create()
payment.authorize()
inventory.reserve()
order.confirm()
shipping.create_label()
~~~

This snippet may run in a simple happy path, yet critical questions remain unanswered:

- If payment is declined, should an inventory reservation still be created?
- If reservation fails after payment was authorized, how is it handled?
- If the request times out after the provider has already processed it, may it be resent?
- If the user cancels the order while confirmation is underway, which transition wins?
- If the same command is sent twice, does it create two orders or two payments?
- If one step completes and the next fails, what state is the workflow in?

An explicit lifecycle model answers these questions with testable rules rather than leaving each caller to decide on its own.

### 1.2. Object Lifecycle vs. Process Lifecycle

These two scopes are related but not identical:

- **Object lifecycle:** the valid states of an entity or aggregate, such as `Order` moving from `PENDING_PAYMENT` to `CONFIRMED`.
- **Process lifecycle:** the progress of coordinating multiple components, such as checkout involving inventory reservation, payment, order confirmation, and shipping label creation.

An `Order` may be `CONFIRMED` while the process of sending a confirmation email is still pending. Avoid cramming every subsystem's state into a single `status` field on `Order`.

Assign clear ownership for each lifecycle. `Order` owns order state; `Payment` owns payment state; `Inventory` owns reservations; a workflow or process manager can coordinate multi-step progress.

## 2. How Temporal Coupling Emerges

Temporal coupling occurs when an operation can only be called after another operation or within a particular time window, yet that requirement is not expressed explicitly in the contract.

### 2.1. Call-Order Dependency

For example, a class requires callers to invoke `initialize` before `execute`:

~~~python
processor = PaymentProcessor()
processor.configure(credentials)
processor.load_order(order_id)
processor.authorize()
processor.capture()
~~~

If `authorize` is called before `load_order`, the class may error or misbehave. Individual method signatures do not express the preparatory state they require. Callers must know an implicit sequence.

This dependency can be reduced by:

- accepting required data directly in constructors or commands;
- providing a high-level operation that performs the required sequence;
- modeling states and validating transitions;
- using distinct types for different stages where appropriate;
- returning explicit results so callers know the next valid step.

### 2.2. Timing Dependency

Example:

~~~python
reservation = inventory.reserve(sku, quantity)
sleep(2)
order.confirm()
~~~

The caller assumes waiting two seconds is enough for the reservation operation to finish. This is a fragile assumption because network latency, system load, and implementations can change.

The contract should return a queryable result or identifier, emit a completion event, or expose a wait operation with an explicit timeout. Callers should not rely on a fixed sleep duration to guess state.

### 2.3. Implicit-State Dependency

A class might have multiple booleans:

~~~python
class Order:
    is_paid = False
    is_cancelled = False
    is_shipped = False
    is_refunded = False
~~~

Flags can produce contradictory combinations: `is_cancelled` and `is_shipped` both true; `is_refunded` true when money was never captured; or `is_paid` and `is_refunded` both false while the order is marked completed.

An explicit state or categorized state model prevents nonsensical combinations. If multiple dimensions are genuinely independent, model them as separate state machines instead of forcing everything into one giant enum.

### 2.4. Dependency on Callers Remembering Cleanup

Example:

~~~python
lock = repository.acquire_lock(resource_id)
try:
    perform_work()
finally:
    repository.release_lock(lock)
~~~

If every caller must remember to release the lock, an error branch or early return can leave the resource locked for a long time. Context managers, transaction scopes, or resource-lifecycle abstractions can guarantee cleanup.

Not every form of temporal coupling is solved by a state machine. Some cases call for scoped resource management, transactions, cancellation, or async constructs. What matters is bringing ordering and timing requirements into a visible, verifiable contract.

## 3. State Machines: Modeling States and Transitions

A state machine consists of finite states and permitted transitions between them. A transition is typically described by:

- current state;
- triggering event or command;
- guard condition;
- action to execute;
- target state;
- output or emitted event.

A transition can be expressed as:

\[
(S_{current}, E, G) \rightarrow (S_{next}, A)
\]

Where:

- \(S_{current}\): the current state;
- \(E\): the event or command;
- \(G\): the condition that must hold;
- \(S_{next}\): the next state;
- \(A\): the action or side effect to perform.

### 3.1. Order Lifecycle Example

A simplified model:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> CONFIRMED: PaymentCaptured
    PENDING_PAYMENT --> CANCELLED: CancelRequested
    PENDING_PAYMENT --> PAYMENT_FAILED: PaymentDeclined
    PAYMENT_FAILED --> PENDING_PAYMENT: RetryPaymentAllowed
    CONFIRMED --> FULFILLING: FulfillmentStarted
    FULFILLING --> SHIPPED: ShipmentDispatched
    SHIPPED --> COMPLETED: DeliveryConfirmed
    CONFIRMED --> CANCEL_REQUESTED: CancelRequested
    FULFILLING --> CANCEL_REQUESTED: CancelRequested
    CANCEL_REQUESTED --> CANCELLED: CancellationCompleted
    COMPLETED --> [*]
    CANCELLED --> [*]
~~~

This is an illustrative model. Real workflows may need additional states such as `PARTIALLY_FULFILLED`, `RETURN_REQUESTED`, or `REFUND_PENDING`. Avoid adding states merely to mirror every internal technical step; states should represent facts meaningful to the owner and callers.

### 3.2. Valid and Invalid Transitions

A `PENDING_PAYMENT` order can be confirmed once payment has been captured according to policy. A `CANCELLED` order must not revert to `CONFIRMED` simply because a stale webhook arrives late.

Example transition table:

| Current state | Command/event | Guard condition | Target state |
|---|---|---|---|
| PENDING_PAYMENT | PaymentCaptured | Payment matches the order | CONFIRMED |
| PENDING_PAYMENT | PaymentDeclined | Payment rejected | PAYMENT_FAILED |
| PENDING_PAYMENT | CancelRequested | No irreversible side effects yet | CANCELLED |
| PAYMENT_FAILED | RetryPayment | Policy permits retry | PENDING_PAYMENT |
| CONFIRMED | FulfillmentStarted | Stock is ready | FULFILLING |
| SHIPPED | DeliveryConfirmed | Valid delivery confirmation exists | COMPLETED |
| CANCELLED | PaymentCaptured | Not accepted automatically | Unchanged; handle exception |

This table is part of the contract. It enables authors, reviewers, and testers to see clearly which paths are permitted.

### 3.3. Terminal States

Certain states indicate that the lifecycle has ended, such as `COMPLETED` or `CANCELLED`. Determine:

- whether that state can ever change again;
- whether compensating actions such as refund or reopen are permitted;
- whether compensating actions create a new lifecycle or alter past history;
- how late-arriving events are recorded or ignored.

Do not erase history to make it look as though a state never occurred. For domains requiring auditability, compensating transitions should be recorded as new actions linked to the prior transaction.

## 4. Choosing Meaningful States

Good states represent a fact that callers can rely on. Overly technical or vague states make contracts hard to understand.

### 4.1. Avoid Generic States

States like `ACTIVE`, `DONE`, `ERROR`, or `PROCESSING` often lack semantic clarity:

- Does `ACTIVE` mean the order is valid, the payment is active, or the account is unlocked?
- Does `DONE` mean accepted, processed, delivered, or reconciled?
- Could `ERROR` mean bad input, provider rejection, or an unknown timeout outcome?
- What process is `PROCESSING` running in, and who owns the next step?

Choose names tied to domain concepts, such as `PAYMENT_AUTHORIZED`, `PAYMENT_CAPTURED`, `AWAITING_FULFILLMENT`, or `DELIVERY_CONFIRMED`.

### 4.2. Do Not Turn Every Operation into a State

State is not an event log. Once an object is `CONFIRMED`, sending a confirmation email is an event or side effect, not necessarily an `EMAIL_SENT` state on `Order` itself.

If email delivery has its own lifecycle, model `NotificationDelivery` separately. That prevents a single `Order` enum from accumulating states owned by unrelated components.

### 4.3. Separate Independent Lifecycles

An order might involve:

- order lifecycle;
- payment lifecycle;
- fulfillment lifecycle;
- shipping lifecycle;
- refund lifecycle.

Do not create a combined enum for every permutation, such as `ORDER_PAID_AND_SHIPPED`, `ORDER_PAID_NOT_SHIPPED`, or `ORDER_REFUNDED_AND_RETURNED`. The number of states grows multiplicatively across dimensions.

Model each lifecycle under its respective owner, then coordinate them using events or an orchestration workflow.

### 4.4. When to Use an Enum vs. Dedicated State Types

An enum works well when:

- the set of states is finite and known;
- all states share the same data structure;
- transitions can be checked via a table or function.

A discriminated union works well when each state carries distinct data. For example, `PAYMENT_CAPTURED` needs `transaction_id`; `PAYMENT_DECLINED` needs `reason`; `PAYMENT_PENDING` might carry `retry_after`.

In either case, data received from external boundaries still requires runtime validation.

## 5. Placing Transitions Where State Is Owned

The component that owns the object must control transitions and invariants for that lifecycle. Callers can send commands or report events, but should not write the `status` field directly.

### 5.1. Do Not Let Callers Set State Arbitrarily

Risky design:

~~~python
order.status = "confirmed"
repository.save(order)
~~~

Callers can bypass payment, inventory, or authorization checks. Another module could write `"cancelled"` after the order has already shipped. State becomes just a string mutable from anywhere.

Instead, expose behavioral methods:

~~~python
order.confirm(payment_confirmation)
~~~

`Order` verifies preconditions and executes the transition. If the current state does not permit confirmation, it rejects the request explicitly.

### 5.2. Encapsulating State

Example:

~~~python
from enum import Enum

class OrderStatus(Enum):
    PENDING_PAYMENT = "pending_payment"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"

class Order:
    def __init__(self, order_id, status=OrderStatus.PENDING_PAYMENT):
        self.order_id = order_id
        self._status = status

    @property
    def status(self):
        return self._status

    def confirm(self, payment):
        if self._status is not OrderStatus.PENDING_PAYMENT:
            raise InvalidOrderTransition(self._status, "confirm")
        if payment.order_id != self.order_id:
            raise PaymentDoesNotMatchOrder()
        if payment.status is not PaymentStatus.CAPTURED:
            raise PaymentNotCaptured()

        self._status = OrderStatus.CONFIRMED

    def cancel(self):
        if self._status is not OrderStatus.PENDING_PAYMENT:
            raise InvalidOrderTransition(self._status, "cancel")
        self._status = OrderStatus.CANCELLED
~~~

This example exposes state through a read-only property and modifies it only through behavior. In a real system, verifying payment and updating `Order` must coordinate with an appropriate transaction or distributed workflow; do not assume two separate systems update atomically just because they are invoked from the same function.

### 5.3. Guards and Invariants

A guard is a condition that must be true for a transition to proceed. An invariant is a condition that must always hold for valid state.

Examples:

- only a paid order may be confirmed;
- only an active reservation may be released via a normal release operation;
- total refunded amount must not exceed captured amount minus prior refunds;
- an expired session cannot be extended by a stale request;
- a cancelled task must not transition to `RUNNING` because a stale worker resumed.

Guards check transition-specific conditions. Invariants protect state across all transitions. Both may be needed.

### 5.4. Do Not Let Adapters Decide Domain Transitions

An adapter can map a provider status to `PaymentCaptured` or `PaymentDeclined`. However, `Order` or `Payment` owns the rule of whether the state may transition.

For example, a webhook adapter verifies signatures and maps the payload. The `Payment` module checks whether the event matches `payment_id`, `amount`, and current state. This keeps lifecycle ownership in the right place.

## 6. Distinguishing Command, Event, and State

These three concepts are frequently conflated:

- **Command:** a request for the system to perform an action, which may be rejected.
- **Event:** a notification that something has already happened, generally treated as a recorded fact.
- **State:** the current derived or stored status of an object.

Example:

| Kind | Example | Meaning |
|---|---|---|
| Command | ConfirmOrder | Request to confirm the order |
| Event | OrderConfirmed | The order has been confirmed |
| State | CONFIRMED | Current state of the order |

### 6.1. Commands Can Be Rejected

`ConfirmOrder` can be rejected if the order is already cancelled, payment is incomplete, or the caller lacks permission. Do not emit `OrderConfirmed` before the transition has actually succeeded.

### 6.2. Events Describe What Happened

`OrderConfirmed` should be emitted only after the confirmed state has been durably persisted according to policy. Other components can subscribe to the event to send emails, update read models, or initiate fulfillment.

### 6.3. State Reflects the Current Outcome

A query might return:

~~~json
{
  "order_id": "ORD-42",
  "status": "confirmed",
  "version": 8
}
~~~

Callers inspect state to know what holds true at read time. Events indicate a change occurred. Commands request a change.

Do not treat an event as an implicit command or assume receiving an event guarantees every consumer's state is already updated.

## 7. Managing Time, Expiration, and Deadlines

Lifecycles often carry time-based conditions: reservations expire, login sessions expire, orders must be paid before a deadline, and jobs must finish before a cutoff.

### 7.1. Represent Meaningful Timestamps

Rather than letting callers calculate:

~~~python
if datetime.now() - reservation.created_at > timedelta(minutes=15):
    reservation.release()
~~~

model `expires_at` or an explicit deadline as part of the contract:

~~~python
reservation.expires_at
~~~

The owner of `Reservation` defines the expiration condition. Callers can read the expiration timestamp for display, yet should not assume a reservation has expired without checking against the authoritative source.

### 7.2. Use a Controlled Clock

A domain object that reads the system clock directly makes testing unpredictable. Supply a `Clock` instead:

~~~python
class Clock(Protocol):
    def now(self) -> datetime:
        ...

class ReservationPolicy:
    def __init__(self, clock: Clock):
        self._clock = clock

    def is_expired(self, reservation):
        return self._clock.now() >= reservation.expires_at
~~~

In production, `SystemClock` returns the current UTC time. In tests, `FakeClock` returns a fixed timestamp or advances time under explicit control.

### 7.3. Distinguish Points in Time from Durations

A timestamp represents an instant in time; a duration represents an elapsed interval. Do not confuse them:

- `expires_at` is an absolute timestamp;
- `ttl_seconds` is a duration;
- `created_at` is a creation timestamp;
- `timeout` is the maximum duration to wait for an operation.

When exchanging time over APIs, specify timezone and format. For absolute instants, use timezone-aware timestamps, typically normalized to UTC. For local calendar times, preserve the timezone or relevant calendar rules.

### 7.4. Expiration Is a Transition

A reservation does not automatically change state simply because the wall clock passes `expires_at`. The system needs a mechanism to record the transition:

- a periodic worker scanning expired reservations;
- read/write operations checking expiration and transitioning state when needed;
- a scheduler issuing an `ExpireReservation` command;
- database or storage TTL mechanisms, while still synchronizing business state if required.

The contract must define when expiration state is persisted and what happens if a confirmation request arrives concurrently with expiration.

## 8. Handling Asynchronous Operations and Multi-Step Workflows

A workflow can span multiple requests or multiple services. You cannot hold a synchronous function open while waiting on external providers or human actions.

### 8.1. Explicit Pending States

Instead of returning success as soon as a request is merely submitted:

~~~python
result = payment.submit(request)
order.confirm()
~~~

distinguish among:

- request accepted;
- pending processing;
- completed;
- declined;
- outcome unknown.

Example response:

~~~json
{
  "payment_id": "PAY-42",
  "status": "pending",
  "status_url": "/payments/PAY-42"
}
~~~

The caller knows the operation is pending and can poll or subscribe to events when the result changes. Never treat `PENDING` as `CAPTURED` or `CONFIRMED`.

### 8.2. Process Manager or Saga

When a workflow coordinates multiple services, a process manager or saga can persist coordination state and dispatch the next command upon receiving events.

Example:

~~~mermaid
flowchart TD
    A["OrderCreated"] --> B["RequestStockReservation"]
    B --> C{"Reservation result"}
    C -->|Reserved| D["RequestPayment"]
    C -->|Rejected| X["OrderRejected"]
    D --> E{"Payment result"}
    E -->|Captured| F["ConfirmOrder"]
    E -->|Declined| G["ReleaseReservation"]
    G --> H["PaymentFailed"]
    F --> I["StartFulfillment"]
~~~

This is an illustrative flow. In practice, every step can fail, time out, or return an indeterminate outcome. A saga must persist progress, identify each action, and define appropriate compensating actions.

### 8.3. Compensation Is Not an Atomic Rollback

In a single database transaction, a rollback undoes uncommitted changes. In a multi-service workflow, a completed step in another service usually cannot be erased as if it never happened.

For example:

- Inventory has reserved stock;
- Payment has captured funds;
- Shipment label creation fails.

The system may need to refund payment and release stock. These are compensating actions, which can themselves fail and require retries or manual intervention. Never describe them as an instant, guaranteed rollback.

### 8.4. Persisting Orchestration State

A process manager may store:

- `process_id`;
- `order_id`;
- workflow status;
- current step;
- dispatched commands and `request_id`;
- processed events;
- deadlines and retry counts;
- completed compensating actions;
- errors requiring intervention.

Persisting state allows the workflow to resume after a process restart. Callers do not have to keep full progress in memory or depend on request arrival order.

## 9. Idempotency and Duplicate Event Handling

Distributed systems can resend commands or events. A transition must define behavior when the same request is received multiple times.

### 9.1. Duplicate Commands

Suppose a client sends `ConfirmOrder`, the server processes it successfully, and the response is lost. The client retries the same request.

If the second attempt returns `InvalidTransition` solely because the order is already `CONFIRMED`, the client cannot easily tell whether its first attempt succeeded or another actor confirmed the order.

The contract may specify:

- the same `command_id` represents the same intent;
- the recorded outcome is returned when the same command arrives again;
- the same `command_id` with a different payload is rejected;
- `command_id` is retained long enough to cover the retry window.

Idempotency does not mean every repeated command always returns success. It means the system avoids duplicate side effects and returns a response consistent with the original intent.

### 9.2. Duplicate Events

A consumer may receive the same `PaymentCaptured` event multiple times. Use `event_id` or a business key to detect duplicates and avoid:

- confirming an order twice;
- sending two unwanted emails;
- incrementing counters twice;
- creating two fulfillments.

Recording processed events and updating state must be coordinated atomically or have recovery mechanisms if the consumer stops mid-processing.

### 9.3. Out-of-Order Events

Do not assume events arrive in the order they were emitted. An older `PaymentPending` event may arrive after `PaymentCaptured`. Transition guards must check the current state and relevant version or sequence before applying changes.

If a stale event is no longer valid, it may be ignored, logged for audit, or routed to a dead-letter queue according to policy. Never overwrite newer state merely because an older event arrived later.

## 10. Concurrent Updates and Atomic Transitions

Two callers may simultaneously request transitions on the same object. For example, a user cancels an order at the exact moment a payment webhook reports capture.

### 10.1. Race Conditions

Suppose `Order` is in `PENDING_PAYMENT`:

1. Request A reads `PENDING_PAYMENT`.
2. Request B also reads `PENDING_PAYMENT`.
3. A transitions to `CANCELLED`.
4. B, acting on its stale read, transitions to `CONFIRMED`.

Without concurrency control, the two transitions can overwrite each other and produce an invalid state.

### 10.2. Optimistic Concurrency

Store a version alongside state:

~~~json
{
  "order_id": "ORD-42",
  "status": "pending_payment",
  "version": 7
}
~~~

The transition succeeds only if the version is still 7:

~~~sql
UPDATE orders
SET status = 'confirmed',
    version = version + 1
WHERE order_id = :order_id
  AND status = 'pending_payment'
  AND version = :expected_version;
~~~

If zero rows are updated, the data has changed or the condition no longer holds. The caller must reload state and decide according to the contract rather than retrying blindly.

### 10.3. Transactions and Locks

If a transition must check multiple pieces of data and update within the same database, use an appropriate transaction to protect consistency. Under high contention, explicit locks or atomic updates may be needed.

Never hold a database lock while waiting for an external API response. Doing so keeps transactions open for too long, causing contention and deadlocks. Multi-service workflows generally require splitting into stateful steps with compensation.

### 10.4. Choosing a Conflict Policy

The contract should define:

- which transition takes precedence if two commands race;
- whether the losing command is rejected with `Conflict`;
- whether callers should reload state or submit a new command;
- how late-arriving events are handled;
- whether rejected commands also need to be audited.

There is no universal winner policy across all domains. For example, order cancellation versus payment capture may require rules based on capture timing, refundability, and customer commitments.

## 11. Recording Transition History and Side Effects

A state change may need to emit events, send notifications, or invoke other components. These side effects must be coordinated with persisting state.

### 11.1. Never Publish Events Before State Is Persisted

If the system publishes `OrderConfirmed` before the database transaction commits, consumers may receive the event while `Order` is not yet confirmed or if the transaction rolls back.

### 11.2. Transactional Outbox

A common pattern is storing the state change and an outbox record in the same database transaction. A worker reads the outbox and publishes the event. Once published successfully, the record is marked processed.

~~~mermaid
flowchart TD
    A["Command / transition"]
    B["Database transaction"]
    C["Update aggregate state"]
    D["Insert outbox event"]
    E["Commit"]
    F["Outbox publisher"]
    G["Message broker"]
    H["Consumer"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
~~~

An outbox typically provides at-least-once delivery because the publisher may emit an event and crash before marking it sent. Consumers still need idempotency.

### 11.3. Transition History

For domains requiring auditing, you can record:

- prior and new state;
- triggering command or event;
- initiating actor or system;
- timestamp;
- reason or relevant metadata;
- version;
- `correlation_id` and `causation_id`.

Not every module needs full event sourcing. A transition history table or audit log may suffice. Choose storage based on traceability and recovery requirements.

### 11.4. Distinguishing Current State from History

Current state enables fast queries. History explains how changes occurred. Storing only current state can lose diagnostic details; storing only events and rebuilding every query can increase complexity.

Both current state and transition history can be maintained together. The contract must define which source is authoritative if they diverge and how to rebuild or reconcile them.

## 12. Designing APIs to Express Transitions

APIs should expose meaningful actions rather than allowing callers to write arbitrary states.

### 12.1. Avoid Free-Form Status Update Endpoints

Overly broad design:

~~~http
PATCH /orders/ORD-42
Content-Type: application/json

{
  "status": "confirmed"
}
~~~

Callers could bypass confirmation preconditions. This endpoint also exposes internal state as a freely editable field.

An intent-driven API:

~~~http
POST /orders/ORD-42/confirm
Content-Type: application/json

{
  "command_id": "CMD-882",
  "payment_id": "PAY-42"
}
~~~

The `Order` module verifies current state, authorization, and proof of payment before transitioning. The caller requests an action; the owner decides whether the action is valid.

### 12.2. Response Codes and Status Payloads

The API can return:

- `200` or `201` when the transition completes synchronously;
- `202` when the request is accepted for asynchronous processing;
- `409` when current state conflicts with the request;
- `404` when the resource does not exist or is hidden by policy;
- `422` when payload data or business conditions are invalid.

HTTP status codes are only protocol-level representations. The payload should include stable business error codes and states for callers to handle.

Example:

~~~json
{
  "order_id": "ORD-42",
  "status": "confirmation_pending",
  "operation_id": "OP-882",
  "status_url": "/operations/OP-882"
}
~~~

The caller knows the command was accepted yet the transition has not completed.

### 12.3. Do Not Let Callers Guess from Wait Durations

If an endpoint returns `202`, callers should poll `status_url` or subscribe to events per the contract. Do not sleep for a fixed interval and assume the operation is finished.

## 13. Testing Lifecycles and Transitions

A state machine allows systematic testing across states, commands, and outcomes.

### 13.1. Testing Valid Transitions

For every permitted transition, verify:

- current state;
- guard conditions;
- target state;
- updated data;
- emitted events or side effects;
- proper version increment;
- returned response matching the contract.

### 13.2. Testing Invalid Transitions

For every state, attempt disallowed commands. Examples:

- confirming a cancelled order;
- capturing a voided payment;
- releasing an already confirmed reservation;
- rerunning a completed job;
- extending a revoked session.

Tests must verify that state and side effects remain unchanged.

### 13.3. Transition Table Tests

Cases can be expressed as a table:

~~~python
import pytest

@pytest.mark.parametrize(
    "current, command, expected",
    [
        (OrderStatus.PENDING_PAYMENT, "confirm", OrderStatus.CONFIRMED),
        (OrderStatus.PENDING_PAYMENT, "cancel", OrderStatus.CANCELLED),
        (OrderStatus.CANCELLED, "confirm", InvalidOrderTransition),
        (OrderStatus.COMPLETED, "cancel", InvalidOrderTransition),
    ],
)
def test_order_transitions(current, command, expected):
    order = make_order(status=current)

    if isinstance(expected, type) and issubclass(expected, Exception):
        with pytest.raises(expected):
            apply_command(order, command)
    else:
        apply_command(order, command)
        assert order.status is expected
~~~

This is an illustrative example. Real tests must supply realistic data and guards, such as payment confirmations, actor permissions, or inventory reservations.

### 13.4. Testing Time

Use `FakeClock` to check:

- immediately before expiration;
- exactly at expiration;
- immediately after expiration;
- clock shifts across timezones or daylight saving time if relevant to the domain;
- workers reprocessing the same expiration command.

Avoid real sleeps in unit tests whenever the clock can be controlled. Real sleeps slow down test suites and introduce flakiness.

### 13.5. Testing Concurrency and Retries

Integration or concurrency tests should verify:

- two competing commands do not both apply mutually exclusive transitions;
- stale versions do not overwrite newer state;
- repeated commands do not create duplicate side effects;
- duplicate events do not apply transitions twice;
- out-of-order events do not revert an object to an older state;
- a worker stopped mid-execution can resume safely.

### 13.6. Property and Path Testing

For large state machines, property-based or model-based testing can generate sequences of commands. Invariants to verify across all paths include:

- terminal states do not revert to earlier states without an explicit compensating transition;
- total refunds never exceed captured funds;
- reservations cannot be confirmed after being released;
- a single `command_id` never produces multiple effects;
- current state always belongs to the defined state set.

It is unnecessary to brute-force every conceivable sequence. Prioritize core invariants, critical paths, and contention scenarios.

## 14. Common Mistakes

### 14.1. Using Multiple Booleans Instead of Meaningful States

Independent booleans can create contradictory combinations. If states are mutually exclusive, use an enum or discriminated union. If multiple dimensions are truly independent, split state machines by owner.

### 14.2. Allowing Direct Mutation of `status`

Callers can bypass guards and invariants. Expose meaningful commands or behaviors so the owner controls transitions.

### 14.3. States That Reflect Only Technical Details

States like `HTTP_200` or `SDK_PENDING` do not always carry business meaning. Map them to states that callers need to make decisions.

### 14.4. One Giant Enum for Multiple Lifecycles

Mixing `Order`, `Payment`, `Inventory`, and `Shipping` creates a combinatorial explosion and blurred ownership. Each component should manage the lifecycle of the data it owns.

### 14.5. Using `sleep` for Coordination

Waiting a fixed duration never guarantees an operation has finished. Use events, status queries, callbacks, or waits with explicit deadlines and outcomes.

### 14.6. Treating Timeouts as Failures

A timeout can occur after a side effect has already completed. Represent `RESULT_UNKNOWN` and query by request identity before retrying.

### 14.7. Unbounded Retries

Retries can amplify load, cause duplicate side effects, or exceed deadlines. Enforce retry limits, backoff, jitter, and idempotency guarantees.

### 14.8. Ignoring Duplicate or Out-of-Order Events

Message brokers and webhooks can deliver duplicates. Use event IDs, versions, guards, and idempotent handling.

### 14.9. Treating a Saga as a Distributed Transaction

Sagas do not provide automatic atomic rollbacks. Compensations are new actions that can fail and must be tracked.

### 14.10. Modeling Too Many States

Every state should have clear meaning, entry/exit conditions, and genuine relevance to callers. States serving only an internal technical step can stay within a private workflow or adapter rather than entering the public domain model.

## 15. Process for Modeling a Lifecycle

When designing an object or workflow with ordered operations, follow these steps:

1. **Identify the owner:** which component is responsible for state and invariants?
2. **Define the scope:** are you modeling a single object lifecycle or a multi-service workflow?
3. **List states:** choose meaningful states and terminal states.
4. **List commands/events:** what requests or announces a change?
5. **Map transitions:** current state, guard, target state, and action.
6. **Protect invariants:** forbid arbitrary caller writes to state; mutate through behavior or commands.
7. **Specify timing:** deadlines, expirations, timeouts, and clock sources.
8. **Handle distributed concerns:** pending states, retries, idempotency, duplicate/out-of-order events, and compensation.
9. **Control concurrency:** versions, transactions, or appropriate locks.
10. **Design the contract:** return clear states, results, operation IDs, and errors.
11. **Test thoroughly:** valid/invalid transitions, time, contention, and paths.
12. **Review boundaries:** separate independent lifecycles and drop internal technical states that need not be exposed.

## 16. Review Checklist

Before accepting a lifecycle design, ask:

- [ ] Is the state owner clearly identified?
- [ ] Do states have clear names and specific meanings?
- [ ] Does every transition specify source state, command/event, and guard conditions?
- [ ] Can callers edit `status` directly or bypass domain behavior?
- [ ] Are terminal states and compensating actions defined?
- [ ] Is one object's lifecycle mixed with another service's lifecycle?
- [ ] Are commands, events, and states clearly distinguished?
- [ ] Do deadlines, expirations, and timeouts have distinct meanings and enforcement?
- [ ] Is there a mechanism for asynchronous results and pending states?
- [ ] Are duplicate commands/events handled idempotently?
- [ ] Are out-of-order events and concurrent updates guarded against?
- [ ] Do state persistence and event publication share an appropriate consistency mechanism?
- [ ] Are there tests for valid transitions, invalid transitions, timing, and contention?
- [ ] Do callers receive enough information to decide the next step without guessing?

## 17. Key Takeaways

- A lifecycle describes states and the valid actions within each stage.
- Temporal coupling arises when callers must know implicit ordering, timing, or hidden state to invoke operations correctly.
- State machines make states, commands/events, guards, transitions, and side effects explicit.
- The component owning the data must enforce transitions and invariants; callers request actions through the contract.
- Separate independent lifecycles such as `Order`, `Payment`, `Inventory`, and `Shipping` instead of merging them into one large enum.
- Deadlines, expirations, timeouts, and wait limits must be represented explicitly; never use `sleep` to guess completion.
- Multi-service workflows need pending states, idempotency, duplicate/out-of-order event handling, and compensation.
- Versions or transactions protect transitions against concurrent updates.
- Test valid paths, invalid paths, time boundaries, retries, and contention so the lifecycle cannot be broken.

When lifecycles and transitions are modeled explicitly, components can collaborate around clear states and contracts. Callers do not need to memorize internal sequences or guess when an operation has finished; the owning component takes responsibility for enforcing the validity of every step.

# Distinguishing Centralized Orchestration from Event-Based Choreography

A business workflow often requires multiple components to collaborate. For example, when confirming an order, the system may need to check inventory, charge payment, create a shipment request, and send notifications. Components need to know when work starts, what outcome occurred, and which step should run next.

There are two common ways to organize collaboration. **Centralized orchestration** uses a coordinator component to decide call order, handle results, and drive the entire workflow. **Event-based choreography** lets each component react to events it cares about; no single coordinator holds the entire processing chain.

Both approaches can produce a loosely coupled system, yet they reduce and shift dependencies in different directions. Orchestration clarifies control flow but binds the workflow to the coordinator and the contracts it invokes. Choreography reduces direct calls between components but increases reliance on event schemas, delivery timing, processing order, and distributed observability.

After this lesson, learners can distinguish the two coordination approaches, analyze the coupling types and costs of each, select the model fitting consistency and operational needs, and design tests for multi-component workflows.

## 1. What Is Centralized Orchestration?

In orchestration, one coordinating component owns the sequence of a use case. It calls collaborators through APIs or ports, receives results, decides the next step, and handles errors or compensations when needed.

For example, `PlaceOrderWorkflow` can orchestrate the flow:

1. Validate the order.
2. Ask inventory to reserve stock.
3. Ask the payment gateway to charge funds.
4. Create a shipping request.
5. Mark the order confirmed.

If payment is declined after inventory reserved stock, the coordinator knows it must release the reservation. Sequence and compensation rules are expressed in one place.

```mermaid
flowchart TD
    Client[Client] --> O[Order Workflow / Orchestrator]
    O --> I[Inventory Port]
    O --> P[Payment Port]
    O --> S[Shipping Port]
    O --> R[Order Repository]
```

Arrows indicate the coordinator actively invoking other capabilities. Services do not need to discover or call one another directly to complete the same use case.

### 1.1. Orchestration Example

```java
class PlaceOrderWorkflow {
    private final InventoryPort inventory;
    private final PaymentPort payments;
    private final ShippingPort shipping;
    private final OrderRepository orders;

    PlaceOrderWorkflow(
        InventoryPort inventory,
        PaymentPort payments,
        ShippingPort shipping,
        OrderRepository orders
    ) {
        this.inventory = inventory;
        this.payments = payments;
        this.shipping = shipping;
        this.orders = orders;
    }

    OrderResult place(PlaceOrderCommand command) {
        Reservation reservation = inventory.reserve(
            command.sku(), command.quantity()
        );

        try {
            PaymentResult payment = payments.charge(
                command.orderId(), command.total()
            );
            if (!payment.approved()) {
                inventory.release(reservation.id());
                return OrderResult.paymentRejected();
            }

            Shipment shipment = shipping.create(
                command.orderId(), command.destination()
            );
            orders.markConfirmed(
                command.orderId(), payment.reference(), shipment.id()
            );
            return OrderResult.confirmed(shipment.id());
        } catch (RuntimeException ex) {
            inventory.release(reservation.id());
            throw ex;
        }
    }
}
```

This is a simplified example illustrating coordination. In real systems, the coordinator must handle per-step state, timeouts, unknown outcomes, retries, and idempotent compensations. If steps span multiple services or cannot share one transaction, the workflow may need persistent state and resumption after process restarts.

The code snippet does not yet implement every compensation: if payment succeeded yet shipment creation failed, the workflow must refund; if shipment was created yet confirming the order failed, it must cancel or handle the shipment per business policy. Every compensating action needs a reference ID and safe duplicate handling.

### 1.2. Strengths of Orchestration

- Business flow and step ordering are easy to find in one place.
- Conditional branching, synchronous outcomes, and compensation policies are straightforward to express.
- Use cases can be tested by swapping ports with fakes.
- Easy to answer "which step is the workflow currently on?" when the coordinator persists state clearly.
- Fits workflows with centralized decisions or needing immediate responses back to callers.

### 1.3. Costs and Risks

- The coordinator must know the steps and contracts of multiple collaborators; it can become a hub of change.
- If every business rule gets pushed into the coordinator, that class easily bloats and holds too many responsibilities.
- The coordinator can become a bottleneck or single point of failure unless designed for scalability and recovery.
- Synchronous calls introduce temporal coupling: one slow collaborator slows the entire request.
- If the coordinator calls concrete classes or vendor-specific types directly, orchestration does not automatically yield loose coupling.

Orchestration should depend on business-meaningful ports. Implementations of each port can live in separate adapters supplied via Dependency Injection.

## 2. What Is Event-Based Choreography?

In choreography, each component performs its own responsibility and emits or consumes events per contract. One component emits an event about what happened; interested components subscribe and decide the next action.

Example:

- Order service confirms the order and emits `OrderPlaced`.
- Inventory service receives `OrderPlaced`, reserves stock, and emits `InventoryReserved` or `InventoryReservationFailed`.
- Payment service receives `InventoryReserved`, captures payment, and emits `PaymentAuthorized` or `PaymentRejected`.
- Shipping service receives `PaymentAuthorized`, creates a shipment, and emits `ShipmentCreated`.
- Notification service receives relevant events to send notifications.

```mermaid
flowchart TD
    O[Order Service] -->|OrderPlaced| B[(Event Broker)]
    B --> I[Inventory Service]
    I -->|InventoryReserved / ReservationFailed| B
    B --> P[Payment Service]
    P -->|PaymentAuthorized / PaymentRejected| B
    B --> S[Shipping Service]
    S -->|ShipmentCreated| B
    B --> N[Notification Service]
```

The diagram shows the conceptual event flow. In practice, each consumer receives only the event types it subscribes to; not every event goes to every service.

### 2.1. Example of a Consumer Reacting to Events

```java
record OrderPlaced(
    String eventId,
    String orderId,
    String sku,
    int quantity
) {}

class InventoryEventHandler {
    private final InventoryPort inventory;
    private final EventOutbox outbox;

    @Transactional
    void on(OrderPlaced event) {
        if (alreadyProcessed(event.eventId())) {
            return;
        }

        ReservationResult result = inventory.reserve(
            event.orderId(), event.sku(), event.quantity()
        );

        if (result.accepted()) {
            outbox.append(new InventoryReserved(
                event.eventId(), event.orderId(), result.reservationId()
            ));
        } else {
            outbox.append(new InventoryReservationFailed(
                event.eventId(), event.orderId(), result.reason()
            ));
        }
        markProcessed(event.eventId());
    }

    private boolean alreadyProcessed(String eventId) {
        // Check inbox/deduplication store...
        return false;
    }

    private void markProcessed(String eventId) {
        // Record processed marker alongside outcome...
    }
}
```

In this example, updating inventory, writing the outgoing event to the outbox, and marking the incoming event processed all occur within the same local transaction. An outbox relay publishes events after the transaction commits. The consumer knows the schema and semantics of the event it receives, without needing to know which other service receives the next event. It fulfills its local responsibility and publishes the outcome as a new event.

### 2.2. Strengths of Choreography

- Publishers do not need to call subscribers directly or know the subscriber list.
- New consumers can be added without modifying the publisher if the event contract meets their needs.
- Consumers can process independently and scale according to their own load.
- Asynchronous work prevents the publisher from waiting on every consumer to finish.
- Useful when multiple capabilities react independently to a business event.

### 2.3. Costs and Risks

- Workflow flow does not live in one place; operators must trace across multiple handlers and events.
- Event schemas become contracts requiring versioning and compatibility maintenance.
- Delivery can often duplicate; consumers need idempotency and retry handling.
- Events can arrive late or out of order; the system needs rules for late state.
- Cross-service state may be eventually consistent rather than immediately consistent.
- A consumer's failure may not be directly visible to the publisher; tracing, metrics, dead-letter queues, and recovery procedures are required.

Choreography reduces direct-call coupling, but does not eliminate coupling. It shifts many dependencies onto event schemas, timing rules, delivery mechanics, and operational coordination.

## 3. Distinguishing Commands and Events

Both commands and events can travel over a message broker, yet they carry different meanings.

| Aspect | Command | Event |
|---|---|---|
| Meaning | Requests an action | Announces something that happened |
| Naming | Imperative: `ReserveInventory`, `AuthorizePayment` | Past tense: `InventoryReserved`, `PaymentAuthorized` |
| Receiver | Usually one owner responsible for handling | Potentially multiple interested subscribers |
| Outcome | May need acceptance/rejection or return value | Consumers react independently; result is often another event |
| Responsibility | Sender picks target capability or command endpoint | Publisher does not need to know specific subscribers |

Do not disguise an unfulfilled request as an event. For example, `PaymentRequested` can be an event if it describes a request that has been recorded in the system; whereas `AuthorizePayment` is a command asking the payment service to perform an action. Names and contracts must clarify semantics so consumers are not confused.

## 4. Direct Comparison of Both Coordination Approaches

| Criterion | Centralized Orchestration | Event-Based Choreography |
|---|---|---|
| Where flow control lives | One coordinator / workflow | Distributed across consumers and event rules |
| Invocation relationship | Coordinator invokes collaborators | Publisher emits events; subscribers react autonomously |
| Mutual awareness | Coordinator knows ports and steps to orchestrate | Publisher knows little of subscribers; consumers know event schemas |
| Processing order | Explicitly expressed in coordinator | Emerges from event relationships and consumer states |
| Feedback | Usually suited for synchronous results | Usually asynchronous; outcomes may arrive via another event |
| Consistency | Coordinates steps explicitly; distributed transactions still need dedicated handling | Usually eventual consistency across services |
| Observability | Easy to trace workflow with a state machine / logs | Needs correlation, distributed tracing, and event monitoring tools |
| Adding consumers | Adding a collaborator may require updating coordinator | Subscribers can be added without editing publisher if contract suffices |
| Primary cost | Coordinator bloat, dependency on ports and call ordering | Event versioning, retries, idempotency, ordering, and broker operations |
| Best suited for | Workflows with clear order, branching, compensations, and centralized coordination | Multiple parties reacting independently, async processing, and subscriber extensibility |

Neither model is universally superior. The choice depends on workflow type, consistency requirements, immediacy of feedback, and operational capacity for distributed systems.

## 5. Differences in Coupling Types

### 5.1. Orchestration Reduces Direct Service-to-Service Coupling

If `OrderService` previously called `InventoryService`, `PaymentService`, and `ShippingService` directly, a dedicated coordinator can centralize that sequence in one use case. Services do not need to know one another; the coordinator depends on their ports.

However, the coordinator knows which capabilities to call and which outcomes determine the next step. When the workflow changes, the coordinator may need edits. This is intentional coupling to coordination policy, best kept inside a clearly scoped application service or workflow.

### 5.2. Choreography Reduces Call Coupling but Increases Event-Contract Coupling

Publishers do not know which subscribers are active. Yet subscribers still depend on event names, fields, semantics, versions, and emission timing. If the publisher alters `OrderPlaced` or drops `customerId`, consumers can break.

Moreover, consumers may depend on timing assumptions such as "event A arrives before event B" or "this event emits after transaction commit." Those assumptions are temporal coupling and must be documented and tested.

## 6. Consistency and Transactions

Orchestration does not mean a single ACID transaction spans all services. If a coordinator calls three services with separate databases, each service typically commits its own transaction. A failure in a later step can occur after earlier steps have committed.

Choreography also typically uses local transactions inside each consumer. Events are processed progressively, so overall state can pass through several intermediate states before reaching the final outcome.

For distributed workflows, decide:

- **Source of truth:** which service owns which business state?
- **Transaction boundaries:** which operations must be atomic within one service?
- **Intermediate states:** which states can consumers and users observe?
- **Compensation:** if a later step fails, what action must compensate?
- **Idempotency:** does redelivering the same command/event create duplicate effects?
- **Timeouts and retries:** when uncertain whether the other service processed it, how does the caller proceed?

Never hold a database transaction open while waiting on a network service or subscriber. Instead, use local transactions, persist workflow state, and apply appropriate compensations.

## 7. Sagas: Managing Multi-Transaction Workflows

A saga structures a distributed workflow as a sequence of local transactions. Each step commits in the service owning its data; if the workflow cannot proceed, compensating actions run to return the business to an acceptable state.

Sagas can be orchestrated centrally or choreographed via events:

- **Orchestrated saga:** a coordinator persists state and sends commands for each step; it decides the next step or compensation.
- **Choreographed saga:** each service emits events after its local transaction; the next service reacts and continues the workflow.

Example of reserving stock and charging payment:

| Step | Success | On Failure |
|---|---|---|
| Reserve stock | Emit `InventoryReserved` | Mark order out of stock |
| Charge payment | Emit `PaymentAuthorized` | Send request to release reservation |
| Create shipment | Emit `ShipmentCreated` | Refund or route order to exception handling per policy |

Compensation is not always a physical reversal of an action. If an email has been sent, you cannot "unsend" it; the system can send a corrective notice. Describe achievable business outcomes rather than assuming every action rolls back cleanly.

## 8. Idempotency, Retries, and Event Delivery

In messaging systems, a consumer may receive the same event multiple times due to retries, timeouts, or broker redelivery after processing succeeded before acknowledgment. Handlers should therefore be idempotent: repeating the same event produces no duplicate business effects.

A common pattern uses `eventId` and an inbox/deduplication store. Recording processed markers and updating business state should coordinate within the same local transaction whenever possible.

Publishers must also avoid committing the database without publishing the event, or publishing before data commits. Transactional Outbox persists the event in the same transaction as business updates; a separate publisher forwards outbox records to the broker and marks them sent. Consumers still need idempotency because sending can repeat.

Retries need limits, backoff, and error classification:

- Transient errors like timeouts or broker unavailability can be retried.
- Invalid data or contract violations generally do not resolve on retry.
- Events exceeding retry limits should move to dead-letter or exception-handling queues.
- Controlled replay tooling with operator audit trails is necessary.

## 9. Ordering, Versioning, and Event Compatibility

Events can arrive out of order or after state has already advanced. If order matters, define ordering keys, sequence numbers, or aggregate versions. Consumers should detect stale events, missing events, and invalid transitions.

Event schemas are also public contracts. When evolving them:

1. Prefer adding optional fields with compatible defaults.
2. Consumers ignore unused fields when permitted by contract.
3. Never change the meaning of an existing field without a versioning plan.
4. Support older consumers during transition windows if multiple systems consume the event.
5. Test producers and consumers across all supported schema versions.

Do not publish entire storage entities as events. Events must reflect what happened and what data consumers are allowed to use; they must not expose database schemas, ORM relationships, or internal fields.

## 10. Observability: Centralized Flow vs. Distributed Flow

Orchestration has the advantage of recording workflow state in one place. Yet if the coordinator merely logs calls without persisting current step, timeouts, and compensation results, recovery remains hard.

Choreography needs cross-service tracking tools. At minimum, include:

- `correlationId` or trace IDs propagated across commands and events.
- `eventId`, aggregate ID, and timestamps for identification, tracing, and duplicate detection.
- Structured logs covering event receipt, processing start, success, retries, and dead-lettering.
- Metrics for consumer lag, backlog depth, retry rates, and failure counts.
- Distributed tracing or workflow maps visualizing cross-service chains.
- Mechanisms to query final state and pending steps.

Without proper observability, choreography can produce a system substantially harder to debug even though components know less about one another.

## 11. Testing Orchestration and Choreography

### 11.1. Testing Orchestration

- Unit-test the coordinator with fake ports to verify call order, success paths, and failure paths.
- Verify compensation when a step fails after earlier steps completed.
- Test timeouts, retries, and recovery from persisted workflow state.
- Contract-test each port to ensure adapters satisfy the contracts used by the coordinator.

### 11.2. Testing Choreography

- Unit-test each event handler with valid, invalid, and duplicate events.
- Contract-test event schemas between producers and consumers.
- Integration-test against the broker to verify acks, retries, ordering, and dead-letter handling.
- Test idempotency when the same `eventId` is delivered multiple times.
- Test recovery when a consumer stops after updating its database but before acknowledging.
- Test saga flows to verify compensations and final states.

### 11.3. End-to-End Workflow Testing

End-to-end tests should focus on a small set of critical business flows, covering representative successes and failures. Do not rely exclusively on end-to-end tests because they are slow and hard to diagnose. Unit and contract tests guard each boundary; integration tests verify brokers/databases; end-to-end tests confirm components collaborate properly in realistic environments.

## 12. When to Choose Orchestration?

Orchestration usually fits when:

- The workflow has clear step ordering, branching conditions, or compensations.
- A use case must aggregate results from multiple capabilities before replying to the caller.
- Operations need to inspect progress in one central place.
- The business naturally has a coordinator, such as an approval or onboarding workflow.
- Step counts and dependencies must be explicitly governed.

Avoid letting the coordinator become the owner of every service's data. It coordinates, while each service retains ownership of its state and rules.

## 13. When to Choose Event-Based Choreography?

Choreography usually fits when:

- Multiple consumers react independently to a business occurrence.
- The publisher does not need to know who is interested or future consumers may appear.
- Work can execute asynchronously and tolerate intermediate states.
- Services need to scale or deploy independently.
- Emitting events is a natural domain concept, such as `OrderPlaced`, `PaymentSettled`, or `CustomerAddressChanged`.

Be cautious when a workflow has many interdependent branches without anywhere representing overall state. If operators must reconstruct a workflow across dozens of event handlers, an orchestrator may be clearer.

## 14. Hybrid Models

Orchestration and choreography are not mutually exclusive. A workflow can orchestrate core steps and then emit events so auxiliary consumers react independently.

For example, `PlaceOrderWorkflow` orchestrates stock reservation, payment capture, and order confirmation because those steps decide the use case outcome. Once confirmed, the system emits `OrderConfirmed` so email, analytics, and loyalty process independently.

A hybrid model keeps critical flows easy to follow while preventing the coordinator from directly calling every auxiliary consumer. Clearly define which event represents committed business outcome and which consumers merely need post-commit notification.

## 15. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Coordinator holds all business rules of every service | Coordinator bloats and becomes a centralized point of change | Keep domain rules in owning services; coordinator only coordinates the use case |
| Choreography lacks workflow state | Hard to tell where a process stands or how to recover | Persist saga/workflow state or add a coordinator |
| Using events for requests needing synchronous replies | Caller lacks the outcome needed to decide immediately | Use commands/APIs or an appropriate request-reply model |
| Non-idempotent consumers | Redelivered events trigger duplicate updates or charges | Use event IDs, inbox/deduplication, and local transactions |
| Emitting events before data commits | Consumers see events for non-existent changes | Use transactional outbox or equivalent safeguard |
| Events containing database entities or schemas | Consumers couple to storage details | Design events around business semantics |
| Missing correlation IDs | Difficult to trace a workflow across services | Propagate trace/correlation context via events |
| Infinite retries on every error | Poison messages consume resources and loop forever | Classify errors, cap retries, and dead-letter |

## 16. Process for Choosing a Coordination Model

When designing a multi-component workflow, follow these steps:

1. **Map business steps.** Document inputs, outcomes, failure branches, and required final states.
2. **Identify ownership.** Which service owns which data and invariants?
3. **Determine feedback requirements.** Does the caller need immediate results or accept asynchronous completion?
4. **Evaluate ordering dependencies.** Must steps run sequentially or can they react independently?
5. **Choose where control lives.** Use a coordinator if sequence needs central management; use events if consumers react independently.
6. **Define contracts.** Commands, APIs, and events must have clear semantics, schemas, errors, and versioning policies.
7. **Design recovery.** Define timeouts, retries, idempotency, compensations, and dead-letter handling.
8. **Design observability.** Correlation IDs, workflow state, logs, metrics, and tracing.
9. **Test boundaries.** Unit, contract, integration, and select end-to-end tests for critical flows.
10. **Re-evaluate complexity.** If events or a coordinator add many concepts without solving a concrete dependency, pick the simpler approach.

## 17. Self-Assessment Checklist

- Does the business flow need a coordinator owning step order and deciding next actions?
- Do consumers genuinely react independently to an occurred event?
- Does the caller require a synchronous outcome or accept eventual consistency?
- Who owns state and invariants at each step?
- Is the coordinator solely orchestrating or absorbing service responsibilities?
- Are events designed around business semantics without leaking storage entities?
- Are consumers idempotent and able to handle duplicate, delayed, or out-of-order events?
- Are transactional outbox/inbox or equivalent mechanisms present where needed?
- Are correlation IDs, tracing, retry policies, and dead-letter handling in place?
- Have compensations, recovery, and intermediate states been tested?

## Conclusion

Centralized orchestration uses a coordinator to govern sequence, branching, and compensations; it makes business flows easy to inspect, though it couples the coordinator to collaborator contracts and risks accumulating too much responsibility. Event-based choreography lets components react independently, reducing direct calls and aiding consumer extensibility; in return, the system must manage event schemas, async delivery, idempotency, ordering, eventual consistency, and tracing. Both can be combined: orchestrate core outcome-deciding steps centrally and emit events for auxiliary reactions. The right choice depends on ownership, consistency needs, response-time expectations, recoverability, and practical operational cost.

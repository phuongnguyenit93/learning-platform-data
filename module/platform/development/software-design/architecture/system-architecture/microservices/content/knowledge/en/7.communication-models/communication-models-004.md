# Centralized Orchestration and Event-Based Choreography

## Lesson Objectives

A business process in Microservices often cannot be completed solely by operations inside a single service. Placing an order requires coordinating Ordering, Inventory, Payments, and Shipping; issuing a contract requires coordinating Customer, Billing, Document, and Notification. Services may store data separately, fail independently, and cannot inherently share a single database transaction.

Two common ways to organize coordination are:

- **Orchestration:** a coordinating component knows the workflow state, decides the next step, and sends commands to the responsible service.
- **Choreography:** services react to business events published by other services, without a single component directing the entire chain.

Both are ways to **organize interactions and decision-making responsibility**. The difference does not lie in whether a message broker is used: an orchestrator can send commands and receive events over a broker; a choreography architecture still needs a broker or delivery infrastructure. Having a broker in the middle does not turn a business process into centralized orchestration.

After this lesson, learners will be able to:

1. Distinguish orchestrator, command, business event, event consumer, and coordinator state.
2. Diagram the same workflow as orchestration or choreography.
3. Understand Sagas, local transactions, compensation, idempotency, outboxes, and eventual consistency.
4. Evaluate implications for coupling, evolvability, operations, failure handling, and observability.
5. Choose or combine both styles according to business complexity and service autonomy.

## 1. Context: A Business Flow Spanning Multiple Services

Suppose a customer orders a product. The system needs to:

1. Create the order in PENDING state.
2. Reserve stock in inventory.
3. Initiate or authorize payment.
4. Confirm the order and start shipping.
5. If a step fails, release reserved resources and move the order to an appropriate state.

Illustrative deployment model:

~~~text
           Customer
               |
               v
           Ordering
          /   |    \
         v    v     v
    Inventory Payments Shipping
       DB        DB       DB
~~~

Each service owns its own data and rules. Ordering creating an order in its database cannot guarantee Inventory reserved stock or Payments confirmed funds. When a timeout occurs, one service may not even know whether another succeeded.

Therefore, design decisions are needed for **who decides the next step, who tracks progress, what information is published, and who handles recovery**.

Orchestration and choreography describe how those decisions are structured. They are distinct from whether transport uses HTTP, gRPC, or Kafka; HTTP can be used inside an orchestrator, and Kafka can support either approach.

## 2. What Is Centralized Orchestration?

In orchestration, a workflow coordinator knows the major steps and progress state. It asks each service to perform specific work and evaluates outcomes to pick the next action.

Example:

~~~text
                    Order Orchestrator
                         |
         +---------------+---------------+
         |               |               |
         v               v               v
  ReserveInventory   AuthorizePayment  CreateShipment
     command             command          command
         |               |               |
         v               v               v
     Inventory         Payments         Shipping
         |               |               |
         +---- result ---+----- result --+
                         |
                         v
                  Workflow decision
                  - Confirm order
                  - Retry/compensate
                  - Mark failed/pending
~~~

In a simple checkout workflow:
- Orchestrator instructs Inventory to reserve stock.
- Upon success, orchestrator instructs Payments to authorize the transaction.
- Upon payment success, orchestrator instructs Ordering to confirm the order.
- If Payments declines, orchestrator instructs Inventory to release the reservation.

The defining trait is that **step sequence and transition conditions are explicitly expressed in the coordinator**.

### 2.1. What information does an orchestrator typically store?

- Process identifiers: workflowId/sagaId, orderId, and correlationId.
- Current step and history of processed events/results.
- Status: STARTED, INVENTORY_RESERVED, PAYMENT_PENDING, COMPLETED, COMPENSATING, FAILED...
- Commands to send and delivery/awaiting-reply states.
- Deadlines, timeouts, retry policies, and required compensating steps.
- Workflow definition version to avoid mixing old and new flows.
- Recovery data after a coordinator instance restarts.

This state must be persisted durably if the workflow is long-lived or vulnerable to crashes. An in-memory variable in one process is not enough for a payment workflow that can span several minutes and multiple deployments.

### 2.2. Is the orchestrator a “central service that knows all business rules”?

It should not be. The orchestrator owns **cross-service process logic**, not internal invariant decisions belonging to individual services.

For example:
- Inventory decides whether stock is sufficient and can be reserved.
- Payments decides whether a PSP result is valid to authorize/capture funds.
- Ordering decides which order state transitions are legal.
- Orchestrator decides that after receiving InventoryReserved it sends AuthorizePayment, or after PaymentRejected it triggers ReleaseInventory.

The orchestrator should know **contracts** and **workflow state**; it should not read Inventory/Payments detail tables directly to enforce their rules for them.

### 2.3. Technology does not determine the model

An orchestrator can:
- Make sequential HTTP/gRPC calls and inspect responses.
- Send commands to a message broker and wait for outcome events.
- Use a workflow engine providing timers, retries, and durable state storage.
- Be an application service/process manager inside the service owning the workflow.

Simply adopting a workflow tool does not yield a sound architecture; ownership, contracts, and state recovery still must be defined.

## 3. What Is Event-Based Choreography?

In choreography, no single coordinator decides every step of the overall process. Each service:
1. Performs the work it owns.
2. Publishes a **business event** when a significant change occurs.
3. Interested services decide what actions to take upon receiving the event.
4. Action outcomes may produce new events.

Example:

~~~text
Ordering                Inventory                 Payments
   |                         |                        |
   | -- OrderPlaced -------->|                        |
   |                         |                        |
   |                  Reserve local stock             |
   |                         |                        |
   |<-- InventoryReserved ---+--- InventoryReserved -->|
   |                         |                        |
   |                         |                Authorize payment
   |                         |                        |
   |<---------------------- PaymentAuthorized --------|
   |                         |                        |
Confirm order              (other consumers may react)
   |
   +---- OrderConfirmed ---> Shipping / Notification
~~~

In this diagram, Ordering does not explicitly command “Inventory do step 2 and then Payments do step 3”; Inventory and Payments react according to event contracts. Each participant knows its own preconditions and actions.

Note that this is only an **illustrative design**. An alternative could have Payments react only after InventoryReserved, or have Ordering emit a separate event only once the order qualifies for payment. It must be clear who owns order state and who is responsible when the overall workflow stalls.

### 3.1. Events describe what has happened

Event examples:
- OrderPlaced
- InventoryReserved
- InventoryReservationRejected
- PaymentAuthorized
- PaymentRejected
- OrderConfirmed
- OrderCancelled

An event must have a clear meaning in the business model. It is usually past-tense, expressing a recorded fact. An event should not disguise an imperative command like “DoPaymentNow” while leaving process ownership unclear.

### 3.2. Choreography does not mean nobody is responsible

Having no global coordinator does not mean the workflow “just runs and stays right on its own”. You still need:
- An authoritative service for the business entity’s final state, e.g., Ordering.
- Completion or cancellation rules: which events must have occurred for an order to be confirmed?
- Handling for late, duplicate, out-of-order, or missing events.
- Ownership for event contracts, schemas, versions, and dead-letter queues.
- End-to-end observability to locate where a given orderId stopped.

Choreography distributes workflow logic across multiple consumers. It removes the need for a coordinator, yet makes control flow harder to inspect in one place without proper tooling and operational discipline.

## 4. Comparing the Same Business Process Under Both Approaches

### 4.1. Orchestration: one place decides the flow

~~~text
Client → Checkout Orchestrator
            |
            +-- ReserveInventory command --> Inventory
            |<-- InventoryReserved result ----+
            |
            +-- AuthorizePayment command --> Payments
            |<-- PaymentAuthorized result ----+
            |
            +-- ConfirmOrder command --------> Ordering
            |<-- OrderConfirmed result --------+
            |
         COMPLETED
~~~

The orchestrator knows every awaited step, active timer, and required compensation.

### 4.2. Choreography: each service reacts to events

~~~text
Ordering --OrderPlaced----------> Inventory
Inventory --InventoryReserved--> Payments
Payments --PaymentAuthorized---> Ordering
Ordering --OrderConfirmed------> Shipping
Shipping --ShipmentCreated-----> Notification
~~~

No single component issues every command; logic lives in the consumers of Inventory, Payments, Ordering, and Shipping. If PaymentRejected occurs, one or more appropriate consumers must execute business rollback according to agreed rules.

### 4.3. Key differences table

| Aspect | Orchestration | Choreography |
| --- | --- | --- |
| Where sequence is expressed | Coordinator/workflow definition | Logic distributed across consumers |
| Typical signals | Commands and results/events | Business/integration events |
| Next-step decision | Orchestrator | Event-receiving service |
| Progress tracking | Centralized in workflow state | Requires correlating events and states across services |
| Changing a multi-step flow | Primarily modify coordinator and needed contracts | May require updating multiple consumers and contracts |
| Coupling | Coordinator knows participants | Participants couple via event schemas and timing |
| Adding new reactions | Often needs a new step/command if part of core workflow | New consumers can subscribe to existing events |
| Timeout/compensation control | Easier to centralize policy | Requires explicitly coordinated distributed rules |
| Main risk | Coordinator bloats or becomes a dependency bottleneck | Hidden flows, event loops, difficult debugging |
| Infrastructure | Can use HTTP, gRPC, queues, or workflow engine | Commonly broker/event bus, though not strictly required |
| Consistency | Depends on protocol and transaction strategy | Depends on semantics; typically eventual consistency |
| Deployment scaling | Coordinator scales with durable state | Consumers scale independently by event |

Do not judge solely by asking “which option has fewer components?”. Process count, brokers, storage, state, and operational complexity all affect total cost.

## 5. Commands vs. Events: Distinguish Before Designing

A **command** expresses intent asking an actor to perform something:
- ReserveInventory(orderId, sku, quantity)
- AuthorizePayment(orderId, amount)
- ReleaseReservation(reservationId)

An **event** describes what happened:
- InventoryReserved(orderId, reservationId)
- PaymentAuthorized(orderId, paymentId)
- ReservationReleased(orderId)

| Property | Command | Event |
| --- | --- | --- |
| Meaning | “Please execute…” | “Has occurred…” |
| Receiver | Usually an identified responsible party | Potentially multiple subscribers |
| Ownership | Requester coordinates with executor | Publisher announces its own fact |
| Outcomes | Success, rejection, unknown, or completion event | Consumers handle according to policy |
| Example | CapturePayment | PaymentCaptured |
| Risk | Coordinator knows too many detailed APIs | Consumers become coupled to publisher’s events |

If one component consumes all events and issues commands to every service, semantically that can still be **orchestration over messaging**. Conversely, each service directly sending a command to the next service does not prove choreography; look at where workflow decisions reside.

An event such as OrderPlaced does not mean “money was collected”. Consumers must not infer guarantees not stated in the published contract.

## 6. Saga: Completing a Business Transaction Across Boundaries

A multi-service workflow usually cannot share a single ACID transaction covering all databases and external APIs. A **Saga** organizes a sequence of local transactions where each step commits data inside its own service; if a later step fails, the system runs compensating actions where needed and permitted by the business.

A saga can be built via:
- **Orchestration saga:** a coordinator requests each step and decides compensations.
- **Choreography saga:** services emit/consume events to advance steps or run compensations.

A saga is not a “system-wide SQL-style rollback”. Once an email is sent, it cannot be truly “unsent”; once funds are captured, a refund creates a new transaction; once goods ship, a return process is needed rather than a simple status flip.

### 6.1. Local steps and compensations

Example:

| Forward step | Actor | Possible compensating action |
| --- | --- | --- |
| Create PENDING order | Ordering | Cancel order with business reason |
| Reserve stock | Inventory | Release reservation |
| Authorize payment | Payments | Void authorization if supported |
| Capture payment | Payments | Refund, depending on state and policy |
| Create shipment | Shipping | Cancel shipment if not dispatched; otherwise return flow |

Not every step has a perfectly reversible compensation. Classify steps as **reversible**, **compensatable**, or **irreversible/pivot steps** per business policy.

### 6.2. Sagas do not provide global isolation

Services may observe intermediate states before a saga finishes—such as stock reserved while payment is unconfirmed. That is a reality of eventual consistency and local transactions.

Decisions required:
- Which statuses may users see while processing?
- How long before a reservation expires?
- Can other commands be placed while the order is PENDING?
- What happens when events arrive late or payment responses are ambiguous?
- Who owns the “order completed” state?

A good Saga needs an **explicit business state model**, rather than treating intermediate states as abnormal errors.

## 7. Full Example: Orchestrated Checkout Saga

Suppose Ordering owns orders, Inventory reserves stock, and Payments calls the payment provider. A coordinator inside the Checkout boundary persists its own workflow state.

### 7.1. Happy path

~~~text
(1) CheckoutRequested
        |
        v
    Orchestrator --ReserveInventory--> Inventory
        |<-- InventoryReserved(reservationId)
        |
        +------------AuthorizePayment--> Payments
        |<-- PaymentAuthorized(paymentId)
        |
        +------------ConfirmOrder------> Ordering
        |<-- OrderConfirmed
        |
        v
     COMPLETED
        |
        +---- event OrderConfirmed ----> Shipping/Notification
~~~

OrderCreated/PENDING can be created before starting the saga or as a step within it, depending on the source of truth and API contract. Saga success must be determined by states confirmed by the authoritative services.

### 7.2. When payment is declined

~~~text
ReserveInventory → InventoryReserved
AuthorizePayment → PaymentRejected
          |
          v
Orchestrator:
   Send ReleaseReservation
          |
          v
Inventory: ReservationReleased
          |
          v
Ordering: MarkOrderCancelled
          |
          v
Saga: COMPENSATED / FAILED
~~~

**PaymentRejected** is a conclusive business outcome, unlike **PaymentTimeout**. On timeout, the PSP may have authorized funds while the response was lost. Do not immediately refund or submit a second charge while the outcome is unknown.

### 7.3. When the coordinator restarts

If workflow state is just an instruction sequence in RAM, restarting while Payments is processing loses progress. The coordinator needs:
- Durable persistence of state and pending actions.
- Workflow recovery by workflowId.
- Ability to receive redelivered results/events without executing the next step twice.
- Timers/schedules to detect timeouts or stalled states.
- Reconciliation with authoritative state when outcomes are uncertain.

If using a workflow engine, durable execution features must be configured and tested; merely placing code inside an engine does not guarantee idempotency of external side effects.

### 7.4. Avoiding a “god service” coordinator

The coordinator should only know **when and why** to send commands. It must not calculate totals itself, decide valid stock quantities, or replace each participant’s domain validation.

Services must still reject commands that violate invariants, even when sent by the coordinator.

## 8. Full Example: Choreographed Checkout Saga

The same business process can be structured using event contracts:

~~~text
Ordering:
  local transaction -> Order(PENDING)
  publish OrderPlaced
                |
                v
Inventory consumer:
  handle OrderPlaced
  reserve stock locally
  publish InventoryReserved
       or InventoryReservationFailed
                |
          +-----+------+
          |            |
          v            v
        success      failure
          |            |
          v            v
Payments consumer  Ordering consumer
  handle reserved   mark cancelled
  authorize
  publish PaymentAuthorized / PaymentRejected
          |
          v
Ordering consumer:
  handle payment result
  confirm or cancel order
          |
          v
publish OrderConfirmed / OrderCancelled
~~~

If PaymentRejected happens after stock was reserved, a subscriber or bounded process must **release the reservation**. Inventory can subscribe to PaymentRejected/OrderCancelled, or Ordering can emit a release command. Both options require clear ownership and avoiding event cycles.

### 8.1. Strengths

- Can add a Notification subscriber to send email after OrderConfirmed without modifying Ordering’s core flow.
- Services can scale and deploy independently based on their needs.
- Multiple independent business reactions can listen to the same event.
- Publishers do not need to know all current consumers.

### 8.2. Challenges

- Workflow logic is scattered: which event runs first, and who closes the overall workflow?
- A new consumer can accidentally create side effects or cyclic event chains.
- Changing the business process may require updating multiple consumers.
- When events go missing or sit in a DLQ, processes may hang with nobody automatically noticing.
- Requires correlation, observable state, retries, compensation, and clear accountability.

Choreography does not eliminate the need to design a process model. It simply distributes decisions instead of centralizing them in a coordinator.

## 9. Comparing Coupling: Explicit vs. Implicit

Neither orchestration nor choreography is “coupling-free”.

**Orchestration coupling:**
- Coordinator depends on participant capabilities and contracts.
- Transition rules are written centrally, making them easy to inspect.
- Renaming commands, changing result semantics, or adding steps may require workflow edits.
- Participants need minimal awareness of overall sequence; they just fulfill requested capabilities.

**Choreography coupling:**
- Publishers and consumers are bound by event schemas and business semantics.
- Consumers often depend on assumptions about which events appear, when they appear, and whether they can repeat.
- Modifying a workflow may require editing multiple event handlers.
- Publishers do not know consumer identities, yet changing event semantics can break downstream services.

For instance, if Shipping listens directly to PaymentAuthorized to create a shipment, it could ship items before Ordering confirms the order and Inventory secures stock. That is **semantic coupling unexpressed in data types**: Shipping assumes payment success means the order is ready to ship.

Good design places events at proper decision points—such as OrderReadyForFulfillment published by Ordering once all prerequisites are met.

## 10. Who Is the Source of Truth for Final State?

An event-based system may have many replicas or aggregated views, yet each key business fact needs a single authoritative owner.

Examples:
- Inventory confirms ReservationStatus by reservationId.
- Payments confirms PaymentStatus by paymentId.
- Ordering decides whether OrderStatus transitions to CONFIRMED based on required outcomes.
- Shipping decides ShipmentStatus based on delivery progress.

The orchestrator holds **workflow state**, not necessarily the source of truth for every business entity. A dashboard displaying aggregated progress can read a workflow projection; when deciding to capture funds or cancel an order, authoritative contracts are still needed.

In choreography, Ordering may listen to InventoryReserved and PaymentAuthorized to confirm an order. A common bug is assuming events arrive in order or exactly once. Ordering must guard transitions with a state machine and verify conditions are satisfied.

## 11. Designing a Workflow State Machine

Whichever model you choose, represent states explicitly. Example:

~~~text
                        CREATED
                           |
                           v
                   WAITING_INVENTORY
                     /          \
          reserved  /            \ rejected/timeout handled
                   v              v
            WAITING_PAYMENT   CANCELLING
              /      \            |
     approved /        \ rejected  v
             v          v       CANCELLED
         CONFIRMING  COMPENSATING
             |          |
             v          v
          COMPLETED  CANCELLED
~~~

The concrete model must reflect business rules. A “timeout” state is sometimes not a terminal failure: include WAITING_RECONCILIATION or PAYMENT_UNKNOWN.

Each transition should specify:
- Trigger and required data.
- Guard conditions.
- Side effects to execute.
- Behavior when triggers repeat, arrive late, or are invalid.
- Deadlines and recovery policies.
- Whether cancellation/compensation is possible or a pivot step was crossed.

State machines tame both styles: orchestration uses them in the coordinator; choreography uses local state machines per service plus a projection for end-to-end tracking.

## 12. Guaranteeing State Persistence and Event Emission: Transactional Outbox

A classic bug:

~~~text
1. Database commits Order(PENDING) successfully
2. Process crashes before publishing OrderPlaced
3. Nobody knows to reserve inventory / continue processing
~~~

Reversing the order to publish before commit exposes consumers to events for an order the database never saved.

**Transactional outbox** closes this gap by writing business changes and outbox rows in the same local transaction:

~~~text
Ordering local DB transaction:
  UPDATE orders SET status='PENDING'
  INSERT INTO outbox(event_id, event_type, payload, ...)
COMMIT
         |
         v
Outbox relay / CDC
         |
         v
Message broker
         |
         v
Consumers
~~~

The outbox durably records the **intent to emit an event** alongside application state. The relay may resend an event after a crash; consumers must be idempotent. An outbox does not automatically guarantee “system-wide exactly-once processing”.

### Illustrative SQL example

~~~sql
BEGIN;

INSERT INTO orders (
    id, customer_id, status
) VALUES (
    :order_id, :customer_id, 'PENDING'
);

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload_json, published
) VALUES (
    :event_id, :order_id, 'OrderPlaced', :payload, FALSE
);

COMMIT;
~~~

The syntax only illustrates the idea. Production systems need unique keys, concurrent transaction handling, safe outbox claiming/polling, retries, backoff, and required metadata.

In orchestration, coordinators can also use an outbox to write **workflow state + pending commands** before dispatching commands. The outbox pattern is not exclusive to choreography.

## 13. Idempotency and Duplicate Events

Message brokers and networks typically deliver at least once or cause clients to retry on timeouts. The same ReserveInventory can arrive twice. Subtracting stock again would undersell or over-reserve.

A safe consumer needs rules:
- Have a stable event/command identifier.
- Know whether that identifier has already been processed.
- Guard domain operations and record completion inside the appropriate transaction.
- On redelivery, return/record a compatible outcome without repeating side effects.
- Never assume external side effects participate in the database transaction.

Inbox table example:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(160) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Pseudo-flow inside a local transaction:

~~~text
BEGIN
  if (consumer_name, message_id) already processed:
      COMMIT; acknowledge; return

  validate command/event
  apply domain transition atomically
  insert processed_messages(consumer_name, message_id)
  insert outbox event if needed
COMMIT
ACK message
~~~

If multiple consumers process the same ID concurrently, only a true unique constraint or atomic operation prevents races. Verify DB semantics, retries, and transaction isolation.

**Message-ID idempotency** does not always stop two duplicate business requests carrying different message IDs. Payments/orders may also require a business idempotency key, unique orderId, or authoritative payment intent.

### 13.1. “Exactly once” must be stated precisely

Some brokers support transactions or exactly-once processing within bounded scopes. That does not mean an HTTP call to a PSP or an update to another database becomes part of the same transaction.

When designing workflows, state guarantee boundaries clearly:
- Producing/consuming messages within the broker.
- Writing local DB and outbox.
- Calling external providers.
- Business invariants under retries.

The practical goal is **non-duplicated business effects** via idempotency, deduplication, versioning, and reconciliation.

## 14. Event Ordering, Stale Events, and Concurrency

In choreography, events for the same order can:
- Arrive late due to retries.
- Arrive multiple times.
- Arrive out of expected order.
- Be processed concurrently across consumer instances.

For instance, PaymentAuthorized arrives before InventoryReserved across two different topics/partitions. Do not confirm the order without the other prerequisite.

One approach:
1. Use orderId as the correlation key.
2. Persist completed preconditions per orderId.
3. Transition the order to CONFIRMED only when all conditions hold and the transition is valid.
4. Use versions/sequences or optimistic locking to stop stale updates from overwriting newer state.
5. If conditions remain unmet past a deadline, trigger timeout/reconciliation per policy.

**Event ordering** is typically guaranteed only within a broker-specific scope, such as a partition by key. Never extrapolate that into global ordering across all topics and services.

Orchestration faces the same issue when a coordinator sends two commands in parallel and receives replies out of order. The coordinator must hold state per workflowId and verify each result remains valid for the current step.

## 15. Timeouts, Retries, and Unknown State

A response failing to arrive on time does not prove the operation failed.

Example:

~~~text
Orchestrator → AuthorizePayment
                     |
                PSP finishes processing
                     |
               Response lost
                     |
Orchestrator receives TIMEOUT
~~~

Sending a new AuthorizePayment with a different key may double-hold customer funds. Canceling the order immediately may conflict with the PSP’s already-authorized state.

Required workflow:
- Send a stable idempotency key to the PSP when supported by contract.
- On timeout, mark the outcome UNKNOWN/RECONCILING.
- Query status using the authoritative paymentId/reference.
- Handle late and duplicate webhooks/events.
- Only confirm/void/refund after checking actual state.
- Use timers and retries with exponential backoff and attempt caps.
- Provide a manual intervention path when automated resolution fails.

This policy applies to both orchestration and choreography. The primary difference is **where reconciliation is coordinated and where progress is stored**.

## 16. Orchestrator Does Not Mean Synchronous Call Chain

A common misconception is that orchestration always looks like:

~~~text
A -> B HTTP -> C HTTP -> D HTTP -> response
~~~

Such synchronous chains create latency and cascading failures. Modern orchestration commonly uses asynchronous commands, outcome events, timers, and durable state:

~~~text
Orchestrator --command: ReserveInventory--> Broker --> Inventory
Orchestrator <--event: InventoryReserved---- Broker <-- Inventory
Orchestrator --command: AuthorizePayment---> Broker --> Payments
Orchestrator <--event: PaymentAuthorized---- Broker <-- Payments
~~~

In essence, one component still **decides which step runs next**, even though transport is asynchronous.

Conversely, choreography can still use HTTP for certain local queries even when the main business process is event-triggered. Do not infer workflow architecture from protocol names.

## 17. Java/Spring Boot Structure Example for Orchestration

Illustrative package layout:

~~~text
checkout-service/
  domain/
    CheckoutWorkflow.java
    CheckoutStatus.java
  application/
    StartCheckoutUseCase.java
    OnInventoryResultUseCase.java
    OnPaymentResultUseCase.java
    CheckoutCoordinator.java
    port/
      WorkflowStore.java
      CommandOutbox.java
  adapter/
    in/rest/CheckoutController.java
    in/messaging/WorkflowEventListener.java
    out/persistence/WorkflowJpaAdapter.java
    out/messaging/CommandOutboxAdapter.java
  config/
~~~

The orchestrator can model each business workflow as a state machine. Participants like Inventory and Payments keep their own domain and application use cases.

### 17.1. Java-oriented pseudocode

~~~java
public enum CheckoutStep {
    WAITING_INVENTORY,
    WAITING_PAYMENT,
    COMPENSATING,
    COMPLETED,
    FAILED
}

public record InventoryResult(
        String workflowId,
        String reservationId,
        boolean reserved) {}

public interface CheckoutWorkflowRepository {
    CheckoutWorkflow loadForUpdate(String workflowId);
    void save(CheckoutWorkflow workflow);
}

public interface CheckoutCommandOutbox {
    void enqueueAuthorizePayment(
            String workflowId,
            String orderId,
            String reservationId);
    void enqueueReleaseInventory(
            String workflowId,
            String reservationId);
}

public final class CheckoutCoordinator {
    private final CheckoutWorkflowRepository workflows;
    private final CheckoutCommandOutbox outbox;

    public CheckoutCoordinator(
            CheckoutWorkflowRepository workflows,
            CheckoutCommandOutbox outbox) {
        this.workflows = workflows;
        this.outbox = outbox;
    }

    // Invoked inside an appropriate local transaction.
    public void onInventoryResult(InventoryResult result) {
        CheckoutWorkflow wf =
                workflows.loadForUpdate(result.workflowId());

        if (wf.step() != CheckoutStep.WAITING_INVENTORY) {
            return; // duplicate/stale result handled per separate policy
        }

        if (result.reserved()) {
            wf.inventoryReserved(result.reservationId());
            outbox.enqueueAuthorizePayment(
                    wf.id(), wf.orderId(), result.reservationId());
        } else {
            wf.inventoryRejected();
        }

        workflows.save(wf);
    }
}
~~~

CheckoutWorkflow types and methods are abbreviated to highlight **where workflow state and command intents are persisted**. This is not standalone runnable code: real implementations need transaction boundaries, idempotency/deduplication, version locks, timers, schemas, participant contracts, and real failure paths. If a workflow engine is available, transitions can be expressed in workflow definitions instead of writing a custom repository.

### 17.2. Which service owns the orchestrator?

A coordinator can reside in:
- The service owning the primary experience/process, such as Ordering or Checkout.
- A dedicated workflow/process service when the process has an independent lifecycle spanning multiple systems.
- A shared workflow engine platform, where each domain team still owns its own workflow definitions.

Avoid creating a single “super orchestrator” owning every workflow across the company by default. It can become an organizational and deployment bottleneck.

## 18. Spring Boot Example for Choreography

An Inventory consumer processes OrderPlaced, enforces reservation invariants, and writes the outcome event to its outbox.

~~~java
@Component
public final class OrderPlacedListener {
    private final ReserveForOrderUseCase reserve;

    public OrderPlacedListener(ReserveForOrderUseCase reserve) {
        this.reserve = reserve;
    }

    @KafkaListener(topics = "order.placed.v1")
    public void onMessage(OrderPlacedEvent event) {
        reserve.execute(new ReserveForOrderCommand(
                event.eventId(),
                event.orderId(),
                event.items()));
    }
}
~~~

Use case (illustrating responsibilities):

~~~text
ReserveForOrderUseCase:
  - Check whether eventId/orderId was already processed.
  - Protect stock invariant via transaction/conditional update.
  - Persist reservation or rejection outcome.
  - Write InventoryReserved / InventoryReservationRejected to outbox.
  - Commit local transaction, then listener ACKs per policy.
~~~

For a Payments consumer:

~~~java
@Component
public final class InventoryReservedListener {
    private final StartPaymentUseCase payment;

    public InventoryReservedListener(StartPaymentUseCase payment) {
        this.payment = payment;
    }

    @KafkaListener(topics = "inventory.reserved.v1")
    public void onMessage(InventoryReservedEvent event) {
        payment.execute(new StartPaymentCommand(
                event.eventId(),
                event.orderId(),
                event.reservationId()));
    }
}
~~~

These snippets only illustrate how events trigger application use cases. Production systems need clear schemas, version compatibility, security, durable inbox/outbox, retries, and payment reconciliation. The event only announces “stock reserved”; it carries no guarantee that payment has succeeded.

## 19. Distinguishing Broker, Event Bus, Mediator, and Orchestrator

Commonly confused terms:

| Component | Primary role | Decides workflow logic? |
| --- | --- | --- |
| Message broker | Receives, stores/routes messages per broker mechanics | Does not make business decisions |
| Event bus | Channel distributing event notifications to subscribers | No, unless business logic is attached |
| API gateway | Accepts, routes, and secures inbound calls | Should not coordinate long business sagas |
| Orchestrator | Stores state and chooses the next business step | Yes |
| Process manager | Tracks a long-lived process and decides based on events | Can be a form of orchestration |
| Event handler/consumer | Reacts to events per local responsibility | Makes local decisions; does not necessarily direct the whole flow |
| Workflow engine | Infrastructure executing workflows, timers, state, retries | Executes rules configured/defined by the application |

Kafka is message transport/storage infrastructure; using Kafka does not prove event-driven business choreography exists. Conversely, an orchestrator implemented over Kafka is still orchestration if coordination logic resides there.

## 20. When Is Orchestration a Better Fit?

Orchestration is often worth considering when:

1. **Multi-step workflows have explicit branching:** e.g., partial refunds, risk checks, stock holds, carrier selection, and policy-driven transitions.
2. **End-to-end progress tracking is needed:** support staff need to see which step an order is awaiting, when it expires, and who must act.
3. **Complex compensations:** different failures require different actions depending on previously completed steps.
4. **Deadlines, timers, retries, and manual approvals:** waiting 15 minutes for payment, granting access after review, escalating near SLA breaches.
5. **The process has a dedicated owner:** one team is accountable for completion state across participants.
6. **Step order changes without modifying many participants:** adding a fraud check before capture, swapping authorization and reservation order by product type.

In exchange, the coordinator needs reliable operations, suitable high availability, workflow version management, and avoidance of unnecessary coupling to participant internals.

### Signs of an over-complex coordinator

- It keeps full copies of every service’s domain model.
- It reads participant databases directly.
- Every small domain change forces coordinator edits even when contracts do not change.
- It decides on behalf of a participant whether an inventory reservation is valid.
- All workflows from many departments live inside one giant service that must deploy together.

At that point, revisit ownership and process boundaries.

## 21. When Is Choreography a Better Fit?

Choreography often fits when:

1. **Independent reactions to a past event:** OrderConfirmed triggers email sending, analytics updates, and loyalty point grants.
2. **Multiple subscribers that need no awareness of one another:** adding a reporting consumer requires no publisher changes.
3. **Services have clear boundaries and ownership:** each domain decides its own reaction logic without needing a single control loop.
4. **Eventual consistency is acceptable:** projections update later; search and analytics lag briefly.
5. **Events represent stable business facts:** contracts carry clear meaning without leaking publisher internals.
6. **Event-driven operational maturity exists:** schema governance, outbox, retries, DLQs, tracing, monitoring, and event-chain testing.

Choreography fits **independent side reactions** better than workflows packed with branching, completion rules, and compensations. Still, it can work for relatively simple Sagas with clear ownership.

### Signs of overused choreography

- Understanding the order flow requires opening code across ten different consumers.
- Many events are named like commands with no overall owner.
- Changing one workflow step forces changes across a whole suite of services.
- Two consumers emit events triggering each other in a loop.
- Nobody notices orders hanging in PENDING state.
- Event schemas couple directly to JPA entities or DB tables.

When that happens, consider consolidating part of the workflow into a process manager or orchestrator, keeping events purely for publishing outcomes.

## 22. Combining Both Approaches in One System

In practice, **hybrid** is often the sensible choice:
- An orchestrator runs the **critical path** of checkout.
- Participants emit events when commands execute.
- Notification, Search, Analytics, and Loyalty subscribe to OrderConfirmed independently.
- Other domains may use choreography where semantics remain clean.

~~~text
                  Checkout Orchestrator
                    /      |       \
                   v       v        v
               Inventory Payments Ordering
                  |        |        |
                  +-- result events--+
                             |
                             v
                     OrderConfirmed
                             |
                     Event broker
                    /      |      \
                   v       v       v
             Notification Search Analytics
                consumer   consumer consumer
~~~

This illustrates responsibility division, without mandating that every consumer or orchestrator be a separate deployment. In this model:
- **Coordinator** owns the process up to OrderConfirmed.
- **Participants** protect their own domain invariants.
- **Events** describe publishable outcomes.
- **Downstream consumers** react independently and should not affect checkout outcomes unless required by business contract.

This combination avoids coupling the critical flow to auxiliary actions like sending emails or updating dashboards, while retaining a clear observability view of order state.

## 23. Measurable Selection Criteria

The following table helps turn architectural debates into evidence-based decisions:

| Criterion | Evaluation question | Signal usually favors |
| --- | --- | --- |
| Complexity | Many branches, timeouts, compensations? | Orchestration |
| Independent reactions | Multiple systems just reacting to a past fact? | Choreography |
| Workflow ownership | One team accountable end-to-end? | Orchestration |
| Independent change | Consumers added/removed frequently without publisher awareness? | Choreography |
| Progress visibility | Need a single dashboard for step status, SLAs/timers? | Orchestration is more convenient |
| Async load | Multiple consumers running background workloads differently? | Choreography/event-driven |
| Current coupling | Must edit many services to reorder steps? | Consider orchestration |
| Failure risk | Difficult compensations, UNKNOWN states? | Orchestration is usually easier to control |
| Operational capability | Does the team have broker governance, tracing, DLQ, replay? | Strongly influences choreography |
| Target latency | Immediate response needed vs. PENDING tolerated? | Drives sync/async, not strictly orchestration vs. choreography |

Never assume choreography “scales infinitely” or orchestration “is always slow”. A coordinator can scale horizontally with durable workflow state; choreography can bottleneck on consumer databases or message partitions. Measure performance by workload, throughput, latency, and business completion time.

## 24. Reliability When Brokers or Services Fail

Both approaches need explicit failure behavior.

| Failure | Orchestration | Choreography |
| --- | --- | --- |
| Participant temporarily unresponsive | Coordinator persists state, timeout/retry/reconcile | Consumer retains message/offset and retries per policy |
| Coordinator crashes mid-flow | Recovers from durable workflow state | No shared coordinator, though each consumer must recover state |
| Duplicate event delivery | Coordinator/result consumer deduplicates | Every subscriber is idempotent |
| Late/out-of-order events | Check state and version in coordinator | Check state and version in relevant consumers |
| Compensation failure | Coordinator has timers and retry/manual path | A subscriber/owner must track compensation |
| One consumer down for a long time | Critical step may wait; workflow shows status | Broker retains backlog per retention policy; consumer catches up later |
| Incompatible event contract change | Result/command adapters may fail | Multiple consumers may fail simultaneously |

With brokers, check retention, delivery semantics, offsets/acks, and replay behavior. A message ACKed before a business commit can be lost; a business commit before an ACK can be redelivered. That explains why local transactions, inbox/outbox, and idempotency matter.

## 25. End-to-End Flow Observability

An operation spanning multiple services needs consistent traceability. Useful fields in a command/event envelope:

~~~json
{
  "eventId": "evt-6c2",
  "eventType": "InventoryReserved",
  "schemaVersion": 1,
  "aggregateId": "order-471",
  "workflowId": "checkout-471",
  "correlationId": "corr-471",
  "causationId": "evt-order-placed",
  "occurredAt": "2026-01-01T10:00:00Z",
  "producer": "inventory-service",
  "data": {
    "reservationId": "res-888"
  }
}
~~~

This is only a sample contract; production systems must govern PII, payload size, version compatibility, and reliable time sources.

Meaning:
- **eventId:** unique identifier to deduplicate events.
- **workflowId:** connects steps of the same process.
- **correlationId:** links logs/traces across a request or business transaction.
- **causationId:** identifies which event/command spawned the current action.
- **aggregateId:** entity identifier for key-based partitioning/ordering when needed.
- **schemaVersion:** supports controlled contract evolution.

With orchestration, dashboards can read workflow state directly. With choreography, you often need a projection or trace queries across services. Both should have:
- Structured logs by correlationId, orderId, and workflowId.
- Distributed tracing spanning both RPC and messaging contexts.
- Metrics for pending workflows, queue event age, DLQs, retries, compensations, and business failures.
- Alerts when a state persists beyond an agreed deadline.
- Ability to query “which step is order-471 on?” from authoritative data.

Do not dump sensitive fields or tokens into events merely for debugging convenience. Consumers have different access levels, so event contracts must restrict payloads to necessary data.

## 26. Security and Event Trustworthiness

In multi-service systems, brokers and APIs do not inherently make messages trustworthy in business terms.

Verify:
- Which publisher is authorized to emit OrderConfirmed or PaymentCaptured?
- Do consumers validate schemas, versions, and originators?
- Are topic ACLs, mTLS, or service-to-service authentication enforced?
- Does personal data in payloads exceed consumer needs?
- Are replay attacks and duplicate financial commands prevented?
- In orchestration, who is authorized to send refund or shipment cancellation commands?
- Are audit logs recorded for sensitive decisions and human overrides?

For example, a forged PaymentAuthorized message must never cause Ordering to mark an order CONFIRMED if the sender is untrusted or Payments has not verified the transaction per contract.

Security must pair with domain invariants: message authentication is necessary, yet insufficient on its own to prove a business transition is valid.

## 27. Testing Orchestration and Choreography

### 27.1. Orchestration

Test coordinator transitions:
- InventoryReserved → sends AuthorizePayment.
- InventoryRejected → does not call payment; closes/cancels per policy.
- PaymentRejected → sends compensation.
- PaymentTimeout → moves to UNKNOWN/RECONCILING without double-charging.
- Duplicate results → does not execute the next step twice.
- Crash/restart → restores exact state and pending commands.
- In-flight older workflows continue running on the right version after deploying a new definition.

Mock/fake ports work for unit tests, yet real integration tests are needed for workflow persistence, brokers, timers, and transaction boundaries.

### 27.2. Choreography

Test every consumer:
- Right event type and schema → applies valid business transition.
- Duplicate, late, out-of-order events → outcome stays correct.
- Local DB commit before relay publishes → outbox resends.
- Consumer crashes between processing and ACK → retry does not duplicate effects.
- Invalid/unprocessable event → DLQ and proper alerting.
- Old/new schema versions → compatible consumers during skewed deployments.
- Multiple reacting consumers → no cycles or unintended side effects.

Contract tests between publishers and consumers catch renamed fields, new enums, and changed behaviors that isolated service unit tests miss.

### 27.3. End-to-end and chaos testing

Exercise workflows under scenarios:
1. Happy path.
2. Insufficient inventory.
3. Payment rejected.
4. Payment succeeded but response lost.
5. Temporary broker outage and recovery.
6. Consumer or coordinator restart mid-flow.
7. Duplicate and out-of-order events.
8. Compensation failure followed by recovery.
9. Workflow exceeding its deadline.
10. Deploying a new version while older workflows are in flight.

Evaluate **business correctness**, not just “HTTP returned 200” or “message consumed”. For instance, a canceled order must leave consistent reservation and payment states with no orphaned side effects.

## 28. Migration Path When a System Already Has Long RPC Chains

Suppose a system initially looks like:

~~~text
Gateway -> Ordering -> Inventory -> Payments -> Shipping
                  (multiple synchronous blocking HTTP calls)
~~~

A failure in Payments can stall responses and tie up Ordering resources. You do not need to rewrite everything to choreography at once.

Steps to take:

1. **Classify steps required before responding:** which steps directly determine immediate acceptance the user must know now; which can transition to PENDING?
2. **Clarify data ownership and transactions:** persist state locally and drop assumptions of system-wide rollback.
3. **Define command/event contracts:** never publish raw JPA entities; include IDs and versions.
4. **Add a workflow state machine:** define incomplete states, timeouts, compensations, and reconciliation.
5. **Apply outbox/inbox on state transitions needing high reliability.**
6. **Choose where workflow logic lives:** orchestrator when tight coordination is needed; event consumers for independent reactions.
7. **Set up metrics/tracing and test duplicates and failure paths.**
8. **Decouple secondary side effects:** notifications, analytics, and search projections via events where suitable.
9. **Re-measure latency, throughput, completion rate, stuck orders, and operational cost.**

The goal is fixing the actual problem: reducing harmful coupling, limiting cascading failures, and protecting invariants. Using a message broker is merely an implementation tool.

## 29. Common Misconceptions

### “Having Kafka means choreography”

False. Kafka transports messages. If a coordinator consumes results and commands the next step, the logic is still orchestration.

### “Orchestration requires synchronous HTTP calls”

False. A coordinator can dispatch asynchronous commands, wait for events, and persist durable workflow state.

### “Choreography means no business process owner”

False. Every business state has an owner; workflow completion must still be defined and monitored.

### “Eventual consistency means data can stay arbitrarily wrong”

False. It permits temporary state differences across locations, yet business invariants and acceptable lag bounds must be defined. Overselling stock or misrecording money cannot be excused by labeling it eventual.

### “A Saga is a distributed ACID transaction”

False. A Saga is a chain of local transactions and compensations; external side effects may not be fully reversible and intermediate states are observable.

### “An event is emitted only once”

Never assume this. Networks, brokers, and retries produce duplicates. Design idempotency where side effects execute.

### “Timeout means the operation failed”

Uncertain. The action may have succeeded while the response was lost. For payments, use UNKNOWN and reconcile.

### “Adding a consumer affects nobody”

A new consumer can add load, call APIs, emit new events, introduce cycles, or raise data-access concerns. Choreography reduces coupling to consumer identities but does not remove business coupling.

### “Centralizing workflows always makes systems easier to maintain”

False if the orchestrator absorbs domain rules from every service, bottlenecking teams and deployments. Separate responsibilities properly.

### “Splitting every step into events is always better”

If steps must run atomically within one bounded context, splitting them into events only adds eventual consistency, latency, and recovery logic. Do not distribute purely for appearances.

## 30. Checklist for Choosing Coordination Style

Before deciding, answer:

- [ ] Are bounded contexts, owners, and authoritative data defined for every step?
- [ ] How many states, branches, and deadlines does the workflow have?
- [ ] Which steps require synchronous responses, and which can be asynchronous?
- [ ] Are PENDING/UNKNOWN states and reconciliation paths defined for uncertain outcomes?
- [ ] How reversible or compensatable is each side effect?
- [ ] Who is accountable when the entire process gets stuck?
- [ ] Do events express business facts and commands have clear receivers and meanings?
- [ ] Does every step have idempotency keys and duplicate-event protection?
- [ ] Are DB commits and command/event publication reliably paired?
- [ ] Are late or out-of-order messages handled?
- [ ] Can the progress of an orderId be traced across logs/state/traces within an acceptable time?
- [ ] Are schema versioning, consumer contract tests, retries/DLQs, and alerts in place?
- [ ] Do decoupling or autonomy gains outweigh distributed operational costs?
- [ ] If using hybrid, is the boundary between critical path and auxiliary reactions clearly stated?

## 31. Scenario Exercises

### Exercise 1 — Identify the pattern

A Checkout service receives OrderCreated, sends ReserveInventory, awaits InventoryReserved, and then sends AuthorizePayment. Upon PaymentRejected, Checkout sends ReleaseInventory and marks the workflow failed.

**Question:** Is this orchestration or choreography, even if Kafka transports all messages?

**Guidance:** This is orchestration because Checkout holds state and decides each step. The broker is merely the transport for commands and events.

### Exercise 2 — Adding confirmation email

After OrderConfirmed, both EmailService and AnalyticsService need to react independently. If EmailService goes down, already confirmed orders must not be rolled back.

**Question:** Which coordination pattern fits and what must be guaranteed?

**Guidance:** Publish OrderConfirmed as a versioned integration event using an outbox in Ordering and idempotent consumers. Email/Analytics process asynchronously with retries/DLQs; critical order state does not depend on email delivery.

### Exercise 3 — Payment timeout

Checkout sends AuthorizePayment and gets a timeout. The user’s bank already placed a hold on funds, and the webhook arrives late.

**Question:** Why should you avoid immediately sending a new payment or hard-canceling?

**Guidance:** The outcome is UNKNOWN, not rejected. Use a stable idempotency key, query the payment intent, handle the webhook idempotently, and reconcile before finalizing state.

### Exercise 4 — Out-of-order events

Ordering receives PaymentAuthorized before InventoryReserved.

**Question:** Can the order be confirmed immediately?

**Guidance:** Only if business rules allow it. If both are required, record payment received and wait for inventory; enforce valid transitions and version checks so late events do not overwrite newer state.

### Exercise 5 — Moving from choreography to orchestration

A refund workflow is currently scattered across seven consumers. Reordering steps frequently breaks multiple services; when a refund stalls, it is unclear who is responsible.

**Question:** Is there a case for moving part of it to orchestration?

**Guidance:** Yes—centralize workflow state, deadlines, and compensation into a process manager, keep participants guarding their own domain rules, and continue publishing business events for independent consumers.

### Exercise 6 — Hybrid design

An order-creation workflow involves sensitive stock reservation and payment steps, while also needing loyalty points, emails, and search indexing.

**Question:** Should one model govern everything, or should the critical path be separated from side effects?

**Guidance:** Use an orchestrator for the core Saga and event choreography for loyalty/email/search. Explicitly define when OrderConfirmed is published, ownership, and reliability policies.

## 32. Conclusion

**Orchestration** makes progress control explicit in one place: what is awaited, what comes next, when timeouts fire, and how compensation runs. It is especially useful for workflows with many branches, wait periods, and completion rules. **Choreography** lets services react to business events, fitting activities that evolve independently and tolerate eventual consistency, while demanding strong contract governance and observability.

The two models **are not mutually exclusive** and are not defined by HTTP versus Kafka. An architecture can centrally orchestrate core business steps while publishing events for independent reactions.

For either to operate reliably, explicitly design **sources of truth, local transactions, state machines, timeouts/UNKNOWN handling, idempotency, outbox/inbox, compensation, correlation, and recovery**. The decisive question is not “which approach is more modern?”, but “where should workflow decisions live so the business stays correct, evolvable, and operable under failure?”.
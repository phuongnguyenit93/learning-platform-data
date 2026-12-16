# Mediator for Centralizing Coordination and Reducing Direct Relationships

When multiple components need to coordinate to complete a workflow, the initial straightforward approach is often to let them call one another directly. A screen may call a validator, a persistence service, and a notification service; an ordering service may call inventory, payments, shipping, and email. As the number of relationships grows, each component must know more details about the others. A change in processing order or in how one component responds can force multiple places to change together.

**Mediator** is a design pattern that introduces an intermediary object to coordinate communication among collaborating components. Each component sends requests or notifications to the Mediator; the Mediator decides which component should be called next and in what order. Components no longer need direct references to all other components.

Mediator helps reduce direct relationships, centralizes coordination logic in one place, and clarifies communication responsibilities. However, if the Mediator absorbs too many rules or knows every internal detail, it can turn into a massive coordinator object. Therefore, it is essential to clearly define the workflow scope, the contracts between parties, and which decisions truly belong to the Mediator.

## 1. The Problem of Direct Communication Among Many Components

Suppose an order checkout screen needs to coordinate the following components:

- Input data validator.
- Pricing service.
- Inventory service.
- Payment service.
- Result display and notification component.

If each component calls the others directly, the dependency flow can become tangled:

~~~text
CheckoutView ----> Validator
     |                 |
     |                 +----> CustomerService
     |
     +-------------> PricingService
     |                    |
     |                    +----> PromotionService
     |
     +-------------> InventoryService
     |
     +-------------> PaymentService
     |
     +-------------> NotificationService
~~~

When `CheckoutView` must know call ordering, error formatting, and step-transition conditions, it is carrying coordination responsibility too. If `PricingService` also calls `PromotionService` and `InventoryService` calls `OrderService`, the processing flow becomes even harder to trace.

Common issues that emerge:

- **Multi-directional coupling:** each component must know the interfaces, data, or states of many other components.
- **Cascading changes:** changing the flow or communication contract forces many consumers to change.
- **Scattered coordination logic:** the same workflow may be implemented slightly differently in multiple places.
- **Hard to test:** testing one component requires setting up many collaborators and related state.
- **Hard to reuse:** a component is difficult to reuse in another workflow because it already calls specific services directly.
- **Hard to observe failures:** when a step fails, handling responsibility and where state is recorded become unclear.

Mediator places coordination logic into an object with a clear scope. Collaborating components only need to know the Mediator or the communication contract the Mediator exposes.

## 2. What Is a Mediator?

A Mediator is an intermediary object that coordinates interactions among components. Instead of calling one another directly, components send requests or events to the Mediator. The Mediator understands the coordination workflow and forwards information to the party that needs to handle it.

A general structure:

~~~text
          +------------------+
          |     Mediator     |
          |  Decides flow    |
          +------------------+
             ^     ^     ^
             |     |     |
         send request/notification
             |     |     |
        +----+     |     +----+
        |          |          |
   Component A  Component B  Component C
~~~

Roles:

- **Colleague/participant:** a component participating in the workflow. It performs a specialized responsibility and sends information to the Mediator when coordination is needed.
- **Mediator:** receives requests or events, applies coordination rules, and invokes appropriate participants.
- **Communication contract:** describes the commands, events, results, or errors exchanged between the Mediator and participants.

A Mediator does not have to be a class named `Mediator`. It can be an application service, a workflow coordinator, a narrowly scoped controller, or an event-coordination object. What matters is that coordination responsibility is centralized and participants do not need direct dependencies on one another.

## 3. Example: UI Components Coordinating Through a Mediator

An intuitive example is a ticket-booking dialog consisting of date selection, seat selection, and a price summary. When the date changes, available seats must reload; when a seat changes, total price must recalculate; when data is invalid, the confirm button must be disabled.

If UI components called each other directly, `DatePicker` would have to know `SeatSelector`, `SeatSelector` would have to know `PriceSummary`, and `BookingButton` might have to know all three. A Mediator centralizes the update flow:

~~~ts
type BookingEvent =
  | { type: "date-changed"; date: string }
  | { type: "seat-selected"; seatId: string }
  | { type: "availability-loaded"; seatIds: string[] }
  | { type: "price-calculated"; totalMinor: number };

interface BookingMediator {
  notify(event: BookingEvent): void;
}

class DatePicker {
  constructor(private readonly mediator: BookingMediator) {}

  select(date: string): void {
    this.mediator.notify({ type: "date-changed", date });
  }
}

class SeatSelector {
  constructor(private readonly mediator: BookingMediator) {}

  select(seatId: string): void {
    this.mediator.notify({ type: "seat-selected", seatId });
  }
}
~~~

The Mediator coordinates participants:

~~~ts
class BookingDialogMediator implements BookingMediator {
  constructor(
    private readonly seats: SeatSelectorView,
    private readonly price: PriceSummaryView,
    private readonly bookingButton: BookingButtonView,
    private readonly availability: AvailabilityService,
    private readonly pricing: PricingService
  ) {}

  notify(event: BookingEvent): void {
    switch (event.type) {
      case "date-changed":
        this.seats.clearSelection();
        this.bookingButton.disable();
        void this.loadAvailability(event.date);
        return;

      case "seat-selected":
        void this.updatePrice(event.seatId);
        return;

      case "availability-loaded":
        this.seats.showAvailable(event.seatIds);
        return;

      case "price-calculated":
        this.price.show(event.totalMinor);
        this.bookingButton.enable();
        return;
    }
  }

  private async loadAvailability(date: string): Promise<void> {
    const seatIds = await this.availability.getAvailableSeats(date);
    this.notify({ type: "availability-loaded", seatIds });
  }

  private async updatePrice(seatId: string): Promise<void> {
    const totalMinor = await this.pricing.quoteSeat(seatId);
    this.notify({ type: "price-calculated", totalMinor });
  }
}
~~~

The example above illustrates the idea and does not fully depict error handling or stale requests finishing after newer requests. In a real application, the Mediator must handle loading state, errors, request cancellation, or sequence tokens to prevent older results from overwriting newer selections.

Key point: `DatePicker` only emits the date-selected event. It does not need to know `SeatSelector` or `PriceSummary` exists. The Mediator decides the next steps.

## 4. Business Example: Coordinating an Order Placement Workflow

Mediator is also useful in the application layer when a use case coordinates multiple capabilities without letting services cross-call one another.

Suppose placing an order involves these steps:

1. Validate order data.
2. Calculate pricing and apply promotions.
3. Ask Inventory to reserve stock.
4. Ask Payment to charge funds.
5. Persist the outcome and send notifications.

We can define the contracts the Mediator needs:

~~~ts
type PlaceOrderCommand = Readonly<{
  orderId: string;
  customerId: string;
  items: readonly Readonly<{
    productId: string;
    quantity: number;
  }>[];
}>;

type Quote = Readonly<{
  totalMinor: number;
  currency: string;
}>;

type ReservationResult =
  | Readonly<{ accepted: true; reservationId: string }>
  | Readonly<{ accepted: false; reason: string }>;

type PaymentResult =
  | Readonly<{ status: "accepted"; transactionId: string }>
  | Readonly<{ status: "declined"; reason: string }>
  | Readonly<{ status: "pending"; referenceId: string }>;

interface OrderValidator {
  validate(command: PlaceOrderCommand): Promise<void>;
}

interface Pricing {
  quote(command: PlaceOrderCommand): Promise<Quote>;
}

interface Inventory {
  reserve(command: PlaceOrderCommand): Promise<ReservationResult>;
  release(reservationId: string): Promise<void>;
}

interface Payments {
  charge(
    orderId: string,
    quote: Quote,
    idempotencyKey: string
  ): Promise<PaymentResult>;
}

interface Orders {
  confirm(
    orderId: string,
    reservationId: string,
    transactionId: string
  ): Promise<void>;
  markPaymentPending(orderId: string, referenceId: string): Promise<void>;
  reject(orderId: string, reason: string): Promise<void>;
}

interface OrderNotifications {
  orderConfirmed(orderId: string): Promise<void>;
}
~~~

The Mediator holds the coordination sequence:

~~~ts
class PlaceOrderMediator {
  constructor(
    private readonly validator: OrderValidator,
    private readonly pricing: Pricing,
    private readonly inventory: Inventory,
    private readonly payments: Payments,
    private readonly orders: Orders,
    private readonly notifications: OrderNotifications
  ) {}

  async handle(command: PlaceOrderCommand): Promise<void> {
    await this.validator.validate(command);

    const quote = await this.pricing.quote(command);
    const reservation = await this.inventory.reserve(command);

    if (!reservation.accepted) {
      await this.orders.reject(command.orderId, reservation.reason);
      return;
    }

    const payment = await this.payments.charge(
      command.orderId,
      quote,
      command.orderId
    );

    if (payment.status === "declined") {
      await this.inventory.release(reservation.reservationId);
      await this.orders.reject(command.orderId, payment.reason);
      return;
    }

    if (payment.status === "pending") {
      await this.orders.markPaymentPending(
        command.orderId,
        payment.referenceId
      );
      return;
    }

    await this.orders.confirm(
      command.orderId,
      reservation.reservationId,
      payment.transactionId
    );

    await this.notifications.orderConfirmed(command.orderId);
  }
}
~~~

In this example, the Mediator knows which steps the order-placement workflow requires and how to react to each outcome. Inventory does not need to call Payment; Payment does not need to call Orders; Notification does not need to know pricing rules. Each component provides one capability and exposes its result through its own contract.

This centralizes **orchestration**. Internal rules such as checking available stock, deciding whether a payment is accepted, and enforcing order invariants still belong to their respective owners. The Mediator should not recompute inventory itself or directly mutate Payment's internal state.

The example above illustrates a simplified flow. In distributed systems, charging may succeed while the response times out; saving confirmation or releasing a reservation can also fail. A real workflow requires idempotency, intermediate states, reconciliation, and proper compensation mechanisms. Never treat a sequence of asynchronous calls as an atomic transaction spanning multiple services.

## 5. How Does Mediator Reduce Coupling?

Suppose `n` components participate in a workflow. If every component can call several others, direct relationships can grow rapidly as participants increase. A Mediator introduces a shared point of communication: each participant knows the Mediator or the Mediator's port, while the Mediator knows the participants the workflow requires.

| Before Mediator | After Mediator |
|---|---|
| Participants call many other participants directly | Participants send requests or events to the Mediator |
| Each side must know the other's API | Mediator handles mapping and coordination |
| Execution-order logic is scattered | Workflow is centralized in one place |
| Changing flow can require modifying many components | Coordination changes usually stay inside the Mediator |
| Hard to test one flow in isolation | Mediator can be tested with fake participants |

Mediator does not eliminate dependencies entirely. It replaces direct participant-to-participant relationships with relationships to the Mediator. Total coupling links can drop and provide a clearer control point, though the Mediator itself becomes a component that must be carefully designed and managed.

If every change in any participant forces edits to the Mediator, the Mediator's contract may be too broad or know too many details. Keep messages focused on business intent and let participants own their internal logic.

## 6. How Does Mediator Differ from Observer and Event Bus?

Mediator, Observer, and Event Bus can all reduce direct calls, but they solve different problems.

**Observer** describes a relationship where an object emits notifications when state changes or an event occurs; subscribers register to receive notifications. The publisher typically does not need to know concrete subscribers.

**Event Bus** provides a mechanism for delivering events to one or more handlers. It can serve as infrastructure for Observer or event-driven architectures.

**Mediator** centralizes coordination rules: upon receiving a request or event, it decides which step comes next, which participant to call, and how to combine outcomes.

| Criterion | Mediator | Observer | Event Bus |
|---|---|---|---|
| Primary goal | Coordinate interactions and workflows | Notify subscribers of changes | Distribute messages/events |
| Who decides the next step? | Mediator | Usually handled independently by subscribers | Handlers or consuming components |
| Relationship between parties | Participants send to Mediator | Publisher emits to subscribers | Producers publish onto the bus |
| Communication style | Can be synchronous or asynchronous | Usually notification-based | Usually asynchronous, depending on implementation |
| Best fit | Workflows with explicit sequence and branching | An event requiring multiple independent observers | Distributing events across modules or services |

A Mediator can use an Event Bus to receive and emit events. However, if it only forwards every event without containing coordination rules, it behaves more like an event dispatcher than a Mediator with business meaning.

Conversely, do not funnel the entire system through one Mediator merely to replace an Event Bus. Choose the mechanism based on the need: workflow coordination, change notification, or message distribution.

## 7. How Does Mediator Differ from Facade and Application Service?

Several patterns look similar because they create a single entry or coordination point.

- **Facade** provides a simplified interface to a complex subsystem. It helps consumers call a group of capabilities through one entry point without necessarily managing back-and-forth communication among components.
- **Mediator** manages interactions among participants so they do not call one another directly.
- **Application Service** orchestrates a use case in the application layer. It can be designed in a Mediator role if it centralizes communication among collaborators.
- **Workflow/Saga coordinator** manages a multi-step process, especially with long-lived state and compensating actions. It is a more specialized form of coordination for distributed workflows.

Do not debate class names to decide which pattern is in use. Look at actual responsibilities: does the object simply provide a simpler API, coordinate interactions, or manage a stateful business process?

A small application service can be an appropriate Mediator. However, a class with dozens of methods, unrelated business branches, and knowledge of internal details across every module has exceeded healthy coordination boundaries.

## 8. Designing the Communication Contract for a Mediator

Participants need a way to send information to the Mediator. The contract can take the form of:

- An interface with specific methods.
- A `notify` method accepting typed events.
- A `handle` method accepting commands.
- A message contract sent over a queue.
- Callbacks or functions supplied to participants.

Example discriminated-union command:

~~~ts
type BookingCommand =
  | Readonly<{ type: "select-date"; date: string }>
  | Readonly<{ type: "select-seat"; seatId: string }>
  | Readonly<{ type: "confirm-booking" }>;

interface BookingMediator {
  handle(command: BookingCommand): Promise<void>;
}
~~~

Using commands expresses the participant's intent. The Mediator can verify workflow state before forwarding. If commands carry only required data, participants do not pass their internal objects to other parties.

The contract should clarify:

- Who is allowed to send which command?
- Is the command a request or a notification of something that already happened?
- Does the Mediator return a result directly or only acknowledge receipt?
- Are errors returned, thrown, or emitted as events?
- Can commands be sent repeatedly?
- Do commands have a mandatory ordering?
- Which states cause a command to be rejected?
- Does the data contain sensitive fields or require authorization?

Avoid arbitrary message objects packed with unrelated fields. An overly wide contract couples both participants and the Mediator to an unwieldy structure.

## 9. Keeping the Mediator Focused on Coordination

A Mediator with well-scoped responsibilities typically:

1. Receives commands or events from participants.
2. Checks workflow state and conditions within coordination scope.
3. Calls collaborators through public contracts.
4. Passes outputs from one step to the next.
5. Chooses branches when a step succeeds, is declined, or fails.
6. Records progress state if the workflow requires long-term tracking.
7. Returns results or emits notifications per contract.

A Mediator should not:

- Access participants' internal database tables directly to mutate state.
- Duplicate business rules already owned by a participant.
- Expose SDK details, database schemas, or private collaborator structures.
- Become a general registry where every component looks up any service.
- Merge unrelated workflows simply because they share a few collaborators.
- Become the home for all system conditions and policies.

For example, the Mediator can decide that if Inventory rejects a reservation, the order workflow ends in an appropriate state. However, Inventory must decide available quantity and the reason for rejection itself. The Mediator coordinates outcomes; it does not replace owners.

## 10. Preventing the Mediator from Becoming a God Object

A common risk is funneling every request from every component through a single Mediator. Initially, that reduces direct references. Over time, the Mediator can accumulate logic for orders, customers, payments, shipping, reporting, and notifications.

Warning signs that a Mediator is growing too large:

- Many `switch` or `if` branches unrelated to the same workflow.
- Constructor accepts too many collaborators from multiple business domains.
- Changing one workflow frequently breaks tests for unrelated workflows.
- Mediator directly accesses repositories across modules and modifies their state.
- Participants lack clear responsibilities because the Mediator does most of the work.
- Names and contracts become generic, such as `SystemMediator` or `GlobalCoordinator`.
- You cannot succinctly describe a single cohesive responsibility for the Mediator.

Remedies:

- Split Mediators by use case or business workflow.
- Create separate application services for flows with distinct lifecycles and goals.
- Keep invariant-enforcing logic inside participants or owners.
- Extract independently testable policies into collaborators.
- Use specific commands and results rather than generic messages.
- Include in the constructor only the dependencies actually needed for that workflow.

Do not split a Mediator into many tiny classes just to reduce line counts. Boundaries should reflect a meaningful workflow or decision so readers can still trace the execution flow.

## 11. Handling Errors and State in a Mediator

When a Mediator coordinates multiple steps, a participant failure affects the workflow. Distinguish between outcome types:

- **Business rejection:** request does not satisfy conditions, such as insufficient stock.
- **Transient error:** service unavailable or timed out, potentially retryable per policy.
- **Unknown outcome:** request may have been processed while the response was lost.
- **Unrecoverable error:** invalid data or configuration, requiring stop or manual intervention.

The Mediator must decide the next step based on the participant's contract. It should not treat all errors identically or automatically retry every operation.

For short workflows within a single process, the Mediator can return errors to the caller and let transactions at the appropriate layer handle rollback. For multi-service workflows, manage intermediate states and consider a Saga or workflow engine.

For example, an order-placement workflow may have states:

~~~text
RECEIVED
   |
   v
VALIDATED
   |
   v
INVENTORY_RESERVED
   |
   v
PAYMENT_PENDING
   |             |
   v             v
CONFIRMED     PAYMENT_REJECTED
                  |
                  v
             RELEASE_PENDING
                  |
                  v
               REJECTED
~~~

If payment is declined, the Mediator asks Inventory to release the reservation. If releasing fails, the state must reflect pending compensation work so it can be retried or reconciled. Never mark the workflow finished simply because a compensation request was sent.

## 12. Synchronous and Asynchronous Mediators

A Mediator can coordinate synchronous or asynchronous calls.

**Synchronous** fits when participants respond quickly, the caller needs an immediate result, and the workflow is short-scoped—for example, a UI dialog updating views within the same process.

**Asynchronous** fits when I/O is involved, processing takes time, multiple services participate, or holding the request open until every step finishes is unnecessary. The Mediator can emit commands, persist workflow progress, and receive outcomes via events.

When using asynchronous coordination, specify:

- Correlation IDs to link steps of the same workflow.
- Idempotency to handle redelivered messages.
- Timeouts and step deadlines.
- Event ordering and how late events are handled.
- Bounded retries and dead-letter or error-handling mechanisms.
- How workflows recover after the Mediator process restarts.
- Ownership of workflow state and audit trails.

An in-memory Mediator is insufficient to manage a workflow that must resume after an application restart. When durability is required, persist workflow state or use a recoverable orchestration mechanism.

## 13. Testing the Mediator and Participants

Because Mediator centralizes coordination flow, the workflow can be tested without spinning up full real infrastructure.

**Mediator unit tests:** use fake participants to verify call sequence, passed data, success branches, and rejection branches.

Example:

~~~ts
it("releases inventory when payment is declined", async () => {
  const calls: string[] = [];

  const inventory: Inventory = {
    async reserve() {
      calls.push("reserve");
      return { accepted: true, reservationId: "R-1" };
    },
    async release(id) {
      calls.push("release:" + id);
    }
  };

  const payments: Payments = {
    async charge() {
      calls.push("charge");
      return { status: "declined", reason: "declined" };
    }
  };

  const mediator = createPlaceOrderMediator({
    inventory,
    payments,
    calls
  });

  await mediator.handle(sampleCommand);

  expect(calls).toEqual([
    "reserve",
    "charge",
    "release:R-1"
  ]);
});
~~~

This is an illustrative example; the test's mediator factory must supply the remaining fake collaborators matching the real contract.

Other test types:

- **Participant contract tests:** each implementation maintains published outcomes, errors, and semantics.
- **Integration tests:** verify adapters and external systems work properly.
- **Workflow tests:** test multi-step flows across timeouts, retries, and compensation.
- **Failure tests:** simulate participant rejections, network failures, unknown outcomes, or delayed responses.
- **Concurrency tests:** verify two concurrent workflows do not mix up state or overwrite each other's data.

Do not test solely by asserting that the Mediator invoked every method. Verify business outcomes and final states match the contract.

## 14. When Should You Use a Mediator?

Mediator fits when:

- Multiple components must coordinate in a workflow with clear sequence or branching.
- Components hold many direct references to one another.
- Coordination logic is duplicated or scattered across multiple consumers.
- You want to change collaboration flow without modifying every participant.
- A centralized coordination responsibility can be described with a clear contract.
- You want to test workflows by substituting fake participants.

Mediator may be unnecessary when:

- Only two components interact via a simple, stable call.
- Direct relationships accurately reflect ownership and create minimal coupling.
- A simple event notification suffices, with no central coordination logic.
- The Mediator would only forward calls without adding coordination value.
- The workflow is too broad and should instead be split into workflows or multiple application services.

Do not adopt Mediator simply because class count is rising. Weigh the cost of direct relationships against the value of centralizing coordination.

## 15. Process for Introducing Mediator into an Existing Design

You can transition step by step:

1. **Map current communication flow:** list participants and direct calls among them.
2. **Select a concrete workflow:** pick a flow with multiple branches, frequent changes, or testing difficulty.
3. **Define each participant's responsibilities:** clarify the data and invariants each party owns.
4. **Define the communication contract:** choose commands, events, or methods the Mediator accepts.
5. **Create a workflow-scoped Mediator:** centralize call sequence and result handling.
6. **Redirect direct communication:** have participants send requests to the Mediator instead of cross-calling each other.
7. **Keep business logic with owners:** do not move internal participant rules into the Mediator.
8. **Test all branches:** success, rejection, errors, timeouts, retries, and compensation where needed.
9. **Observe post-change coupling:** check whether participants still import or hold unnecessary direct references to each other.
10. **Evaluate scope:** if the Mediator grows too large, split by workflow rather than creating a global hub.

You can migrate incrementally using an adapter or forwarding facade so old and new consumers coexist during migration. Once all flows have migrated, remove old communication paths to avoid maintaining two parallel coordination mechanisms for too long.

## 16. Common Pitfalls

| Pitfall | Consequence | Remedy |
|---|---|---|
| Creating one global Mediator for the entire system | God Object; unrelated workflows converge in one place | Split by use case or workflow |
| Mediator owning data of every participant | Ownership and invariants become blurred | Let owners decide and update their own data |
| Participants still calling each other directly alongside the Mediator | Two coordination paths exist; unclear authority | Route workflow communication exclusively through the chosen contract |
| Overly generic, untyped messages | Hard to validate and handle branches | Use structured commands/events with concrete semantics |
| Mediator merely forwarding calls | Adds a layer without reducing coupling or centralizing decisions | Use only when real coordination logic exists |
| Retrying all errors identically | Causes duplicate side effects or inconsistent state | Classify errors, use idempotency, and define retry policies |
| Failing to persist long-running workflow state | Loses recoverability when the process stops | Use workflow state or Saga where needed |
| Testing only call sequence | Misses incorrect business state | Verify outcomes, invariants, and failure behavior |

## 17. Mediator Review Checklist

Before accepting a Mediator, verify:

- [ ] Is a specific workflow or coordination responsibility clearly described?
- [ ] Have participants reduced direct references to one another?
- [ ] Does each participant still own its data and invariants?
- [ ] Do command/event contracts have clear types, semantics, and error definitions?
- [ ] Does the Mediator focus on coordination rather than performing participants' business logic?
- [ ] Is the Mediator appropriately scoped rather than becoming a God Object?
- [ ] Have synchronous/asynchronous steps, timeouts, retries, and idempotency been considered?
- [ ] Do multi-step workflows persist state and define compensating actions if needed?
- [ ] Are there Mediator unit tests with fake participants and integration tests for adapters?
- [ ] Is there a plan to remove old direct call paths after migration?

## Conclusion

Mediator centralizes coordination rules among components into an intermediary object. Participants send commands or events to the Mediator instead of holding direct relationships with many other participants. This reduces multi-directional coupling, clarifies execution order, and makes collaboration flows easier to test independently. A Mediator should stay scoped to a single workflow while allowing each participant to keep owning its logic and data. For asynchronous or distributed workflows, add durable state, idempotency, retries, and appropriate compensating actions. Choose Mediator when direct communication costs are significant and a clear coordination responsibility exists; avoid turning it into a hub housing every policy in the system.

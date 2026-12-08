# Placing Application Orchestration Logic Inside Domain Objects

In Domain-Driven Design (DDD), a common design mistake is putting the entire workflow of a use case inside an Aggregate or Entity. Initially, the domain object should only protect its own state and rules, yet over time it ends up loading Repositories, calling payment gateways, asking inventory to reserve stock, sending emails, writing logs, and coordinating multiple systems. As a result, the domain model depends on infrastructure, becomes hard to test, hard to reuse, and hard to change as application workflows evolve.

The opposite mistake is equally common: placing every business rule inside the Application Service. The Aggregate is reduced to fields and getters/setters; the service checks state, performs calculations, and updates data itself. This is an Anemic Domain Model, causing invariants to scatter across many use cases and allowing callers to mutate state in invalid ways.

Sound design must distinguish two responsibilities. **The Domain Model decides what is valid in the business and protects invariants. The Application Layer orchestrates a use case by loading objects, invoking domain behavior, coordinating ports, and managing transaction boundaries.** Domain Services express business rules that do not naturally belong to a specific Entity or Aggregate. Application Services do not replace domain rules, and Aggregates should not become controllers for the entire system.

This article uses the order cancellation workflow to explain this boundary. The `Order` Aggregate decides whether an order can be cancelled and records the `OrderCancelled` event. The Application Service orchestrates loading/saving `Order` and invokes the necessary use case. Steps spanning Inventory, Payment, and Shipping can be coordinated via a Saga or Process Manager. Through this, we will recognize signs of misplaced logic, refactor by responsibility, and test each layer properly.

## 1. Distinguishing Domain Logic from Application Orchestration

Both kinds of logic can appear in the same use case yet answer different questions.

- **Domain Logic:** Which rules hold in the business? Which states are permitted? How does an action change the meaning or state of an Aggregate?
- **Application Orchestration:** To fulfill a user's request, which components must be called, in what order, and within which transaction or workflow?

Example with order cancellation:

| Question | Appropriate Responsibility |
|---|---|
| Can a delivered order be cancelled? | Domain Model |
| Is a cancellation reason required? | Domain Model if that is a business rule |
| Under what policy is a cancellation fee calculated? | Domain Policy or Domain Service |
| Where is Order loaded from? | Application Service + Repository |
| Who calls the refund gateway? | Application/Integration Adapter or Payment use case |
| In which transaction are Order and Outbox written? | Application/Infrastructure |
| Which email sends notification to the customer? | Application/Infrastructure |
| When a refund fails, how does the workflow proceed? | Saga/Process Manager with business policy |

The boundary is not based on whether a piece of code looks "important" or "complex". It is based on the meaning of the decision and the component's responsibility.

### 1.1. Domain Model Protects Rules

The Aggregate Root is the gateway for modifying state belonging to the Aggregate. Behaviors such as placing an order, cancelling an order, changing quantity, or confirming conditions must protect invariants that every caller must obey.

For example:

~~~java
public class Order {
    private OrderStatus status;
    private CancellationReason cancellationReason;

    public void cancel(CancellationReason reason) {
        if (!status.canBeCancelled()) {
            throw new OrderCannotBeCancelledException(id, status);
        }

        this.cancellationReason =
            Objects.requireNonNull(reason);
        this.status = OrderStatus.CANCELLED;
    }
}
~~~

Order does not need to know whether data sits in PostgreSQL or another database. It only knows the rules allowing an order to be cancelled.

### 1.2. Application Layer Orchestrates the Use Case

The Application Service receives the request, loads the Aggregate, calls domain behavior, and saves the result:

~~~java
public class CancelOrderUseCase {
    private final OrderRepository orders;

    public CancelOrderUseCase(OrderRepository orders) {
        this.orders = orders;
    }

    public void handle(CancelOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() ->
                new OrderNotFoundException(command.orderId())
            );

        order.cancel(command.reason());

        orders.save(order);
    }
}
~~~

The Application Service knows the Repository and the sequence of steps in the use case. It does not decide which statuses can be cancelled; that decision belongs to Order.

### 1.3. Not Every Statement Belongs in the Domain Model

Validating HTTP input, converting DTOs into Commands, opening transactions, calling Repositories, writing to the Outbox, sending messages, or mapping exceptions to HTTP responses are not behaviors of an Aggregate.

Some operations may contain business rules yet still belong in a Domain Policy or Domain Service. Ask: "Is this a decision about business meaning, or a technical step to complete a use case?"

## 2. When an Aggregate Becomes the Orchestrator of the Entire Application

An Aggregate may start very small, then gradually accumulate dependencies because every new requirement is implemented by adding one more step to its method.

### 2.1. Example of Flawed Design

Suppose Order is written as follows:

~~~java
public class Order {
    private OrderRepository orders;
    private InventoryGateway inventory;
    private PaymentGateway payments;
    private ShippingGateway shipping;
    private EmailSender emailSender;

    public void cancel(
            CancellationReason reason,
            UserId actorId) {

        if (status == OrderStatus.DELIVERED) {
            throw new IllegalStateException(
                "Cannot cancel delivered order"
            );
        }

        inventory.releaseReservation(id);
        payments.refund(paymentId);
        shipping.cancelShipment(id);
        status = OrderStatus.CANCELLED;
        orders.save(this);
        emailSender.sendCancellationNotice(id);
    }
}
~~~

This method mixes multiple responsibilities:

- Checking order cancellation rules.
- Calling the inventory system.
- Calling the payment gateway.
- Calling the shipping system.
- Saving the Aggregate.
- Sending an email.

Order has turned into a miniature Application Service. It also holds infrastructure dependencies and knows too much about other Bounded Contexts.

### 2.2. Problems That Arise

**Domain depends on infrastructure.** Testing Order requires setting up or mocking multiple gateways. A payment SDK change can affect domain classes.

**No clear transaction boundary.** The database may roll back after stock was released or money refunded. External operations do not automatically roll back with the database transaction.

**Behavior is hard to reuse.** Another use case wanting to cancel an order with a different refund workflow will have to pass extra flags or create overloads.

**Step-by-step errors are hard to handle.** If Inventory releases successfully yet Payment times out, what state is the Aggregate in? Does retrying the method release the reservation a second time?

**The Aggregate has too many reasons to change.** Cancellation rules, gateway invocation details, email templates, and persistence mechanisms have different lifecycles yet are packed into one class.

**Hard to observe and operate.** Retries, timeouts, idempotency, and workflow state are hidden inside a synchronous method.

### 2.3. Signs to Watch For

Inspect the design when an Aggregate or Entity:

- Has a constructor accepting Repositories, HTTP clients, message publishers, or email senders.
- Opens transactions or invokes an ORM directly.
- Calls multiple external systems inside a single behavior.
- Looks up other Aggregates itself using a Repository.
- Has methods like `processAll`, `executeWorkflow`, or `synchronizeEverything`.
- Contains retry logic, timeouts, or endpoint configuration.
- Can only be tested by mocking many dependencies.
- Has many intermediate states tied to the progress of external systems.

An Aggregate may emit Domain Events or accept a Value Object containing data from another context. That does not mean it should call external systems directly.

## 3. The Opposite Mistake: Application Service Holds All Business Rules

To avoid oversized Aggregates, some teams move all logic into the Application Service. This also causes problems.

### 3.1. Anemic Domain Model Example

~~~java
public class Order {
    private OrderStatus status;
    private List<OrderLine> lines;
    private Money total;

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public List<OrderLine> getLines() {
        return lines;
    }

    public void setTotal(Money total) {
        this.total = total;
    }
}
~~~

The Application Service must check and mutate state itself:

~~~java
public void cancelOrder(OrderId id) {
    Order order = orders.findById(id).orElseThrow();

    if (order.getStatus() == OrderStatus.DELIVERED) {
        throw new OrderCannotBeCancelledException(id);
    }

    if (order.getStatus() == OrderStatus.CANCELLED) {
        throw new OrderAlreadyCancelledException(id);
    }

    order.setStatus(OrderStatus.CANCELLED);
    order.setTotal(calculateRefund(order));

    orders.save(order);
}
~~~

One use case may work, yet the order cancellation rule lives in the Application Service. If a message handler, batch job, or another use case also needs to cancel an order, the logic may be duplicated or omitted.

### 3.2. Why Is This a Problem?

- Invariants are not protected at the Aggregate Root.
- Callers can change state with setters without checking rules.
- Rules are easily duplicated across REST endpoints, message consumers, and batch jobs.
- Domain Unit Tests cannot prove behavior because the domain has almost no behavior.
- Application Services turn into dumping grounds for many business conditions and become hard to maintain.

### 3.3. How to Fix It

Return business decisions to the responsible object:

~~~java
public class Order {
    public void cancel(CancellationReason reason) {
        ensureCancellationAllowed();
        this.cancellationReason = reason;
        this.status = OrderStatus.CANCELLED;
    }

    private void ensureCancellationAllowed() {
        if (status == OrderStatus.DELIVERED) {
            throw new OrderCannotBeCancelledException(id);
        }
        if (status == OrderStatus.CANCELLED) {
            throw new OrderAlreadyCancelledException(id);
        }
    }
}
~~~

The Application Service still orchestrates loading and saving the Aggregate, yet does not enforce invariants itself. This balances a behavior-rich Domain Model with an Application Layer responsible for orchestration.

## 4. Classifying Logic by Responsibility

When a method has many steps, classify each step before deciding where code belongs.

### 4.1. Rules and Invariants Belong to the Domain Model

Examples:

- A delivered order cannot be cancelled.
- A line item's quantity must be greater than zero.
- Line items cannot be added after an order is placed.
- Refund amount must not exceed the refundable limit under policy.
- A Reservation cannot be released after being consumed.

These rules must be protected by the appropriate Aggregate, Entity, Value Object, or Domain Service.

### 4.2. Orchestration Belongs to the Application Layer

Examples:

- Loading Order by ID.
- Checking that the caller is authenticated and permitted to invoke the use case.
- Calling `Order.cancel`.
- Saving the Aggregate within a transaction.
- Writing to the Outbox.
- Returning the result to the Controller.
- Invoking or sending a command to another use case in a workflow.

The Application Service may know the sequence of steps, yet should not interpret and mutate the Aggregate's internal state itself.

### 4.3. Domain Rules That Do Not Belong to One Specific Entity

When a business decision spans multiple objects and does not naturally belong to a single Aggregate, use a Domain Service or Domain Policy.

For example, a policy determining a cancellation fee may depend on cancellation timing, service type, and fulfillment status:

~~~java
public interface CancellationPolicy {
    CancellationDecision evaluate(
        Order order,
        CancellationTime requestedAt,
        FulfillmentStatus fulfillmentStatus
    );
}
~~~

The names `CancellationPolicy` and `CancellationDecision` express a domain concept. This service can contain pure domain logic; if data from multiple contexts is needed, the Application Layer can gather it and pass it to the policy.

Do not turn a Domain Service into a class holding every technical operation. It must express a genuine business rule.

### 4.4. Technical Details Belong to Infrastructure

Components such as JPA Repository adapters, HTTP clients, message broker publishers, email senders, and database transaction managers belong to Infrastructure or boundary adapters.

Domain and Application depend on appropriate abstractions; Infrastructure implements those abstractions. Calling external APIs must sit in adapters or appropriate use cases—do not bring vendor SDKs into Aggregates.

## 5. Refactoring Example: From Orchestrating Order to Orchestrating Use Case

We will separate the cancellation workflow into three parts: Order's behavior, the cancel-order use case, and the workflow handling related contexts.

### 5.1. Aggregate Only Changes State Within Its Scope

~~~java
public class Order {
    private final OrderId id;
    private OrderStatus status;
    private CancellationReason cancellationReason;

    public void cancel(CancellationReason reason) {
        Objects.requireNonNull(reason, "reason");

        if (!status.canBeCancelled()) {
            throw new OrderCannotBeCancelledException(id, status);
        }

        this.status = OrderStatus.CANCELLED;
        this.cancellationReason = reason;
        registerEvent(new OrderCancelled(id, reason));
    }
}
~~~

Order knows cancellation rules and records the Domain Event. It does not send emails, call the Payment Gateway, or update Inventory.

### 5.2. Application Service Orchestrates the Use Case

~~~java
public final class CancelOrderUseCase {
    private final OrderRepository orders;
    private final CurrentActor currentActor;

    public CancelOrderUseCase(
            OrderRepository orders,
            CurrentActor currentActor) {
        this.orders = orders;
        this.currentActor = currentActor;
    }

    public CancelOrderResult handle(CancelOrderCommand command) {
        Actor actor = currentActor.requireActor();

        Order order = orders.findById(command.orderId())
            .orElseThrow(() ->
                new OrderNotFoundException(command.orderId())
            );

        order.cancel(command.reason());

        orders.save(order);

        return new CancelOrderResult(
            order.id(),
            order.status()
        );
    }
}
~~~

This simplified example assumes access permissions were verified at the Application boundary. If cancellation eligibility depends on domain rules such as requester role or contract terms, pass meaningful information into a domain policy and let the policy decide. Do not let the Aggregate read the security context or HTTP request itself.

### 5.3. Saving Aggregate and Outbox in the Same Transaction

If `OrderCancelled` must trigger further processing, the event should be durably stored in the same transaction updating Order. Transactional Outbox avoids cases where the database commits yet the message is never published.

~~~java
@Transactional
public CancelOrderResult handle(CancelOrderCommand command) {
    Order order = orders.findById(command.orderId())
        .orElseThrow(() ->
            new OrderNotFoundException(command.orderId())
        );

    order.cancel(command.reason());

    orders.save(order);
    outbox.appendAll(order.pullDomainEvents());

    return new CancelOrderResult(order.id(), order.status());
}
~~~

This is a sketch. How Domain Events are pulled and cleared depends on Aggregate and Unit of Work design. What matters is that the Order change and Outbox record commit atomically in the same database transaction. A publisher reads the Outbox after commit and dispatches messages; consumers must be idempotent because messages can be redelivered.

### 5.4. External Workflow Is Orchestrated Separately

Once `OrderCancelled` is published, steps may include:

- Inventory releasing the Reservation if still active.
- Payment checking eligibility and executing a Refund.
- Shipping requesting to halt Shipment if not yet handed off.
- Notification sending an appropriate notice to the customer.

These actions belong to different capabilities or Bounded Contexts. They should not be called directly from the Order Aggregate.

## 6. Domain Events, Sagas, and Process Managers

When a use case modifies only one Aggregate in one transaction, an Application Service can orchestrate simply. When a workflow spans multiple Aggregates or Bounded Contexts over time, model the workflow explicitly.

### 6.1. Domain Event Records What Happened

`OrderCancelled` expresses a fact that happened inside Ordering. Events should not mean "please cancel the order", as that is a command.

Distinguish:

| Type | Example | Meaning |
|---|---|---|
| Command | CancelOrder | Request to perform an action |
| Domain Event | OrderCancelled | Order has been cancelled in the domain |
| Integration Event | OrderCancellationAccepted | Contract published for other contexts |
| Process State | CancellationWorkflow | State of a multi-step process |

Event names should be in past tense for something that already happened. An event is emitted after the Aggregate decides and the transaction successfully records the change.

### 6.2. Saga Orchestrates Multi-Step Processes

An order cancellation process might require:

1. Recording the cancellation request.
2. Releasing the reservation.
3. Refunding if a payment was captured.
4. Cancelling the shipment if possible.
5. Completing or flagging tasks requiring manual handling.

Steps can run asynchronously and outside the same transaction. A Saga/Process Manager persists workflow state, sends commands to relevant contexts, receives result events, and decides the next step.

~~~mermaid
flowchart TD
    A["CancelOrder Command"] --> B["Ordering: Order.cancel()"]
    B --> C["Commit Order + Outbox"]
    C --> D["Cancellation Saga"]
    D --> E["Inventory: ReleaseReservation"]
    D --> F["Payment: RefundPayment"]
    D --> G["Shipping: CancelShipment"]
    E --> H["Receive results"]
    F --> H
    G --> H
    H --> I{"All required steps complete?"}
    I -->|Yes| J["Cancellation workflow completed"]
    I -->|No| K["Retry, compensate or manual review"]
~~~

The diagram shows a conceptual workflow. Actual ordering depends on policy: it may be necessary to confirm shipment cancellation capability before refunding, or run independent steps in parallel.

### 6.3. Handling Failures with Retries and Compensations

In distributed workflows, there is no automatic rollback for an external API call that already succeeded. If Inventory released goods yet Payment fails to refund, the system must record progress state and decide:

- Retry when errors are transient.
- Wait for a provider response.
- Send a compensating command if a prior step must be undone.
- Escalate to manual review if a business decision is required.
- Inform the user of an accurate status.

A compensating action is not necessarily an exact reversal of the previous action. For example, if a shipment was already handed to a carrier, you cannot simply "undo dispatch"; a return or intercept request may be needed.

### 6.4. Do Not Confuse a Saga with a Domain Service

A Domain Service expresses pure business rules or domain decisions. A Saga/Process Manager manages multi-step progress, waiting states, retries, and reacting to events over time.

A Saga may apply domain policies, yet should not become the Order Aggregate or a Domain Service merely because it has a business name.

## 7. Distinguishing Application Service, Domain Service, and Domain Event Handler

These three components are frequently confused in design.

| Component | Primary Responsibility | Can Depend on Repository/Port? |
|---|---|---|
| Aggregate / Entity | Protect invariants and object behavior | Does not call infrastructure directly |
| Domain Service | Domain rules not naturally belonging to one Entity | Can use domain abstractions when needed, yet framework-independent |
| Application Service | Orchestrate a use case | Yes, via ports/repositories |
| Domain Event Handler | React to events within context scope | Depends on handler; typically orchestrates a use case or domain processing |
| Saga / Process Manager | Track multi-step workflow | Yes, needs to persist state and send commands |
| Infrastructure Adapter | Communicate with database, broker, HTTP, email | Technology-dependent |

### 7.1. Application Service Is Not Where Every Decision Lives

An Application Service can check technical conditions such as whether the caller is authenticated, the request is complete, and dependencies are available. Yet if a condition has business meaning—such as whether an order can be cancelled before packing—the decision must be protected in the domain.

### 7.2. Domain Service Is Not a Renamed Application Service

A class named `OrderDomainService` containing the following logic is still application orchestration:

~~~java
public void cancel(OrderId id) {
    Order order = orders.findById(id).orElseThrow();
    paymentGateway.refund(order.paymentId());
    inventory.release(order.id());
    emailSender.send(order.customerEmail());
    order.setStatus(CANCELLED);
    orders.save(order);
}
~~~

Class name does not change responsibility. Classify by what it actually does.

### 7.3. Event Handlers Also Need Clear Boundaries

A handler receiving `OrderCancelled` can invoke an Application Use Case or send a command to another context. It should not rewrite order cancellation rules itself. If a handler needs to modify another Aggregate, load that Aggregate and call its behavior.

## 8. Access Permissions and External Data

Some orchestration gets placed inside Aggregates because authors want to "keep logic in the domain". However, certain information belongs to the application or security boundary.

### 8.1. Do Not Let Aggregates Read Security Context

Do not write:

~~~java
public void cancel(CancellationReason reason) {
    UserId actor = SecurityContextHolder.getContext()...;
    // ...
}
~~~

Aggregates should not depend on Spring Security, HTTP sessions, or thread-locals. The Application Layer extracts the authenticated identity and passes it in as `ActorId` or meaningful domain data if the rule needs it.

### 8.2. Distinguish Technical Authorization from Business Rules

- "Is the user allowed to call this endpoint?" usually belongs to the Application/Security boundary.
- "May only the requester cancel before processing?" can be a domain rule.
- "Can a manager cancel while the order is unpacked?" is a business policy that should be modeled explicitly.

A policy can accept `Actor` and `Order` to decide. Do not let an Aggregate query an authorization service or read tokens itself.

### 8.3. Do Not Let Aggregates Call External Services to Fetch Data

If behavior needs data from another context, the Application Service can fetch data via a port and pass it into the behavior or Domain Policy. Clarify when the data is read and whether it might change before transaction commit.

If a decision must guarantee atomicity across contexts, a synchronous HTTP call does not create a safe distributed transaction. Design appropriate reservations, versions, idempotency, or workflows.

## 9. Transaction Boundaries and Consistency

The Application Layer typically defines the transaction boundary for a use case. The Aggregate protects invariants within its consistency boundary; the Application Service should not assume external systems can roll back with the database.

### 9.1. Transaction for One Aggregate

A use case can:

1. Open transaction.
2. Load Order.
3. Call `Order.cancel()`.
4. Save Order and Outbox.
5. Commit.

This boundary fits when changes needing mutual consistency fit inside a single database transaction.

### 9.2. Do Not Hold Database Transactions Open During Slow HTTP Calls

Calling a Payment Gateway or Shipping API while holding a transaction open ties up connections, lengthens lock duration, and creates timeout risks. Usually it is better to commit workflow state or Outbox first and process integration asynchronously.

If the business requires a synchronous decision before accepting an action, design clear timeouts, idempotency, retries, and uncertain states. Do not treat a timeout as proof that the external system did not execute the action.

### 9.3. Eventual Consistency Must Be Reflected in the Model

If cancellation is recorded immediately while the refund completes later, UIs and APIs must distinguish order status from refund status. For example:

- `OrderStatus`: CANCELLED.
- `RefundStatus`: PENDING.
- `CancellationWorkflowStatus`: IN_PROGRESS.

Do not cram everything into one `OrderStatus` enum with dozens of combined values. Contexts and workflows with different lifecycles need separate models.

## 10. Refactoring Step by Step When Orchestration Lives Inside an Aggregate

No full system rewrite is needed. Responsibilities can be separated behavior by behavior while keeping compatibility during transition.

### Step 1: Capture Current Behavior

Choose a method with many dependencies, such as `Order.cancel`. Document:

- Business rules being checked.
- External systems called.
- Operation order.
- Database updates.
- Error and retry handling.
- Callers invoking the method.

Write characterization tests to protect current behavior before refactoring.

### Step 2: Classify Each Piece of Logic

Label each section as:

- Invariant or domain decision.
- Use case orchestration.
- Infrastructure integration.
- Transaction handling.
- Presentation or notification.

Do not move code based solely on class names. Identify the meaning and data source of each decision.

### Step 3: Move Behavior Back to the Aggregate

Create clearly named domain methods, such as `Order.cancel(reason)`. Move state checks and data mutations belonging to Order into that method.

Keep infrastructure dependencies outside the Aggregate.

### Step 4: Create or Adjust the Application Use Case

The Application Service loads the Aggregate, fetches needed data from ports, calls domain behavior, saves changes, and writes to the Outbox if needed.

Do not let the Application Service modify private state via setters or reflection.

### Step 5: Separate Multi-Context Workflows

If the use case calls Inventory, Payment, and Shipping, determine which steps are synchronous, asynchronous, retryable, or require compensation. Use a Saga/Process Manager when workflows have long-lived state and multiple callbacks.

### Step 6: Protect Compatibility

If legacy callers call the orchestrating method on the Aggregate, you can keep a temporary facade during migration while delegating responsibility to the Application Service. Plan to remove the legacy API once callers are updated.

Do not keep a facade long-term if it keeps the domain dependent on the Application Layer or creates two inconsistent execution paths.

### Step 7: Remove Old Paths and Re-Verify

Once callers have migrated:

- Remove infrastructure dependencies from the Aggregate.
- Remove setters created solely for the old workflow.
- Verify no callers still enforce invariants themselves.
- Run domain Unit Tests, Application Tests, and adapter Integration Tests.
- Check logs, metrics, and retries of the new workflow.

## 11. Testing According to Proper Boundaries

When logic sits in the right place, tests can be smaller and focused on specific responsibilities.

### 11.1. Unit Tests for Aggregates

Verify rules:

~~~java
@Test
void deliveredOrderCannotBeCancelled() {
    Order order = TestOrders.delivered();

    assertThrows(
        OrderCannotBeCancelledException.class,
        () -> order.cancel(CancellationReason.customerRequest())
    );
}
~~~

Tests do not need to mock Payment Gateway or Inventory because the Aggregate does not call them.

### 11.2. Unit Tests for Domain Services or Policies

If `CancellationPolicy` determines the cancellation fee, test business conditions:

- Cancellation before packing.
- Cancellation after handoff.
- Non-cancellable product types.
- Business-initiated cancellations.
- Effective timestamps and policies.

Use clear domain data rather than mocking every object.

### 11.3. Application Tests for Orchestration

Testing Application Services with fake Repositories and fake ports can verify:

- The Aggregate is loaded by the right ID.
- Domain behavior is invoked.
- The Aggregate is saved on success.
- Not saved if the domain rejects.
- Outbox entries or commands are produced according to contract.
- Access permissions are checked at the right boundary.

Application Tests do not need to prove SQL runs correctly; that belongs to Repository Integration Tests.

### 11.4. Integration Tests for Transactions and Outbox

Use a real test database to verify:

- Order and Outbox commit together.
- On rollback, neither is saved.
- Publisher only processes committed records.
- Consumers handle duplicate messages safely.
- Retries do not issue duplicate refunds or reservation releases beyond policy.

### 11.5. Testing Sagas with Event Sequences

A workflow test can simulate:

1. Receiving `OrderCancelled`.
2. Sending `ReleaseReservation` and `RefundPayment`.
3. Receiving `ReservationReleased`.
4. Receiving `RefundFailed`.
5. Checking the Saga records waiting-for-retry or manual-review state.
6. Receiving `RefundCompleted` after retry.
7. Checking workflow completion.

Tests should verify state and emitted commands without depending on external systems' real-time execution.

## 12. Common Mistakes

**Injecting Repositories into Aggregates so they load other objects.** This couples domain to persistence and easily crosses Aggregate boundaries. The Application Layer loads needed data and calls appropriate behavior.

**Putting HTTP clients or SDKs into Entities.** Domain becomes tied to technology and hard to test. External communication belongs in adapters or use cases.

**Putting all rules in Application Services.** Aggregates become data bags and invariants scatter. Move business decisions back to Aggregates, Value Objects, or Domain Services.

**Renaming an Application Service to Domain Service while keeping responsibilities.** Names do not determine architecture. Look at whether the component orchestrates Repositories, emails, gateways, and transactions or expresses a domain rule.

**Letting Aggregates send emails or call message brokers.** Sending can fail or repeat, and is not atomic with database transactions. Record Domain Events/Outbox and handle them in adapters or workflows.

**Using one transaction across multiple independent systems.** A database transaction cannot roll back an already succeeded HTTP call. Use Sagas, idempotency, and workflow compensations.

**Putting an entire long workflow into one synchronous method.** Callers struggle to understand pending states and retries. Model the process explicitly if it spans steps or contexts.

**Treating Domain Events as commands.** Events describe what already happened; commands request action. Separate the two to avoid announcing success before domain commit.

**Letting event handlers mutate Aggregate fields directly.** Handlers must call behavior on a loaded Aggregate rather than bypassing invariants with setters.

**Putting security context into Aggregates.** Domain becomes coupled to frameworks and execution environments. The Application Layer extracts the authenticated Actor and passes needed data.

**Moving logic without characterization tests.** Refactoring may unintentionally alter semantics. Capture old behavior and test before moving code.

## 13. Decision Process for Placing Logic

When encountering a new piece of code, use this sequence of questions:

1. Does the code decide a business rule or state?
2. Which Aggregate's identity or invariants does that rule belong to?
3. If not belonging to a specific Entity, is it a Domain Service/Policy?
4. Does the code load/save data, call ports, open transactions, or coordinate a use case?
5. Does it span multiple contexts or wait for events from external systems?
6. Does it need to store progress state, retries, or compensations?
7. Can the component be tested without booting the entire infrastructure?

Placement guide:

| If the code... | Usually Fits In |
|---|---|
| Protects Order state and invariants | Order Aggregate |
| Checks whether an address is serviceable under policy | Domain Policy/Service if a business rule |
| Loads Order and calls `order.cancel()` | Application Service |
| Persists Order with JPA | Repository Adapter |
| Sends messages to a broker | Outbox Publisher/Infrastructure |
| Coordinates refunds, stock release, and shipments over time | Saga/Process Manager |
| Converts HTTP requests into Commands | Controller/Adapter |

This is a guide, not a mechanical formula. One decision may involve multiple layers, yet each layer must retain a clear responsibility.

## 14. Complete Example: Order Cancellation Flow with Asynchronous Workflow

Suppose a customer requests to cancel an order after paying. Ordering decides whether the order can be cancelled. Payment handles refunds. Inventory manages reservations. Shipping manages shipments.

### 14.1. Input Command

~~~java
public record CancelOrderCommand(
    OrderId orderId,
    CancellationReason reason,
    ActorId requestedBy
) {}
~~~

The Controller authenticates the caller and translates the request into a command. The Application Service checks permissions at the boundary; if cancellation policy depends on the requester, `ActorId` is passed into the policy or domain behavior.

### 14.2. Aggregate Protects Rules

~~~java
public void cancel(
        CancellationReason reason,
        ActorId actorId) {

    if (!cancellationPolicy.isAllowed(status, actorId)) {
        throw new OrderCannotBeCancelledException(id, status);
    }

    this.status = OrderStatus.CANCELLED;
    this.cancellationReason = reason;
    registerEvent(new OrderCancelled(id, reason, actorId));
}
~~~

In the example, `cancellationPolicy` can be a pure domain policy passed into the Aggregate or called by a domain service before the behavior. Which option you choose depends on complexity and preserving invariants; do not let the policy directly access HTTP or databases.

### 14.3. Use Case Records the Cancellation

~~~java
@Transactional
public CancelOrderResult handle(CancelOrderCommand command) {
    Order order = orders.findById(command.orderId())
        .orElseThrow(() ->
            new OrderNotFoundException(command.orderId())
        );

    order.cancel(command.reason(), command.requestedBy());

    orders.save(order);
    outbox.appendAll(order.pullDomainEvents());

    return new CancelOrderResult(
        order.id(),
        CancellationStatus.ACCEPTED
    );
}
~~~

When the transaction commits, the order is recorded as cancelled and events can be published. The `ACCEPTED` result states the request was accepted under Ordering's rules; it does not assert that money has already been refunded or shipment halted.

### 14.4. Saga Tracks Remaining Work

The Saga receives events and sends commands to contexts. It stores step states, correlation IDs, retry counts, and results. When all required steps finish, the workflow is marked Completed. On errors, it retries or escalates to manual review according to policy.

The API can expose separate pieces of status:

~~~json
{
  "orderStatus": "CANCELLED",
  "cancellationWorkflowStatus": "IN_PROGRESS",
  "refundStatus": "PENDING"
}
~~~

This structure helps clients understand the order is cancelled in Ordering while the refund is still being processed. Do not merge states with different lifecycles into a single field.

## 15. Aggregate and Application Service Review Checklist

**Domain Model**

- Does the Aggregate protect its own invariants?
- Are behaviors named in business language?
- Are there public setters for state that needs protection?
- Does the Aggregate depend on HTTP, ORM, message brokers, or SDKs?
- Do Domain Services contain only meaningful domain rules?

**Application Layer**

- Does the use case load the right Aggregate and invoke domain behavior?
- Does the Application Service mutate fields directly or duplicate invariants?
- Are technical access permissions checked at the appropriate boundary?
- Are transactions and Outbox managed clearly?
- Are ports called in a clear sequence and with testable contracts?

**Multi-Context Workflows**

- Is there explicit progress state when operations span time?
- Are retries and idempotency defined?
- Do compensating actions reflect business reality?
- Is Aggregate state distinguished from workflow state?
- Can users see which parts are pending or failed?

**Testing and Operations**

- Does the Aggregate have independent Unit Tests?
- Does the Application Service have orchestration tests?
- Do Repository/Outbox have Integration Tests with an appropriate database?
- Does the Saga have tests for event sequences, retries, and failures?
- Are logs, metrics, and correlation IDs present to trace progress?

## 16. Conclusion

Placing application orchestration logic into domain objects couples Aggregates to Repositories, external systems, transactions, and operational mechanics. Yet moving all rules into Application Services also leaves the domain model anemic and invariants scattered.

DDD requires keeping two responsibilities clear: the Domain Model protects business rules and state; the Application Layer orchestrates use cases by loading objects, invoking behavior, coordinating ports, and managing transactions. Domain Services express rules that do not naturally belong to an Entity. Sagas or Process Managers orchestrate workflows spanning multiple Aggregates or Bounded Contexts.

When refactoring, start with one specific behavior, capture current semantics, move invariants to the Aggregate, move loading/saving and integration to the Application Layer, and model asynchronous steps with appropriate events and workflows. Testing each boundary keeps the domain independent, use cases readable, and the system able to evolve without turning Aggregates into controllers of the whole application.

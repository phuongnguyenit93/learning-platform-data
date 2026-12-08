# Avoiding Creating an Invalid State and Gradually Patching It with Setters

In Domain-Driven Design (DDD), domain objects must protect business rules throughout their lifecycle. If an Order is only valid when it has a buyer, at least one order line, a delivery address, and a consistent total amount, then the system should not create an Order missing required information and call multiple setters to gradually complete it.

That approach creates a window of time where the object exists yet cannot be safely used. Another piece of code may read it too early, save it to the database, emit an event, or make decisions based on incomplete data. Bugs can surface far from where the object was created, making root causes harder to trace.

The principle to aim for is that **an object must be valid for the business state it claims to be in**. Put mandatory conditions into constructors or factories, use named behaviors to transition states, and explicitly represent incomplete stages if the business genuinely permits them.

## 1. Why shouldn't invalid objects be created?

### 1.1. The object can be used before completion

A commonly encountered implementation:

~~~java
Order order = new Order();
order.setBuyerId(buyerId);
order.setLines(lines);
order.setDeliveryAddress(address);
order.setStatus(OrderStatus.SUBMITTED);
repository.save(order);
~~~

This snippet relies on every setter being called in the right order without any omissions. If one execution branch forgets to set the address or sets the status before assigning order lines, the Order can be saved in an invalid state.

The risk is even greater when the object is passed across multiple functions:

- A function can read status while it still holds a default value.
- A callback can be invoked between two setter calls.
- Another thread can observe the object while data is incomplete.
- An entity can be persisted despite missing required information.
- A domain event can be emitted based on an invalid state.

Validating data at the end of a workflow does not eliminate the time intervals during which the object existed in an invalid state.

### 1.2. Public setters weaken rule enforcement

Generic setters allow callers to mutate data without expressing a business reason:

~~~java
order.setStatus(OrderStatus.CONFIRMED);
order.setTotal(Money.zero());
order.setBuyerId(otherBuyerId);
~~~

These calls can bypass conditions such as reserving inventory before confirmation, computing the total from order lines, or preventing buyer changes after the order has been submitted.

The domain model should provide behaviors expressing intent:

~~~java
order.confirm(reservationConfirmation);
order.changeDeliveryAddress(newAddress);
order.cancel(cancellationReason);
~~~

Each behavior can check current state, input data, execution permissions, and related invariants. The object itself decides which changes are valid.

### 1.3. Invariants must hold at appropriate boundaries

An invariant is a condition that must always hold true for an object or group of objects within a defined business scope.

For example:

- A submitted Order must have at least one order line.
- An OrderLine's Quantity must be greater than 0.
- Money must have a valid amount and currency.
- A delivered Shipment cannot revert to the preparing state.
- The order total must be consistent with order lines and applied pricing rules.

Not every rule belongs to a single object. Some invariants belong to an aggregate; some conditions depend on external services or policies of another context. You need to identify proper rule ownership so you do not cram every check into one constructor.

## 2. Distinguishing input data from domain objects

A UI form can be submitted piecemeal. A customer can enter a name first, pick an address later, add products, and only then submit the order. That does not mean Order in the domain has to be an object missing data.

Distinguish between:

- **Input DTO / Request:** represents data received from outside. It may have missing fields, unnormalized strings, or formatting errors.
- **Command:** expresses a request to perform an action, e.g., SubmitOrder.
- **Value Object:** represents a value validated against domain rules, e.g., Money or ShippingAddress.
- **Entity / Aggregate:** represents a business object with identity, invariants, and a lifecycle.

The processing flow typically looks like:

1. Receive request and validate basic structure.
2. Convert data into commands or Value Objects.
3. Load necessary domain data.
4. Call factory or behavior on aggregate.
5. Persist changes within an appropriate transaction.
6. Publish events after the transaction commits.

Do not turn a request object into an Entity merely because their data fields look similar. The boundary between untrusted data and a protected model must remain clear.

## 3. Guaranteeing validity right at creation

### 3.1. Constructor receives required information

Constructors should demand the data necessary for the object to exist validly in its starting state.

~~~java
public final class OrderLine {
    private final ProductId productId;
    private final Quantity quantity;
    private final Money unitPrice;

    public OrderLine(
            ProductId productId,
            Quantity quantity,
            Money unitPrice) {
        this.productId = Objects.requireNonNull(productId);
        this.quantity = Objects.requireNonNull(quantity);
        this.unitPrice = Objects.requireNonNull(unitPrice);
    }

    public Money subtotal() {
        return unitPrice.multiply(quantity.value());
    }
}
~~~

Quantity and Money should protect their own invariants. OrderLine therefore does not have to repeat every check of the Value Objects it uses.

Constructors should not accept artificial default values such as empty IDs, quantity 0, or an UNKNOWN status merely to construct the object. If the business does not permit those values, reject them right at creation.

### 3.2. Using factories to express creation intent

A factory method allows naming how an object is created and can hide the constructor:

~~~java
public final class Order {
    private final OrderId id;
    private final BuyerId buyerId;
    private final List<OrderLine> lines;
    private final ShippingAddress deliveryAddress;
    private OrderStatus status;

    private Order(
            OrderId id,
            BuyerId buyerId,
            List<OrderLine> lines,
            ShippingAddress deliveryAddress) {
        this.id = Objects.requireNonNull(id);
        this.buyerId = Objects.requireNonNull(buyerId);
        this.lines = List.copyOf(lines);
        this.deliveryAddress =
            Objects.requireNonNull(deliveryAddress);

        if (this.lines.isEmpty()) {
            throw new IllegalArgumentException(
                "An order must contain at least one line"
            );
        }

        this.status = OrderStatus.SUBMITTED;
    }

    public static Order submit(
            OrderId id,
            BuyerId buyerId,
            List<OrderLine> lines,
            ShippingAddress deliveryAddress) {
        return new Order(id, buyerId, lines, deliveryAddress);
    }
}
~~~

The name submit indicates the object is created in the submitted state. The factory can perform additional normalization, checks, or creation of required values before calling the constructor.

In the example, the constructor still checks invariants so it does not rely on every caller remembering to call the factory properly. When the constructor is private, the factory is the sole creation gate of the class.

### 3.3. Using factories when multiple valid creation paths are needed

One concept may have multiple ways of being created, yet each path must produce a valid state:

The following signatures illustrate named creation gates; method bodies are omitted because they depend on each system's conversion and verification rules:

~~~text
public static Order importFromLegacy(
        LegacyOrderData data,
        OrderId newId) {
    // Convert and verify legacy data.
    // Only create Order after invariants are satisfied.
}

public static Order submit(
        SubmitOrder command,
        PricingQuote quote,
        ReservationConfirmation reservation) {
    // Create Order from verified data.
}
~~~

The two factories can have different logic, yet they must obey the same Order invariants. If legacy data does not meet current rules, an explicit conversion, quarantine, or exception handling policy is required; do not create an object pretending to be valid.

### 3.4. Validating inputs across layers for different purposes

Validation at the API and validation in the domain do not replace each other:

- API validation detects malformed data, missing fields, or protocol limit violations.
- Value Object validation ensures values are created with proper semantics.
- Aggregate validation protects invariants spanning multiple components.
- Application layer checks access permissions, loads data, and orchestrates use cases.
- Contexts owning external data are responsible for validating rules belonging to them.

For example, the API can check that quantity is a positive integer. The Quantity Value Object continues protecting the positivity condition across every creation path, even when data arrives from a message consumer or batch import.

## 4. Initial state must be a meaningful business state

Not every object needs to complete its entire lifecycle immediately upon creation. Some businesses genuinely have Draft, Pending, or Incomplete stages. What must be avoided is confusing a valid business state with an object left half-initialized due to technical design.

### 4.1. Draft can be a valid state

For instance, a customer can create an order draft before choosing a delivery address:

- A Draft may have no order lines yet.
- A Draft may have no delivery address yet.
- A Draft cannot be paid or put into fulfillment.
- Upon submission, the system must check all required conditions.

If these rules are accepted by the business, Draft is a valid state with its own invariants. Do not call it a submitted Order missing data.

It can be explicitly modeled with a stateful aggregate:

~~~java
public final class Order {
    private final OrderId id;
    private final BuyerId buyerId;
    private final List<OrderLine> lines = new ArrayList<>();
    private ShippingAddress deliveryAddress;
    private OrderStatus status;

    private Order(OrderId id, BuyerId buyerId) {
        this.id = Objects.requireNonNull(id);
        this.buyerId = Objects.requireNonNull(buyerId);
        this.status = OrderStatus.DRAFT;
    }

    public static Order startDraft(
            OrderId id,
            BuyerId buyerId) {
        return new Order(id, buyerId);
    }

    public void addLine(OrderLine line) {
        requireDraft();
        lines.add(Objects.requireNonNull(line));
    }

    public void chooseDeliveryAddress(
            ShippingAddress address) {
        requireDraft();
        this.deliveryAddress = Objects.requireNonNull(address);
    }

    public void submit() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "A draft needs at least one line before submission"
            );
        }
        if (deliveryAddress == null) {
            throw new IllegalStateException(
                "A delivery address is required before submission"
            );
        }
        status = OrderStatus.SUBMITTED;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "This operation is only allowed for a draft"
            );
        }
    }
}
~~~

This is one modeling option: Draft is permitted to omit certain information because the business clearly defines which operations are permitted at that stage. The methods addLine and chooseDeliveryAddress are conditional business behaviors, not public setters for every field.

If a Draft has no ID, no owner, and no business rules or behaviors whatsoever, it may simply be form data at the application layer rather than needing to become a domain object.

### 4.2. Each state has its own invariants

| State | Applicable conditions |
|---|---|
| Draft | Has a creator; may not yet have order lines or address |
| Submitted | Has at least one order line and a valid delivery address |
| Confirmed | Has met inventory reservation and payment conditions |
| Cancelled | Has a cancellation reason aligned with policy |
| Completed | Has fulfilled all order obligations |

Conditions in the table are only examples. Each domain needs to define specific states and rules. A state should not be named merely to hide missing data.

### 4.3. Dedicated types can be used per stage

When stages differ markedly in structure and behavior, they can be represented by distinct types such as OrderDraft and SubmittedOrder. The submit() method on Draft returns a SubmittedOrder object after thorough validation.

The advantage is that certain errors are prevented at the type level: a function requiring SubmittedOrder cannot receive OrderDraft. In return, you must manage identity, state transitions, persistence, and mapping between types. Use this approach only when the clarity benefits outweigh the complexity.

## 5. Transitioning state with named behaviors

### 5.1. Modeling state as a business workflow

An Entity typically has a lifecycle consisting of multiple states and state transitions. Callers should not be allowed to assign state arbitrarily.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: submit
    Submitted --> Confirmed: confirm
    Submitted --> Rejected: reject
    Confirmed --> Cancelled: cancel when policy allows
    Confirmed --> Completed: complete
    Draft --> Cancelled: discard
    Rejected --> [*]
    Cancelled --> [*]
    Completed --> [*]
~~~

The diagram illustrates only one lifecycle. Real systems may need PaymentPending, PartiallyFulfilled, or ReturnRequested states. Add a state when it carries meaning and entails dedicated rules or behaviors.

### 5.2. Behaviors check state before modifying

~~~java
public void confirm(ReservationConfirmation reservation) {
    if (status != OrderStatus.SUBMITTED) {
        throw new IllegalStateException(
            "Only submitted orders can be confirmed"
        );
    }
    Objects.requireNonNull(reservation);
    if (!reservation.belongsTo(id)) {
        throw new IllegalArgumentException(
            "Reservation belongs to another order"
        );
    }

    status = OrderStatus.CONFIRMED;
}
~~~

The confirm behavior expresses intent and protects transition preconditions. The caller does not need to know which fields to assign or which conditions to check beforehand.

In a real system, inventory reservation may be owned by the Inventory Context. Order should only receive a verified result or evidence via an appropriate contract; it should not query Inventory's database directly to check.

### 5.3. Distinguishing duplicate commands from invalid state transitions

A request may be resent due to a timeout or a user clicking multiple times. The business must decide the behavior:

- Should a duplicate command be treated as successful if the target state has already been reached?
- Does the previous result need to be returned?
- Does the command need an idempotency key?
- Does repeating a command generate a second domain event or transaction?

Do not arbitrarily ignore every wrong-state command. You can design confirm to be idempotent if that is the business contract, yet you must distinguish the same request being resent from a new request carrying different data.

## 6. Aggregate root is responsible for protecting invariants

In DDD, an Aggregate is the consistency boundary of a group of objects. The Aggregate Root is the external access point for changing internal state.

If Order is the Aggregate Root:

- Callers request changes through Order.
- Order checks rules for itself and components belonging to the aggregate.
- OrderLine should not be fetched and modified directly from outside.
- The Repository loads and saves the aggregate root.
- Invariants must be protected at the aggregate boundary.

For example, if adding an order line can change the total amount, Order should coordinate adding the line and recalculating the total per policy. A public method like getLines() returning a mutable collection would allow callers to break invariants.

~~~java
public List<OrderLine> lines() {
    return List.copyOf(lines);
}
~~~

Returning a copy or unmodifiable view prevents callers from mutating the internal collection directly. Updates still go through aggregate behaviors.

Do not lump every related concept into one large aggregate. Keep within the same aggregate only what must guarantee consistent invariants within a transactional boundary. Data belonging to other contexts should be referenced or exchanged via contracts.

## 7. When to use a constructor, factory, or builder?

### Constructor

Use a constructor when:

- There is one primary and clear creation path.
- The list of required data is relatively stable.
- Validation can be performed directly.
- No factory name is needed to distinguish creation meanings.

A constructor should ensure the object is valid before returning. Avoid having constructors call overridable methods or leak `this` externally before the object is complete.

### Static factory method

Use a factory when:

- There are multiple creation paths with different meanings.
- Naming such as openAccount, submitOrder, or restoreFromSnapshot is needed.
- Normalization or coordinated creation of multiple Value Objects is needed.
- You want to hide the constructor and control the creation gate.
- Returning a specific subtype or conditional creation result is needed.

A factory should not become a home for all business logic. It is responsible for creating the object in a valid state; subsequent lifecycle behaviors still belong to the object or appropriate domain services.

### Builder

A Builder can be useful when an object has many optional parameters, complex configuration, or needs a readable creation API. However, a builder must not be allowed to produce an invalid domain object.

Example:

~~~java
Order order = Order.builder()
    .id(orderId)
    .buyerId(buyerId)
    .line(firstLine)
    .deliveryAddress(address)
    .build();
~~~

The build() method must validate all required conditions and only return the object once valid. If the address is missing or there are no order lines, build must fail with a meaningful error.

A builder can hold step-by-step state, yet a builder's unfinished state does not equate to a domain object's unfinished state. A builder is a construction tool; the domain object is only created once conditions of the initial state are met.

Do not use a builder for every class. A short constructor or factory is usually easier to read.

## 8. Handling multi-step data entry workflows

Some business workflows allow users to enter data across multiple screens or sessions. There are three common modeling approaches:

### Keep temporary data only in the application layer

If data does not yet have a business identity and only serves the UI, it can be kept in form state, session, or a request DTO. Create the domain object only once the user confirms and data is complete.

### Create a Draft with business meaning

If a draft needs to be saved, has an owner, expiration, access permissions, or dedicated rules, model Draft as a genuine business state. Clearly define what information is required for Draft and which behaviors are permitted.

### Use a dedicated workflow or aggregate

If data collection involves multiple steps, multiple participants, deadlines, and branching paths, you may need an aggregate such as Application, OnboardingCase, or OrderDraft. Upon completion, it can create another aggregate such as Account or Order.

Do not create an official object with null fields and use an isComplete flag to decide every behavior. Describe that stage using an appropriate name and rules.

## 9. Reconstructing objects from the database

Creating a new object from a business request and reconstituting a saved object are two different operations.

- **Creation:** applies creation rules, assigns identity, establishes initial state, and may emit business events.
- **Reconstitution / Hydration:** restores existing state from persistence, preserving identity, state, and historical data.

When loading a saved Order, do not re-run submit() as if the customer just submitted the order. Doing so can produce duplicate events, recalculate prices under new policies, or overwrite saved state.

### 9.1. Do not expose public setters just so an ORM can hydrate

Some ORMs require a no-argument constructor, proxies, or field access. If you expose public setters for the entire state for that reason, any caller in the application can alter data arbitrarily.

Options to consider:

- Use field access and constructors compatible with the ORM/provider.
- Keep persistence-serving constructors at the visibility required by the framework.
- Use a separate persistence model and convert to a valid domain model.
- Use a controlled mapper or reconstitution factory.

With JPA, exact requirements depend on the version and mapping style; traditional entity classes typically require a no-argument constructor with appropriate visibility and should not be final. Check the provider in use before choosing an implementation approach.

### 9.2. Reconstitution must also detect corrupt data

Databases can contain corrupted data due to migrations, older software versions, or out-of-band modifications. Reconstitution should not silently construct objects that violate invariants.

You can:

- Validate data on read and raise contextual errors.
- Use migrations to fix legacy data prior to upgrading versions.
- Quarantine corrupted records for handling.
- Provide explicit conversion workflows for historical states no longer newly created.

If business policies have changed, distinguish data valid under old rules from corrupted data. Do not mechanically apply new rules in a way that renders all historical records unloadable.

### 9.3. Do not re-emit domain events during hydration

Reconstituting a Confirmed Order does not mean the OrderConfirmed event just occurred. Domain events are only created when a business behavior actually triggers the event.

If the system uses Event Sourcing, replaying events is a separate mechanism to rebuild state; it must avoid re-executing side effects such as sending emails or charging payments.

## 10. Domain Events and when to publish

A behavior such as submit() or confirm() can record a domain event after invariants are guaranteed:

~~~java
public void submit() {
    requireDraft();
    ensureHasLines();
    ensureDeliveryAddressSelected();

    status = OrderStatus.SUBMITTED;
    domainEvents.add(new OrderSubmitted(id));
}
~~~

The event is recorded after valid state has been updated in memory. However, messages should not be sent externally mid-transaction before data is committed.

A common workflow:

1. Aggregate executes behavior and records domain event.
2. Application layer saves aggregate inside a transaction.
3. After commit succeeds, events are forwarded to handlers or a message publisher.
4. If guaranteed delivery between database and broker is needed, consider a Transactional Outbox.

If the transaction fails, the event has not been published. This avoids the scenario where a consumer receives OrderSubmitted while the order record does not exist or remains in an older state.

## 11. End-to-end example: creating and confirming an order

Suppose the business has these rules:

- An order must belong to a buyer.
- A submitted order must have at least one order line.
- Each order line has a positive quantity and a valid unit price.
- A submitted order must have a delivery address.
- Only submitted orders can be confirmed.
- An order can only be confirmed with valid reservation evidence.

### 11.1. Value Objects protecting their own values

~~~java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }
}

public record OrderLine(
    ProductId productId,
    Quantity quantity,
    Money unitPrice
) {
    public OrderLine {
        Objects.requireNonNull(productId);
        Objects.requireNonNull(quantity);
        Objects.requireNonNull(unitPrice);
    }
}
~~~

### 11.2. Aggregate created in a valid state

~~~java
public final class Order {
    private final OrderId id;
    private final BuyerId buyerId;
    private final List<OrderLine> lines;
    private final ShippingAddress address;
    private OrderStatus status;
    private final List<DomainEvent> events = new ArrayList<>();

    private Order(
            OrderId id,
            BuyerId buyerId,
            List<OrderLine> lines,
            ShippingAddress address) {
        this.id = Objects.requireNonNull(id);
        this.buyerId = Objects.requireNonNull(buyerId);
        this.lines = List.copyOf(lines);
        this.address = Objects.requireNonNull(address);

        if (this.lines.isEmpty()) {
            throw new IllegalArgumentException(
                "An order must contain at least one line"
            );
        }

        this.status = OrderStatus.SUBMITTED;
    }

    public static Order submit(
            OrderId id,
            BuyerId buyerId,
            List<OrderLine> lines,
            ShippingAddress address) {
        Order order = new Order(id, buyerId, lines, address);
        order.events.add(new OrderSubmitted(id));
        return order;
    }

    public void confirm(ReservationConfirmation reservation) {
        if (status != OrderStatus.SUBMITTED) {
            throw new IllegalStateException(
                "Only submitted orders can be confirmed"
            );
        }
        Objects.requireNonNull(reservation);
        if (!reservation.belongsTo(id)) {
            throw new IllegalArgumentException(
                "Reservation does not belong to this order"
            );
        }

        status = OrderStatus.CONFIRMED;
        events.add(new OrderConfirmed(id));
    }

    public List<OrderLine> lines() {
        return lines;
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    public List<DomainEvent> pullDomainEvents() {
        List<DomainEvent> pending = List.copyOf(events);
        events.clear();
        return pending;
    }
}
~~~

The example focuses on design principles; ID types, Value Objects, events, and persistence adapters are assumed to be already defined. In a real system, ReservationConfirmation must protect its own validity, confirm may need to check quantity and reservation expiration as well, and retrieving/publishing events must coordinate with transactions/outbox.

### 11.3. Application layer orchestrating the use case

~~~java
public final class SubmitOrderHandler {
    private final OrderRepository orders;
    private final OrderIdGenerator ids;
    private final UnitOfWork unitOfWork;

    public SubmitOrderHandler(
            OrderRepository orders,
            OrderIdGenerator ids,
            UnitOfWork unitOfWork) {
        this.orders = orders;
        this.ids = ids;
        this.unitOfWork = unitOfWork;
    }

    public OrderId handle(SubmitOrder command) {
        Order order = Order.submit(
            ids.next(),
            command.buyerId(),
            command.lines(),
            command.deliveryAddress()
        );

        unitOfWork.execute(() -> orders.save(order));
        return order.id();
    }
}
~~~

The handler orchestrates the use case and persistence. It does not create an empty Order and call setters. Order creation rules reside in the aggregate/factory; persistence resides in the repository.

## 12. Testing lifecycles and invariants

Tests must verify both valid states and that the system rejects invalid states.

### Testing creation

- Creating an Order with complete data succeeds.
- Creating an Order without a BuyerId is rejected.
- Creating an Order without order lines is rejected when initial state is Submitted.
- Order lines with invalid Quantity cannot be created.
- Passed-in collections cannot be mutated by the caller to alter the Order after creation.

### Testing state transitions

- Draft can receive order lines and an address per rules.
- Draft cannot be submitted when missing order lines.
- Submitted can be confirmed when given a valid reservation.
- Draft cannot be confirmed.
- Confirmed cannot be submitted again.
- Repeated commands behave according to the defined idempotency policy.

### Testing persistence and events

- Reloading an Order preserves its ID and state.
- Hydration does not re-emit OrderSubmitted or OrderConfirmed.
- Transaction rollback does not publish domain events externally.
- Legacy invalid data errors are detected or handled per migration policy.

Do not only check that an exception is thrown. Verify that the object is not partially mutated when a behavior fails:

~~~java
OrderStatus before = order.status();

assertThrows(
    IllegalStateException.class,
    () -> order.confirm(invalidReservation)
);

assertEquals(before, order.status());
~~~

If a behavior consists of multiple steps, validate all conditions before mutating or ensure atomic changes within the aggregate. Avoid partial updates followed by throwing an exception, which leaves the object in a half-baked state.

## 13. Common mistakes

**Creating an empty object and calling setters in bulk.** This creates a window where the object is invalid and depends on call order. Use a constructor or factory with required data.

**Using default values to hide missing information.** Empty IDs, quantity 0, or UNKNOWN status can push bugs deeper into the system. Only use defaults when they have clear business meaning.

**Making every field public or giving it a setter.** Callers can break invariants without going through controlled behavior. Keep fields private and provide business-meaningful methods.

**Confusing Draft with a half-initialized object.** Draft is a valid state if the business defines its permissions, data, and behaviors. If it is merely an unsubmitted form, keep it in the application layer.

**Putting all checks in the Application Service.** Orchestration belongs to the application layer, yet Entity, Value Object, and Aggregate invariants must be protected in the domain model so every call path complies.

**Using an overly simple public constructor for multiple creation paths.** When there are different creation meanings, named factories help express intent and centralize checks.

**Using Builder while allowing building invalid objects.** A Builder only defers object creation; build() must still verify all conditions of the starting state.

**Letting the ORM force exposing business setters.** Persistence concerns must be handled via mapping, field access, or separate persistence models. Do not weaken the domain API just for framework convenience.

**Publishing events before transaction commit.** Consumers can process an event for a change that ultimately rolls back. Use post-commit mechanisms or Transactional Outbox when guarantees are needed.

**Re-running creation behavior when loading old data.** Hydration is not creation. Do not accidentally re-emit events or apply current policies onto history without conversion rules.

**Mutating first and checking later.** If validation fails after modifying several fields, the aggregate may be left in an invalid state. Validate conditions before mutating.

## 14. Practical workflow

When designing a new Entity or Aggregate, you can follow this sequence:

1. Write down the definition and business responsibilities of the object.
2. List invariants that must hold in the starting state.
3. Identify valid states in the lifecycle and conditions for each state.
4. Distinguish required data, optional data, and data only available at later stages.
5. Choose a constructor or factory to produce only valid starting states.
6. Design methods around business behaviors instead of generic setters.
7. Identify the aggregate root and restrict access to internal components.
8. Separate requests/DTOs from domain objects; decide how to handle Draft workflows if needed.
9. Design persistence reconstitution without re-running creation behavior or emitting events.
10. Test invariants, state transitions, rollbacks, and duplicate command handling.

~~~mermaid
flowchart TD
    A["Define responsibilities and lifecycle"] --> B["List invariants"]
    B --> C["Define valid starting states"]
    C --> D["Choose constructor or factory"]
    D --> E["Design state transition behaviors"]
    E --> F["Protect invariants at aggregate root"]
    F --> G["Separate input model and persistence mapping"]
    G --> H["Test creation, transition, hydration, and events"]
~~~

## 15. Checklist before putting an object into use

**Creation**

- Does the object have a clearly defined identity or value?
- Is all required data provided upfront?
- Does the constructor/factory check invariants of the starting state?
- Are any default values hiding missing data?
- Is there any other creation path bypassing validation?

**Lifecycle**

- Are valid states defined?
- Does every behavior check current state?
- Are there public setters for fields that alter invariants?
- Do mutations happen only after all conditions are verified?
- What is the policy for handling duplicate commands and mid-step failures?

**Aggregate and persistence**

- Does the aggregate root control changes to internal components?
- Are collections or mutable objects protected?
- Does hydration preserve identity and state?
- Are special ORM requirements handled without opening arbitrary mutation?
- How is legacy invalid data detected or converted?

**Events**

- Are domain events created only when a business behavior actually occurs?
- Are events published after commit?
- Is a Transactional Outbox or equivalent guarantee needed?
- Does hydration avoid re-emitting events?

A domain object is trustworthy when every creation path places it into a business-permitted state, and every subsequent change passes through rule-protecting behavior. Maintaining this principle catches missing data or invalid states close to their origin, makes the model easier to understand, and lets use cases rely on invariants instead of repeatedly re-checking every field.

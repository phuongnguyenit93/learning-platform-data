# Factory: Creating an Object or Aggregate in a Valid State

An entity or aggregate often cannot be created simply by assigning a few properties. From the moment it comes into existence, it may have to satisfy many conditions: a valid identity, required values already present, related components properly initialized, an appropriate initial state, and business invariants not being violated. If an object is created in a half-complete state and gradually fixed using multiple setters, every piece of code using it has to guess whether it is currently valid or not.

In Domain-Driven Design (DDD), a **Factory** provides a way to create an entity or aggregate that hides initialization details and ensures the new object meets the necessary rules. A factory is especially useful when the creation process involves multiple steps, needs to coordinate multiple value objects or child entities, or must choose an initialization approach based on business meaning. The result of a factory must be an object with a clear state, eligible to participate in the domain model.

This lesson presents the role of a Factory, how to choose between a static factory method and a factory class, how to create an aggregate along with its internal components, how to distinguish new creation from reconstitution from persistence, and how to test to ensure no half-valid object slips into the model.

In `DOMAIN_DRIVEN_DESIGN`, Factory belongs to tactical design alongside Entity, Value Object, Aggregate, Repository, and Domain Event. The goal is to help domain experts and the development team clearly express when an object is created, under what conditions, and in what state it begins its lifecycle.

## 1. Why is a Factory needed?

### 1.1. A simple constructor is not always enough

For a small object, a constructor may be the best approach:

```java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
```

`Quantity` has one value and one clear rule. The caller knows exactly what needs to be provided; the constructor validates the condition immediately.

However, creating an `Order` can be more complex:

- There must be a customer and at least one order line.
- Each order line needs a valid product, quantity, and unit price.
- The delivery address must comply with shipping policies.
- Order lines need to be converted into child entities owned by the Order.
- The total amount or snapshot data needs to be determined according to policy.
- The order must start in a state matching the business action.
- The system may need to record a domain event after successful creation.

If the caller performs all these steps itself, initialization rules easily get duplicated across multiple use cases. One caller might forget to check for an empty list, another caller might set the wrong initial state, and a third caller might create an invalid order line.

A factory consolidates object creation responsibility into one place with a clear name and meaning.

### 1.2. Factory protects a valid state right from creation

A valid object needs to satisfy the necessary conditions before being returned to the caller. For example, an order created in the `PLACED` state must have a customer, at least one order line, and a valid delivery address. You should not create an `Order` missing order lines and hope another service will add them later.

A valid state does not mean the object has completed all work in its lifecycle. An order can be valid in the `DRAFT` state even without payment; a warranty claim can be valid in the `SUBMITTED` state even if not yet approved. What must be ensured is that the initial state accurately reflects a meaningful business stage and all invariants of that stage hold true.

### 1.3. Factory hides how to create, not the business meaning

Callers should clearly state what they want to create:

```java
Order.createDraft(...);
Order.place(...);
WarrantyClaim.submit(...);
Subscription.startTrial(...);
```

These names express business intent better than a constructor with many parameters or a generic chain of setters. A factory should not just be a class with an ambiguous `create()` method if the domain has multiple creation paths with different conditions.

## 2. Where does Factory sit in the DDD model?

### 2.1. Factory and Entity

An entity has identity and a lifecycle. A factory can create a new entity with an identity, required attributes, and a valid initial state. The entity remains responsible for protecting behavior and invariants throughout its subsequent lifecycle.

For example, `Customer.register(...)` can create a new customer. After creation, behaviors such as `changeContactInformation(...)` or `deactivate(...)` still belong to the `Customer` entity if they mutate the customer's own state.

### 2.2. Factory and Aggregate Root

When creating an aggregate, the factory typically creates the aggregate root along with the necessary child entities and value objects. The caller receives the root; internal objects are managed through the root according to aggregate rules.

For example, `Order.place(...)` creates `Order` and its `OrderLine` instances. The caller does not need to create each line manually and attach them to a root in an incomplete state. The aggregate root checks invariants related to the entire order.

A factory can be a static method on the aggregate root, or a separate factory class if the creation process is complex enough. Either way, aggregate boundaries are still determined by invariants and behavior, not by where the factory method is placed.

### 2.3. Factory and Value Object

A value object typically has a simple constructor or static factory method to validate and normalize values:

```java
PhoneNumber.of("+84 912 345 678");
Money.of(new BigDecimal("125000"), Currency.getInstance("VND"));
DateRange.between(start, end);
```

It is not necessary to create a separate factory class for every value object. A public constructor or static factory method is sufficient when the rules are small, do not require coordinating multiple dependencies, and do not have multiple complex creation paths.

### 2.4. Factory and Repository

A factory creates new objects in the domain. A repository provides a way to retrieve and save aggregates that have been created or modified. These two responsibilities should not be mixed.

```text
Application Service
      |
      v
Factory / Aggregate Root  ---> creates valid domain state
      |
      v
Repository                ---> persists aggregate
      |
      v
Persistence
```

A factory does not inherently have to persist the object. An aggregate created in memory is not necessarily committed to the database yet. Persistence and transactions belong to the application/persistence flow.

### 2.5. Factory and Domain Service

A factory focuses on creating an object or aggregate. A domain service represents a business rule that does not naturally belong to a specific entity or value object.

If a business decision needs to be computed before creating the aggregate, a domain service or policy can provide the result to the factory. The factory then uses that result to create a valid object. Do not turn a factory into a container for all policies and workflows simply because it is called at the beginning of a use case.

## 3. Principles of a good Factory

### 3.1. Return a valid object

A factory should not return an object with required fields that are null, uninitialized collections, or an unclear state. If the input data is insufficient, the factory should reject creation and return a meaningful error.

For example, if an order is created from a list of order lines, an empty list needs to be handled immediately. Do not create an `Order` and then let a `validateLater()` method decide whether it can be used.

### 3.2. Name according to business intent

If there are multiple creation paths, method names should express the difference:

```java
Order.createDraft(customerId);
Order.place(customerId, lines, destination);
Order.createReplacementFor(originalOrderId, lines);
```

The three creation paths can have different conditions, initial states, and data sources. Clear names help callers choose the right process and make code easier to read.

### 3.3. Protect invariants in the right place

A factory can check initial conditions, but invariants that must be protected throughout the lifecycle must still reside in the entity or aggregate root. For instance, the factory verifies that a new order has at least one order line; afterwards, `Order.addLine(...)` must still check whether the order state allows adding lines.

Do not check only in the factory and then expose public setters that allow callers to break rules after creation.

### 3.4. Do not expose internal structure

Callers should provide meaningful input data without needing to know the order in which child entities are created, how IDs are generated, how collections are initialized, or how internal state is set up.

The factory can generate `OrderLineId`, normalize lists, compute snapshots, and initialize domain events. Callers should not be forced to know these details.

### 3.5. Do not take over the Application Service's responsibility

An application service typically orchestrates the use case: authenticating the caller, fetching reference data, calling domain services, creating aggregates, saving to the repository, and managing transactions. A factory should not orchestrate an entire workflow across multiple bounded contexts, send emails, call payment APIs, or commit transactions.

If a factory needs external information, the application service can fetch the data first and pass it in. When a domain rule requires an abstraction, the factory can depend on an appropriate interface, but you must avoid turning object creation into a chain of hard-to-control side effects.

## 4. Static Factory Method or Factory Class?

### 4.1. Static factory method

A static factory method is suitable when the creation process is relatively concise, has few dependencies, and can be expressed naturally on the created type itself.

```java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }

    public static Quantity of(int value) {
        return new Quantity(value);
    }
}
```

For an entity:

```java
public final class Customer {
    private final CustomerId id;
    private String displayName;
    private CustomerStatus status;

    private Customer(CustomerId id, String displayName) {
        this.id = Objects.requireNonNull(id);
        this.displayName = requireText(displayName, "displayName");
        this.status = CustomerStatus.ACTIVE;
    }

    public static Customer register(String displayName) {
        return new Customer(CustomerId.newId(), displayName);
    }

    public CustomerId id() {
        return id;
    }
}
```

A private constructor prevents callers from creating `Customer` while bypassing initialization rules. The static method named `register` expresses the business action.

**Pros:** fewer classes, easy to find where creation happens, callers use the domain type directly, and multiple creation paths with distinct names can be provided.

**Limitations:** hard to swap with another implementation if runtime dependencies are needed; complex creation logic can overload the entity with too many responsibilities; static methods are inconvenient when dependencies need to be injected.

### 4.2. Separate Factory class

A factory class is suitable when the creation process has multiple steps, needs to coordinate multiple components, or depends on abstractions such as an ID generator, clock, policy, or calculator.

```java
public final class OrderFactory {
    private final OrderIdGenerator idGenerator;
    private final Clock clock;

    public OrderFactory(OrderIdGenerator idGenerator, Clock clock) {
        this.idGenerator = Objects.requireNonNull(idGenerator);
        this.clock = Objects.requireNonNull(clock);
    }

    public Order place(
        CustomerId customerId,
        List<OrderLineInput> inputs,
        DeliveryDestination destination
    ) {
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(destination);

        if (inputs == null || inputs.isEmpty()) {
            throw new EmptyOrderNotAllowed();
        }

        List<OrderLine> lines = inputs.stream()
            .map(input -> OrderLine.create(
                OrderLineId.newId(),
                input.productId(),
                input.quantity(),
                input.unitPrice()
            ))
            .toList();

        return Order.place(
            idGenerator.nextId(),
            customerId,
            lines,
            destination,
            clock.instant()
        );
    }
}
```

In the example, the factory class generates IDs, converts inputs into child entities, obtains the timestamp, and calls the aggregate root to complete initialization. `Order.place(...)` remains responsible for protecting the Order's invariants. The factory does not replace the root.

**Pros:** dependencies can be injected, easy to swap generators/clocks in tests, separates complex creation logic from the entity, and reusable across multiple use cases.

**Limitations:** adds classes and abstractions; if the factory merely forwards a single `new` call, it may be unnecessary complexity.

### 4.3. Which one to choose?

| Situation | Usually appropriate choice |
|---|---|
| Value object with a few validation rules | Constructor or static factory method |
| Entity with simple creation, no dependencies needed | Static factory method on the entity |
| Aggregate needing child entity creation and initial invariants applied | Static factory on root or separate factory class |
| Needs replaceable ID generator, clock, policy, or calculator | Factory class with injected dependencies |
| Multiple creation processes with different business meanings | Multiple named factory methods or factory classes per use case |
| Creation process is a workflow across multiple bounded contexts | Application service/process manager orchestrates, do not cram everything into a factory |

You do not need to create a generic `Factory` interface for all objects. Use abstractions when there is a real need for substitution or multiple implementations, not just to follow a template.

## 5. End-to-end example: creating a valid Order Aggregate

Suppose a store allows customers to place an order when there is at least one order line, each line has a valid quantity and unit price, the customer is identified, and a delivery address is provided. The new order is created in the `PLACED` state to begin the reservation and payment process.

### 5.1. Defining input value types

```java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value, "OrderId is required");
    }

    public static OrderId newId() {
        return new OrderId(UUID.randomUUID());
    }
}

public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value, "CustomerId is required");
    }
}

public record ProductId(String value) {
    public ProductId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("ProductId is required");
        }
    }
}

public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
```

These value objects protect their own values. The factory does not need to repeat every low-level validation, but it still checks aggregate-level conditions such as a non-empty order line list.

### 5.2. Child entity belonging to Order

```java
public final class OrderLine {
    private final OrderLineId id;
    private final ProductId productId;
    private final Quantity quantity;
    private final Money unitPrice;

    private OrderLine(
        OrderLineId id,
        ProductId productId,
        Quantity quantity,
        Money unitPrice
    ) {
        this.id = Objects.requireNonNull(id);
        this.productId = Objects.requireNonNull(productId);
        this.quantity = Objects.requireNonNull(quantity);
        this.unitPrice = Objects.requireNonNull(unitPrice);
    }

    public static OrderLine create(
        OrderLineId id,
        ProductId productId,
        Quantity quantity,
        Money unitPrice
    ) {
        return new OrderLine(id, productId, quantity, unitPrice);
    }
}
```

In a real design, `OrderLineId` can be created inside `OrderLine.create` or provided by the factory. Choose one place with clear responsibility and avoid letting callers outside the aggregate manage the order line lifecycle directly.

### 5.3. Aggregate root controlling invariants

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private final DeliveryDestination destination;
    private final Instant placedAt;
    private final OrderStatus status;

    private Order(
        OrderId id,
        CustomerId customerId,
        List<OrderLine> lines,
        DeliveryDestination destination,
        Instant placedAt
    ) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.destination = Objects.requireNonNull(destination);
        this.placedAt = Objects.requireNonNull(placedAt);

        if (lines == null || lines.isEmpty()) {
            throw new EmptyOrderNotAllowed();
        }
        this.lines = List.copyOf(lines);
        this.status = OrderStatus.PLACED;
    }

    public static Order place(
        OrderId id,
        CustomerId customerId,
        List<OrderLine> lines,
        DeliveryDestination destination,
        Instant placedAt
    ) {
        return new Order(id, customerId, lines, destination, placedAt);
    }

    public OrderId id() {
        return id;
    }

    public List<OrderLine> lines() {
        return lines;
    }

    public OrderStatus status() {
        return status;
    }
}
```

This is a simplified example with an immutable `OrderLine`. If a child entity has mutating behavior, the root needs to provide coordinating methods and must not return a mutable collection. `List.copyOf` protects the list structure; the elements themselves must also be designed safely.

### 5.4. Factory class creating the entire aggregate

```java
public final class OrderFactory {
    private final OrderIdGenerator idGenerator;
    private final Clock clock;

    public OrderFactory(OrderIdGenerator idGenerator, Clock clock) {
        this.idGenerator = Objects.requireNonNull(idGenerator);
        this.clock = Objects.requireNonNull(clock);
    }

    public Order place(
        CustomerId customerId,
        List<OrderLineInput> inputs,
        DeliveryDestination destination
    ) {
        if (inputs == null || inputs.isEmpty()) {
            throw new EmptyOrderNotAllowed();
        }

        List<OrderLine> lines = inputs.stream()
            .map(input -> OrderLine.create(
                OrderLineId.newId(),
                input.productId(),
                input.quantity(),
                input.unitPrice()
            ))
            .toList();

        return Order.place(
            idGenerator.nextId(),
            customerId,
            lines,
            destination,
            clock.instant()
        );
    }
}
```

Here, the factory class coordinates component creation and supplies the ID/timestamp. The aggregate root remains the final guardian of invariants. Checking for an empty list in the factory helps fail fast; checking again inside the root protects the invariant even if another caller invokes `Order.place` directly.

### 5.5. Application service orchestrating the use case

```java
public final class PlaceOrderHandler {
    private final OrderFactory orderFactory;
    private final OrderRepository orderRepository;

    public PlaceOrderHandler(
        OrderFactory orderFactory,
        OrderRepository orderRepository
    ) {
        this.orderFactory = orderFactory;
        this.orderRepository = orderRepository;
    }

    public OrderId handle(PlaceOrderCommand command) {
        Order order = orderFactory.place(
            command.customerId(),
            command.lines(),
            command.destination()
        );

        orderRepository.save(order);
        return order.id();
    }
}
```

The application service is responsible for the use case and transactions at the application layer. In a real system, it may need to verify permissions, fetch price quotes, or check reference data before calling the factory. These steps do not necessarily belong in the factory.

## 6. When does a Factory need to depend on other services?

### 6.1. ID Generator and Clock

A factory class can depend on abstractions to generate IDs or obtain timestamps:

```java
public interface OrderIdGenerator {
    OrderId nextId();
}
```

This allows tests to use fixed IDs and fixed times. For small applications, calling `UUID.randomUUID()` and `Instant.now()` directly may suffice; however, when determinism, synchronization, or custom ID generation policies are needed, abstractions are helpful.

### 6.2. Domain Policy or Calculator

If initialization rules require complex calculations, the factory can use a domain policy or calculator:

```text
OrderFactory
  ├── OrderIdGenerator
  ├── Clock
  └── InitialPricingPolicy
```

For example, a policy determining whether a new order is eligible for a deposit can be applied before creating the aggregate. However, distinguish between results computed from input data and data that must be queried from other systems.

### 6.3. Do not arbitrarily query repositories inside a Factory

A factory generally should not call multiple repositories to load Customer, Product, Inventory, and Pricing to create an Order. That turns the factory into a use-case orchestrator and introduces hard-to-control dependencies.

The application service should retrieve the necessary data through appropriate ports, verify relevant permissions and policies, and then pass the validated data or results into the factory. If creation genuinely requires a domain service, pass an abstraction with domain meaning and clearly bound its responsibility.

### 6.4. Do not perform external side effects inside a Factory

A factory should not send emails, call payment gateways, publish messages, or commit transactions. These side effects can fail after the object is created, leaving the in-memory state and external systems out of sync.

A factory can record domain events in the aggregate or return an object containing events to be processed. The application service/persistence flow will save the aggregate and outbox within an appropriate transaction, and only then publish the messages.

## 7. Factory for multiple creation paths

### 7.1. Method names express the initial state

An entity can be created through multiple valid workflows:

```java
Subscription.startTrial(customerId, planId, trialPeriod);
Subscription.activatePaid(customerId, planId, paymentReference);
Subscription.migrateFromLegacy(legacySnapshot);
```

These methods do not merely differ in input data. They can start in different states and be subject to different business conditions.

Do not create a single `create(...)` method with a bunch of nullable parameters like `trialPeriod`, `paymentReference`, and `legacySnapshot` and then infer branches based on which field has a value. Named factory methods help express intent and eliminate invalid combinations.

### 7.2. Factory by type or policy

If there are multiple variants for creating an object, separate factory classes can be used by type:

- `TrialSubscriptionFactory` creates a trial subscription.
- `PaidSubscriptionFactory` creates a paid subscription.
- `ImportedCustomerFactory` converts imported data into a domain Customer.

Only split into multiple classes when each class has genuinely different responsibilities or dependencies. If only a parameter differs, named methods may be simpler.

### 7.3. Do not use a Factory to hide required data

A factory should not silently fill in default values that lack business justification. If a delivery address is missing, do not fabricate an empty address just to let the constructor run. If the initial state is undetermined, clarify the policy instead of picking `PENDING` as a convenient placeholder.

Default values should only be used when the business clearly defines their meaning and scope.

## 8. Factory and Builder: differing in purpose

A Builder helps construct an object with many parameters or optional configurations step by step. A Factory focuses on creating an object according to a specific business intent and rules.

| Criterion | Factory | Builder |
|---|---|---|
| Purpose | Create a valid entity/aggregate according to a business workflow | Construct an object with multi-step or multi-option configuration |
| Language | `Order.place(...)`, `Subscription.startTrial(...)` | `Report.builder().title(...).format(...).build()` |
| Focus | Creation intent, invariants, and initial state | Collecting and organizing parameters |
| Result | Usually an entity or aggregate with a lifecycle | Can be a domain object, DTO, configuration, or document |
| Validation | Must guarantee domain initialization rules | `build()` must validate so it does not return an invalid object |

A Builder can be used inside a factory to organize input data, but callers should not be allowed to arbitrarily call setters on a builder and produce an aggregate in an invalid state. If a builder is used for the domain, `build()` must still protect invariants or delegate final creation to a factory/root.

## 9. Creation vs. Reconstitution from Persistence

### 9.1. Business creation

Business creation starts a new lifecycle. Rules such as registration eligibility, initial state, ownership, ID generation, and creation events need to be applied.

For example, `Order.place(...)` may require a valid customer, at least one order line, and a delivery address.

### 9.2. Reconstitution

When a repository loads an existing aggregate from the database, it needs to reconstruct the object from the saved state. This is **reconstitution**, not a new business creation action.

If the repository calls `Order.place(...)` again for old data, the system might:

- Generate a new ID instead of keeping the saved ID.
- Reset the initial state, losing the current state.
- Re-emit the `OrderPlaced` event even though the order was already placed earlier.
- Apply current policies to data created under older policies.

Therefore, the reconstitution path needs to preserve the saved identity, state, and historical data, while handling schema/version compatibility if needed.

### 9.3. Separating creation and reconstitution paths

One design approach is to use a constructor/factory dedicated to new creation and a separate reconstitution mechanism in the persistence adapter:

```text
Business creation:
  OrderFactory.place(command)
      -> check creation rules
      -> generate ID and initial state
      -> record creation event

Reconstitution:
  OrderRepository.findById(id)
      -> read record
      -> mapper restores saved ID, state, and data
      -> return existing aggregate
```

Do not expose a public `restore(...)` method to all callers if it allows creating arbitrary aggregates from invalid states. This mechanism should typically be restricted to the persistence module or an appropriate package.

### 9.4. ORM and default constructors

Some ORMs require a no-argument constructor or reflection mechanism to hydrate objects. This is a persistence requirement, not a reason to allow the application to create domain entities with missing data.

You can use a separate persistence model, a mapper, or a constructor with appropriate access visibility to separate ORM requirements from the domain's creation API. If sharing a class between domain and ORM, ensure external callers still cannot create half-valid objects.

## 10. Factory and Domain Event

### 10.1. Recording creation events

A creation action can produce a domain event if the business cares about it:

- `CustomerRegistered`
- `OrderPlaced`
- `SubscriptionStarted`
- `WarrantyClaimSubmitted`

The event name must reflect what actually happened. If the factory only created a draft, the event could be `OrderDraftCreated`; do not emit `OrderPlaced` if the order has not actually been placed by business definition.

### 10.2. Recording an event does not mean publishing immediately

A factory or aggregate can record events in memory. The application/persistence layer must ensure events are persisted and safely published after the transaction commits, for example via a transactional outbox.

```text
Factory creates Aggregate
        |
        v
Aggregate records Domain Event
        |
        v
Repository saves Aggregate + Outbox in transaction
        |
        v
Transaction commits
        |
        v
Outbox publisher emits event
```

If published directly inside the factory before saving, consumers could receive an event for an aggregate that is not yet committed or ultimately gets rolled back. A factory should not manage message brokers or networks directly.

### 10.3. Do not emit an event just because a constructor is called

Not every object construction is a business event. Creating a `Money` value object or reconstituting an aggregate from the database typically does not create an event. Events are only needed when something meaningful in the domain has occurred and other parties need to know.

## 11. Error handling during object creation

### 11.1. Distinguish invalid input from unmet business conditions

Some errors are malformed input data, such as zero quantity or a missing ID. Other cases are business rules rejecting the action, such as a customer not being allowed to place an order or a product no longer being sold.

Do not use a single generic exception for all cases. Error names should help the application service and caller understand what can be done next.

### 11.2. Exception or Result?

For programming errors or invariant violations that callers should not ignore, a domain exception may be appropriate. For expected rejections in a business flow, you can use `Result`, `Either`, or a clearly categorized result type.

Conceptual example:

```java
public sealed interface CreateOrderResult {
    record Created(Order order) implements CreateOrderResult {}
    record Rejected(String reason) implements CreateOrderResult {}
}
```

This result type is suitable when rejection is a normal outcome that the caller needs to present or handle. The choice depends on codebase conventions; what matters is never returning a half-valid aggregate to represent failure.

### 11.3. Do not silently create a wrong default state

If a required piece of data is missing, the factory should reject creation. Do not use empty strings, dummy IDs, default dates, or an `UNKNOWN` status to fill gaps if the business does not define them.

An `UNKNOWN` value can be valid if the domain genuinely has an unknown state, such as an undetermined payment result after a timeout. However, that must be a meaningful state with a follow-up process, not a way to bypass validation.

## 12. Testing a Factory

A factory should be tested at the domain level without database dependencies if creation does not require persistence.

### 12.1. Testing successful creation

```java
@Test
void createsOrderWithValidInitialState() {
    OrderFactory factory = new OrderFactory(
        () -> new OrderId(UUID.fromString(
            "123e4567-e89b-12d3-a456-426614174000"
        )),
        Clock.fixed(
            Instant.parse("2026-11-18T03:00:00Z"),
            ZoneOffset.UTC
        )
    );

    Order order = factory.place(
        customerId(),
        List.of(validLineInput()),
        validDestination()
    );

    assertEquals(OrderStatus.PLACED, order.status());
    assertEquals(1, order.lines().size());
    assertNotNull(order.id());
}
```

The test verifies that the factory creates all components and the correct initial state. Fixed IDs and time make the results repeatable.

### 12.2. Testing invalid data

```java
@Test
void rejectsOrderWithoutLines() {
    OrderFactory factory = testOrderFactory();

    assertThrows(EmptyOrderNotAllowed.class,
        () -> factory.place(
            customerId(),
            List.of(),
            validDestination()
        ));
}
```

Do not just check that an exception is thrown; verify that no repository writes, event publishing, or external side effects occurred when creation was rejected.

### 12.3. Testing aggregate invariants

A factory can create a valid aggregate, but subsequent behaviors still need to be tested. For example, after an Order is confirmed, adding an order line must be rejected according to policy. This confirms that invariants are protected by the aggregate root rather than only by the factory.

### 12.4. Testing reconstitution separately

Repository tests should confirm that reloading an aggregate preserves its ID, state, snapshots, and historical data. Creation events must not be re-emitted when merely hydrating old data.

## 13. Factory design process

You can follow these steps:

```mermaid
flowchart TD
    A[Identify business intent for creating the object] --> B[List required data and initial invariants]
    B --> C[Choose entity/aggregate root owning the state]
    C --> D[Identify value objects and child entities to create]
    D --> E{Simple creation process?}
    E -->|Yes| F[Constructor or static factory method]
    E -->|No| G[Factory class with necessary dependencies]
    F --> H[Return valid object]
    G --> H
    H --> I[Application service persists via Repository]
    I --> J[Commit and publish event safely if needed]
    H --> K[Test valid and rejected cases]
```

Before implementing, answer:

1. For which business action is the object created?
2. Who has permission to request creation?
3. Which data is required and which is optional?
4. Which invariants must hold immediately after creation?
5. What does the initial state mean?
6. What are the valid creation paths and how do they differ?
7. Do child entities or value objects need to be created at the same time?
8. Does the factory need an ID generator, clock, or domain policy?
9. What data must the application service fetch beforehand?
10. What event actually occurred and when is it published?
11. Is the reconstitution path from persistence separated from the creation path?
12. Can the factory be tested without a database or external systems?

## 14. Common mistakes

**Creating an empty object and calling multiple setters.** The object may be used before having enough data. Use a constructor or factory that requires mandatory data upfront.

**A factory that only renames a constructor.** If the method adds no meaning, validation, or hiding of creation logic, a separate factory might not be needed.

**One giant factory creating every kind of object.** Creation responsibility should be tied to a specific concept or process. Split by domain meaning, rather than lumping every `create()` into a utility class.

**A factory orchestrating the entire workflow.** Calling APIs, sending emails, committing transactions, and publishing messages belong to the application/infrastructure flow. The factory focuses on creating a valid object.

**Factory skipping invariants because the caller already checked.** Do not trust every caller to comply. The aggregate root and value objects must protect the rules belonging to them.

**Using the same method for all initial states.** Nullable parameters and boolean flags make invalid combinations easy to slip in. Use named factory methods that express each intent.

**Using a factory to recreate objects when the repository loads data.** Reconstitution must preserve existing ID, state, and history; do not re-run new creation business logic.

**Publishing domain events directly inside the factory.** Recording an event in memory is different from publishing it to the system. Tie publishing to a transaction/outbox.

**Using Builder instead of Factory without validating the result.** A builder can allow missing data or invalid combinations. `build()` must still validate or delegate to the aggregate root.

**Premature abstraction.** You do not need an interface or separate factory class when a simple static method already meets the need.

## 15. Factory and creation lifecycle checklist

Before considering a factory complete, verify:

- [ ] The factory name accurately expresses business intent.
- [ ] Required data is demanded right at creation time.
- [ ] Value objects validate their own values.
- [ ] Aggregate root validates invariants spanning the whole aggregate.
- [ ] Child entities are created and attached to the root according to ownership.
- [ ] Initial state has clear business meaning.
- [ ] No required fields are null or collections uninitialized.
- [ ] Callers cannot bypass the factory to create half-valid objects.
- [ ] Dependencies like ID generator and clock are injected in a controlled manner.
- [ ] Factory does not perform side effects or commit transactions.
- [ ] Application service is responsible for orchestration and saving via the repository.
- [ ] New creation is separated from reconstitution from persistence.
- [ ] Domain events are only published after data is safely committed.
- [ ] There are tests for successful creation, invalid data, and initial invariants.

## 16. Self-check questions

1. What problem does a Factory solve when creating an aggregate with multiple child entities?
2. Why can an object in the `DRAFT` state still be a valid object?
3. When is a static factory method more appropriate than a factory class?
4. When is a factory class with injected dependencies a reasonable choice?
5. Why shouldn't a Factory call multiple repositories and external APIs to orchestrate an entire use case?
6. Why shouldn't a creation factory be used to reconstitute an aggregate from the database?
7. Does an aggregate recording a domain event mean the event has been published?
8. If a factory creates an Order without order lines and the caller plans to add them later, what should be reviewed?

**Suggested answers:**

- Question 1: A factory hides the creation sequence, constructs the necessary components, and ensures initial invariants before returning the aggregate root.
- Question 2: `DRAFT` is a meaningful business stage if draft rules are satisfied. Valid does not mean the entire lifecycle is complete.
- Question 3: When the creation process is concise, has few dependencies, and can be expressed naturally on the created type.
- Question 4: When an ID generator, clock, policy, or multi-component coordination logic is needed, and you want to swap dependencies in tests.
- Question 5: Doing so turns the factory into an application service, mixing object creation responsibility with workflow, transactions, and side effects.
- Question 6: A creation factory may generate new IDs, states, and events; reconstitution must preserve saved identity, state, and history.
- Question 7: No. Recording an event in the aggregate registers the domain occurrence; publishing must be coordinated with persistence/transactions, typically via an outbox.
- Question 8: Determine whether an Order actually has a valid state without order lines. If an order is only valid once it has at least one line, the factory must require order lines at creation time. If an empty draft is a valid stage, model its meaning and rules explicitly.

## Conclusion

A Factory helps create entities or aggregates according to a clear business intent and returns an object that satisfies initialization conditions. For simple processes, a constructor or static factory method is usually enough; for complex processes with dependencies, a factory class may be more suitable. The aggregate root remains responsible for protecting invariants throughout the lifecycle, the application service orchestrates the use case, and the repository persists the object. Separating creation from reconstitution and tying domain event publishing to safe transactions makes the object lifecycle clear, testable, and far less likely to produce half-valid states.

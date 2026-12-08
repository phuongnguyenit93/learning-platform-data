# Hiding Complex Initialization Processes from Callers

In Domain-Driven Design (DDD), creating a business object can require many steps: checking conditions, creating value objects, establishing relationships, applying policies, generating identifiers, and ensuring aggregate invariants. If every caller must know and perform these steps, initialization rules will be duplicated and objects may be created in invalid states.

A **Factory** provides an object creation point with business meaning and hides initialization details from callers. The caller expresses what it wants to create; the factory is responsible for building the object or aggregate correctly. As a result, the domain model controls the initial state, while the application layer does not need to know which constructor to call, the order of object creation, or how internal components are wired together.

A Factory is not merely a class with a `create()` method. It is a way to place object creation responsibility where enough rules are understood and valid results can be guaranteed. A factory should focus on creation; behavior throughout the lifecycle still belongs to the corresponding entity, value object, or aggregate.

## 1. Why hide the initialization process?

Consider opening a credit account. To create a `CreditAccount`, the system may need to:

- Verify the customer is eligible to open an account.
- Determine the credit limit based on customer tier and risk policy.
- Normalize currency and amounts using value objects.
- Generate an account identifier.
- Set initial state, effective date, and policy version.
- Create initial components such as available limit or status history.
- Verify invariants before exposing the aggregate to the rest of the application.

If controllers or application services do all of this themselves, the caller must know the aggregate's internal structure. Another caller such as a batch job, message consumer, or CLI might miss a step. When initialization policies change, many places must be updated simultaneously.

Example of scattered initialization:

```java
CreditAccount account = new CreditAccount();
account.setCustomerId(customerId);
account.setCurrency(currency);
account.setCreditLimit(limit);
account.setAvailableLimit(limit);
account.setStatus(AccountStatus.ACTIVE);
account.setOpenedAt(clock.instant());
```

This snippet allows the caller to produce intermediate states that lack data or are inconsistent. It also exposes which fields must be initialized and how fields relate to each other.

A more meaningful object creation API:

```java
CreditAccount account = creditAccountFactory.openFor(customer, offer);
```

The caller expresses business intent. The factory checks conditions, applies policies, and returns an already valid aggregate.

### 1.1. Common problems

**Incomplete initialization.** An empty constructor with multiple setters allows the object to exist while required fields are unset.

**Duplicated rules.** Multiple callers validate conditions, compute defaults, or create child objects in slightly different ways.

**Exposed internal structure.** Callers must know object creation order, value object types, child entity relationships, and identifier generation.

**Hard-to-change policies.** When initialization rules change, multiple callers must be updated; some places can easily be missed.

**Inconsistent aggregate creation.** A child entity might be created independently and attached to the aggregate later, leaving invariants true only after a sequence of steps the caller must remember.

**Confusing creation with reloading.** Using the same initialization path for new objects and objects read from the database can re-apply default rules or emit wrong events.

## 2. What is a Factory in DDD?

A Factory is a specialized object or method responsible for creating a complex object. It hides the creation process and returns an instance that meets validity conditions.

In DDD, a factory is typically used when:

- Creating an entity or aggregate involves multiple steps and rules.
- The constructor requires many technical parameters or hard-to-understand internal structures.
- Creating the object requires coordinating multiple child objects.
- Initialization rules belong to business knowledge and need a single place for maintenance.
- Callers should not know concrete implementations or initialization order.

A factory is not mandatory for every class. A small value object like `EmailAddress` can have a static factory method. A simple entity can be created using an explicit constructor. Only add a factory when it makes the object creation API easier to understand or protects important invariants.

### 2.1. The factory's result must be valid

A factory should not return a half-complete aggregate and require the caller to keep calling setters. The creation contract should guarantee that when the method succeeds, the object is already in a valid initial state per its invariants.

Example:

```java
public final class EmailAddress {
    private final String value;

    private EmailAddress(String value) {
        this.value = value;
    }

    public static EmailAddress of(String rawValue) {
        Objects.requireNonNull(rawValue, "email is required");
        String normalized = rawValue.trim().toLowerCase(Locale.ROOT);
        if (!normalized.matches("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$")) {
            throw new InvalidEmailAddressException(rawValue);
        }
        return new EmailAddress(normalized);
    }

    public String value() {
        return value;
    }
}
```

The caller simply calls `EmailAddress.of(input)`. The constructor is hidden so nobody can create an unnormalized or unvalidated email. The format check in the example is illustrative; real systems need to choose a validation policy appropriate for the business and supported email address standards.

## 3. Common forms of factories

### 3.1. Controlled constructor

For small objects, a constructor can be the simplest factory. It receives required data, validates invariants, and creates a valid instance.

```java
public final class Quantity {
    private final int value;

    public Quantity(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        this.value = value;
    }

    public int value() {
        return value;
    }
}
```

When a constructor is simple, has clear parameter names, and has no complex workflow, there is no need to add a separate factory class just to call `new`.

### 3.2. Static factory method

A static factory method is a static method whose name describes the creation intent. It is suitable when there are multiple valid creation paths or when you want to hide the constructor.

```java
public final class OrderId {
    private final UUID value;

    private OrderId(UUID value) {
        this.value = Objects.requireNonNull(value);
    }

    public static OrderId generate() {
        return new OrderId(UUID.randomUUID());
    }

    public static OrderId from(String value) {
        return new OrderId(UUID.fromString(value));
    }

    public UUID value() {
        return value;
    }
}
```

The name `generate()` indicates a new identifier is generated; `from()` indicates an existing value is converted into a domain type. Method names clarify intent better than a contextless constructor accepting `String` or `UUID`.

Static factories work well when no external dependencies are needed. If a clock, policy, sequence generator, or repository is needed, a factory object is usually more appropriate since it can receive dependencies via its constructor.

### 3.3. Factory object

A factory object is a class responsible for creating other objects. It is useful when the creation process needs dependencies, policies, or multi-step coordination.

```java
public final class OrderFactory {
    private final OrderIdGenerator idGenerator;
    private final Clock clock;

    public OrderFactory(OrderIdGenerator idGenerator, Clock clock) {
        this.idGenerator = idGenerator;
        this.clock = clock;
    }

    public Order createFor(CustomerId customerId, List<OrderLineInput> inputs) {
        if (inputs.isEmpty()) {
            throw new EmptyOrderException();
        }

        List<OrderLine> lines = inputs.stream()
            .map(input -> new OrderLine(
                ProductId.from(input.productId()),
                new Quantity(input.quantity()),
                input.unitPrice()
            ))
            .toList();

        return Order.open(
            idGenerator.nextId(),
            customerId,
            lines,
            clock.instant()
        );
    }
}
```

The factory receives the necessary components, creates value objects and child entities, and then invokes the aggregate's controlled initialization point. The caller does not need to know how IDs are generated, time is obtained, or each `OrderLine` is built.

### 3.4. Factory method in an abstraction

When multiple product types follow the same contract, a factory interface can be declared:

```java
public interface PaymentMethodFactory {
    PaymentMethod create(PaymentMethodDetails details);
}
```

Implementations can create payment methods according to the chosen type or policy. However, do not create abstractions merely to look flexible. If there is only one creation path and no reason to swap implementations, a concrete class is sufficient.

## 4. Factory and Aggregate Root

The Aggregate Root is responsible for protecting invariants within the aggregate boundary. Therefore, creating an aggregate should typically go through an initialization point that ensures all necessary components are established.

There are two common approaches:

- The Aggregate Root provides static factory methods or named constructors when the creation process is tightly coupled to the aggregate itself and needs no external dependencies.
- A separate factory object creates the aggregate when the process is complex, needs to coordinate multiple objects, or depends on policies, a clock, or an ID generator.

Example of the `Order` aggregate controlling its own initial state:

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private final Instant openedAt;
    private OrderStatus status;

    private Order(OrderId id, CustomerId customerId,
                  List<OrderLine> lines, Instant openedAt) {
        if (lines == null || lines.isEmpty()) {
            throw new EmptyOrderException();
        }
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.lines = List.copyOf(lines);
        this.openedAt = Objects.requireNonNull(openedAt);
        this.status = OrderStatus.DRAFT;
    }

    public static Order open(OrderId id, CustomerId customerId,
                             List<OrderLine> lines, Instant openedAt) {
        return new Order(id, customerId, lines, openedAt);
    }

    public void submit() {
        if (status != OrderStatus.DRAFT) {
            throw new InvalidOrderTransitionException(status, OrderStatus.SUBMITTED);
        }
        status = OrderStatus.SUBMITTED;
    }
}
```

A private constructor prevents callers from creating the aggregate with an arbitrary field combination. `Order.open()` expresses the intent of creating a new order. `submit()` is a post-creation lifecycle behavior, not an arbitrary configuration step.

An external factory can take responsibility for generating IDs and timestamps, while the aggregate remains responsible for protecting internal invariants. This division avoids turning the factory into a container for all business behaviors.

### 4.1. Do not create detached child entities and attach them arbitrarily

If `OrderLine` only has meaning inside an `Order`, callers should not create `OrderLine` and save it independently via a separate repository. The factory or aggregate root should create and manage it to protect relationships and invariants.

For example, if the total order quantity must be greater than 0, or the total amount must be computed from the order lines, the aggregate must ensure components are created synchronously. Do not let callers mutate the lines list and update the total in two separate operations.

### 4.2. Factory does not replace aggregate behavior

A factory establishes the initial state. Once the aggregate is created, subsequent changes must go through business behaviors such as `addLine()`, `submit()`, `cancel()`, or `approve()`. If the factory keeps mutating the object after returning it or is used to perform every change, responsibility boundaries become confusing.

## 5. Hiding complex creation policies and processes

A factory can coordinate policies and dependencies to create objects. What matters is that the caller only supplies the necessary data and intent; it does not have to drive every technical step.

### 5.1. Example: opening an account by product package

Suppose a customer selects a credit package. The initial credit limit depends on the customer tier and currently active policy. Instead of letting the application service know the formula, model the policy:

```java
public interface InitialCreditLimitPolicy {
    Money determineLimit(CustomerProfile customer, CreditProduct product);
}

public final class CreditAccountFactory {
    private final InitialCreditLimitPolicy limitPolicy;
    private final CreditAccountIdGenerator idGenerator;
    private final Clock clock;

    public CreditAccountFactory(InitialCreditLimitPolicy limitPolicy,
                                CreditAccountIdGenerator idGenerator,
                                Clock clock) {
        this.limitPolicy = limitPolicy;
        this.idGenerator = idGenerator;
        this.clock = clock;
    }

    public CreditAccount open(CustomerProfile customer, CreditProduct product) {
        if (!customer.isEligibleFor(product)) {
            throw new CustomerNotEligibleException(customer.id(), product.id());
        }

        Money initialLimit = limitPolicy.determineLimit(customer, product);
        if (initialLimit.isZeroOrNegative()) {
            throw new InvalidInitialCreditLimitException(initialLimit);
        }

        return CreditAccount.open(
            idGenerator.nextId(),
            customer.id(),
            product.id(),
            initialLimit,
            clock.instant()
        );
    }
}
```

The factory checks opening eligibility, calls the policy to determine the limit, and creates the aggregate. `InitialCreditLimitPolicy` can be a domain policy if the formula carries business meaning; the implementation can use a policy table or external configuration via an adapter.

Do not let the factory access the database directly or call a concrete HTTP client. If external data is needed, pass in data already loaded by the application or define an appropriate abstraction. This keeps the factory easy to test and prevents the domain from depending on infrastructure.

### 5.2. Distinguishing input data and dependencies

A factory typically receives two groups of information:

- **Creation input:** data describing the object to be created, e.g., customer, product, order lines, delivery address.
- **Creation dependency:** components supporting the creation process, e.g., clock, ID generator, or domain policy.

Do not stuff technical dependencies into commands like `EntityManager`, `ApplicationContext`, or `HttpServletRequest`. Those dependencies are injected into the factory at the composition root. Factory inputs should express meaningful business data.

### 5.3. When a factory needs information from external systems

If creation needs to check another system, there are two directions:

1. The application service fetches the necessary data via a port, then passes the verified data into the factory.
2. The factory receives a domain-facing port if the query is an inseparable part of the creation decision and has a clear rationale.

Consider transaction boundaries and latency. Do not keep a database transaction open while calling an external service. If creation depends on a multi-step process or can fail after reserving resources, model states and reservations rather than assuming the factory can complete everything atomically.

## 6. Factory Method, Builder, and Abstract Factory

These design patterns can all support initialization, but they solve different problems.

| Pattern | Primary purpose | When appropriate |
|---|---|---|
| Constructor / Static Factory Method | Create an object via a named, controlled API | Simple object or with a few clear creation paths |
| Factory Object | Encapsulate a multi-step or dependency-requiring creation process | Creating complex aggregates needing policy/clock/ID generator |
| Factory Method pattern | Allow subclasses to decide the concrete implementation to instantiate | When there is a hierarchy and product selection ties to polymorphism |
| Abstract Factory | Create a family of related objects without exposing concrete classes | Need compatible sets of objects per variant or environment |
| Builder | Construct an object with many options step by step | Configuring many optional parameters, especially when a fluent API is needed |

### 6.1. Factory Method pattern

The Factory Method pattern uses an object-creation method overridden by subclasses. It is useful when a base class orchestrates a process while the concrete product type is decided by the implementation.

```java
abstract class PaymentProcessor {
    public final Receipt process(PaymentRequest request) {
        Payment payment = createPayment(request);
        payment.validate();
        return payment.execute();
    }

    protected abstract Payment createPayment(PaymentRequest request);
}

final class CardPaymentProcessor extends PaymentProcessor {
    @Override
    protected Payment createPayment(PaymentRequest request) {
        return new CardPayment(request);
    }
}
```

This illustrates the object-oriented pattern. In DDD, use it only when choosing the object type is truly a meaningful business variant or extension point. Do not create a class hierarchy just to wrap a constructor.

### 6.2. Abstract Factory

Abstract Factory provides an interface to create a family of related objects. For example, a system might create sets of policies and services corresponding to corporate or individual contract types. Objects within the same family must be compatible with each other.

```java
public interface ContractPolicyFactory {
    PricingPolicy pricingPolicy();
    ApprovalPolicy approvalPolicy();
    CreditPolicy creditPolicy();
}
```

Callers use the interface without knowing the implementation for which contract type. This pattern is only useful when multiple families of objects must be swapped together; if merely creating a single aggregate, a simple factory object is usually easier to understand.

### 6.3. Builder

Builder supports creating objects with many optional attributes. However, a builder exposing individual setters can allow creating states missing invariants if `build()` does not validate thoroughly.

```java
OrderDraft draft = OrderDraft.builder()
    .customer(customerId)
    .deliveryAddress(address)
    .addLine(productId, quantity)
    .build();
```

A builder can fit configurations or a draft that is not yet an official aggregate. If `Order` is an aggregate with committed invariants, `build()` must validate and only return a valid `Order`. Do not use a builder to create a half-complete object and allow every caller to decide for itself when the object is ready.

## 7. Distinguishing creation from reconstitution from persistence

A key point in DDD is that **creating a new entity** differs from **reconstituting an existing entity** from a database or event store.

During creation, the system needs to apply opening policies, default values, and creation events. During reconstitution, saved data must be accurately restored; do not generate a new ID, reset the creation date, re-apply default values, or re-emit the `AccountOpened` event.

### 7.1. Repository is responsible for re-establishing the aggregate

Callers typically use a repository:

```java
Order order = orderRepository.findById(orderId)
    .orElseThrow(() -> new OrderNotFoundException(orderId));
```

The repository adapter reads persistence data, maps it back to the domain model, and returns the aggregate. It can use an internal constructor/factory dedicated to reconstitution, but this path must not apply the rules of a new creation operation.

Two APIs can be conceptually distinguished:

```java
Order.open(...);          // Create a new order, apply initialization policies
Order.reconstitute(...);  // Restore an already existing state
```

`reconstitute()` should usually have its access restricted to an appropriate module or package so business callers do not use it to bypass invariants. Repositories or mappers are the components permitted to use the reconstitution path.

### 7.2. Reconstitution does not mean skipping all checks

Reconstitution should not re-run initialization policies as if the object were new. However, persistence data still needs basic integrity and version compatibility checks. If old data no longer satisfies the current model, the system needs an explicit data migration or upgrade strategy.

For example, an account opened last year may have a credit limit under an old policy. When reading it back, do not automatically apply the latest limit simply because the current creation factory uses a different policy. Changing a credit limit must be an intentional business behavior with a history.

## 8. Lifecycle of objects and aggregates

A factory creates the initial state, yet an entity or aggregate typically continues through multiple states. The lifecycle should be modeled using explicit behaviors rather than allowing arbitrary field mutations.

Example order lifecycle:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Order.open()
    DRAFT --> SUBMITTED: submit()
    SUBMITTED --> APPROVED: approve()
    SUBMITTED --> REJECTED: reject()
    APPROVED --> FULFILLING: startFulfillment()
    FULFILLING --> COMPLETED: complete()
    DRAFT --> CANCELLED: cancel()
    SUBMITTED --> CANCELLED: cancel() per policy
    APPROVED --> CANCELLED: cancel() if allowed
```

The states and transitions above are only examples. The real domain must define conditions, execution permissions, deadlines, and exceptions for each transition.

### 8.1. Separating creation and state transitions

Do not use a single factory to create objects in any arbitrary state, such as `Order.create(status)` allowing callers to pick `COMPLETED` immediately upon opening an order. States after initialization are usually the result of a sequence of business behaviors.

The API should reflect intent:

```java
Order order = orderFactory.createDraft(command);
order.submit();
order.approve(approval);
```

If there is a historical data import or migration process needing to create an aggregate in a completed state, use a controlled import/migration use case or a separate reconstitution path. Do not broaden the creation API for all callers just for one special case.

### 8.2. Do not let incomplete objects escape

An object should not be registered in a repository, emit events, or be passed to another thread before all initialization invariants are ensured. For an aggregate with multiple child objects, create all of them within the scope of the factory/aggregate root before returning the result.

If initialization requires a long-running process across multiple services, do not keep an object in memory as if it were already complete. Create a process aggregate or process manager with states such as `PENDING`, `READY`, `FAILED` and valid transitions.

## 9. Factory and Domain Event

Creating an aggregate can produce domain events such as `OrderOpened`, `AccountCreated`, or `ReservationStarted`. Events express meaningful things that happened in the business.

A factory can initialize events or the aggregate can record internal events during creation. However, events should only be published after the operation is accepted and the transaction commits successfully. If published directly from the factory before persisting data, consumers may receive events for an aggregate that ultimately fails to commit.

A common approach:

1. Factory creates a valid aggregate.
2. Aggregate records domain events in internal state.
3. Application service saves the aggregate and outbox record in the same transaction.
4. Publisher emits outbox events after commit.
5. Consumers process events idempotently.

Not every factory needs to emit events. If an event describes the business outcome of the creation operation, the aggregate or domain operation can record it; application/infrastructure takes responsibility for storing and delivering the event externally.

## 10. Factory in application architecture

A factory is typically called from an application service. The application receives a command, loads necessary data, calls the factory, and saves the aggregate via the repository.

```java
public final class OpenOrderService implements OpenOrderUseCase {
    private final OrderFactory orderFactory;
    private final OrderRepository orderRepository;

    public OpenOrderService(OrderFactory orderFactory,
                            OrderRepository orderRepository) {
        this.orderFactory = orderFactory;
        this.orderRepository = orderRepository;
    }

    @Override
    public OrderId execute(OpenOrderCommand command) {
        Order order = orderFactory.createFor(
            command.customerId(),
            command.lines()
        );
        orderRepository.save(order);
        return order.id();
    }
}
```

The application layer is responsible for orchestrating the use case and persistence. The factory is responsible for creating the aggregate. The repository is responsible for saving or reconstituting the aggregate. These three responsibilities are related yet should not be combined into one do-everything class.

### 10.1. Dependency injection for factories

If a factory needs `Clock`, an ID generator, or a policy, application wiring supplies the dependencies:

```java
@Configuration
public class OrderModuleConfiguration {
    @Bean
    OrderFactory orderFactory(OrderIdGenerator idGenerator, Clock clock) {
        return new OrderFactory(idGenerator, clock);
    }
}
```

The factory does not need to access Spring's `ApplicationContext` directly. Explicitly passed dependencies make testing easier and avoid coupling the domain to the container.

### 10.2. Do not put database or HTTP into factories

A domain factory should not contain `EntityManager`, `JpaRepository`, `HttpClient`, or `WebClient`. If external services must be called for information, consider having the application load data via a port beforehand, or defining an inward-facing abstraction when it is genuinely part of the creation process's responsibility.

A factory also should not save the object itself. Creating and saving are two distinct responsibilities: the factory ensures the object is built properly; the repository manages persistence. Separating the two enables the factory to be tested without a database.

## 11. Common mistakes

**Creating a factory for every class.** Simple objects with clear constructors do not need a separate factory class. Abstractions that provide no value make code longer.

**A factory that just calls `new`.** If the factory hides no process, applies no rules, and provides no clearer business name, it is an unnecessary forwarding class.

**Putting all business logic in the factory.** A factory is responsible for initialization. Post-creation behaviors belong to the appropriate aggregate, entity, value object, or domain service.

**Letting the caller finish the object after the factory returns.** This breaks the guarantee that the factory returns a valid state. Use controlled constructors and aggregate roots to protect invariants.

**Using a factory to recreate already existing objects.** Re-applying defaults, generating new IDs, or emitting creation events when reading from the database can corrupt history. Separate creation from reconstitution.

**Factory depending directly on a framework.** Using containers, ORMs, or HTTP clients inside a domain factory leaks technical details into the model. Inject abstractions or let the application prepare the data.

**Using a Builder to bypass invariants.** A builder with many setters that does not validate in `build()` can produce objects missing data. Check all conditions before returning the aggregate.

**Allowing callers to choose arbitrary states at creation.** Post-initialization states must follow the business lifecycle. State transitions must go through conditional behaviors.

**Emitting domain events before commit.** Events can be sent even though data has not been persisted. Use an outbox or an appropriate post-commit synchronization mechanism.

## 12. Factory design process

When facing a complex initialization process, follow these steps:

1. **Identify the object to create.** Is it a value object, entity, aggregate, or family of related objects?
2. **Write down initial invariants.** What must hold true the moment the object is published?
3. **List required data.** Distinguish business data supplied by the caller from dependencies like clock, ID generator, and policy.
4. **Determine rule ownership.** Intrinsic invariants belong to aggregate/value objects; selection policies may belong to domain policies; use case orchestration belongs to application.
5. **Choose an appropriate creation form.** Constructor, static factory method, or factory object based on complexity and dependencies.
6. **Hide the constructor if needed.** Prevent callers from creating invalid states via public initialization paths.
7. **Distinguish creation from reconstitution.** The repository must restore existing state without re-applying opening policies.
8. **Define the lifecycle.** Model states and state-transitioning behaviors after creation.
9. **Define when events are emitted and persisted.** Ensure events are only published consistently with transaction commits.
10. **Test invariants and failure branches.** Test invalid inputs, policy rejections, and successful creation states.

## 13. Testing factories

Because a factory concentrates creation rules, its critical conditions must be tested.

Example with `CreditAccountFactory`:

```java
class CreditAccountFactoryTest {
    @Test
    void createsAccountWithPolicyLimitAndCurrentTime() {
        Clock clock = Clock.fixed(
            Instant.parse("2025-01-10T09:00:00Z"), ZoneOffset.UTC);
        InitialCreditLimitPolicy policy = (customer, product) -> Money.of("5000", "USD");
        CreditAccountIdGenerator ids = () -> CreditAccountId.from("ACC-100");
        CreditAccountFactory factory = new CreditAccountFactory(policy, ids, clock);

        CreditAccount account = factory.open(eligibleCustomer(), standardProduct());

        assertEquals("ACC-100", account.id().value());
        assertEquals(Money.of("5000", "USD"), account.creditLimit());
        assertEquals(Instant.parse("2025-01-10T09:00:00Z"), account.openedAt());
    }

    @Test
    void rejectsIneligibleCustomer() {
        CreditAccountFactory factory = configuredFactory();

        assertThrows(CustomerNotEligibleException.class,
            () -> factory.open(ineligibleCustomer(), standardProduct()));
    }
}
```

This is an illustrative example; helpers and domain types need to be defined in the real project. Using a fixed `Clock` and fake ID generator makes tests deterministic, independent of system time or randomness.

What to test:

- Object is created with the appropriate ID and timestamp.
- Value objects are normalized and validated.
- Mandatory child objects are created.
- Invariants are protected when inputs are missing or invalid.
- Policy rejections or invalid results are handled explicitly.
- Factory does not persist data or emit unintended messages.
- Reconstitution does not re-invoke creation policies or emit opening events.

## 14. Review checklist

Before finalizing a factory design, ask yourself:

- Can callers express creation intent with a short, business-meaningful API?
- Does the factory hide the right steps and internal structures that should be hidden?
- When the factory returns, is the object valid and complete according to invariants?
- Are initialization rules being duplicated in controllers, application services, or batch jobs?
- Are intrinsic invariants protected by the aggregate root/value object?
- Does the factory have external dependencies that should be injected via abstractions?
- Is the factory taking over the duties of a repository or application service?
- Is the creation path separated from the reconstitution path from persistence?
- Are the lifecycle and post-creation state transitions clearly modeled?
- Are events only published after changes commit via an appropriate mechanism?
- Is a factory class actually needed, or would a constructor/static method suffice?
- Do tests cover both successful creation cases and rejection conditions?

## 15. Self-check questions

1. What problem does a factory solve when an aggregate has a multi-step initialization process?
2. When should you use a constructor, a static factory method, and a factory object?
3. Why should a factory return an already valid object instead of one requiring the caller to finish it?
4. Distinguish the responsibilities of a factory, an aggregate root, and a repository.
5. Why does creating a new aggregate differ from reconstituting an aggregate from a database?
6. Why shouldn't a domain factory directly call `EntityManager` or an HTTP client?
7. When is a Builder appropriate and what conditions must be checked in `build()`?
8. Why should post-initialization state be changed via lifecycle behaviors instead of an arbitrary setter?
9. At what point should domain events generated during creation be published?
10. How can you test a factory that uses time and identifiers without making tests environment-dependent?

## Conclusion

A factory helps hide complex initialization processes and centralizes object creation rules into a point with business meaning. For small objects, a constructor or static factory method usually suffices; for aggregates requiring multiple steps and dependencies, a factory object helps organize the process cleanly. The aggregate root remains responsible for protecting invariants, the repository is responsible for persisting and reconstituting state, and the application service orchestrates the use case. By clearly separating creation, reconstitution, and lifecycle state transitions, callers can use the domain model without knowing internal details prone to change.

# Creating Too Many Layers and Concepts Without Business Meaning

Domain-Driven Design (DDD) encourages modeling the business using meaningful concepts, placing behavior and rules in the right spots, and clarifying boundaries between parts of the system. However, DDD does not require creating lots of classes, interfaces, factories, managers, services, or abstractions. A model filled with professional-sounding names can still make the business harder for readers to understand.

A common design mistake is creating classes solely to forward calls, wrapping a data type without adding rules, or building abstractions for capabilities that do not yet exist and have no real need. A simple use case can pass through multiple layers of mappers, coordinators, processors, handlers, managers, and facades before reaching actual behavior. Readers must trace through many files just to understand a small business decision.

The issue is not class count itself. A complex system may genuinely require many distinct models, adapters, and policies. The issue is whether each added concept introduces a boundary, semantics, invariant, or independent axis of change clear enough to justify its cognitive and maintenance cost.

This lesson helps recognize overengineering in DDD models, distinguish valuable abstractions from ceremony, choose the right number of layers, and incrementally refactor an overly layered design into a clearer model while preserving necessary architectural boundaries.

After this lesson, learners will be able to:

- explain why many classes or layers do not automatically produce a good design;
- recognize pass-through classes, empty wrappers, purposeless interfaces, and speculative abstractions;
- distinguish business concepts from technical structures;
- decide when Entity, Value Object, Domain Service, Factory, Repository, Policy, or Domain Event are needed;
- know when an application service, mapper, or adapter is genuinely useful;
- evaluate abstractions by semantics, invariants, ownership, variation, and cost of change;
- simplify code without dumping all responsibilities into one giant class;
- use examples, tests, and domain expert feedback to validate models;
- build a process for removing unnecessary indirection while keeping valuable boundaries.

## 1. More Layers Do Not Equal a Better Model

An architecture can have many layers and still fail to express the business. For example, an order cancellation action passes through:

~~~text
OrderController
      |
      v
CancelOrderRequestMapper
      |
      v
CancelOrderCommandFactory
      |
      v
CancelOrderCommandHandler
      |
      v
OrderCancellationCoordinator
      |
      v
OrderCancellationManager
      |
      v
OrderCancellationProcessor
      |
      v
OrderRepositoryFacade
      |
      v
OrderJpaRepositoryAdapter
      |
      v
Database
~~~

Each class may merely call the next without checking rules, converting models, protecting transactions, or establishing a meaningful boundary. Readers must open many files before finding real behavior.

If every class merely forwards the same parameters and returns the same result, they create indirection without creating a useful abstraction.

A simpler design could be:

~~~text
HTTP Adapter
    |
    v
CancelOrderHandler
    |
    +----> OrderRepository
    |
    +----> Order.cancel(reason)
    |
    v
Persistence / Outbox Adapter
~~~

The second design still maintains boundaries between transport, application, domain, and infrastructure. It simply avoids adding layers that have no distinct responsibility.

### Distinguishing Layers from Classes

A layer is a boundary of responsibility in the architecture, such as:

- Presentation/Transport: receives requests and formats responses.
- Application: orchestrates use cases and transactions.
- Domain: business models, behaviors, and rules.
- Infrastructure: databases, HTTP clients, brokers, and file systems.

One layer can contain many classes or just a few. Adding more classes inside the same layer does not create a new layer. Conversely, a port interface can be a valuable architectural boundary even if it currently has only one implementation.

Do not measure DDD quality by counting packages or classes. Look at the responsibilities and semantics each component owns.

## 2. Signs You Are Creating Too Many Classes

A class warrants review when it holds no distinct responsibility and only increases the number of hops to read.

| Sign | Example | Question to Ask |
|---|---|---|
| Pass-through class | Manager only calls `service.process()` | What does this class decide or protect? |
| Empty wrapper | `Amount` holds only `BigDecimal` and getter | Does it have invariants, units, or distinct semantics? |
| Single-implementation interface | `IOrderManager` has only `DefaultOrderManager` | Does this interface protect a boundary or merely mirror a class? |
| Factory for a simple constructor | `OrderFactory` only calls `new Order(id)` | Does object creation involve rules or multiple data sources? |
| Overlapping services | `OrderService`, `OrderManager`, `OrderProcessor` handle one use case | Who owns behavior and the final decision? |
| Chained internal DTOs | `Request -> CommandDTO -> InternalDTO -> DomainInput` with same fields | Does each conversion change contract or semantics? |
| Speculative generic base class | `BaseCrudService<T, ID>` for every aggregate | Do those entity types actually share the same rules? |
| Event for every field edit | `OrderStatusUpdated` after every setter | Is this a business fact consumers need to know? |
| Policy wrapping one condition | `CanCancelPolicy` returns a single `if` expression | Is the rule complex enough or in need of its own name? |
| Unneeded abstraction | Plugin system for one fixed data source | Is there real variation or an imminent decision? |

A single sign alone is not enough to declare a design flawed. For example, a single-implementation interface can still be very valuable if it is a port to an external system. Evaluate its purpose and cost in the concrete context.

## 3. Technical Concepts Differ from Business Concepts

DDD aims for models reflecting language and how the organization understands the domain. Not every noun in code needs to become a domain concept.

For example, the following names are usually technical details:

- `RequestMapper`
- `JpaEntityConverter`
- `RetryExecutor`
- `TransactionCoordinator`
- `JsonPayloadBuilder`
- `CacheEntry`
- `HttpResponseWrapper`

They may be necessary implementation components, yet should not be presented as if they were business concepts.

Names like `Order`, `Reservation`, `CreditLimit`, `Refund`, `DeliveryWindow`, or `Subscription` can be domain concepts if experts use them with stable meaning and they carry distinct rules.

### A Valuable Concept Usually Has at Least One Clear Reason

- Has a name used in business language.
- Has an identity or lifecycle to manage.
- Has invariants to protect.
- Keeps multiple values or behaviors together meaningfully.
- Holds distinct policies or decisions.
- Has a clear owner or boundary.
- Can evolve independently of other components.
- Eliminates a dependency or duplicated rule.

Not every concept must satisfy every criterion. A Value Object can be tiny yet meaningful because it represents a unit of measure or currency. An adapter may not be a domain concept yet still justifies its existence by isolating an external protocol.

### Do Not Give Technical Classes Domain Names to Make Them Look Important

A class named `OrderPolicy` that merely queries a repository and returns `true`/`false` may not be a domain policy. If it owns no rule and only queries data, it might belong in an application query or domain service depending on semantics.

Names must describe real responsibilities. Avoid creating names like `DomainManager` or `BusinessProcessor` just to avoid a longer class.

## 4. Valuable Abstractions Must Reduce Overall Complexity

Abstractions are not free. They add names, files, interfaces, mappings, and navigation hops. They earn their keep when they reduce a larger form of complexity.

Evaluate against five questions:

1. **Semantics:** does the abstraction's name express a clear concept or capability?
2. **Responsibility:** does it own a distinct rule, invariant, or decision?
3. **Boundary:** does it isolate a dependency, context, or protocol?
4. **Variation:** are there multiple real implementations, policies, or axes of change to separate?
5. **Cost:** do gains in comprehension, changeability, and testability outweigh indirection cost?

If none of these questions has a clear answer, consider deferring the abstraction. Start with direct code, then extract once repetition or real variation actually appears.

### Good Abstractions Do Not Need to Be Large

A two-field Value Object can eliminate many unit errors. A single-method interface can decouple the application from a payment provider. A ten-line policy can clearly express business-day calculation rules.

Conversely, a generic framework spanning hundreds of lines can make a simple operation harder to follow.

## 5. Example: Too Many Layers for Order Cancellation

Suppose an application only needs to cancel an Order by ID and reason. Initial design:

~~~java
public final class CancelOrderManager {
    private final CancelOrderProcessor processor;

    public CancelOrderManager(CancelOrderProcessor processor) {
        this.processor = processor;
    }

    public void cancel(CancelOrderCommand command) {
        processor.process(command);
    }
}
~~~

~~~java
public final class CancelOrderProcessor {
    private final CancelOrderService service;

    public CancelOrderProcessor(CancelOrderService service) {
        this.service = service;
    }

    public void process(CancelOrderCommand command) {
        service.execute(command);
    }
}
~~~

~~~java
public final class CancelOrderService {
    private final OrderRepository repository;

    public CancelOrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public void execute(CancelOrderCommand command) {
        Order order = repository.get(command.orderId());
        order.setStatus(OrderStatus.CANCELLED);
        repository.save(order);
    }
}
~~~

Manager and Processor add no rules or boundaries. Service mutates status via a setter, leaving invariants unprotected where state lives.

This can be simplified:

~~~java
public final class CancelOrderHandler {
    private final OrderRepository orders;

    public CancelOrderHandler(OrderRepository orders) {
        this.orders = orders;
    }

    public void handle(CancelOrderCommand command) {
        Order order = orders.get(command.orderId());
        order.cancel(command.reason());
        orders.save(order);
    }
}
~~~

The Aggregate protects behavior:

~~~java
public final class Order {
    private OrderStatus status;

    public void cancel(CancellationReason reason) {
        if (status == OrderStatus.SHIPPED) {
            throw new OrderCannotBeCancelled();
        }
        if (status == OrderStatus.CANCELLED) {
            throw new OrderAlreadyCancelled();
        }

        status = OrderStatus.CANCELLED;
        recordEvent(new OrderCancelled(id, reason));
    }
}
~~~

The Handler orchestrates the use case; Order protects invariants; repository saves the aggregate. Each component has a reason to exist.

### When Are Additional Classes Still Needed?

If the cancellation workflow requires:
- checking cancellation eligibility by customer tier;
- calculating cancellation fees by timing;
- coordinating reservations and payments;
- writing audit trails;
- publishing outbox events;
- supporting multiple cancellation request types;

then a dedicated application service or domain policy can be helpful. Add classes when new responsibilities emerge, not because a use case requires a fixed number of layers.

## 6. Wrapping Primitives: When Is It Valuable?

DDD often uses Value Objects to avoid primitive obsession. However, wrapping every `String`, `Integer`, or `BigDecimal` in a class with no distinct invariants or semantics can create many unnecessary types.

### Wrapper Adding No Value

~~~java
public record Name(String value) {
    public String getValue() {
        return value;
    }
}
~~~

If `Name` does not check length, normalize, enforce special equality, or hold any rule, and every caller still handles raw `String`, the wrapper may only increase conversions.

### Wrapper with Semantics

~~~java
public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value, "value");
    }
}
~~~

`CustomerId` prevents confusing a customer ID with an `OrderId` even though both wrap UUIDs. That is a significant type-safety benefit at boundaries with multiple identifier kinds.

~~~java
public record Percentage(BigDecimal value) {
    public Percentage {
        Objects.requireNonNull(value, "value");
        if (value.compareTo(BigDecimal.ZERO) < 0
                || value.compareTo(BigDecimal.valueOf(100)) > 0) {
            throw new IllegalArgumentException(
                    "Percentage must be between 0 and 100"
            );
        }
    }

    public BigDecimal applyTo(BigDecimal amount) {
        return amount.multiply(value)
                .divide(BigDecimal.valueOf(100), 2, RoundingMode.HALF_UP);
    }
}
~~~

`Percentage` has an explicit value domain and behavior. Note the rounding rule in the example is merely illustrative; if different business rules use different rounding policies, pass the policy or use an appropriate calculator instead of hiding a global rule inside `Percentage`.

### Wrap by Meaning, Not Mechanically per Field

You do not need `CustomerFirstName`, `CustomerLastName`, `CustomerPhone`, `CustomerEmail` if they have no distinct semantics or rules. Yet `EmailAddress` may be worth a Value Object if the system enforces validation, normalization, and verification policies. `PhoneNumber` may need country codes and normalization. Decide based on the domain and use cases.

## 7. Not Every Behavior Needs a Domain Service

A Domain Service fits when a business rule:
- has domain meaning;
- does not naturally belong to one Entity or Value Object;
- coordinates multiple domain concepts;
- can still be described in business language.

For example, a credit allocation policy may involve Customer, Exposure, and CreditLimit. If no single entity naturally owns this decision, `CreditAllocationPolicy` may fit.

Conversely, do not create a Domain Service merely to forward calls:

~~~java
public final class OrderStatusService {
    public OrderStatus statusOf(Order order) {
        return order.status();
    }
}
~~~

If an operation merely reads a property, it creates no new rule.

### Distinguishing Application Service and Domain Service

| Component | Responsibility |
|---|---|
| Application Service | Orchestrates use cases, transactions, authorization flow, and ports |
| Domain Service | Business rules not naturally belonging to one Entity/Value Object |
| Entity/Aggregate | Protects invariants and lifecycle belonging to the object |
| Value Object | Pure rules and operations over values |
| Infrastructure Adapter | Communicates with databases, HTTP, brokers, or files |

Do not use the `Service` suffix as an excuse to dump all logic into one class. Identify the responsibility type before choosing a name.

## 8. Repository: A Bounded Abstraction, Not CRUD for Every Table

In DDD, a Repository usually provides retrieval of Aggregate Roots in domain language. It does not have to be a generic CRUD interface for every table row.

A meaningful interface:

~~~java
public interface OrderRepository {
    Optional<Order> find(OrderId id);
    void save(Order order);
}
~~~

An overly generic interface:

~~~java
public interface GenericRepository<T, ID> {
    T findById(ID id);
    void save(T entity);
    void update(T entity);
    void delete(ID id);
    List<T> findAll();
}
~~~

Generic repositories are not automatically wrong. They can suit an internal framework or aggregates sharing the same contract. Yet forcing all aggregates into the same operations can produce APIs that ignore lifecycles: Orders can cancel, Invoices can issue, Reservations can expire. Not every aggregate makes sense with arbitrary delete or update.

Build repositories around aggregate retrieval and persistence needs. Complex screen queries can use query services or read models instead of stuffing every query into domain repositories.

## 9. Factory: Needed Only When Creation Involves Decisions

A Factory earns its keep when creating an object:
- requires checking multiple conditions;
- must assemble multiple Value Objects;
- must select a subtype;
- must reconstitute objects from varied data shapes;
- hides complex construction structure;
- must guarantee an aggregate starts in a valid state.

If constructors are simple and public APIs are already clear, a factory that merely invokes a constructor may be unnecessary.

~~~java
public final class OrderFactory {
    public Order create(OrderId id, CustomerId customerId) {
        return new Order(id, customerId);
    }
}
~~~

Without additional rules or data sources, the class above adds no meaning.

A factory makes more sense when creating an order from a confirmed quote:

~~~java
public final class OrderFactory {
    public Order createFrom(ConfirmedQuote quote, CustomerId customer) {
        if (quote.isExpired()) {
            throw new QuoteExpired();
        }

        List<OrderLine> lines = quote.lines().stream()
                .map(line -> OrderLine.from(line.productId(),
                                            line.quantity(),
                                            line.confirmedPrice()))
                .toList();

        return Order.place(
                OrderId.newId(),
                customer,
                lines,
                quote.currency()
        );
    }
}
~~~

This factory expresses a meaningful creation workflow and translates data from another domain concept into Order. If logic grows further or multiple creation sources appear, the factory's responsibility becomes even clearer.

## 10. Events Are Not Notifications for Every Update

A Domain Event represents a business fact that happened. Do not create events solely because a field was set or a row updated.

Examples of meaningful events:
- `OrderPlaced`
- `PaymentCaptured`
- `ReservationExpired`
- `CreditLimitApproved`

Overly technical events:
- `OrderRowUpdated`
- `StatusColumnChanged`
- `JpaEntitySaved`

If consumers need to know an order was placed, `OrderPlaced` is a meaningful contract. If you only need to log which field changed for auditing, an audit trail may suffice rather than a Domain Event.

Do not create separate `EventFactory`, `EventManager`, `EventProcessor`, and `EventCoordinator` classes if they just wrap a simple publish call. However, outbox relays, event serializers, or dispatchers may warrant abstractions because they manage retries, serialization, ordering, or transport.

## 11. Policy, Strategy, and Specification Are Not Defaults for Every Condition

Patterns like Policy, Strategy, and Specification are useful when rules are independent, have multiple variants, or need composability.

Examples:
- multiple regional shipping-fee policies;
- multiple credit evaluation methods per customer tier;
- composable and reusable eligibility criteria;
- refund policies varying by channel and timing.

Do not create an interface for a simple condition used once:

~~~java
if (order.status() == OrderStatus.PLACED) {
    // allow cancellation request
}
~~~

If the rule grows complex or is reused in multiple places, give it a name:

~~~java
public final class CancellationEligibility {
    public boolean isEligible(Order order, Instant requestedAt) {
        return order.status() == OrderStatus.PLACED
                && !order.isPastCancellationDeadline(requestedAt);
    }
}
~~~

If there is only a small rule, a method on Order may be even clearer. Patterns are not the goal; expressing and protecting rules is the goal.

## 12. DTOs and Mappers: No Need for One Class per Hop

DTOs are useful at boundaries:
- HTTP requests/responses;
- message contracts;
- batch imports/exports;
- screen projections;
- adapters to external systems.

Mappers are useful when conversion carries semantics, validation, or many fields. Yet you do not need a new internal DTO at every layer if data and meaning do not change.

One clear flow can be:

~~~text
CreateOrderRequest
        |
        v
Application Handler
        |
        v
Order.place(...)
        |
        v
OrderResponse
~~~

If a system has external contracts distinct from the domain model, keep separate DTOs. If a mapper merely copies a UUID from a request into a command and then another mapper copies the UUID into an input object, check whether each step protects a real boundary.

### Do Not Merge All Models Just to Reduce Class Count

Simplification does not mean using one class for requests, domain, database, and responses. Merging can create coupling far costlier than the saved classes. Separate when contracts, lifecycles, validations, or ownership differ.

## 13. Generic Abstractions and Base Classes

A base class can reduce duplication when multiple types genuinely share behavior and invariants. Yet premature generic frameworks often force distinct concepts into the same lifecycle.

Suspicious example:

~~~java
public abstract class BaseEntityService<T, ID> {
    public abstract T find(ID id);
    public abstract T create(T value);
    public abstract T update(ID id, T value);
    public abstract void delete(ID id);
}
~~~

Order, Invoice, Payment, and Reservation do not necessarily share create/update/delete rules. If a base class saves a few lines yet forces every subclass to override or disable multiple methods, the abstraction is wrong.

Look for real duplication:
- do they share semantics?
- do they share ordering and conditions?
- should changing one place affect all of them?
- do the classes share the same reason to change?

If duplication is merely syntactic while business rules differ, keeping code separate can be easier to understand.

## 14. Create Interfaces When a Real Boundary or Variation Exists

An interface can be worthwhile when:
- the application layer needs a port to infrastructure;
- multiple implementations share the same semantics;
- adapters must swap without changing use cases;
- modules must publish stable contracts;
- tests need to substitute external dependencies meaningfully.

Example:

~~~java
public interface PaymentGateway {
    PaymentResult authorize(AuthorizationRequest request);
}
~~~

This interface expresses an external capability the application requires. Implementations may be provider A, provider B, or a test fake.

Conversely, creating `IOrderService` for one `OrderService` merely to obey "every class must have an interface" creates no real boundary. If an interface has no independent consumers, no substitutability, and is not a module contract, it may only add indirection.

Having a single implementation is not by itself enough reason to delete an interface. Check whether the interface is a stable port or merely mirrors a class.

## 15. Do Not Create One Class per Verb

Some codebases create a class for every action:
- `CreateOrderService`
- `UpdateOrderService`
- `DeleteOrderService`
- `CancelOrderService`
- `ConfirmOrderService`
- `ShipOrderService`

A separate use case handler per command can make sense in CQRS systems or when use cases have distinct transactions, authorization, and orchestration. Yet if classes merely invoke one method or update fields, the handler count may add no benefit.

Distinguish:
- use cases with distinct goals and boundaries;
- domain operations on an aggregate;
- technical adapter operations;
- helper methods for organizing code.

No need to turn every method into a class. Nor should every use case be crammed into a God Service with dozens of branches. Pick organizational units by responsibility, change patterns, and readability.

## 16. Example: Over-Designed Shipping Fee Calculation

Suppose the current business has one rule: orders above a threshold get free shipping, while others pay a flat fee.

An over-engineered design might include:

~~~text
ShippingFeeController
   |
ShippingFeeRequestMapper
   |
ShippingFeeCommandFactory
   |
ShippingFeeOrchestrator
   |
ShippingFeeCalculationManager
   |
ShippingFeeStrategyResolver
   |
ShippingFeeStrategyRegistry
   |
DefaultShippingFeeStrategy
   |
ShippingFeeCalculator
   |
ShippingFeeResultAssembler
~~~

Without multiple strategies, configuration, or regional variations—and when every class just forwards—this design obscures a simple rule.

Start with a small policy:

~~~java
public final class ShippingFeePolicy {
    private final Money freeShippingThreshold;
    private final Money standardFee;

    public ShippingFeePolicy(
            Money freeShippingThreshold,
            Money standardFee
    ) {
        this.freeShippingThreshold = freeShippingThreshold;
        this.standardFee = standardFee;
    }

    public Money feeFor(Money merchandiseTotal) {
        if (merchandiseTotal.compareTo(freeShippingThreshold) >= 0) {
            return Money.zero(merchandiseTotal.currency());
        }
        return standardFee;
    }
}
~~~

If rules later expand by zone, weight, delivery method, and customer tier, the policy can split into strategies. No need to build a registry and plugin system before that need exists.

### When Complexity Genuinely Arrives

A later version may require:
- zone-based rates;
- weight-based rates;
- membership-based free shipping;
- express delivery surcharges;
- carrier limits;
- effective date ranges for rate tables.

At that point, a `ShippingPricingService` or set of policies becomes a sound abstraction. Complexity arises from real rules, not from wanting the architecture to look generic.

## 17. Distinguishing Simplicity from Oversimplification

Too many layers is one extreme. One giant class holding everything is the other extreme.

~~~text
Over-engineered
  many pass-through classes, unclear ownership
              |
              v
      hard to trace behavior

Under-designed
  one class handles HTTP, SQL, rules, and events
              |
              v
      hard to separate responsibilities
~~~

The goal is enough structure so every decision has a clear owner, without adding unnecessary abstractions.

An application service can orchestrate multiple steps. A domain aggregate can have many methods. A repository adapter can contain mappings. None of that is overengineering if those responsibilities genuinely exist.

### A Balancing Principle

- Split when reasons to change or semantics differ.
- Keep together when data and behavior belong to one invariant.
- Use interfaces at boundaries, not as ceremony.
- Create Value Objects when the new type protects meaning or invariants.
- Extract policies when a rule has a name and is likely understood or changed independently.
- Do not build abstractions merely to anticipate every future variant.

## 18. DDD Is Not a Checklist of Mandatory Patterns

A DDD project does not have to contain all of:
- Entity;
- Value Object;
- Aggregate;
- Domain Service;
- Factory;
- Repository;
- Specification;
- Policy;
- Domain Event;
- Saga;
- Anti-Corruption Layer.

Patterns are problem-solving tools. A simple use case might need only Value Objects, an Aggregate, and a Repository. A context with many asynchronous workflows might need Domain Events, Process Managers, or Sagas. A system integrating with legacy might need an ACL. Do not add patterns just to "have the full set".

### Choosing Patterns by Questions

| Need | Potentially Suitable Pattern |
|---|---|
| Identity and lifecycle | Entity |
| Value-based equality, invariants | Value Object |
| Consistency boundary | Aggregate |
| Aggregate retrieval | Repository |
| Rule not naturally belonging to one entity | Domain Service |
| Complex object creation with conditions | Factory |
| Fact other consumers must know | Domain Event |
| Translating models across context boundaries | Anti-Corruption Layer |
| Long-running process across transactions | Saga / Process Manager |
| Multiple ways to execute the same contract | Strategy / Policy |

If the corresponding need does not exist, that pattern is unnecessary.

## 19. Evaluating the Cost of Indirection

Every abstraction carries benefits and costs. Use these signals in code reviews:

### Navigation Cost

- How many files must a reader open to understand one decision?
- Do class names help predict responsibilities?
- Are there many methods that merely rename and forward?

### Change Cost

- How many classes must be edited for one business change?
- Must interfaces, implementations, factories, registries, and mappers all be updated even when behavior barely changes?
- Does one class have many unrelated callers?

### Cognitive Cost

- How many new concepts must be understood before reading a use case?
- Do wrappers distinguish semantics or merely rename types?
- Are there generic abstractions forcing readers to learn a custom project framework?

### Testing Cost

- Must tests mock many internal layers?
- Are fakes more complex than the logic under test?
- Can behavior be verified through a clearer boundary?

Do not set a rigid threshold for class counts. A complex financial workflow may need many policies and adapters. A small CRUD module may need only a few components. The goal is making each abstraction's benefits and costs explicit.

## 20. Refactoring When You Already Have Too Many Layers

Do not delete classes in bulk all at once. Start with one use case and trace the execution flow.

### Step 1: Find the Real Behavior

Locate where the following occur:
- business decisions;
- invariant checks;
- state transitions;
- calculations;
- event emission;
- interactions with external systems.

If a class only forwards calls, mark it as a merge candidate.

### Step 2: Identify Owners

Ask:
- which Aggregate owns the rule?
- which application layer orchestrates the use case?
- which context owns the data?
- which dependencies need ports?

### Step 3: Protect Behavior

Write or update tests at public boundaries. Tests should verify outcomes, state, and meaningful side effects without depending on the number of intermediate layers.

### Step 4: Collapse Pass-Through Layers

If Manager only calls Processor, and Processor only calls Service, collapse them into an application handler or class with clearer responsibility. Keep the class that actually owns the transaction or boundary.

### Step 5: Move Rules to Domain Objects

If an external service updates status and checks conditions for an aggregate, consider moving the operation into the aggregate. Do not move infrastructure query logic into domain objects.

### Step 6: Remove Wrappers That Add No Semantics

If a wrapper has no invariants, behavior, identity, unit, or boundary, it can be replaced with the underlying type. Check serialization, APIs, and persistence before altering public contracts.

### Step 7: Keep Justified Abstractions

Do not delete a port solely because it currently has one implementation if it guards an important boundary. Do not merge API DTOs with domain objects if contracts must evolve independently.

### Step 8: Run Tests and Review the Diff

After each step, run appropriate tests. Review whether:
- behavior remains intact;
- responsibilities are clearer;
- dependencies point in the right direction;
- the number of concepts to grasp drops without losing semantics.

## 21. Example Refactoring a Chain of Wrappers

Before:

~~~java
public final class CustomerCreditLimitManager {
    private final CustomerCreditLimitProcessor processor;

    public Money getLimit(CustomerId id) {
        return processor.loadLimit(id);
    }
}
~~~

~~~java
public final class CustomerCreditLimitProcessor {
    private final CustomerCreditLimitService service;

    public Money loadLimit(CustomerId id) {
        return service.findLimit(id);
    }
}
~~~

~~~java
public final class CustomerCreditLimitService {
    private final CustomerRepository customers;

    public Money findLimit(CustomerId id) {
        return customers.find(id)
                .orElseThrow(CustomerNotFound::new)
                .creditLimit();
    }
}
~~~

After:

~~~java
public final class GetCustomerCreditLimitHandler {
    private final CustomerRepository customers;

    public Money handle(CustomerId id) {
        return customers.find(id)
                .orElseThrow(CustomerNotFound::new)
                .creditLimit();
    }
}
~~~

If fetching credit limit is a simple query, one handler suffices. If it later needs to check multiple exposure sources, compute available credit, and apply policies, a `CreditAvailability` service with clear business responsibility can be introduced.

## 22. When Should You Not Simplify?

Some abstractions look redundant yet protect important boundaries.

Do not rush to merge when:
- an interface is a port between application and external systems;
- a mapper translates semantics between two bounded contexts;
- a DTO protects a public contract;
- a policy already has multiple real variants;
- a factory guards aggregate creation conditions;
- a repository maintains the aggregate retrieval contract;
- an adapter hides a protocol or framework;
- a process manager coordinates a long-running workflow;
- a module must publish a stable API for independent consumers.

Also do not delete a Value Object just because it has few lines. `CustomerId` may wrap only a UUID yet prevents passing an `OrderId` by mistake. `Money` may have two fields yet protects currency and math. Class size does not measure modeling value.

## 23. Code Review: Questioning Why Each Abstraction Exists

A useful review can ask:

1. Which concept or responsibility does this class represent?
2. Who are its consumers?
3. Which rules or invariants does it own?
4. Which dependency or contract does it isolate?
5. What would become harder if it were merged with its caller?
6. What would become harder if it were deleted?
7. Can it change independently?
8. Is another implementation or policy genuinely needed?
9. Does the name help readers understand the business?
10. Do tests prove its boundary is meaningful?

Not every class must answer every question. Yet if there is no concrete reason, the abstraction should be reconsidered.

### A Review Example

Proposal to add `IOrderFormatter` and `DefaultOrderFormatter` for a single endpoint.

Questions:
- Are there multiple different formats?
- Is the format an external contract?
- Must the formatter be swapped independently?
- Is formatting logic complex enough to test separately?

If it merely maps three fields to a response DTO, a mapper or adapter method may be clearer. If the system exports the same Order to JSON, CSV, and PDF documents under distinct policies, a formatter abstraction can make sense.

## 24. Using Tests to Prevent Empty Abstractions from Returning

Tests should verify behavior and boundaries, not class counts.

Useful tests include:
- domain tests verifying Aggregate invariants;
- Value Object tests verifying validation and equality;
- application tests verifying orchestration;
- adapter tests verifying mappings and protocols;
- architecture tests verifying dependency direction if the project needs them.

Do not write tests solely to prove a pass-through method calls the next method. When a method has no independent contract, such tests usually just mirror implementation.

Architecture tests can help guard module boundaries—for example, domain not depending on web or persistence packages. Yet avoid writing rigid rules for individual classes while structure is still being explored.

## 25. Common Mistakes

| Mistake | Consequence | Adjustment |
|---|---|---|
| Creating many layers for a simple use case | Hard to trace behavior | Keep boundaries that own real responsibilities |
| Every class must have an interface | Increases indirection and type count | Create interfaces for ports, contracts, or variation |
| Wrapping every primitive | Many types adding no semantics | Create Value Objects for invariants, units, or meaning |
| Turning every method into a service class | Hard to see ownership | Organize by use case and responsibility |
| Generic CRUD for every aggregate | Forces varied lifecycles into one API | Tailor repositories to aggregates and real needs |
| Factory merely calling constructor | Extra class with no decisions | Use constructors/factory methods directly |
| Domain Services for all logic | Domain model loses natural behavior | Place rules in Entities/VOs when appropriate |
| Strategy for a simple condition | Harder to follow than an `if` branch | Extract when real variants or independent policies exist |
| Events for every field update | Events lose business meaning | Emit only facts with consumer or audit purpose |
| DTOs at every internal layer | Repetitive mapping and hard maintenance | Keep DTOs at boundaries with distinct contracts |
| One God Service to reduce class count | Concentrated responsibilities and hard to change | Split by use case, aggregate, and boundary |
| Deleting a port due to one adapter | Application couples to infrastructure | Keep ports when they guard meaningful boundaries |
| Building plugin systems ahead of need | Increases configuration and failure modes | Start with clear direct implementations |
| Measuring quality by line counts | Ignores semantics and coupling | Evaluate justification and cost of change |

## 26. Process for Deciding Whether to Add a Class

Before creating a new class, interface, or pattern:

1. **Describe the problem:** what is hard to understand, duplicated, or hard to change?
2. **Name the responsibility:** which decision will the new component own?
3. **Identify consumers:** who needs to use this contract?
4. **Identify the boundary:** does it separate domain, application, infrastructure, or bounded contexts?
5. **Identify invariants:** which rule is protected better by this abstraction?
6. **Check variation:** are there multiple real implementations or policies?
7. **Compare with direct option:** would a method or existing class be clear enough?
8. **Evaluate cost:** how much mapping, indirection, testing, and documentation does it add?
9. **Test with an example:** will readers understand the use case faster?
10. **Re-measure after a change:** did the abstraction enable independent change or only enlarge diffs?

If answers remain unclear, defer the abstraction. Deferring does not mean ignoring design; it means keeping the model small until evidence shows extra structure is needed.

## 27. Review Checklist

- [ ] Every class has a clear responsibility and reason to exist.
- [ ] Class names express genuine concepts or roles.
- [ ] No pass-through chains merely renaming methods.
- [ ] Interfaces sit at meaningful boundaries or real variation points.
- [ ] Value Objects protect meaning, equality, units, or invariants.
- [ ] Wrappers are not mechanically created for every primitive.
- [ ] Entities and Aggregates own appropriate lifecycles/invariants.
- [ ] Domain Services hold only rules not naturally belonging to Entities/VOs.
- [ ] Application Services orchestrate use cases instead of holding all business rules.
- [ ] Repositories focus on Aggregate Roots and real retrieval needs.
- [ ] Factories contain substantial creation or reconstitution logic.
- [ ] Policy/Strategy/Specification are used when real rules or variants exist.
- [ ] DTOs and mappers exist at boundaries protecting contracts or semantics.
- [ ] Domain Events express business facts rather than mere technical update notices.
- [ ] Generic base classes are not created merely to save a few lines of code.
- [ ] Everything is not lumped into a God Service just to lower class count.
- [ ] Tests focus on meaningful behaviors and boundaries.
- [ ] Dependency direction stays clear across domain, application, and infrastructure.
- [ ] New abstractions reduce overall complexity rather than scattering it across files.
- [ ] Each abstraction's benefits and costs can be explained in code review.

## Conclusion

DDD does not measure model quality by counting patterns or classes. An abstraction is worth keeping when it expresses a concept, protects an invariant, isolates a boundary, supports real variation, or makes changes easier to understand. A pass-through class, a wrapper with no semantics, or an interface added out of ceremony increases indirection without reducing complexity. Start from business language and rules, place behavior on the appropriate Entity, Value Object, or Domain Service, use Application Services to orchestrate, and keep adapters at technical boundaries. When evidence of a new responsibility appears, add structure; when a class loses its reason to exist, collapse it in small steps with tests protecting behavior.

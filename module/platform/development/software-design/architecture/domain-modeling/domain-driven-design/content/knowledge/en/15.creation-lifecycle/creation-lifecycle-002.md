# Choosing a Constructor, Static Factory Method, or Dedicated Factory

## Why does object creation matter in DDD?

In Domain-Driven Design (DDD), creating a domain object is not just allocating memory and assigning a few fields. A new `Order` must start in a valid state; a `Subscription` must have an appropriate service plan and start time; a `Payment` must have an amount, currency, and required reference information. If an object is created in a half-baked state and gradually patched from the outside, business rules can be bypassed and errors will only surface at a much later processing step.

Java provides several ways to express object creation. A **Constructor** is suitable when creation is simple and parameters are clear enough. A **Static factory method** helps name the meaning of creation and control initialization. A **dedicated factory (factory object)** is suitable when creation rules are complex, need to coordinate multiple pieces of data or domain policies, or need to separate creation responsibility from the created object.

There is no single choice that is always best. You need to consider rule complexity, the number of creation variants, invariant protection responsibility, and where required data is obtained. The goal is for every creation path to produce a valid object according to business language and policy.

After this lesson, learners will be able to:

- Distinguish between a constructor, a static factory method, and a factory object.
- Choose a creation approach suited to the complexity and business meaning.
- Protect invariants right at the point of creating an aggregate or value object.
- Design clearly named creation variants without exposing internal state.
- Distinguish object creation from reconstituting an object from persistence.
- Avoid placing database queries, API calls, or unnecessary side effects inside constructors.

## Starting from the domain's creation rules

Before choosing Java syntax, describe the object to be created and the conditions for it to be considered valid. You can ask the following questions:

- What concept does the object represent and at what business moment is it created?
- Which data must be present from the very beginning?
- Which conditions must always hold true after creation?
- Are there multiple valid ways to create it with different business meanings?
- Does creation need to coordinate multiple objects or policies?
- Is the required data already available in the use case or must it be queried from another source?
- Is the object being newly created or reconstituted from saved state?

For example, an order may be created in a draft state with a customer and an empty list of order lines. An order placed directly from a shopping cart may need to verify each product, snapshot the name and price at the time of placement, calculate the total amount, and establish the initial state. Two situations can use two different creation paths because they carry different meanings and requirements.

### Object creation must protect invariants

Suppose `Order` always needs an order ID and a customer. An order in the `PLACED` state must have at least one order line and every line must have a positive quantity. If a public constructor allows passing `status = PLACED` together with an empty list, the model allows creating an invalid state.

A useful principle is: **after a constructor or factory returns, the object must satisfy the invariants applicable to its initial state**. If the business allows a draft object without order lines yet, that is a conditionally valid state; the behavior transitioning from draft to placed must check the new conditions.

Not every attribute needs to be assigned its final value in the constructor. An entity can have a multi-step lifecycle. However, the initial state must be clearly defined, not a collection of null fields or boolean flags of unknown meaning.

## Constructor: the direct and explicit choice

### When is a constructor appropriate?

A constructor is usually a good choice when:

- There is one primary and simple way to create the object.
- The required parameters are sufficient to establish a valid state.
- There is no need to name different creation variants.
- Initialization only needs to validate and assign internal state.

For example, an `EmailAddress` value object can be created with a constructor and self-validate minimal formatting according to domain rules:

```java
import java.util.Objects;

public record EmailAddress(String value) {
    public EmailAddress {
        Objects.requireNonNull(value, "value");
        value = value.trim();
        if (value.isEmpty() || !value.contains("@")) {
            throw new IllegalArgumentException("Invalid email address");
        }
    }
}
```

This is only a basic structural check; it does not prove that the email address exists or can receive mail. Verifying email ownership is a different business process. A constructor should only protect intrinsic conditions that the value itself can determine.

### Public constructors and closed constructors

A public constructor is appropriate when callers are allowed to create the object directly with defined parameters. For an entity or aggregate with many rules, you can use a `private` or package-private constructor and provide named creation methods to control initialization paths.

```java
import java.util.Objects;
import java.util.UUID;

public final class Customer {
    private final UUID id;
    private final String name;

    public Customer(UUID id, String name) {
        this.id = Objects.requireNonNull(id, "id");
        this.name = requireName(name);
    }

    private static String requireName(String name) {
        Objects.requireNonNull(name, "name");
        String normalized = name.trim();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Customer name is required");
        }
        return normalized;
    }
}
```

This constructor suffices for a simple example. If `Customer` needs to distinguish newly registered customers, customers imported from a partner system, or customers created from a data migration process, the creation paths may require different meanings, and static factories or a factory object will express them better.

### Limitations of constructors

Constructors in Java do not have distinct names, so multiple overloaded constructors can be hard to read if parameters have the same type or there are many parameters:

```java
// Hard to tell what the two String parameters represent.
new Address("12 Nguyen Hue", "Ho Chi Minh City");
```

Constructors also cannot declare multiple methods with the same signature differing only by name. When there are multiple creation paths, overloads like `Order(CustomerId, Money)` and `Order(CustomerId, List<OrderLine>)` can force callers to memorize parameter order and meaning. Optional parameters easily lead to numerous constructors or passing `null`.

Constructors should avoid performing I/O, querying repositories, making HTTP calls, sending messages, or publishing external events. These operations can fail, take a long time, or cause side effects; placing them inside a constructor makes object creation difficult to test and transactions hard to control. Fetch the required data in the application layer and pass the resolved data into the domain object or factory.

## Static factory method: creating with a meaningful name

### What is a static factory method?

A static factory method is a `static` method that returns an instance of the current type or a compatible type. It can call a private constructor and apply rules before returning the object. Unlike a constructor, a method has a name, so it can express the creation intent.

```java
import java.util.Objects;
import java.util.UUID;

public final class OrderId {
    private final UUID value;

    private OrderId(UUID value) {
        this.value = Objects.requireNonNull(value, "value");
    }

    public static OrderId generate() {
        return new OrderId(UUID.randomUUID());
    }

    public static OrderId from(UUID value) {
        return new OrderId(value);
    }

    public UUID value() {
        return value;
    }
}
```

`generate()` expresses creating a new identifier; `from()` expresses creating a value from an existing identifier. Both methods can share the same constructor, yet their distinct meanings are clear at the call site.

### Naming according to business meaning

Some commonly useful names:

- `of(...)`: create from one or more constituent values.
- `from(...)`: convert from an existing representation or source.
- `create(...)`: create a new object according to standard rules.
- `draft(...)`: create in a draft state.
- `register(...)`: create from a business registration action.
- `reconstitute(...)`: restore from saved data, if the architecture needs to clearly distinguish this path.

Names do not have to follow a single rigid convention. What matters is that readers understand why the object is created and what the initial state means.

### Multiple creation variants without constructor overloading

Suppose an order can start in a draft state or be created from a validated placement request. Static factories help express both cases:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public final class Order {
    private final UUID id;
    private final UUID customerId;
    private final List<OrderLine> lines;
    private OrderStatus status;

    private Order(UUID id, UUID customerId, List<OrderLine> lines,
                  OrderStatus status) {
        this.id = Objects.requireNonNull(id, "id");
        this.customerId = Objects.requireNonNull(customerId, "customerId");
        this.lines = new ArrayList<>(Objects.requireNonNull(lines, "lines"));
        this.status = Objects.requireNonNull(status, "status");
    }

    public static Order draft(UUID customerId) {
        return new Order(UUID.randomUUID(), customerId,
                List.of(), OrderStatus.DRAFT);
    }

    public static Order placeNew(UUID customerId, List<OrderLine> lines) {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("An order needs at least one line");
        }
        return new Order(UUID.randomUUID(), customerId,
                lines, OrderStatus.PLACED);
    }
}
```

The example omits behaviors and supporting domain types to focus on creation. In a real application, `placeNew()` needs to validate every order line and may need to calculate totals or save snapshots according to policy. If placing an order requires checking the catalog, customer, or inventory, the application service should coordinate those steps before calling the factory or domain behavior. Do not put DB queries inside `Order.placeNew()`.

Static factories are especially useful when:

- There are multiple valid initial states with different meanings.
- A more readable method name is needed than a multi-parameter constructor.
- You want a `private` constructor to force callers through a controlled creation point.
- You want to return a subtype, interface, or managed instance instead of always instantiating a concrete class.
- You want to validate, normalize, or reuse instances according to a clear policy.

Do not create static factories for every class just to change syntax. If a constructor is simple, unique, and already clearly expresses the rules, adding a factory may bring no benefit.

### A static factory is not the full Factory Pattern

A static factory method is a method on the created type itself. A factory object is a separate object responsible for creating another object. Both approaches can coexist: a simple static factory calls a constructor; a factory object handles complex creation processes or has dependencies to inject.

## Factory object: separating complex creation processes

### When is a dedicated factory needed?

A factory object is appropriate when creation is no longer a simple value assignment operation. For example:

- Need to coordinate multiple objects or multiple value objects to create a valid aggregate.
- There is a complex creation algorithm or policy that should be separated from the entity.
- There are multiple product variants or creation configurations selected according to domain rules.
- Need to use a domain service to compute or determine initial data.
- Want to test the creation process independently without bloating the entity.

A factory object is not the default place to put all application service logic. It should focus on creating a complete domain object. Retrieving data, verifying access permissions, calling external services, and managing transactions usually belong to the application layer.

### Example: creating a Subscription from a service plan and policies

Suppose a new subscription needs a customer, a service plan, a start date, a trial period, and a locked-in price. Rules for determining the trial end date and initial price may belong to a domain policy. The factory coordinates values already fetched by the application layer:

```java
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

public final class SubscriptionFactory {
    private final TrialPolicy trialPolicy;
    private final InitialPricePolicy pricePolicy;

    public SubscriptionFactory(TrialPolicy trialPolicy,
                               InitialPricePolicy pricePolicy) {
        this.trialPolicy = Objects.requireNonNull(trialPolicy);
        this.pricePolicy = Objects.requireNonNull(pricePolicy);
    }

    public Subscription create(
            CustomerId customerId,
            ServicePlan plan,
            LocalDate startDate
    ) {
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(plan, "plan");
        Objects.requireNonNull(startDate, "startDate");

        LocalDate trialEndsAt = trialPolicy.trialEnd(plan, startDate);
        Money initialPrice = pricePolicy.priceFor(plan, startDate);

        return Subscription.start(
                SubscriptionId.newId(), customerId, plan.id(),
                startDate, trialEndsAt, initialPrice);
    }
}
```

`SubscriptionFactory` receives domain policies via constructor injection. It does not directly query `CustomerRepository` or `PlanRepository`; the caller provides `CustomerId` and `ServicePlan` that have already been loaded and checked for usage permissions according to the use case. The factory computes initial values and then calls `Subscription`'s controlled creation method.

### Factory and Domain Service

A factory can use a domain service or policy to compute necessary data, but the two concepts have different purposes:

- **Factory** is responsible for creating and returning a valid domain object.
- **Domain Service/Policy** represents a business rule or calculation that does not naturally belong to a specific entity or value object.

If `InitialPricePolicy` only determines price by plan and start date, it can be a domain policy. `SubscriptionFactory` uses that result to initialize the subscription. If a factory merely forwards the call to a service without responsibility for creating or guaranteeing object structure, a separate factory may not be needed yet.

### A Factory can be an interface when there are multiple creation paths

When the application needs to swap creation strategies by business type or configuration, you can define an interface:

```java
public interface ShipmentFactory {
    Shipment create(ShipmentRequest request);
}
```

Different implementations can serve domestic delivery, international shipping, or shipments requiring special handling. However, do not create an interface just to have an extra abstraction layer when there is only one simple creation path and no need for substitution. Let domain needs and module boundaries drive the level of abstraction.

## Comparing the three creation approaches

| Criterion | Constructor | Static factory method | Factory object |
|---|---|---|---|
| Location | Inside the created class | Static method of the class | Separate object |
| Call syntax | `new Type(...)` | `Type.create(...)` | `factory.create(...)` |
| Meaningful naming | No distinct name | Yes | Yes |
| Multiple creation variants | Constructor overloading | Multiple differently named methods | Multiple methods or implementations |
| Injected dependencies | Inconvenient for external dependencies | Limited because it is static | Supports constructor injection |
| Best suited for | Simple initialization | Multiple clearly named creation paths | Complex creation process or with policies |
| Risk of misuse | Too many parameters, hard-to-read overloads | Too many static methods | Bloated factory or turning into a second application service |

### Decision diagram

```mermaid
flowchart TD
    A[Define valid state after creation] --> B{One simple creation path?}
    B -->|Yes| C[Constructor]
    B -->|No| D{Need distinct names for each variant?}
    D -->|Yes| E[Static factory method]
    D -->|No or complex creation rules| F{Need to coordinate policies or multiple data sources?}
    F -->|Yes| G[Factory object]
    F -->|No| E
    C --> H[Verify invariants and lifecycle]
    E --> H
    G --> H
```

The diagram is a decision guide, not a rigid rule. A class can use a private constructor inside a static factory; a factory object can also call a static factory on the aggregate root.

## Distinguishing new creation from reconstitution from persistence

Creation and reconstitution are two different activities:

- **Creation:** begins a new business lifecycle, typically applying rules such as registering, placing an order, or opening an account.
- **Reconstitution:** rebuilds an object from a previously saved state to continue processing.

During creation, the system may generate IDs, set initial state, apply default policies, and check starting conditions. During reconstitution, the repository must reproduce the saved state, including states that are no longer the initial state. You should not re-run creation policies or emit a "registered" event every time an object is loaded from the DB.

For example, an order in the `PLACED` state is loaded by the repository. It should not be recreated using `Order.placeNew(...)`, because that method might generate a new ID or apply current prices. The repository or persistence mapper must restore the exact saved `OrderId`, state, order lines, and snapshot.

In Java, you can keep the creation constructor restricted in visibility and provide a reconstitution mechanism dedicated to the persistence adapter. The implementation depends on the ORM and architecture. What matters is not confusing the reconstitution path with the business creation behavior.

## Factory should not do the Application Service's job

An Application Service orchestrates a use case, typically including:

1. Receiving a command or request.
2. Loading aggregates or reference data via a repository/query port.
3. Checking permissions, use case conditions, and calling external services when needed.
4. Calling the factory or aggregate creation behavior.
5. Saving the aggregate within an appropriate transaction.
6. Publishing events after commit or via an outbox.

A factory focuses on creating a valid domain object. An Application Service focuses on completing the use case. The two components can collaborate but should not mix responsibilities.

For example, checking whether the current user has permission to create a subscription is the responsibility of the application/security layer. Determining what state the subscription starts in and which policy calculates the initial price can belong to the factory and domain policy. Writing the subscription and outbox within the same transaction belongs to the application/persistence boundary.

## Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Public constructor allows invalid state | Callers can bypass invariants | Validate in constructor or close constructor and use a factory |
| Many hard-to-distinguish overloaded constructors | Call sites are hard to read and easy to pass wrong arguments | Use named static factories or dedicated parameter types |
| Passing multiple `null`s for optional parameters | Unclear meaning and hard to validate | Use named overloads, value objects, or clear parameter structures |
| Constructor calls repository or HTTP | Object creation triggers I/O, errors, and side effects | Application layer fetches data first and passes it in |
| Factory contains the entire use case | Domain/application boundary blurs | Keep factory focused on object creation; orchestration in application service |
| Every class gets its own factory | Increases classes and unnecessary complexity | Use constructor when initialization is simple |
| Using creation path to load old data | Generates new IDs or applies new policies to historical state | Separate creation and reconstitution |
| Factory returns half-baked object for caller to finish | Invariants are not protected at creation point | Return valid object with a defined initial state |
| Static factory hides side effects | Hard to understand cost and behavior of the call | Keep static factories pure, with clear names and effects |

## Checklist for choosing a creation approach

Before finalizing your design, check:

- [ ] Valid state immediately after creation is described by domain rules.
- [ ] Required parameters and validity conditions are checked at creation time.
- [ ] Constructor is used when creation is simple and clear enough.
- [ ] Static factory is used when creation names express meaning or there are multiple variants.
- [ ] Factory object is only introduced when creation requires dedicated responsibility or policies.
- [ ] No I/O, repository queries, or unnecessary side effects exist in constructors.
- [ ] Factory does not replace the application service in orchestrating use cases.
- [ ] Returned object is in a valid state without needing callers to mutate internal fields.
- [ ] Creation and reconstitution from persistence are separated.
- [ ] There are test examples covering valid cases, missing data, and violated business conditions.

## Conclusion

A constructor suits simple initialization; a static factory method helps name the meaning and control multiple creation variants; a factory object suits cases where creation needs to coordinate complex data or domain policies. Whichever option you choose, the creation point must protect invariants and return an object with a clear initial state. By separating new creation, persistence reconstitution, and use case orchestration, a DDD model maintains clear responsibilities and adapts easily to changing business requirements.

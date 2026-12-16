# Relationship between loose coupling and high cohesion

In software design, **loose coupling** and **high cohesion** are two complementary principles. Loose coupling describes the degree of dependency between components; high cohesion describes the degree of unity among responsibilities inside a component. A good design typically aims for both: each component focuses on solving a related set of tasks while depending only on necessary collaboration contracts.

These two principles help limit the blast radius when requirements change. When a component has clear responsibilities and knows little about other components' details, the development team can modify or test individual parts with minimal ripple effects.

## 1. Distinguishing the two concepts

### High cohesion: what is inside serves the same purpose

Cohesion indicates whether the data and behavior inside a module, class, or function serve a single purpose together.

- **High cohesion:** elements contribute together toward fulfilling one clear responsibility. For example, a payment module manages creating payment requests, processing results, and rules related to payment.
- **Low cohesion:** one component gathers multiple loosely related tasks. For example, an `OrderService` class calculates prices, sends emails, generates reports, accesses the database, and processes payments all at once.

High cohesion does not mean a class can only have one method. A class can have multiple methods if they jointly maintain one business concept, data model, or rule. The key criterion is whether their reasons for changing are related to each other.

### Loose coupling: components know only as much about each other as needed

Coupling describes how much one component depends on the structure, data, or implementation of another component.

- **Loose coupling:** components collaborate through stable contracts, knowing only what is needed to complete the work. Implementation details can be replaced without forcing callers to change.
- **Tight coupling:** a component depends directly on concrete classes, internal structures, call sequences, or proprietary data of another component. A small change on the provider side can force many consumers to update as well.

For example, an `OrderService` depending on a `PaymentGateway` interface will be less constrained than one depending directly on `StripePaymentGateway`. The transaction contract is preserved, while the provider connector can be replaced.

| Aspect | High cohesion | Loose coupling |
|---|---|---|
| Scope of consideration | Inside a component | Between components |
| Key question | Do the responsibilities in here share the same purpose? | How much does this component depend on that component? |
| Good sign | Focused, easy-to-describe responsibilities | Clear contracts, minimal dependency on details |
| Direct benefit | Easy to understand, modify, and test a responsibility | Easy to replace, extend, and test collaborating components |

## 2. Why combine both?

Optimizing only one principle is usually not enough.

A class can have high cohesion yet remain tightly coupled: it does one job well, yet directly calls many concrete implementation classes and knows their structures deeply. When a provider changes, that class may still have to be modified.

Conversely, a system can reduce coupling by splitting into very many tiny classes communicating through many interfaces. If each class handles fragmented tasks, responsibilities are scattered and readers have to trace many places just to understand one business flow. That is not a design with high cohesion.

You can view the two principles as two independent questions:

1. **Internal organization:** group data and behavior that usually change together into a component with a clear responsibility.
2. **Collaboration organization:** have components exchange through minimal, stable contracts without exposing internal details.

| | Loose coupling | Tight coupling |
|---|---|---|
| **High cohesion** | Desired state: focused responsibilities, clear collaboration boundaries | Clear responsibilities, yet depends on other components' implementations |
| **Low cohesion** | Dependencies may be few, yet responsibilities are scattered or vague | Hard to understand and change: mixed responsibilities alongside deep dependencies |

This table is a guiding tool, not an absolute metric. Some components need close internal collaboration to protect business invariants; what must be restricted is dependencies crossing boundaries without an appropriate contract.

## 3. Example: an order placement service

Suppose the application initially has one class handling the entire order placement process:

```java
class OrderService {
    void placeOrder(Order order) {
        // Validate data and inventory
        // Calculate prices and discounts
        // Write directly to MySqlOrderRepository
        // Call StripeSdk directly to collect payment
        // Send email using SmtpClient
        // Generate data for reporting
    }
}
```

This class has **low cohesion** because it combines multiple responsibilities with different reasons to change: pricing rules, persistence, payment, notifications, and reporting. It also has **tight coupling** because it knows concrete technologies and implementation classes directly.

For example, when switching payment providers, the business class must know the new API. When changing databases, that class must also change. When testing the order placement flow, creating the object may drag in database configuration, payment gateways, and email servers.

### Separating responsibilities and defining contracts

We can reorganize so each component focuses on one part of the business or one technical role:

- `OrderService` orchestrates the order placement flow.
- `OrderRepository` defines how orders are saved and loaded at the contract level.
- `PaymentGateway` defines the payment operation needed by the business.
- `OrderNotifier` defines the notification requirement when an order is confirmed.
- Classes such as `MySqlOrderRepository`, `StripePaymentGateway`, and `SmtpOrderNotifier` handle integration details.

Concise Java example:

```java
interface PaymentGateway {
    PaymentResult charge(Order order);
}

interface OrderRepository {
    void save(Order order);
}

interface OrderNotifier {
    void orderConfirmed(Order order);
}

class OrderService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;
    private final OrderNotifier notifier;

    OrderService(
            PaymentGateway paymentGateway,
            OrderRepository orderRepository,
            OrderNotifier notifier) {
        this.paymentGateway = paymentGateway;
        this.orderRepository = orderRepository;
        this.notifier = notifier;
    }

    void placeOrder(Order order) {
        order.validate();

        PaymentResult result = paymentGateway.charge(order);
        if (!result.isSuccessful()) {
            throw new PaymentFailedException();
        }

        order.markPaid();
        orderRepository.save(order);
        notifier.orderConfirmed(order);
    }
}
```

In this design, `OrderService` focuses on orchestrating the order placement workflow. It does not need to know which SDK executes payment, which database stores orders, or which server sends emails. Those details live behind the contracts the service uses.

This is how **Dependency Inversion** is applied: high-level business logic depends on abstractions tailored to its needs; infrastructure details implement those abstractions. **Dependency Injection** supplies the concrete objects into `OrderService`, such as through the constructor in the example above. Thus, business code does not instantiate or locate infrastructure services itself.

High-level collaboration diagram:

```mermaid
flowchart LR
    OS[OrderService] --> PG[PaymentGateway]
    OS --> OR[OrderRepository]
    OS --> ON[OrderNotifier]
    SP[StripePaymentGateway] -. implements .-> PG
    DB[MySqlOrderRepository] -. implements .-> OR
    SMTP[SmtpOrderNotifier] -. implements .-> ON
```

Interfaces clarify boundaries, while cohesion comes from each component having a consistent responsibility. Simply adding interfaces while leaving one class holding many unrelated duties does not solve the cohesion issue.

## 4. Encapsulation keeps boundaries stable

**Encapsulation** protects state and rules inside a component, exposing only the operations external code needs to use. This is the foundation for reducing coupling: callers do not need to access the callee's data structures or algorithmic details directly.

For instance, external code should request `order.markPaid()` rather than modifying multiple fields such as `paymentStatus`, `paidAt`, and `balance` itself. The order can enforce valid preconditions itself when transitioning state. When how state is stored changes, calling code continues using the same contract.

A good contract should:

- Describe the behavior and data needed by the consumer.
- Avoid exposing concrete implementation classes, libraries, or internal storage structures.
- Define clear enough error rules and results for callers to handle properly.
- Keep its scope small while still reflecting a meaningful concept.

Do not create interfaces simply to mirror every method of a concrete class. An abstraction has value when it expresses a stable collaboration need or enables meaningful implementation replacement.

## 5. Testing boundaries to protect independence

When components collaborate through clear contracts, they can be tested at different scopes:

- **Unit tests for business logic:** pass a `FakePaymentGateway` and `InMemoryOrderRepository` into `OrderService` to verify the workflow without connecting to real services.
- **Contract tests for adapters:** verify that `StripePaymentGateway` and other implementations adhere to the behavior promised by `PaymentGateway`, including success, failure, and predictable error outcomes.
- **Integration tests:** test wiring with the real database, payment provider, or notification system to the extent necessary.

For example, unit tests can verify that an order is saved and notified only after payment succeeds. Tests can also verify that when payment fails, the order is not marked paid. These checks protect the business contract and allow swapping adapters without rewriting the service's entire test suite.

## 6. Applying this in an evolving system

When a small change causes multiple files to need edits, trace the cause of change and dependency boundaries:

1. **Identify responsibilities:** list the data, behavior, and rules the component is handling. Find tasks that have different reasons to change.
2. **Increase cohesion:** group behavior and state serving the same purpose; separate parts with distinct lifecycles or reasons to change.
3. **Encapsulate internals:** keep state and rules inside the component; expose only necessary operations.
4. **Clarify contracts:** identify what the consumer actually needs, including inputs, outputs, and error representation.
5. **Invert and inject dependencies:** have high-level logic use appropriate abstractions, then supply implementations via constructors or application configuration.
6. **Test boundaries:** test business behavior independently and verify adapters comply with the contract.
7. **Evaluate costs:** remove abstractions that do not create meaningful boundaries; avoid splitting so finely that business flows become hard to trace.

Not every dependency is bad. A component must depend on collaboration contracts to complete its task. The goal is to make those dependencies intentional, visible, and stable against foreseeable implementation changes.

## 7. Design self-check

For each component, ask yourself:

- Can I describe the component's primary responsibility in one concrete sentence?
- Do its internal data and behavior serve that responsibility together?
- Are callers accessing state or implementation details they do not need to know?
- Can I swap an adapter for another implementation without modifying business logic?
- Can I test behavior through the contract without starting up the entire infrastructure?

If the answers to these questions are clear, the design generally has better boundaries. Loose coupling limits impact between components; high cohesion keeps each component focused and easy to understand. Combining both principles alongside encapsulation, Dependency Inversion, Dependency Injection, and boundary testing improves maintainability as the system and requirements continue to evolve.

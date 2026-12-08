# Expressing Behavior and Invariants Instead of Merely Collecting Attributes

In Domain-Driven Design (DDD), a domain model needs to express how the business makes decisions and guarantees business rules. A domain object is therefore not just a container for attributes such as an ID, name, quantity, or status. It needs to express business-meaningful actions, check preconditions for an action to be valid, and protect the invariants required by the enterprise.

A model that holds only data, while all decisions are executed externally through attribute assignments, is commonly called an **Anemic Domain Model**. This style may suit simple CRUD applications, but it becomes hard to control when the business involves many states, conditions, exceptions, and relationships across objects.

This lesson explains how to build a Rich Domain Model: placing behavior close to the data and rules it protects, making state transitions explicit, encapsulating invariants within appropriate boundaries, and letting the application layer orchestrate use-case steps. An order example runs throughout the lesson to illustrate the shift from a bag of attributes to a model with business responsibilities.

## 1. From Data-Holding Objects to Objects with Business Responsibilities

### 1.1. A Domain Model Must Describe What the Business Does

Suppose a sales system has an order object with the following attributes:

- Order ID.
- List of order lines.
- Total amount.
- Status.
- Creation timestamp.

If the object only exposes getters and setters, other classes can freely change status, quantities, and totals. Business questions such as “which orders are allowed to be confirmed?”, “can a delivered order be cancelled?”, or “can an order with no lines be confirmed?” end up scattered across controllers, services, or the UI.

When rules are scattered, each place can apply different checks. One feature forgets to check status; another updates the total amount out of sync with the order lines. Data may still have valid types and be non-null, yet the business state has become meaningless.

A behavioral model places decisions where enough knowledge exists to protect the rules. Instead of asking an external object to mutate multiple attributes directly, we ask the object to perform a meaningful action:

- Add an order line.
- Change quantity while the order is still editable.
- Confirm the order when conditions are met.
- Cancel the order when policy permits.
- Mark as shipped once the order is confirmed.

Method names express the business language and constrain which changes can occur.

### 1.2. Distinguishing Data, Behavior, and Invariants

These three elements are closely related yet play distinct roles:

| Element | Meaning | Example in an Order |
|---|---|---|
| Data (state) | Information describing the object at a point in time | Order status, order lines, quantities |
| Behavior | Business action the object can perform | Confirm, cancel, change quantity |
| Invariant | Condition that must always hold true within the model boundary | Line quantity must be greater than 0; an empty order cannot be confirmed |

Behavior typically changes state, but not every state change is valid. Invariants define the conditions the model must uphold before and after behavior executes.

For example, order status may transition from Draft to Confirmed. Transitioning from Delivered back to Draft, however, may be invalid. The model should know the allowed transitions instead of letting external callers assign status values directly.

### 1.3. A Domain Model Expresses Business Knowledge

A model is not merely a copy of database table structures. It is an abstraction of the key concepts, rules, and decisions within a business scope.

A database table with an `ORDER_STATUS` column does not by itself explain:

- Which statuses exist?
- Which conditions allow transitioning from one status to another?
- Who is authorized to perform a transition?
- What commitments are created upon transition?
- Which actions must be rejected?

A domain model answers those questions through meaningful data types, methods, rules, and relationships.

## 2. Anemic Domain Model vs. Rich Domain Model

### 2.1. Anemic Domain Model

In an Anemic Domain Model, domain classes mainly contain fields and getters/setters. Business logic lives in external services. Simple example:

~~~java
public class Order {
    private String id;
    private String status;
    private int totalQuantity;

    public String getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public int getTotalQuantity() {
        return totalQuantity;
    }

    public void setTotalQuantity(int totalQuantity) {
        this.totalQuantity = totalQuantity;
    }
}
~~~

An external service might do:

~~~java
public class OrderService {
    public void confirm(Order order) {
        if (order.getTotalQuantity() <= 0) {
            throw new IllegalStateException("Order is empty");
        }

        if (!"DRAFT".equals(order.getStatus())) {
            throw new IllegalStateException("Order cannot be confirmed");
        }

        order.setStatus("CONFIRMED");
    }
}
~~~

This code can work, but the confirmation rule lives in `OrderService`. If another task also needs to confirm an order and forgets to check the preconditions, inconsistent behavior results.

Another problem is that setters allow any caller to change state without passing through any rules. The model cannot protect its own valid state.

### 2.2. Rich Domain Model

In a Rich Domain Model, the object that owns the data also owns the behaviors and rules directly tied to that data.

~~~java
public class Order {
    private OrderStatus status;
    private final List<OrderLine> lines = new ArrayList<>();

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be confirmed"
            );
        }

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An empty order cannot be confirmed"
            );
        }

        status = OrderStatus.CONFIRMED;
    }
}
~~~

External callers simply request:

~~~java
order.confirm();
~~~

`Order` checks its preconditions and performs the state transition itself. Callers do not need to know how internal rules are enforced.

The key point is not merely moving a few `if` statements into another class. Behavior must belong to the object or domain service that holds the responsibility and knowledge required to make that decision.

### 2.3. Not Every Application Needs a Rich Model

A Rich Domain Model is valuable when the business has rules, states, behaviors, and context-dependent decisions. For a simple CRUD screen with few rules and no meaningful lifecycle, a simpler model may be a better fit.

Do not add extra classes, interfaces, or factories just to make an application look like DDD. The richness of the model should match the complexity of the business. DDD aims to model the actual problem accurately, not maximize pattern count.

## 3. Behavior Should Express Business Intent

### 3.1. Use Methods That Express Actions

Good methods express what the user or business wants to do:

- `confirm()`
- `cancel(reason)`
- `addLine(product, quantity, price)`
- `changeQuantity(product, quantity)`
- `reserve()`
- `release()`
- `approve()`
- `reject(reason)`

Method names help readers understand intent without having to infer it from a sequence of setters.

Compare:

~~~java
order.setStatus("CONFIRMED");
order.setConfirmedAt(now);
order.setCanEdit(false);
~~~

with:

~~~java
order.confirm();
~~~

The second form lets the model decide which attributes need updating, which conditions must be checked, and which events must be recorded.

### 3.2. Encapsulate State

Encapsulation means restricting how external code observes and modifies state. Avoid exposing setters for critical attributes. Internal collections should likewise never be returned in a directly mutable form.

For example:

~~~java
public List<OrderLine> lines() {
    return List.copyOf(lines.values());
}
~~~

Callers receive an unmodifiable copy. Adding or removing an order line requires calling a method on `Order`, where the relevant rules are enforced.

Encapsulation is not just declaring fields `private`. If an object returns a mutable collection, or exposes public setters for business state, control still leaks outward.

### 3.3. Keep Behavior Semantics Clear

A method like `update()` or `process()` is too generic. It does not indicate which business decision is taking place.

Use names that reflect goals and conditions:

- `submitForApproval()` expresses a request to enter an approval workflow.
- `approve()` expresses the approval decision.
- `markAsPaid()` can be misleading if only a payment request was received.
- `recordPaymentAuthorization()` expresses the fact accurately if the business is only confirming an authorized amount.

Precise naming prevents confusion between requests, outcomes, and states.

## 4. Business Invariants

### 4.1. Invariants Are Conditions That Must Always Be Guaranteed

An invariant is a condition that the model must maintain throughout an object's lifecycle or within a defined consistency boundary.

Examples for an order:

- Every order line's quantity must be greater than 0.
- An order may contain only lines in the same currency as the order.
- An empty order cannot be confirmed.
- A delivered order cannot revert to Draft status.
- A confirmed order cannot have its lines modified unless policy permits.

These conditions differ from UI checks. Whether an action arrives from an API, a batch job, a message handler, or an admin screen, the rule must still be enforced.

### 4.2. Distinguish Invariants from Input Validation

Not every data check is an invariant.

| Check Type | Example | Typical Handling Layer |
|---|---|---|
| Input syntax check | Date string matches expected format | API boundary or parser |
| Required field check | Request includes customer ID | API/application layer and appropriate types |
| Value validity check | Quantity is greater than 0 | Value Object or domain model |
| Business rule | Only Draft orders allow editing lines | Entity or Aggregate |
| Aggregate invariant | Total amount and lines remain consistent per policy | Aggregate Root |
| Cross-context coordination rule | Proceed only after suitable reservation and payment results | Application service or Process Manager |

Some checks may appear in multiple layers for different purposes. An API can validate early to return friendly messages, yet the domain model must still protect invariants so it never depends on every call passing through that API.

### 4.3. Invariants Must Be Protected Where Decision Authority Lives

If a rule involves an object and its internal parts, place the rule on the corresponding Entity or Aggregate.

For example, `Order` controls order confirmation because it owns the order status and line list. A controller should not check those conditions itself and then assign the status.

If a rule spans multiple Aggregates or multiple Bounded Contexts, do not build one giant object to hold everything. Distinguish among:

- Invariants that must be enforced atomically inside a single Aggregate.
- Rules coordinating across multiple Aggregates.
- Long-running processes requiring asynchronous handling and compensation.
- Rules belonging to a domain service because no single Entity naturally owns them.

### 4.4. Invariants Must Hold After Every Public Behavior

An Aggregate can be newly created, loaded from a repository, modified via an API, or updated from a message. Every execution path must preserve the conditions the model guarantees.

Do not enforce invariants only in a constructor and then let setters bypass them. Similarly, never let a public method return a directly mutable internal object.

A violated invariant can leave persisted data no longer representing a valid business state. When loading legacy data, have mechanisms to detect and handle invalid records rather than assuming every stored row is valid.

## 5. Expressing Lifecycles with States and Valid Transitions

### 5.1. State Is More Than a Raw String

Using free-form strings for status invites typos and invalid values. A finite set of states can be represented with an enum:

~~~java
public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED,
    SHIPPED
}
~~~

An enum constrains the values that can be represented, but it does not automatically enforce valid transitions. Behavioral methods are still needed to govern the lifecycle.

### 5.2. Describing State Transitions

A state transition diagram helps domain experts and developers verify rules together:

~~~text
          add/change/remove lines
                    |
                    v
                 DRAFT
                /     \
       cancel /       \ confirm (has lines)
             v         v
         CANCELLED  CONFIRMED
                       /  \
              cancel /    \ markShipped
                    v      v
                CANCELLED SHIPPED
~~~

This diagram is illustrative. Actual policy may allow cancelling after confirmation, yet cancellation might require checking whether items have already been picked or handed over.

Specify clearly:

- Starting state.
- Allowed action.
- Preconditions before transitioning.
- Resulting state.
- Forbidden actions.
- Relevant roles or permissions.
- Domain events produced after transitioning.

### 5.3. Disallow Arbitrary State Transitions

Avoid methods like `setStatus(nextStatus)` if they allow callers to pick any status arbitrarily. Instead, provide meaningful behaviors that check preconditions.

~~~java
public void markShipped() {
    if (status != OrderStatus.CONFIRMED) {
        throw new IllegalStateException(
            "Only a confirmed order can be shipped"
        );
    }

    status = OrderStatus.SHIPPED;
}
~~~

If there are many branches or complex conditions, policies or state transitions can be factored into easier-to-test components. However, final decision authority should remain with the model that owns the state.

## 6. Placing Behavior Properly in Entity, Value Object, and Aggregate

### 6.1. Entity: Behavior Tied to an Identity

An Entity has a distinct identity and persists across multiple state changes. Two Entities with identical attributes can still be two separate objects if their identities differ.

For example, two orders with the same customer, lines, and total amount are still two different orders because their Order IDs differ.

Entities usually own behaviors that change their own state. `Order` can confirm or cancel an order. `Account` can lock or unlock an account according to policy.

Not every Entity needs many methods. Place behavior on an Entity when that behavior depends on the Entity's identity, state, or owned rules.

### 6.2. Value Object: Behavior Based on Values

A Value Object has no independent identity; it is defined by the values of its attributes and should generally be immutable.

For example, `Money` can provide:

- Adding two monetary amounts in the same currency.
- Multiplying by a valid quantity.
- Comparing values.
- Rejecting operations between two different currencies unless a conversion rule exists.

~~~java
public record Money(BigDecimal amount, Currency currency) {

    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Money amount cannot be negative"
            );
        }
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money multiply(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException(
                "Quantity cannot be negative"
            );
        }

        return new Money(
            amount.multiply(BigDecimal.valueOf(quantity)),
            currency
        );
    }

    public static Money zero(Currency currency) {
        return new Money(BigDecimal.ZERO, currency);
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Currencies must match"
            );
        }
    }
}
~~~

`Money` both holds data and protects operation rules. Callers do not have to check currencies manually before every addition.

This example illustrates structure; real financial systems also need rules for scale, rounding mode, zero-decimal currencies, and domain-specific rounding policies.

### 6.3. Aggregate: Boundary Protecting Invariants

An Aggregate is a cluster of domain objects treated as a consistency unit. The Aggregate Root is the external entry point responsible for protecting the cluster's invariants.

For example, `Order` can be the Aggregate Root managing internal `OrderLine` instances. External code asks `Order` to add or edit lines through `Order`'s behavior, rather than pulling out an `OrderLine` and modifying it arbitrarily.

An Aggregate should be scoped just large enough to protect the rules that must remain consistent together. Packing too many objects into one Aggregate makes every change heavy and causes contention. Splitting too finely leaves invariants that belong together vulnerable to violation.

### 6.4. Repository: Saving and Loading Aggregates

A Repository provides a domain-language interface for retrieving and storing Aggregates. The application layer typically uses a repository to load an Aggregate, invoke behavior, and save the result.

A Repository should not become the home for confirmation, cancellation, or pricing rules. Its job is retrieval and persistence; the Aggregate's job is keeping business state valid.

## 7. Java Example: Building an Order with Behavior and Invariants

The example below uses Java 17 with `record` for Value Objects and small data types. Its goal is to illustrate how rules are placed in the model. In a real project, each public type should live in its own file and may need integration with a persistence framework.

To stay focused on the model, standard imports such as `java.math.BigDecimal` and `java.util` types are omitted from these snippets.

### 7.1. Defining Domain Types

~~~java
public record OrderId(String value) {
    public OrderId {
        Objects.requireNonNull(value);

        if (value.isBlank()) {
            throw new IllegalArgumentException(
                "Order id is required"
            );
        }
    }
}
~~~

~~~java
public record ProductId(String value) {
    public ProductId {
        Objects.requireNonNull(value);

        if (value.isBlank()) {
            throw new IllegalArgumentException(
                "Product id is required"
            );
        }
    }
}
~~~

~~~java
public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED,
    SHIPPED
}
~~~

`OrderLine` in this example is a component managed inside `Order`. It is immutable so changing quantity produces a new value, with `Order` controlling the replacement.

~~~java
public record OrderLine(
    ProductId productId,
    int quantity,
    Money unitPrice
) {
    public OrderLine {
        Objects.requireNonNull(productId);
        Objects.requireNonNull(unitPrice);

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }

    public Money subtotal() {
        return unitPrice.multiply(quantity);
    }

    public OrderLine withQuantity(int newQuantity) {
        return new OrderLine(productId, newQuantity, unitPrice);
    }
}
~~~

### 7.2. Defining Domain Events

A domain event represents a meaningful occurrence that has happened in the model.

~~~java
public interface DomainEvent {
}
~~~

~~~java
public record OrderConfirmed(
    OrderId orderId,
    Money total
) implements DomainEvent {
}
~~~

~~~java
public record OrderCancelled(
    OrderId orderId,
    String reason
) implements DomainEvent {
}
~~~

~~~java
public record OrderShipped(
    OrderId orderId
) implements DomainEvent {
}
~~~

These events are minimal examples. Real systems may require an event ID, occurrence timestamp, schema version, correlation ID, or tracing metadata. Do not include sensitive data in events if consumers do not need it.

### 7.3. Building the Aggregate Root

~~~java
public final class Order {

    private final OrderId id;
    private final Currency currency;
    private final Map<ProductId, OrderLine> lines =
        new LinkedHashMap<>();

    private final List<DomainEvent> domainEvents =
        new ArrayList<>();

    private OrderStatus status = OrderStatus.DRAFT;

    public Order(OrderId id, Currency currency) {
        this.id = Objects.requireNonNull(id);
        this.currency = Objects.requireNonNull(currency);
    }

    public void addLine(
        ProductId productId,
        int quantity,
        Money unitPrice
    ) {
        ensureDraft();
        ensureCurrency(unitPrice);

        if (lines.containsKey(productId)) {
            throw new IllegalArgumentException(
                "Product already exists in order"
            );
        }

        lines.put(
            productId,
            new OrderLine(productId, quantity, unitPrice)
        );
    }

    public void changeQuantity(
        ProductId productId,
        int newQuantity
    ) {
        ensureDraft();

        OrderLine current = requireLine(productId);
        lines.put(
            productId,
            current.withQuantity(newQuantity)
        );
    }

    public void removeLine(ProductId productId) {
        ensureDraft();

        if (lines.remove(productId) == null) {
            throw new IllegalArgumentException(
                "Order line does not exist"
            );
        }
    }

    public void confirm() {
        ensureDraft();

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An empty order cannot be confirmed"
            );
        }

        status = OrderStatus.CONFIRMED;
        domainEvents.add(
            new OrderConfirmed(id, total())
        );
    }

    public void cancel(String reason) {
        if (status == OrderStatus.SHIPPED) {
            throw new IllegalStateException(
                "A shipped order cannot be cancelled"
            );
        }

        if (status == OrderStatus.CANCELLED) {
            throw new IllegalStateException(
                "Order is already cancelled"
            );
        }

        if (reason == null || reason.isBlank()) {
            throw new IllegalArgumentException(
                "Cancellation reason is required"
            );
        }

        status = OrderStatus.CANCELLED;
        domainEvents.add(
            new OrderCancelled(id, reason)
        );
    }

    public void markShipped() {
        if (status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException(
                "Only a confirmed order can be shipped"
            );
        }

        status = OrderStatus.SHIPPED;
        domainEvents.add(new OrderShipped(id));
    }

    public Money total() {
        Money result = Money.zero(currency);

        for (OrderLine line : lines.values()) {
            result = result.add(line.subtotal());
        }

        return result;
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines.values());
    }

    public List<DomainEvent> pullDomainEvents() {
        List<DomainEvent> result =
            List.copyOf(domainEvents);

        domainEvents.clear();
        return result;
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be modified"
            );
        }
    }

    private void ensureCurrency(Money money) {
        if (!currency.equals(money.currency())) {
            throw new IllegalArgumentException(
                "Order line currency must match order currency"
            );
        }
    }

    private OrderLine requireLine(ProductId productId) {
        OrderLine line = lines.get(productId);

        if (line == null) {
            throw new IllegalArgumentException(
                "Order line does not exist"
            );
        }

        return line;
    }
}
~~~

The `pullDomainEvents` method in the example merely illustrates how an Aggregate exposes recorded events. Real applications must persist events durably alongside the Aggregate's transaction—such as via a Transactional Outbox—and avoid clearing events from memory before the event storage mechanism has reliably accepted them.

### 7.4. Invariants Protected by Order

| Invariant | Protected By | How It Is Protected |
|---|---|---|
| Order ID is non-empty | `OrderId` | Checked on Value Object creation |
| Product ID is non-empty | `ProductId` | Checked on Value Object creation |
| Order line quantity > 0 | `OrderLine` | Checked in constructor |
| Line currency matches order currency | `Order` | `ensureCurrency` |
| No duplicate product IDs | `Order` | `addLine` checks the map |
| Only Draft orders can be modified | `Order` | `ensureDraft` |
| Empty orders cannot be confirmed | `Order` | `confirm` |
| Only confirmed orders can be shipped | `Order` | `markShipped` |
| Shipped orders cannot be cancelled | `Order` | `cancel` |

When all public behaviors pass through the Aggregate Root, these conditions do not depend on whether a controller or application service remembers to check them.

This example illustrates just one order policy. A business might allow editing an order for a window after confirmation, cancelling after packing with approval, or having dedicated statuses for partial delivery. In such cases, adjust the model to match the rules confirmed with domain experts.

### 7.5. Limitations of the Example and Questions to Clarify Before Real Use

The example above is intentionally simplified. A real system needs to clarify further:

- Is the line price the price at order placement time or the current catalog price?
- Where are taxes, discounts, and shipping fees calculated?
- Can the same product appear on multiple order lines?
- Can an order be partially delivered?
- Does cancelling an order after reserving stock require releasing a `Reservation`?
- Can a payment succeed after the order has expired?
- Who is authorized to cancel or confirm an order?
- How are domain events stored with the Aggregate to avoid losing events during process crashes?

Do not fill in those rules using technical guesses. Discover them within the business domain.

## 8. Separating Responsibilities Between Domain, Application, and Infrastructure

A Rich Domain Model does not mean everything belongs inside Entities. Each layer should hold the right kind of responsibility.

### 8.1. Domain Model

The domain layer holds business concepts and rules:

- Entities and Value Objects.
- Aggregates and Aggregate Roots.
- Domain Services when behavior does not naturally belong to an Entity or Value Object.
- Domain Events.
- Business policies and specifications when needed.

The Domain Model should not depend directly on HTTP requests, controllers, SQL, message brokers, or specific frameworks.

### 8.2. Application Service

An Application Service coordinates a use case:

1. Receive the request from an interface or message handler.
2. Load the Aggregate via a repository.
3. Invoke domain behavior.
4. Save the Aggregate.
5. Coordinate publishing or handling events according to the application's mechanism.
6. Return the result to the caller.

Example:

~~~java
public class ConfirmOrderUseCase {

    private final OrderRepository orderRepository;
    private final UnitOfWork unitOfWork;

    public ConfirmOrderUseCase(
        OrderRepository orderRepository,
        UnitOfWork unitOfWork
    ) {
        this.orderRepository = orderRepository;
        this.unitOfWork = unitOfWork;
    }

    public void execute(OrderId orderId) {
        Order order = orderRepository.findById(orderId)
            .orElseThrow(OrderNotFoundException::new);

        order.confirm();

        orderRepository.save(order);
        unitOfWork.commit();
    }
}
~~~

The Application Service does not check the line list itself and then assign the status. It asks `Order` to execute the behavior and lets `Order` protect its invariants.

In real deployments, transaction boundaries and event publishing must be designed to avoid saving an Aggregate while losing its events, or publishing events before a transaction commits. Transactional Outbox is a technique commonly considered for this case.

### 8.3. Repository

A Repository focuses on retrieving and persisting Aggregates:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    void save(Order order);
}
~~~

A Repository should not contain methods carrying business logic such as `confirmOrder`, `cancelOrder`, or `calculateBusinessEligibility` when those decisions belong to the domain model. Repositories can provide queries to locate Aggregates, while behavior still executes on the Aggregate.

### 8.4. Domain Service

Some rules involve multiple Entities or Value Objects with no single object naturally owning them. In that case, a Domain Service can be used.

For example, evaluating eligibility for a pricing policy may require information about the customer, contract, and product. If this is a business decision, it can be modeled as a domain service named in the Ubiquitous Language.

A Domain Service should be stateless, named to express domain behavior, and never become a dumping ground for all logic simply because it is convenient to call. If behavior truly belongs to `Order` or a specific Aggregate, place it there.

### 8.5. Infrastructure

Infrastructure handles technical details such as:

- Database connections.
- ORM and mappings.
- Sending messages.
- Calling payment gateways.
- File storage.
- Logging and telemetry.

Infrastructure supports the domain model's operation. It should not become the place that decides rules such as whether an order can be confirmed.

## 9. How to Discover Behavior and Invariants from the Business

To avoid designing models from guesswork, discover behavior through concrete scenarios and real decisions.

### 9.1. Start with Business Verbs

Reread job descriptions and write down the verbs:

- Confirm order.
- Reserve stock.
- Approve application.
- Assess risk.
- Cancel request.
- Issue refund.
- Dispatch shipment.

For each verb, ask who is authorized to perform it, preconditions before execution, post-action outcomes, and reasons for rejection.

### 9.2. Look for Conditional Phrasing

Certain words often reveal invariants or business rules:

- Only when...
- Must not...
- Must always...
- Unless...
- At most...
- At least...
- Within...
- If and only if...

For example: “Only when the customer has confirmed the substitution option may staff resume processing the order.” That sentence can lead to a substitution-confirmation behavior and a state transition precondition.

### 9.3. Use Examples and Counterexamples

For each rule, find:

- A case where the rule applies.
- A closely related case where it does not apply.
- An exception case with special approval authority.
- A case with missing or late-arriving data.

For example, if “a confirmed order cannot be edited” is a rule, ask whether staff may change the delivery address, under what conditions, and whether that change affects pricing, taxes, or shipping.

### 9.4. Determine the Scope of an Invariant

A condition may belong to different scopes:

- Value Object scope: non-negative money, non-empty identifier.
- Entity scope: a locked account cannot perform actions requiring active status.
- Aggregate scope: an empty order cannot be confirmed.
- Multi-Aggregate workflow scope: initiate shipment only after stock reservation and suitable payment conditions exist.
- Multi-Bounded-Context scope: a workflow must coordinate outcomes from independent models.

Identifying scope prevents placing rules too low or too high. A rule should not be duplicated across multiple places without a clear owner.

### 9.5. Write Rules as Testable Examples

You can use a table:

| Given (initial state) | When (action) | Then (expected outcome) |
|---|---|---|
| Draft order with at least one line | Confirm order | Order transitions to Confirmed |
| Draft order with no lines | Confirm order | Action is rejected |
| Confirmed order | Change quantity | Action is rejected per example policy |
| Shipped order | Cancel order | Action is rejected |
| Line with quantity 0 | Create order line | Cannot create `OrderLine` |

These examples can become unit tests for the domain model. When domain experts change a rule, the team updates the corresponding examples and tests.

## 10. Testing Behavior and Invariants

### 10.1. Test Behavior Through the Domain API

Tests should invoke public behaviors rather than mutating internal fields directly. This verifies how callers of the model actually interact with the object.

~~~java
@Test
void shouldConfirmDraftOrderWithLines() {
    Order order = new Order(
        new OrderId("ORD-1"),
        Currency.getInstance("VND")
    );

    order.addLine(
        new ProductId("P-1"),
        2,
        new Money(
            new BigDecimal("100000"),
            Currency.getInstance("VND")
        )
    );

    order.confirm();

    assertEquals(OrderStatus.CONFIRMED, order.status());
}
~~~

~~~java
@Test
void shouldRejectConfirmationWhenOrderIsEmpty() {
    Order order = new Order(
        new OrderId("ORD-2"),
        Currency.getInstance("VND")
    );

    assertThrows(
        IllegalStateException.class,
        order::confirm
    );

    assertEquals(OrderStatus.DRAFT, order.status());
}
~~~

The second test verifies two things: the action is rejected and the state remains unchanged. A failed method must never leave an Aggregate in a half-updated state.

### 10.2. Testing Value Objects

Value Objects should be tested for their operations and validity conditions:

- `Money` adds two amounts in the same currency.
- `Money` rejects addition across different currencies.
- `Quantity` rejects invalid values.
- Addresses or date ranges satisfy domain constraints.

### 10.3. Testing State Transitions

For each status, list allowed and forbidden actions. You can build a decision table or state transition table to avoid missing branches.

There is no need to test every combination if they lack business meaning. Prioritize valid transitions, forbidden transitions, and important boundary cases.

### 10.4. Testing at the Aggregate and Integration Levels

Unit tests verify internal invariants. Integration tests should verify that repositories save and reload Aggregates without losing semantics or breaking state. For events, verify that events are published only through the agreed mechanism after changes are committed.

Avoid using unit tests to mirror every detail of the implementation. Tests should verify observable behavior and business commitments.

## 11. Common Mistakes When Modeling Behavior

### Turning Setters into Nicely Named Methods

A `setConfirmed()` method is still a setter if it merely assigns state without checking preconditions and enforcing rules. Behavior must express business decisions, not just rename technical mutations.

### Putting All Logic into a Service

If all behavior lives in `OrderService`, `CustomerService`, or a giant `DomainManager`, Entities remain mere data bags. Place behavior close to the data and invariants it protects.

### Putting All Logic into Entities

Not every rule belongs on an Entity. Behavior coordinating multiple Aggregates may belong in a Domain Service or Application Service depending on its nature. Calling external systems and managing transactions belong to application/infrastructure layers.

### Exposing Setters to Please an ORM

Framework convenience should not sacrifice invariant protection. Choose appropriate mappings, constructors, or factories while keeping the domain API clear. If a framework needs special constructors or accessors, restrict their visibility as far as the framework and project allow.

### Recalculating Data in Multiple Ways

If the order total can be updated from order lines in several places, they can drift out of sync. Define which value is the source of truth, which values can be derived, and where rounding rules belong.

### Using Free-Form Statuses and Allowing Arbitrary Transitions

String statuses paired with public setters easily produce invalid values and illegal transitions. Use explicit state types and behavioral methods.

### Enforcing Invariants Only in the UI

Another API, batch job, or message handler can bypass UI validation. The domain model must protect core rules itself.

### Making Aggregates Too Large

Putting every object related to an order into the same Aggregate increases load size, contention, and change friction. Keep inside an Aggregate only what must remain consistent together.

### Confusing Invariants with System-Wide Workflows

A workflow spanning multiple Bounded Contexts cannot always be enforced inside a single Aggregate. Use orchestration, events, and compensating actions where appropriate.

## 12. Checklist for Building a Rich Behavioral Model

Before considering a model sufficiently clear, verify:

- Main concepts are named using the business language.
- Entities have identity and behaviors matching their lifecycle.
- Value Objects are immutable and protect value constraints.
- Aggregate Roots control changes that must remain consistent together.
- No public setters break critical invariants.
- Internal collections cannot be mutated directly from outside.
- Behavior names express business intent.
- Each behavior checks preconditions and performs valid state transitions.
- Domain Events describe only facts that have actually occurred.
- Application Services coordinate use cases without usurping domain rules.
- Repositories save and load Aggregates without replacing business behavior.
- Rules have been turned into examples and tests.
- Model complexity matches actual business complexity.

## 13. Practice Exercise: Modeling a Refund Request

An online store receives refund requests for paid orders. Assumed policy:

- Only paid orders are eligible for a refund request.
- The requested amount must be greater than 0 and must not exceed the remaining refundable amount.
- An order may be refunded multiple times as long as the cumulative amount does not exceed the limit.
- When a request is accepted, the system records a pending refund request.
- Only when the payment provider confirms completion is the amount recorded as refunded.

Tasks:

1. Identify the appropriate Entity, Value Object, and Aggregate.
2. List the invariants of each object.
3. Propose behaviors to submit, approve, reject, and record results.
4. Distinguish a refund request command from a refund completed event.
5. Define the responsibilities of the Application Service and the Payment Gateway Adapter.
6. Write Given-When-Then cases for a valid request, exceeding the remaining amount, an unpaid order, and a delayed provider callback.

### 13.1. Suggested Model

You might model:

- `Payment` as an Aggregate owning the captured amount and refunded amount.
- `Money` as a Value Object protecting currency and arithmetic.
- `RefundRequest` as an Entity if it has its own lifecycle and identity.
- `Payment` having a `requestRefund(amount)` behavior, while actually recording completion occurs only upon receiving a verified result from the provider.

An important policy point is not deducting the refunded amount immediately upon submitting a request. Tracking pending refund amounts may be necessary to prevent concurrent requests from exceeding the limit. This is an invariant to verify with domain experts and model according to how the enterprise manages transactions.

### 13.2. Sample Test Cases

| Given | When | Then |
|---|---|---|
| Payment captured 1,000,000 VND, no refund requests | Request refund of 300,000 VND | Request is recorded if policy allows |
| Payment has not captured funds | Request refund | Rejected |
| 800,000 VND already refunded | Request additional 300,000 VND against 1,000,000 VND limit | Rejected |
| Refund request awaiting provider | Callback has not arrived yet | Not marked as completed |
| Provider confirms completion | Record outcome | Refunded amount updated and appropriate event emitted |

These scenarios serve as test data for the assumed policy. A real system needs to confirm how multiple pending requests, duplicate callbacks, partial refunds, and reconciliation are handled.

## Conclusion

A domain model in DDD must express behavior and protect invariants to reflect how the business actually makes decisions. Entities, Value Objects, and Aggregates are not just data structures; they are where domain meaning, actions, states, and validity conditions live.

When behavior is placed properly, external code does not need to mutate multiple attributes directly or memorize every rule. Application Services coordinate use cases, Repositories manage loading and saving Aggregates, and the Domain Model retains decision authority over the business rules it owns. Starting from real scenarios, identifying invariants, modeling state transitions, and testing behaviors turns the model into a shared language between experts and developers.

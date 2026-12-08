# Intention-Revealing Interfaces in Ubiquitous Language

In Domain-Driven Design (DDD), evolvable design begins with the ability to express the business domain accurately. A class may be concise and fast, but if readers have to trace through several helper methods to understand what an operation means, its interface does not communicate its intention well.

Here, an interface is the API surface that one component exposes to another: public methods on Entities and Aggregates, Repository interfaces, Domain Services, Application Services, Commands, and their associated data types. The names and organization of these components should use the language shared by domain experts and the development team.

For example, `Order` might expose a `setStatus(PLACED)` method. That method tells you which field is being changed, but it does not clearly express the business action, validity conditions, or consequences of placing an order. A `place()` method reveals intention much better: the caller asks to place the order; the Aggregate checks whether the order can be placed and performs the valid state transition.

An intention-revealing interface helps readers understand how to use a component without knowing its internal details. It also creates a focal point for changing business rules, reduces edits across multiple places as the model evolves, and keeps tests focused on meaningful behavior.

## 1. What is an interface in a domain model?

An interface is not just the Java `interface` keyword. In object-oriented design, it is the set of operations and data that an object or module makes available to the outside.

For example:

```java
public class Order {
    public void place() { ... }
    public void cancel(CancellationReason reason) { ... }
    public void changeShippingAddress(ShippingAddress address) { ... }
}
```

The three public methods above form part of `Order`'s interface. Callers know they can place, cancel, and change the shipping address. They do not need direct access to status fields or knowledge of how the Aggregate stores data.

In DDD, this interface should reflect the domain model and Ubiquitous Language. If domain experts speak of placing an order, reserving stock, or confirming payment, API names should accurately reflect those concepts when they belong to the corresponding object's responsibility.

### 1.1. A good interface states clearly what the caller is asking for

| Technical-leaning interface | Intention-revealing interface |
|---|---|
| `setStatus(PLACED)` | `place()` |
| `setStatus(CANCELLED)` | `cancel(reason)` |
| `updateAddress(address)` | `changeShippingAddress(address)` |
| `setQuantity(lineId, quantity)` | `changeLineQuantity(lineId, quantity)` |
| `process()` | `authorizePayment()` or `capturePayment()` |
| `validate()` | `confirmEligibility()` if that is the actual domain term |

The names in the right column are not automatically good in every context. Choose the names the business actually uses and that accurately reflect the outcome of the operation. For example, authorizing payment and capturing payment are two distinct payment actions; they should not be conflated just because both involve payment processing.

### 1.2. An interface is not a place to expose data structures

An Aggregate may contain many fields, collections, and child objects. That does not mean callers should be allowed to read or modify all of them.

```java
public class Order {
    private OrderStatus status;
    private List<OrderLine> lines;
    private ShippingAddress shippingAddress;
    private Money total;
}
```

If a class exposes a suite of public setters, every caller can assemble state on its own. The Aggregate struggles to protect invariants because rules are scattered across call sites.

An intentional interface exposes only the behaviors that are needed. Internal data is kept private or exposed only through appropriate read values.

## 2. Start from the domain language

Method names should not be chosen simply because they are convenient to type. They must come from how the business describes work, decisions, and outcomes.

### 2.1. Look for verbs and nouns in domain conversations

When analyzing a use case, listen for sentences such as:

- Staff place the order after verifying the information.
- The customer requests to cancel the order.
- The warehouse reserves inventory quantity for the order.
- Finance confirms the payment.
- Delivery staff hand over the parcel to the carrier.

The verbs place, request cancellation, reserve, confirm, and hand over often suggest behaviors or events. The nouns order, reserved quantity, payment, and parcel suggest domain concepts.

However, not every verb becomes a method on an Entity. Identify the responsible object and Aggregate boundary before defining the API.

### 2.2. Use the same term for the same meaning

If the business calls an action placing an order, the code should not call `submit()` in one place, `confirm()` in another, and `activate()` in another when all three refer to the same thing. Different names lead readers to think there are three different states or workflows.

Conversely, if submitting an order request and confirming an order are two distinct steps, do not merge them into a single generic method just to reduce the number of APIs. The language must reflect meaningful distinctions.

### 2.3. Avoid technical jargon as domain names

Names like `persistOrder()`, `executeOperation()`, or `handleFlag()` describe implementation mechanics or are overly generic. They do not help readers understand the business goal.

A Repository may have `save(order)` because its responsibility is persistence. But the Aggregate should have `place()` because its responsibility is executing the order-placement behavior. Each layer needs names that fit its role.

### 2.4. Validate terminology with domain experts

A name that sounds natural to a developer may not carry the same meaning to the business. Ask domain experts:

- Is this action actually placing an order?
- After this action, what state is the order in?
- Is this different from confirming an order?
- Who has the authority to perform it?
- What conditions cause the operation to be rejected?
- Does it trigger any subsequent notifications or obligations?

Their answers help the interface reflect the true model rather than merely renaming methods for aesthetics.

## 3. Replace generic setters with meaningful behavior

Setters often expose internal structure and allow state changes without going through domain rules. Not every setter is wrong: simple Value Objects or DTOs may need data assignment operations. But for an Aggregate Root, business state changes should go through meaningful behavior.

### 3.1. Example of a confusing API

```java
public class Order {
    private OrderStatus status;
    private String cancellationReason;

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public void setCancellationReason(String reason) {
        this.cancellationReason = reason;
    }
}
```

Callers have to know on their own which order to call the two setters in. They can also set the status to `CANCELLED` without providing a reason, or reset the status back to `DRAFT` after the order has already been delivered.

The rules live in the caller's head instead of being protected by the Aggregate.

### 3.2. Put the rules into domain behavior

```java
public class Order {
    private OrderStatus status;
    private CancellationReason cancellationReason;

    public void cancel(CancellationReason reason) {
        if (status == OrderStatus.SHIPPED ||
            status == OrderStatus.DELIVERED) {
            throw new OrderCannotBeCancelledException(id);
        }

        if (status == OrderStatus.CANCELLED) {
            throw new OrderAlreadyCancelledException(id);
        }

        this.cancellationReason = Objects.requireNonNull(reason);
        this.status = OrderStatus.CANCELLED;
    }
}
```

Now, cancelling an order is a complete, cohesive behavior. The Aggregate checks the current state, requires a reason, and updates the related fields as a single business decision.

The method name also helps callers understand the goal without having to know that two fields are updated.

### 3.3. Do not create methods that merely wrap a setter

A method with a business name that simply assigns a field without enforcing rules can create a false sense of safety:

```java
public void cancel() {
    this.status = OrderStatus.CANCELLED;
}
```

If cancelling an order requires checking status, reason, refund, or permissions, this method does not express the full behavior. A good interface must lead to correct behavior, not merely look nicely named.

### 3.4. Keep the API small yet expressive

There is no need to create a method for every field. Provide the business operations that callers genuinely need.

For example, instead of exposing `setRecipientName`, `setStreet`, `setCity`, and `setPostalCode`, the Aggregate can expose `changeShippingAddress(address)` if the business treats the shipping address as a single unit of change.

## 4. Choose clear and consistent method names

A good name quickly answers: who is doing what, to which object, and for what purpose?

### 4.1. Prefer specific verbs

Generic verbs like `process`, `handle`, `manage`, `update`, and `do` often obscure meaning. Use them only when the context genuinely makes the target and goal unmistakable.

For example:
- `payment.process()` does not tell you whether it is validating, authorizing, or capturing funds.
- `payment.authorize()` states the payment authorization step explicitly.
- `payment.capture()` states the step of capturing previously authorized funds.
- `shipment.dispatch()` expresses dispatching or handing over goods for transport if that is the business's term.

### 4.2. Use consistent naming pairs for related transitions

```java
order.place();
order.confirm();
order.cancel(reason);
order.refund(refundAmount);
```

Keep only the behaviors that truly exist in the workflow. Do not add methods solely to create a symmetrical set of names.

### 4.3. Avoid booleans that obscure intent

A method accepting a boolean often makes call sites hard to read:

```java
order.changeAddress(address, true);
```

Readers cannot tell whether `true` means preferred address, billing address, or skip validation.

It can be replaced with separate methods:

```java
order.changeShippingAddress(address);
order.changeBillingAddress(address);
```

If the boolean is genuinely a domain choice, use a clearly named enum or Value Object:

```java
order.changeDeliveryPreference(
    DeliveryPreference.LEAVE_AT_RECEPTION
);
```

Not every boolean needs to be replaced. The question is whether callers can understand the call without looking up the parameter definition.

### 4.4. Avoid misleading overloads

Two methods with the same name but different parameters can be reasonable, but do not give them substantially different semantics:

```java
order.cancel();
order.cancel(true);
order.cancel("duplicate");
```

If different forms of cancellation have different rules, use method names or parameter types that express the meaning clearly:

```java
order.cancelByCustomer(reason);
order.cancelByOperations(reason, operatorId);
```

Split them like this only if the two actions genuinely differ in business rules. If only additional data differs, a single method with a named parameter type may suffice.

## 5. Use data types that express parameter meaning

An interface can have good method names and still be hard to understand if every parameter is a `String`, `int`, or `boolean`. Primitive obsession leads callers to pass values in the wrong order and strips away domain semantics.

### 5.1. The problem of multiple parameters of the same type

```java
order.changeAddress(
    "Nguyen Van A",
    "12 Nguyen Hue",
    "District 1",
    "Ho Chi Minh City",
    "700000"
);
```

If the parameter order is swapped, the compiler will still accept it because all of them are `String`. Callers also struggle to know which fields are required or what normalization rules apply.

### 5.2. Group related data into a Value Object

```java
public record ShippingAddress(
    RecipientName recipient,
    StreetAddress street,
    District district,
    City city,
    PostalCode postalCode
) {
    public ShippingAddress {
        Objects.requireNonNull(recipient);
        Objects.requireNonNull(street);
        Objects.requireNonNull(city);
        Objects.requireNonNull(postalCode);
    }
}
```

The call becomes clear:

```java
order.changeShippingAddress(newAddress);
```

`ShippingAddress` can validate formatting, normalize values, and protect address-related rules. The Aggregate receives a complete domain concept.

### 5.3. Use Value Objects for values with rules

| Primitive type | Meaningful domain type |
|---|---|
| String | OrderId, CustomerId, ProductCode |
| BigDecimal | Money, Percentage |
| int | Quantity, RetryLimit |
| String | EmailAddress, PostalCode |
| Instant | DeliveryWindow or BookingTime when semantics fit |

There is no need to create a Value Object for every variable. Create one only when the type carries semantics, validation rules, comparisons, or dedicated behavior useful to the model.

### 5.4. Use parameter types to make calls readable

Java does not have named arguments for method calls. A record or parameter class can clarify a group of options:

```java
public record RefundRequest(
    Money amount,
    RefundReason reason,
    RefundMethod method
) {}

payment.refund(new RefundRequest(
    amount,
    RefundReason.DUPLICATE_CHARGE,
    RefundMethod.ORIGINAL_PAYMENT_METHOD
));
```

With one or two simple parameters, do not create wrapper classes just to increase the number of types. Balance expressiveness against complexity.

## 6. Place behavior on the right object and Aggregate

Clear names cannot compensate for placing behavior in the wrong spot. An evolvable interface must reflect object responsibilities and Aggregate boundaries.

### 6.1. Behavior belonging to the Aggregate Root

If a rule must protect the consistent state of an `Order`, operations should go through the `Order` Root:

```java
order.addLine(productId, quantity, agreedPrice);
order.changeLineQuantity(lineId, newQuantity);
order.removeLine(lineId);
```

If `OrderLine` lives inside the `Order` Aggregate, callers should not load `OrderLine` separately and modify it through a separate repository. The `Order` Root controls adding, changing, or removing lines to preserve invariants such as valid quantities, order totals, and order status.

### 6.2. Behavior belonging to a child Entity

A child Entity can have its own behavior if that behavior does not break Aggregate invariants and is invoked only through appropriate access paths.

```java
public void changeLineQuantity(
        OrderLineId lineId,
        Quantity quantity) {
    ensureEditable();
    OrderLine line = findLine(lineId);
    line.changeQuantity(quantity);
    recalculateTotal();
}
```

Callers only need to know the action of changing a line's quantity within the `Order`. They do not need to find the line themselves, modify it, and then remember to call a recalculation method.

### 6.3. Use a Domain Service when behavior does not naturally belong to an Entity

Some rules involve multiple objects and do not clearly belong to a single Entity. For example, calculating the final price might depend on the product, quantity, customer tier, and promotional policy.

```java
public interface PricingPolicy {
    PriceQuote quote(
        Product product,
        Quantity quantity,
        CustomerTier customerTier
    );
}
```

The names `quote` and `PriceQuote` express the business objective. A Domain Service should not become a utility class holding every method that lacked an obvious home. Place it where there is a genuine domain rule and a clear responsibility.

### 6.4. Application Services orchestrate; they do not decide for the Aggregate

```java
public final class PlaceOrderUseCase {
    private final OrderRepository orders;

    public void handle(PlaceOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        order.place();
        orders.save(order);
    }
}
```

The use case name expresses the application's goal. It orchestrates loading and saving; the Aggregate decides whether placing the order is valid. Each layer's interface states its own responsibility clearly.

## 7. Design Repositories in the domain language

A Repository is another interface that must express its purpose accurately. Method names should state clearly which Aggregate is being retrieved or persisted and by what criteria.

### 7.1. Avoid overly generic repository APIs

```java
public interface OrderRepository {
    Object get(String key);
    void save(Object value);
    List<Object> search(Map<String, Object> filters);
}
```

This API does not express the Aggregate type, search criteria, or return type. Callers have to know hidden internal conventions and can easily pass invalid data.

### 7.2. Use meaningful types and names

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId orderId);
    Optional<Order> findByOrderNumber(OrderNumber orderNumber);
    void save(Order order);
}
```

The contract communicates that the repository manages `Order` and supports two meaningful lookups. The underlying storage mechanism can change without the Application layer needing to know.

### 7.3. Do not put domain behavior into a Repository

```java
// Inappropriate for a repository contract
orders.placeOrder(orderId);
orders.cancelOrder(orderId);
orders.applyDiscount(orderId, discount);
```

A Repository should supply Aggregates, not execute business behavior in place of the Aggregate. Instead, load the Aggregate and invoke the corresponding behavior:

```java
Order order = orders.findById(orderId)
    .orElseThrow(OrderNotFoundException::new);

order.applyDiscount(discount);
orders.save(order);
```

This keeps invariants inside the Aggregate and ensures behavior names are used consistently across all callers.

### 7.4. Read queries can have a dedicated interface

If searches, statistics, or list screens are needed, a Query Service can use query names in the domain language:

```java
public interface OrderQueries {
    Page<OrderSummary> findOrdersForCustomer(
        CustomerId customerId,
        OrderSearchCriteria criteria,
        Pageable page
    );
}
```

There is no need to force every query into the Aggregate's Repository. The read model can have a different structure from the write model and be queried through a separate abstraction.

## 8. Command and Query interfaces must also reveal intention

CQRS distinguishes requests to change state from requests to read data. Their names and types should reflect these two goals clearly.

### 8.1. Commands express the intent to change

```java
public record CancelOrderCommand(
    OrderId orderId,
    CancellationReason reason
) {}
```

A Command's name represents a specific request. It should not be a generic bag of fields like `UpdateOrderCommand` capable of mutating any arbitrary attribute.

### 8.2. Queries express the information sought

```java
public record FindCustomerOrdersQuery(
    CustomerId customerId,
    OrderStatus status,
    DateRange createdDuring
) {}
```

A Query's name states clearly what data is being retrieved and by what criteria. Queries should not mutate business state. If an operation both reads and mutates, separate the goals or make the semantics explicit.

### 8.3. Avoid one method that does too many things

```java
orderService.process(orderId, "CANCEL", true);
```

Callers cannot tell what the string `"CANCEL"` and the boolean mean. The method also tends to grow into a dispatcher for every action, making the API hard to understand.

Replace it with a use case that has a clear goal:

```java
cancelOrder.handle(
    new CancelOrderCommand(orderId, reason)
);
```

If multiple actions share a technical workflow, that logic can be reused internally. The public interface should still reflect the goal the caller wants to achieve.

## 9. Represent outcomes and errors in the domain language

An interface consists not only of operation names; return types and errors must also help callers understand what happened.

### 9.1. Avoid returning a boolean for outcomes with multiple meanings

```java
boolean result = order.place();
```

If `false` could mean already placed, insufficient stock, order locked, or ineligible, the caller has to guess the cause.

You can use specific domain exceptions for violations or a clearly categorized result type:

```java
public sealed interface PlaceOrderResult {
    record Placed(OrderId orderId) implements PlaceOrderResult {}
    record AlreadyPlaced(OrderId orderId) implements PlaceOrderResult {}
    record Rejected(PlacementRejectionReason reason)
        implements PlaceOrderResult {}
}
```

Choosing an exception or a result type depends on semantics. Exceptions suit exceptional situations or rejections following project conventions; result types suit cases where multiple outcomes are normal business branches the caller must handle.

### 9.2. Exception names should state the violated business condition

Generic errors like `IllegalStateException` or `RuntimeException` do not tell the caller which rule was violated.

For example:
- `OrderCannotBeCancelledException`.
- `InsufficientAvailableQuantityException`.
- `PaymentAlreadyCapturedException`.
- `ShippingAddressNotServiceableException`.

There is no need to create an exception class for every error message. Create a distinct type when callers or handlers need to distinguish that error category.

### 9.3. Do not let technical errors become domain language

`SQLException`, `OptimisticLockingFailureException`, or timeouts are infrastructure errors. Adapters or application boundaries can translate them into errors appropriate for the use case, but should not arbitrarily rename them into misleading domain errors.

For example, a database timeout does not mean the `Order` is invalid. Preserving the distinction allows the system to respond and retry appropriately.

## 10. How do intention-revealing interfaces help the model evolve?

When business rules change, intention-revealing interfaces help pinpoint where changes must be made and which callers are affected.

### 10.1. Changing rules inside a behavior

Suppose previously an `Order` could be cancelled up until handover to the carrier. Later, the business decides to allow cancellation only before packing.

If status was assigned directly everywhere, the team has to find all callers and update the logic. If all callers invoke `order.cancel(reason)`, the rule can be updated in one place inside the Aggregate.

### 10.2. Adding a business step without leaking details

Later, after placing an order, the system may need to check a credit limit or record an event. Callers still call `place()`. The Aggregate or Application Service coordinates the new behavior according to its responsibility; the public API does not need extra technical operations that callers should not control directly.

However, do not hide a long-running asynchronous process inside a synchronous method if doing so violates caller expectations. When the outcome is merely that a request has been accepted, the name and return type should express that state clearly.

### 10.3. Separate public interfaces from implementations

Java interfaces allow swapping implementations while keeping the contract intact:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

A JPA implementation can be replaced with JDBC or another adapter. The Application layer depends on the language and domain types of the contract, not on storage details.

An abstraction is useful only when it expresses a real need. Do not create an interface for every class if there is no substitution boundary, testing need, or module boundary to protect.

### 10.4. Renaming is also a contract change

Public method names can be used by many modules. Renaming an internal API can break callers at compile time; renaming an endpoint or message contract can impact independent clients.

Before making a change, identify:
- Who is using the interface?
- Is it an internal API or a public contract?
- Can the old method be kept and marked deprecated for a transition period?
- Is an adapter needed to translate the old name or semantics to the new one?
- Which tests verify behavior before and after the change?

Do not keep old aliases forever if they make the model confusing, but deprecate and remove them on a schedule suited to the consumer scope.

## 11. From domain interfaces to external APIs

An Aggregate's interface and an HTTP API are related, but they do not have to be identical.

### 11.1. Domain APIs speak the internal language of the Bounded Context

```java
order.changeShippingAddress(address);
order.place();
order.cancel(reason);
```

This is an API for internal code inside the Ordering context. It uses Value Objects and domain concepts.

### 11.2. HTTP APIs speak the language of the client contract

Clients may call:

```http
POST /api/orders/ORD-2048/place
```

or send a request containing the required data. The controller converts protocol data into a Command and invokes the use case. Do not serialize the Aggregate directly just to reuse a class.

### 11.3. Integration APIs require stable contracts

When the Ordering context notifies Shipping, it may publish an Integration Event:

```java
public record OrderReadyForFulfillment(
    UUID eventId,
    String orderNumber,
    List<FulfillmentLine> lines,
    ShippingAddressData destination,
    Instant occurredAt,
    int schemaVersion
) {}
```

The integration contract uses published data types and semantics. Shipping translates it into its own internal model. It does not need to reference Ordering's `Order` class or internal Value Objects.

The three interfaces may use related terminology, yet they serve three different boundaries. Maintaining those boundaries lets the domain evolve without forcing every client or context to change simultaneously.

## 12. Testing intention-revealing interfaces

A good interface should be tested for behavior and usability, not just for method existence.

### 12.1. Unit tests focused on business behavior

```java
@Test
void cannotCancelAnOrderAfterShipment() {
    Order order = TestOrders.shipped();

    assertThrows(
        OrderCannotBeCancelledException.class,
        () -> order.cancel(CancellationReason.customerRequest())
    );
}
```

The test expresses the rule in domain terms: a shipped order cannot be cancelled. It does not need to know whether `Order` stores status in an enum or another structure.

### 12.2. Verify callers do not manipulate fields directly

Application tests should invoke use cases and observe outcomes via behavior or read models. If callers must invoke a sequence of setters in order to accomplish a goal, that is a sign the Aggregate's interface may not be expressive enough.

### 12.3. Test Repository and Service contracts

Contract tests can ensure that different Repository implementations share the same semantics. For public services or APIs, compatibility tests help catch changes to return types, field names, or outcome meanings.

### 12.4. Read code like a business sentence

```java
Order order = orders.findById(command.orderId())
    .orElseThrow(OrderNotFoundException::new);

order.changeShippingAddress(command.address());
order.place();
orders.save(order);
```

If readers understand the sequence and intent, the interface is communicating well. If they have to open multiple classes to figure out what `process()` or `update()` actually does, revisit the names and responsibilities.

## 13. Signs that an interface is hiding intent

Re-examine the design when you encounter the following signs:

- Numerous public setter methods on an Aggregate Root.
- Generic method names like `process`, `execute`, or `update` without context.
- A method accepting multiple booleans or command-code strings.
- Callers having to invoke multiple methods in a specific order, yet that order is not enforced.
- Callers checking state manually before calling behavior, with multiple callers duplicating the same condition.
- Repositories with methods like `approveOrder` or `cancelOrder`.
- All queries and commands routed through a single generic service.
- Return types consisting solely of `boolean` even though the business has multiple outcomes.
- Code names that do not match the terms domain experts use.
- Changing one rule requiring updates across many callers.

A single sign alone is not enough to conclude the design is wrong. Inspect the context and see whether the interface makes it easy for callers to misuse it.

## 14. Process for designing or refining an interface

Use the following steps when creating a new Aggregate, Domain Service, or Application Service.

1. **Describe the goal in domain language.** Write one sentence about the action or information the caller needs.
2. **Identify the responsible subject.** Choose the appropriate Aggregate Root, Entity, Value Object, Domain Service, Repository, or Application Service.
3. **Establish shared terminology.** Confirm verbs, nouns, states, and outcomes with domain experts.
4. **Design methods around intent.** Use specific names and avoid exposing field assignments.
5. **Choose meaningful parameter types.** Use Value Objects or parameter objects when they prevent mix-ups and group related rules.
6. **Define outcomes and errors.** Clarify success, business rejections, missing data, and infrastructure errors.
7. **Keep invariants at the right boundary.** The Aggregate Root controls changes within the Aggregate; the Application Service orchestrates the use case.
8. **Review from the caller's perspective.** Read call sites as an API consumer; check whether the goal is clear without opening the implementation.
9. **Assess evolvability.** Determine the impact if rules, data types, or contracts change.
10. **Write behavior-focused tests.** Verify business rules and important contracts, not merely that setters assigned fields.

## 15. Common mistakes

**Naming after technical operations.** Names like `setStatus`, `persist`, or `process` do not state the business objective. Use specific verbs fitting the component's role.

**Renaming a setter without putting rules into the Aggregate.** A `place()` method that only assigns a status can still permit invalid states. Behavior must enforce invariants and manage related changes.

**Pushing all behavior into a Domain Service.** Generic services turn Aggregates into passive data bags. Place behavior on the responsible object; reserve Domain Services for rules that do not naturally belong to a single Entity.

**Creating Value Objects for every primitive.** Too many meaningless wrappers make the API heavy. Create a distinct type only when it represents a useful concept or rule.

**Using booleans or command-code strings to select behavior.** Callers have to remember the meaning of magic values. Use dedicated methods or named enums when the business has distinct options.

**Letting callers coordinate setter order themselves.** Rules become scattered and easy to miss. Bundle sequences of related changes into a cohesive domain behavior.

**Using one name for different actions.** For example, authorizing and capturing a payment are not the same thing. Keep terminology aligned with distinct workflow steps.

**Making interfaces overly abstract.** A generic interface for every operation can obscure types and meaning. Abstractions should arise from genuine substitution needs or module boundaries.

**Changing public APIs without considering callers.** Names and types are part of the contract. Plan compatibility or migration before removing an old API.

**Leaking HTTP or persistence details into domain interfaces.** Aggregates should not accept `HttpServletRequest`, JPA `EntityManager`, or a partner's DTO. Adapters translate at the boundary.

## 16. Interface review checklist

**Language and intent**
- Do method names use agreed-upon business terminology?
- Can readers understand the goal of a call without opening the implementation?
- Do names distinguish similar actions from one another?
- Are there vague generic words or cryptic string codes?

**Responsibilities**
- Does behavior reside on the right Aggregate or Domain Service?
- Does the Repository focus solely on loading and saving?
- Does the Application Service orchestrate rather than mutating domain state directly?
- Are callers forced to enforce invariants themselves?

**Parameters and outcomes**
- Do parameters have types and names that convey meaning?
- Are there multiple primitives of the same type that are easy to pass in the wrong order?
- Do booleans make calls hard to read?
- Do return types represent all business outcomes that need handling?
- Do errors distinguish domain rules from infrastructure failures?

**Evolvability**
- Can rule changes be updated centrally?
- Can implementations be swapped while preserving the contract?
- Have affected callers been identified when changing an API?
- Do tests protect important behaviors and contracts?
- Have meaningless abstractions or Value Objects been avoided?

## 17. Conclusion

Intention-revealing interfaces make a domain model easy to read, use correctly, and evolve. Method names, parameter types, outcomes, and errors should reflect the agreed-upon business language. Aggregates expose behaviors such as placing, cancelling, or changing an address; Repositories express loading and saving needs; Domain Services capture rules that do not belong naturally to a single Entity; Application Services orchestrate use cases.

A good interface does not expose raw field-assignment steps for callers to assemble into behavior. It provides meaningful operations, protects invariants at the right boundaries, and keeps implementation details encapsulated. When business rules change, the development team can focus edits on the responsible component rather than searching and updating every caller mutating state directly.

Start from how the business talks about the work, identify the responsible object, and design the API so calls read like a domain sentence. That is a practical foundation for building software that can evolve without losing the meaning of its model.

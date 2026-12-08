# Designing an Order Aggregate with Value Objects and Invariants

A DDD practice exercise needs to move from business understanding to an executable model: identifying the Bounded Context, aligning on language, choosing Aggregate boundaries, creating Value Objects, expressing invariants through behavior, and verifying with tests. This article builds an Order Aggregate for an online sales system.

The goal is not to create an Order class with many fields. The goal is to clearly define what the order is responsible for protecting, which values must be valid upon creation, which behaviors are permitted in each state, and which decisions belong to other contexts.

Examples throughout use Java records and classes for illustration. Imports and some infrastructure types are omitted to focus on the domain model. Specific class names and policies should be adapted to match the language and rules of a real business.

## 1. Business Context and Problem Scope

Suppose a business sells products online. Customers create an order, select products and quantities, provide a shipping address, and then confirm the order.

An order needs to record:

- The customer placing the order.
- Product lines and quantities.
- Price of each product at the time of placement.
- Delivery address at the time of placement.
- Delivery fee.
- Total amount.
- Status and confirmation timestamp.

The system may have other contexts:

- Product Catalog manages the catalog, names, and current offer prices.
- Customer Management manages profiles and current contact information.
- Inventory manages stock and reservations.
- Payment manages authorization, capture, and refunds.
- Shipping manages delivery and tracking.

Order should not absorb all of those models. Order needs to know the facts required to represent the placed transaction and protect the order's own rules.

### Practice Scope

This article focuses on creating and confirming an order. Stock reservation, payment, and shipping processes are treated as capabilities of other contexts. If business policy requires those steps to finish before an order is confirmed, they will be coordinated by a workflow or Process Manager.

## 2. Defining Bounded Context and Ownership

Before designing classes, determine which context owns Order and what decisions that context has authority over.

In this example, Order Management owns:

- Order identity and lifecycle.
- Order line items.
- Prices and product information captured at placement time.
- Shipping address snapshot.
- Delivery fee applied to the order.
- Total amount computed from order components.
- Rules governing which orders may be confirmed.

Order Management does not own:

- Current product prices in the catalog.
- Current customer profile.
- Actual warehouse stock.
- Payment provider transaction status.
- Carrier shipping status.

| Context | Data / Decisions Owned | How Order Uses It |
|---|---|---|
| Product Catalog | Product identity, descriptions, and current offers | Receives product snapshot or quote |
| Customer Management | Profile and current contact details | Receives `CustomerId` and selected address |
| Order Management | Order, lines, price snapshot, address snapshot, lifecycle | Owns the Order Aggregate |
| Inventory | On-hand, reserved, and reservation lifecycle | Sends command requesting reservation |
| Payment | Authorization, capture, refund | Sends payment commands and receives outcomes |
| Shipping | Shipment, carrier, and tracking | Receives event that order is ready for fulfillment |

A word like Customer or Product can have different models across contexts. Order only needs `CustomerId` and the snapshots needed for the transaction, without holding the entire Customer Aggregate.

### Reference and Snapshot

Order keeps `CustomerId` to trace the customer. However, the shipping address must be stored as a snapshot. If the customer changes their address after placing an order, a confirmed order must still preserve the address at placement time.

Similarly, `OrderLine` keeps `ProductId` to trace the product alongside a snapshot of the name, SKU, and unit price used. Do not query current names and prices every time a historical order is displayed, as they may have changed.

## 3. Building the Ubiquitous Language

Before picking data types, agree on terms with domain experts.

| Term | Meaning in This Practice |
|---|---|
| Order | An order created by a customer |
| Order Line | A product line in an order |
| Product Snapshot | Product details and unit price captured when added to the order |
| Quantity | Quantity of product in a line |
| Unit Price | Unit price at the time the product is added to the order |
| Subtotal | Sum of line item totals |
| Delivery Fee | Shipping fee for the order |
| Total | Subtotal plus Delivery Fee within this example's scope |
| Draft | Order currently being edited |
| Confirmed | Order that has been confirmed |
| Shipping Address Snapshot | Delivery address saved at placement time |

This language ensures code, APIs, events, and business discussions share the same meaning. If the business distinguishes “order received”, “order confirmed”, “order paid”, and “order ready to ship”, do not merge them into an ambiguous `PAID` or `COMPLETED` status.

## 4. Identifying Use Cases Before Designing the Aggregate

Behaviors to support within this article's scope:

1. Create an Order Draft for a Customer.
2. Add a product to the order.
3. Change the quantity of a line.
4. Remove a line.
5. Update the shipping address.
6. Update the delivery fee while the order is still Draft.
7. Confirm the order.
8. View order details and totals.

Each use case represents a business intent. Do not design a generic update endpoint allowing clients to send an entire object and overwrite state.

Commands can be:

    CreateOrderDraft
    AddOrderLine
    ChangeOrderLineQuantity
    RemoveOrderLine
    SetShippingAddress
    SetDeliveryFee
    ConfirmOrder

The Application Layer coordinates loading data and invoking the corresponding behavior on the Aggregate.

## 5. Choosing the Aggregate Root and Aggregate Boundary

In this article, `Order` is the Aggregate Root. `OrderLine` is a child entity inside the Aggregate.

    Order Aggregate
    +------------------------------------------------+
    | Order                                          |
    |  - OrderId                                     |
    |  - CustomerId                                  |
    |  - Currency                                    |
    |  - Status                                      |
    |  - ShippingAddressSnapshot                     |
    |  - DeliveryFee                                 |
    |                                                |
    |  OrderLine                                     |
    |   - OrderLineId                                |
    |   - ProductSnapshot                            |
    |   - Quantity                                   |
    |                                                |
    |  OrderLine                                     |
    |   - OrderLineId                                |
    |   - ProductSnapshot                            |
    |   - Quantity                                   |
    |                                                |
    |  Behaviors: add/change/remove/confirm          |
    +------------------------------------------------+

`OrderLine` must not be modified directly from outside. All changes go through `Order` so the Aggregate Root can check state and invariants.

### Why Is OrderLine a Child Entity?

In this example, each line has its own `OrderLineId` and can be targeted by commands to change quantity or remove the line. An order can also contain multiple lines for the same `ProductId` if the business allows splitting by batch or pricing condition. Therefore, `OrderLine` has identity within the scope of `Order`.

If the business does not need separate identity or lifecycle per line, `OrderLine` can be modeled as a Value Object. This is a decision driven by semantics, not a rule that every order line must be an Entity.

### Why Not Put Inventory and Payment Inside Order Aggregate?

They have their own lifecycles and invariants, can be updated independently, and may belong to different contexts. Putting them in the same Aggregate would create an overly large consistency boundary that is hard to scale and impossible to protect with a single local transaction in distributed deployments.

## 6. Listing Invariants Before Writing Code

Invariants are conditions that must hold true at the Aggregate's public boundaries. Write them in business language before implementing.

The Order Aggregate in this example has these invariants:

1. `OrderId` and `CustomerId` always exist.
2. Every `OrderLine` has a unique `OrderLineId` within the `Order`.
3. `Quantity` of each line is always greater than 0.
4. `Unit Price` and `Delivery Fee` are non-negative.
5. All monetary amounts in `Order` use the same `Currency`.
6. `Order` can only be edited when in `Draft` status.
7. `Order` can only be Confirmed when it has at least one line.
8. `Order` can only be Confirmed when it has a Shipping Address.
9. `Total` always equals the sum of line totals plus Delivery Fee.
10. When Confirmed succeeds, status transitions to `Confirmed` and `ConfirmedAt` is set.
11. A `Confirmed` Order cannot revert to `Draft` or be altered by Draft editing commands.

### Classifying by Protection Scope

| Rule | Scope | Where Protected |
|---|---|---|
| Positive Quantity | Value | `Quantity` Value Object |
| Money has Currency | Value | `Money` Value Object |
| Non-negative Price | Value | `Price` Value Object |
| Unique Line ID | Aggregate | `Order` Root |
| All money in same Currency | Aggregate | `Order` Root |
| Do not edit Confirmed order | Aggregate | `Order` behavior |
| Confirmed order must have lines | Aggregate | `Order.confirm()` |
| Unique OrderId in database | Persistence | Unique constraint |
| Do not overwrite newer Order version | Persistence/concurrency | Optimistic locking |
| Sufficient inventory | Inventory context | Inventory Aggregate |
| Payment authorized | Payment context | Payment Aggregate |

Classification helps avoid putting a rule in the wrong layer. `Order` cannot guarantee inventory availability itself if Inventory is the authoritative context.

## 7. Designing Identity Value Objects

Do not use `String` for every ID type. Dedicated types let the compiler and internal APIs distinguish `CustomerId`, `ProductId`, and `OrderId`.

~~~java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value, "value");
    }
}

public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value, "value");
    }
}

public record ProductId(UUID value) {
    public ProductId {
        Objects.requireNonNull(value, "value");
    }
}

public record OrderLineId(UUID value) {
    public OrderLineId {
        Objects.requireNonNull(value, "value");
    }
}
~~~

These records have value-based equality and hashCode. Two `OrderId` instances with the same UUID are equal even if created as separate instances.

Tests should verify:

- Cannot construct an ID with null.
- Same UUID yields equal IDs of the same type.
- `OrderId` and `CustomerId` are different types even if holding the same UUID.
- `HashSet`/`HashMap` handle identity values properly.

IDs should not carry complex parsing logic inside the Aggregate. Boundaries or factories can convert a UUID from a request into a Value Object.

## 8. Designing Quantity

`Quantity` represents product count in a line. For businesses selling whole units, `Quantity` must be a positive integer.

~~~java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new InvalidQuantity(value);
        }
    }
}
~~~

`Quantity` protects its intrinsic invariant right at creation. `OrderLine` does not need to repeat the positive-quantity check in every method.

If the domain sells by weight or volume, `Quantity` may need decimals and a `UnitOfMeasure`. Do not switch `int` to `BigDecimal` without modeling units of measure, precision, and rounding rules.

Tests:

~~~java
class QuantityTest {
    @Test
    void acceptsPositiveValue() {
        assertEquals(3, new Quantity(3).value());
    }

    @ParameterizedTest
    @ValueSource(ints = {-2, -1, 0})
    void rejectsNonPositiveValue(int value) {
        assertThrows(
                InvalidQuantity.class,
                () -> new Quantity(value)
        );
    }
}
~~~

## 9. Designing Money and Price

`Money` represents a monetary amount paired with a `Currency`. `Price` represents a monetary amount used as a selling price and cannot be negative.

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        amount = amount.stripTrailingZeros();
    }

    public static Money zero(Currency currency) {
        return new Money(BigDecimal.ZERO, currency);
    }

    public Money plus(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money times(Quantity quantity) {
        return new Money(
                amount.multiply(BigDecimal.valueOf(quantity.value())),
                currency
        );
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IncompatibleCurrency(currency, other.currency);
        }
    }
}
~~~

`Price` restricts how `Money` is used in a selling-price context:

~~~java
public record Price(Money money) {
    public Price {
        Objects.requireNonNull(money, "money");

        if (money.amount().signum() < 0) {
            throw new InvalidPrice(money.amount());
        }
    }

    public Currency currency() {
        return money.currency();
    }
}
~~~

In this example `Money` allows negative amounts for use in other calculations or domains; `Price` disallows negative selling prices. If Order Management only uses non-negative charges, specialized Value Objects can restrict this further.

### Precision and Rounding Rules

The example above normalizes trailing scale via `stripTrailingZeros` but has not yet applied currency-specific scale rules. In a real system, a `CurrencyPolicy` or `MoneyFactory` is needed to specify:

- Allowed number of decimal places.
- At which step rounding occurs.
- Rounding mode.
- Precision of intermediate calculations.
- How currencies without standard minor units are handled.

Do not arbitrarily round in every addition or multiplication. Apply rounding at agreed business boundaries, such as tax calculation or document issuance.

### Testing Money

- Adding two `Money` values of the same currency.
- Rejecting addition across different currencies.
- Multiplying `Money` by `Quantity`.
- Two `Money` values with equal numeric amount and currency satisfy equality per normalization.
- `Money` values with different currencies are not equal.
- `Price` rejects negative amounts.
- Zero preserves its currency.

## 10. Designing Product Snapshot

Order needs to know which product was ordered and which price was used. This information is a snapshot at line creation time, not a full copy of the Product Aggregate.

~~~java
public record ProductSnapshot(
        ProductId productId,
        String sku,
        String name,
        Price unitPrice
) {
    public ProductSnapshot {
        Objects.requireNonNull(productId);
        Objects.requireNonNull(unitPrice);

        sku = requireText(sku, "sku");
        name = requireText(name, "name");
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value.trim();
    }
}
~~~

Snapshots ensure historical orders retain the name and price from placement time even if the Catalog renames or reprices the product later.

Order should not call Product Catalog inside its constructor or Aggregate methods. The Application Layer fetches the offer from Catalog and passes `ProductSnapshot` into Order behaviors.

If prices expire, the snapshot can store `QuoteId` and `ValidUntil`. Application must verify the quote is still valid before confirming per policy. Never let the Aggregate make HTTP calls to check quotes.

## 11. Designing Shipping Address Snapshot

The shipping address is historical order data. Do not store only `CustomerId` and fetch the customer's current address every time the order is read.

~~~java
public record AddressSnapshot(
        String recipient,
        String line1,
        String ward,
        String city,
        String postalCode,
        String countryCode
) {
    public AddressSnapshot {
        recipient = required(recipient, "recipient");
        line1 = required(line1, "line1");
        ward = required(ward, "ward");
        city = required(city, "city");
        postalCode = required(postalCode, "postalCode");
        countryCode = required(countryCode, "countryCode")
                .toUpperCase(Locale.ROOT);
    }

    private static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new InvalidAddressField(field);
        }
        return value.trim();
    }
}
~~~

This is a minimal model for the example. A real domain might require `ProvinceCode`, `DistrictCode`, delivery instructions, or country-specific address rules.

Tests should verify:

- Required fields are not null or blank.
- Normalization is applied according to policy.
- Equality is based on meaningful components.
- `AddressSnapshot` does not change when the Customer profile changes.
- No mutable collections or objects are exposed externally.

## 12. Designing OrderLine

`OrderLine` is a child entity of `Order`. It has its own identity within the order and holds `ProductSnapshot` and `Quantity`.

~~~java
public final class OrderLine {
    private final OrderLineId id;
    private final ProductSnapshot product;
    private Quantity quantity;

    OrderLine(
            OrderLineId id,
            ProductSnapshot product,
            Quantity quantity
    ) {
        this.id = Objects.requireNonNull(id);
        this.product = Objects.requireNonNull(product);
        this.quantity = Objects.requireNonNull(quantity);
    }

    boolean idEquals(OrderLineId candidate) {
        return id.equals(candidate);
    }

    void changeQuantity(Quantity newQuantity) {
        this.quantity = Objects.requireNonNull(newQuantity);
    }

    Money lineTotal() {
        return product.unitPrice().money().times(quantity);
    }

    OrderLineView view() {
        return new OrderLineView(
                id,
                product,
                quantity,
                lineTotal()
        );
    }
}
~~~

Constructors and mutating methods are package-private in the example so external callers cannot arbitrarily create or modify child entities. In a real implementation, `OrderLine` can be a private nested class inside `Order` to restrict access even more tightly.

`OrderLine` does not emit events itself or have its own repository. Its lifecycle stays inside the Order Aggregate.

### When Should OrderLine Be a Value Object?

If an order line has no separate identity, is not referenced independently, and any change replaces the entire line value, an immutable record can be used. Then `Order` replaces the old line with a new `OrderLine` Value Object. Choose based on domain needs.

## 13. Designing the Order Aggregate Root

`Order` is where invariants across lines, currency, address, delivery fee, and lifecycle are protected.

~~~java
public enum OrderStatus {
    DRAFT,
    CONFIRMED
}
~~~

Partial implementation of `Order`:

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final Currency currency;
    private final List<OrderLine> lines = new ArrayList<>();

    private AddressSnapshot shippingAddress;
    private Price deliveryFee;
    private OrderStatus status = OrderStatus.DRAFT;
    private Instant confirmedAt;
    private final List<DomainEvent> domainEvents = new ArrayList<>();

    private Order(
            OrderId id,
            CustomerId customerId,
            Currency currency
    ) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.currency = Objects.requireNonNull(currency);
        this.deliveryFee = new Price(Money.zero(currency));
    }

    public static Order draft(
            OrderId id,
            CustomerId customerId,
            Currency currency
    ) {
        return new Order(id, customerId, currency);
    }

    public void addLine(
            OrderLineId lineId,
            ProductSnapshot product,
            Quantity quantity
    ) {
        ensureDraft();
        Objects.requireNonNull(lineId);
        Objects.requireNonNull(product);
        Objects.requireNonNull(quantity);
        requireCurrency(product.unitPrice().currency());

        boolean duplicateId = lines.stream()
                .anyMatch(line -> line.idEquals(lineId));

        if (duplicateId) {
            throw new DuplicateOrderLineId(lineId);
        }

        lines.add(new OrderLine(lineId, product, quantity));
    }

    public void changeLineQuantity(
            OrderLineId lineId,
            Quantity quantity
    ) {
        ensureDraft();
        Objects.requireNonNull(quantity);
        findLine(lineId).changeQuantity(quantity);
    }

    public void removeLine(OrderLineId lineId) {
        ensureDraft();

        boolean removed = lines.removeIf(line -> line.idEquals(lineId));
        if (!removed) {
            throw new OrderLineNotFound(lineId);
        }
    }

    public void setShippingAddress(AddressSnapshot address) {
        ensureDraft();
        this.shippingAddress = Objects.requireNonNull(address);
    }

    public void setDeliveryFee(Price fee) {
        ensureDraft();
        Objects.requireNonNull(fee);
        requireCurrency(fee.currency());
        this.deliveryFee = fee;
    }

    public Money subtotal() {
        return lines.stream()
                .map(OrderLine::lineTotal)
                .reduce(Money.zero(currency), Money::plus);
    }

    public Money total() {
        return subtotal().plus(deliveryFee.money());
    }

    public void confirm(Instant now) {
        ensureDraft();

        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBeConfirmed();
        }

        if (shippingAddress == null) {
            throw new ShippingAddressRequired();
        }

        confirmedAt = Objects.requireNonNull(now);
        status = OrderStatus.CONFIRMED;

        domainEvents.add(
                new OrderConfirmed(id, confirmedAt, total())
        );
    }

    public List<OrderLineView> lines() {
        return lines.stream()
                .map(OrderLine::view)
                .toList();
    }

    public OrderStatus status() {
        return status;
    }

    public Optional<Instant> confirmedAt() {
        return Optional.ofNullable(confirmedAt);
    }

    public List<DomainEvent> domainEvents() {
        return List.copyOf(domainEvents);
    }

    void clearDomainEvents() {
        domainEvents.clear();
    }

    private OrderLine findLine(OrderLineId lineId) {
        return lines.stream()
                .filter(line -> line.idEquals(lineId))
                .findFirst()
                .orElseThrow(() -> new OrderLineNotFound(lineId));
    }

    private void requireCurrency(Currency candidate) {
        if (!currency.equals(candidate)) {
            throw new IncompatibleCurrency(currency, candidate);
        }
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderNotEditable(status);
        }
    }
}
~~~

This snippet is a sketch of domain behavior. Within the same class, you need a suitable identity accessor and `idEquals` method on `OrderLine`, or implement direct comparison of `line.id()` with `lineId`. `OrderLine` can be made a `private static` nested class so no public accessors are required.

The key point is that callers only invoke behaviors on `Order`. There are no public setters for `status`, `total`, or the `lines` collection.

### Why Is Total Not Stored as a Mutable Field?

`Total` is derived from the lines and delivery fee. If subtotal, line totals, and total are stored separately and updated field-by-field, inconsistent states can arise if a code path forgets to update one value.

For an Aggregate of appropriate size, computing `total` from current state eliminates an unnecessary synchronization invariant. If a snapshot total must be stored for optimization or documents, clearly define when it is finalized and how it is protected.

## 14. Reviewing and Refining the Aggregate Root

Before using the code as a foundation, review technical details so the API matches intent:

- `OrderLine` must provide read-only identity or be a private nested class so `Order` can compare line IDs.
- Returned lists must be immutable views; never return `List<OrderLine>` directly.
- `ProductSnapshot`, `Quantity`, `Price`, and `AddressSnapshot` are all immutable.
- Prevent callers from mutating `OrderLine` outside the Aggregate Root.
- Every state-changing method calls `ensureDraft()`.
- Currency is checked before adding a line or changing Delivery Fee.
- Domain events are recorded only after a behavior succeeds.
- Do not emit events from constructors or migration reconstitution operations.

A refined version can use a private nested class:

~~~java
private static final class OrderLine {
    private final OrderLineId id;
    private final ProductSnapshot product;
    private Quantity quantity;

    private OrderLine(
            OrderLineId id,
            ProductSnapshot product,
            Quantity quantity
    ) {
        this.id = id;
        this.product = product;
        this.quantity = quantity;
    }

    private boolean idEquals(OrderLineId candidate) {
        return id.equals(candidate);
    }

    private void changeQuantity(Quantity value) {
        quantity = value;
    }

    private Money lineTotal() {
        return product.unitPrice().money().times(quantity);
    }

    private OrderLineView view() {
        return new OrderLineView(id, product, quantity, lineTotal());
    }
}
~~~

`Order` can call `idEquals`, `changeQuantity`, `lineTotal`, and `view` because `Order` owns the nested class. Callers cannot access the `OrderLine` implementation.

## 15. Creating Read-Only Views for the Aggregate

Never return mutable child entities outside. A read-only view can be a record:

~~~java
public record OrderLineView(
        OrderLineId id,
        ProductSnapshot product,
        Quantity quantity,
        Money lineTotal
) {
}
~~~

The `lines()` method creates a new list using `stream.toList()`. `ProductSnapshot`, `Quantity`, and `Money` are all immutable, so callers cannot mutate internal state through the view.

API DTOs can be built from `OrderLineView`. You do not need to expose domain records directly in HTTP responses; the Application/Presentation layer can map to an `OrderResponse`.

## 16. Defining State Transitions

Within this article's scope, `Order` has two states:

    DRAFT
      |
      | confirm
      v
    CONFIRMED

Editing behaviors are only allowed in `Draft`:

| Behavior | Draft | Confirmed |
|---|---|---|
| Add line | Allowed | Rejected |
| Change quantity | Allowed | Rejected |
| Remove line | Allowed | Rejected |
| Set address | Allowed | Rejected |
| Set delivery fee | Allowed | Rejected |
| Confirm | Allowed if conditions met | Rejected |

There is no status setter allowing callers to jump directly from `Draft` to `Confirmed`. Only the `confirm()` method is allowed to perform the transition and check preconditions.

If the domain supports order cancellation, separate states and policies must be added. For instance, an order that is confirmed but not yet fulfilled may be cancelled; a delivered order cannot be treated like a Draft. Do not add `CANCELLED` without defining its conditions and side effects.

## 17. Checking Invariants When Adding, Editing, and Removing Lines

Line-modifying methods must maintain invariants immediately upon completion.

### Add line

Preconditions:

- Order is in Draft.
- Line ID does not yet exist.
- `ProductSnapshot` is valid.
- Unit Price uses the same currency.
- Quantity is valid.

Postconditions:

- Exactly one line is added.
- Subtotal increases by the new line total.
- Existing lines remain unchanged.

### Change quantity

Preconditions:

- Order is in Draft.
- Line ID exists.
- New quantity is positive.

Postconditions:

- Quantity of the target line is updated.
- Line total and Order total are recalculated from state.
- Other lines remain unchanged.

### Remove line

Preconditions:

- Order is in Draft.
- Line ID exists.

Postconditions:

- Only the selected line is removed.
- Total decreases by the removed line total.
- Order may become empty, though it cannot be Confirmed while empty.

Allowing an empty Draft lets users create an order first and then add products. If the business disallows empty Drafts, a different precondition can be enforced at the order-creation use case.

## 18. Confirming the Order

Confirm is a business-meaningful behavior, not just a status update.

Preconditions:

- Order is in Draft.
- At least one `OrderLine` exists.
- Shipping Address Snapshot exists.
- Currency and monetary invariants remain valid.
- Finalized facts are verified per Order context policy.

Postconditions:

- Status is Confirmed.
- `ConfirmedAt` is recorded.
- Order can no longer be modified via Draft commands.
- `OrderConfirmed` domain event is recorded.

The behavior must not send emails, call the Payment Provider, or deduct stock itself. Those side effects belong to application workflows or consumers after transaction commit.

### Failure Contract

If the Order is empty or missing an address, confirm is rejected and state stays Draft. Neither `ConfirmedAt` nor `OrderConfirmed` may be recorded.

Tests must verify both the error and that state remained unchanged.

## 19. Calculating Totals and Rounding Policy

In the example:

\[
LineTotal = UnitPrice \times Quantity
\]

\[
Subtotal = \sum LineTotal
\]

\[
Total = Subtotal + DeliveryFee
\]

All monetary amounts must share the same currency. Do not add 100 USD and 100 EUR just because both are `BigDecimal`.

If the business has taxes or discounts, extend the model per policy:

\[
Total = Subtotal - Discount + Tax + DeliveryFee
\]

However, determine:

- Is discount applied per line or across the whole order?
- Is tax calculated before or after discount?
- Is rounding done per line or on the order total?
- Is the delivery fee taxable?
- At what moment are currency and exchange rates locked?

Do not add arbitrary tax formulas into `Order`. A Pricing/Tax domain service or an owning context may hold the corresponding policy. `Order` stores the approved snapshot result.

## 20. Domain Events from the Aggregate

When confirm succeeds, `Order` records a fact:

~~~java
public interface DomainEvent {
    Instant occurredAt();
}

public record OrderConfirmed(
        OrderId orderId,
        Instant occurredAt,
        Money total
) implements DomainEvent {
}
~~~

Events express what has happened, not requests to act. `OrderConfirmed` can be used by consumers to start fulfillment, generate an invoice, or send notifications per policy.

An event should carry:

- Event identity.
- Aggregate identity.
- Occurrence timestamp.
- Version or sequence if needed.
- Correlation/causation ID at integration boundaries.
- Minimal payload sufficient for consumers.

Do not put the entire `Order` Aggregate into the event. Consumers should not depend on `Order`'s internal implementation.

### Domain Events and Integration Events

Domain Events can use internal Order Management types. When publishing to other contexts, the Application/Integration layer can translate them into integration events with stable schemas/versions.

This lets the domain model evolve without forcing every consumer to use the exact same Java classes.

## 21. Repository for the Aggregate Root

Repositories work with Aggregate Roots. Do not create a separate `OrderLineRepository` if `OrderLine` only has a lifecycle inside `Order`.

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    void save(Order order);
}
~~~

Repository contracts must be clear:

- Load a complete `Order` within the Aggregate boundary.
- Save the state of `Order`.
- Use optimistic locking if multiple requests can update the same `Order`.
- Never silently overwrite a newer version.
- Transaction commits belong to a Unit of Work or Application transaction boundary.

Do not let controllers call multiple DAOs to mutate `Order`, `OrderLine`, and total independently. That bypasses the Aggregate Root and scatters invariants.

## 22. Application Layer Orchestrating Use Cases

The Application Layer receives commands, loads the Aggregate, retrieves required data from other contexts via ports, invokes behavior, and saves results.

Example of adding a line item:

~~~java
public final class AddOrderLineHandler {
    private final OrderRepository orders;
    private final ProductCatalog products;
    private final OrderLineIdGenerator lineIds;

    public void handle(AddOrderLineCommand command) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(OrderNotFound::new);

        ProductSnapshot product = products.getOffer(
                command.productId()
        );

        order.addLine(
                lineIds.next(),
                product,
                command.quantity()
        );

        orders.save(order);
    }
}
~~~

`ProductCatalog` is an application port. An adapter can call the Catalog module in-process or call a service over HTTP. The Order Aggregate only receives `ProductSnapshot` and knows nothing about external protocols.

### Identifying Who Owns Data Retrieval

Application loads the Product Offer because the use case needs the product's price and name. The Aggregate checks currency and intrinsic rules. Catalog remains the owner of current prices and offer validity.

If quotes expire, the handler checks quote validity per contract. If verification must hold concurrently with confirmation, an appropriate quote/version or reservation mechanism is needed; checking once beforehand could go stale.

## 23. Transactions and Domain Event Outbox

A use case saves `Order` and writes the outbox event within the same local database transaction:

    Begin transaction
       |
       v
    Load Order
       |
       v
    Order.confirm()
       |
       v
    Save Order
       |
       v
    Insert OrderConfirmed into Outbox
       |
       v
    Commit transaction
       |
       v
    Outbox Publisher sends event

If the transaction rolls back, neither the `Order` change nor the outbox record is committed. The publisher reads the outbox after commit and dispatches events. Consumers must be idempotent since messages can be delivered multiple times.

Never publish events before database commit unless you are willing to let consumers see an `OrderConfirmed` whose `Order` data was never durably saved.

## 24. Rules Belonging to Inventory and Payment

An `Order` may require stock reservation and payment. However, those invariants do not belong to the Order Aggregate when Inventory and Payment are separate owners.

Inventory protects:

- On-hand is non-negative.
- Reserved does not exceed On-hand.
- A reservation is never released or consumed twice.

Payment protects:

- Capture does not exceed authorized amount.
- Refund does not exceed captured amount.
- Idempotency for external payment requests.

Order must not read Inventory or Payment tables to adjust balances itself. It sends commands to the owning contexts and handles the outcomes.

### When Confirmation Depends on Multiple Contexts

If policy requires reserving stock and authorizing payment before `Confirmed`, a Process Manager can be used:

    CheckoutRequested
          |
          v
    Reserve Inventory
          |
          +---- rejected ---> Order Rejected / Needs Attention
          |
          v
    Authorize Payment
          |
          +---- rejected ---> Release Reservation
          |
          v
    Confirm Order
          |
          v
    Checkout Completed

In this workflow, `Order` can have an intermediate state such as `PendingConfirmation`. Those states must be modeled per real semantics. Never pull `Reservation` and `Payment` into the Order Aggregate just to avoid eventual consistency.

## 25. Testing Value Objects

Value Object tests run fast and need no database.

### Quantity

~~~java
@Test
void quantityMustBePositive() {
    assertThrows(
            InvalidQuantity.class,
            () -> new Quantity(0)
    );
}
~~~

### Money

~~~java
@Test
void moneyAdditionRequiresSameCurrency() {
    Money usd = new Money(
            new BigDecimal("10.00"),
            Currency.getInstance("USD")
    );
    Money eur = new Money(
            new BigDecimal("5.00"),
            Currency.getInstance("EUR")
    );

    assertThrows(
            IncompatibleCurrency.class,
            () -> usd.plus(eur)
    );
}
~~~

### Address immutability

Because `AddressSnapshot` only holds immutable `String`s, callers cannot alter fields after creation. If collections or arrays are added later, use defensive copies and test aliasing on both input and output.

### Money equality

Because `Money` normalizes `BigDecimal` via `stripTrailingZeros`, `10.0 USD` and `10.00 USD` share an equivalent representation and pass equality checks. Values with different currencies are not equal.

## 26. Testing Aggregate Invariants

Aggregate tests must verify both successful and failing behaviors.

~~~java
class OrderTest {
    @Test
    void cannotConfirmEmptyOrder() {
        Order order = draftOrder();

        assertThrows(
                EmptyOrderCannotBeConfirmed.class,
                () -> order.confirm(Instant.parse("2026-01-01T10:00:00Z"))
        );

        assertEquals(OrderStatus.DRAFT, order.status());
        assertTrue(order.confirmedAt().isEmpty());
        assertTrue(order.domainEvents().isEmpty());
    }

    @Test
    void confirmRequiresShippingAddress() {
        Order order = draftOrder();
        order.addLine(
                lineId("L-1"),
                product("P-1", "Keyboard", "50.00", "USD"),
                new Quantity(1)
        );

        assertThrows(
                ShippingAddressRequired.class,
                () -> order.confirm(Instant.parse("2026-01-01T10:00:00Z"))
        );

        assertEquals(OrderStatus.DRAFT, order.status());
    }

    @Test
    void confirmedOrderCannotBeEdited() {
        Order order = completeDraftOrder();
        order.confirm(Instant.parse("2026-01-01T10:00:00Z"));

        assertThrows(
                OrderNotEditable.class,
                () -> order.addLine(
                        lineId("L-2"),
                        product("P-2", "Mouse", "20.00", "USD"),
                        new Quantity(1)
                )
        );
    }
}
~~~

Helpers `draftOrder()`, `lineId()`, `product()`, and `completeDraftOrder()` are test fixtures producing valid data, not production APIs.

### Checking Totals

For a line priced at 50.00 USD, quantity 2, and delivery fee 5.00 USD:

- Line total = 100.00 USD.
- Subtotal = 100.00 USD.
- Total = 105.00 USD.

Tests should verify that total is computed from current state. After changing quantity in Draft, total updates accurately. After Confirmed, changing quantity is rejected.

### Checking Currency Mismatch

Attempt to add a `ProductSnapshot` in EUR to an `Order` in USD. The action must be rejected while the line list and total remain unchanged.

## 27. Property-Based and State Transition Testing

Property-based tests can verify general invariants:

- For any positive `Quantity`, line total is non-negative when `Price` is non-negative.
- For any valid list of lines in the same currency, subtotal equals the sum of line totals.
- Total equals subtotal plus delivery fee.
- After Confirm, every Draft mutation is rejected.
- Quantity of every line is always positive.

State transition tests verify sequences of behaviors:

    Create Draft
       |
       +--> Add Line
       |
       +--> Set Address
       |
       +--> Confirm
                 |
                 +--> Add Line rejected
                 +--> Change Quantity rejected
                 +--> Set Address rejected

You can generate command sequences to look for paths that push the Aggregate into an invalid state. Properties must come from business invariants, not just duplicate implementation logic.

## 28. Testing Repositories and Concurrency

Repository contract tests should verify:

- Saving and loading returns an equivalent `Order`.
- A non-existent order returns `Optional.empty`.
- `OrderLine`s are saved along with the Aggregate Root.
- Optimistic version conflicts do not overwrite newer data.
- Rollbacks do not save a partial Aggregate.
- Events/outbox records are written in the same transaction if transactional outbox is used.

For example, two requests both read version 7. Request A updates quantity and commits version 8. Request B still attempts to save based on version 7. The persistence adapter must detect the conflict instead of overwriting version 8.

Aggregate behavior protects invariants within one operation; optimistic locking protects against concurrent updates across transactions.

## 29. API DTOs Are Not Domain Models

HTTP requests should be mapped to commands:

~~~java
public record AddOrderLineRequest(
        String productId,
        int quantity
) {
}
~~~

The application adapter validates structure, parses `ProductId`, creates `Quantity`, and dispatches the command. The domain model needs no knowledge of JSON, HTTP status codes, or framework annotations.

Responses can look like:

~~~java
public record OrderResponse(
        String orderId,
        String status,
        List<OrderLineResponse> lines,
        String currency,
        String total
) {
}
~~~

Map from `Order` views to DTOs in the Application/Presentation layer. Never return mutable entities or persistence entities directly.

## 30. Common Design Mistakes

### Aggregate as Just a Data Container

If `Order` has setters for every field and does not enforce behaviors, invariants scatter across controllers and services.

### Overly Large Aggregates

Putting Customer, Inventory, Payment, and Shipment inside `Order` expands transaction boundaries and coupling. Keep only what must stay consistent together.

### Using Primitives for Every Value

`String customerId`, `String productId`, `BigDecimal total`, and `int quantity` are easily mispassed or stripped of semantics. Value Objects clarify contracts.

### Storing Total and Updating It Manually in Multiple Places

If total is derived from lines and fees, storing an extra mutable field can create inconsistent states. Only materialize it when there is a clear reason and policy.

### Exposing Mutable Collections

Returning an internal list directly allows callers to add/remove lines while bypassing the Order Root.

### Aggregate Calling Other Services Directly

Network calls inside Order behavior couple the domain to infrastructure and pull latency/failures into the Aggregate.

### Publishing Events Before Commit

Consumers may process an event for a change that is later rolled back.

### Using One Status for Multiple Concepts

Confirmed, Paid, Fulfilled, and Delivered are distinct facts. Do not lump them into `Completed` if the business needs to tell them apart.

### Writing Tests That Only Check Implementation Details

Testing private fields or calling internal setters does not prove public behaviors uphold invariants. Test through commands and observable outcomes.

## 31. Process for Designing an Aggregate from Business Rules

When encountering a similar domain problem, follow this sequence:

1. **Discovery:** ask experts about order lifecycle, rules, and exceptions.
2. **Ubiquitous Language:** agree on Order, Line, Draft, Confirmed, Price Snapshot.
3. **Bounded Context:** identify which context owns Order and which contexts own referenced data.
4. **Use Cases:** list commands/queries to support.
5. **Aggregate Boundary:** pick root and child entities based on invariants to protect.
6. **Invariants:** write conditions that must hold before and after every behavior.
7. **Value Objects:** model IDs, Money, Price, Quantity, and Address Snapshot.
8. **Behaviors:** implement add, change, remove, and confirm.
9. **State Transitions:** identify source states, target states, and forbidden actions.
10. **Domain Events:** record facts after successful behaviors.
11. **Repository:** save and load Aggregate Roots.
12. **Application Layer:** coordinate catalog, transactions, and use cases.
13. **Testing:** test VOs, Aggregate, repository, concurrency, and workflows.
14. **Evolution:** review policy changes and event/API compatibility.

Do not start by creating an entity for every table. Start with the behaviors and invariants the business needs to protect.

## 32. Order Aggregate Design Checklist

Before finalizing the model, verify:

- Has the Bounded Context owning Order been identified?
- Are Customer and Product referenced or snapshotted according to purpose?
- Is whether OrderLine is an Entity or Value Object backed by a business reason?
- Does Order Root control all mutations of its children?
- Do `OrderId`, `CustomerId`, `ProductId`, and `OrderLineId` have distinct types?
- Does `Quantity` prevent invalid values?
- Does `Money` carry Currency and validate matching currencies in operations?
- Does `Price` prevent negative amounts?
- Have precision and rounding policies been defined?
- Is `AddressSnapshot` immutable and preserving history?
- Do all lines share the Order's currency?
- Are line IDs unique within the Aggregate?
- Is total calculated from consistent data sources?
- Does confirm validate lines and address?
- Is editing locked on a Confirmed Order?
- Do failures preserve prior state?
- Are Domain Events recorded only after successful behaviors?
- Are events published after commit?
- Does the Repository manage only the Aggregate Root?
- Does optimistic locking handle concurrent updates?
- Do Inventory and Payment retain separate ownership?
- Are API DTOs separated from the Domain Model?
- Do tests cover validation, equality, invariants, transitions, and concurrency?

## 33. Conclusion

Designing the Order Aggregate starts from Order Management's responsibilities and invariants, not from tables or frameworks. The Order Root controls order lines, currency, address snapshots, delivery fees, and lifecycle. Value Objects such as `OrderId`, `CustomerId`, `ProductId`, `Quantity`, `Money`, `Price`, and `AddressSnapshot` clarify data semantics and enforce validity upon creation.

The Aggregate preserves rules that must be consistent within a single transaction: cannot confirm an empty order, requires a shipping address, all amounts share one currency, and confirmed orders cannot be edited like Drafts. Totals are computed from authoritative components. `OrderLine` is mutated through Order Root; the Repository saves the Aggregate Root; the Application Layer coordinates data from other contexts; Domain Events announce facts after commit.

Inventory, Payment, Customer, and Product Catalog retain separate ownership. When a use case must coordinate multiple contexts, use commands, integration events, or a Process Manager with accurate semantics. This design yields a domain model that is easy to understand, testable, and cleanly bounded to evolve alongside the business.

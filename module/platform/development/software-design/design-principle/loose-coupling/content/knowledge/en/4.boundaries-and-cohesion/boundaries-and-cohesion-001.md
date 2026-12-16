# Grouping Responsibilities with Related Reasons to Change

## Objectives

A maintainable system requires sensible component boundaries. When a business rule changes, developers should be able to locate where that rule is owned and modify it within a predictable scope. If a class or module bundles multiple responsibilities merely because they appear together in the same processing flow, a small change can drag in many unrelated parts.

The principle of **grouping responsibilities with related reasons to change** helps determine the level of cohesion and component boundaries. Responsibilities should stay close together when they serve the same policy, protect the same invariant, or tend to change for the same need. Responsibilities that change due to different policies, owners, or actors should have separate boundaries, even though they may collaborate within the same workflow.

In loose coupling design, the goal is to reduce cascading impact when changing implementations while keeping collaboration contracts clear. This lesson explains how to group responsibilities by reason to change, how to recognize groupings that are too broad or too fragmented, and how to evaluate boundaries after designing them.

After this lesson, you will be able to:

- Distinguish internal cohesion from coupling between components.
- Identify which responsibilities share the same policy or source of change.
- Organize classes and modules around a meaningful group of responsibilities.
- Evaluate boundaries using change scenarios, ownership, and testing.

## 1. Cohesion Is Internal Relatedness Within a Component

**Cohesion** describes the degree to which elements inside a component work together to serve a single meaningful purpose. A component with good cohesion focuses on a group of related responsibilities; its data, rules, and operations together support that purpose.

**Coupling** describes the degree to which one component is bound to another. If a module needs to know many internal details of an adjacent module, changes on one side easily propagate to the other.

The two concepts are related but answer two different questions:

| Concept | Question to ask | Signs of good design |
|---|---|---|
| Cohesion | Do the responsibilities in this component belong to the same purpose and reason to change? | Related rules and data are placed close together, easy to understand, and have clear ownership |
| Coupling | How much does this component need to know about collaborating components? | Clear contracts, scoped dependencies, and minimal exposure of implementation details |

A module can have strong internal cohesion yet still be tightly coupled to another module if it uses that module's internal state or private data types. Conversely, modules can communicate through small interfaces, yet each module can still have low cohesion if it bundles unrelated responsibilities internally.

Good design generally seeks to increase meaningful cohesion inside each boundary and control coupling between boundaries. You should not evaluate these two properties merely by counting classes, interfaces, or method calls.

## 2. What Does "One Reason to Change" Mean?

The Single Responsibility Principle (SRP) is often stated as a component should have one reason to change. This phrase does not mean a class may only have one method, or that every change must be requested by a single person.

A **reason to change** usually originates from a policy, business rule, decision source, or group of actors sharing the same concern. For example:

- Marketing changes how promo codes are applied.
- Regulatory authorities change tax rules.
- Warehouse operations change the stock reservation process.
- Customer support changes notification content.
- The platform team changes logging or connection configuration.

Changes can occur within the same business flow while having independent reasons. For example, an order may need discount calculation, tax calculation, stock reservation, payment collection, and email sending. They all contribute to completing the order, but policies for discounts, taxes, inventory, payments, and email content may change from different sources.

Therefore, you should not lump everything into a single class just because they are invoked together in the "place order" use case. Nor should you split every single operation into its own separate class. You need to find groups of rules that have intrinsic relationships, protect the same concept, or change together for the same policy.

## 3. Identifying Responsibilities That Should Be Grouped Together

When deciding how to group responsibilities, consider the following signals.

### 3.1. Serving the Same Policy or Purpose

Operations belong in the same component when they jointly implement a single rule or business capability. For instance, determining promo code eligibility, checking promotion expiration, and calculating the discount amount all belong to the promotion policy.

If the promotion rule changes, developers can update the same place and verify all related behavior together.

### 3.2. Protecting the Same Invariant

An invariant is a condition that must always hold true for a state or business concept. For example, an order total must be computed from valid order lines, reserved quantity must not exceed available stock, or order status may only transition through valid steps.

Data and operations that maintain an invariant should be placed together. If multiple modules can freely mutate that state on their own, the rule becomes scattered and difficult to guarantee.

### 3.3. Sharing the Same Source of Change or Ownership

If changes are usually decided by the same policy or owner group, that is a sign the responsibilities may belong within the same boundary. Conversely, if two teams have independent decision-making authority and different change schedules, putting their code in a shared module can create unnecessary coordination.

Ownership is not just a team name. Identify who has the authority to change the rule, what data falls under the component's responsibility, and who guarantees the contract to consumers.

### 3.4. Changes Frequently Need to Be Reviewed and Tested Together

If multiple rules always need to change simultaneously because of a single decision, they likely belong to the same responsibility group. If one rule changes frequently without requiring edits to the rest, the current boundary may be combining different policies.

This is evidence that needs to be observed over time. You should not rely solely on a class name or a single change to conclude whether an architecture is right or wrong.

## 4. Example: An Order Manager Class Taking On Too Many Responsibilities

Suppose an application initially has an `OrderManager` class that calculates totals, saves orders, reserves inventory, and sends notifications:

~~~java
class OrderManager {
    private final OrderRepository repository;
    private final InventoryClient inventory;
    private final MailClient mail;

    Receipt placeOrder(Order order) {
        // Promotion rule
        Money discount = order.subtotal().multiply(0.10);
        Money total = order.subtotal().subtract(discount);

        // Persist order data
        repository.save(order.withTotal(total));

        // Stock reservation flow
        inventory.reserve(order.items());

        // Email content
        mail.send(
            order.customerEmail(),
            "Order received",
            "Thank you for your purchase"
        );

        return Receipt.from(order, total);
    }
}
~~~

This class has multiple reasons to change:

- Marketing adjusts the promotion policy.
- The data team changes how orders are stored and queried.
- Warehouse operations change stock reservation rules.
- Customer support changes notification content or channels.

A change in any of these policies may require editing and testing `OrderManager`. This class also depends directly on details of inventory, email, and storage. It suffers from both low internal cohesion and high implementation coupling.

The problem is not that the class has four methods or four fields. The problem is that it owns multiple independent policies and mixes them in the same place.

## 5. Grouping by Reason to Change and Letting the Use Case Orchestrate

Responsibilities can be separated into components focused on their respective policies:

- `PromotionPolicy` owns promotion rules.
- `OrderRepository` owns how orders are stored and retrieved.
- `InventoryPort` represents the stock reservation capability required by the order domain.
- `NotificationPort` represents the capability to send notifications.
- `PlaceOrderService` orchestrates the place-order use case and coordinates the components.

Example:

~~~java
interface PromotionPolicy {
    Money discountFor(OrderDraft order);
}

interface InventoryPort {
    ReservationResult reserve(OrderItems items);
}

interface NotificationPort {
    void orderAccepted(OrderConfirmation confirmation);
}

final class PlaceOrderService {
    private final PromotionPolicy promotions;
    private final InventoryPort inventory;
    private final OrderRepository orders;
    private final NotificationPort notifications;

    PlaceOrderService(
        PromotionPolicy promotions,
        InventoryPort inventory,
        OrderRepository orders,
        NotificationPort notifications
    ) {
        this.promotions = promotions;
        this.inventory = inventory;
        this.orders = orders;
        this.notifications = notifications;
    }

    Receipt place(OrderDraft draft) {
        Money discount = promotions.discountFor(draft);
        Order order = draft.confirmWithDiscount(discount);

        ReservationResult reservation = inventory.reserve(order.items());
        if (!reservation.accepted()) {
            throw new ReservationRejectedException();
        }

        orders.save(order);
        notifications.orderAccepted(
            OrderConfirmation.from(order, reservation.reference())
        );

        return Receipt.from(order);
    }
}
~~~

`PlaceOrderService` still holds the responsibility of orchestrating the order placement flow. It does not need to own how promotions are calculated, how inventory is reserved, how emails are sent, or persistence details. Those components have their own contracts and can change their implementations independently within the boundaries of those contracts.

Overview diagram:

~~~mermaid
flowchart TD
    U[Use case: PlaceOrderService]
    P[PromotionPolicy]
    I[InventoryPort]
    R[OrderRepository]
    N[NotificationPort]
    U --> P
    U --> I
    U --> R
    U --> N
~~~

In a real application, interfaces can be implemented by concrete adapters—for example, `SqlOrderRepository`, `WarehouseInventoryAdapter`, or `EmailNotificationAdapter`. Dependency injection provides the implementations at the composition root. The use case depends on contracts expressing its needs, while adapters encapsulate technical details. This is how the **Dependency Inversion Principle (DIP)** is applied: high-level business policies and low-level implementation details both point toward appropriate abstractions. DI is the mechanism that supplies concrete adapters for those contracts at instantiation time; DI itself does not replace designing meaningful contracts.

Note that `PlaceOrderService` may need to coordinate with several components because that is the responsibility of a use case. Orchestration does not automatically make a class low-cohesion. It becomes a problem when the orchestrator begins to own the internal rules of all the components or knows too many implementation details.

## 6. Do Not Group Responsibilities Merely Because They Appear Together in a Flow

A business flow often combines multiple policies. The relationship of "being called together" is not enough to prove two responsibilities belong in the same module.

For example, when a customer places an order:

- Discount rules are managed by marketing.
- Tax rules are governed by legal regulations and markets.
- Reservation rules are managed by warehouse operations.
- Email rules are managed by customer support.

All of them may be orchestrated by `PlaceOrderService`, but they do not necessarily belong to the same policy component. If tax changes due to new regulations, the promotions team should not be forced to edit or re-release simply because both rules sit inside `PricingManager`.

One way to organize this is:

~~~java
interface DiscountPolicy {
    Money discountFor(OrderDraft order);
}

interface TaxPolicy {
    TaxAmount taxFor(TaxableOrder order);
}

final class OrderPricing {
    private final DiscountPolicy discounts;
    private final TaxPolicy taxes;

    OrderPricing(DiscountPolicy discounts, TaxPolicy taxes) {
        this.discounts = discounts;
        this.taxes = taxes;
    }

    PriceBreakdown calculate(OrderDraft order) {
        Money discount = discounts.discountFor(order);
        TaxableOrder taxable = order.afterDiscount(discount);
        TaxAmount tax = taxes.taxFor(taxable);

        return PriceBreakdown.of(discount, tax);
    }
}
~~~

`OrderPricing` can be a cohesive component if its responsibility is to coordinate price calculation and produce a price breakdown. Discount and tax policies can still be implemented separately because they have independent sources of change. Sensible boundaries depend on how teams own rules, change frequency, and testing requirements.

## 7. Avoid Over-Fragmentation

Splitting a large class into many small classes does not automatically improve a design. If each method is moved into its own class, yet all of those classes always change together, require passing many objects back and forth, and lack meaningful contracts, the system can become harder to understand.

Signs of over-fragmentation include:

- A class merely forwards calls without protecting any rule or hiding any detail.
- Classes are always edited together because they implement a single policy.
- A small change requires updating multiple interfaces, factories, and adapters.
- Data must pass through many layers just to perform a simple operation.
- Readers struggle to identify where an invariant or business decision is actually owned.

An abstraction is worthwhile when it represents a meaningful capability, policy, or boundary; can be changed or tested independently; and reduces the knowledge required between consumer and provider. Without those benefits, a simpler class or module may be the right choice.

## 8. Evaluating Boundaries with Change Scenarios

You cannot determine responsibility groupings from names alone. Pick plausible changes and trace their impact scope.

| Change scenario | Where responsibility should live | What to observe |
|---|---|---|
| Change campaign discount rate | `PromotionPolicy` | Do tax, persistence, or notification logic need edits? |
| Change tax rules by market | `TaxPolicy` | Can tax rules and the pricing contract be verified independently? |
| Switch order storage from SQL to another store | `OrderRepository`/adapter | Does the use case have to know database details? |
| Switch inventory reservation provider | Adapter implementing `InventoryPort` | Do ordering rules remain intact when the contract stays unchanged? |
| Update email content | Adapter or notification policy | Do promotion or reservation rules need edits? |

You can perform an evaluation in sequence:

1. List existing responsibilities and the rules each responsibility protects.
2. Identify sources of change: policies, owner teams, external regulations, or technical details.
3. Group responsibilities that share the same purpose, same invariants, or tend to change for the same decision.
4. Place boundaries between groups that have independent reasons to change.
5. Define the minimal contracts groups need to collaborate.
6. Test several change scenarios to see whether code modification and release scopes match expectations.
7. Adjust if a policy is scattered or if a module must know too much about another module.

A useful record to maintain for each component:

| Question | What to determine |
|---|---|
| What is the component's purpose? | A one-sentence description of its primary responsibility |
| Which rules or invariants belong to it? | Data and behavior the component must protect |
| Who decides changes? | Actor, policy, or owner group |
| Which changes should not affect it? | Scenarios outside its responsibility |
| What is the contract with other parties? | API, interface, events, or data types |
| Where can it be tested independently? | Unit tests and contract tests at the boundary |

## 9. Testing to Protect Responsibility Groupings

Tests should reflect component boundaries and reasons for existence:

- **Unit tests for policies:** verify promotion, tax, or order state transition rules without initializing external systems.
- **Contract tests for adapters:** confirm storage, inventory, or notification adapters adhere to published contracts.
- **Integration tests:** verify configuration and real communication with databases, inventory services, or external providers.
- **Business flow tests:** confirm `PlaceOrderService` coordinates outcomes in the right sequence and handles failures appropriately.

If a change in email content breaks tax calculation tests, that may signal that responsibilities or test fixtures are mixed together. If swapping the inventory adapter forces all order policy unit tests to change, the use case may depend on implementation details. Boundary testing helps reveal where contracts are not yet clear enough.

Do not mock every object. Use fakes or doubles at boundaries you need to control, and integration tests where real behavior must be verified. The goal is to verify responsibilities and contracts, not to create as many mock classes as possible.

## 10. Common Mistakes

**Equating one responsibility with one method.** A single responsibility may require multiple operations, data types, and coordinating rules. What matters is that they serve a single purpose together.

**Grouping everything related to a noun.** Classes named `Order`, `Customer`, or `Payment` do not necessarily have to contain every rule related to that noun. Examine the specific policies and sources of change.

**Grouping by call order.** Steps appearing in the same use case can belong to different owners and policies. The use case orchestrates them; each component still owns its own rules.

**Splitting rigidly along an org chart.** Development teams are a signal of ownership, but architecture must still reflect the domain model and stable contracts. Avoid creating modules merely to mirror department names if responsibilities lack clear boundaries.

**Creating an interface for every class.** An interface is useful when it represents a contract to protect or an implementation that may be substituted. If it only adds a forwarding layer with no value, maintenance cost can increase.

**Letting business rules scatter.** If multiple modules independently compute the same policy or mutate the same state, no single place truly owns the rule. Bring the data and invariant-protecting behavior back into the right component.

## Conclusion

Good responsibility grouping is based on purpose, policies, invariants, and related reasons to change. Elements inside the same component should serve a single meaningful responsibility; policies that change independently need appropriate contracts and boundaries to limit cascading impact. Use realistic change scenarios, ownership, and boundary testing to evaluate decisions. This way of organizing creates components with strong cohesion, collaboration through clear contracts, and ease of maintenance when implementing changes.

# Refactoring the Model When Rules Change or Exceptions Arise

A Domain-Driven Design model is not a static snapshot of the business. It is the current expression of concepts, rules, responsibilities, and boundaries understood jointly by the development team and domain experts. When a rule changes or an important exception emerges, the question to ask is not just where to add another conditional branch. We must examine whether the change reveals a misplaced concept, wrong ownership, or an inaccurate consistency boundary in the current model.

In Domain-Driven Design, strategic design and tactical design meet right here. Bounded Contexts state which model owns a language and business capability; Aggregates protect invariants that must hold together; Entities and Value Objects express meaningful state; Policies or Specifications express rules that can vary; Domain Events record facts that occurred; Application Services orchestrate use cases; Repositories provide access to Aggregates; integration layers translate models across contexts.

This article uses a running scenario to practice recognizing signals, identifying rule ownership, choosing refactoring points, and verifying the model after changes.

## 1. When a Business Change Is a Signal to Refactor

Not every new requirement demands changing the model. Some changes only add data or adjust display behavior. Refactoring becomes necessary when a new rule exposes a hidden concept or a misplaced responsibility.

Common signals:

| Signal | Modeling Question to Ask | First Place to Inspect |
|---|---|---|
| Same rule appears in multiple services | Who actually owns this rule? | Entity, Aggregate, or Domain Policy |
| Multiple primitives passed around together | Do they carry a distinct business meaning? | Value Object |
| One operation must update many objects to uphold an invariant | Must these objects truly be immediately consistent? | Aggregate boundary |
| One Aggregate accumulates more and more exception branches | Is a new policy or concept hidden here? | Policy, Specification, or sub-concept |
| Controller/Application Service contains many business `if`s | Who owns this decision? | Move behavior into the domain model |
| Rule depends on another context | Are models leaking across contexts? | Domain Event, ACL, or Application Process |
| One rule changes often while the rest stays stable | Should the varying part be separated from the stable part? | Policy/Strategy |
| An exception repeats frequently | Is this exception a valid state or workflow? | State, Policy, or Process |
| Same name understood differently by two teams | Are we using an unsuitable shared model? | Bounded Context |
| Transactions keep growing wider | Is the consistency boundary too large? | Aggregate boundary |
| A small change touches multiple contexts | Where does the coupling sit? | Context Map and contracts |

A good practice to start is stating the rule as a complete sentence in business language:

> When condition X occurs, subject Y is permitted or required to perform action Z, while invariant Q remains true.

If you cannot state this sentence clearly, editing code will usually get ahead of understanding the model.

## 2. Distinguishing Data Changes from Model Changes

Suppose a requirement only adds `customerNote` to display to staff. This may simply be an attribute addition.

Conversely, suppose the requirement is:

> A paid order can only change its delivery address before the warehouse starts packing.

This rule involves at least three concepts:

- Order's state;
- Fulfillment's state;
- Condition permitting Delivery Address modification.

Putting all conditions into a setter like `setDeliveryAddress` obscures why the action is allowed or rejected. The rule makes far more sense when expressed as behavior.

Java example:

    public void changeDeliveryAddress(
        DeliveryAddress newAddress,
        FulfillmentStatus fulfillmentStatus
    ) {
        if (status.isPaid() && !fulfillmentStatus.isPackingStarted()) {
            this.deliveryAddress = newAddress;
            return;
        }

        if (!status.isPaid()) {
            this.deliveryAddress = newAddress;
            return;
        }

        throw new DomainRuleViolation(
            "Delivery address can no longer be changed"
        );
    }

This example still has a flaw: `Order` knows directly about `FulfillmentStatus`. If Fulfillment belongs to a different Bounded Context, passing the other context's object or status into the Aggregate can pull models across boundaries.

This is when to separate two questions:

1. Is this rule an invariant of `Order`?
2. Does the data needed to decide belong to the same consistency boundary?

If the answer to the second question is no, do not rush to expand the Aggregate merely for the convenience of one use case.

## 3. Practice Scenario: Order Changes When Exceptions Arise

Suppose a sales system has these contexts:

    Customer
        |
        v
    Ordering -----> Payment
        |
        +---------> Inventory
        |
        +---------> Fulfillment

In the Ordering Context, the initial model has:

    Order
     ├── OrderId
     ├── CustomerId
     ├── OrderLines
     ├── OrderStatus
     ├── TotalMoney
     └── ShippingAddress

Initial rules:

1. An Order must have at least one line item when submitted.
2. Quantity of each line must be greater than 0.
3. A cancelled Order cannot be submitted.
4. Total amount cannot be negative.
5. A submitted Order cannot add or remove lines.

This model may suffice early on.

Later, the business adds:

1. VIP customers can edit certain information after submission.
2. Some items must be reserved by shipment batch.
3. If stock is short for an item, Order can move to `WAITING_STOCK`.
4. Some Orders allow partial delivery.
5. Staff can issue refunds in exceptional cases.
6. A promotional campaign has conditions changing seasonally.

These six requirements are not of the same kind. If all are stuffed into `Order`, the Aggregate becomes a dumping ground for every system concept.

The key is not asking “how do we cram all of this into Order?”. Ask “what new concepts are emerging?”

| New Rule | Concept That May Need to Emerge |
|---|---|
| VIPs can edit after submit | Customer Segment or Order Change Policy |
| Batch-based reservation | Stock Reservation in Inventory |
| Waiting for stock | Order lifecycle / fulfillment process |
| Partial delivery | Fulfillment / Shipment |
| Exceptional refunds | Refund Policy or Payment workflow |
| Seasonal promotions | Pricing/Promotion Policy |

This is the difference between adding conditionals and refactoring the model.

## 4. Start from Ubiquitous Language

Before editing classes, identify the phrasing domain experts use to describe the situation.

For example, the team might say:

> A submitted Order can still change its address if the warehouse hasn't started packing yet.

After discussion, the team realizes “submitted” and “packing started” belong to two different lifecycles. They can then agree:

- Ordering decides whether the Order currently allows editing.
- Fulfillment decides whether packing has started for the order.
- Both contexts exchange a fact or status published via a contract.

Code names should reflect this decision.

An API like `updateAnything` hides business language.

An API like the following reveals behavior:

    order.changeDeliveryAddress(address);
    order.submit();
    order.cancel(reason);

If the rule evolves to:

> After packing starts, only staff with special privileges may change the address.

then the model may need an authorization or policy concept. Do not automatically turn special privilege into a boolean like `forceChange` if that boolean carries no meaning in the Ubiquitous Language.

## 5. Identify the Rule Type Before Choosing Where to Modify

A rule can belong to several categories. Categorizing avoids putting all logic into Entities or Application Services.

### 5.1. Value Object Invariant

If a rule depends solely on the value itself, a Value Object is usually the right home.

Example:

    public record Money(BigDecimal amount, Currency currency) {

        public Money {
            if (amount == null || currency == null) {
                throw new IllegalArgumentException("Money is incomplete");
            }
            if (amount.scale() > 2) {
                throw new IllegalArgumentException("Money has too many decimals");
            }
        }

        public Money add(Money other) {
            requireSameCurrency(other);
            return new Money(amount.add(other.amount), currency);
        }

        private void requireSameCurrency(Money other) {
            if (!currency.equals(other.currency)) {
                throw new IllegalArgumentException("Currency mismatch");
            }
        }
    }

If the rule “shipping address must have a valid country and postal code” depends only on `Address`, do not place it inside `Order`.

### 5.2. Entity Invariant

If a rule depends on the identity and lifecycle of an Entity, behavior belongs close to that Entity.

    public void cancel(CancellationReason reason) {
        if (!status.canCancel()) {
            throw new DomainRuleViolation("Order cannot be cancelled");
        }

        status = OrderStatus.CANCELLED;
        cancellationReason = reason;
    }

### 5.3. Aggregate Invariant

If multiple objects must change together to enforce an immediate rule, the Aggregate boundary must encompass them.

Example:

> The sum of allocations across Reservation lines must not exceed the ordered quantity.

If Reservation and allocations sit inside the same consistency boundary, the root must protect that invariant.

### 5.4. Policy or Specification

If a rule is a policy that can vary independently, make it an explicit concept.

    public interface OrderChangePolicy {
        boolean canChangeAddress(
            Order order,
            ChangeContext context
        );
    }

One implementation could be:

    public final class VipOrderChangePolicy
        implements OrderChangePolicy {

        @Override
        public boolean canChangeAddress(
            Order order,
            ChangeContext context
        ) {
            return order.customerSegment().isVip()
                && !context.fulfillment().packingStarted();
        }
    }

The name `VipOrderChangePolicy` keeps discussion focused on the policy rather than a chain of conditions.

Specification fits when expressing a condition that can be tested, combined, or reused:

    public interface Specification<T> {
        boolean isSatisfiedBy(T candidate);
    }

It can be expressed as:

    EligibleForAddressChange
        = IsVip
          AND IsNotPacked
          AND HasAllowedAddress

Do not create a Specification for every `if`. Extract only when the rule has business meaning, is reused, or benefits from a name that clarifies the model.

### 5.5. Domain Service

If a business decision genuinely requires multiple objects or information sources with no natural Entity owner, a Domain Service can fit.

Domain Services must not become a “dumping ground for all logic because services are convenient”.

A good sign is a service name bearing a specific business verb or concept:

    public final class ShipmentAllocationService {

        public Allocation allocate(
            Order order,
            AvailableStock stock,
            AllocationPolicy policy
        ) {
            // domain decision
        }
    }

### 5.6. Application Service

The Application Service orchestrates:

    Load Aggregate
        ↓
    Invoke domain behavior
        ↓
    Save Aggregate
        ↓
    Publish resulting events

It may manage transactions, authorization, and orchestration, yet should not centralize rules belonging to the domain.

## 6. Exceptions Are Not Always Edge Cases

An exception occurring only 1% of the time can still be an important concept.

Example:

> Regular orders cannot change address after payment, yet a customer may request a change if the transaction is still uncaptured.

If the team calls this a “special case”, code easily degrades to:

    if (paid) {
        if (specialCase) {
            // ...
        } else {
            // ...
        }
    }

If the exception has a name in the business, name it explicitly.

This may surface:

    PaymentStatus
        ├── AUTHORIZED
        ├── CAPTURED
        ├── FAILED
        └── REFUND_PENDING

and policy:

    AddressChangePolicy
        ├── NormalOrderAddressChange
        └── AuthorizedPaymentAddressChange

This turns the exception into a testable part of the model.

### 6.1. Distinguishing Different Kinds of “Exceptions”

| Kind | Meaning | How to Model |
|---|---|---|
| Business rejection | Request invalid per rule | Domain error/exception or Result |
| State transition | Action valid only in a specific state | Explicit lifecycle |
| External failure | Another system failed | Integration error/retry/process |
| Exceptional workflow | Valid business process differing from main flow | Policy/Process/Command |
| Concurrency conflict | Two operations contend over state | Optimistic concurrency/locking |
| Unknown outcome | Unsure whether external system processed it | Idempotency/reconciliation |

Collapsing all of these into `RuntimeException("Something went wrong")` discards domain information.

## 7. When Rules Change, Inspect Aggregate Boundaries

An Aggregate is not a grouping of objects merely because they relate to each other. It is a boundary within which invariants requiring joint protection can be enforced consistently.

Suppose initially:

    Order
     ├── OrderLine
     └── Discount

After a new rule:

> Each Order may apply at most one active Promotion.

If Promotion only needs lookup and discount determination, you do not have to pull the entire Promotion Aggregate into `Order`.

You can use:

    Order
     ├── OrderLine
     └── AppliedPromotionId

    Promotion
     └── PromotionId

`Order` holds the Promotion's identity rather than Promotion's full object graph.

Conversely, if the rule is:

> When adding an OrderLine, line count and total value must update in the same transaction.

then `OrderLine` has a strong reason to remain inside the Order Aggregate.

A helpful question:

> If state A changes while state B is temporarily out of sync, will the business accept that state?

If unacceptable, check whether A and B need the same consistency boundary.

If acceptable, do not expand the Aggregate just to avoid all eventual inconsistency.

## 8. Overly Large Aggregates Are Also a Refactoring Signal

New rules sometimes tempt teams into continuously expanding an Aggregate:

    Order
     ├── Customer
     ├── Payment
     ├── Inventory
     ├── Shipment
     ├── Promotion
     ├── Invoice
     └── Notification

This object graph may mirror real-world relationships, yet it does not necessarily mirror consistency boundaries.

Consequences:

- huge transactions;
- excessive data loaded;
- rising lock or optimistic conflicts;
- changing one concept ripples through lots of code;
- hard-to-isolate tests;
- unclear ownership.

A common refactoring direction is keeping Aggregates separate:

    Order Aggregate
        |
        +-- PaymentId --------> Payment Aggregate
        |
        +-- ReservationId ---> Inventory Aggregate
        |
        +-- ShipmentId ------> Shipment Aggregate
        |
        +-- PromotionId -----> Promotion Aggregate

Then coordinate via commands, events, or processes depending on semantics.

## 9. One Transaction Wanting to Mutate Multiple Aggregates: Do Not Rush to Expand

When a use case says:

> When an Order is submitted, simultaneously create a Reservation and a Payment.

this is an orchestration requirement. It does not prove `Order`, `Reservation`, and `Payment` must be one Aggregate.

Ask:

1. Is there any invariant requiring all three to change atomically?
2. If Payment succeeds while Reservation fails, how does the business handle it?
3. Are intermediate states valid?
4. Can steps be retried?
5. Is there compensation?
6. Which context owns each state?

If intermediate states are acceptable:

    Order SUBMITTED
        ↓
    Reservation PENDING
        ↓
    Payment PENDING
        ↓
    Order CONFIRMED

then a process may fit better than a giant transaction.

If a rule genuinely demands:

> Never emit `OrderConfirmed` unless the Order already holds at least one active Reservation.

then determine where that invariant belongs. It might be a workflow-level policy/process, or the current model may be missing a new Aggregate. The answer must come from business semantics, not from how many tables an ORM can join.

## 10. Refactoring When Rules Change Frequently

A strong signal is mixing fast-changing parts with stable parts.

For example, the stable part:

    Order
        submit()
        cancel()

The varying part:

    discount rules
    eligibility rules
    delivery rules
    pricing rules

If every promotion tweak requires editing `Order`, extract a policy:

    public interface DiscountPolicy {
        Discount calculate(
            Order order,
            PricingContext context
        );
    }

`Order` retains stable behavior:

    public void applyDiscount(Discount discount) {
        if (!status.canApplyDiscount()) {
            throw new DomainRuleViolation(
                "Discount cannot be applied"
            );
        }

        this.discount = discount;
    }

The policy handles calculation:

    public final class SeasonalDiscountPolicy
        implements DiscountPolicy {

        @Override
        public Discount calculate(
            Order order,
            PricingContext context
        ) {
            if (!context.season().hasPromotion()) {
                return Discount.none();
            }

            if (!order.customerSegment().isEligible()) {
                return Discount.none();
            }

            return Discount.percent(
                context.season().discountPercent()
            );
        }
    }

The key boundary is that the policy decides the discount amount, while `Order` decides whether a discount may be applied within its lifecycle.

## 11. When an Exception Exposes a New State

An exception can reveal that the current state machine is insufficient.

Initially:

    DRAFT → SUBMITTED → CANCELLED

Then emerges:

> A submitted Order lacks sufficient stock; the customer can wait or cancel.

The model may need:

    DRAFT
      ↓
    SUBMITTED
      ↓
    WAITING_STOCK
      ↓
    READY_TO_FULFILL
      ↓
    FULFILLED

and from `WAITING_STOCK`:

    WAITING_STOCK → CANCELLED

Do not hide the new state behind a flag:

    boolean waitingForStock;

if that state affects other behaviors.

A clearly named enum may suffice:

    public enum OrderStatus {
        DRAFT,
        SUBMITTED,
        WAITING_STOCK,
        READY_TO_FULFILL,
        FULFILLED,
        CANCELLED
    }

However, if each state carries extensive distinct behavior, a more explicit lifecycle model may be needed. Do not apply the State Pattern merely because an enum has several values; let behavioral complexity drive the decision.

## 12. Domain Events When Changes Trigger Consequences in Other Contexts

When a new rule states:

> Once an Order is confirmed, Fulfillment must begin.

Ordering does not necessarily need to call every Fulfillment behavior directly.

`Order` can emit:

    public record OrderConfirmed(
        OrderId orderId,
        CustomerId customerId
    ) {}

The application layer or event publisher handles event publication.

Fulfillment receives the fact:

    OrderConfirmed
        ↓
    Create Fulfillment

This makes sense when contexts have separate lifecycles and consistency boundaries.

A Domain Event should express a fact that occurred:

    OrderConfirmed
    PaymentCaptured
    ReservationReleased
    ShipmentDispatched

avoid naming events like commands:

    ConfirmOrder
    CapturePayment
    StartShipment

Commands request an action; events inform that an action occurred.

### 12.1. When Events Are Not Enough

If the business requires an immediate result:

> Do not confirm the Order if inventory cannot reserve stock.

then emitting an asynchronous event and confirming `Order` prematurely creates an invalid state.

You may need a synchronous command:

    SubmitOrder
        ↓
    Inventory.reserve(...)
        ↓
    ReservationAccepted
        ↓
    Order.confirm()

Or a stateful workflow:

    Order.SUBMITTED
        ↓
    ReservationRequested
        ↓
    WAITING_STOCK
        ↓
    ReservationConfirmed
        ↓
    Order.CONFIRMED

The choice depends on consistency requirements, failure semantics, and business language.

## 13. When Changes Reveal a New Bounded Context

A strong signal is when a single concept starts taking on two meanings.

For example, `Order` in Ordering may mean:

    Order
    - customer intent
    - lines
    - price
    - cancellation

While in Fulfillment it means:

    FulfillmentOrder
    - warehouse assignment
    - package
    - picking
    - shipment

If both models constantly need access to each other's fields, contexts are tangled.

Instead of splitting by table, split by model and ownership:

    Ordering Context
        Order
        OrderLine
            |
            | OrderConfirmed
            v
    Fulfillment Context
        FulfillmentOrder
        Package

Ordering does not need to know `Package` structure. Fulfillment does not need Ordering's `Order` Entity as its internal model.

## 14. Translation Boundary When External Models Do Not Match

Suppose a Payment Provider returns:

    status = "captured"
    amount = 120000
    currency = "VND"
    risk_score = 12

Ordering should not start using provider classes directly inside the domain model.

Create an adapter:

    public final class PaymentGatewayAdapter {

        public PaymentResult toDomain(
            PaymentProviderResponse response
        ) {
            return switch (response.status()) {
                case "captured" -> PaymentResult.captured(
                    Money.of(
                        response.amount(),
                        response.currency()
                    )
                );
                case "failed" -> PaymentResult.failed();
                default -> PaymentResult.pending();
            };
        }
    }

If the provider renames `captured` to `succeeded`, the change is contained at the translation boundary.

This also shields the context's Ubiquitous Language from external system vocabularies.

## 15. Refactoring Repositories After the Model Changes

When Aggregate boundaries shift, Repositories should be reviewed too.

A Repository should express domain needs:

    public interface OrderRepository {
        Optional<Order> findById(OrderId id);
        void save(Order order);
    }

If after refactoring a repository ends up with:

    findAllByCustomerAndStatusAndWarehouseAndPaymentStateAnd...

then persistence queries may be turning into drivers of domain behavior.

Specialized read queries can use a separate read model or query service if the use case does not need to load an Aggregate to mutate state.

Example:

    public interface OrderReadModel {
        OrderSummary findSummary(OrderId orderId);
    }

Not every query must pass through an Aggregate. Yet every state mutation protecting invariants must pass through the proper boundary.

## 16. Refactoring Persistence When Exceptions Expose the Model

A common mistake is adding a column to solve every exception:

    is_special_case
    is_vip_override
    is_manual_override
    is_stock_exception
    is_force_change

After several changes, the domain model degrades into a bag of booleans.

A boolean fits only when it genuinely represents a boolean concept in the business. If multiple flags represent distinct states or policies, search for the missing concept.

For instance:

    manualOverride = true

may need to become:

    ChangeAuthorization
    - grantedBy
    - reason
    - grantedAt
    - scope

Then the data can be audited and explained.

Persistence schemas are a way to store the model, not a reason for the model to retain the shape of database tables.

## 17. Refactoring in Small Increments

When existing code already runs in production, do not start by rewriting the entire domain.

A safe sequence:

    1. Record the new rule in Ubiquitous Language
            ↓
    2. Write current and new scenarios
            ↓
    3. Identify invariants / policies / lifecycle
            ↓
    4. Identify current owners
            ↓
    5. Find where rules are scattered
            ↓
    6. Write tests preserving required behavior
            ↓
    7. Extract new concepts
            ↓
    8. Move behavior back to its owner
            ↓
    9. Update boundaries / contracts if needed
            ↓
    10. Migrate persistence and integration
            ↓
    11. Remove legacy code paths
            ↓
    12. Re-verify scenarios and invariants

Each step should leave the system in a testable state.

If a refactor changes only code structure, observable behavior must be preserved. If business requirements also changed, tests must reflect the new behavior and code reviews should distinguish structural refactoring from business change.

## 18. Strategy for Migrating from Old Model to New Model

When a context is large, migrate one concept at a time.

For example, old `Order` has:

    public void changeAddress(Address address) {
        if (status == SUBMITTED && !specialCase) {
            throw new DomainRuleViolation(...);
        }
        this.address = address;
    }

First step:

    public void changeAddress(
        Address address,
        AddressChangePolicy policy
    ) {
        policy.check(this);
        this.address = address;
    }

Afterward, the policy can become an explicit domain dependency or a concept selected by the application layer.

During migration, avoid keeping both logic paths indefinitely without a plan to remove the old path. If a legacy rule and a new policy both execute and can disagree, the system acquires two sources of truth.

## 19. Tests as Tools to Detect Flawed Models

Tests do more than verify implementation. In DDD, test scenarios test whether the model accurately expresses rules.

### 19.1. Testing Invariants

    @Test
    void cannotCancelFulfilledOrder() {
        Order order = anOrder()
            .withStatus(OrderStatus.FULFILLED)
            .build();

        assertThrows(
            DomainRuleViolation.class,
            () -> order.cancel(
                CancellationReason.customerRequest()
            )
        );
    }

Test names use business language.

### 19.2. Testing Valid Exceptions

    @Test
    void vipOrderMayChangeAddressBeforePacking() {
        Order order = aSubmittedVipOrder();
        ChangeContext context = beforePacking();

        order.changeDeliveryAddress(
            newAddress(),
            context
        );

        assertThat(order.deliveryAddress())
            .isEqualTo(newAddress());
    }

### 19.3. Testing State Transitions

    @Test
    void orderWaitsForStockWhenReservationIsIncomplete() {
        Order order = submittedOrder();

        order.markWaitingForStock();

        assertThat(order.status())
            .isEqualTo(OrderStatus.WAITING_STOCK);
    }

### 19.4. Testing Context Translation

If Fulfillment receives `OrderConfirmed`, translation tests must verify only the required contract enters the model.

    @Test
    void orderConfirmedCreatesFulfillmentRequest() {
        OrderConfirmed event =
            new OrderConfirmed(orderId, customerId);

        FulfillmentCommand command =
            translator.translate(event);

        assertThat(command.orderId())
            .isEqualTo(orderId);
    }

There is no need to assert every internal field of Ordering.

## 20. Concurrency Can Also Expose Aggregate Boundaries

Suppose two staff members edit the same `Order`.

Request A:

    quantity 2 → quantity 5

Request B:

    apply promotion

If both mutate the same Aggregate and rules depend on total quantity, a version check may need protection.

Optimistic locking example:

    @Entity
    class OrderRecord {

        @Version
        private long version;
    }

If conflicts happen frequently, that may signal the Aggregate is too large or use cases are bundling changes that do not need the same consistency boundary.

Do not raise retry counts indefinitely to mask a flawed boundary.

## 21. When Rules Change Constantly, Re-Examine Ownership

Repeated changes to the same class often indicate that class owns concepts it should not own.

Example:

    Order
        ├── calculateTax()
        ├── calculateShipping()
        ├── calculateDiscount()
        ├── checkCredit()
        ├── allocateStock()
        └── chooseWarehouse()

`Order` may be turning into the hub of the entire business process.

You can separate:

    Ordering
        └── Order

    Pricing
        └── PricingPolicy

    Shipping
        └── ShippingPolicy

    Credit
        └── CreditPolicy

    Inventory
        └── Reservation

    Fulfillment
        └── WarehouseAllocation

Each context or concept holds the logic over which it has authority.

## 22. Decision Table for Refactoring Choices

| Question | If Yes | If No |
|---|---|---|
| Rule depends only on a single value? | Value Object | Continue |
| Rule belongs to one Entity's lifecycle? | Entity behavior | Continue |
| Multiple objects must stay consistent in one transaction? | Aggregate boundary | Continue |
| Rule can vary independently? | Policy/Specification | Continue |
| Decision needs multiple domain concepts with no natural owner? | Domain Service | Continue |
| Only orchestrating multiple steps? | Application Service/Process | Continue |
| Consequence belongs to another context? | Event/Command/Process | Continue |
| External model mismatches local language? | Translation/ACL | Continue |
| Query is read-only? | Read model/Query Service | Continue |
| Multiple rules tie to the same lifecycle? | Inspect state/workflow | Continue |

This table is a heuristic, not an algorithm. A single rule may involve multiple patterns and require a context-specific decision.

## 23. Example Refactoring from Procedural Code

Initial code:

    public void submit(OrderDto dto) {
        if (dto.lines().isEmpty()) {
            throw new IllegalStateException("No lines");
        }

        if (dto.total().signum() < 0) {
            throw new IllegalStateException("Negative total");
        }

        if (dto.customerVip() && dto.discount() == null) {
            dto = applyVipDiscount(dto);
        }

        if (inventoryService.available(dto.lines())) {
            orderRepository.markSubmitted(dto.id());
            inventoryService.reserve(dto.lines());
            paymentService.capture(dto.payment());
            notificationService.sendSubmitted(dto.customerId());
        } else {
            orderRepository.markWaitingStock(dto.id());
        }
    }

Multiple kinds of logic are mixed together:

- Order validation;
- discount policy;
- inventory decision;
- lifecycle;
- payment;
- notification;
- persistence.

As a first step, preserve behavior while isolating the use case:

    public void submit(SubmitOrder command) {
        Order order = orderRepository.get(command.orderId());

        order.submit();

        orderRepository.save(order);
    }

Inside `Order`:

    public void submit() {
        if (lines.isEmpty()) {
            throw new DomainRuleViolation(
                "Order needs at least one line"
            );
        }

        if (total().isNegative()) {
            throw new DomainRuleViolation(
                "Order total cannot be negative"
            );
        }

        if (!status.canSubmit()) {
            throw new DomainRuleViolation(
                "Order cannot be submitted"
            );
        }

        status = OrderStatus.SUBMITTED;
        record(new OrderSubmitted(id));
    }

The application layer can coordinate:

    Order.submit()
       ↓
    OrderSubmitted
       ↓
    Reservation process
       ↓
    Payment process
       ↓
    Fulfillment

Then each rule has a clearer owner.

## 24. When to Merge Rather Than Split Further

Refactoring does not mean creating extra classes for every rule.

If two concepts:

- always change together;
- share the same owner;
- share the same transaction;
- share the same language;
- have no reason to exist independently;

then splitting them may only add ceremony.

For instance, `OrderLine` and `LineQuantity` can stay inside the `Order` Aggregate. There is no need for a separate context just because two classes have different names.

A good model explains behavior with just the right number of concepts.

## 25. When Changes Signal a Need to Split Contexts

Consider a new Bounded Context when:

1. Two teams use the same term with different definitions.
2. One model changes due to requirements from another context.
3. One team needs to access a model's internals to complete a use case.
4. Contracts between two parts increasingly resemble a shared database schema.
5. One business change forces multiple modules to edit the same Entity.
6. Ownership of a rule is unclear.
7. Concept lifecycles diverge markedly.
8. Rates of change between two parts differ substantially.

Example:

    Order in Ordering
        - submitted
        - cancelled
        - priced

    Order in Fulfillment
        - picked
        - packed
        - shipped

Two distinct lifecycles are a strong signal for separate local models.

## 26. Context Map After Refactoring

After splitting contexts, document relationships:

    Ordering
        |
        | OrderConfirmed
        v
    Fulfillment

    Ordering
        |
        | PaymentRequest
        v
    Payment

    Payment
        |
        | PaymentCaptured
        v
    Ordering

    Inventory
        |
        | ReservationConfirmed
        v
    Ordering

    Fulfillment
        |
        | ShipmentDispatched
        v
    Ordering

Every arrow should carry clear meaning:

- who publishes the contract;
- who consumes it;
- event or command;
- synchronous or asynchronous;
- how failures are handled;
- which vocabulary is translated.

Drawing arrows without knowing who owns meaning leaves a context map incomplete.

## 27. Recording Decisions to Avoid Regressing to Old Models

Significant refactorings should leave behind a short decision record:

    Decision:
    Order does not hold a Payment object.

    Reason:
    Payment has its own lifecycle and consistency boundary.

    Consequence:
    Ordering keeps only PaymentId and receives Payment facts
    via an integration contract.

    Trade-off:
    Must handle eventual consistency and reconciliation.

    Revisit when:
    Business introduces a new invariant mandating immediate
    consistency between Payment and Order.

This helps the team understand why the model does not look like a raw database relationship diagram.

## 28. Anti-Patterns When Handling New Rules

### 28.1. Adding a Boolean for Every Exception

    boolean vip;
    boolean manual;
    boolean force;
    boolean special;
    boolean override;

When multiple flags influence one decision, look for the underlying concept instead of adding more flags.

### 28.2. Putting Every Rule into Application Services

    if (...) { ... }
    if (...) { ... }
    if (...) { ... }

The service turns into a hidden domain model.

### 28.3. Expanding Aggregates for One Use Case

A use case needing Customer data does not mean Customer must live inside the Order Aggregate.

### 28.4. Using Events Instead of Synchronous Invariants

Eventual consistency does not fit invariants that must be upheld before a command completes.

### 28.5. Splitting Contexts by Table

A table is a persistence structure. A Bounded Context is a model and language boundary.

### 28.6. Extracting Classes Before Naming Concepts

If you cannot explain a concept in business language, the new class may merely be a technical abstraction.

### 28.7. Keeping Both Legacy Rules and New Rules Indefinitely

Two decision sources yielding different answers make the system unpredictable. Refactor in small steps, yet ensure a clean finish.

### 28.8. Using Inheritance to Express Every Exception

Subclasses like `VipOrder`, `SpecialOrder`, `ManualOrder`, `LegacyOrder` can create an unmanageable taxonomy. Policies or states usually express rule variations better.

## 29. Practice Workflow for a New Rule

Use the following workflow during a modeling session:

### Step 1: Record the Verbatim Rule

Example:

> A paid Order can change delivery address only if packing has not started.

### Step 2: Question the Terms

- Does “paid” mean captured or authorized?
- What moment defines “packing started”?
- Who determines that state?
- Does changing address affect shipping labels?

### Step 3: Identify the Invariant

    If Order is ineligible then
    ChangeDeliveryAddress must be rejected.

### Step 4: Identify Owners

- Payment owns payment state.
- Fulfillment owns packing state.
- Ordering owns Order lifecycle.

### Step 5: Determine Consistency

If all three states do not need a shared transaction, do not merge Aggregates just to avoid eventual consistency.

### Step 6: Choose Integration

    PaymentCaptured
    PackingStarted
    OrderAddressChangeRequested

or a command/query matching semantics.

### Step 7: Update Tests

Test all of:

- happy path;
- rejection;
- state transition;
- concurrent update;
- integration translation;
- retry/idempotency if applicable.

### Step 8: Remove Old Code Paths

Once the new behavior stabilizes, eliminate old helpers, booleans, and branches.

## 30. Checklist for Evaluating a Model After Changes

### Language

- [ ] New rule is expressed in Ubiquitous Language.
- [ ] Class and method names reflect business concepts.
- [ ] Important exceptions are named rather than just booleans.

### Ownership

- [ ] Every invariant has a clear owner.
- [ ] Aggregate Roots protect their boundary's invariants.
- [ ] Contexts do not mutate another context's internals.
- [ ] Repositories serve appropriate Aggregates or read models.

### Consistency

- [ ] Clear which invariants need strong consistency.
- [ ] Clear which invariants allow eventual consistency.
- [ ] Transactions are not expanded merely for convenience.
- [ ] Concurrency behavior is defined.

### Strategic Design

- [ ] Bounded Contexts are defined by language and models.
- [ ] Context relationships have clear contracts.
- [ ] Foreign models are translated when needed.
- [ ] Shared models are not used just to save mapping effort.

### Tactical Design

- [ ] Value Objects are used for concepts lacking independent identity.
- [ ] Entities hold behavior tied to identity/lifecycle.
- [ ] Aggregate boundaries derive from invariants.
- [ ] Policies/Specifications are extracted only when meaningful.
- [ ] Domain Events describe facts that have occurred.

### Integration

- [ ] Events are not used in place of synchronous invariants.
- [ ] Commands and Events are distinguished.
- [ ] Retries and idempotency are considered for repeatable operations.
- [ ] Failure semantics of other contexts are defined.

### Persistence

- [ ] Schema does not directly dictate domain boundaries.
- [ ] ORM relationships do not pull object graphs across Aggregates.
- [ ] Specialized read queries do not force loading Aggregates.
- [ ] Migrations are executed incrementally.

### Testing

- [ ] Invariants are tested directly.
- [ ] Invalid transitions are tested.
- [ ] Valid exceptions are tested.
- [ ] Cross-context translations are tested.
- [ ] Concurrency or integration failures are tested where relevant.

## 31. A Before / After Pattern for Review

### Before

    OrderService
        ├── validate order
        ├── calculate discount
        ├── inspect payment
        ├── inspect inventory
        ├── update order
        ├── update payment
        ├── update inventory
        └── send notification

### After

    Ordering Context
        ├── Order
        │   ├── submit()
        │   ├── cancel()
        │   └── changeDeliveryAddress()
        ├── OrderChangePolicy
        └── OrderRepository

    Payment Context
        ├── Payment
        └── PaymentApplicationService

    Inventory Context
        ├── Reservation
        └── ReservationApplicationService

    Fulfillment Context
        ├── FulfillmentOrder
        └── FulfillmentApplicationService

    Integration
        ├── OrderSubmitted
        ├── PaymentCaptured
        ├── ReservationConfirmed
        └── ShipmentDispatched

The significance of “after” is not the higher class count. The value lies in each decision having a clearer owner.

## 32. When to Stop Refactoring

A refactoring should stop when:

- the new rule has a clear owner;
- Aggregates protect necessary invariants;
- context boundaries are no longer breached by foreign models;
- the application layer mainly orchestrates;
- tests express behavior;
- legacy code paths have been removed;
- the next change can be expressed in business language.

Do not keep splitting just to chase a “prettier” architecture.

A model can stay simple and still be strong if it clarifies key decisions.

## 33. Mindset to Maintain as the Model Evolves

Every new rule is an opportunity to test the current model's hypotheses.

If a new rule simply adds behavior to the right owner, the model is absorbing change well.

If a rule forces edits across multiple services, tables, and contexts simultaneously, hunt for coupling.

If an exception repeats, ask whether it is a hidden concept.

If an Aggregate balloons due to many use cases, revisit invariants and consistency boundaries.

If one context needs to understand too many details of another, inspect the Context Map and translation boundaries.

If a policy changes constantly while domain objects stay stable, extract the varying part into an explicit policy.

If a new state emerges and impacts many behaviors, model the lifecycle instead of adding a standalone flag.

The goal of DDD refactoring is making the model easier to explain in business language and easier to change as domain understanding deepens.

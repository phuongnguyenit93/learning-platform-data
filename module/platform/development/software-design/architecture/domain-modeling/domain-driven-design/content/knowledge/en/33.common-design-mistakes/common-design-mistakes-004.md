# Grouping Too Many Objects Into One Aggregate

In Domain-Driven Design, an aggregate is the consistency boundary of a cluster of domain objects. An aggregate has an aggregate root so that outsiders interact with its internal state and behavior according to explicit rules. Consequently, grouping many entities and value objects into one aggregate can make the model seem convenient at first, yet if that boundary is wider than the invariants that genuinely need protection, the system pays the price in heavy transactions, concurrency contention, large queries, and difficulty changing.

This topic belongs to the tactical design part of Domain-Driven Design. DDD's goal is to turn business understanding into a shared model and language between domain experts and the development team. In that context, an aggregate is not a structure meant to mirror the entire object tree of a business concept. An aggregate is a decision about a consistency boundary and state-mutation authority. A good aggregate helps the team know what must be protected in the same transaction, what can change independently, and what information should be exchanged via events or another integration mechanism.

## 1. Aggregates Exist to Protect Invariants

An invariant is a rule that must hold when the domain accepts a change. For example, a cancelled order must not transition to delivered; an order's total must match its line items and applicable pricing policies; a credit limit must not be exceeded if the business requires checking immediately when accepting a transaction.

An aggregate groups the data and behavior needed to enforce invariants sharing the same consistency boundary. The aggregate root is the entry point of that boundary. Clients should not arbitrarily mutate child entities by fetching child entities directly from a repository.

Conceptually:

```text
                    Aggregate
        +--------------------------------+
        | Aggregate Root                 |
        |                                |
        |  Entity / Value Object         |
        |  Entity / Value Object         |
        |  Entity / Value Object         |
        |                                |
        |  Invariants must hold          |
        +--------------------------------+
```

An important design question is:

> Which objects genuinely must be modified and checked together for a business action to be accepted?

If the answer involves only a small part of the object graph, putting the entire graph into one aggregate usually creates an overly broad boundary.

## 2. How Do Oversized Aggregates Emerge?

This mistake often begins with a natural object model in a developer's head. For instance, an `Order` has `Customer`, `Address`, `Product`, `Warehouse`, `Payment`, `Shipment`, `Discount`, and `OrderLine`. When using an ORM, creating associations between classes is very easy. From there, the team may build an aggregate containing all those relationships:

```text
Order
 ├── Customer
 ├── ShippingAddress
 ├── BillingAddress
 ├── OrderLine[*]
 │    └── Product
 ├── Payment[*]
 ├── Shipment[*]
 │    └── ShipmentItem[*]
 ├── Discount[*]
 └── Invoice
```

This object graph may be accurate in terms of data links, yet it does not prove all these objects belong inside the same consistency boundary.

`Product` may be referenced by many orders and managed by the catalog. `Payment` has its own lifecycle. `Shipment` may be handled by fulfillment. `Invoice` may belong to accounting. These objects may relate in business terms to `Order`, yet business relationships do not automatically make them members of the same aggregate.

An aggregate should be defined by behavior and invariants first, and only then decide reference relationships. Starting from database relationships or an object graph and turning the entire graph into an aggregate easily causes boundaries to bloat.

## 3. Signs an Aggregate Is Too Large

There is no absolute count of entities or attributes to declare an aggregate oversized. An aggregate with a few entities can still be too broad, whereas an aggregate with many value objects can be completely reasonable. The signs below are more useful than counting objects.

| Sign | What to Investigate |
|---|---|
| Every small change loads the whole graph | Is the entire graph truly needed for invariants? |
| Transactions frequently update unrelated parts | Do those parts have separate lifecycles and invariants? |
| Many requests mutate the same root | Is the root becoming a point of contention? |
| Concurrency conflicts occur frequently | Is the boundary too wide? |
| Repository returns a massive object graph | Are queries reflecting the wrong boundary? |
| Lazy loading triggers many queries | Does the aggregate hold too many associations? |
| A child entity has many independent use cases | Could that entity be its own aggregate? |
| A business change locks many records | Are transactions compensating for an overly broad boundary? |
| Aggregate tests require huge fixtures | Are too many invariants or responsibilities packed into one root? |
| Different teams must update different parts | Does the boundary reflect business ownership? |
| One aggregate knows too many policies | Do policies belong to other contexts or aggregates? |

These signs are not standalone proof. They are signals to revisit questions of invariants and transactions.

## 4. Relationship Does Not Mean Same Aggregate

One of the most common confusions is:

```text
A has a relationship with B
        ↓
A contains B
        ↓
A and B belong to the same aggregate
```

This chain of reasoning does not hold in every case.

For example, `OrderLine` needs to know `ProductId`, yet that does not mean `Product` must live inside `Order`:

```java
public final class OrderLine {
    private final ProductId productId;
    private Quantity quantity;
    private Money unitPrice;

    public void changeQuantity(Quantity newQuantity) {
        this.quantity = newQuantity;
    }
}
```

`Order` can protect the invariants of its order lines:

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();

    public void addLine(ProductId productId, Quantity quantity, Money unitPrice) {
        // enforce Order's own invariants
        lines.add(new OrderLine(productId, quantity, unitPrice));
    }
}
```

Detailed `Product` information can be accessed via an application service or an appropriate domain service when the business needs it. Referencing by identity avoids turning the entire catalog into part of `Order`'s transaction boundary.

## 5. Boundaries Should Follow Invariants, Not Data Structure

Start from business behaviors rather than tables.

For instance, the business may state:

1. When placing an order, the system must ensure the order has at least one line item.
2. Each line's quantity must be greater than 0.
3. The order total must match accepted line items.
4. Once delivered, line items cannot be added.

These invariants can be protected inside the `Order` aggregate:

```text
Order
 ├── OrderLine*
 ├── Money / Quantity / Address
 └── order status

Invariants:
 - at least one line when submitted
 - valid quantity
 - status permits adding/editing lines
 - total amount matches lines
```

Meanwhile, shipping can have its own invariants:

```text
Shipment
 ├── ShipmentItem*
 └── shipment status

Invariants:
 - seal shipment only when eligible
 - do not edit completed shipment
 - shipment status transitions follow workflow
```

If `Order` and `Shipment` can change independently, putting `Shipment` inside `Order` merely for convenient access makes the boundary wider than consistency requires.

## 6. Large Aggregates Increase Transaction Cost

When an aggregate holds many objects, a simple command may have to read and write a lot of data.

For example:

```text
UpdateOrderAddress
        |
        v
Load Order
        |
        +--> Customer
        +--> OrderLine x 80
        +--> Product x 80
        +--> Shipment
        +--> Payment
        +--> Invoice
        |
        v
Validate
        |
        v
Save entire aggregate
```

If only the shipping address changes, loading and syncing the entire graph may add no business value. It increases I/O, transaction hold time, and the amount of data validated.

Cost can be viewed through a simple mental model:

```text
Transaction cost
    ≈ load cost
    + validation cost
    + persistence cost
    + lock duration
    + serialization cost
```

This is not an exact quantitative formula. It is a way of thinking to see that a wide boundary simultaneously impacts multiple parts of the system.

## 7. Large Aggregates Increase Contention

Concurrency is an important reason to limit aggregate size.

Suppose multiple requests update different parts concurrently:

```text
Request A: update shipping address
Request B: confirm payment
Request C: add order line
Request D: update shipment
             |
             v
         Order aggregate
```

If every operation must modify the same aggregate root, they contend on the same version:

```text
Order version = 41

        A reads 41
        B reads 41
        C reads 41

        A writes 42
        B -> conflict
        C -> conflict
```

Optimistic locking detects conflicts, yet does not remove the root cause. When the boundary is too wide, operations that could be independent become competitors on the same transaction boundary.

Smaller aggregates allow independent changes to have separate versions and transactions:

```text
Order aggregate       Shipment aggregate       Payment aggregate
version 41            version 17               version 8
     |                      |                       |
  order change          shipment change        payment change
```

This is only appropriate when the domain allows those states to change independently. If an invariant genuinely requires atomicity across them, splitting aggregates must be reconsidered.

## 8. Large Aggregates Blur Ownership

DDD uses models to express business responsibility. If an aggregate contains `Order`, `Payment`, `Shipment`, and `Invoice`, it is hard to answer:

- Who owns payment rules?
- Who decides whether a shipment can be created?
- Who decides when an invoice is issued?
- Who is allowed to change payment status?
- Which rules belong to Order and which belong to Billing?

When ownership is blurred, the domain model easily turns into one large object manager. The root becomes a receiver of every command and knower of every policy.

Clearer boundaries can produce models with distinct responsibilities:

```text
Ordering
  └── Order aggregate

Billing
  └── Payment aggregate

Fulfillment
  └── Shipment aggregate

Accounting
  └── Invoice aggregate
```

Aggregates can still relate via domain events or application orchestration:

```text
OrderSubmitted
      |
      +----> Payment workflow
      |
      +----> Fulfillment workflow
      |
      +----> Notification
```

Each step can have a transaction boundary suited to its invariants.

## 9. Do Not Split Aggregates Merely to Make Them Small

Conversely, mechanically splitting aggregates also creates problems. If two objects must always change together to protect a strong invariant, separating them can leave the invariant unprotected within a single transaction.

For example, the business requires:

> When confirming a money transfer, the account balance and transaction status must change atomically within the same consistency boundary.

If the model splits `AccountBalance` and `Transfer` into two aggregates merely because each object looks independent, the system must deal with intermediate states:

```text
Transfer = COMPLETED
Balance  = OLD
```

If this state violates a business invariant, the boundary was split too aggressively.

Therefore, the goal is finding a boundary just large enough to protect invariants. There is no rule that smaller aggregates are always better.

## 10. An Aggregate Should Have One Clear Root

The aggregate root is the aggregate's identity and entry point. Internal objects should not be mutated arbitrarily from outside.

For example:

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();

    public void removeLine(ProductId productId) {
        ensureEditable();
        lines.removeIf(line -> line.productId().equals(productId));
        ensureOrderRules();
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    private void ensureEditable() {
        // invariant
    }

    private void ensureOrderRules() {
        // invariant
    }
}
```

Clients invoke behavior on the root:

```java
order.removeLine(productId);
```

rather than:

```java
order.getLines().get(0).setQuantity(...);
```

The key point is that the root controls necessary changes so invariants cannot be broken.

## 11. Repositories Should Not Turn Into Loaders of the Entire Graph

An aggregate's repository is responsible for loading and saving the aggregate according to the chosen boundary.

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

If `findById()` must always join dozens of tables because the aggregate encompasses the entire graph, the repository reflects a boundary that may be too large.

Repositories should not be designed merely to make ORM mapping easy. The domain model dictates the boundary; persistence mapping must serve that boundary.

In real systems, an aggregate may be stored across multiple tables. That is fine if those tables serve one consistency boundary. Problems arise when the persistence model forces objects with independent lifecycles into the same transaction.

## 12. ORMs Can Hide the True Size of an Aggregate

Features like lazy loading, cascading, and dirty checking make large aggregates look effortless to use:

```java
order.getShipment().getItems().add(item);
repository.save(order);
```

The source code may look concise, yet runtime cost can be large:

```text
save(order)
   |
   +--> dirty checking
   +--> load lazy collection
   +--> cascade
   +--> update many rows
   +--> flush
```

Therefore, when evaluating an aggregate, also observe runtime behavior: generated SQL, rows read/written, transaction duration, locks, and conflict rate. A small-looking object graph in code is not necessarily a small aggregate in the database.

## 13. Example: An Oversized Order Aggregate

Suppose a sales system begins with this model:

```text
Order
 ├── Customer
 ├── Address
 ├── OrderLine[*]
 │    └── Product
 ├── Payment
 ├── Shipment
 │    └── Warehouse
 └── Invoice
```

The `ChangeShippingAddress` use case only needs:

```text
Order
 └── ShippingAddress
```

Yet if the entire object graph is one aggregate, the repository may have to load lots of data.

After analyzing invariants, the team may define:

```text
Order
 ├── OrderLine*
 └── ShippingAddress

Payment
 └── PaymentTransaction*

Shipment
 └── ShipmentItem*

Invoice
 └── InvoiceLine*
```

`OrderLine` references `ProductId` instead of holding the full `Product` aggregate. `Shipment` receives needed details via command or event. `Invoice` is created by the accounting workflow.

Event example:

```text
OrderSubmitted
      |
      +--> Payment process
      |
      +--> Shipment process
      |
      +--> Invoice process
```

Each consumer can persist its own state and protect its own invariants.

## 14. When Should You Reference by Identity?

Referencing another aggregate by identity is a common technique to keep boundaries clear:

```java
public record ProductId(UUID value) {}

public final class OrderLine {
    private final ProductId productId;
    private Money price;
    private Quantity quantity;
}
```

Instead of:

```java
public final class OrderLine {
    private Product product;
    private Quantity quantity;
}
```

Choosing identity is especially helpful when `Product` has its own lifecycle or lives in another context.

However, identity references are not an absolute rule. If a value object or entity genuinely belongs to the same boundary and the root's invariants require that data, it can remain inside the aggregate.

## 15. When Can You Use a Domain Service?

Some business operations involve multiple aggregates without warranting placing all those aggregates inside one large aggregate. For example, a credit limit decision may require data from `Customer`, `Account`, and `RiskProfile`.

You can structure it as:

```text
Application Service
       |
       +--> CustomerRepository
       +--> AccountRepository
       +--> RiskPolicy
       |
       v
   CreditDecision
```

A domain service fits when logic is important to the business yet does not naturally belong to a single entity or aggregate.

This lets aggregates keep separate boundaries while business rules remain clearly expressed.

## 16. Domain Events Help Decouple Changes That Do Not Need Atomicity

Suppose after `Order` is submitted, the system needs to:

- create a shipment;
- initiate payment;
- send an email;
- update a read model.

Not all of these operations need to occur in the same transaction as `Order`.

You can emit:

```text
Order.submit()
    |
    +--> OrderSubmitted
              |
              +--> Payment
              +--> Shipment
              +--> Notification
              +--> Read model
```

The critical condition is that the domain accepts eventual consistency for those steps. If an invariant requires an immediate result within the same transaction, event-driven coordination cannot be used merely to shrink the aggregate.

## 17. An Oversized Aggregate Is Often a Sign of Transaction-Centric Design

If the development team starts from the question:

> How do we commit every related change in a single transaction?

it easily leads to packing everything into one aggregate.

DDD requires asking further:

> Which rules genuinely require atomicity?

These two questions produce different results.

For example:

```text
Business relationship:
Order -> Payment -> Shipment -> Invoice

Does not automatically imply:
One aggregate
```

Instead:

```text
Business relationship
        |
        v
Analyze invariants
        |
        v
Determine atomicity
        |
        v
Define aggregate boundaries
```

## 18. Measuring Aggregate Size by Behavior

Instead of setting rules like "an aggregate must have at most N entities", track metrics:

| Metric | Meaning |
|---|---|
| Average entities/value objects loaded | Command read cost |
| Number of rows updated | Write scope |
| Transaction duration | Consistency/lock hold time |
| Optimistic lock conflicts | Contention level |
| Other aggregates read | Use case complexity |
| Invariants checked | Root responsibility density |
| Use cases touching the root | Change concentration |
| Lazy loading frequency | Likelihood of unintended graph expansion |
| Retry rate due to conflicts | Concurrency cost |

These figures help the team make decisions based on actual system behavior.

## 19. A Use Case Is a Good Test for Boundaries

Take a concrete command:

```text
ChangeOrderShippingAddress
```

Ask step by step:

1. Which objects must change?
2. Which invariants must be checked?
3. What data is needed to check those invariants?
4. What data is only read for display?
5. Which changes must be atomic?
6. Which changes can happen afterward?

If the answer is:

```text
Change Address
Check Order status
Commit Order
```

then loading `Payment`, `Shipment`, `Invoice`, and the entire `Product` graph should be reconsidered.

## 20. Process for Refactoring an Oversized Aggregate

When suspecting an aggregate is too large, do not split classes immediately. Follow these steps:

### Step 1: List Use Cases

Write down actual commands:

```text
SubmitOrder
ChangeOrderAddress
AddOrderLine
CapturePayment
CreateShipment
IssueInvoice
```

### Step 2: List Invariants

For example:

```text
Order:
 - cannot add line after shipped
 - quantity > 0

Payment:
 - cannot capture more than authorized amount

Shipment:
 - cannot ship before valid status
```

### Step 3: Assign Invariants to Owners

Each invariant should have a clear place protecting it.

### Step 4: Determine Atomicity

Mark:

```text
[SAME TX] must change together
[SEPARATE] can be handled independently
[EVENTUAL] eventual consistency accepted
```

### Step 5: Identify Identity Boundaries

Objects with separate lifecycles, separate identities, and separate invariants are candidates for separate aggregates.

### Step 6: Replace Object References with Identities Where Appropriate

```java
ProductId
CustomerId
ShipmentId
PaymentId
```

### Step 7: Move Orchestration to the Application Layer

If a use case spans multiple aggregates:

```text
Application Service
   |
   +--> OrderRepository
   +--> PaymentRepository
   +--> ShipmentRepository
```

The application service orchestrates the use case; each aggregate still protects its own invariants.

### Step 8: Re-run Key Use Cases

Verify both behavior and runtime cost. Refactoring only succeeds when the new boundaries still protect the business and reduce the problems caused by the old boundary.

## 21. Before-and-After Java Example

An overly broad design might start as:

```java
public final class Order {
    private Customer customer;
    private List<OrderLine> lines;
    private Payment payment;
    private Shipment shipment;
    private Invoice invoice;

    public void changeShippingAddress(Address address) {
        shipment.changeAddress(address);
    }
}
```

Here `Order` drives the state of several different lifecycles.

A design with clearer boundaries:

```java
public final class Order {
    private final OrderId id;
    private Address shippingAddress;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public void changeShippingAddress(Address address) {
        if (!status.allowsAddressChange()) {
            throw new DomainException("Order does not allow address change");
        }
        this.shippingAddress = address;
    }
}
```

Payment:

```java
public final class Payment {
    private final PaymentId id;
    private final OrderId orderId;
    private PaymentStatus status;

    public void capture() {
        if (!status.canCapture()) {
            throw new DomainException("Payment cannot be captured");
        }
        status = PaymentStatus.CAPTURED;
    }
}
```

Shipment:

```java
public final class Shipment {
    private final ShipmentId id;
    private final OrderId orderId;
    private ShipmentStatus status;

    public void dispatch() {
        if (!status.canDispatch()) {
            throw new DomainException("Shipment cannot be dispatched");
        }
        status = ShipmentStatus.DISPATCHED;
    }
}
```

All three aggregates can use `OrderId` to link in business terms without requiring one huge object graph.

## 22. Splitting Aggregates Can Change Transaction Handling

After refactoring, a use case may become:

```text
Command
  |
  v
Application Service
  |
  +--> Order.submit()
  |       |
  |       +--> transaction 1
  |
  +--> publish OrderSubmitted
          |
          +--> Payment workflow
          +--> Shipment workflow
```

This is a significant architectural change. The development team must clearly establish:

- which state is the source of truth;
- which events are published;
- whether consumers can reprocess;
- where idempotency is needed;
- how failures between steps are handled;
- whether the business accepts eventual consistency.

Smaller aggregates do not automatically solve these questions. They only establish boundaries so these questions can be answered more clearly.

## 23. Common Refactoring Mistakes

### Splitting by Database Table

Each table becomes an aggregate merely because it has a primary key. This ignores business invariants.

### Splitting by Class

Every entity becomes an aggregate just to make objects small. As a result, many invariants must move into external services.

### Splitting Just to Reduce Queries

An aggregate is split solely because a query is slow, even though invariants genuinely require atomicity. Performance may improve while correctness drops.

### Grouping by Most Convenient Transaction

All objects are lumped together to have a single `save()`. This lets persistence transactions dictate domain boundaries.

### Using Events for Every Relationship

Some strong invariants are turned into eventual consistency merely to avoid a large aggregate. This is a business change that must be explicitly accepted.

## 24. Aggregate Boundaries and Bounded Contexts

An aggregate is a tactical boundary inside one domain model. A bounded context is the boundary of a specific model and language. The two concepts are related yet distinct.

For example:

```text
Ordering Context
  └── Order aggregate

Billing Context
  └── Invoice aggregate
  └── Payment aggregate

Fulfillment Context
  └── Shipment aggregate
```

The same word "Order" or "Customer" can carry different meanings across contexts. Therefore, trying to build one giant aggregate shared across the whole system is often a sign the model is crossing a bounded context boundary.

## 25. Aggregate Boundaries and Ubiquitous Language

When defining aggregates, use the domain expert's language.

If the expert says:

> "The order is confirmed first, then the billing department processes the transaction."

that statement suggests two responsibilities that may have different lifecycles.

If the expert says:

> "During confirmation, the total amount and line items must be checked together."

that is a strong signal for an invariant within the same boundary.

Aggregate boundaries should therefore originate from behaviors and rules understood by domain experts, then be verified via transactions and concurrency.

## 26. A Practical Heuristic

You can use the following sequence of questions in a design session:

```text
1. Which invariants does this root protect?
             |
             v
2. Which data do the invariants need?
             |
             v
3. Which data must change atomically?
             |
             v
4. Which parts have separate lifecycles?
             |
             v
5. Which parts have separate concurrency?
             |
             v
6. Is the current boundary too broad?
```

If an object is kept inside an aggregate only because "it has a relationship" or "ORM maps it that way", that is a weak reason. If the object is necessary to protect invariants and must change atomically, that is a stronger reason.

## 27. Aggregate Review Checklist

Before accepting an aggregate, the development team can ask:

- Does the root have clear invariants?
- Does every internal entity participate in protecting the root's invariants?
- Does any entity have an independent lifecycle?
- Is any entity frequently updated by other use cases?
- Must a small command load most of the aggregate?
- Do transactions hold locks for too long?
- Are optimistic locking conflicts high?
- Does the aggregate reference other aggregates by identity where appropriate?
- Must the repository load a large graph just to handle a small command?
- Is logic from another bounded context being pulled in?
- Do related changes genuinely require atomicity?
- If the aggregate is split, does the domain accept eventual consistency?
- Can events or application services orchestrate the rest?

If many answers indicate parts have separate lifecycles and invariants, the boundary should be re-evaluated.

## 28. Example Decision Table

| Scenario | Same Aggregate? | Reason |
|---|---:|---|
| Two entities must change in the same transaction to preserve an invariant | Possibly | Atomicity is a domain requirement |
| Entity is only read for display | Usually no | No need to place inside the consistency boundary |
| Entity has its own lifecycle | Usually no | Has a separate change boundary |
| Entity belongs to another bounded context | Usually no | Different model boundary |
| Two entities are linked only by identity | Can split | Relationship does not mandate same aggregate |
| Stored together in one table | Insufficient evidence | Persistence model does not decide domain boundary |
| Modified together in one use case | Insufficient evidence | Use case can orchestrate multiple aggregates |
| Must share a version to protect an invariant | Possibly | Needs atomicity analysis |

The word "possibly" in the table is intentional. Aggregate boundaries are domain decisions, not mechanical rules.

## 29. How to Evaluate After Refactoring

After splitting an aggregate, evaluate at least four outcome groups:

```text
Correctness
  ├── invariants remain protected
  └── error states are handled properly

Performance
  ├── loaded data reduced
  ├── shorter transactions
  └── more reasonable queries/locks

Concurrency
  ├── conflicts reduced
  └── retries reduced

Maintainability
  ├── clearer ownership
  ├── easier-to-understand use cases
  └── model uses proper ubiquitous language
```

A successful refactoring must improve boundaries without losing business rules.

## 30. Conclusion

The mistake of grouping too many objects into one aggregate usually stems from equating an object graph, data relationships, or transaction convenience with a consistency boundary. In DDD, an aggregate is defined by invariants, atomicity, and domain change control.

When an aggregate is too large, transactions can become heavy, concurrency conflicts rise, repositories must load huge graphs, and business ownership blurs. The remedy is returning to use cases, identifying invariants, identifying the data needed to protect invariants, analyzing atomicity, and finding independent lifecycles. Parts that can change independently can become separate aggregates linked by identity, application orchestration, or domain events depending on consistency needs.

A good aggregate is not the one with the fewest classes. It is an aggregate whose boundary is clear enough to protect required invariants, small enough to avoid unnecessary contention, and close enough to business language that the development team can understand and evolve the model safely.

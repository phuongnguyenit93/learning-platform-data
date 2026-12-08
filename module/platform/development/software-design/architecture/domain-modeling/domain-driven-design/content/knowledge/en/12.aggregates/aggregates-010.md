# Identifying Overly Large Aggregates or Table-Driven Boundaries

In Domain-Driven Design (DDD), an Aggregate defines a consistency boundary for domain objects that must be protected together. Aggregates make the answer to an important business question clear: **when an action occurs, which rules must always hold true immediately after that action?**

Two common mistakes when designing Aggregates are bundling too many objects into one oversized aggregate and splitting aggregates around database table structures. An overly large aggregate forces unrelated behaviors to load, lock, and update together. Table-driven boundaries slice the domain model according to storage layout: each table gets its own repository or transaction, while the business rules that genuinely need protection end up scattered.

A good Aggregate is not determined by the number of tables, number of classes, or depth of object relationships. Boundaries must derive from business invariants, lifecycles, behaviors, and use-case consistency needs. This lesson shows how to spot both flawed designs, find proper boundaries, and validate them against real scenarios.

In `DOMAIN_DRIVEN_DESIGN`, Aggregate is part of tactical design alongside Entity, Value Object, Repository, and Domain Event. The aggregate root controls access and internal state mutations; Repositories save and load aggregate roots; meaningful changes can produce domain events so other aggregates react appropriately.

## 1. An Aggregate Is a Business Consistency Boundary

### 1.1. What Does an Aggregate Contain?

An aggregate is a cluster of domain objects treated as a unit when applying consistency rules. Each aggregate has an **Aggregate Root**, the entity that external callers are permitted to reference and use to request changes to the aggregate.

For example, `Order` can be the aggregate root containing `OrderLine`s:

```text
Order (Aggregate Root)
  ├── OrderId
  ├── OrderStatus
  ├── OrderLine
  │     ├── ProductId
  │     ├── Quantity
  │     └── UnitPrice
  └── OrderLine
        ├── ProductId
        ├── Quantity
        └── UnitPrice
```

Customers request adding or removing a line through `Order` behaviors. External callers do not edit `OrderLine` on their own to bypass rules like "a confirmed order cannot add lines" or "quantity must be greater than zero."

An aggregate root does not have to be a large object. It is the control point for changes requiring protection. Child objects can be entities or value objects depending on whether they have separate identity and lifecycles.

### 1.2. Which Invariants Does an Aggregate Protect?

An **invariant** is a condition that must always hold true for the model after a business operation completes. Examples:

- Every order line's quantity must be greater than zero.
- A confirmed order must not edit locked-in prices under sales policy.
- The order total must stay consistent with order lines and accepted adjustments.
- An order in cancelled status cannot be confirmed.

These conditions can be protected inside the `Order` aggregate if they depend solely on order data and must be guaranteed immediately within the same change.

Conversely, the rule "total reservations of a SKU at a warehouse do not exceed allocatable stock" typically belongs to an `Inventory` aggregate or model, because that is inventory management's responsibility. `Order` should not copy all inventory data into the aggregate just to check this rule.

### 1.3. An Aggregate Is a Logical Transaction Boundary, Not an Object Diagram

In DDD, an aggregate is typically viewed as a consistency boundary and unit of update within a business transaction. This means a command should modify one aggregate root in a way that protects its invariants.

One aggregate can be persisted across multiple relational tables. Conversely, one table does not automatically correspond to one aggregate. Aggregate boundaries concern business consistency, whereas tables concern how data is organized in persistence.

Do not interpret the guideline "each transaction updates only one aggregate" as an absolute physical law for every system. Some applications still wrap multiple aggregates in a database transaction for specific requirements. However, if multiple aggregates continually need to update together to uphold an invariant, that signals boundaries or rule expression should be reviewed. The design goal is keeping strong invariants where they can be protected directly and making cross-aggregate coordination explicit.

## 2. Identifying Overly Large Aggregates

An aggregate is large not merely because it has many attributes or rows of data. Problems arise when boundaries group objects that do not need to share a consistency rule, driving up load, update, lock, and coordination costs.

### 2.1. Signs in Business Scope

An aggregate may be too large if:

- It contains groups of objects with different purposes or lifecycles.
- Many unrelated behaviors must pass through the same root.
- Internal parts frequently change independently.
- Business experts describe those parts as separate capabilities or decisions.
- Most use cases touch only a small slice of the aggregate.
- A change in one part forces another part to load or update despite having no dependent rules.

For example, a `Customer` aggregate holding personal profile, all orders, all payment transactions, support history, loyalty points, and shipping addresses can become huge. These parts have different lifecycles, rates of change, and rules. Customer may be an entity in one context; orders, payments, and loyalty points may belong to separate aggregates or bounded contexts.

### 2.2. Signs in Performance and Data Loading

Pay attention when:

- Every aggregate load fetches hundreds or thousands of child objects even though the use case needs only a few fields.
- Collections grow unbounded over time, such as one customer holding an entire lifetime of order history inside one aggregate.
- Saving a small change forces an ORM to load and synchronize a massive object graph.
- Transactions hold locks for a long time because they read and update unrelated parts.
- Many concurrent requests contend on the same aggregate root.
- An aggregate becomes a write hotspot because multiple teams update different parts of it.

A large object count is a signal to investigate, not sufficient proof to split. An aggregate may contain many order lines if those lines genuinely participate in order-level invariants. Conversely, an aggregate with only a few objects can still be too large if those objects belong to independent lifecycles.

### 2.3. Signs in Concurrency and Update Conflicts

Suppose a `Customer` aggregate holds both contact details and loyalty points. Customer support updates a phone number while the loyalty system updates points. If both operations save against the same aggregate version, they can trigger optimistic locking conflicts even though the behaviors are unrelated.

This signals the boundary may be bundling too many responsibilities. Ask:

- Do both operations need to read the exact same state to make their decision?
- Does any invariant require them to commit together?
- If one operation fails, must the other roll back with it?
- Does the update conflict reflect real business contention, or merely an overly broad aggregate?

If two business-independent operations frequently contend on locks, splitting the aggregate or adjusting storage may be needed.

### 2.4. Signs in Rules and Responsibilities

An aggregate may be too large if the root must know too many policies outside the same concept. For instance, `Order` calculates promotional pricing, decides inventory allocation, manages payments, plans delivery routes, and handles warranty claims. The root is turning into a "god object" rather than protecting one consistency boundary.

Check for signs:

- Root methods must call multiple external systems to complete a single change.
- The root holds multiple status flags for independent workflows.
- Rules apply only within different departments or at different times.
- Changing one policy forces unrelated parts of the aggregate to change.
- The root needs to know internal details of several other bounded contexts.

An aggregate root can coordinate a domain behavior within its scope, but should not become the home for every bit of logic across an entire business workflow.

## 3. Identifying Boundaries Split by Database Tables

Table-driven design usually starts from a schema or ERD: each table becomes a class, each class gets its own repository, and foreign-key relationships become object relationships. This can suit simple CRUD, yet easily loses behavioral boundaries when the business has complex rules.

### 3.1. Signs of "One Table Equals One Aggregate"

Be suspicious of this split if:

- Every table has its own CRUD repository and service with no clear business behavior.
- Callers directly update child tables without going through an aggregate root.
- A rule must hold across multiple tables, yet nowhere enforces it.
- Update operations routinely open manual transactions across multiple repositories.
- Class names and APIs mirror column or table names instead of business language.
- Foreign-key relationships are turned into unrestricted bidirectional object references.
- The model cannot explain why a change is allowed or rejected.

For example, there are tables `orders` and `order_lines`. If `OrderLineRepository.updateQuantity()` permits editing quantity directly, it can bypass `Order`'s rule that confirmed orders cannot change. Splitting classes by table accidentally splits one business rule across two places.

### 3.2. Tables Are Not Consistency Boundaries

One `Order` aggregate can be persisted across multiple tables:

```text
Order Aggregate
  ├── orders
  ├── order_lines
  ├── order_adjustments
  └── delivery_snapshot
```

These tables are merely how parts of the same aggregate are stored. The repository loads and saves the `Order` root; the application does not need to expose public repositories for each child table.

Conversely, two different aggregates may reside in one physical table under certain persistence designs, such as a shared table for multiple record types or inheritance strategies. That does not merge them into one aggregate. Storage layout does not determine model boundaries.

### 3.3. ERDs Are Useful but Answer Different Questions

An ERD helps understand data structures, keys, relationships, and storage constraints. It does not on its own tell you:

- Who has authority to change data?
- Which behaviors are valid?
- Which values must be immediately consistent?
- When an action fails, which parts must roll back?
- Which objects have independent lifecycles?
- Which rules belong to which bounded context?

Use ERDs as evidence of existing persistence, then cross-check against use cases and invariants. Never deduce Aggregates directly from table counts or foreign-key directions.

## 4. Finding Boundaries from Invariants and Use Cases

### 4.1. Start with Behavior, Not Classes

Pick a concrete use case and write down:

1. Who requests the action?
2. Which business object is modified?
3. Which conditions must be true before changing?
4. Which data must be checked together?
5. After the action succeeds, which invariants must hold?
6. If a condition fails, what is the business outcome?

Then identify the dataset that must be protected atomically to uphold those invariants. That is the candidate aggregate boundary.

Example use case `AddOrderLine`:

- Order must currently be in an editable status.
- Product and quantity must be valid.
- Accepted price must be valid per policy.
- New order line must be added to the order.
- Total amount must be calculated consistently per order rules.

If all these conditions must be checked and updated as a single unit, `Order` is the sensible aggregate root controlling the add-line behavior.

### 4.2. Distinguish Strong Invariants from Eventually Consistent Rules

Not all related data must sit in the same aggregate. Distinguish:

- **Strong invariant:** must hold immediately after the aggregate's transaction. For instance, a confirmed order cannot add lines.
- **Cross-aggregate coordination rule:** requires multiple aggregates to participate yet can be orchestrated via workflows, domain events, or sagas. For instance, after an order is confirmed, Inventory creates a reservation and Payment collects funds.
- **Reference information:** used for display or decision support without needing to sit in the same transaction. For instance, current display name of a product.
- **Point-in-time snapshot:** data copied deliberately to protect history. For instance, product name and unit price at order placement.

A helpful rule is keeping data that must be checked together to protect strong invariants inside the same aggregate; other data is referenced by ID or obtained via contracts.

### 4.3. An Aggregate Should Not Pull Along an Entire Object Graph

Direct object references can cause the model to load entire data graphs. For relationships between two aggregates, usually hold the other aggregate's ID:

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
}
```

`Order` knows which `CustomerId` it belongs to without needing to hold the entire `Customer` object. When customer details are needed, the application service can query the appropriate context or repository through a separate use case.

Referencing by ID sharpens boundaries, reduces data loading, and prevents one aggregate from accidentally mutating another aggregate's state.

## 5. Example: From an Oversized Order Aggregate to Proper Boundaries

### 5.1. An Overly Broad Initial Design

Suppose a retail application has an `Order` aggregate containing:

- Order details and order lines.
- Full inventory counts by SKU and warehouse.
- Payment attempts, transactions, and refunds.
- Shipments, delivery attempts, and transit history.
- Customer profile, current addresses, and loyalty points.
- Warranty claims and repair history.

Every time an order is loaded, the system may pull massive data. When updating a customer's phone number, Order's version can collide with a process updating shipment status. When Inventory adjusts stock, the Order aggregate could be modified even though order contents never changed.

The problem is not the number of tables, but that lifecycles and rules that do not need protection in a single transaction were lumped together.

### 5.2. Finding Invariants per Responsibility

| Data Group | Key Invariant or Decision | Ownership Candidate |
|---|---|---|
| Order and order lines | Order status, quantities, locked prices, edit conditions | Order Aggregate |
| Stock counts and reservations | Do not allocate beyond committable stock | Inventory Aggregate |
| Payment transactions | A transaction has its own status and identity; no duplicate captures | Payment Aggregate |
| Picking and delivery | Fulfillment runs, parcels, delivery status | Fulfillment/Shipment Aggregate |
| Customer profile | Customer info and profile-update rules | Customer Aggregate |
| Warranty | Eligibility conditions and warranty claim decisions | Warranty Claim Aggregate |

The names above are illustrative candidates. Real scopes must be confirmed against the organization's bounded contexts, use cases, and language.

### 5.3. Design After Separating Boundaries

```mermaid
flowchart TD
    O[Order Aggregate]
    I[Inventory Aggregate]
    P[Payment Aggregate]
    F[Fulfillment / Shipment Aggregate]
    C[Customer Aggregate]
    W[Warranty Claim Aggregate]

    O -->|CustomerId| C
    O -->|Reservation request| I
    O -->|Payment request| P
    O -->|Fulfillment request| F
    F -->|Delivery status| O
    P -->|Payment result| O
    I -->|Reservation result| O
    O -->|Confirmed order details| W
```

The diagram depicts coordination relationships at a high level. Each arrow requires an explicit contract or behavior; it does not mean all aggregates are loaded into one object graph or updated in a single database transaction.

### 5.4. Cross-Aggregate Workflow

An order confirmation use case might proceed as follows:

1. `Order` checks internal state and conditions, then records that the order is ready to confirm or issues a reservation request per the workflow.
2. `Inventory` checks inventory invariants and creates a reservation if valid.
3. `Payment` processes the payment transaction according to its contract.
4. `Order` receives the necessary outcomes and transitions state per policy.
5. `Fulfillment` begins fulfilling the order upon receiving appropriate confirmation details.

Ordering and compensation depend on actual policy. If payment succeeds while order confirmation fails, a refund or reconciliation workflow is required. If reservation succeeds while the customer fails to pay, the reservation must be released upon expiration. Such coordination is usually orchestrated by application services, process managers, or sagas—not by stuffing every aggregate into `Order`.

## 6. Example: Table-Based Splitting Breaking Invariants

### 6.1. Table-Based Approach

Suppose the system has:

```text
orders
  id
  status

order_lines
  id
  order_id
  product_id
  quantity
  unit_price
```

The development team creates `OrderRepository` and `OrderLineRepository`. The quantity-update API calls `OrderLineRepository` directly:

```java
orderLineRepository.updateQuantity(lineId, newQuantity);
```

If the order is already confirmed, this operation can still succeed because the repository merely updates the `order_lines` table. The rule "a confirmed order cannot modify order lines" has nowhere protecting it.

### 6.2. Aggregate-Based Approach

Instead, the application loads the root and invokes behavior:

```java
Order order = orderRepository.findById(orderId)
    .orElseThrow(OrderNotFound::new);

order.changeLineQuantity(lineId, newQuantity);
orderRepository.save(order);
```

The aggregate root checks status, quantity, and related rules. The repository may still persist data into both `orders` and `order_lines` tables, yet external code works solely with the `Order` aggregate.

```java
public void changeLineQuantity(OrderLineId lineId, Quantity quantity) {
    if (!status.allowsEditing()) {
        throw new OrderCannotBeEdited(id, status);
    }

    OrderLine line = findLine(lineId);
    line.changeQuantity(quantity);
    recalculateTotals();
}
```

This illustrative snippet shows line-change behavior placed under the root's control. `OrderLine` can still have internal behavior, while external callers never bypass the aggregate root.

### 6.3. No Need for a Public Repository per Child Table

An aggregate's repository typically works with the root:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

The persistence adapter is responsible for mapping the root and its components to tables. Do not create `OrderLineRepository` merely because an `order_lines` table exists. If optimized reporting queries or list screens are needed, use a dedicated query/read model without turning it into a write path that bypasses the aggregate.

## 7. Do Not Split Aggregates Merely Because of Large Data

### 7.1. Unbounded Collections Need a Separate Strategy

An order might contain thousands of lines in exceptional cases. If the business must protect totals, quantities, and status across lines immediately, splitting every line into its own aggregate can make invariants hard to enforce.

However, unboundedly growing collections such as activity history, logs, events, or transaction history generally do not belong inside the primary aggregate. They can be stored as separate entities/aggregates, event stores, or read models depending on needs.

Ask:

- Must the collection be loaded to execute most root behaviors?
- Does each element have its own lifecycle or status?
- Must all elements update together to preserve an invariant?
- Can history be paginated or queried separately?
- Is there a natural business bound on element count?

### 7.2. Snapshots and ID References

An aggregate can store snapshots of data from another aggregate if history must be preserved. For example, `OrderLine` stores product name and unit price at order placement. This is not a copy of the entire `Product` aggregate; it is a snapshot meaningful to the order's commitment.

If you only need to know which product was ordered, use `ProductId`. If current product details must be displayed, query Product Catalog separately. If you must prove which name and price the customer bought at transaction time, store a snapshot in Order.

### 7.3. Do Not Create Overly Small Aggregates

Splitting every table into its own aggregate can also create too many tiny aggregates. If two objects are always created, changed, and deleted together, and their invariants must be checked synchronously, they probably belong in the same aggregate.

For example, `OrderLine` generally cannot exist independently outside `Order`. If the business has no use cases managing order lines independently, turning each line into a separate aggregate adds references, transactions, and coordination bugs without delivering value.

## 8. Synchronizing Between Aggregates: Transactions, Events, and Sagas

### 8.1. Keep Local Invariants Inside One Aggregate

Invariants requiring immediate protection should reside in the aggregate owning the data. For instance, Inventory protects stock counts and reservations; Payment protects transaction states; Order protects order status and locked prices.

Do not let Order directly edit inventory quantities or payment status. Instead, send requests through application services or receive results via contracts.

### 8.2. Use Domain Events to Announce What Happened

When an aggregate changes successfully, it can record domain events:

- `OrderConfirmed`
- `ReservationCreated`
- `PaymentCaptured`
- `ShipmentDispatched`

Events should express what happened, not commands telling another context what to do. `ReserveStock` is a command; `StockReserved` is an event. Distinguishing the two keeps ownership and responsibilities clear.

### 8.3. Eventual Consistency Is a Deliberate Trade-Off

When multiple aggregates update via events, overall system state may not synchronize immediately. This is eventual consistency. It fits when the business tolerates a waiting window and has workflows for handling failed steps.

For example, after Order is created, Inventory can reserve stock asynchronously. While waiting, Order is in `AwaitingReservation`. Receiving `StockReserved` advances Order; receiving `ReservationRejected` can move Order to a state where the customer chooses an alternative.

Do not use eventual consistency if the business demands an immediate decision without accepting intermediate states. In that case, revisit aggregate boundaries, workflows, or suitable transaction mechanisms.

### 8.4. Sagas or Process Managers Coordinate Long Workflows

When a use case spans multiple aggregates over time and needs compensating actions, a saga/process manager can manage progress:

```mermaid
flowchart TD
    A[Order created] --> B[Request Inventory reservation]
    B --> C{Reservation succeeded?}
    C -->|No| X[Move Order to out-of-stock handling]
    C -->|Yes| D[Request Payment capture]
    D --> E{Payment succeeded?}
    E -->|Yes| F[Confirm Order and request Fulfillment]
    E -->|No| G[Request Inventory to release reservation]
    G --> H[Move Order to payment failed status]
```

This diagram illustrates only one policy. Real implementations must handle timeouts, retries, duplicate events, late results, and cases where a compensating step fails. A saga does not turn multiple aggregates into one big aggregate; it coordinates each aggregate's local transactions.

## 9. Validating Aggregate Boundaries with Practical Questions

For each candidate aggregate, check the following areas.

### 9.1. Invariant Check

- Can you list the invariants the root must protect?
- Does each invariant genuinely need to hold right after a single transaction?
- Does all data participating in an invariant sit inside the same aggregate?
- Is any rule enforced in multiple places or enforced nowhere?
- If a piece is split out, can you describe the eventual-consistency workflow replacing a shared transaction?

### 9.2. Lifecycle Check

- Are components created and ended together?
- Can a part continue existing after the aggregate root ends?
- Do external callers need direct references to that component?
- Is the component updated independently by its own use cases?

### 9.3. Access and Performance Check

- How much data does a use case typically load?
- Does any collection grow without bound?
- Do multiple independent operations contend on the same root?
- Do transactions run long or lock excessive data?
- Can read models serve queries without loading entire aggregates?

### 9.4. Persistence Boundary Check

- Was any repository created merely because a table exists?
- Does any write operation update a child table while bypassing the root?
- Is one aggregate persisted across multiple tables?
- Is the schema dictating domain object names and structure?
- Is query optimization being confused with write-behavior ownership?

### 9.5. Cross-Aggregate Collaboration Check

- Which aggregate owns each decision?
- Do relationships use IDs, snapshots, or object references?
- Which events or commands are exchanged?
- Are intermediate states and eventual consistency acceptable?
- Who orchestrates retries, timeouts, and compensating actions?

## 10. Process for Redesigning Aggregates

You can follow this iterative loop:

```mermaid
flowchart TD
    A[Pick use case and write behavior] --> B[List invariants and expected outcomes]
    B --> C[Group data needing immediate consistency]
    C --> D[Propose aggregate root and components]
    D --> E[Cross-check lifecycles and change frequency]
    E --> F[Check data load, concurrency, and transactions]
    F --> G{Are boundaries reasonable?}
    G -->|Too wide| H[Split parts with independent lifecycle/rules]
    G -->|Table-driven| I[Merge parts needing root protection]
    H --> J[Define ID references and events]
    I --> J
    J --> K[Test invariants and use cases]
    K --> L[Validate with business experts]
```

Execution steps:

1. Choose a specific business behavior instead of starting from a schema.
2. Write down invariants and pre/post-conditions of the action.
3. Group data that must be checked and updated together.
4. Select a root responsible for protecting those invariants.
5. Use IDs or snapshots to reference other aggregates.
6. Split cross-aggregate workflows into steps and events if eventual consistency is acceptable.
7. Cross-check against data load, concurrency conflicts, and transaction durations.
8. Write tests for valid behaviors, rejections, and concurrent cases.
9. Confirm terminology, rules, and exceptions with business experts.

Do not split aggregates merely to shrink line counts, nor merge aggregates merely to cut query counts. Solve the business problem first, then optimize persistence with appropriate queries, projections, batching, or caching.

## 11. Test Examples to Detect Wrong Boundaries

### 11.1. Testing Root Protection of Order Lines

```java
@Test
void cannotChangeLineAfterOrderIsConfirmed() {
    Order order = anOrderWithOneLine();
    order.confirm();

    assertThrows(OrderCannotBeEdited.class,
        () -> order.changeLineQuantity(
            order.firstLineId(), Quantity.of(3)
        ));
}
```

This test cannot be guaranteed if the application updates `order_lines` directly through a separate repository without checking root status.

### 11.2. Testing Inventory Invariants

```java
@Test
void cannotReserveMoreThanAvailableQuantity() {
    InventoryItem item = inventoryItemWithAvailable(5);

    assertThrows(InsufficientStock.class,
        () -> item.reserve(Quantity.of(6)));
}
```

Order does not need to load the entire `InventoryItem` and edit quantities itself. It sends a reservation request and handles the outcome from Inventory.

### 11.3. Testing Independent Updates

If customer contact details and loyalty points belong to two separate aggregates, updating a phone number should not change the Loyalty Account's version unless a business rule requires it. Integration tests can verify both behaviors are independent and produce no false conflicts.

### 11.4. Testing Cross-Aggregate Workflows

Process manager tests should cover:

- Reservation succeeds and payment succeeds.
- Reservation is rejected.
- Reservation succeeds yet payment fails.
- Timeout when reservation outcome is unknown.
- Events delivered multiple times.
- Releasing a reservation fails and needs retries.

These tests confirm split boundaries can coordinate safely without bundling all data into a single aggregate.

## 12. Common Mistakes

**One table equals one aggregate.** Tables represent storage. Identify invariants and behaviors before choosing roots.

**One aggregate equals one bounded context.** A bounded context is a model and language boundary; multiple aggregates can exist inside a single context.

**Bigger aggregates guarantee stronger consistency.** Large aggregates increase contention and data loading while dragging in rules that do not need the same transaction.

**Every related object must sit in the same aggregate.** Business relationships do not imply atomic-update requirements. Use IDs, snapshots, and events where appropriate.

**Splitting aggregates to solve every performance problem.** Bad splits scatter invariants and increase coordination complexity. Measure load and identify root causes first.

**Allowing direct editing of child entities.** This can bypass the root's invariants. External updates should go through the aggregate root.

**Repositories for every table.** Repositories in DDD generally serve aggregate roots. Query/read models can query multiple tables without opening write paths across aggregates.

**Using object references between aggregates.** Referencing by ID clarifies boundaries and lifecycles while reducing object-graph loading.

**Forcing every cross-aggregate invariant into one transaction.** Sagas or eventually consistent workflows may be needed. If an invariant truly requires atomic protection, revisit boundaries and business requirements.

**Splitting by service or microservice too early.** An aggregate is a modeling and consistency boundary; deployment boundaries should be decided separately.

## 13. Checklist for Identifying and Adjusting Aggregates

Before finalizing an aggregate, verify:

- [ ] Started from use cases and business behaviors, not from tables.
- [ ] Listed invariants that the aggregate root must protect.
- [ ] All data inside the aggregate genuinely needs immediate consistency together.
- [ ] Internal components have lifecycles aligned with the root.
- [ ] No unboundedly growing collection exists without business justification.
- [ ] Independent behaviors do not have to load and update the entire aggregate.
- [ ] No false concurrency conflicts arise from bundling unrelated responsibilities.
- [ ] External edits to child entities must go through the root.
- [ ] Repositories work with aggregate roots rather than being created just because a table exists.
- [ ] Other aggregates are referenced by ID or appropriate snapshots.
- [ ] Cross-aggregate workflows have clear events/commands and retry, timeout, and compensation mechanisms.
- [ ] Eventual consistency has been evaluated and confirmed acceptable to the business.
- [ ] Tests cover invariants, rejections, and concurrent updates.

## 14. Self-Check Questions

1. Why cannot table count determine Aggregate count?
2. What problems can a `Customer` aggregate containing all orders and payment history cause?
3. When should `OrderLine` live inside the `Order` aggregate instead of being its own aggregate?
4. Why does a separate `order_lines` table not mean a public `OrderLineRepository` is needed?
5. An order needs stock reservation and payment collection. Why should entire Inventory and Payment not be placed inside the Order aggregate by default?
6. When is a large collection a sign that it needs to be separated from the aggregate?
7. If two independent operations frequently hit optimistic locking conflicts on the same root, what should you investigate?
8. What class of problems do Sagas solve, and how do they differ from large aggregates?

**Suggested Answers:**

- Question 1: Tables represent persistence; aggregates represent boundaries protecting invariants and behaviors. One aggregate can span multiple tables, and one table does not automatically define a root.
- Question 2: Heavy aggregate loading, long transactions, update conflicts, and order/payment lifecycles get tied to the customer profile.
- Question 3: When order lines have no independent lifecycle and their rules must be protected by Order alongside status, totals, or edit conditions.
- Question 4: Repositories typically represent aggregate roots. Child tables are saved through the root's repository; standalone queries can use read models.
- Question 5: Inventory and Payment have separate invariants, states, and lifecycles. Order coordinates via IDs, commands, events, and workflows instead of owning their internal data.
- Question 6: When the collection grows without bound, is unnecessary for most root behaviors, or has its own lifecycle and queries; check invariants before splitting.
- Question 7: Check whether both operations genuinely share invariants. If not, the aggregate may be too wide and bundling independent responsibilities.
- Question 8: Sagas orchestrate multiple local transactions and compensating actions across aggregates. They preserve separate boundaries rather than merging models into one giant transaction/aggregate.

## Conclusion

Aggregates should be designed from business invariants and behaviors. Overly large aggregates typically bundle independent lifecycles, causing heavy data loads, update conflicts, and bloated root responsibilities. Table-driven boundaries scatter rules and permit data mutations without going through the root. Start from use cases, identify data requiring immediate consistency, place mutation authority at the aggregate root, and coordinate other aggregates using IDs, snapshots, domain events, or sagas when appropriate. Database tables and ORMs are merely storage mechanisms; they do not dictate the domain model.

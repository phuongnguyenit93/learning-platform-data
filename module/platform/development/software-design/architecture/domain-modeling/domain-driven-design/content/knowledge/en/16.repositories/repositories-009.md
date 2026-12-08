# Avoiding Repositories for Every Entity Inside an Aggregate

In Domain-Driven Design (DDD), a Repository provides a way to access stored domain objects without making application code depend directly on persistence mechanisms. However, you should not create a separate Repository for every Entity that has a database table or its own identity.

Repositories are usually designed around **Aggregate Roots**. An Aggregate is a consistency boundary consisting of a root and internal objects. Child objects are loaded, modified, and persisted through the root so invariants belonging to the Aggregate are protected at a single clear control point.

For example, an order may consist of `Order` and multiple `OrderLine`s. If `Order` is the Aggregate Root, the application should load `Order` via `OrderRepository` and invoke behaviors on `Order` to add, modify, or remove `OrderLine`s. Creating `OrderLineRepository` just so the application can fetch one line, edit quantity directly, and save it independently can bypass total quantity rules, order status checks, or total amount calculations.

This principle does not mean every Entity must live inside one huge Aggregate, nor does it mean child Entity data can never be queried. What must be distinguished is **Repositories used to load and save Aggregates** versus **queries serving reads or reports**. Proper design preserves invariants, transaction boundaries, and Aggregate model ownership.

## 1. What Problem Do Repositories Solve in DDD?

A Repository provides an abstraction allowing the application to work with Aggregates as if accessing an in-memory domain collection. The application requests finding an Aggregate by identity or saving an Aggregate after executing business behavior. Infrastructure handles reading and writing using a database, ORM, or concrete storage technology.

Repositories help to:

- Decouple domain/application from SQL, ORM, and database details.
- Provide a clear access entry point for the Aggregate Root.
- Ensure the application loads the exact unit required to execute a use case.
- Coordinate with Unit of Work or transactions to persist changes consistently.
- Clarify which objects serve as consistency boundaries the system must protect.

A Repository is not simply a class with CRUD methods for every table. If every Entity or table gets its own Repository, the application can manipulate internal Aggregate members directly and weaken the boundary DDD intends to protect.

### Repository and DAO Are Not Entirely Synonymous

A DAO (Data Access Object) typically organizes data access by table or data source. A Repository in DDD targets a collection of Aggregates expressed in domain language.

A system may have multiple DAOs or persistence adapters beneath a single Repository. Yet the application does not necessarily need to know about each individual table or DAO.

| Aspect | DDD Repository | DAO / Table Gateway |
|---|---|---|
| Focus | Aggregate Root and domain model | Tables, records, or data sources |
| API | Aggregate access operations | Data queries and manipulations |
| Invariants | Supports preserving invariants via Aggregate Root | Does not itself enforce domain invariants |
| Typical consumer | Application Service / Use Case | Repository implementation or persistence layer |
| Persistence unit | Usually saves the Aggregate as a unit | Can operate on individual tables or rows |

DAOs remain useful in Infrastructure. Problems arise when DAOs for individual child Entities are exposed directly to the application, letting use cases alter data without going through the Aggregate Root.

## 2. Aggregate Roots Determine Repository Boundaries

An Aggregate is a cluster of domain objects treated as a consistent unit. The Aggregate Root is the root object through which external callers are allowed to access and request changes to the Aggregate.

For example:

    Order (Aggregate Root)
      - OrderId
      - CustomerId
      - Status
      - OrderLine
          - OrderLineId
          - ProductId
          - Quantity
          - UnitPrice
      - OrderLine
          - OrderLineId
          - ProductId
          - Quantity
          - UnitPrice

In this model, `OrderLine` is a child entity inside the `Order` Aggregate. Lines may have their own identity to distinguish one line from another, but that does not automatically mean they require a separate Repository.

`OrderRepository` is responsible for loading and saving the `Order` Aggregate. The application does not need `OrderLineRepository` just to edit a line belonging to an `Order`.

### Child Entity Identity Does Not Dictate Repository Creation

A child entity may have an ID because:

- Items of the same kind inside the Aggregate must be distinguished.
- A specific line must be referenced when a user edits or removes it.
- The child object's lifecycle or history needs tracking.
- Persistence mapping requires it.

Yet identity does not equal independent access rights. An `OrderLine` with an `OrderLineId` can still be accessible strictly through `Order`.

The key question is: does this entity need to be loaded and mutated independently to protect a separate set of invariants? If the answer is no, and its changes must be governed by the root, a separate Repository is generally unnecessary.

### One Repository per Aggregate Root

A practical design guideline is:

- Each Aggregate Root has an appropriate Repository.
- Entities and Value Objects inside the Aggregate are loaded alongside the Aggregate as needed.
- Child objects are modified through root behaviors.
- Changes are persisted through the root's Repository or Unit of Work.
- Other Aggregates are accessed by the identity of their Aggregate Root rather than traversing deep into another Aggregate's object graph.

Not every class labeled Entity needs a Repository. Repositories serve consistency boundaries, not a catalog of data types.

## 3. Why Not Create a Repository for Every Child Entity?

### Weakens Aggregate Invariants

Suppose `Order` has rules:

- Only orders in `DRAFT` status can modify order lines.
- Each line's quantity must be greater than 0.
- Total quantity must not exceed the order limit.
- The last line cannot be removed if business rules require at least one line.
- The total amount must be recalculated according to pricing and discount policies.

If the application calls `OrderLineRepository` to edit quantity directly, those rules may never execute.

For example:

    OrderLine line = orderLineRepository.findById(lineId);
    line.setQuantity(100);
    orderLineRepository.save(line);

This snippet gives no indication of `Order`'s current status, whether total quantity exceeds limits, or whether totals need recalculation. It mutates part of an Aggregate without going through the root.

Safer design:

    Order order = orderRepository.findById(orderId)
            .orElseThrow(OrderNotFoundException::new);

    order.changeLineQuantity(lineId, 100);

    orderRepository.save(order);

`Order` checks status, locates the line inside the Aggregate, validates quantity, and updates related values. The application does not need to know which table stores `OrderLine`.

### Breaks Transaction Boundaries

Aggregate invariants usually need protection within a single transaction. If the application saves `OrderLine` separately and then saves `Order` in another operation, the system can end up in an inconsistent half-done state if one operation fails.

For example:

1. `OrderLineRepository` updates the quantity successfully.
2. Updating `Order`'s total amount fails.
3. The database contains the new line quantity while the order total remains stale.

If both changes belong to the same Aggregate and must remain consistent together, they belong in the same transaction coordinated through the root.

### Creates Multiple Write Paths for the Same State

When both `OrderRepository` and `OrderLineRepository` are used by the application to mutate data, multiple write paths enter the same Aggregate. Each path might enforce different rules or skip steps.

Multiple write paths make it difficult to determine:

- Which rules were checked?
- When were totals recalculated?
- Which Domain Events were produced?
- Which version must increment?
- Who handles optimistic concurrency?
- Should an audit entry be recorded?

One Repository per Aggregate Root narrows write paths and clarifies where behavioral control resides.

### Leaks Persistence Structure into the Application

If the application has to call multiple Repositories matching individual tables to assemble an order, it knows too much about how the Aggregate is stored.

For example:

    Order order = orderRepository.findHeader(orderId);
    List<OrderLine> lines = orderLineRepository.findAllByOrder(orderId);
    List<Discount> discounts = discountRepository.findByOrder(orderId);

    order.attachLines(lines);
    order.attachDiscounts(discounts);

This forces the application to manually assemble object graphs. It can omit a required part or stitch inconsistent data together. The Aggregate's Repository should hide whether the Aggregate spans one table or many.

## 4. Accessing Child Entities Through the Aggregate Root

The Aggregate Root exposes business-meaningful behaviors to mutate child objects. The application passes the child entity's identity to the root, which locates the internal object and applies rules.

For example:

    public final class Order {
        private final OrderId id;
        private final List<OrderLine> lines;
        private OrderStatus status;

        public void addLine(
                ProductId productId,
                Quantity quantity,
                Money unitPrice
        ) {
            requireDraft();

            OrderLine line = OrderLine.create(
                    OrderLineId.newId(),
                    productId,
                    quantity,
                    unitPrice
            );

            lines.add(line);
        }

        public void changeLineQuantity(
                OrderLineId lineId,
                Quantity newQuantity
        ) {
            requireDraft();

            OrderLine line = findLine(lineId);
            line.changeQuantity(newQuantity);

            ensureOrderLimits();
        }

        public void removeLine(OrderLineId lineId) {
            requireDraft();

            if (lines.size() == 1) {
                throw new OrderMustContainALine();
            }

            lines.remove(findLine(lineId));
        }

        private OrderLine findLine(OrderLineId lineId) {
            return lines.stream()
                    .filter(line -> line.id().equals(lineId))
                    .findFirst()
                    .orElseThrow(OrderLineNotFoundException::new);
        }

        private void requireDraft() {
            if (status != OrderStatus.DRAFT) {
                throw new OrderCannotBeChanged();
            }
        }

        private void ensureOrderLimits() {
            // Check invariants across the entire Order.
        }
    }

In this example, `OrderLine` can still have its own behavior such as `changeQuantity()`, yet the application does not invoke the child entity directly. The root decides when that behavior is permitted and verifies invariants spanning the entire order.

This does not reduce `OrderLine` to a passive data structure. Child entities can still enforce their own local rules. The root protects invariants requiring visibility across the whole Aggregate.

### The Root Should Not Expose Mutable Collections

Do not return mutable collections letting the application add or remove elements freely:

    public List<OrderLine> lines() {
        return lines;
    }

Callers could execute `lines().clear()` and violate invariants without going through `Order`.

Instead, return an unmodifiable view or copy:

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

If `OrderLine` is mutable, think carefully about returning direct references to child entities. You can expose read-only query methods, DTOs, or Value Object snapshots so external code cannot mutate internal state.

## 5. What Does an Aggregate Root Repository Look Like?

A Repository should use the root's identity type and provide operations needed to load/save the Aggregate.

    public interface OrderRepository {
        Optional<Order> findById(OrderId id);

        void save(Order order);
    }

If a use case needs lookup by a business criterion, appropriate methods can be added:

    public interface OrderRepository {
        Optional<Order> findById(OrderId id);

        Optional<Order> findOpenOrderFor(CustomerId customerId);

        void save(Order order);
    }

Avoid turning a Repository into an arbitrary query API packed with dozens of search methods for every data shape. Complex read queries can belong in a separate query service.

### A Repository Implementation Can Use Multiple Tables

`OrderRepository` can read:

- The `Order` record.
- `OrderLine` records.
- Adjustments or other internal data belonging to the Aggregate.
- Version fields for concurrency control.

When saving, the implementation can update multiple tables within the same transaction. The application still works solely with `Order`.

    public Optional<Order> findById(OrderId id) {
        return orderJpaRepository.findById(id.value())
                .map(orderRow -> {
                    List<OrderLineRow> lineRows =
                            lineJpaRepository.findByOrderId(id.value());

                    return mapper.toDomain(orderRow, lineRows);
                });
    }

    public void save(Order order) {
        transactionTemplate.executeWithoutResult(status -> {
            orderJpaRepository.save(mapper.toRow(order));

            lineJpaRepository.replaceLines(
                    order.id().value(),
                    mapper.toLineRows(order.lines())
            );
        });
    }

This is an illustrative sketch. A production implementation must handle versioning, locking, mapping, cascades, element deletions, domain events, and proper transaction errors. The key insight is that multiple persistence operations can sit behind a single root Repository.

## 6. When Does a Child Entity Genuinely Need Its Own Repository?

Having an identity alone is not enough. Yet you also should not apply "never have a repository for a child entity" mechanically when real domain modeling reveals an independent Aggregate Root.

Examine these signs:

- The object has an independent business lifecycle.
- It can be created, modified, and completed without loading the parent Aggregate.
- It has its own invariants needing protection in an independent transaction.
- Use cases frequently access it independently.
- It can be referenced by multiple other Aggregates via identity.
- Keeping it inside the parent Aggregate increases contention or makes the consistency boundary too wide.
- Domain experts treat it as a concept with distinct responsibilities.

If these signs hold, that object should likely become its own Aggregate Root rather than a child entity. A separate Repository is then justified because it serves a distinct Aggregate.

### Example: OrderLine Likely Remains a Child Entity

An order line exists only within the scope of an order:

- It cannot be created without an `Order`.
- It cannot arbitrarily move to another order.
- Quantity changes must follow `Order` status and policies.
- When an order is canceled, lines are no longer processed as independent transactions.

In this case, `OrderLine` is a child entity and needs no `OrderLineRepository`.

### Example: Shipment May Be a Separate Aggregate Root

Once an order is confirmed, the system may create a `Shipment` with its own lifecycle:

- Assigned to a carrier.
- Has a tracking number.
- Has statuses for pickup, in-transit, delivered, or failed.
- Receives frequent updates from logistics partners.
- Can be queried and updated independently of `Order`.

`Shipment` can be a separate Aggregate Root with `ShipmentRepository`. `Order` can store `ShipmentId` or react to events from the Shipping context to update its own needed state.

This split must be driven by invariants and business lifecycles, not merely because the `shipment` table has many columns.

## 7. Avoid Confusing Repositories with Read Queries for Child Entities

A use case may need to display a single order line or summarize lines without loading the entire `Order` Aggregate. That does not automatically require an `OrderLineRepository`.

A query service or read model can be used:

    public interface OrderLineQueryService {
        Optional<OrderLineView> findLine(
                OrderId orderId,
                OrderLineId lineId
        );
    }

    public record OrderLineView(
            OrderId orderId,
            OrderLineId lineId,
            ProductId productId,
            int quantity,
            Money unitPrice
    ) {
    }

The query service returns read data, not mutable entities for the application to edit and save independently. It can query tables directly or use a read model optimized for the screen.

Keep the distinction clear:

| Need | Appropriate Approach |
|---|---|
| Change an order line's quantity and protect `Order` invariants | Load `Order` via `OrderRepository`, invoke root behavior |
| Display details of one order line | Query service / read model |
| Aggregate report across many `OrderLine`s | Query/reporting model |
| Update status of a `Shipment` with its own lifecycle | `ShipmentRepository` if `Shipment` is an Aggregate Root |
| Persist an `OrderLine` inside `Order` | `OrderRepository` / Unit of Work |

A read model can be flat, denormalized, or tailored per screen. It is not an alternate path for writing directly to child entities.

## 8. Aggregate Roots and Transaction Boundaries

One main reason to scope Repositories by Aggregate Root is protecting invariants that must stay consistent together.

For example, when changing an order line, the system may need to:

1. Confirm `Order` is still in an editable state.
2. Verify `Product` is orderable.
3. Validate the new quantity.
4. Update `OrderLine`.
5. Recalculate the total amount.
6. Enforce order limits.
7. Produce Domain Events if required by business rules.
8. Save all changes.

Because these steps fall within the same Aggregate boundary, they must run in an appropriate single transaction.

The root's Repository provides the access point to load and save the Aggregate. A Unit of Work or transaction manager ensures related persistence operations commit or roll back together.

### This Does Not Mean One Aggregate Must Live in One Table

An Aggregate can be persisted across multiple tables or documents. Aggregate boundaries are modeling and consistency boundaries, not table layouts.

Conversely, multiple tables do not automatically mean multiple Aggregates. Persistence design should serve Aggregate boundaries rather than letting table counts dictate Aggregate boundaries.

## 9. How Should Child Entities and Different Aggregates Be Referenced?

When one Aggregate needs to link to another Aggregate, generally reference it by the root's identity instead of holding the full mutable object graph.

For example, `Order` can hold `CustomerId` instead of holding a full `Customer` entity:

    public final class Order {
        private final OrderId id;
        private final CustomerId customerId;
    }

`Order` does not need `CustomerRepository` to load the entire `Customer` just to know who owns the order. If a use case needs customer details, the application can coordinate Repositories or query services as required.

Similarly, `Order` can store `ShipmentId` once a `Shipment` is created. `Order` should not directly alter internal state of `Shipment`.

This allows each Aggregate to retain ownership of its own invariants and prevents transactions from inadvertently expanding across multiple boundaries.

## 10. What If an Aggregate Becomes Too Large?

Not creating a Repository per child entity does not mean keeping an oversized Aggregate. If a root accumulates too many child entities or every small change causes contention, reconsider the Aggregate boundary.

An oversized Aggregate can lead to:

- Loading excessive unnecessary data.
- Long-running transactions.
- Frequent optimistic locking conflicts.
- Unrelated use cases blocking one another.
- Difficulty testing and understanding invariants.
- Higher cost of saving and updating the full object graph.

The solution is reviewing which invariants genuinely require immediate simultaneous protection. If a part has its own lifecycle and consistency needs, split it into another Aggregate Root. If it is only for reading, use a projection/read model. If asynchronous coordination suffices, use Domain Events or a process manager.

Do not split an Aggregate merely to justify adding another Repository. The goal is identifying accurate consistency boundaries.

## 11. Example: Designing Order and Shipment

Suppose an e-commerce system has two concepts:

- `Order` manages the purchase commitment between customer and business.
- `Shipment` manages the delivery of a physical shipment.

Initially, the system can store `Order` and `OrderLine` in one Aggregate:

    OrderRepository
        |
        v
    Order
      +-- OrderLine
      +-- OrderLine
      +-- OrderLine

Once `Order` is confirmed, the system creates a separate `Shipment`:

    OrderRepository                 ShipmentRepository
        |                                    |
        v                                    v
      Order                              Shipment
        |                                    |
        +-- OrderLine                        +-- ShipmentItem
        +-- OrderLine                        +-- TrackingEvent

`Order` and `Shipment` can relate via `OrderId`, `ShipmentId`, and Domain Events. Behaviors modifying `OrderLine` still go through `Order`. Tracking updates go through `Shipment`.

A flow might look like:

1. `Order` is confirmed.
2. `Order` emits `OrderConfirmed`.
3. Fulfillment process receives the event and creates `Shipment`.
4. `ShipmentRepository` saves the new `Shipment`.
5. Shipping partner sends a tracking update.
6. Shipping context loads `Shipment` via `ShipmentRepository` and invokes status update behavior.
7. Shipping emits `ShipmentDelivered` upon successful delivery.
8. Order context receives the event and updates its order fulfillment status according to its own rules.

There is no `ShipmentItemRepository` just because `ShipmentItem` is a child entity with an ID. If `ShipmentItem` must change while protecting `Shipment` invariants, changes go through the `Shipment` Root.

## 12. Anti-Patterns to Avoid

### Repository per Entity

Creating `OrderRepository`, `OrderLineRepository`, `DiscountRepository`, and `TaxLineRepository`, then having the application stitch them together. This strips the Aggregate boundary of its role as a control point.

### Generic Repository for Every Type

A `GenericRepository<T>` with `save`, `delete`, `findById` for every entity can encourage the application to save any child entity independently. Generic repositories are not inherently wrong in all architectures, but if they erase Aggregate Root semantics, they work against DDD goals.

### Repositories Returning Child Entities for Direct Editing

Querying a child entity by ID, mutating it, and saving it separately bypasses the root. When modification is required, load the root and invoke behavior.

### Root as a Mere Collection Wrapper

If all rules still live in the application service and the root only exposes `getLines()` and unchecked `addLine()`, the Aggregate Root is not actually protecting invariants.

### Using Repositories for All Reporting Queries

Aggregate Repositories should not become arbitrary reporting engines. Complex read queries can use query services or read models.

### Splitting Aggregates Purely by Tables

A separate table does not automatically mean a separate Aggregate. Base boundaries on invariants, lifecycles, and consistency requirements.

### Saving Child Entities in Separate Transactions

If a child entity belongs to the same Aggregate and changes must stay consistent with the root, separate commits can produce half-finished states.

## 13. Suggested Code Organization

A simple package structure might look like:

    orders/
      domain/
        Order.java
        OrderLine.java
        OrderId.java
        OrderLineId.java
        OrderRepository.java

      application/
        ChangeOrderLineQuantityHandler.java
        AddOrderLineHandler.java
        GetOrderLineViewHandler.java

      infrastructure/
        JpaOrderRepository.java
        OrderJpaEntity.java
        OrderLineJpaEntity.java
        OrderMapper.java
        OrderLineQueryServiceSql.java

In this structure:

- `OrderRepository` is the abstraction for accessing the `Order` Aggregate.
- `OrderLine` has no separate Repository for write behaviors belonging to `Order`.
- `OrderLineQueryService` serves dedicated read needs if required.
- `JpaOrderRepository` may use multiple DAOs or Spring Data repositories internally.
- Application handlers invoke the root to perform changes.
- Infrastructure decides how `Order` and `OrderLine` are stored in the database.

A project may place Repository interfaces in Domain or Application depending on what owns the abstraction. What matters is that the interface serves the Aggregate Root and the implementation does not leak persistence details to the domain.

## 14. Testing Repository and Aggregate Boundaries

Tests should confirm that the application cannot mutate child entities by bypassing the root.

Useful scenarios:

| Scenario | Expected Outcome |
|---|---|
| Load `Order` via `OrderRepository` | Aggregate root and required children are reconstituted |
| Modify `OrderLine` through `Order` | Root validates status and invariants |
| Modify `OrderLine` when `Order` is confirmed | Rejected per policy |
| Invoke use case with `OrderLineId` not belonging to `Order` | Child not found in root and appropriate error returned |
| Save `Order` after modifying child | Root and child are saved in the same unit of work |
| Read one order line for display | Query service returns read model without creating an independent write path |
| `Shipment` changes status | `ShipmentRepository` loads `Shipment` root; root behavior validates status transition |

Alongside unit tests for Aggregates, repository integration tests should verify multi-table mappings, transaction rollbacks, and optimistic concurrency. Do not mock every ORM detail in domain tests; domain tests should focus on invariants and behaviors.

## 15. Checklist for Deciding Whether a Separate Repository Is Needed

Before creating a Repository for an Entity, ask:

- Is this object an Aggregate Root?
- Does it have an independent business lifecycle?
- Does it have invariants needing protection in a separate transaction?
- Do use cases need to load and mutate it independently?
- If it belongs to another Aggregate, should behaviors go through the current root?
- Is its separate ID solely for internal identification, or does it truly need independent access rights?
- Is the current need a business write or merely reading data?
- Can a query service/read model serve the read need?
- Would a separate Repository leak table layout knowledge to the application?
- Does splitting the Aggregate genuinely narrow consistency boundaries or merely multiply abstractions?

If the object is a child entity whose changes must follow the root's invariants, do not create a separate Repository. Use the root's Repository to load the Aggregate and invoke behavior through the root.

If the object genuinely has an independent lifecycle and invariants, consider modeling it as its own Aggregate Root. A separate Repository is then grounded in the domain model.

## 16. Conclusion

Repositories in DDD serve Aggregate Roots, not CRUD replicas for every Entity or every table. Child entities can have their own identity and behaviors, yet as long as they reside inside an Aggregate, access and mutations must flow through the root to protect invariants and transaction boundaries.

When child data needs to be read for screens or reports, query services/read models can fulfill that need without creating an independent write Repository. When an object has its own lifecycle and consistency requirements, consider extracting it into an Aggregate Root with its own Repository.

This design keeps the application speaking in business terms, concentrates write paths at Aggregate Roots, and prevents persistence schemas from dictating the domain model.

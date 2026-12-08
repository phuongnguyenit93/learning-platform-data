# Ownership, Cascade, and Orphan Removal by Business Lifecycle

In a domain model, an object can contain or associate with many other objects. For example, an order has order lines; a customer profile has addresses; a project has tasks; an account has transactions. When persisting these relationships with an ORM, teams often encounter `cascade`, `orphanRemoval`, and related deletion options.

Those settings can make saving and deleting data convenient, but they can also delete data by mistake or lose history if persistence relationships do not accurately reflect the business lifecycle. In Domain-Driven Design (DDD), you must determine which object truly owns another object's lifecycle, which objects are merely referenced, which aggregate root controls changes, and which data must be retained after a process ends.

One crucial distinction: **ownership in the business model is not synonymous with the owning side in JPA mapping**. Likewise, ORM cascade is a mechanism for propagating persistence operations; it does not decide business policy by itself. This lesson explains how to align those concepts with object lifecycles, using Java/JPA examples and common scenarios.

## 1. Start from the Business Lifecycle, Not from Annotations

Before configuring `CascadeType.REMOVE` or `orphanRemoval = true`, ask the business what happens when a parent object ends or when a child object is no longer linked to the parent.

For example, with an order:

- An `OrderLine` in a draft order usually has no independent meaning outside the order.
- When a user removes a line from a draft order, that line can be removed from the aggregate.
- Once an order is confirmed, removing a line may require an amendment or partial cancellation workflow instead of direct deletion.
- Once an order has generated invoices, payments, or shipments, deleting the order may not be permitted because transaction history must be preserved.

Thus, the exact same `Order` - `OrderLine` relationship can behave differently depending on state and policy. ORM annotations cannot deduce those rules on their own.

A sound analysis process typically starts with these questions:

1. Which object owns the other object's lifecycle according to the business?
2. Can the child object exist independently after being detached from the parent?
3. Are external objects allowed to access and modify the child directly?
4. When the parent is deleted, should the child be deleted, archived, transferred to a new owner, or retained?
5. Is there any history, transaction, or obligation that prevents deletion?
6. Which changes must be executed together to protect invariants?

Only after answering these questions should the team decide how to map the relationship and configure cascades.

## 2. Business Ownership and Association Are Different Relationships

**Ownership** in a domain model expresses that one object's lifecycle depends on the owning object. An owned object typically has meaning only within its owner's scope and is modified through the owner.

**Association/reference** only indicates that two objects are related or aware of each other. It does not imply that one side has the right to delete or control the other side's lifecycle.

| Relationship | Business Meaning | Consequence When Parent Ends |
| --- | --- | --- |
| Ownership | Child depends on parent's lifecycle and rules | Child may be removed with parent if policy permits |
| Association/reference | Two objects are related but have separate lifecycles | Referenced object is usually retained or handled by a separate policy |

### 2.1. Examples of ownership relationships

An `Order` may own its `OrderLine` items. An order line only makes sense as part of a specific order. External code should not load an order line and change its quantity while bypassing order rules. The `Order` aggregate root controls adding, modifying, and removing lines.

A `ShoppingCart` may own its `CartItem` instances if cart items exist solely inside the cart. When the cart is deleted per policy, the items can be removed along with it.

### 2.2. Examples of reference relationships

An `Order` references `CustomerId`, yet the customer has a separate lifecycle. Deleting a draft order does not mean deleting the customer.

An `Invoice` may reference `OrderId`, yet the invoice has its own lifecycle and retention requirements. Deleting an order should not automatically delete the invoice.

A `Student` may reference a `Course`; removing an enrollment does not mean deleting the course or the student. A `User` may be assigned to many `Role`s; deleting a user does not necessarily mean deleting shared roles.

### 2.3. Do not infer ownership from a one-to-many relationship

A one-to-many relationship in UML, an object graph, or a database does not prove that the parent owns the child. A customer has many orders, yet those orders can be independent aggregates. A department has many employees, yet employees do not necessarily get deleted when a department is dissolved.

Determine lifecycles and rules first, then decide the relationships in the model and database.

## 3. The Aggregate Root Is the Access and Mutation Boundary

In DDD, an aggregate is a consistency boundary comprising an aggregate root and its internal objects. The aggregate root protects invariants and acts as the external gateway.

If `OrderLine` belongs to the `Order` aggregate, the application service should load `Order` via its repository and call `order.removeLine(lineId)`. It should not call `orderLineRepository.deleteById(lineId)` to delete an order line independently, because that operation could bypass status checks, minimum line counts, total amounts, or other order rules.

```text
Application Service
        |
        v
OrderRepository
        |
        v
Order (Aggregate Root)
        |
        +---- OrderLine A
        +---- OrderLine B
        +---- OrderLine C

Request to remove OrderLine B
        |
        v
Order.removeLine(lineId)
        |
        +--> check order status
        +--> check line exists
        +--> check invariants
        +--> remove line
        +--> update derived data and record event if needed
```

The aggregate root decides whether removal is valid. The ORM then persists or deletes the corresponding records according to the mapping. This order matters: the domain model decides behavior; persistence mapping helps store the decided state.

### 3.1. Referencing other aggregates by ID

If `Order` relates to `Customer`, `Payment`, or `Shipment` yet those objects have independent lifecycles, consider holding their IDs rather than embedding the full object graph.

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
}
```

This keeps aggregate boundaries explicit. Deleting `Order` does not cascade to `Customer`, `Payment`, or `Shipment` merely because they are referenced.

## 4. Business Ownership Differs from JPA's Owning Side

In JPA, a bidirectional relationship has one side called the **owning side**. This is the side the ORM uses to determine relationship updates in the database, usually the side containing the foreign key. The other side can declare `mappedBy` and is called the inverse side.

This is a persistence mapping concept, not a statement about which side owns the business lifecycle.

Example:

```java
@Entity
public class OrderEntity {
    @Id
    private UUID id;

    @OneToMany(mappedBy = "order")
    private List<OrderLineEntity> lines = new ArrayList<>();
}

@Entity
public class OrderLineEntity {
    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    private OrderEntity order;
}
```

In this mapping:

- `OrderLineEntity.order` is the owning side of the JPA relationship because it holds `@JoinColumn` and manages the `order_id` foreign key.
- `OrderEntity.lines` is the inverse side because it declares `mappedBy = "order"`.
- In the business domain, `Order` can still be the aggregate root that owns `OrderLine`'s lifecycle.

Therefore, do not conclude that `OrderLine` owns `Order` in the business domain just because `OrderLineEntity` is the owning side of the JPA mapping.

### 4.1. Updating both sides of a bidirectional relationship

When using a bidirectional association, helper methods on the parent entity should synchronize both the collection and the child-side reference. If you only add to the inverse-side collection without updating the owning side, the ORM may not write the foreign key as expected.

```java
public void addLine(OrderLineEntity line) {
    lines.add(line);
    line.attachTo(this);
}

public void removeLine(OrderLineEntity line) {
    lines.remove(line);
    line.detachFrom(this);
}
```

This is an important detail of bidirectional mapping. It does not replace checking business invariants in the aggregate root.

## 5. What Is Cascade in JPA?

**Cascade** is a mechanism that propagates certain persistence operations from one entity to associated entities. When an operation is invoked on a source entity, the ORM can apply the corresponding operation to target entities if the relationship is configured to cascade.

For example, when saving a new `OrderEntity` along with its `OrderLineEntity` items, the team may want the persist operation on the order to propagate to the lines. In that case, `CascadeType.PERSIST` can suit an ownership relationship.

JPA provides the main cascade types:

| Type | General Meaning |
| --- | --- |
| `PERSIST` | Propagates the persist operation |
| `MERGE` | Propagates the merge operation |
| `REMOVE` | Propagates the remove operation |
| `REFRESH` | Propagates the refresh operation |
| `DETACH` | Propagates the detach operation |
| `ALL` | Includes all of the cascade types above |

Cascade only controls propagation of persistence operations. It is not a mechanism for automatically enforcing all business rules when an object changes.

### 5.1. Cascade PERSIST

When creating a new order with new lines, `CascadeType.PERSIST` allows persisting the order to cascade to persisting the associated lines.

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.PERSIST)
private List<OrderLineEntity> lines = new ArrayList<>();
```

Use this only when the lines truly belong to the order's lifecycle and need to be persisted with the aggregate. If the linked object already exists independently, do not cascade persist arbitrarily.

### 5.2. Cascade MERGE

`CascadeType.MERGE` propagates merge operations to linked entities. It can be helpful when the application merges a detached entity graph.

However, merging an old object graph can overwrite newer data if the application does not control versions and state. In DDD design, a common pattern is to load the managed aggregate via the repository, invoke behavior on the root, and let the persistence context flush the changes. You do not need to add cascade merge simply so every relationship has `ALL`.

### 5.3. Cascade REMOVE

`CascadeType.REMOVE` propagates remove operations from a parent entity to linked entities. It is only appropriate when the target object truly depends on the source's lifecycle and is permitted to be deleted with the source.

For example, a private `OrderLine` may be removed when `Order` is deleted if the order is a draft with no other obligations and policy permits deletion. By contrast, a referenced `Customer`, `Payment`, `Invoice`, or `Product` should not be deleted along with an order.

Per JPA, cascade remove is intended for `OneToOne` and `OneToMany` relationships. Portable applications should not declare `CascadeType.REMOVE` on `ManyToOne` or `ManyToMany`. This is also another reason to avoid cascading removal across reference relationships or shared objects.

### 5.4. Cascade REFRESH and DETACH

`REFRESH` and `DETACH` are used less frequently in typical business applications. They affect entity state managed inside the persistence context. Configure them only when there is a clear need and their impact on the object graph is understood.

### 5.5. Cascade ALL is not the default choice

`CascadeType.ALL` enables every cascade type. It is convenient for parent-child relationships with clear ownership, but it can cause broader side effects than intended if the relationship is merely a reference.

Do not add `cascade = CascadeType.ALL` to every association out of habit. Choose the specific operations that need propagation—for example, only `PERSIST` or `PERSIST, MERGE`—and add `REMOVE` only when lifecycles are genuinely dependent.

## 6. What Is Orphan Removal?

**Orphan removal** is a mechanism that deletes a child entity when it is removed from an owning relationship configured with `orphanRemoval = true`. In JPA, this option applies to `@OneToOne` and `@OneToMany` relationships.

For example, if `OrderLine` only has meaning within an `Order`, when the line is removed from the order's collection, the ORM can delete the order line entity from the database upon flush.

```java
@OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
)
private List<OrderLineEntity> lines = new ArrayList<>();
```

The two mechanisms in that mapping have related yet distinct responsibilities:

- `cascade = CascadeType.ALL` propagates the listed persistence operations, including persist, merge, and remove.
- `orphanRemoval = true` instructs the ORM to delete a child entity when it no longer belongs to the owning relationship, according to JPA semantics.

In short, cascade remove handles the case where a remove operation on the parent propagates to the child; orphan removal handles the case where a child is detached from the owning relationship.

### 6.1. Orphan removal does not delete every unreferenced object

Orphan removal does not mean the ORM searches the entire system for unreferenced objects and deletes them. It is tied to a specific configured association and that relationship's semantics.

If a `Product` is referenced by many orders, removing the product from one order does not mean deleting the product. That is a reference relationship, not private ownership by the order.

### 6.2. Orphan removal is tied to a private lifecycle

JPA defines orphan removal for one-to-one and one-to-many relationships where the target entity is considered privately owned by the source entity. When the source entity is removed, the remove operation also applies to the target entity as if cascade remove were set.

Do not use orphan removal if a child entity can be transferred to another owner or needs to exist independently. When ownership transfer is required, design an explicit transfer behavior and check provider semantics; do not rely on detaching and reattaching an object within a single unit of work as a general technique.

### 6.3. Timing of deletion

Orphan removal executes according to the persistence context lifecycle, typically at flush time. Thus, calling `collection.remove(...)` does not necessarily issue a SQL statement immediately at that line of code. The team must test the final state and the SQL generated by the ORM in use.

## 7. JPA Example: Order Owns OrderLine

Suppose a draft order owns its lines. When removing a line, the order must check its status, locate the right line, and update the collection. When the order is deleted per policy, its private lines are removed as well.

```java
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @OneToMany(
            mappedBy = "order",
            cascade = CascadeType.ALL,
            orphanRemoval = true
    )
    private List<OrderLineEntity> lines = new ArrayList<>();

    protected OrderEntity() {}

    public void addLine(OrderLineEntity line) {
        ensureDraft();
        lines.add(line);
        line.attachTo(this);
    }

    public void removeLine(UUID lineId) {
        ensureDraft();

        OrderLineEntity line = lines.stream()
                .filter(item -> item.hasId(lineId))
                .findFirst()
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order line not found"));

        if (lines.size() == 1) {
            throw new IllegalStateException(
                    "A draft order must contain at least one line");
        }

        lines.remove(line);
        line.detachFrom(this);
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only a draft order can be changed");
        }
    }
}

@Entity
@Table(name = "order_lines")
public class OrderLineEntity {
    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private OrderEntity order;

    private String productId;
    private int quantity;

    protected OrderLineEntity() {}

    void attachTo(OrderEntity order) {
        this.order = Objects.requireNonNull(order);
    }

    void detachFrom(OrderEntity expectedOrder) {
        if (this.order != expectedOrder) {
            throw new IllegalStateException("Unexpected order owner");
        }
        this.order = null;
    }

    boolean hasId(UUID candidate) {
        return id.equals(candidate);
    }
}
```

This example focuses on ownership and mapping; a real application needs constructors/factories, IDs, monetary values, quantity checks, equality, domain events, and mapping between domain entities and persistence entities if the two models are separated.

Key points to note:

- `OrderEntity.lines` uses `cascade = ALL` because order lines are treated as private child entities of the order in this example.
- `orphanRemoval = true` expresses that removing a line from the collection deletes the child entity upon flush.
- `OrderLineEntity.order` is the owning side of the JPA relationship because it holds the foreign key.
- `OrderEntity` remains the aggregate root in the business domain and controls the `removeLine` behavior.
- Detaching `order` from the child must stay synchronized with the collection. With a specific mapping and provider, test flush SQL and foreign key constraints to ensure the operation behaves as intended.
- Do not use this mapping as a template for `Customer`, `Product`, `Payment`, or objects with independent lifecycles.

### 7.1. Confirmed orders require different behavior

If an order has already been confirmed, `removeLine()` may reject the operation. If the business allows dropping an item after confirmation, a use case like `RequestOrderAmendment`, `CancelOrderLine`, or `ReturnOrderLine` may be needed depending on timing and policy. That can trigger refunds, inventory release, or invoice adjustments; do not use orphan removal as a substitute for a business workflow.

## 8. Example: Reference Relationships Should Not Cascade Remove

Suppose multiple orders reference one customer. The mapping might be:

```java
@Entity
public class OrderEntity {
    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private CustomerEntity customer;
}
```

Do not configure:

```java
// Inappropriate if Customer has an independent lifecycle
@ManyToOne(cascade = CascadeType.REMOVE)
private CustomerEntity customer;
```

If an order is deleted, cascade remove could propagate deletion to the referenced customer. That could break other orders or customer history.

Similarly, do not cascade remove from `Order` to `Product` in a many-to-many relationship or where multiple orders reference the same product. `Product` is typically an independent aggregate in the catalog context; an order line no longer using a product does not mean the product should be deleted.

A safe rule is to cascade remove only when the target object is genuinely a child object with a dependent lifecycle and business policy allows deleting it with the source. For references to other aggregates, normally do not cascade remove.

## 9. ORM Cascade vs. Database `ON DELETE CASCADE`

These two mechanisms share similar names but operate at different layers.

**ORM cascade** is configured in entity mappings. The ORM propagates persistence operations such as persist, merge, or remove across the object graph when the application invokes the corresponding operation.

**Database `ON DELETE CASCADE`** is a behavior of a foreign key constraint. When a parent row is deleted in the database, the database automatically deletes referencing child rows according to the constraint.

| Criterion | ORM Cascade | Database `ON DELETE CASCADE` |
| --- | --- | --- |
| Where configured | ORM mapping | Foreign key constraint in the database |
| Timing | When the ORM executes lifecycle operations | When the database executes a parent row delete |
| Scope | Object graph and configured cascade operations | Rows with dependent foreign keys |
| Callbacks/entity lifecycle | ORM can manage lifecycles of related entities | Database deletes rows without invoking ORM lifecycle callbacks per entity |
| Persistence context cache | ORM can update states of managed objects | Database does not automatically sync objects held in ORM memory |
| Technology dependency | Per JPA/provider | Per database and schema |

Do not enable both mechanisms without understanding their ordering and consequences. If the database deletes child rows directly, the ORM may still hold stale objects or cache entries in the persistence context. Conversely, if the ORM deletes each entity first, database cascade may have little left to do.

`ON DELETE CASCADE` is useful in certain schemas when dependencies are clear and referential integrity must be protected even against SQL outside the ORM. However, it does not emit domain events, invoke aggregate root behavior, or execute business processes such as refunds or revoking permissions.

## 10. Orphan Removal vs. Cascade Remove: Direct Comparison

| Scenario | `CascadeType.REMOVE` | `orphanRemoval = true` |
| --- | --- | --- |
| Calling remove on parent entity | Propagates remove to cascaded child entities | Child entities in an orphan-removal relationship are also removed when the parent is removed per JPA semantics |
| Removing child entity from collection | Does not automatically imply remove solely from cascade remove | Child entity is removed when it becomes an orphan and flushes |
| Relationship scope | Per cascade mapping | Private `OneToOne`/`OneToMany` relationships |
| Primary meaning | Propagating the remove operation | Deleting a child entity when detached from an owning relationship |
| Suitable for | Children that must be deleted when the parent is deleted | Children with no independent lifecycle outside the parent |

If you need both saving children with the parent and deleting orphans when detaching children, the mapping can use `cascade = PERSIST` or `ALL` together with `orphanRemoval = true`, depending on which operations truly need propagation.

### 10.1. Do not use orphan removal to move a child between parents

Orphan removal is designed for private children. If an entity needs to move from parent aggregate A to parent aggregate B, detaching it from A can cause the ORM to mark it for deletion. Do not rely on removing from one collection and adding to another within the same transaction as a portable transfer mechanism.

If the business permits transferring ownership, model that operation explicitly, check constraints, and choose an appropriate mapping/persistence flow. The object may not actually be an orphan-owned child and may need to be modeled as an independent entity.

## 11. Cascades Across JPA Relationship Types

### 11.1. One-to-One

A `UserProfile` may be a private extension of `UserAccount`. If the profile has no independent meaning and must end with the account, cascade and orphan removal can be appropriate.

However, if the profile has history, is referenced by other workflows, or must be retained after account closure, do not delete it automatically. Define close, archive, or retention behaviors first.

### 11.2. One-to-Many

This is common between an aggregate root and internal entities, such as `Order` - `OrderLine` or `Cart` - `CartItem`. `CascadeType.PERSIST` and `orphanRemoval = true` are often appropriate when the child genuinely depends on the parent's lifecycle.

However, `Department` - `Employee` may be a one-to-many relationship yet should not cascade remove if employees continue to exist when a department is dissolved. Distinguish ownership relationships from organizational relationships.

### 11.3. Many-to-One

This is usually the child side referencing a parent or another aggregate—for example, `OrderLine` referencing `Order`, or `Order` referencing `Customer`. Normally do not cascade remove from the many-to-one side to the referenced object because it may be shared.

In bidirectional mappings, `ManyToOne` is usually the owning side of the foreign key. This does not mean it owns the lifecycle of the object on the other side.

### 11.4. Many-to-Many

Many-to-many relationships typically represent two sets of objects with independent lifecycles, such as `Student` - `Course`, `User` - `Role`, or `Product` - `Category`. Removing an association should usually only delete the row in the join table, not the entities at either end.

Therefore, avoid cascade remove across `ManyToMany` if target objects are shared. If the relationship itself has attributes and its own lifecycle, consider modeling a join entity such as `Enrollment`, `UserRoleAssignment`, or `ProductCategoryAssignment`.

### 11.5. Reference guide table

| Relationship | Example | Are cascade remove/orphan removal usually appropriate? |
| --- | --- | --- |
| Privately owned One-to-Many | Order - OrderLine | May be appropriate if child belongs solely to parent and policy allows |
| Privately owned One-to-One | User - UserPreferences | May be appropriate if preferences have no independent lifecycle |
| Reference Many-to-One | Order - Customer | Usually do not cascade remove |
| Shared Many-to-Many | User - Role | Usually only delete the link, not entities on either end |
| One-to-Many with independent child | Department - Employee | Do not cascade remove solely because it is one-to-many |

These are suggestions, not rules that replace business analysis. Some domains have special semantics and require different decisions.

## 12. Separating Domain Aggregates from Persistence Entities

Not every DDD project maps domain entities directly with JPA annotations. Some projects use separate persistence entities and mappers to convert between the domain model and the schema.

When separating the two models:

- The domain aggregate controls behavior and invariants.
- Persistence entities represent storage structure and ORM relationships.
- The repository adapter loads the persistence graph, converts it into an aggregate, and saves changes.
- Cascades and orphan removal are configured in the persistence mapping based on ownership verified in the domain model.

Separating models can keep the domain free of ORM dependencies, though it increases mapping effort and risk of divergence. Apply it only when the benefits in boundaries, schema control, or decoupling justify the cost.

If the domain model and persistence model share classes, still uphold the rules: do not let ORM mapping dictate business behavior, do not expose operations that bypass the aggregate root, and do not over-broadly configure cascades.

## 13. Deleting, Cancelling, and Archiving Are Not the Same Lifecycle

An aggregate can have several distinct end states. An object no longer being actively used does not automatically mean its record should be deleted.

| Behavior | Example | Typical Persistence Handling |
| --- | --- | --- |
| Remove child from aggregate | Removing a line from a draft order | Update aggregate; orphan removal may delete the child row |
| Delete aggregate | Deleting an accidental draft with no references to retain | Remove root; cascade remove private children if appropriate |
| Cancel | Cancelling a confirmed order | Retain aggregate and transition status; execute compensating workflows if needed |
| Close | Closing an account | Retain data and record closing time/status |
| Archive | Archiving a completed contract | Flag or move data to archive storage |
| Erase data | Erasing data per confirmed policy | Delete/anonymize specific scope, handle copies and references |

### 13.1. Do not delete transaction history just to clean up the object graph

A delivered order may be referenced by invoices, payments, refunds, shipments, and support tickets. That data carries independent meaning. If identifying information must be erased, certain fields may need anonymization while retaining transaction figures required by policy.

### 13.2. Snapshots help preserve historical meaning

An invoice may store the customer name and billing address at the time of issuance. If it only referenced the current customer profile, a later address change could corrupt historical reports. Snapshots are a modeling decision to retain essential information at the time an event occurred.

## 14. Cascades and Domain Events

ORM cascades only perform persistence operations across an object graph. They do not automatically emit meaningful business domain events.

For example, when an `Order` is cancelled, deleting `OrderLine` rows from the database does not automatically:

- Release reserved inventory.
- Void or refund payment transactions.
- Notify the shipping carrier.
- Record the cancellation reason.
- Update projections or customer support systems.

These actions must be modeled through business behaviors and orchestration workflows. The aggregate can record `OrderCancelled`; the application layer publishes the event after changes commit or uses a Transactional Outbox. Related contexts continue processing per their contracts.

```text
CancelOrder command
       |
       v
Order aggregate checks policy
       |
       v
OrderCancelled domain event
       |
       v
Commit / Outbox
       |
       +------> Inventory releases reservation
       +------> Payment starts refund/void flow
       +------> Delivery receives cancellation request
       +------> Support/read model updates
```

If a process involves multiple steps and can fail partway through, intermediate states, retries, idempotency, and possibly a saga/process manager are required. Do not use cascade delete as a substitute for cross-context workflows.

## 15. Transactions, Flush Order, and Errors During Deletion

When an ORM deletes a parent entity or orphan, SQL statements may be issued at flush or commit. Foreign key constraints, deletion ordering, and persistence context state can all affect the outcome.

The team should watch out for:

- Whether children are deleted before parents to avoid violating foreign keys.
- Whether any entity managed in the persistence context was deleted by a database cascade.
- Whether a modified collection is synchronized with the owning side.
- Whether any detached entities or proxies are still referenced.
- Whether optimistic versions or audit listeners need to execute.
- How the transaction and application state are handled when a constraint rejects deletion.

### 15.1. Do not rely on implicit SQL ordering

Do not assume the ORM always issues SQL statements in the exact order code calls methods. ORMs may batch operations and order SQL based on dependencies or internal strategies. When a mapping has orphan removal, non-nullable foreign keys, or multiple cascades, test against the actual provider.

### 15.2. Verify state after flush

A test that only checks an in-memory collection removed a child does not prove the record was deleted. You may need to flush, clear the persistence context, and re-query the database to verify persisted state.

### 15.3. Handling constraint errors

If the database rejects a deletion because references remain, it may indicate a policy was not fully handled. The application layer should translate persistence errors into appropriate outcomes or understandable business errors rather than letting clients receive raw SQL messages.

## 16. Testing Ownership, Cascade, and Orphan Removal

Tests should prove the mapping enforces the decided lifecycle while confirming referenced objects are not accidentally deleted.

### 16.1. Testing persist cascade

Create a new aggregate with children, save the root, and verify the children are persisted properly. After clearing the persistence context, reload the root and inspect the collection.

### 16.2. Testing orphan removal

1. Create and save an order with two lines.
2. Load the order in a new transaction.
3. Invoke `removeLine()` on the root.
4. Flush and commit.
5. Clear the persistence context.
6. Verify the removed line is deleted from the database and the remaining line still exists.

Inspect both the collection and database rows. If bidirectional mapping is used, confirm the owning side was synchronized.

### 16.3. Testing cascade remove

Create an order with private lines, delete the order per policy, and verify the lines are deleted. Simultaneously create a referenced customer or product and verify they still exist.

### 16.4. Testing that shared objects are not deleted

Create two orders referencing the same customer or product. Delete one draft order per policy. Verify the remaining order and the referenced object still exist.

### 16.5. Testing disallowed states

Attempt to remove a line when the order is already confirmed or shipped. Verify the domain model rejects it or requires an appropriate amendment use case; the database is not partially altered.

### 16.6. Use the real ORM provider and database

Flush, orphan removal, cascade behavior, and generated SQL can depend on the provider. Use integration tests against the target ORM version and database, especially when mappings involve non-nullable foreign keys, database cascades, or callbacks.

## 17. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Treating JPA owning side as business ownership | Choosing the wrong object to control deletion and lifecycle | Analyze ownership in the domain before mapping |
| Adding `CascadeType.ALL` to every relationship | Deletions or updates propagate to independent entities | Choose cascades per operation and lifecycle |
| Cascading remove from `Order` to `Customer` or `Product` | Deletes objects referenced by multiple aggregates | Reference by ID or map without cascade remove |
| Enabling orphan removal on entities with independent lifecycles | Unlinking can accidentally delete entities that must remain | Use only for private children of the parent |
| Deleting children through a separate repository | Bypasses aggregate root invariants | Modify collections through root behavior |
| Updating only the inverse collection | Foreign key may not be updated as expected | Synchronize both owning side and inverse side |
| Confusing ORM cascade with database `ON DELETE CASCADE` | Misunderstanding actual callbacks, cache, and SQL | Distinguish mechanisms across layers and test |
| Using orphan removal to move a child to another parent | Entity may be marked for deletion per orphan semantics | Model transfer explicitly or redesign ownership |
| Using physical deletion instead of cancel/close/archive | Loses history and related obligations | Use lifecycle-ending behaviors with proper semantics |
| Assuming cascade emits domain events automatically | Other contexts are never notified | Create explicit events and workflows |
| Inspecting only in-memory objects | Fails to catch SQL or foreign key errors on flush | Flush, clear, and re-query the database in integration tests |

## 18. Process for Designing Ownership and Cascades

When mapping a relationship with an ORM, the team can follow these steps.

### Step 1: Determine the business meaning of both objects

Describe each object, its identity, lifecycle, and key behaviors. Avoid starting from database cardinality.

### Step 2: Determine ownership vs. reference

Ask whether the child object can exist independently, who has permission to modify it, and what happens when the link is removed. Document state-dependent exceptions.

### Step 3: Determine aggregate boundaries

If both objects must jointly protect an invariant, consider placing them in the same aggregate. Choose the root and restrict external access through the root.

### Step 4: Determine end-of-lifecycle behaviors

Distinguish remove, cancel, close, deactivate, archive, and erase. Define preconditions, permissions, history, and effects on other relationships.

### Step 5: Choose the minimal required cascade

Decide whether `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, `DETACH`, or `ALL` is needed. Do not pick `ALL` merely for convenience.

### Step 6: Decide on orphan removal

Enable `orphanRemoval = true` only when the child is a private object and detaching it from the parent means it ceases to exist in the model.

### Step 7: Design the JPA mapping

Select the owning side, `mappedBy`, foreign key, nullability, and helper methods synchronizing both sides. Clearly distinguish persistence owning side from business ownership.

### Step 8: Define database constraints

Choose `ON DELETE CASCADE`, `RESTRICT`, `SET NULL`, or other behavior based on policy and how the ORM executes. Avoid letting constraints dictate business workflows.

### Step 9: Test lifecycles and side effects

Test persist, merge, remove, orphans, surviving references, disallowed states, and flush/commit. Verify events, audits, and cross-context workflows where applicable.

## 19. Practical Principles

When using cascade and orphan removal in DDD/JPA, the team should remember:

- **Ownership is a business decision.** Determine lifecycles before configuring annotations.
- **JPA owning side is a mapping decision.** It indicates which side manages the foreign key, not who owns the lifecycle.
- **The aggregate root controls changes.** Internal entities are added, modified, and removed through root behavior.
- **Cascade only propagates persistence operations.** It does not replace domain policies or application workflows.
- **Choose minimal cascades.** Propagate only operations that are genuinely needed.
- **Use orphan removal only for private children.** Never use it for objects with independent lifecycles or shared objects.
- **Do not cascade remove arbitrarily across references.** Customer, Product, Invoice, Payment, and other aggregates are generally not deleted alongside referencing objects.
- **Distinguish ORM cascade from database cascade.** The two mechanisms have different lifecycles, caches, and callbacks.
- **Do not confuse deletion with cancellation or archiving.** Use status and domain behaviors when history must be preserved.
- **Synchronize both sides of a JPA relationship.** Especially when using `mappedBy` and bidirectional associations.
- **Test down to the real database.** Flush, clear, and verify rows and relationships after commit.
- **Coordinate across contexts with events/workflows.** ORM cascades cannot perform distributed workflows.

Ownership, cascade, and orphan removal are safe only when they accurately reflect the business lifecycle. Ownership determines which object depends on which; the aggregate root protects invariants and controls changes; cascade propagates persistence operations; orphan removal deletes private children when detached from the relationship; and database constraints protect referential integrity at the storage layer. Clearly separating these responsibilities helps teams avoid accidental data loss, preserve history, and build ORM mappings suited to the domain model.

## 20. Self-Check Questions

1. Distinguish business ownership from association/reference using the examples `Order` - `OrderLine` and `Order` - `Customer`.
2. Why does the owning side of a JPA relationship not equate to the lifecycle owner in DDD?
3. How should the aggregate root control deleting internal entities?
4. What do `CascadeType.PERSIST`, `MERGE`, and `REMOVE` mean?
5. Why should `CascadeType.ALL` not be configured by default for every association?
6. What is orphan removal, and how does it differ from cascade remove?
7. Why is `orphanRemoval = true` suitable for a private `OrderLine` yet usually unsuitable for a `Product` referenced by many orders?
8. In a bidirectional `Order` - `OrderLine` mapping, where are the owning side and inverse side? Why must both sides be synchronized?
9. Distinguish ORM cascade from database `ON DELETE CASCADE` regarding lifecycle, callbacks, and cache.
10. Why does cancelling a confirmed order usually require domain events and workflows rather than cascading row deletions?
11. In which cases must tests flush, clear the persistence context, and re-query the database?
12. Pick a relationship in your system, identify ownership/reference, aggregate root, needed cascades, whether orphan removal is appropriate, and how to test that no data is deleted by mistake.

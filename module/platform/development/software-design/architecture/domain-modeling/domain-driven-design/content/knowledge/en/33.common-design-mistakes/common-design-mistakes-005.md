# Allowing Internal Entities to Be Modified via Separate Repositories

In Domain-Driven Design (DDD), an Aggregate is a business consistency boundary. The Aggregate Root is the sole entry point for outsiders to request state changes within the Aggregate. A common design mistake is creating a separate Repository for each Entity inside an Aggregate, then letting application services or controllers load and edit child Entities directly.

For example, Order is the Aggregate Root and OrderLine is an internal Entity. If the application has an OrderRepository to save orders while also having an OrderLineRepository that allows updating individual line quantities independently, any caller can mutate part of the order without passing through Order's rules. The Aggregate Boundary then becomes merely a way of grouping classes; it no longer protects the invariants the team placed in the Aggregate.

Principle to remember: **external callers only request changes to an Aggregate through its Aggregate Root; domain Repositories are typically defined for Aggregate Roots, not for every child Entity**. Child Entities still have their own identity and behavior, yet permission to change them is controlled by the root.

## 1. What Does the Aggregate Root Protect?

An Aggregate is a cluster of domain objects treated as a consistent unit. The Aggregate Root:

- Is the external access point to the Aggregate.
- Protects invariants that must hold after every accepted transaction.
- Coordinates changes to internal Entities and Value Objects.
- Controls adding, removing, or modifying child objects.
- Is the object loaded and saved through the Aggregate's Repository.

An Entity inside an Aggregate can have its own ID, state, and behavior. However, having an identity does not automatically make it an Aggregate Root. The decisive question is: **which rules must be protected together, and which object has authority to accept changes?**

For example, an order may have these rules:

1. Only orders in DRAFT status may have lines modified.
2. A line item's quantity must be greater than 0.
3. An order must have at least one line item upon confirmation.
4. The order total must be computed from valid line items.
5. Once an order is CONFIRMED, quantities cannot be silently changed.

If OrderLine is modified independently, rules spanning the entire Order can be bypassed.

## 2. Example: Order and OrderLine

Suppose the model has this structure:

~~~text
Order (Aggregate Root)
--------------------------------
orderId
customerId
status
version
lines

OrderLine (Internal Entity)
--------------------------------
lineId
productId
quantity
unitPrice
~~~

OrderLine is an Entity because each line has identity within the order's scope and can be modified during the order's lifecycle. Yet Order bears responsibility for deciding whether a line can be added, edited, or removed.

A sound design typically exposes only:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

The application service loads Order, asks the root to perform behavior, and then saves the Aggregate. There is no need for a public domain repository for OrderLine.

## 3. Anti-Pattern: Separate Repository for a Child Entity

A commonly encountered design:

~~~java
public interface OrderLineRepository {
    Optional<OrderLine> findById(OrderLineId id);
    void save(OrderLine line);
}
~~~

An application service might use it as follows:

~~~java
@Transactional
public void changeLineQuantity(
    OrderLineId lineId,
    int newQuantity
) {
    OrderLine line = orderLines.findById(lineId)
        .orElseThrow(OrderLineNotFound::new);

    line.changeQuantity(newQuantity);
    orderLines.save(line);
}
~~~

This code allows modifying a line item without loading Order. It does not check order status, does not ask the root for approval, and has no opportunity to enforce Aggregate-level invariants.

For example, the order is already confirmed, yet OrderLineRepository still lets the quantity change. The line item can become out of sync with the order total, reserved stock, invoice, or events already emitted for the order.

The issue is not the interface name. Whether called a DAO, service, or gateway, if the application layer can load and persist a child Entity independently to mutate business state, the Aggregate Root has been bypassed.

## 4. Why Modifying Child Entities Directly Weakens the Aggregate

**Bypasses root invariants**

The root may contain rules spanning the entire Aggregate. Editing a child directly checks at most the child's local rules, if any.

**Creates multiple write entry points**

Any caller can locate the child repository and change data. Business rules become scattered across controllers, application services, domain services, and persistence adapters.

**Breaks transaction boundaries**

An operation that appears to edit just one line item may need to update totals, order status, or related reservations. Saving only the child can omit other necessary updates.

**Complicates concurrency control**

Optimistic locking or versioning is usually placed on the Aggregate Root to serialize changes that could affect invariants. Updating a child independently may fail to check the root's version, allowing two transactions together to break rules.

**Distorts domain event semantics**

An event like OrderLineQuantityChanged may need to be emitted alongside Order's business decision. If the child is modified outside the root, the event may be missing or fail to reflect overall state.

**Creates coupling to persistence structure**

Consumers start depending on the child's table or ORM mapping. When the Aggregate changes structure, those callers must change too.

## 5. Correct Design: Ask the Aggregate Root to Perform Behavior

Instead of letting callers update OrderLine, provide a behavior on Order:

~~~java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status;

    public void changeLineQuantity(
        OrderLineId lineId,
        int newQuantity
    ) {
        requireDraft();

        OrderLine line = lines.stream()
            .filter(candidate -> candidate.hasId(lineId))
            .findFirst()
            .orElseThrow(OrderLineNotFound::new);

        line.changeQuantity(newQuantity);
        recalculateTotals();
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderCannotBeChanged(status);
        }
    }

    private void recalculateTotals() {
        // Recalculate totals according to Order's policy.
    }
}
~~~

OrderLine still has behavior to change quantity, yet that behavior is not public to the application layer:

~~~java
public final class OrderLine {
    private final OrderLineId id;
    private final ProductId productId;
    private int quantity;
    private final Money unitPrice;

    void changeQuantity(int newQuantity) {
        if (newQuantity <= 0) {
            throw new InvalidOrderLineQuantity();
        }
        this.quantity = newQuantity;
    }

    boolean hasId(OrderLineId candidate) {
        return id.equals(candidate);
    }
}
~~~

In the example, `changeQuantity()` has package visibility so only classes in the domain package can invoke it. Depending on module layout, other encapsulation mechanisms can ensure the application layer never receives a mutable reference to the child.

The root checks order status, locates the right line, instructs the child to update, and updates aggregate-wide derived data. Local rules stay in OrderLine; Aggregate-wide rules live in Order.

## 6. Application Service Works Only with the Root's Repository

The use case becomes clear:

~~~java
@Service
public class ChangeOrderLineQuantityHandler {
    private final OrderRepository orders;

    public ChangeOrderLineQuantityHandler(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void handle(ChangeOrderLineQuantity command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFound::new);

        order.changeLineQuantity(
            command.lineId(),
            command.newQuantity()
        );

        orders.save(order);
    }
}
~~~

The application service orchestrates the use case and transaction. It does not look up OrderLine itself, mutate fields itself, or recompute order invariants itself. It asks the Aggregate Root to execute behavior.

This also helps the application layer speak the business language: "change the order's line quantity" instead of "load row and update quantity column".

## 7. Do Not Expose Mutable Collections of Child Entities

Even when only OrderRepository exists, the Aggregate can still be bypassed if the root returns a mutable collection or child references that callers can mutate directly.

Avoid:

~~~java
public List<OrderLine> lines() {
    return lines;
}
~~~

Callers can delete or add elements directly:

~~~java
order.lines().clear();
~~~

Return an unmodifiable view instead:

~~~java
public List<OrderLineView> lineItems() {
    return lines.stream()
        .map(line -> new OrderLineView(
            line.id(),
            line.productId(),
            line.quantity(),
            line.unitPrice()
        ))
        .toList();
}
~~~

Returning `List.copyOf(lines)` prevents callers from adding/removing elements in the list, yet they could still invoke mutable methods on each child if those methods are public. Therefore, protect both the collection and the child's mutating API.

For queries, return immutable DTOs or projections. For commands, ask the root to perform behavior.

## 8. The Aggregate Root's Repository Saves the Whole Aggregate as a Unit

Order's repository is responsible for loading and saving the necessary state of the entire Aggregate:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

With an ORM like JPA, the implementation can use cascading to persist child Entities when saving the root:

~~~java
@Entity
class OrderRecord {
    @Id
    private UUID id;

    @Version
    private long version;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLineRecord> lines = new ArrayList<>();
}
~~~

`OrderLineRecord` can be a separate persistence entity for ORM table mapping. That does not mean it needs a separate domain Repository. The OrderRepository adapter manages translating and saving the entire Aggregate according to the mapping.

Cascade is a persistence mechanism; it does not protect invariants by itself. The root must still control changes in the domain model, and the transaction must ensure updates commit consistently.

## 9. Distinguishing Repositories from DAOs or Read Queries

Not every query against the `order_lines` table violates the Aggregate Boundary.

You may have:

- Order's Repository used to load and save the Aggregate.
- A query service reading OrderLineView for screens or reports.
- Read models/projections optimized for search.
- Internal persistence DAOs used by the OrderRepository adapter.

The distinction is business write authority. Queries may read child data without loading the entire Aggregate if the use case only needs display or analytics. However, a business write path should not update a child independently and bypass the root.

Query example:

~~~java
public interface OrderLineQueries {
    List<OrderLineView> findViewsByOrderId(OrderId id);
}
~~~

This interface returns read data only. It does not offer `save(OrderLine)` or `changeQuantity()` to mutate business state.

CQRS allows read models to have a different structure from the Aggregate. Read models can be updated via projections or event handlers, yet the primary write source must still pass through the Aggregate Root.

## 10. Transactions and Consistency

Suppose changing a line quantity requires:

1. Checking that the order is still in DRAFT status.
2. Checking that the quantity is valid.
3. Updating the line item.
4. Recalculating totals.
5. Updating the order's version.
6. Emitting a domain event if the business requires it.

Steps belonging to the same Aggregate must be handled within an appropriate transaction. A separate child repository could commit step 3 alone, leaving overall state invalid.

Wrapping both repositories in a database transaction does not automatically make the design right. If the application service calls `OrderLineRepository.save()` and then updates Order fields itself, invariants remain outside the Aggregate Root and other callers can repeat the mistake.

The transaction boundary should enclose the use case, while authority to decide changes stays with the Aggregate Root.

## 11. Concurrency: Root Version Protects Changes

Suppose two requests concurrently edit two different lines of an order. If order rules involve total amount, line count, or shared status, the two operations can still conflict even though they edit different children.

Optimistic locking on the Aggregate Root detects when one transaction modified the Aggregate since another transaction read it:

~~~java
@Entity
class OrderRecord {
    @Id
    private UUID id;

    @Version
    private long version;
}
~~~

If the second transaction writes with a stale version, the persistence layer reports a conflict. The application can reload the Aggregate, re-evaluate the command, and return an appropriate result.

Note with ORMs: do not assume every field change on a child Entity automatically increments the root's version. With JPA, modifying an attribute on `OrderLineRecord` may update only the line row; the version on `OrderRecord` does not necessarily increment if the root is not dirty or collection mapping shows no change. Explicitly configure and test Aggregate-level versioning, such as force-incrementing a lock on the root, intentionally bumping the root version, or using appropriate locking. A `@Version` annotation on the root alone does not guarantee every child update is protected.

If a child is updated through a separate repository without checking the root's version, two transactions can both commit successfully while an order-level invariant is broken. Versioning must sit at the boundary protecting the rules, not merely per table.

Not every Aggregate mandates optimistic locking; choice depends on persistence and concurrency models. Yet if multiple changes can affect the same invariant, a synchronization mechanism is needed at the right boundary.

## 12. Domain Events Should Be Emitted from the Root's Decision

When a line quantity changes, emitting `OrderLineQuantityChanged` may be required. The root is where validity under current order status is known and related data is updated.

~~~java
public void changeLineQuantity(
    OrderLineId lineId,
    int newQuantity
) {
    requireDraft();
    OrderLine line = findLine(lineId);
    int previousQuantity = line.quantity();
    line.changeQuantity(newQuantity);
    recalculateTotals();
    registerEvent(new OrderLineQuantityChanged(
        id,
        lineId,
        previousQuantity,
        newQuantity
    ));
}
~~~

A Domain Event reflects a fact accepted by the Aggregate. The application/infrastructure layer is responsible for saving or publishing events via an appropriate mechanism, such as transactional outbox. A child should not publish messages directly to a message broker bypassing the root's decision.

If a child change has independent business meaning, needs no impact on the root's invariants, and can exist independently, that may be a sign the child should actually be its own Aggregate Root. Decide from the model, not merely from a desire to emit events.

## 13. When Should a Child Entity Actually Become an Aggregate Root?

Not every object once called a child must stay inside a large Aggregate forever. It can be extracted into its own Aggregate Root if:

- It has an independent lifecycle from the current Aggregate.
- It needs to be accessed and modified independently across many use cases.
- Its invariants can be protected separately.
- Its changes do not require an atomic transaction with the old root.
- Multiple other Aggregates reference it by ID rather than holding a mutable object.
- The new boundary reduces size, contention, or coupling.

For example, Product usually should not be a child Entity of every Order. Products have independent lifecycles, prices, and existence rules; Order stores only `ProductId` and snapshots of name/price at placement time.

If OrderLine needs an independent lifecycle, is managed separately by many workflows, and no longer needs atomic invariants with Order, the team can consider modeling it as a new Aggregate Root. Even then, clarify synchronization between Order and the new object; you cannot just add a repository while keeping old assumptions.

## 14. Splitting Aggregates Can Introduce Eventual Consistency

When extracting a child Entity into an Aggregate Root, some rules previously protected in one transaction may turn into multi-step workflows.

For example:

- Order emits `OrderLineChangeRequested`.
- OrderLine or another context processes the request.
- The result comes back via an event.
- Order updates state based on the result.

Or the new root can receive commands directly and emit events so consumers update projections.

These approaches require:

- Explicitly modeled intermediate states.
- Message idempotency and duplicate handling.
- Retry, timeout, and dead-letter handling.
- Compensation if the workflow cannot complete.
- User understanding of eventual consistency when needed.

Do not split an Aggregate merely to reduce loaded objects if the business still requires invariants protected atomically across the whole data set.

## 15. Signs the Aggregate Boundary Is Too Large

If an Order contains tens of thousands of lines and every edit must load all data, the Aggregate may be too large or the consistency boundary may be misplaced.

Consider:

- Do child Entities truly need to change atomically with the root?
- Do some objects have independent lifecycles and invariants?
- Can other Aggregates be referenced by ID instead of embedding full objects?
- Are some behaviors pure queries that can use a read model?
- Can workflows be broken into steps with eventual consistency?

The solution is not creating a Repository for each child while still claiming they belong to the same Aggregate. Redesign the Aggregate Boundary if children need independent mutation rights.

## 16. Common Mistakes When Designing Repositories for Aggregates

**Creating a Repository for every Entity.** This turns an Aggregate into a group of classes with no control point. Define Repositories by Aggregate Root.

**Letting application services edit children directly.** Root-level invariants get bypassed. Route mutation behaviors through the root.

**Returning mutable collections.** Callers can add/remove children without passing rules. Return immutable views and keep mutating APIs internal.

**Assuming cascade means Aggregate protection.** Cascade only controls how the ORM saves/deletes associations; it does not check business rules.

**Using a shared transaction to justify a child repository.** The transaction may be atomic at the database level yet the domain still has multiple write paths bypassing the root.

**Reading a child via a query and using that object to write.** Query models may be stale or missing Aggregate state. Commands should load the root or call the owner.

**Splitting a child into a root solely to avoid loading data.** If invariants still need atomic transactions, splitting weakens consistency.

**Failing to control concurrency at the root.** Two operations on different children can still collide through shared invariants. Use appropriate versioning/locking at the boundary.

**Letting a child publish integration events itself.** Events could fire before the Aggregate accepts or commits. The root records events; adapters publish after commit or via outbox.

## 17. Review Process for an Existing Child Repository

If the codebase currently has `OrderLineRepository`, evaluate it in these steps:

1. **Find all callers:** are controllers, application services, batch jobs, and message handlers using it?
2. **Identify operation types:** does the repository only read projections or can it mutate business state?
3. **List invariants:** which rules involve both Order and OrderLine?
4. **Check ownership:** who has authority to accept changes to quantity, price, or lifecycle?
5. **Check transactions:** do related changes commit together?
6. **Check concurrency:** is the Aggregate Root's version checked?
7. **Migrate write paths:** move modification operations into Order behaviors and persist only through OrderRepository.
8. **Keep read paths if needed:** replace write repositories with read-only query projections.
9. **Remove legacy write paths:** once all callers have migrated, remove `save(OrderLine)` from the public API.
10. **Add tests:** verify children cannot be mutated when the root is in a disallowed state and invariants always hold.

Do not delete a repository before identifying its callers and actual role. If it is only an internal DAO inside `OrderRepository`'s implementation, it can stay in infrastructure without being exposed as a domain Repository to the application layer.

## 18. Example Tests Protecting the Aggregate Boundary

Tests should verify business behavior through the root:

~~~java
class OrderTest {
    @Test
    void cannotChangeLineQuantityAfterConfirmation() {
        Order order = anOrderWithOneLine();
        OrderLineId lineId = order.firstLineId();
        order.confirm();

        assertThrows(
            OrderCannotBeChanged.class,
            () -> order.changeLineQuantity(lineId, 3)
        );
    }

    @Test
    void rejectsNonPositiveLineQuantity() {
        Order order = anOrderWithOneLine();
        OrderLineId lineId = order.firstLineId();

        assertThrows(
            InvalidOrderLineQuantity.class,
            () -> order.changeLineQuantity(lineId, 0)
        );
    }
}
~~~

Factory and helper names in the example (`anOrderWithOneLine`, `firstLineId`) are illustrative test helpers. Real tests should instantiate the Aggregate through valid APIs and assert state after behavior.

Integration tests can be added to verify that the repository loads all children, saves changes alongside the root, and optimistic locking detects conflicts. Domain unit tests should still run independently of Spring and databases.

## 19. Design Checklist

- Is the public Repository defined for the Aggregate Root?
- Does the application service load the root before modifying a child Entity?
- Do all commands modifying children pass through the root's behavior?
- Does the root enforce invariants spanning the entire Aggregate?
- Do child Entities avoid exposing mutable APIs to external callers?
- Are child collections protected from direct modification?
- Does the repository adapter persist the entire Aggregate with appropriate mapping?
- Are domain Repositories distinguished from internal DAOs and query projections?
- Does the transaction boundary enclose the use case?
- Does concurrency control properly protect Aggregate-level invariants?
- Do Domain Events reflect changes accepted by the root?
- If a child needs independent mutation, has the Aggregate Boundary been reconsidered?
- If splitting Aggregates, are consistency and the new coordination workflow clear?

## 20. Principle to Remember

A Repository should not be created for every Entity simply because each Entity has its own table or class. In DDD, a Repository typically represents how an Aggregate Root is loaded and saved. Internal Entities can have their own identity and behavior, yet business changes must pass through the root to protect invariants, transaction boundaries, and concurrency.

If a child genuinely needs independent access and modification, revisit the Aggregate Boundary and determine whether it should become its own Aggregate Root. When doing so, redesign consistency and how Aggregates coordinate. Do not keep a child inside an Aggregate while simultaneously opening a separate Repository for outsiders to modify it directly; doing so destroys the very boundary the Aggregate was created to protect.

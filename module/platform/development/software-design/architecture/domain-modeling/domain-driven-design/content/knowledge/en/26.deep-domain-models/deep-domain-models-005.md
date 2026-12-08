# Refactoring Names, Relationships, and Boundaries Around New Understanding

A good domain model reflects how the business actually understands and runs its work. When a development team first starts a project, understanding is often incomplete: one word may be used for multiple concepts, a process may be treated as a simple status, or multiple objects with different lifecycles may be lumped into one Entity. As the team talks with domain experts and observes more real-world cases, they may discover that the initial model no longer expresses the domain accurately.

In Domain-Driven Design (DDD), changing the model as understanding grows is part of building a deep domain model. Refactoring is not merely renaming classes or reorganizing packages. It can require distinguishing concepts previously called by one name, changing relationships between Entities and Value Objects, splitting or merging Aggregates, adjusting Bounded Context boundaries, and migrating existing data.

This lesson explains how to recognize when a model no longer fits, how to rename using the domain language, how to reshape relationships and boundaries around invariants, and how to execute safe transitions across code, databases, and integration contracts. The running example starts from a simple Order model and refines it into the concepts of Sales Order, Fulfillment Order, Invoice, Buyer, and Delivery Recipient.

## 1. Domain Models Must Evolve Alongside Understanding

### 1.1. The Initial Model Is Always a Hypothesis

When beginning to explore a domain, the development team usually forms a tentative model. That model aids discussion and experimentation, yet it may not reflect all rules accurately.

For example, initially the sales team says: "A customer places an order, the order is delivered, and then an invoice is issued." The development team creates an `Order` Entity with properties:

- `Customer`.
- `OrderLines`.
- `Shipment`.
- `Invoice`.
- `Status`.

The model may run, yet it assumes that the buyer, delivery recipient, and invoice recipient are always the same person; one order has only one shipment; the invoice is always created after delivery; and all objects share one lifecycle.

After further discussions, the business team explains:

- A buyer can place an order to be sent to someone else.
- One order can be split into multiple shipments from different warehouses.
- Invoices are issued under separate accounting rules.
- Delivery is managed by the Fulfillment department, not Sales.
- A shipment can fail or be re-attempted while the sales order still exists.

This new information changes the model's meaning. Keeping `Order` unchanged and merely adding more fields makes the class increasingly complex while still obscuring ownership and lifecycles.

### 1.2. A Deep Domain Model Is Not a More Complex Model

A deep model expresses the important rules and distinctions of the domain. It can make certain concepts clearer and eliminate unnecessary structures.

A good model helps answer:

- What does this object represent in the business?
- Who has the authority to change it?
- Which states does it pass through?
- Which rules must always hold?
- Does it share the same lifecycle as the object it references?
- Which terms help experts and programmers understand the exact same idea?

The goal is not to create as many classes or abstractions as possible. The goal is to model the distinctions that truly matter.

### 1.3. Model Refactoring Is a Continuous Learning Activity

A refactoring effort can start from a new business example, an exception the old model cannot explain, or a discussion revealing that two teams use the same word with two different meanings.

The typical cycle is:

1. Collect examples and how experts describe the work.
2. Form hypotheses about concepts and rules.
3. Test hypotheses against real scenarios.
4. Adjust names, relationships, or boundaries.
5. Update code, data, and related contracts.
6. Verify that the new model expresses the discovered rules accurately.

Every change should rest on business evidence, not merely developer design preferences.

## 2. Signs That the Current Model Needs Refactoring

### 2.1. One Name Represents Multiple Concepts

If the same word is used in several conversations yet each group understands it differently, the model may be conflating separate concepts.

For example, the word `Customer` could refer to:

- The buyer responsible for placing the order.
- The recipient receiving the parcel.
- The entity receiving the invoice.
- The organization signing the contract.
- The payer making the payment.

In simple cases, all roles might be the same person. Yet when the business allows distinct roles, a single `customerId` field no longer carries enough meaning.

### 2.2. One Status Hides Multiple Lifecycles

A single `status` field may be used to describe sales order, shipping, and invoicing simultaneously:

~~~java
enum OrderStatus {
    CREATED,
    CONFIRMED,
    SHIPPED,
    DELIVERED,
    INVOICED,
    CANCELLED
}
~~~

These states do not necessarily belong to the same state machine. An order may be confirmed yet unshipped; a shipment may be delivered while the invoice has not been issued; an invoice may be issued and later adjusted.

If every process updates the same `OrderStatus`, transitions easily conflict and parallel states cannot be expressed.

### 2.3. An Entity Has Too Many Reasons to Change

If `Order` must change whenever sales policies, warehouse rules, shipping, accounting, and payment rules change, it may be taking on responsibilities from multiple models.

Consider:

- Are the rules owned by the same domain expert?
- Do the data fields change together?
- Does a change in one department require changing the state of another department's part?
- Can the concepts be modeled as independent Aggregates coordinated via events?

Multiple reasons to change are a signal to review boundaries, though not by themselves an automatic mandate to split classes or Aggregates.

### 2.4. Code Frequently Requires Explanatory Comments

Comments such as "customer here is actually the invoice recipient," "shipmentStatus only applies to the final delivery," or "if the order uses multiple warehouses, this field means something else" usually show that names and structure no longer reflect the domain language.

A good model makes meaning visible directly in type names, relationships, and behaviors.

### 2.5. Rules Can Only Be Checked in Many Scattered Places

If the same condition is checked across controllers, services, repositories, and batch jobs, the model may not have clearly assigned who owns the decision.

For example, the rule "only confirmed orders enter delivery processing" should have a responsible subject issuing or accepting the appropriate behavior, rather than every adapter interpreting statuses on its own.

## 3. Rediscovering Language and Naming Accurately

### 3.1. Start from the Words Experts Use

When a word seems ambiguous, ask for concrete examples:

- Is "the person placing the order" always "the person receiving the goods"?
- Does "completed order" mean delivered, paid, or invoiced?
- Does "cancel order" cancel shipments and already issued invoices?
- Does "delivery" mean one delivery attempt or the entire order fulfillment process?

Real examples distinguish meaning better than asking for an abstract definition.

### 3.2. Name by Role and Context

Instead of one `Customer` type used everywhere, you may need:

- `Buyer`: person or organization making the purchase.
- `DeliveryRecipient`: person receiving the shipment.
- `BillToParty`: party receiving the invoice.
- `AccountHolder`: party owning the payment account.

These names do not automatically imply four separate Entities. Some may be roles of the same Party, some may be snapshot Value Objects, or IDs referencing an Aggregate in another context. The decision depends on identity, lifecycle, and business rules.

### 3.3. Use Verbs to Clarify Behavior

Behavior names must also reflect what happens:

- `confirmSalesOrder()` instead of `process()`.
- `assignDelivery()` instead of `updateStatus()`.
- `issueInvoice()` instead of `completeOrder()`.
- `recordDeliveryAttempt()` instead of `setDelivered()`.

A clear verb tells readers which decision is being executed and avoids generic methods mutating unrelated states.

### 3.4. Ubiquitous Language Must Be Consistent in Code and Conversation

Once the team agrees on `SalesOrder`, that name should appear in:

- Business documentation.
- Entities and Aggregate Roots.
- Repositories.
- Domain Events.
- API contracts when exposing this concept.
- Test cases.
- Logs and metrics where traceability is needed.

Internal names do not always have to leak into external APIs. However, translation layers must map cleanly so meaning is not lost.

### 3.5. Do Not Rename Just to Follow Trends

A new name does not make a model deeper by itself. If `Order` already has a clear definition, a single lifecycle, and shared understanding across stakeholders, renaming it to `SalesOrderAggregateRoot` may simply make code more verbose.

Rename when there is evidence that the old name is ambiguous, semantically wrong, or hides an important business distinction.

## 4. Example of Rediscovering the Order Model

### 4.1. Initial Model

Suppose the application currently uses one Aggregate:

~~~java
public class Order {

    private OrderId id;
    private Customer customer;
    private List<OrderLine> lines;
    private Shipment shipment;
    private Invoice invoice;
    private OrderStatus status;

    public void confirm() {
        // check sales conditions
        // reserve inventory
        // create shipment
        // issue invoice
        status = OrderStatus.CONFIRMED;
    }

    public void markDelivered() {
        shipment.markDelivered();
        status = OrderStatus.DELIVERED;
    }
}
~~~

This model contains several hidden assumptions:

- `Customer` has only one role.
- `Shipment` is a single object owned by `Order`.
- `Invoice` lives within the same lifecycle as `Order`.
- Confirming an order simultaneously executes multiple steps across departments.
- `OrderStatus` describes all progress.

As the business expands, these assumptions no longer hold.

### 4.2. Collecting Counterexamples

Domain experts provide scenarios:

| Scenario | Where the Old Model Struggles |
|---|---|
| Buyer orders a gift for someone else | Does not distinguish Buyer and Delivery Recipient |
| Order has items in two warehouses | One Shipment cannot represent multiple delivery batches |
| Delivery fails and is re-attempted | Cannot store history of multiple delivery attempts |
| Invoice is issued after partial delivery | Invoice does not share status with Order |
| Invoice is adjusted | Should not directly mutate sales order status |
| An order is cancelled after stock reservation | Must coordinate stock release and order update |

These scenarios prove the model needs to distinguish concepts and lifecycles.

### 4.3. Model After Deeper Understanding

It can be modeled as:

~~~text
Sales Context
    SalesOrder (Aggregate Root)
        SalesOrderId
        BuyerId
        DeliveryAddressSnapshot
        BillToPartySnapshot
        SalesOrderLine[]
        SalesOrderStatus

Fulfillment Context
    FulfillmentOrder (Aggregate Root)
        FulfillmentOrderId
        SourceSalesOrderId
        FulfillmentLine[]
        DeliveryAssignment[]
        FulfillmentStatus

Billing Context
    Invoice (Aggregate Root)
        InvoiceId
        SourceSalesOrderId
        BillToParty
        InvoiceLine[]
        InvoiceStatus
~~~

`SalesOrder` owns the commercial decision. `FulfillmentOrder` owns delivery execution. `Invoice` owns the accounting document. Aggregates reference their origin by ID per contract rather than sharing internal object graphs directly.

### 4.4. A New Model Does Not Require Synchronous Processes

After confirming `SalesOrder`, Sales can emit `SalesOrderConfirmed`. Fulfillment receives the event and creates one or more `FulfillmentOrder`s. Billing can receive the event or an appropriate business signal to create an invoice per policy.

If a step fails, orchestration handles retries, waiting states, or compensating actions. You should not hold a single database transaction spanning Sales, Fulfillment, and Billing just to make the model look like a single object.

## 5. Refactoring Relationships Between Entities and Value Objects

### 5.1. Distinguishing Identity from Value

An Entity is identified by an ID. A Value Object is defined by its attribute values and is typically immutable.

Examples:

- `SalesOrder` is an Entity/Aggregate Root.
- `SalesOrderLine` can be an internal Entity if it needs its own identity or lifecycle within the Aggregate.
- `Money` is a Value Object.
- `DeliveryAddressSnapshot` is a Value Object if it merely records the address at order placement time.
- `BuyerId` is a Value Object representing a reference identifier.

If an object is merely a bundle of data with no independent lifecycle, do not make it an Entity just because it has many fields.

### 5.2. Turning an Attribute into a Value Object When Meaning Matters

The initial model might store:

~~~java
private String currency;
private BigDecimal total;
~~~

Once currency rules become clear, this can become:

~~~java
public record Money(
    BigDecimal amount,
    Currency currency
) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }
}
~~~

`Money` consolidates rules on currency, comparisons, addition/subtraction, and rounding into a meaningful type. Converting to it requires reviewing old calculations to avoid unintended semantic changes.

### 5.3. Converting an Entity to a Value Object or Vice Versa

A concept may initially be modeled at the wrong level.

For instance, `DeliveryAddress` might initially be created as an Entity with an `AddressId`. After investigation, the team finds that an order's address is only a snapshot at purchase time; updating a customer's address book must not alter past orders. In that case, the address snapshot can be a Value Object inside `SalesOrder`.

Conversely, if the business manages a pickup/delivery location with its own identity, history, operational status, and many orders referencing it, `Warehouse` or `DeliveryLocation` may be a separate Entity or Aggregate.

The deciding factor is business identity and lifecycle, not field count.

### 5.4. Use Snapshots When Historical Meaning Must Be Preserved

A `SalesOrderLine` can store:

~~~java
public record ProductSnapshot(
    ProductId productId,
    String productName,
    String sku,
    Money unitPrice
) {
}
~~~

The snapshot preserves product name, SKU, and unit price at order time. It keeps order history intact when the Catalog updates current names or prices.

A snapshot does not mean `Order` owns the Product Catalog. It only stores the data needed to preserve the transaction.

## 6. Refactoring Relationships Between Objects

### 6.1. Code References Do Not Mean Ownership

An object reference field can mislead readers into thinking one object owns the other:

~~~java
private Customer customer;
~~~

Yet the business relationship may only be a reference. If `Customer` belongs to the Customer Context, `SalesOrder` should not mutate `Customer` state directly through that reference.

You can use:

~~~java
private BuyerId buyerId;
~~~

When names or display details are needed, a query service retrieves data through an appropriate API or read model.

### 6.2. Distinguish Association, Ownership, and Lifecycle

When examining a relationship, ask:

- Do two objects merely need to know about each other, or does one own the other's lifecycle?
- Does deleting the parent make the child meaningless?
- Can the child be accessed or modified independently?
- Which rules must be enforced atomically?
- Can the relationship be one-to-many or many-to-many in the business?

For example, `SalesOrder` owns its own order lines. When an order is deleted under retention policy, its lines have no independent meaning. By contrast, the Product Catalog has its own lifecycle and is not deleted when an order is cancelled.

### 6.3. Cardinality Must Come from the Business

Do not assume every relationship is one-to-one just because the initial model had a single field.

Examples:
- One `SalesOrder` can have multiple `FulfillmentOrder`s.
- One `FulfillmentOrder` can have multiple `DeliveryAttempt`s.
- One `SalesOrder` can have multiple `Invoice`s or `CreditNote`s depending on policy.
- One `Buyer` can place multiple `SalesOrder`s.

Cardinality must be verified against real scenarios, not solely from current sample data.

### 6.4. Reference Between Aggregates by ID

One Aggregate typically references another Aggregate by ID. This preserves change boundaries and avoids loading entire object graphs.

~~~java
public final class SalesOrder {

    private final SalesOrderId id;
    private final BuyerId buyerId;

    // Components belonging to the SalesOrder Aggregate

    public SalesOrderId id() {
        return id;
    }

    public BuyerId buyerId() {
        return buyerId;
    }
}
~~~

If Buyer details are needed for display, the application/query layer fetches them separately. `SalesOrder` behaviors should not call the Buyer repository directly to coordinate multiple Aggregates.

## 7. Redefining Aggregate Boundaries Around Invariants

### 7.1. Aggregate Boundaries Are Decided by Consistency Rules

An Aggregate is a consistency boundary. The Aggregate Root protects the invariants of its internal members.

For example, `SalesOrder` can protect:

- Only orders in `Draft` status may modify lines.
- Each line item quantity must be positive.
- Total amount is computed from the lines and locked pricing policy.
- Only valid orders may be confirmed.
- After confirmation, key commercial attributes must not be arbitrarily modified.

Order lines belong in the same Aggregate if they must change together with `SalesOrder` to uphold these invariants.

### 7.2. Do Not Group Objects Just Because They Are Related

`Shipment`, `Invoice`, and `Payment` may reference `SalesOrder` while having their own lifecycles, states, and domain expert owners. They do not necessarily belong inside the `SalesOrder` Aggregate.

A large Aggregate can force the system to load and lock lots of data for a small edit. It also increases update contention among independent operations.

### 7.3. Do Not Split Aggregates Just Because a Class Is Long

If an invariant must be protected synchronously across objects, splitting them apart can make the rule hard to enforce.

For example, if `SalesOrder` must compute the total from all `OrderLine`s before confirmation, moving `OrderLine` into an independent Aggregate introduces a new coordination problem. You need a clear business reason and a suitable consistency strategy before splitting.

### 7.4. Signs a Boundary Needs Review

- The Aggregate routinely loads a very large collection.
- Multiple use cases update independent parts yet continually collide on version conflicts.
- Child objects have their own lifecycles and rules.
- A business change in another context frequently forces this Aggregate to change.
- Distinct invariants can be identified for each group of data.
- Coordination between groups can tolerate eventual consistency.

These are signals to investigate, not automatic rules to split.

### 7.5. When Should Split Aggregates Be Merged Back Together?

Further discovery may also reveal that two previously separated Aggregates actually protect the same invariant and always change as one business unit.

For example, a team once split `Order` and `OrderLine` into two Aggregates to make editing individual lines easier. After clarifying rules, experts confirm that total amount and confirmation state must be computed across all lines in a single decision; a line cannot be added or removed independently once confirmed. If every valid operation must load and coordinate both Aggregates, splitting creates unnecessary complexity.

Consider merging when:

- An invariant must strictly be enforced atomically across both data groups.
- Both groups share the same decision owner and tightly coupled lifecycles.
- Operations almost always load and update both together.
- Coordination and intermediate-state handling costs outweigh the benefits of splitting.

Before merging, check data size, update frequency, and contention levels. Merging Aggregates does not mean merging every related table or Bounded Context.

## 8. Refactoring Bounded Contexts and Context Maps

### 8.1. When Does a Concept Need Its Own Context?

If a business area has its own language, model, and rules, it may need its own Bounded Context. For instance, Order in Sales and Order in Fulfillment are not necessarily the same model.

Sales focuses on commercial commitments with the buyer. Fulfillment focuses on picking, packing, and delivery. Billing focuses on accounting documents and payment obligations.

Sharing an external name does not mean sharing internal classes.

### 8.2. Context Maps Describe Relationships Between Models

A Context Map can illustrate:

~~~text
Sales Context
    |
    | SalesOrderConfirmed
    v
Fulfillment Context

Sales Context
    |
    | SalesOrderConfirmed / Billing instruction
    v
Billing Context

Fulfillment Context
    |
    | DeliveryCompleted
    v
Sales Context
~~~

The diagram shows the direction of information exchange; it does not mean the contexts share Entities or databases.

### 8.3. Anti-Corruption Layers Protect Internal Language

When a context receives data from another context or partner, an ACL translates external contracts into the internal model.

For example, Fulfillment receives `SalesOrderConfirmed` and creates a `FulfillmentOrder`. It can map `SalesOrderId` to `SourceSalesOrderId` inside its own model. Sales data types and rules do not need to be imported directly into Fulfillment's Domain Model.

### 8.4. Choose Integration Relationships Based on Reality

Depending on dependency levels and power dynamics between teams, you can use:
- Customer/Supplier.
- Conformist.
- Anti-Corruption Layer.
- Published Language.
- Open Host Service.
- Shared Kernel when part of the model genuinely must be shared and jointly governed.

Do not pick a pattern just because its name sounds fitting. Determine who controls the contract, who bears the cost of change, and how strongly the consumer must protect its model.

### 8.5. When Should You Consider Merging Bounded Contexts?

A context boundary may have been drawn prematurely or for technical organizational reasons. After deeper domain understanding, you may see two contexts use the same language, the same model, and the same team responsible for decisions; the translation layer between them merely adds cost without protecting any real business difference.

In that case, you can consider unifying the models or reorganizing contexts. However, do not merge merely because two systems share an Entity or a database. Check:

- Do terms have the exact same meaning across all use cases?
- Do rules and changes share the same owner?
- Is there any need to keep two distinct state machines and policies?
- Would merging force one team to own a domain it does not control?
- Does the current integration contract protect a necessary distinction?

If two teams truly have different languages or ownership, keeping separate Bounded Contexts and improving contracts is usually better. If merging, plan data migration, APIs, events, and operational ownership as a controlled architectural change.

## 9. Process for Refactoring a Model Around New Understanding

### 9.1. Step 1 — Record Examples and Ambiguities

Collect:
- Terms experts regularly use.
- Normal examples and exceptions.
- Business decisions.
- Who is responsible for each action.
- Data that must be preserved to explain history.

Record unresolved questions. Do not turn developer assumptions into official rules before confirmation.

### 9.2. Step 2 — Outline the Current Model and Proposed Model

Describe clearly:
- Current concepts.
- Problems or contradictions.
- New understanding.
- New concepts.
- Affected relationships and invariants.

A table can help:

| Current | New Understanding | Proposed Change |
|---|---|---|
| Customer | Buyer, recipient, and invoice recipient can differ | Buyer, DeliveryRecipient, BillToParty |
| Order | Sales and delivery have separate lifecycles | SalesOrder and FulfillmentOrder |
| Single Shipment | One order can split across multiple warehouses | One-to-many FulfillmentOrder |
| Shared OrderStatus | Delivery and invoicing states are independent | Separate state machines |
| Invoice inside Order | Invoices have separate accounting rules | Invoice Aggregate |

### 9.3. Step 3 — Identify Invariants and Ownership

Before editing code, answer:
- Which Aggregate owns the decision?
- Who has authority to create or change state?
- Which data must commit together?
- Which data only needs to be referenced?
- Are Domain Events or a Process Manager needed for coordination?

This step avoids mechanically splitting classes without improving the model.

### 9.4. Step 4 — Align Terminology with Domain Experts

Bring the new names and examples back to the discussion. Ask experts whether `Buyer`, `DeliveryRecipient`, and `BillToParty` accurately reflect the roles; whether `FulfillmentOrder` matches the unit of work owned by the warehouse team.

If experts still use one word for two meanings, you may need to keep that word within a specific context or pick another term. Do not impose technical terms just because they are easy to name in code.

### 9.5. Step 5 — Make Small, Verifiable Model Changes

Changes can be broken down into:
1. Add new types and names.
2. Migrate one use case to the new model.
3. Add adapters or mappings.
4. Migrate data.
5. Switch event/API consumers.
6. Remove old structures once no users remain.

You do not have to change the entire system in a single commit or deployment.

## 10. Refactoring Code While Preserving Correct Behavior

### 10.1. Semantic Renaming

IDE refactoring tools support renaming classes, fields, methods, and packages. However, check spots the IDE does not fully detect:

- Table and column names.
- JSON properties.
- Field names inside events.
- String-based JPQL/SQL queries.
- Reflection and framework mappings.
- Logs, metrics, and dashboards.
- Batch scripts or configuration data.

Renaming in code does not automatically update contracts or schemas safely.

### 10.2. Separate Responsibilities Before Moving Logic

If `Order.confirm()` currently reserves stock, creates a shipment, and issues an invoice, determine which context owns each decision. You can replace it with commercial confirmation behavior and emit a Domain Event after the `SalesOrder` transaction commits.

Example:

~~~java
public final class SalesOrder {

    private final SalesOrderId id;
    private SalesOrderStatus status;
    private final List<SalesOrderLine> lines;

    public void confirm() {
        if (status != SalesOrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft sales order can be confirmed"
            );
        }

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "A sales order must contain at least one line"
            );
        }

        status = SalesOrderStatus.CONFIRMED;
        // Record SalesOrderConfirmed to publish after commit.
    }
}
~~~

This example only illustrates Sales behavior. Safe event storage can use a Transactional Outbox to avoid publishing events before transaction commit.

### 10.3. Use Application Services for Orchestration

An Application Service can load an Aggregate, invoke behavior, and save it. Coordinating other contexts typically happens via messages or a Process Manager.

~~~java
public final class ConfirmSalesOrderHandler {

    private final SalesOrderRepository orders;
    private final UnitOfWork unitOfWork;

    public void handle(ConfirmSalesOrder command) {
        SalesOrder order = orders.get(command.orderId());

        order.confirm();

        orders.save(order);
        unitOfWork.commit();
    }
}
~~~

`SalesOrder` should not call `FulfillmentRepository` or `InvoiceRepository` directly to mutate Aggregates in other contexts.

### 10.4. Maintain Compatibility During Transition

If other modules still call `OrderService`, you can retain a temporary facade or adapter routing old calls to the new use case.

Facades need a retirement plan. Keeping compatibility code indefinitely allows the old model to keep spreading.

## 11. Safe Data and Schema Migration

### 11.1. Changing the Model in Code Is Not Enough

When an `orders` table previously held `customer_id`, `shipment_id`, and `invoice_id`, splitting Aggregates may require new schemas:

- `sales_orders`.
- `fulfillment_orders`.
- `invoices`.
- `external_order_references`.

You must determine how to migrate legacy data to the new tables without losing history or creating broken links.

### 11.2. Use the Expand–Migrate–Contract Strategy

A safe rollout consists of three phases:

**Expand**
- Add new tables, columns, indexes, and constraints.
- Deploy code capable of reading the new structure.
- If necessary, dual-write new data to both old and new structures during the transition.

**Migrate**
- Backfill historical data.
- Create mappings between old IDs and new IDs.
- Reconcile counts and relationships.
- Gradually shift read paths to the new model.
- Monitor records that could not yet be migrated.

**Contract**
- Confirm no consumers still read the old structure.
- Stop dual-writing.
- Drop old columns or tables in a separate release.
- Remove compatibility adapters after the support period ends.

Do not drop the old schema immediately when new code is first deployed.

### 11.3. Backfills Must Be Safely Re-Runnable

A migration can be interrupted. Design so that:
- Each record has a stable source key.
- Mappings are protected by unique constraints.
- Backfills can resume from a checkpoint.
- Already migrated records are not duplicated.
- Data errors are logged and have a handling workflow.

Never assume a migration script will run once flawlessly in every environment.

### 11.4. Reconcile Data After Migration

Checks may include:
- Count of `SalesOrder`s before and after.
- Line item counts per order.
- Totals and currencies.
- `Buyer`, `DeliveryRecipient`, and `BillToParty` mapped accurately.
- One-to-many relationship between `SalesOrder` and `FulfillmentOrder`.
- `Invoice`s and their statuses preserved.
- Source IDs and internal IDs uniquely mapped within scope.

If discrepancies appear, do not proceed to contract until the root cause is known and a business decision is made.

## 12. API, Domain Event, and Integration Data Compatibility

### 12.1. Internal Renaming Does Not Force Immediate API Changes

An old API may return `customerId` while the new internal model distinguishes `buyerId` and `deliveryRecipientId`. You can preserve the old API during transition via an adapter, provided the old semantics are understood and mapped accurately.

If the old API genuinely cannot express the new model, design a new version or new fields and provide a consumer migration window.

### 12.2. Events Are Contracts, Not Internal Objects

Do not serialize Entities or Aggregates directly into messages. Use integration events with explicit schemas.

Example:

~~~java
public record SalesOrderConfirmedV2(
    String salesOrderId,
    String buyerId,
    String deliveryRecipientId,
    String orderNumber,
    Instant occurredAt,
    int schemaVersion
) {
}
~~~

The V2 event adds the new role. Legacy consumers can continue using the V1 event during the compatibility period, or an adapter can translate between schemas. Do not change the meaning of an old field without versioning the contract.

### 12.3. Distinguish Internal Events from Integration Events

A Domain Event describes what occurred inside the internal model. An Integration Event is a message published to other contexts or external systems.

Not every Domain Event needs to be published externally. When publishing, select necessary data and translate it into the integration contract's language.

### 12.4. Handling Duplicate and Late-Arriving Messages

During transition, an event might be emitted from both old and new flows. Consumers must:
- Deduplicate by Event ID or appropriate business key.
- Check source version or schema version.
- Never apply the same behavior twice.
- Record correlation IDs for tracing.
- Handle late-arriving events according to state rules.

Do not use Aggregate ID as the deduplication key for all events, because one Aggregate can validly emit multiple events.

## 13. Testing the Model After Refactoring

### 13.1. Characterization Tests for Legacy Behavior

Before changing a running system, write characterization tests to capture the current behavior of critical use cases.

These tests do not assert that all legacy behavior is correct. They help identify which changes are intentional and which are unintended regressions.

### 13.2. Domain Tests for New Rules

After modeling, write tests expressing the new distinctions:

The example below illustrates the testing idea; factories and snapshot types are assumed to be defined in the new model, with imports and fixture setup omitted.

~~~java
@Test
void buyerCanBeDifferentFromDeliveryRecipient() {
    SalesOrder order = SalesOrder.draft(
        new SalesOrderId(UUID.randomUUID()),
        new BuyerId("BUYER-1"),
        new DeliveryRecipientSnapshot(
            "Nguyen An",
            "0900000000"
        )
    );

    assertEquals("BUYER-1", order.buyerId().value());
    assertEquals(
        "Nguyen An",
        order.deliveryRecipient().name()
    );
}
~~~

The test shows that `Buyer` and `DeliveryRecipient` are two distinct roles. In real implementations, personal data in tests should be synthetic.

### 13.3. Testing Each Aggregate's Invariants

Verify that `SalesOrder` cannot confirm without line items; `FulfillmentOrder` cannot be marked complete while unhandled `DeliveryTask`s remain; `Invoice` cannot be issued when data required by accounting policy is missing.

These tests confirm the new boundaries enforce the right invariants.

### 13.4. Integration Tests for Mapping and Migration

Verify:
- Legacy records map to the right new Aggregates.
- One-to-many relationships are preserved.
- External references resolve back to their source.
- Mappings do not create duplicates.
- New read paths return required business results.
- Legacy and new event consumers handle transitions properly.

### 13.5. Contract Tests for Consumers

If an event or API changes schema, contract tests verify that the producer still emits the expected schema and consumers can handle supported versions.

A seemingly minor field rename can break consumers if JSON properties are used directly. Test at communication boundaries.

### 13.6. Parallel Testing During Transition

If the system temporarily dual-writes, you can run shadow reads or compare results between old and new models. Serve the new results to users only once sufficient confidence is reached.

Do not dual-write indefinitely, as the two data sources can drift apart. Define clear metrics, alerts, deadlines, and exit criteria.

## 14. Common Mistakes When Refactoring a Model

### Renaming Classes While Keeping Ambiguous Meanings

Renaming `Order` to `SalesOrder` while keeping shipment, invoice, and payment status inside does not deepen the model. Responsibilities and relationships must change alongside new understanding.

### Splitting Classes by Technical Diagrams

Splitting one class into multiple classes just because a file grew long may not change the domain model. Base splits on concepts, lifecycles, and invariants.

### Merging All Roles into One Customer

Buyer, delivery recipient, and invoice recipient can be different roles. Use a single ID only when the business guarantees those roles are always the same party.

### Creating Too Many Small Aggregates

Turning every table into its own Aggregate can force simple actions to coordinate too many transactions. Keep components that must remain consistent together.

### Keeping Giant Aggregates to Avoid Messages

Overly large Aggregates increase data loading, lock contention, and update conflicts. When lifecycles are independent, consider events and coordination workflows.

### Letting ORM Relationships Dictate Domain Boundaries

`@ManyToOne` or `@OneToMany` describes persistence relationships. It does not prove two objects belong in the same Aggregate.

### Changing Schema and Code in One Unplanned Step

A single deployment can prevent old application instances from reading the new schema or prevent old consumers from parsing new events. Use expand–migrate–contract and compatibility planning.

### Migrating Data Without Reconciliation

A completed migration script does not guarantee accurate data. Check cardinality, totals, mappings, and exceptions.

### Treating Every New Insight as a Reason to Edit Immediately

An unverified observation should not immediately alter production models. Confirm with examples, policies, and business owners.

### Maintaining Two Models for Too Long

Compatibility adapters and dual-writes help during transition, yet without exit criteria, the old model lingers and drives up maintenance cost.

## 15. Practice Exercise: Refactoring an Order Processing Model

An e-commerce system currently uses a single `Order` Aggregate containing `Customer`, `OrderLine`, `Shipment`, `Invoice`, and `Payment`. Current rules include:

- An order can ship from multiple warehouses.
- The buyer can differ from the recipient.
- Invoices can be issued per delivery batch.
- Payment can be pre-authorized and captured later.
- A shipment can fail and be re-attempted.
- Sales, Fulfillment, Billing, and Payment are managed by different business teams.

Perform the following:

1. List the assumptions of the old model.
2. Create counterexamples for each assumption.
3. Propose a new Ubiquitous Language for the roles and processes.
4. Distinguish Entities, Value Objects, and snapshots.
5. Identify the Aggregate Roots and invariants for Sales, Fulfillment, Billing, and Payment.
6. Draw a Context Map showing exchanged events.
7. Identify reference IDs between contexts.
8. Design the new schemas and expand–migrate–contract strategy.
9. Identify API/Event contracts needing backward compatibility.
10. Write characterization tests, domain tests, and integration tests for the transition.

### 15.1. Suggested New Model

| Context | Aggregate | Primary Responsibility |
|---|---|---|
| Sales | SalesOrder | Commercial commitment, buyer, line items, and totals |
| Fulfillment | FulfillmentOrder | Warehouse allocation, picking, packing, and delivery |
| Billing | Invoice | Issuance, adjustment, and invoice status |
| Payment | Payment | Authorization, capture, refund, and reconciliation |

Aggregates can reference `SalesOrderId` or source IDs per contract. Do not share internal object graphs directly across contexts.

### 15.2. Discussion Questions with Domain Experts

- Does "completed order" mean Sales finished, goods delivered, or invoice issued?
- On partial delivery, is `SalesOrder` considered completed?
- Does the delivery recipient need an independent identity or only a snapshot?
- Can an invoice exist when an order is partially cancelled?
- Does an expired payment authorization automatically cancel the `SalesOrder`?
- Who has authority to decide to re-attempt a failed shipment?

The answers establish state machines, ownership, and invariants for the new model.

## 16. Checklist for Refactoring a Model Around New Understanding

Before completing a model change, verify:

- New understanding is backed by concrete business examples.
- Ambiguous terms have been clarified and agreed with experts.
- Names of Entities, Value Objects, and behaviors accurately reflect the domain language.
- Distinct roles are not merged into one generic concept.
- Identities, snapshots, and attributes have been distinguished.
- Relationship cardinalities and lifecycles have been confirmed.
- Ownership of every change is clear.
- Aggregate boundaries are based on invariants and consistency requirements.
- Bounded Contexts reflect distinct models and languages.
- Context Maps and integration contracts are updated.
- Cross-Aggregate references use appropriate IDs.
- Domain Events do not expose internal object graphs.
- Migrations follow an expand–migrate–contract strategy.
- Backfills are safely re-runnable and data-reconciled.
- APIs and events have compatibility/versioning plans.
- Characterization, domain, and integration tests are in place.
- Dual-writes or compatibility adapters have explicit end dates.
- Domain experts confirm the new model expresses the rules accurately.

## Conclusion

Refactoring names, relationships, and boundaries around new understanding is essential to growing a deep domain model. When one word hides multiple roles, one status represents multiple lifecycles, or one Aggregate holds independent rules, the team must return to business examples, clarify the language, and reshape the model.

New names must reflect real concepts; relationships must accurately capture identity, ownership, and lifecycles; Aggregates must protect invariants; Bounded Contexts must preserve their own models and languages. When the model changes, code, databases, APIs, and events must also transition with a plan to preserve data and system compatibility.

A deep model is not a model designed perfectly from day one. It is a model that increasingly expresses what the organization understands about its domain, and can continue evolving as that understanding grows.

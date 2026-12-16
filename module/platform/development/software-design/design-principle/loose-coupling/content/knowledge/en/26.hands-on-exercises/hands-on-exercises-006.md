# Narrowing Data Passed Across Boundaries and Eliminating Shared Entities

## Objective

When two modules share a single persistence entity or model, the boundary between them becomes fragile. One module can read or modify fields owned by the other; schema changes can force multiple consumers to build and deploy together; ORM details can leak into APIs, messages, and business logic. A shared entity often causes modules to know too much about each other's internal structure.

This hands-on exercise guides you through narrowing the data crossing boundaries and replacing shared entities with small, purpose-built contracts. Each module retains ownership of its own models and internal state. Consumers receive only the data needed to complete their use cases, via clearly defined commands, query results, DTOs, or events.

The goal is not to create lots of DTOs or simply rename an entity to another class. The goal is to reduce how much information consumers know, prevent out-of-ownership data modification, and clarify communication semantics.

After this exercise, you will be able to:

- Identify shared entities that expose internal structure across modules.
- Determine which module owns data and change responsibility for each field.
- Narrow payloads by use case instead of passing entire entities.
- Design ORM-independent commands, query results, and events.
- Map data at adapters or application boundaries.
- Keep invariants and write authority inside the owning module.
- Write contract tests to protect contracts after removing shared entities.
- Refactor incrementally without breaking consumers.

## 1. Exercise Context

Suppose an e-commerce system has two modules:

- **Sales** owns orders, order status, customers, and totals.
- **Fulfillment** prepares shipments based on confirmed orders.

Initially, both modules import the same `OrderEntity` class from a persistence package. Fulfillment reads this entity directly to get the shipping address and line items. Some flows even mutate delivery status on the same entity.

~~~mermaid
flowchart LR
    S[Sales module] --> E[Shared OrderEntity]
    F[Fulfillment module] --> E
    E --> DB[(Orders database)]
~~~

The initial approach seems convenient because no mapping is required and both modules always share the same data types. However, it creates several problems:

- Fulfillment knows column names, relationships, and ORM annotations belonging to Sales.
- When Sales changes a JPA relationship or address storage, Fulfillment may have to change.
- Fulfillment can modify fields owned by Sales.
- An entity may contain personal or internal data that does not need to be sent to Fulfillment.
- Every consumer may load the entire entity graph even when needing only a few fields.
- Fulfillment unit tests may have to construct persistence models and lazy relations.
- Both modules are hard to release independently because they share models and dependencies.

The refactoring goal is for Sales to publish a small contract serving Fulfillment. Fulfillment does not need to know how Sales persists `OrderEntity`.

## 2. Identify Problems in the Current Code

Illustrative code of the initial design:

~~~java
// Shared persistence model imported by two modules
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    private CustomerEntity customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLineEntity> lines;

    @Embedded
    private AddressEmbeddable shippingAddress;

    private BigDecimal total;
    private String currency;
    private String paymentStatus;
    private String fulfillmentStatus;
    private Instant createdAt;
    private Instant updatedAt;
}
~~~

Fulfillment uses the entity directly:

~~~java
@Service
final class PrepareShipmentService {
    private final SpringDataOrderRepository orders;

    PrepareShipmentService(SpringDataOrderRepository orders) {
        this.orders = orders;
    }

    ShipmentPlan prepare(UUID orderId) {
        OrderEntity order = orders.findById(orderId).orElseThrow();

        if (!"PAID".equals(order.getPaymentStatus())) {
            throw new IllegalStateException("Order is not paid");
        }

        return ShipmentPlan.from(
            order.getId(),
            order.getShippingAddress(),
            order.getLines()
        );
    }
}
~~~

At least four issues need investigation:

1. Fulfillment is directly reading Sales's entity and repository.
2. Fulfillment depends on payment status string values defined by Sales.
3. The payload contains many fields unnecessary for preparing shipments.
4. Lazy relationships can trigger unexpected queries or persistence errors at undesired moments.

Before editing, list the fields genuinely needed for the use case. Do not start by copying all of `OrderEntity` into a `FulfillmentOrderDto`; doing so merely renames the model while preserving data coupling.

## 3. Determine Data Ownership

Classify each field by owning module and consumer need.

| Data | Owner | Needed by Fulfillment? | Recommended Transfer |
|---|---|---:|---|
| Order ID | Sales | Yes | Order reference |
| Payment status | Sales or Payment context | Only needs to know if eligible for shipping | Eligibility decision or event |
| Fulfillment status | Fulfillment | Yes, internally | Separate Fulfillment model |
| Shipping address | Sales/Customer context per actual ownership | Yes | Shipping address snapshot |
| Product ID | Catalog | Yes | Product reference |
| Product display name | Catalog or order snapshot | Possibly needed | Name at time of order |
| Quantity | Sales order line | Yes | Quantity in shipment item |
| Unit price | Sales | Not for packing | Do not pass |
| Internal notes | Sales | No | Do not pass |
| Customer email | Customer/Communication context | Not necessarily | Pass only if use case needs it |
| Created/updated timestamp | Sales | Not necessarily | Pass only relevant business timestamp |

Several decisions must be agreed upon:

- Which module is the canonical source of truth?
- Does Fulfillment need current data or a snapshot from order placement time?
- Which fields are required, and which can be absent?
- Are any fields sensitive or disallowed from crossing boundaries?
- When Sales changes internal structure, does the public contract need to change?
- Is Fulfillment allowed to update Sales state?

If Fulfillment needs to record preparation or delivery state, that state belongs to the Fulfillment model. Do not add `fulfillmentStatus` to a shared entity just so one module can write into another module's entity.

## 4. Design Minimal Payloads per Use Case

A good contract contains only the data needed for one operation. For the shipment preparation use case, a command or query result like the following can be used:

~~~java
public record PrepareShipmentCommand(
    UUID orderId,
    ShippingAddressSnapshot address,
    List<ShipmentItem> items
) {}

public record ShippingAddressSnapshot(
    String recipientName,
    String addressLine,
    String district,
    String city,
    String postalCode
) {}

public record ShipmentItem(
    String productReference,
    String displayName,
    int quantity
) {}
~~~

These are application contract data types, not persistence entities. They contain no JPA annotations, lazy relations, database IDs of `CustomerEntity`, or unnecessary payment fields.

Check payloads using three questions:

1. What decision or action does the consumer need this field for?
2. If this field changes, does the consumer need to know?
3. Can this field be replaced by a smaller value or decision?

For instance, if Fulfillment only needs to know whether an order is eligible to ship, it does not necessarily need the full `paymentStatus`. Sales can emit an `OrderReadyForFulfillment` event or expose a query result containing an `eligible` field. However, if Fulfillment needs to explain rejection reasons or handle multiple states, the contract must represent those outcomes clearly.

## 5. Distinguish Commands, Query Results, and Events

Do not use one catch-all DTO for every direction of communication.

| Contract Type | Purpose | Example |
|---|---|---|
| Command | Request an action | `PrepareShipmentCommand` |
| Query result | Return data a consumer needs to read | `OrderFulfillmentDetails` |
| Event | Notify that a fact has occurred | `OrderReadyForFulfillment` |
| Response/result | Outcome of an operation | `ShipmentPreparationResult` |

A command describes the caller's intent. A query result supplies data at query time. An event describes a fact that already occurred and is typically handled asynchronously by consumers.

Example event:

~~~java
public record OrderReadyForFulfillment(
    UUID orderId,
    Instant occurredAt,
    ShippingAddressSnapshot address,
    List<ShipmentItem> items,
    int schemaVersion
) {}
~~~

An event should contain the required snapshot if consumers need to reproduce or act on state later. Sending only `orderId` and forcing Fulfillment to call back into Sales creates an extra runtime dependency and may fail to capture the point-in-time snapshot if data has since changed.

Conversely, an event should not copy an entire entity. Include only fields consumers need and the producer commits to maintaining in the contract.

## 6. Create Ports Owned by the Owning Module

Sales can define a port for reading shipment data:

~~~java
public interface OrderFulfillmentView {
    Optional<FulfillmentOrderDetails> findDetails(OrderId orderId);
}

public record FulfillmentOrderDetails(
    OrderId orderId,
    ShippingAddressSnapshot shippingAddress,
    List<ShipmentItem> items,
    FulfillmentEligibility eligibility
) {}
~~~

An application service or query handler inside Sales implements the port using internal domain models. Fulfillment depends only on the public contract it is permitted to use.

If both modules live in the same application, the port can be invoked through the module API. If they are two independent services, the contract can be exposed over HTTP or events. In either case, the consumer does not import `OrderEntity`.

Do not place the port inside a persistence package simply because the implementation reads from a database. The port belongs to the consumer or application boundary expressing business needs.

## 7. Map Entities to Contracts at the Boundary

Sales is responsible for converting internal entities into public data:

~~~java
final class OrderFulfillmentMapper {
    FulfillmentOrderDetails toDetails(Order order) {
        List<ShipmentItem> items = order.lines().stream()
            .map(line -> new ShipmentItem(
                line.productId().value(),
                line.productNameAtPurchase(),
                line.quantity().value()
            ))
            .toList();

        return new FulfillmentOrderDetails(
            order.id(),
            ShippingAddressSnapshot.from(order.shippingAddress()),
            items,
            eligibilityOf(order)
        );
    }

    private FulfillmentEligibility eligibilityOf(Order order) {
        if (order.paymentState().isSettled()) {
            return FulfillmentEligibility.ELIGIBLE;
        }
        return FulfillmentEligibility.NOT_READY;
    }
}
~~~

The mapper translates from internal structures to the contract. If Sales splits `OrderEntity` across multiple tables, swaps ORMs, or changes address representation, the mapper can change while the `FulfillmentDetails` contract stays stable.

Do not place the mapper in Fulfillment and force the consumer to understand Sales entities. The owner of internal data must control how that data is exposed.

## 8. Eliminate Cross-Module Write Access

Shared entities tempt consumer modules into directly mutating part of the state.

Example not to keep:

~~~java
OrderEntity order = orders.findById(id).orElseThrow();
order.setFulfillmentStatus("PACKED");
orders.save(order);
~~~

Fulfillment is mutating an entity owned by Sales. This gives two modules write access and obscures who is responsible for invariants.

Instead, Fulfillment owns its own state:

~~~java
public final class Shipment {
    private final ShipmentId id;
    private final OrderId orderId;
    private ShipmentStatus status;

    public void markPacked() {
        if (status != ShipmentStatus.PREPARING) {
            throw new IllegalStateException(
                "Shipment must be preparing before packing"
            );
        }
        status = ShipmentStatus.PACKED;
    }
}
~~~

When a shipment is packed, Fulfillment can emit a `ShipmentPacked` event. Sales or other interested modules consume the event and update their own read models according to the published contract.

One module owns its state and invariants. Other consumers request actions via commands or receive notifications via events; they never mutate the owner's internal objects.

## 9. Do Not Pass Entities Over APIs or Messages

If an entity is serialized directly to JSON, internal changes can accidentally become API changes.

Risks:

- New fields automatically appear in responses.
- ORM relationships cause reference cycles or oversized payloads.
- Lazy loading triggers unexpected queries.
- Internal fields or sensitive data leak out.
- Consumers become coupled to field names or persistence layouts.
- API schemas change alongside database migrations.

Use dedicated DTOs/contracts instead:

~~~java
public record OrderSummaryResponse(
    UUID orderId,
    String orderNumber,
    String orderStatus,
    BigDecimal total,
    String currency
) {}
~~~

This response serves an order summary screen. Another consumer preparing deliveries can receive a different contract with shipping address and line items. Do not force one giant `OrderDto` to serve every consumer.

DTOs must reflect the use case and access permissions. Never include a field merely because it happens to exist on the entity.

## 10. Narrow Data by Read and Write Direction

Read models and write models have different needs.

- **Read:** return only fields needed for display or decision-making.
- **Write:** accept the intent and data required to execute an action; do not accept arbitrary full-state overwrites.

Example command to update a shipping address:

~~~java
public record ChangeShippingAddressCommand(
    OrderId orderId,
    ShippingAddress newAddress,
    ActorId requestedBy
) {}
~~~

Do not accept an `OrderEntity` modified by a consumer and simply save it back. A command expresses the operation clearly, while the owner verifies authorization and invariants before updating.

Example query result for a list view:

~~~java
public record OrderListItem(
    OrderId orderId,
    String orderNumber,
    OrderStatusLabel status,
    Money total
) {}
~~~

There is no need to return the entire aggregate with every relationship if the screen displays only four fields.

## 11. Handle Snapshots and Mutable Data

An important decision is whether a consumer needs current data or a snapshot at a specific business point in time.

For example, Fulfillment needs the shipping address exactly as confirmed by the customer when placing the order. If the consumer receives only `customerId` and queries current address data, a customer changing their address after ordering could cause the shipment to be sent to the new address unexpectedly.

In this case, Sales should publish an address snapshot bound to the order. The snapshot can include recipient, street address, region codes, and confirmation timestamp.

Similarly, the product name at purchase time may need to be preserved on order lines so invoices or fulfillment slips do not change when Catalog renames a product.

Not all data requires snapshots. If a use case needs current state, querying the owner can be appropriate. Explicitly document the semantics of each field:

- Value as of which point in time?
- Who is the source of truth?
- How long may the consumer cache it?
- Can data change after the event is emitted?
- Is a version or timestamp needed to detect stale data?

## 12. Hands-On Exercise A: Map Shared Entities

In your repository or class example, identify an entity imported by multiple modules. For each consumer, record:

1. Which consumers import the entity?
2. Which fields does each consumer read?
3. Does the consumer mutate any fields?
4. Does the consumer depend on relationships, annotations, or repositories?
5. Can the data be transferred via a smaller contract?
6. Which module owns each field?

Create an inventory table:

| Consumer | Fields Read | Fields Written | Actual Need | New Contract |
|---|---|---|---|---|
| Fulfillment | `address`, `lines`, `paymentStatus` | `fulfillmentStatus` | Prepare shipment | `FulfillmentOrderDetails` |
| Reporting | `total`, `currency`, `createdAt` | None | Aggregate revenue | `OrderSalesSnapshot` |
| Notification | `customerEmail`, `orderNumber` | None | Send confirmation | `OrderConfirmationData` |

Fill in the table based on real code. Do not assume all consumers need the same payload.

**Expected outcome:** a list of consumers, minimal data sets, and clear owners for each contract.

## 13. Hands-On Exercise B: Replace Entities with Small Contracts

Pick one consumer, such as Fulfillment. Execute in sequence:

1. Create a contract containing only `orderId`, shipping address snapshot, items, and eligibility.
2. Define ORM-independent data types.
3. Create a mapper in the Sales module.
4. Provide a query or event so Fulfillment receives the contract.
5. Replace Fulfillment code importing `OrderEntity` with the new contract.
6. Move `fulfillmentStatus` into Fulfillment's own aggregate.
7. Remove unnecessary persistence dependencies from the Fulfillment module.
8. Run builds and tests for both modules.

Do not delete the shared entity immediately if other consumers still use it. Migrate each consumer one by one and verify no unwanted dependencies remain. Only after all consumers have migrated should the owner remove the old public exposure.

**Expected outcome:** Fulfillment no longer imports `OrderEntity`, `CustomerEntity`, Spring Data repositories, or Sales persistence packages.

## 14. Hands-On Exercise C: Narrow the Payload

Suppose the original contract returns full data:

~~~json
{
  "id": "O-1042",
  "customer": {
    "id": "C-77",
    "email": "buyer@example.test",
    "phone": "0900000000",
    "internalSegment": "VIP"
  },
  "lines": [
    {
      "productId": "P-12",
      "name": "Desk",
      "quantity": 1,
      "unitPrice": 2500000,
      "supplierCost": 1700000
    }
  ],
  "paymentStatus": "SETTLED",
  "shippingAddress": {
    "recipientName": "Nguyen An",
    "addressLine": "12 Example Street",
    "district": "District 1",
    "city": "Ho Chi Minh City"
  },
  "internalRiskScore": 0.12,
  "createdAt": "2026-12-11T10:00:00Z"
}
~~~

If the consumer only needs to create a shipment, the payload can be narrowed:

~~~json
{
  "orderId": "O-1042",
  "eligibility": "READY",
  "shippingAddress": {
    "recipientName": "Nguyen An",
    "addressLine": "12 Example Street",
    "district": "District 1",
    "city": "Ho Chi Minh City"
  },
  "items": [
    {
      "productReference": "P-12",
      "displayName": "Desk",
      "quantity": 1
    }
  ]
}
~~~

The new payload does not expose email, phone, supplier cost, or risk score. Nor does it force Fulfillment to interpret all of Sales's payment statuses; the consumer receives only the outcome required to run its use case.

Document clearly why each field was kept or removed. If a removed field is actually needed by the consumer for a business rule, the contract must be adjusted. Never narrow a payload by dropping required information or losing the ability to explain failures.

## 15. Hands-On Exercise D: Write Contract Tests

Write tests to protect the data published for Fulfillment.

Example mapper unit test:

~~~java
@Test
void mapsOnlyFulfillmentDataFromOrder() {
    Order order = sampleOrderWithPrivateCustomerAndPaymentData();

    FulfillmentOrderDetails result =
        new OrderFulfillmentMapper().toDetails(order);

    assertEquals(order.id(), result.orderId());
    assertEquals(order.shippingAddress().recipientName(),
        result.shippingAddress().recipientName());
    assertEquals(1, result.items().size());
    assertEquals(FulfillmentEligibility.ELIGIBLE, result.eligibility());
}
~~~

If the contract is served over HTTP or events, add contract tests to verify:

- Public field names and types.
- Required and nullable fields.
- Eligibility semantics.
- Address snapshot and quantity values.
- No accidental leakage of sensitive data.
- Schema version and compatibility rules.

Tests should not merely assert field counts. They must verify meaningful values and data permissions. If a response changes, you should know which consumers are affected.

## 16. Hands-On Exercise E: Verify Ownership and Independent Change

After refactoring, simulate several changes:

- Sales replaces its JPA entity with a different group of tables.
- Sales renames internal address fields.
- Fulfillment adds a `LABEL_CREATED` status.
- Sales adds an `internalRiskScore` field.
- Sales changes how `total` is calculated.
- Fulfillment only needs to add `displayName` to shipment items.

For each change, identify:

1. Which module must be edited?
2. Does the public contract need to change?
3. Which consumers must rebuild or redeploy?
4. Is a data migration needed?
5. Which contract tests must run?
6. Does the change expose additional data?

A good outcome is that Sales's internal changes do not force code edits in Fulfillment if the contract still satisfies its needs. Changes that genuinely affect data used by Fulfillment go through an intentional contract change.

## 17. Check Boundary Conditions

Narrowed contracts still need to define abnormal cases:

- Order has no line items.
- Address is missing a postal code.
- Recipient name is blank.
- Quantity is zero or negative.
- Order is not yet eligible for shipping.
- Product reference no longer exists.
- Event is delivered twice.
- Consumer receives an event older than its current state.
- Snapshot has an unsupported schema version.

For instance, if eligibility is `NOT_READY`, Fulfillment should know whether it can retry later or must reject permanently. A simple boolean value may be insufficient to express both cases.

A clearer outcome can be used:

~~~java
public enum FulfillmentEligibility {
    READY,
    WAITING_FOR_PAYMENT,
    BLOCKED
}
~~~

If the consumer needs to know the specific reason, add stable reason codes published in the contract. Avoid passing internal Sales exception classes or messages.

## 18. Evaluate Refactoring Results

After completion, compare before and after:

| Criterion | Before | Expected After |
|---|---|---|
| Dependency | Fulfillment imports `OrderEntity` | Fulfillment depends on a small contract |
| Persistence | Consumer knows JPA mapping | Persistence stays encapsulated in Sales |
| Data exposure | Entire entity graph | Only required payload |
| Write ownership | Shared entity can be mutated | Each module owns its own state |
| Change impact | Schema changes can impact consumers | Internal schema changes do not affect contracts |
| Testing | Needs persistence model to test consumer | Fake contracts and boundary tests |
| Release | May require bumping shared model version | Modules change independently while contract holds |

Do not judge success solely by a lower import count. Check payloads, ownership, contracts, and change history. If consumers still must understand internal fields or deploy alongside the owner when implementations change, the boundary has not been narrowed enough.

## 19. Common Mistakes in This Exercise

**Renaming the entity to a DTO while keeping every field.** Consumers still know the entire model and coupling is not reduced. Narrow by use case.

**Creating one giant DTO for every consumer.** Modules continue depending on unneeded fields. Use purpose-built contracts per read/write direction.

**Letting consumers access the owner's repository directly.** Persistence coupling still exists. Provide owner-managed ports, APIs, or events.

**Allowing consumers to edit another module's entity or state.** Ownership becomes shared. Use commands or events and let the owner decide state transitions.

**Deleting the entity before migrating all consumers.** Remaining modules break. Migrate consumers incrementally, verify, and only then remove the old public model.

**Passing only an ID and forcing consumers to query repeatedly.** Can cause runtime coupling, N+1 requests, and inconsistent snapshots. Choose query results or events containing the needed snapshot.

**Stuffing too much data into events to avoid queries.** Events become entity replicas and are hard to version. Publish only data consumers need.

**Removing fields without defining replacement semantics.** Consumers may misinterpret statuses or data. Use clear enums/reason codes and contract tests.

**Checking schema without checking data permissions.** Sensitive fields may leak out. Test actual payloads and review data classification.

**Separating DTOs while still sharing enums or ORM types.** Type-level coupling remains. Share types only when semantics and ownership are genuinely shared.

## 20. Exercise Deliverables

When completing the exercise, prepare the following outputs:

- Before/after diagrams showing owning modules, consumers, and contracts.
- Inventory table of shared entities and the fields consumers actually use.
- New port or API contract with minimal payload.
- Mapper in the data-owning module.
- Consumers migrated away from the shared entity.
- Write state kept separate within the owning module.
- Unit tests and contract tests protecting mapping, semantics, and payloads.
- Build/test results for affected modules.
- Migration notes for consumers that cannot be migrated immediately.

Completion criteria:

1. Consumers do not import internal entities or repositories of the owning module.
2. Payloads contain only data needed for the use case and expose no unrelated fields.
3. The owner retains authority over invariants and its own state updates.
4. Contracts do not depend on ORM or internal schemas.
5. Tests confirm data and semantics are mapped accurately.
6. Remaining consumers are inventoried before removing the shared entity.
7. Internal changes by the owner do not force consumer edits when the contract stays stable.

## Conclusion

Narrowing data across boundaries begins by identifying what consumers actually need and which module owns each piece of data. Replacing shared entities with small commands, query results, or events keeps persistence models and invariants inside the owning module while reducing how much consumers must know. Mappers and adapters handle translation; contract tests protect payloads and semantics. Refactor one consumer at a time, verify write authority and sensitive data handling, and only then remove legacy shared models. A well-drawn boundary lets each module evolve its internal structure without dragging consumers along when their business needs remain unchanged.

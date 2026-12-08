# Transaction-Time Snapshots of Information

In a business system, many pieces of information change over time. Product names and descriptions can be edited, selling prices can rise or fall, customer addresses can change, tax rates can be updated, and service terms can be replaced. Yet a transaction that has already occurred must usually retain its meaning at the moment it was established.

If an order only stores `ProductId` and fetches the current name and price from the Catalog every time it is viewed, an old order may display a different price from the one the customer accepted. If an invoice only references the customer's current address, the customer changing their address can make delivery history inaccurate. This is why **transaction-time snapshots** are needed: storing the values meaningful to the transaction so they do not change when source data is later updated.

In Domain-Driven Design (DDD), a snapshot is typically part of an Aggregate's state or an immutable Value Object. It protects the historical meaning of the transaction, while reference IDs still allow tracing back to the source object when needed. This lesson covers deciding which data to snapshot, designing snapshots for prices, products, addresses, and taxes, distinguishing effective time from recorded time, as well as persistence, migration, and testing.

`DOMAIN_DRIVEN_DESIGN` uses Entities, Value Objects, Aggregates, Repositories, and Domain Events to model the business lifecycle. Snapshots connect those concepts to time: they capture the important facts or conditions that held true at a specific point in time, enabling the current system to interpret past transactions accurately.

## 1. Why Does a Transaction Need to Retain Information from Its Time of Occurrence?

### 1.1. Source data continues to change

Suppose a customer orders a product on March 10:

| Information | At Order Date | After Source Data Changes |
|---|---|---|
| Product name | Insulated Bottle 500 ml | Insulated Bottle New Edition |
| Unit price | 125,000 VND | 149,000 VND |
| Delivery address | 12 Nguyen Hue | 88 Le Loi |
| Tax rate | 8% | 10% |
| Return policy | 30 days | 14 days |

If `Order` only keeps reference IDs, viewing the old order later may display the new name, price, address, or terms. The new data may be completely accurate for the present, yet wrong when interpreting a past transaction.

### 1.2. History must reflect what the parties agreed upon

A transaction typically establishes certain facts at a specific point in time:

- Which product and with what description did the customer buy?
- Which price and currency were accepted?
- Which tax, discount, fees, and conditions were applied?
- To which recipient and address was delivery made?
- Which terms or quote version were used?

These facts can affect invoices, refunds, warranties, disputes, reconciliation, and reporting. They should not change merely because a source record was edited.

### 1.3. Snapshots protect meaning, not duplicate entire objects

Snapshotting does not mean copying every field of `Product`, `Customer`, or another Aggregate into the transaction. Store only the values needed to preserve business meaning and outcomes.

For instance, `Order` may need to snapshot product name, SKU, unit price, currency, taxes, and applicable terms. It usually does not need to copy the entire image gallery, SEO copy, internal edit history, or Catalog search attributes.

## 2. How Snapshots Differ from References to Current Data

### 2.1. ID references answer "which object?"

A `ProductId` indicates which product in the Catalog a line item relates to. It is useful for:

- Tracing the data source.
- Opening the current product page.
- Cross-referencing with the Catalog system.
- Analyzing sales by product.
- Linking to warranty or support workflows.

However, an ID does not preserve the product's name, price, or status at the time of the transaction.

### 2.2. Snapshots answer "what was recorded at that time?"

A snapshot stores the values locked in for the transaction:

```text
OrderLine
  productId: SKU-42                 -> reference to source product
  purchasedProductSnapshot:
    sku: SKU-42
    name: Insulated Bottle 500 ml   -> name at time of purchase
    unitPrice: 125000 VND           -> locked-in price
    taxRate: 8%                     -> applied tax rate
    capturedAt: 2026-03-10T09:15Z
```

When the Catalog changes the name or price, the snapshot inside `Order` remains unchanged. `productId` still helps trace back to the current product.

### 2.3. Use both IDs and snapshots when both needs exist

In many transactions, the right design is to store both:

| Data | What Is It Used For? | Does It Change With Current Source? |
|---|---|---|
| `ProductId` | Linking and tracing the product | Stable ID; source object may change |
| `ProductSnapshot.name` | Displaying the purchased name | No |
| `ProductSnapshot.unitPrice` | Calculating and explaining locked-in price | No |
| `CustomerId` | Linking the customer profile | Stable ID; profile may change |
| `DeliveryAddressSnapshot` | Proving the address used for this shipment | No |

Do not make an all-or-nothing choice between the two. References connect to the present; snapshots preserve historical truth.

### 2.4. A snapshot is not a cache

A cache stores a temporary copy to speed up access and can typically expire or be refreshed from the source. A transaction snapshot stores locked-in values as part of business history. It must not be automatically refreshed when source data changes.

If a snapshot is silently updated from the current Catalog, the system breaks the historical meaning the snapshot is meant to protect.

## 3. Deciding Which Information Needs a Snapshot

### 3.1. Start from future business questions

Ask: months or years later, after source data has changed, what will the system need to know to explain the transaction?

Examples:

- When refunding, the original amount and currency are needed.
- When issuing an invoice, item names, unit prices, taxes, and buyer details per the document are needed.
- When handling a delivery dispute, the confirmed recipient and address are needed.
- When handling a warranty claim, the model, serial, or applied warranty conditions are needed.
- When checking a contract, the version of terms accepted by the customer is needed.

If a field does not affect correctness, auditing, or transaction explainability, a reference to the current source may suffice or it may not need to be stored at all.

### 3.2. Categorizing data

| Information Category | Usually Appropriate Storage | Examples |
|---|---|---|
| Source object identity | Reference ID | `ProductId`, `CustomerId` |
| Locked-in values | Immutable snapshot | Unit price, currency, discount |
| Contact info used for one transaction | Per-transaction snapshot | Recipient name, delivery address |
| Current state of another object | Query source or read model | Whether product is currently for sale |
| Applied rule version | Version or policy reference with result snapshot | Tax version, terms |
| History of all changes | Event log or temporal history | Address changes, price changes |

### 3.3. Snapshot at the right Aggregate boundary

If `Order` needs to keep the name and price at order placement time, those values can belong to `OrderLine` or a Value Object owned by `Order`. `Order` does not need to load the entire `Product` Aggregate to calculate totals.

If the Billing Context needs a copy of invoice data per its own regulations, Billing can maintain its own snapshot. One context should not depend on another context's internal snapshot as if it were a shared model; exchange data through meaningful contracts instead.

### 3.4. Do not snapshot data just for programming convenience

Copying too much data leads to:

- Duplication and difficulty identifying the source of truth.
- Increased storage and migration costs.
- Retaining personal data longer than necessary.
- Confusing snapshots with current data.
- Creating multiple unmanaged versions of data.

Clearly specify the purpose, owner, and retention period for each important snapshot group.

## 4. Snapshots in Entities, Value Objects, and Aggregates

### 4.1. Snapshots usually fit immutable Value Objects

A snapshot represents a set of values meaningful at a point in time and typically has no independent identity. Thus, it can be modeled as an immutable Value Object:

```java
public record ProductSnapshot(
    String sku,
    String name,
    String description,
    Instant capturedAt
) {
    public ProductSnapshot {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(name);
        Objects.requireNonNull(capturedAt);
    }
}
```

A Java `record` makes fields final and represents values by content. In a real system, include `description` only if the transaction must retain that description; do not add fields simply because the Catalog happens to have them.

### 4.2. Aggregates own snapshots

`OrderLine` can hold `ProductId` and `ProductSnapshot`. The Aggregate Root manages the line item's lifecycle and protects rules around quantity, price, and order total.

```java
public final class OrderLine {
    private final OrderLineId id;
    private final ProductId productId;
    private final ProductSnapshot product;
    private final Money unitPrice;
    private final Quantity quantity;

    public OrderLine(
        OrderLineId id,
        ProductId productId,
        ProductSnapshot product,
        Money unitPrice,
        Quantity quantity
    ) {
        this.id = Objects.requireNonNull(id);
        this.productId = Objects.requireNonNull(productId);
        this.product = Objects.requireNonNull(product);
        this.unitPrice = Objects.requireNonNull(unitPrice);
        this.quantity = Objects.requireNonNull(quantity);
    }
}
```

This abridged example shows the snapshot sitting inside line item state. Do not expose setters to mutate historical names or prices after the order has been placed. If a business adjustment occurs, record a separate adjustment or correction with a reason and timestamp.

### 4.3. Snapshots do not make the source object immutable

`Product` in the Catalog can still change its name, price, or status. The snapshot inside `Order` is only immutable with respect to that transaction. The two have separate lifecycles:

```text
Catalog Product
  name/price/status change over time
          |
          | read data and lock in at placement time
          v
OrderLine Snapshot
  name/price/tax stay fixed for the transaction
```

### 4.4. When historical adjustments are needed, do not silently edit snapshots

There are cases where documents or transactions must be fixed due to mistakes. Instead of overwriting the old snapshot, you can create:

- A credit note or debit note.
- A price adjustment.
- A correction record.
- A replacement document linked to the previous document.
- An audit entry recording old value, new value, reason, and actor.

The specific workflow depends on business needs and applicable regulations. The principle is to preserve traceability of what was previously recorded and why it changed.

## 5. Price and Commercial Term Snapshots

### 5.1. Current price differs from accepted price

Catalog prices can vary over time, by customer, quantity, campaign, or sales channel. When an order is finalized, store the accepted price along with currency and the components affecting the final amount.

A price snapshot may include:

- Unit price before adjustments.
- Currency.
- Discount and reason/campaign type.
- Applied tax rate or tax amount.
- Fees and surcharges.
- Quantity used in calculation.
- Line item total.
- Quote ID or pricing version.
- Quote timestamp and lock-in timestamp.

Not every system needs all these components. Identify what data is needed to recalculate, explain, and reconcile the locked-in amount.

### 5.2. Price Snapshot example

```java
public record PriceSnapshot(
    Money unitPrice,
    String priceListId,
    String pricingVersion,
    Instant quotedAt,
    Instant acceptedAt
) {
    public PriceSnapshot {
        Objects.requireNonNull(unitPrice);
        Objects.requireNonNull(quotedAt);
        Objects.requireNonNull(acceptedAt);
        if (acceptedAt.isBefore(quotedAt)) {
            throw new IllegalArgumentException(
                "Acceptance cannot precede quote time"
            );
        }
    }
}
```

This is an illustrative model. If a quote has a validity window, store `validUntil` or `expiresAt` and verify the quote is still valid when the Order accepts it. `pricingVersion` helps trace the rule that computed the price, but the version itself does not replace the amount snapshot if the outcome must remain fixed.

### 5.3. Do not recalculate old orders using current prices

Suppose a customer buys 2 items at a unit price of 125,000 VND. A week later the price increases to 149,000 VND. The old Order's total must rely on the 125,000 VND snapshot, unless there is a separate adjustment action per business rules.

```java
Money lineTotal = priceSnapshot.unitPrice().multiply(quantity.value());
```

Real calculations must handle precision, rounding, discounts, taxes, and currency policies. Do not pull `currentProduct.price()` to recalculate the total of a finalized transaction.

### 5.4. Quotes and snapshots have different roles

A Quote can be an object with its own lifecycle and expiration, allowing customers to preview prices before ordering. The snapshot in an Order records the accepted quote result.

If the quote expires or prices change before customer confirmation, the system may require re-quoting. When the Order is created, it must store the quote/version and locked-in values per policy.

### 5.5. Avoid reading prices and taxes from two different points in time

A common mistake is calling the Catalog for price, then calling the Tax Service later for the current tax rate. If rules change between the two calls, the snapshot may mix data that did not come from the same calculation.

You can use a versioned quote or pricing result containing all required components and confirmed in one consistent flow. If multiple services participate, the contract must specify effective time, version, and validity window of the result.

## 6. Address and Recipient Snapshots

### 6.1. Profile addresses differ from transaction addresses

A Customer may save a default address for future orders. However, an Order needs to store the delivery address confirmed by the customer for that specific order.

```java
public record DeliveryAddressSnapshot(
    String recipientName,
    String phoneNumber,
    String addressLine,
    String ward,
    String district,
    String province,
    String countryCode,
    Instant capturedAt
) {}
```

If the Customer changes their default address, the old order's `DeliveryAddressSnapshot` stays intact. Changing a delivery address after placing an order must be a separate business action, which may log change history and check shipment status.

### 6.2. A snapshot is not a copy of the customer profile

Store only the data needed for delivery, invoicing, or specific obligations. Do not copy the entire personal profile, preferences, login history, or unrelated data into every Order.

Addresses and phone numbers are personal data. Define purpose, access permissions, retention, masking, and workflows for data protection requests according to applicable policies and regulations.

### 6.3. Normalized addresses and display addresses

You can store normalized address components for carrier integration alongside a formatted display string for reproducing documents. If administrative boundaries or place names change, the snapshot must preserve the confirmed data from the time of the transaction according to its purpose.

Do not reconstruct old addresses by joining with current administrative directories if codes or names have changed in ways that distort history.

## 7. Snapshots of Applied Taxes, Terms, and Rules

### 7.1. Store results and rule traces

When a transaction applies taxes or discounts, identify which data must be retained:

- Taxable base.
- Tax rate.
- Tax amount.
- Tax type or policy code.
- Jurisdiction or applicable scope if needed.
- Rule version or effective time.
- Rounding method used.

Storing only `taxRate` may not suffice to reproduce the amount if the formula, calculation base, or rounding rule changes. For financial operations, both the calculated result and sufficient metadata to explain it are typically needed.

### 7.2. Accepted terms

A Subscription can reference `TermsAndConditionsVersion` while also storing the version/hash and the timestamp the user accepted. If the text of the terms must be provable, store the content copy or an immutable version store retrievable long-term; storing only a version number is insufficient if the corresponding content could be overwritten.

### 7.3. Result snapshots do not replace rule history

A snapshot retains the result applied to a single transaction. If the business needs to know all rules that were ever effective in the past, a separate rule-history or temporal-data model is required. Do not deduce all historical transactions solely from the current policy version.

## 8. Effective Time and Recorded Time

### 8.1. Two types of time with different meanings

In historical systems, distinguish:

- **Valid time:** the period during which a fact is considered true in the business.
- **Transaction/recorded time:** when the system stored or became aware of that fact.

For example, a price takes effect on April 1 but is entered into the system on April 3. Valid time starts April 1; recorded time is April 3.

These two times help answer two different questions: "Which price was effective on April 2?" and "On April 2, which price did the system know?".

### 8.2. Bitemporal data

Some domains need to store both valid time and recorded time. A bitemporal model enables querying along two time axes:

| Question | Time Axis |
|---|---|
| Price effective on the date the customer placed the order? | Valid time |
| From when did the system record that price? | Recorded time |
| After discovering a data entry error, what did the system know on the report date? | Recorded time combined with valid time |

Example history table:

```sql
CREATE TABLE product_prices (
    product_id VARCHAR(80) NOT NULL,
    amount DECIMAL(18, 2) NOT NULL,
    currency_code CHAR(3) NOT NULL,
    valid_from TIMESTAMP NOT NULL,
    valid_to TIMESTAMP,
    recorded_from TIMESTAMP NOT NULL,
    recorded_to TIMESTAMP
);
```

The schema above is illustrative only. Open/closed intervals, timezones, handling of overlapping intervals, and constraints ensuring a single effective price at any moment must be explicitly defined.

### 8.3. Snapshots and bitemporal history do not replace each other

A snapshot answers which value a transaction locked in. Bitemporal history answers how source data was effective and recorded over time. A system may need both:

- Product Price History manages prices by validity and recording time.
- Order Line stores the actual accepted price.

If price history is corrected due to an entry error, the old Order keeps its locked-in amount, while price history records a correction with effective time and known-at time.

### 8.4. OccurredAt, RecordedAt, and CapturedAt

Timestamps should have names expressing their meaning:

- `occurredAt`: when the business event occurred per domain definition.
- `recordedAt`: when the system recorded the event.
- `capturedAt`: when the snapshot was taken/locked in.
- `validFrom`/`validTo`: effective period of a fact.

Do not use one generic `timestamp` field for every purpose. That easily causes confusion in reporting and historical processing.

### 8.5. Clock, timezone, and precision

In distributed applications, clocks between machines can drift. Define an appropriate time source and precision. For absolute points in time, usually store `Instant`/UTC; for work schedules or invoice dates in local timezones, store the corresponding timezone or business date.

Injecting `Clock` into domain/application services makes testing deterministic. Do not arbitrarily call `Instant.now()` in multiple places within the same action if timestamps must represent the same business instant.

## 9. Snapshots, Event History, and Event Sourcing

### 9.1. Snapshots are not synonymous with Event Sourcing

A transaction snapshot stores a set of locked-in values inside an Aggregate. Event history stores events or changes that happened. Event Sourcing uses an event stream as the primary data source to reconstruct current state.

These three concepts can work together but are not synonymous:

| Storage Approach | Question Answered | Example |
|---|---|---|
| Transaction snapshot | What data did the transaction use? | Order price and address |
| Audit/history log | Who changed what, and when? | Delivery address change |
| Event Sourcing | From which sequence of events was Aggregate state formed? | `OrderPlaced`, `LineAdded`, `OrderCancelled` |

A CRUD system with a relational database can still need snapshots without using Event Sourcing.

### 9.2. Domain Events can carry necessary snapshots

An `OrderPlaced` Integration Event can include item names and locked-in prices if consumers need that information. Event payloads should maintain stable semantics and publish only necessary data.

Do not emit an event containing only `productId` and expect consumers to read the current Catalog to reconstruct historical prices. If consumers need the locked-in price, the event should contain that value or a reference to an accessible immutable historical source.

### 9.3. Events do not have to be copies of the entire Aggregate

An event describes what happened and the data consumers need. It does not need to serialize every internal field. Snapshots inside an Aggregate and Integration Event payloads can differ because they serve different purposes.

### 9.4. Corrections need separate events or records

If a transaction requires adjustment, record the adjustment action referencing the original transaction, the delta value, reason, and timestamp. Do not edit previously published historical payloads or silently replace the original snapshot, unless following a controlled, fully audited correction workflow.

## 10. Designing a Consistent Snapshot Creation Flow

### 10.1. Locking in data from a versioned source

If `Order` gets names from Catalog, prices from Pricing, and taxes from Tax Service, data could change between calls. Have a versioned and timestamped quote/pricing result or result bundle.

An application service can orchestrate:

1. Receive the order placement request.
2. Fetch a valid quote with products, prices, currency, and applicable conditions.
3. Obtain or confirm tax/discount results according to the defined contract.
4. Verify the quote is still valid and matches customer/quantity/context.
5. Create the `Order` with the locked-in snapshot.
6. Persist the Aggregate and record events transactionally.

Do not piece together values from multiple unversioned or temporally unrelated reads if they must form a unified commercial decision.

### 10.2. Application service example

```java
public OrderId placeOrder(PlaceOrderCommand command) {
    Instant acceptedAt = clock.instant();

    PricingQuote quote = pricingClient.getValidQuote(
        command.quoteId(),
        command.customerId(),
        acceptedAt
    );

    if (!quote.isValidFor(command.items(), acceptedAt)) {
        throw new QuoteExpiredOrChanged();
    }

    List<OrderLine> lines = command.items().stream()
        .map(item -> {
            QuotedItem quoted = quote.requireItem(item.productId());
            return OrderLine.fromSnapshot(
                item.productId(),
                quoted.productSnapshot(),
                quoted.priceSnapshot(),
                item.quantity()
            );
        })
        .toList();

    Order order = Order.place(
        OrderId.newId(),
        command.customerId(),
        lines,
        command.deliveryAddress(),
        acceptedAt
    );

    orderRepository.save(order);
    return order.id();
}
```

This is an abridged example. Quote verification, Order creation, and saving must sit within a workflow with proper error and concurrency control. If Pricing belongs to another service, Order's database transaction cannot span Pricing; the quote must have semantics for expiration, versioning, and independent acceptance.

### 10.3. Snapshots must be created at a clear business boundary

"Time of transaction occurrence" could mean when the customer clicks confirm, when the system accepts the order, when payment is captured, or when a contract takes effect. These milestones do not necessarily coincide.

Define which event makes a snapshot official. Examples:

- Price is locked in when the quote is accepted.
- Address is locked in when the Order is placed, though changeable via an address-update use case prior to dispatch.
- Terms are locked in when the customer confirms agreement.
- Tax is determined at the time goods/services are supplied if business/legal rules require it.

Do not use the database's `createdAt` to represent every business milestone when they carry different meanings.

## 11. Storing Snapshots in Databases and ORMs

### 11.1. Storing as explicit columns

For fields needing queries, filters, indexes, or constraints, storing them as dedicated columns is usually convenient:

```sql
CREATE TABLE order_lines (
    id VARCHAR(80) PRIMARY KEY,
    order_id VARCHAR(80) NOT NULL,
    product_id VARCHAR(80) NOT NULL,
    product_sku_snapshot VARCHAR(80) NOT NULL,
    product_name_snapshot VARCHAR(300) NOT NULL,
    unit_price_amount DECIMAL(18, 2) NOT NULL,
    unit_price_currency CHAR(3) NOT NULL,
    quantity INTEGER NOT NULL,
    captured_at TIMESTAMP NOT NULL
);
```

Column names with a `_snapshot` suffix help distinguish historical data from reference fields or current data. This is a helpful convention, not a mandatory rule.

### 11.2. Embedded Value Objects

JPA can map snapshots as `@Embeddable` or via converters/mappers:

```java
@Embeddable
public class ProductSnapshotEmbeddable {
    @Column(name = "product_sku_snapshot")
    private String sku;

    @Column(name = "product_name_snapshot")
    private String name;

    @Column(name = "product_description_snapshot")
    private String description;

    @Column(name = "product_captured_at")
    private Instant capturedAt;

    protected ProductSnapshotEmbeddable() {
        // ORM constructor
    }

    public ProductSnapshot toDomain() {
        return new ProductSnapshot(sku, name, description, capturedAt);
    }
}
```

This example illustrates mapping only. If the snapshot does not store a description, use an appropriate persistence/domain type instead of passing `null` into a field treated as required. If the ORM requires a default constructor, restrict its visibility and do not open public setters that break domain object immutability.

### 11.3. JSON columns when snapshot structures evolve

A JSON column can work when a snapshot is a payload rarely queried field-by-field and its structure must be stored by version. However:

- Payloads need schemas/versions.
- Migrations or upcasters are needed when reading old versions.
- Creating constraints and indexes per field is harder than with separate columns.
- JSON data must be validated for required fields.
- Do not use JSON to dodge design when fields have important query semantics.

### 11.4. Do not use ORM associations to source objects to display snapshots

If `OrderLine` has `@ManyToOne Product`, rendering an old order via `product.getName()` pulls the current name. To preserve history, read `productNameSnapshot` on `OrderLine`. Associations to `Product` are only for tracing or actions needing current data.

### 11.5. Cascades and ownership

A snapshot is transaction-owned state and is usually saved/deleted together with its owning Aggregate per the domain lifecycle. ORM cascades can assist persistence, but they do not define Aggregate boundaries. Do not cascade-delete `Product` or `Customer` merely because `Order` holds a snapshot and reference ID to them.

## 12. Snapshot Changes and Managing Corrections

### 12.1. Snapshots are generally immutable after lock-in

Once an Order is placed, the locked-in product name and unit price should not be altered by a Catalog sync task. If an address is changed under an allowed workflow, record a `ChangeDeliveryAddress` business action and decide whether to retain both the original and new addresses or keep only the current version with auditing.

### 12.2. Distinguishing data entry errors from effective changes

If a product name had a typo at purchase time, a correction may be needed. If the product name changed later due to rebranding, that is a current change and does not necessarily mean editing old orders.

Correction decisions must identify:

- The original confirmed value.
- The corrected value and reason.
- The requesting person or system.
- The correction timestamp and effective timestamp.
- Documents/events resulting from the correction.
- Whether consumers or partners must be notified.

### 12.3. Do not bulk-update snapshots when master data changes

A job syncing names/prices from Catalog to all old Orders causes history to mutate to match the present. If the goal is showing the latest info, query Catalog or build a separate current read model; do not overwrite transaction snapshots.

## 13. Legacy Data When Starting to Store Snapshots

### 13.1. History cannot be reliably inferred from current data

Suppose old Orders only have `productId` without a snapshotted name or price. The current Catalog shows a price of 149,000 VND, which does not prove the order was placed at that price. At purchase time it may have been 125,000 VND or carried a custom discount.

Do not backfill historical snapshots with current prices and treat them as facts that actually happened. That creates data that looks complete yet has a false origin.

### 13.2. Finding reliable historical sources

Snapshots may be recovered from:

- Versioned price tables with valid time.
- Stored quotes or checkout records.
- Issued invoices/receipts.
- Immutable event or audit logs.
- Data copies stored at the time of the transaction.
- Accounting systems or other official archives.

Each source must be evaluated for completeness, consistency, and provability. Do not assume a technical log is an authoritative business source of truth.

### 13.3. Marking confidence levels and provenance

If historical data must be migrated, provenance can be stored:

```text
snapshotSource = INVOICE_ARCHIVE
sourceReference = INV-2024-0042
reconstructedAt = 2026-11-18T08:00:00Z
confidence = VERIFIED
```

For unrecoverable records, use an explicit state such as `LEGACY_UNAVAILABLE` in persistence/read models or a distinct result type. Do not fabricate `Money(0, VND)` to represent an unknown price.

### 13.4. Migrations must not fabricate history

Backfills can convert formats when old values already contain sufficient data. But if a snapshot was never recorded, migration cannot turn current data into historical evidence. Maintain the distinction between:

- Snapshots captured at transaction time.
- Snapshots reconstructed from reliable historical sources.
- Unrecoverable historical data.

## 14. Snapshots, Privacy, and Retention

### 14.1. Store enough for the purpose, not indefinitely by default

Snapshots of addresses, phone numbers, recipient names, or identifiers can constitute personal data. Needing to retain transaction history does not mean every field must be kept forever.

Define:

- Business purpose or retention obligation.
- Minimal fields required.
- Who has permission to view snapshots.
- Retention period by transaction type.
- Masking or display restriction rules.
- How deletion/anonymization requests are handled when permitted.
- Impact of deletion on invoices, audits, and legal obligations.

### 14.2. Separating sensitive data from less sensitive snapshots when needed

If addresses and phone numbers have different retention policies from prices, SKUs, or currencies, store them in structures with separate access controls and lifecycles. Do not let permission to read an Order summary automatically grant access to all personal data.

### 14.3. Masking must not destroy data needed for legitimate processing

Support screens may show partially masked phone numbers; delivery or dispute-resolution systems may require full access based on authorization. Separate display representations from raw data access permissions.

## 15. Common Mistakes

**Storing only IDs and always joining current data.** Transaction history mutates with master data. Store snapshots for locked-in values.

**Copying the entire source Aggregate.** Snapshots bloat, create coupling, and retain unnecessary data. Keep only fields needed to explain the transaction.

**Treating snapshots like a cache.** Transaction snapshots must not auto-refresh when sources change.

**Recalculating old transactions with current prices or taxes.** Results may differ from what was accepted. Use locked-in values and separate corrections when needed.

**Reading data from multiple sources at unrelated times.** Can create snapshots mixing multiple price/tax versions. Use versioned quotes or a locking flow with clear semantics.

**Using one timestamp for every point in time.** `occurredAt`, `recordedAt`, `capturedAt`, and `validFrom` carry different meanings.

**Using local time without a timezone.** Reporting and reconciliation can break across timezone changes or regions. Store `Instant`/UTC and timezone/business date when needed.

**Editing historical snapshots when master data changes.** This breaks explainability of old transactions. Record separate corrections or adjustments.

**Backfilling old snapshots with current data.** Generated values lack historical evidence. Find reliable sources or mark them unrecoverable.

**Snapshotting all personal data without retention.** Increases privacy risk and storage cost. Apply data minimization, access control, and retention.

**Confusing snapshots with Event Sourcing.** Snapshots are locked-in data; event history and event sourcing are different historical mechanisms.

## 16. Process for Designing Transaction Snapshots

```mermaid
flowchart TD
    A[Identify transaction and lock-in milestone] --> B[List historical questions to answer]
    B --> C[Classify: reference ID, snapshot, temporal history]
    C --> D[Choose minimal fields and reliable source]
    D --> E[Define immutable snapshot Value Object]
    E --> F[Lock in version, timestamps, and provenance]
    F --> G[Persist snapshot with Aggregate]
    G --> H[Manage corrections and retention]
    H --> I[Test after master data changes]
```

Implementation steps:

1. Identify the business action that locks in the transaction.
2. List the questions the system needs to answer when reviewing the transaction later.
3. Distinguish data needing current references from data needing historical preservation.
4. Select minimal fields, reliable data sources, and versions.
5. Define the snapshot as a Value Object or immutable structure owned by the Aggregate.
6. Record `capturedAt`, `occurredAt`, `recordedAt`, or valid time accurately according to meaning.
7. Persist the snapshot in the same transaction as the finalized Aggregate.
8. Define correction, audit, provenance, and retention policies.
9. Handle legacy data using historical sources; do not guess from current data.
10. Test history after source data changes.

## 17. Checklist

Before finalizing snapshots for a transaction, verify:

- [ ] Is the business milestone at which information is locked in identified?
- [ ] Are the historical questions to be answered identified?
- [ ] Are reference IDs present to trace source objects when needed?
- [ ] Are values that must remain fixed stored in a dedicated snapshot?
- [ ] Does the snapshot contain only data necessary for the transaction?
- [ ] Is the snapshot represented as an immutable Value Object or equivalent structure?
- [ ] Do prices include currency, precision, discounts/taxes, and rounding as needed?
- [ ] Are quotes/versions and effective times stored where needed?
- [ ] Do addresses/recipients reflect data confirmed for the transaction?
- [ ] Is effective time distinguished from recorded/captured time?
- [ ] Are data source and provenance traceable?
- [ ] Is the snapshot saved atomically with the transaction within the transaction boundary?
- [ ] Do master data changes leave historical snapshots untouched?
- [ ] Do corrections carry reason, actor, timestamp, and link to the original record?
- [ ] Is legacy data prevented from being backfilled with current values without evidence?
- [ ] Does personal data have appropriate access control, retention, and masking?
- [ ] Are tests in place covering changes to Product, Customer, Price, or Tax?

## 18. Self-Check Questions

1. Why might storing only `ProductId` on `Order` be insufficient to reproduce old transactions?
2. How does a snapshot differ from a cache?
3. When should both a reference ID and a snapshot be stored?
4. Why can `OrderLine` own `ProductSnapshot` as a Value Object?
5. When price and tax come from two services, what risk arises if they are read at different times?
6. How does valid time differ from recorded time?
7. Is a snapshot synonymous with Event Sourcing?
8. When historical info must be fixed, why should a snapshot not be silently overwritten?
9. Can old order prices be backfilled using current Catalog prices?
10. Why do address snapshots require dedicated privacy and retention policies?

**Suggested Answers:**

- Question 1: An ID only identifies the product; name, price, currency, tax, and status may have changed. Old orders must retain the locked-in values.
- Question 2: A cache is a temporary copy that can refresh; a transaction snapshot is immutable historical data locked at a milestone and never auto-updated from the source.
- Question 3: When you need both to trace back to the current object and reproduce the values used for the transaction.
- Question 4: A snapshot is a set of values without independent identity, belonging to the line item's lifecycle and needing to remain unchanged after the Order is placed.
- Question 5: The snapshot may mix a price from one version and tax from another, creating an inconsistent commercial outcome. Use a versioned quote or a clearly timed lock-in workflow.
- Question 6: Valid time is when a fact is effective in the business; recorded time is when the system recorded/learned about that fact.
- Question 7: No. Snapshots store locked-in values; Event Sourcing uses an event stream as the source to reconstruct state.
- Question 8: Overwriting erases knowledge of what the system previously recorded. A separate correction keeps the original value, reason, and change trail.
- Question 9: No, unless there is evidence that the current price was indeed the historical price. A quote, invoice, event, or reliable price history is needed; otherwise mark it unrecoverable.
- Question 10: Addresses and phone numbers are personal data; purpose limitation, viewing permissions, retention periods, and anonymization/deletion workflows are required under applicable regulations.

## Conclusion

Snapshots help transactions preserve meaningful values from the time they were established, even as source data continues to evolve. A sound design typically pairs reference IDs for traceability with immutable snapshot Value Objects to safeguard applied prices, products, addresses, taxes, or terms. You must define the lock-in milestone, data source and version, distinguish valid time from recorded time, manage audited corrections, and avoid fabricating history from current data without evidence. Properly placed within Aggregates, snapshots allow invoices, refunds, warranties, and reconciliations to interpret transactions accurately over time.

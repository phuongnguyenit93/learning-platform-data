# Choosing the Right Level of Detail for Each Context

When building a domain model, development teams often face two questions: how deeply should a concept be described, and which information should appear in that model? A product in an e-commerce system might need a name, images, description, selling price, SKU code, stock count, warehouse location, packaging dimensions, and many other attributes. Yet not every Bounded Context needs all of that information.

Product Catalog needs to describe products so customers can search and choose. Sales needs to record which item a customer bought, in what quantity, and at what price when placing the order. Inventory needs to manage stock codes and sellable quantities per warehouse. Fulfillment needs to know which items must be picked, packed, and handed over. Forcing all contexts to share one giant Product model fills the model with data and rules unrelated to each context's responsibility. Making the model too thin, on the other hand, leaves it unable to protect critical business decisions.

In Domain-Driven Design (DDD), a model's level of detail should match the **context, intended purpose, and business decisions that context owns**. A good model is not the one with the most attributes. It is the one that expresses with sufficient precision the concepts, behaviors, and invariants needed within its scope.

After this lesson, you will be able to:

- Explain why different Bounded Contexts may need different levels of detail for the same concept.
- Choose required information and rules based on use cases, decisions, and invariants.
- Recognize over-modeled and under-modeled designs.
- Distinguish domain models from read models and snapshot data.
- Design data exchange across contexts without leaking internal models.

## 1. What Does Level of Detail in a Model Mean?

Level of detail (*granularity*) expresses how deeply a model describes a concept, which cases it distinguishes, and which rules it protects. It is not simply the number of fields in a class.

For example, a `Customer` model may need only `CustomerId` and a display name on a lookup screen. Yet in a credit management context, `Customer` may require an identity profile, assessment history, guarantor relationships, credit limits, compliance status, and effective dates. The two models carry different levels of detail because they serve different decisions.

You can examine level of detail through three questions:

1. **What does the model need to know?** Which attributes, related concepts, and historical data are necessary?
2. **What does the model need to distinguish?** Which statuses, object types, or cases carry distinct meaning?
3. **Which rules does the model need to protect?** Which conditions must always hold true when performing business behaviors?

For example, if the system only displays product names, a data structure containing ID and name may suffice for that screen. However, if the system decides whether a purchase is allowed, it needs the finalized price, sale conditions, quantity, order status, and related rules. If it decides inventory holds, it needs an inventory and reservation model capable of protecting quantity invariants.

Therefore, you cannot judge a model merely by counting fields, classes, or tables. You must check whether the model supports the right decisions within its context.

## 2. Bounded Contexts Define Model Scope

A Bounded Context is a boundary within which a domain model and Ubiquitous Language have consistent meaning. Each context owns part of the business and may need its own representation for concepts that appear in multiple places.

Consider the `Product` concept across four contexts:

| Context | Primary Business Question | Product Details of Interest |
|---|---|---|
| Product Catalog | Which items can customers explore and select? | Name, description, images, categories, published attributes, variants, and publication status |
| Sales | Which item did the customer agree to buy and under what terms? | Product reference ID, SKU, finalized name and price, quantity, discount, or tax details saved per transaction |
| Inventory | How many units are available to sell or reserve? | SKU, warehouse, on-hand quantity, reserved quantity, available quantity, and reservation rules |
| Fulfillment | Which items must staff pick and pack? | SKU or barcode, quantity to pick, dimensions, weight, storage requirements, and handling instructions |

These contexts may refer to the same real-world item, yet they do not need the same `Product` class. Product Catalog cares about published content; Sales needs proof of agreed purchase terms; Inventory manages stock quantities; Fulfillment identifies and handles physical goods.

A Catalog model may contain dozens of descriptive attributes that Inventory never needs to know. Conversely, Inventory needs reservation and warehouse-location details that Catalog should not own. Merging everything into one model causes changes in one context to impact others unnecessarily.

### The Same Word Does Not Require the Same Structure

The Ubiquitous Language must remain consistent inside each Bounded Context. That does not mean the entire enterprise must use a single model for every word.

In Catalog, `Product` may be a published product. In Sales, `OrderLine` may hold a snapshot of product details at purchase time. In Inventory, `StockItem` represents the unit tracked for stock. These names and structures differ because they represent different facets of the domain.

When exchanging data across boundaries, sending and receiving contexts need clear contracts and explicit translation. The receiving context should take only the data needed for its own decisions rather than depending on the sender's entire internal model.

## 3. Selecting Detail Based on Purpose and Use Cases

Before adding an attribute or concept to the model, identify which use case needs it. A model typically exists to support concrete behaviors and decisions, such as:

- Searching and displaying products.
- Accepting or rejecting an order.
- Calculating the amount due.
- Reserving inventory quantities.
- Determining items to pick and how to pack them.
- Explaining a past decision.

For each use case, ask:

- What outcome does the actor want to achieve?
- Which decision must the model make?
- Which data serves as input to that decision?
- Which rule must always be protected?
- Which exceptions alter the outcome?
- Must the value at the time of the transaction be preserved?

For instance, the “order two backpacks” use case in Sales does not need full marketing descriptions or product photos. It needs to know which SKU the customer is buying, in what quantity, and which price and commercial terms were accepted. If prices can change afterward, `OrderLine` must store the finalized price so transaction history does not shift when Catalog updates.

Conversely, the “customer searches for a black backpack” use case in Catalog requires color attributes, descriptions, and search metadata. It does not need reserved counts per warehouse to define product content. If availability needs to be displayed, Catalog can use availability data supplied by Inventory through a suitable contract.

## 4. Using Business Decisions and Invariants to Determine Depth

A domain model needs enough detail to make correct decisions and protect its invariants. An invariant is a condition that must always hold true within the model's consistency boundary, usually protected by an Aggregate.

Examples in Sales:

- An `Order` must have at least one line when placed.
- An `OrderLine`'s quantity must be greater than 0.
- Finalized prices must not silently change after an `Order` is confirmed.
- An `Order` may transition to certain statuses only when sales-policy conditions are met.

Examples in Inventory:

- Cannot reserve more than available quantity according to inventory rules.
- A reservation must reference a valid SKU and warehouse.
- The same reservation must not be released multiple times in a way that corrupts available stock.

These invariants demand different details. Sales needs `Order`, `OrderLine`, `Money`, `Quantity`, and related policies. Inventory needs `StockItem`, `Warehouse`, `Reservation`, and stock calculations. Putting all of these concepts into one `Product` Aggregate would create an overly broad consistency boundary and tie together unrelated decisions.

### Models Become More Detailed When Decisions Require Finer Distinctions

Consider a refund decision. If policy only needs to know how much the transaction collected and how much may be refunded, the model might need `Money`, `PaymentReference`, and `RefundPolicy`. If policy distinguishes shipping fees, taxes, discounts, promotional items, and partial refunds, the model must represent those components separately.

Do not add detail merely because the data is available. Add it when it alters a decision, protects a rule, explains history, or supports a defined use case.

## 5. Three Perspectives for Building a Model

During design, you can move from conceptual descriptions to a rule-bearing model and finally to implementation structure. These are complementary views, not three types of Bounded Contexts.

### Conceptual Level: Identifying What Exists in the Domain

At this level, the team aligns on key terms and relationships. For example, in Sales: Order, Order Line, Customer, Payment Reference, Cancellation. There is no need yet to decide whether each concept is a class, table, or service.

The goal is to clarify meaning: when is an Order formed? How does Order Line differ from Product? Who can cancel an Order? Can an Order be fulfilled via multiple Shipments?

### Rule Level: Defining Behavior and Boundaries

At this level, the model expresses states, behaviors, preconditions, and invariants. For instance, an Order can be placed only with at least one line; once confirmed, line prices are locked according to approved terms.

The team may identify Entities, Value Objects, Aggregates, Domain Services, and Domain Events if they help express the domain more clearly.

### Implementation Level: Choosing Appropriate Technical Structure

At this level, developers decide classes, modules, repositories, database mappings, API contracts, and persistence approaches. Code structure should support the understood model and boundaries, not replace domain discovery.

For example, `Money` can be a Value Object in the domain model stored as two columns `amount` and `currency`. That storage layout does not alter the business meaning of Money. Likewise, one Aggregate may be stored across several tables while remaining a single domain consistency boundary.

## 6. Avoiding Over-Modeling

Over-modeling introduces concepts, attributes, or abstractions that do not help current business decisions. It increases the number of rules to maintain and makes it harder for team members to see what actually matters.

Warning signs:

- Every field from an external system is imported into the domain model despite no use case using it.
- One class holds numerous attributes solely for individual screens or reports.
- The model has many statuses whose meanings domain experts cannot tell apart.
- Simple CRUD operations are wrapped in multiple layers and abstractions that protect no rules.
- One context must understand internal details of another context even though it makes no related decisions.
- Every minor change requires updating many objects because they share an overly large model.

For example, Inventory needs SKU, warehouse, and reservable quantity. If it has to load the full `Product`—including marketing copy, images, SEO metadata, videos, and campaign content—just to reserve stock, the model carries far too much detail outside Inventory's responsibility.

### How to Trim Unnecessary Detail

1. List the use cases that genuinely use the model.
2. Mark which fields participate in decisions or invariants.
3. Move display-only data to a read model where appropriate.
4. Keep data belonging to other contexts as references or minimal contracts.
5. Remove abstractions lacking clear domain responsibility after confirming no consumers remain.

“Simplicity” should not be mistaken for stripping out every detail. A complex yet critical rule still needs full modeling. The goal is removing parts that do not serve the context's responsibility, not removing what gives the domain meaning.

## 7. Avoiding Under-Modeling

Under-modeling fails to express critical decisions and invariants. Business logic then leaks into controllers, queries, scripts, or scattered conditionals.

Warning signs:

- An Entity has only getters/setters while the business involves rich behaviors and transition preconditions.
- Important values such as money, quantity, rates, or time intervals are stored only as primitives with no validity rules.
- Multiple blocks of code duplicate the same policy.
- Meaningful distinctions between states are lost.
- It is impossible to explain why an old transaction was accepted or rejected.
- A data update can violate an invariant because no clear consistency boundary exists.

For example, if `Order` only has `status = "DONE"`, developers cannot tell whether “DONE” means accepted, paid, delivered, or archived. The model needs states and events distinguishing the milestones the domain actually cares about.

Another example is using `double` for money without rules for currency, precision, and rounding. When monetary amounts carry financial meaning, `Money` should be a Value Object with explicit rules.

### Adding Detail When the Domain Demands It

- Split states when each state has distinct behaviors or transition permissions.
- Create Value Objects when a value carries its own semantics and validity rules.
- Move behavior into Entities/Aggregates when it protects invariants.
- Record Domain Events when an occurrence is meaningful and needs explicit expression.
- Store snapshots when facts at transaction time must be preserved.

## 8. Cross-Context Example: Product in Catalog, Sales, Inventory, and Fulfillment

Suppose a company sells a backpack. Four contexts care about this item while serving different goals.

### Product Catalog: Describing What Customers Can Choose

Catalog might model:

```text
Product
  productId
  name
  description
  images
  category
  attributes
  variants
  publicationStatus
```

Catalog needs detail on how products are presented, searched, and published. It may manage descriptions, photos, categories, colors, sizes, and variants. A Product may be unpublished, discontinued, or visible only on certain channels.

### Sales: Recording Accepted Purchase Terms

Sales might model an Order Line as follows:

```text
OrderLine
  productReference
  sku
  productNameSnapshot
  quantity
  unitPriceSnapshot
  discountSnapshot
  taxTreatmentSnapshot
```

Sales needs to identify the item and preserve transaction terms. Snapshotted names and prices ensure invoices or order histories still reflect what the customer bought even if Catalog later renames the item or changes prices.

Sales does not need to duplicate Catalog's entire photo gallery, SEO text, or description revision history. While a customer edits a cart before ordering, Sales can fetch current commercial info via an appropriate contract, yet once the Order is accepted, terms that must be preserved are recorded per policy.

### Inventory: Managing Quantities by SKU and Warehouse

Inventory cares about:

```text
StockItem
  sku
  warehouseId
  onHandQuantity
  reservedQuantity
  availableQuantity
  reservations
```

`availableQuantity` can be derived by policy from physical stock, reserved quantities, unsellable quantities, or other adjustments. Inventory protects reservation invariants. It does not need to know how long the marketing description is or which cover photo is displayed.

### Fulfillment: Preparing Physical Items

Fulfillment may need:

```text
PickItem
  sku
  barcode
  quantityToPick
  storageLocation
  dimensions
  weight
  handlingInstructions
```

Fulfillment needs to identify the exact physical item to pick, its bin location, and handling rules. For certain goods, storage or packaging instructions are vital details. These fields can come from context-owned data or be snapshotted as the workflow requires.

### Comparing the Four Models

| Aspect | Catalog | Sales | Inventory | Fulfillment |
|---|---|---|---|---|
| Primary identity | Product/Variant | Order Line and referenced SKU | Stock Item per warehouse | Pick Item or Shipment Line |
| Goal | Help customers select goods | Preserve purchase transactions | Manage stock quantities | Pick, pack, and ship |
| Price | May display current price | Needs finalized price | Usually not a core concern | Usually not needed |
| Description & images | Crucial | May store minimal snapshot | Usually not needed | May need reference photo or instructions |
| Stock quantity | May show summary info | Needs purchasability per policy | Core data and decision | Needs quantity to pick and picking status |
| Core rules | Publishing and categorization | Transaction & price acceptance | Reservations and availability | Picking, packing, and dispatch |

These models can share reference IDs like `productId` or `sku`, without sharing a single object. Each context interprets data in its own language and responsibility.

## 9. Choosing Between References, Snapshots, and Queried Data

An important decision when picking granularity is how to hold data originating from another context.

### Reference: Keeping Only an Identifier

References fit when a context only needs to know the related object to call a contract or look up details when needed.

For example, Payment can hold `orderId` to know which order a payment serves. It does not need to store Sales's entire `Order`. References reduce duplication, though queries must account for the possibility that source data has changed or is unavailable.

### Snapshot: Preserving Values at the Moment of Occurrence

Snapshots fit when the domain must preserve terms or historical evidence.

For example, `OrderLine` stores the product name and finalized price. If Catalog changes the price the next day, order history must still reflect the price at purchase time. Similarly, a confirmed delivery address can be snapshotted so fulfillment does not silently shift when the customer updates their profile address.

Snapshots are not arbitrary copies. Define precisely which values must remain immutable, when the snapshot is taken, and who is permitted to amend them later.

### Query or Projection: Fetching Data for Display

A context may need to display aggregated data from several sources. Rather than cramming all that data into the domain model, the system can use an appropriate query or read model.

For instance, an order details screen can display the latest payment status, shipping progress, and product names. This can be a projection updated from events or queried across contexts via APIs. Projections serve reads; they do not automatically become decision sources for Payment, Fulfillment, or Sales invariants.

| Data Strategy | Use When | Risk to Manage |
|---|---|---|
| Reference | Only need to identify the other object | Source may be unavailable or data may have changed |
| Snapshot | Must preserve facts at a point in time | Must define capture timing and valid amendment rules |
| Query/projection | Need aggregation or display views | Data may lag and must not replace decision sources |

## 10. Distinguishing Domain Models from Read Models

A Domain Model supports business behaviors and decisions. A Read Model supports querying, searching, and display. The two models can have different structures even when drawing from the same domain.

For example, `Order` in Sales may be an Aggregate with `place()`, `cancel()`, and `changeShippingAddress()`. Meanwhile, an order-list screen needs a projection containing `orderId`, `customerName`, `totalAmount`, `paymentStatus`, `shipmentStatus`, and `placedAt`.

The projection can combine data from Sales, Payment, and Fulfillment for fast queries. Yet if a user clicks “Refund,” the application sends a request to the Payment Context per Payment's contract. Never update `paymentStatus` directly in a read model and treat that as a refund decision.

In CQRS architectures, write and read models can be explicitly separated. However, do not apply complex CQRS to every use case. Separate them only when query, performance, or read-shape needs differ enough to justify it.

## 11. Granularity Evolves Across Lifecycles and Time

Some concepts require finer modeling when time alters the meaning of data.

Examples:

- A product's current price differs from the finalized price in an Order.
- A customer's current address differs from the address used for an older Shipment.
- A current credit limit differs from the limit in effect when a loan was approved.
- A new refund policy may differ from the policy applicable to past transactions.

When history must be explainable, the model may need snapshots, policy versions, or effective timestamps. Keeping only current values can prevent the system from reconstructing why past decisions were made.

Ask:

- Can data change after a transaction is confirmed?
- When it changes, must past transactions keep their original interpretation?
- Do we need to know which policy was active when a decision occurred?
- Must change history be kept for audit or explanation?

Not every field needs full versioning or history. Add them only for concrete business, legal, or operational requirements.

## 12. How to Choose Level of Detail per Context

Apply this workflow when starting to model a context:

### Step 1: Define the Context's Responsibility

Write one sentence describing which capability the context owns and which decisions belong to it. For example: Inventory is responsible for sellable stock quantities and warehouse reservations.

### Step 2: List Key Use Cases

Select the behaviors that must be supported. For Inventory, these might be stock intake, stock adjustments, reserving, releasing reservations, and stocktaking.

### Step 3: Identify Invariants and Exceptions

For each use case, ask what must always remain true and which scenarios alter the outcome. For example, a reservation may be rejected if available quantity is insufficient or the SKU is not permitted for sale at that warehouse.

### Step 4: Select Required Information

List data directly involved in decisions. Distinguish context-owned domain data, cross-context references, snapshots to preserve, and display-only data.

### Step 5: Choose the Level of Distinction

If two cases carry different behaviors, permissions, or lifecycles, the model may need to distinguish them. If a difference affects no decisions in the context, creating separate types or states may be unnecessary.

### Step 6: Test with Real Examples

Run the model through normal and exception scenarios. Ask domain experts to verify that the model expresses facts and outcomes accurately.

### Step 7: Check Boundaries with Other Contexts

Identify which data is exchanged, how it is translated, and who owns each decision. If the model must know too many internal details of another context, revisit the contract or boundary.

### Step 8: Adjust Based on Evidence

When new use cases arrive or rules change, review whether the model needs more detail or whether parts have become redundant. Never keep an outdated model merely because it has already been implemented.

## 13. A Pragmatic Decision Table

When considering adding a field, Entity, Value Object, or state, use this question table:

| Question | If Yes | If No |
|---|---|---|
| Does it participate in a business decision of this context? | Include in the model or required contract | Consider placing in a read model or owning context |
| Does it help protect an invariant? | Model explicitly and enforce in behavior | Do not put in an Aggregate merely because data exists |
| Does historical value need preservation? | Consider a snapshot or version | Reference/query may suffice if appropriate |
| Does it have an independent lifecycle or rules? | Consider a distinct concept or type | Keep as an attribute if it lacks independent meaning |
| Do other contexts need this data? | Design a minimal, clear contract | Keep internal to the context |
| Does a real use case use it? | Record the use case and verify | Defer until evidence arrives |

This table is a questioning tool, not an automatic algorithm. A field may not participate in current decisions yet be required for audit or compliance; in that case, document the reason and owner clearly.

## 14. Java Example: Keeping Money Meaningful in Sales

Suppose Sales needs to store finalized prices on an Order Line. Using a primitive number for amount and a string for currency might suffice for storage, yet calculation logic easily scatters everywhere.

A `Money` Value Object consolidates meaning and rules:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        int fractionDigits = currency.getDefaultFractionDigits();
        if (fractionDigits >= 0) {
            amount = amount.setScale(fractionDigits, RoundingMode.UNNECESSARY);
        }
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(amount.add(other.amount), currency);
    }
}
```

This is a simple example. Scale, rounding, currency units, and arithmetic rules must suit the domain and supported currencies. The key point is that Sales represents money as a meaningful concept rather than letting every caller handle it ad hoc.

In Inventory, `Money` may not need to appear inside the reservation-managing Aggregate if reserving stock does not depend on price. An inventory report can display stock valuation through a separate projection. The same product does not mean every context must carry the same Value Object.

## 15. Factors Influencing Level of Detail

There is no fixed level of detail for every context. Consider these factors:

**Business complexity.** Many rules, exceptions, and states may warrant a richer model.

**Rate of change.** Volatile business areas need understandable, adaptable models. Avoid hardcoding fast-changing policies into rigid data structures.

**Decision risk.** Decisions affecting money, customer entitlements, or compliance generally require clearer data, history, and rationale.

**Consistency boundaries.** Invariants that must be protected together may require clear Aggregates or responsible models. Avoid expanding an Aggregate simply to pack in more fields.

**Read requirements.** Screens, reports, and search often need richer projections than the write domain model.

**Team ownership.** Contexts owned by different teams usually require explicit contracts and bounded data exchange.

**Time and audit.** When past decisions must be explained, snapshots, versions, or event histories may be necessary.

**Operational cost.** Every new type, abstraction, and rule incurs implementation, testing, and maintenance overhead. Detail must deliver commensurate value.

## 16. Common Mistakes

**Using one shared model for all contexts.** This bloats the model and forces teams to depend on unrelated details. Let each context represent concepts according to its own responsibility.

**Equating level of detail with field count.** Many fields do not mean a deep model. A small Value Object like `Money` can carry more critical rules than a DTO with dozens of properties.

**Putting display data into Aggregates.** Long descriptions, photos, or SEO tags may belong in a Catalog read model, not inside an Aggregate protecting sales rules.

**Pushing rules outside the domain model.** If a critical invariant lives only in controllers or scripts, other use cases can bypass it.

**Using current data to explain past transactions.** Prices, addresses, or policies change. When the domain needs history, store purposeful snapshots or versions.

**Using projections to make write decisions.** Read models can lag or be aggregated. Decisions protecting invariants must be made by the context owning that data and those rules.

**Creating a custom type for every field.** Value Objects help when values carry distinct semantics or validity rules. There is no need to wrap every string in a class if it adds no clarity.

**Optimizing the model for a single screen.** Screens change rapidly. Consider a separate read model instead of coupling the domain model to UI layout.

## 17. Self-Check Exercise

A car rental business has three Bounded Contexts: Fleet Management, Booking, and Maintenance. All three care about a vehicle.

Propose the level of detail for the `Vehicle` model in each context and explain:

1. How does Fleet Management manage license plates, vehicle models, manufacturing year, ownership status, and operational status?
2. What does Booking need to know about when a vehicle can be booked, vehicle class, finalized rental rate, and handover conditions?
3. Which mileage, maintenance schedules, repair items, parts, and breakdown history does Maintenance track?
4. When a vehicle enters maintenance, which context decides it is no longer available to book?
5. Should Booking keep a reference to `Vehicle` or snapshot specific details when confirming a booking?
6. Might a vehicle lookup screen need a read model aggregating data from all three contexts?

Hints:

| Context | Model Focus | Example Details |
|---|---|---|
| Fleet Management | Vehicle identity and operational status | `VehicleId`, license plate, vehicle class, fleet status, branch |
| Booking | Rental terms and customer commitments | `VehicleReference`, booked class, snapshotted rate, rental period, handover terms |
| Maintenance | Technical condition and service history | Odometer mileage, service schedule, Work Order, parts, inspection results |

Fleet Management may own whether a vehicle is cleared for fleet operation; Maintenance owns technical decisions about maintenance work. Booking receives availability information through clear contracts and retains finalized rental terms. Final boundaries must be confirmed against the enterprise's actual workflows.

## Conclusion

A model's level of detail must match the responsibilities of its Bounded Context, its use cases, and the decisions and invariants it protects. The same real-world concept can be represented differently in Catalog, Sales, Inventory, or Fulfillment because each answers different questions.

Avoid both extremes: over-modeling increases coupling and maintenance cost; under-modeling scatters rules and leaves them unprotected. Distinguish domain models from read models, choose references versus snapshots according to historical needs, and include only details with a clear justification. As the domain or use cases evolve, re-verify the level of detail rather than assuming the current model always remains right.

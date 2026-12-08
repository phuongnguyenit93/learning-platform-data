# Identifying Contexts That Are Too Large, Too Small, or Have Overlapping Responsibilities

In Domain-Driven Design (DDD), a Bounded Context is the boundary within which a domain model and business language have consistent meaning. This boundary helps the team know which model is being used, which rules apply, and who is responsible for changing it. Defining boundaries is not simply dividing a system into modules or microservices. A bounded context can be implemented as a module in a monolithic application, an independent service, or multiple technical components; what matters first is the model boundary and business responsibility.

If a context encompasses too many distinct capabilities and models, it can become too large. If one capability is split into too many small contexts, teams must coordinate across many contracts for changes that should have been handled together. Another issue arises when two contexts both decide or update the same business area, causing overlapping responsibilities. These issues increase the cost of change, cause misunderstandings, and make the system difficult to evolve.

This lesson presents the signs to identify these three situations, how to investigate their causes, and how to adjust boundaries based on models, rules, ownership, and actual change flows.

## 1. Bounded Context Is the Boundary of a Consistent Model

A large business domain typically contains multiple subdomains and perspectives. The same real-world concept may be described differently depending on the goals of the department using it. For example, Catalog cares about how a product is described and listed; Inventory cares about sellable quantity at each warehouse; Fulfillment cares about the unit of goods to pick, pack, and ship.

Bounded Context defines the scope within which a specific model is valid. Within that scope:

- Terms have clear and consistent enough meaning for domain experts and the development team to use.
- Related rules and behaviors are expressed with an intentional model.
- Business responsibility and decision authority over data, state, and changes can be identified.
- External parts interact through defined contracts or integration mechanisms.

A Bounded Context is not synonymous with an entity, database table, team, source repository, or microservice. Those elements can help implement or manage boundaries, yet they do not by themselves create proper domain boundaries.

One context can contain multiple entities and multiple use cases if they serve one consistent model. Conversely, a familiar entity name such as `Customer`, `Product`, or `Order` can have different models across different contexts. Boundaries should not be decided solely by counting classes or tables.

## 2. Signs a Bounded Context Is Too Large

Overly large contexts usually appear when multiple distinct business capabilities are placed under a single model even though they have different terms, rules, lifecycles, or rates of change. Initially, grouping them this way may help a team move faster. As the system grows, coordination costs and ripple effects begin to climb.

### 2.1. One Term Carries Multiple Meanings Within the Same Context

A notable sign is the same name having to serve multiple groups with different understandings. For instance, `Product` in one context serves simultaneously as storefront display content, warehouse storage unit, priced item, and revenue reporting object.

When that happens, the `Product` class tends to accumulate many unrelated attributes and methods. A change to product descriptions can impact inventory handling; changing pricing rules can force the warehouse team to update even though their business rules did not change.

Examine whether groups are using the same word for different concepts. If each group needs its own definition, lifecycle, and rules, the model may be exceeding its scope of consistency.

### 2.2. Multiple Teams Have Independent Reasons to Change

Large contexts often have multiple teams or stakeholders modifying the same area of code for different goals. For example:

- The Catalog team changes descriptive attributes, categories, and listing content.
- The Inventory team changes stock reservation rules, inventory adjustments, and cycle counts.
- The Pricing team changes pricing policies, discounts, and validity periods.
- The Fulfillment team changes stock allocation, packing, and shipment handling.

If every change goes through one context and touches the same `Product` model, releasing and testing become heavy. This is a sign that multiple business capabilities have been bundled together, especially when teams can clearly articulate independent reasons to change.

### 2.3. Rules and States Become Hard to Understand

A context can become too large when one object must carry states serving multiple workflows. For example, a product's `status` field ends up containing `DRAFT`, `PUBLISHED`, `OUT_OF_STOCK`, `RESERVED`, `DISCONTINUED`, `DAMAGED`, and `ARCHIVED`. These statuses may belong to different lifecycles: catalog listing, inventory, allocation, and commercial lifecycle.

If a state transition needs to check rules from multiple departments, ask whether those rules truly belong to the same model and consistency unit. Do not build a giant state machine just to reflect every workflow in the enterprise.

### 2.4. Small Changes Create a Large Blast Radius

A local change routinely requires multiple teams to edit code, update data, run tests, and coordinate releases. Regression bugs occurring in seemingly unrelated areas are also a signal worth investigating.

However, a broad impact scope does not automatically prove the context is wrong. A cross-cutting rule or shared contract might be legitimate. Find the root cause: does that dependency stem from a real business rule, or from disparate models being fused together?

### 2.5. One Model Attempts to Serve Multiple Levels of Detail

A model for catalog screens may need name, images, description, and search attributes. A model for warehouse operations needs SKU, dimensions, storage location, and quantity. A finance model needs item code, cost basis, and revenue recognition rules. If one context tries to serve all these views with the same model, it may have turned into a generic data bucket rather than a clearly bounded domain model.

## 3. Signs a Bounded Context Is Too Small

Breaking contexts down can help separate models and responsibilities. However, if boundaries are drawn too finely, the system pays integration and coordination costs for concepts that naturally change together.

### 3.1. Simple Operations Must Traverse Many Contexts

A routine use case requires calling multiple contexts sequentially just to complete a small business rule. For example, when adding an order line item, the system has to call one context to validate the product code, another to check the unit of measure, another to check display price, and another to check sales eligibility; none of these contexts has clear independent business responsibility.

Crossing boundaries carries costs: contract definition, error handling, timeouts, retries, observability, version compatibility, and data consistency. If many calls exist solely to assemble pieces of a single model, the boundaries may be too small.

### 3.2. Multiple Contexts Always Have to Change Together

If a small business change always requires updating multiple contexts, schemas, events, and contracts simultaneously, check whether they are collaborating on a single business capability.

For example, three separate contexts each own steps of a single rule about purchase eligibility. Every time the policy changes, all three must release in lockstep. If there is no ownership or lifecycle reason to separate them, they can be merged into one context with a more cohesive model.

### 3.3. Boundaries Are Drawn Along Technical Structures

Splitting `CustomerEntity`, `CustomerAddress`, `CustomerContact`, and `CustomerPreference` into separate contexts just because they are different tables or modules is typically a sign of drawing boundaries by data structure. If those parts serve one customer model within the same business scope and change together, splitting contexts brings no clear benefit.

Similarly, turning every CRUD endpoint or every entity into an independent service is not how bounded contexts are defined. Boundaries should stem from business capabilities, language, and rules.

### 3.4. Many Contexts Are Just Data-Forwarding Layers

A small context might have no rules, policies, or lifecycle of its own; it merely accepts a request, renames a few fields, and forwards the payload to another context. Unless this role is an intentional ACL, adapter, or integration component, examine whether it truly needs to exist as a bounded context.

Not every translation component is useless. Adapters and ACLs can protect internal models from external systems. The question to consider is whether the component represents an independent model and business responsibility or merely an unnecessary boundary.

### 3.5. Operational Costs Exceed the Benefits of Independence

Too many contexts deployed as tiny services can multiply release pipelines, configurations, dashboards, alerts, secrets, access controls, and incident runbooks. If contexts do not need independent deployment or scaling, splitting into many services adds overhead without improving the business model.

Bounded contexts can be kept as independent modules inside a modular monolith. Model independence does not require distributed deployment.

## 4. Signs Responsibilities Between Contexts Overlap

Overlapping responsibilities occur when multiple contexts claim authority to decide, modify, or own the same piece of business logic. This is an issue of model and policy ownership, distinct from two contexts storing copies of data for read needs.

### 4.1. Multiple Decision Sources for the Same Fact

For example, both Ordering and Payment can update an order's `paymentStatus` field. Ordering sets the status to `PAID` upon receiving a success response; Payment maintains it should only transition to `PAID` after settlement reconciliation. If both hold decision authority, values can conflict and it becomes unclear which side is the authoritative source.

Identify the context that owns the lifecycle and rules of that fact. Other contexts may hold projections or copies for querying, provided they know where data originates, how it updates, and do not arbitrarily act as decision-makers on the owner's behalf.

### 4.2. Two Contexts Enforce the Same Rule Differently

Suppose Ordering and Promotion both calculate discount eligibility independently. One side checks validity dates and customer segment; the other also checks max quantity and promotion stacking rules. The two places can produce different outcomes for the same order.

If the policy belongs to Promotion's responsibility, Ordering should consume the result through a defined contract rather than duplicating all rules. If the policy genuinely consists of two parts with separate owners, clearly divide which part each context decides and how results are combined.

### 4.3. The Same Action Is Executed in Multiple Places

For instance, the "cancel order" action may be handled across Ordering, Payment, and Fulfillment. Having all three participate does not mean responsibilities overlap. The problem appears if every context independently decides whether the whole order is cancelled, modifies other contexts' states directly, or triggers refunds and stock releases without clear coordination rules.

Distinguish:

- Which context receives and decides the order cancellation request?
- Which context decides whether the transaction can be voided or refunded?
- Which context decides whether reserved stock can be released?
- Which event notifies interested parties of the outcome?
- If one step fails, who orchestrates follow-up handling?

A workflow can span multiple contexts, yet each decision must have a clear owner.

### 4.4. Unclear Data Ownership

If multiple teams directly edit the same table or record without authority rules, schema changes and bug resolution become risky. Each context must know which data is its authoritative source, which data is only a copy, and which data is received from another context.

One physical database can house data for multiple contexts during early deployment phases. That can remain acceptable if logical ownership, write permissions, and contracts between contexts are clear. Conversely, separating databases does not automatically resolve overlap if both sides still decide the same rule.

## 5. Comparing the Three Situations

| Situation | Typical Signs | Diagnostic Question | Common Resolution |
|---|---|---|---|
| Context too large | Multiple languages, rules, lifecycles, and independent reasons to change inside one model | Do these parts truly need the same model and consistent updates together? | Split by business capability, model, and ownership |
| Context too small | Many calls and contracts for a single rule; contexts always change together | Does this boundary protect an independent model or responsibility? | Merge contexts sharing the same model and rate of change |
| Overlapping responsibilities | Multiple places write or decide the same fact; rules are duplicated | Who holds decision authority and who merely consumes results? | Designate an owner, define contracts, and translate data |

A context can be both too large and have overlapping responsibility zones. A system can also have small yet sensible contexts because they belong to independent business areas. Do not apply fixed size rules or count classes, endpoints, or tables to draw conclusions.

## 6. Process for Diagnosing Bounded Context Boundaries

When suspecting current boundaries are unsuitable, investigate using evidence from business domain, change history, and operations. The steps below can be run in a workshop or across a series of working sessions with teams.

### Step 1: List Business Capabilities and Workflows

Document what the business needs to accomplish, who participates, and what outcomes must be produced. For example in e-commerce: catalog management, pricing, ordering, payment collection, inventory management, shipping, and post-sales support.

Distinguish business capabilities from screens, database tables, or endpoints. One screen can serve multiple capabilities; one capability can be fulfilled across multiple screens.

### Step 2: Collect Each Team's Terms and Models

Ask each team about key concepts, states, events, rules, and exceptions they handle. Place the same term side by side to spot differences in meaning.

If teams have different understandings, record definitions per team before concluding whether to merge or split contexts. Do not force everyone into a shared glossary before models are clarified.

### Step 3: Identify Invariants and Consistency Boundaries

An invariant is a business condition that must always be protected within the scope of a consistent operation. Determine who is responsible for protecting that condition, which data must be updated together, and when eventual consistency is acceptable.

If multiple rules must be enforced together within one transaction or consistency boundary, that is a signal to examine model and aggregate design inside a context. However, aggregate and bounded context are two different kinds of boundaries; do not infer that each aggregate needs its own context.

### Step 4: Track Changes and Dependencies

Pick several recent business changes and trace the affected modules, teams, contracts, and data. Ask:

- Which parts usually change together?
- Which parts can change independently?
- Which changes had to be released in sync and why?
- Are there dependencies that exist solely because teams share a technical model?
- Is any logic duplicated across multiple places?

Change history often provides better evidence than architecture diagrams showing only intended design.

### Step 5: Identify Ownership and Authoritative Data Sources

For each key concept and rule, note which context is the owner, which consumes, and which only holds copies. Determine who has authority to change state, who emits events, and who is accountable when data becomes inconsistent.

If two teams both claim ownership over the same decision, resolve responsibility at the business level before choosing integration technology.

### Step 6: Compare Costs and Benefits of Splitting or Merging

Evaluate both internal and external boundary costs:

- Internal: model complexity, number of rules, coupling between parts, understandability, and testability.
- External: number of contracts, network calls, error handling, data synchronization, transaction coordination, release, and operations.

Splitting contexts pays off when it clarifies models, increases ownership independence, and reduces change impact. Merging pays off when parts genuinely serve one model, follow the same rules, and frequently coordinate as one unit.

### Step 7: Propose Boundaries and Validate with Scenarios

Draw a context map showing contexts, relationships, and information flows. Then test with key use cases, failure cases, and anticipated changes. If the new boundaries clarify ownership and reduce unnecessary dependencies while still expressing rules cleanly, they are a strong candidate.

```mermaid
flowchart TD
    A[Collect capabilities, terms, and rules] --> B[Analyze models and invariants]
    B --> C[Track changes and dependencies]
    C --> D[Identify data and decision ownership]
    D --> E{Is the model consistent?}
    E -->|Multiple models bundled together| F[Consider splitting context]
    E -->|Pieces always change together| G[Consider merging contexts]
    E -->|Multiple places make the same decision| H[Clarify ownership and contracts]
    F --> I[Validate with use cases and failures]
    G --> I
    H --> I
    I --> J[Update context map and migration plan]
```

## 7. Example: Adjusting Boundaries in an E-Commerce Platform

Suppose initially the system has a context named `Commerce` with catalog, pricing, inventory, ordering, and fulfillment features. A `Product` model is shared across all features. Over time, this class accumulates descriptions, prices, stock levels, bin locations, listing status, and packing data.

### 7.1. Identifying an Overly Large Context

Upon investigation, the team observes:

- Catalog changes descriptions, images, categories, and display content.
- Pricing changes price lists, discount rules, and validity periods.
- Inventory changes available quantities, reservations, and stock adjustments.
- Ordering manages purchase requests and order statuses.
- Fulfillment manages allocation, picking, packing, and shipping.

These capabilities have separate terms and lifecycles. The team proposes splitting into corresponding bounded contexts. This is a hypothesis to validate against real rules and responsibilities, not a conclusion drawn merely because there are five feature groups.

### 7.2. Separate Models per Context

Catalog can model a listed product with customer-facing information:

```java
package catalog;

record CatalogProductId(String value) {}

record CatalogProduct(
    CatalogProductId id,
    String displayName,
    String description,
    boolean published
) {}
```

Inventory can model storage units and quantities at a location:

```java
package inventory;

record Sku(String value) {}
record WarehouseId(String value) {}

record StockPosition(
    Sku sku,
    WarehouseId warehouse,
    int onHand,
    int reserved
) {
    int available() {
        return onHand - reserved;
    }
}
```

Both models can relate via an SKU code or a published product contract. Catalog does not need to know details of stock reserved at each warehouse to manage descriptive content. Inventory also does not need to carry full marketing descriptions to execute stock reservations.

Pricing can own pricing policies and validity periods; Ordering uses quote results via an agreed contract. Fulfillment can receive fulfillment requests based on SKU, quantity, and pick location. Contexts exchange needed information without sharing entire internal models.

### 7.3. Identifying Contexts That Are Too Small

In the next design iteration, the team splits `ProductDescription`, `ProductImage`, and `ProductCategory` into three separate services. Every product update must call all three services; content changes always have to be released together and lack independent rules or ownership. This may be a sign of over-splitting. Those concepts can be merged back into the Catalog model.

This does not mean Catalog must also manage inventory or pricing. Merging applies only to parts belonging to the same product content model; capabilities with separate rules and lifecycles can remain separate contexts.

### 7.4. Identifying Overlapping Responsibilities

Suppose both Ordering and Inventory allow updating reserved stock quantities. Ordering decrements quantity when a customer places an order; Inventory also decrements quantity upon receiving a warehouse notification. If both sides update the authoritative data source, quantities can be deducted twice or fail to be restored when an order is cancelled.

The team must establish Inventory as the owner of stock quantities and reservation/release decisions. Ordering sends reservation requests and receives outcomes through a contract. Ordering can store order processing status for its use cases, but does not independently decide inventory levels inside Inventory.

## 8. Adjusting Boundaries: Splitting, Merging, and Clarifying Ownership

After diagnosis, there are three main adjustment directions. None should be taken solely out of a desire to increase or decrease service counts.

### 8.1. Splitting an Overly Large Context

When one context contains multiple models with distinct meanings, it can be split by business capability, language, lifecycle, or ownership. Determine:

1. Which models and rules will belong to the new context?
2. Which data is authoritative and who holds write authority?
3. Will contexts communicate via events, APIs, or another mechanism?
4. How will legacy data be migrated or synchronized?
5. Which use cases require immediate consistency and which accept eventual consistency?

Splitting logical boundaries first lets the team evaluate the model without immediately distributing deployment. When independent release, scaling, or fault isolation needs arise, service extraction can be considered later.

### 8.2. Merging Contexts That Are Too Small

When multiple contexts serve one model, change together, and lack clear independent responsibilities, they can be merged. Merging reduces contract count and orchestration flows, while keeping internal modules or components where they help organize code cleanly.

Merging contexts does not mean dumping every class into one package. Sub-modules can be maintained inside a bounded context as long as terminology and rules stay consistent, ownership is clear, and competing models are avoided.

### 8.3. Clarifying Ownership When Responsibilities Overlap

Not every overlap requires splitting or merging contexts. Sometimes it suffices to designate one context as the decision owner while remaining contexts act as requesters or outcome consumers.

For example, Payment owns transaction status; Ordering owns order status. Payment can emit `PaymentCaptured`; Ordering consumes that event to update order status per its own rules. Having both contexts store payment-related information in two forms for querying can still be sensible, provided ownership and update mechanisms are clear.

### 8.4. Migrating Incrementally Instead of Big-Bang Changes

In a running system, changing boundaries can impact data, APIs, events, and integrating clients. Migration can proceed step by step:

- Define target contexts and new contracts.
- Build new models and adapters to read legacy data where needed.
- Shift write authority to one authoritative place.
- Synchronize or migrate data in a controlled manner.
- Move consumers one by one onto the new contract.
- Reconcile results and retire legacy write paths once no consumers depend on them.

During migration, avoid letting two contexts write to the same authoritative data source simultaneously. If temporary parallel running is required, establish clear sync rules, reconciliation, and a cutover end date.

## 9. Mistakes in Bounded Context Design

- **Choosing boundaries by class or table count:** technical structures do not fully reflect business models and responsibilities.
- **Equating bounded context with microservice:** adding distributed infrastructure before understanding boundaries increases operational cost.
- **Splitting mechanically by department:** one department can work across multiple contexts; one context can require multiple roles to collaborate.
- **Grouping everything around one central entity:** `Customer`, `Product`, or `Order` can carry different meanings across contexts.
- **Using a shared database as proof of a shared model:** contexts can still have separate models even while sharing a physical database.
- **Creating multiple authoritative sources:** multiple places deciding the same state or rule causes conflicts and reconciliation headaches.
- **Splitting solely so teams have separate ownership:** boundaries must serve models and business capabilities; organizational authority is one factor, not the only factor.
- **Merging just to reduce service count:** if models and lifecycles genuinely differ, merging can bloat the context.
- **Ignoring integration costs:** every distributed boundary brings contracts, network failures, retries, observability, and consistency handling.
- **Failing to revisit boundaries:** as products, organizations, or rules change, context maps and ownership may need adjustment.

## 10. Boundary Evaluation Checklist

When reviewing a bounded context, use these questions to gather evidence:

- [ ] Do terms and models inside the context have consistent meaning?
- [ ] Are multiple teams using the same word for different concepts or rules?
- [ ] Do internal capabilities have independent reasons to change and lifecycles?
- [ ] Does a small change frequently force multiple teams to edit and release together?
- [ ] Must use cases traverse too many contexts for a simple rule?
- [ ] Do contexts genuinely have distinct responsibilities and models?
- [ ] Do multiple places write or decide the same business fact?
- [ ] Are authoritative data sources and ownership clearly defined?
- [ ] Do integration contracts clearly express the meaning of data and events?
- [ ] Are operational and integration costs proportional to the boundary's benefits?
- [ ] Have boundaries been validated with normal use cases, exceptions, and anticipated changes?

Do not sum checklist scores to automatically decide whether to split or merge. Use the answers as evidence for discussions with domain experts and system-owning teams.

## 11. Self-Check Questions

1. What is a Bounded Context the boundary of? Why is it not synonymous with a microservice?
2. What signs indicate that a context contains multiple different business models?
3. Why can a `status` field be a sign of multiple lifecycles bundled together?
4. When do many cross-context calls indicate boundaries may be too small?
5. How do you distinguish multiple contexts participating in one workflow from overlapping decision authority?
6. Why can two contexts both store a copy of data without overlapping responsibilities?
7. How do you identify the authoritative data source for a concept?
8. How do Aggregate and Bounded Context differ in scope and purpose?
9. When splitting a large context, how should write authority, data, and integration contracts be handled?
10. When should small contexts be merged, and when should they remain independent?

## Conclusion

A Bounded Context works well when it protects a consistent model and language while clarifying business responsibilities. Overly large contexts usually contain multiple models, lifecycles, and independent reasons to change. Overly small contexts usually create many contracts and dependencies for parts that ought to change together. Overlapping responsibilities emerge when multiple places decide or write the same fact without clear ownership.

To adjust boundaries, start from business capabilities, terminology, invariants, change history, and data ownership. Then validate options to split, merge, or clarify responsibilities using real-world use cases. The goal is creating models that can be understood, evolved, and integrated intentionally; the count of contexts or services itself is not a measure of quality.

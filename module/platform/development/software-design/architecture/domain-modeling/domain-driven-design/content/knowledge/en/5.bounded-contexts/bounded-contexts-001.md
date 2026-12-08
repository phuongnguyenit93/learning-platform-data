# Bounded Context: The Validity Boundary of a Model

In Domain-Driven Design (DDD), a domain model only has meaning within a defined scope. The same word may describe different concepts across different activities; the same real-world object may be viewed through different attributes and rules depending on the purpose. If the entire organization is forced to share a single unified model, the model easily becomes complex, ambiguous, and difficult to change.

A **Bounded Context** is an explicit boundary within which a domain model and its ubiquitous language are valid. Inside that boundary, terms, rules, and relationships are understood consistently. When crossing the boundary, information must be exchanged through a clear contract and may need to be translated into the recipient's model.

Bounded Context is a central concept of strategic design in DDD. It helps development teams define model scope, business responsibilities, and how models collaborate with one another. It is also the foundation for organizing source code into modules or services with understandable boundaries.

## Learning Objectives

After this lesson, you will be able to:

- Explain Bounded Context and why a model needs a validity boundary.
- Distinguish Bounded Context from domain, subdomain, module, service, and database.
- Recognize signs indicating that concepts belong to different models.
- Describe the role of a Context Map and the types of relationships between Bounded Contexts.
- Choose an appropriate integration approach while protecting the language and rules of each model.
- Sketch Bounded Context boundaries for a specific business problem.

## 1. Why Does a Model Need a Boundary?

An organization may use the same word across many activities without it carrying the same meaning. For example, the word "product" in an online store may be used when presenting goods to customers, managing inventory quantities in a warehouse, issuing invoices, or analyzing revenue.

From a sales perspective, a product needs a display name, description, selling price, images, and sellable status. From an inventory perspective, what matters is SKU code, storage unit, location, quantity on hand, and reserved quantity. From an accounting perspective, the focus may be on accounting item code, tax rate, and posting account.

If a single shared `Product` class is created for all activities, that class may gradually accumulate selling price, stock quantity, shelf location, tax rate, marketing description, shipping status, and many rules that do not share the same responsibility. Teams have to align every change on the same structure even though each team has different goals. A minor change in how products are displayed may affect inventory code; a new warehousing rule may force the sales model to carry unnecessary information.

DDD proposes identifying scopes within which a model has unified meaning. Each scope can have its own representation for the concept it is responsible for.

### Bounded Context Is a Boundary of Meaning

A Bounded Context can be understood through three elements:

1. **Model:** the set of concepts, relationships, behaviors, states, and rules chosen to solve a group of problems.
2. **Ubiquitous Language:** the terms and definitions that domain experts and the development team use consistently within that scope.
3. **Boundary:** the scope defining where this model and language are valid, as well as where translation is needed when communicating with another model.

This boundary is semantic. It answers the question "Where is this model true and meaningful?". The boundary may be reflected by packages, modules, schemas, services, or team ownership, but a Bounded Context itself is not defined merely by a folder or a running process.

## 2. Example: The Same Product, Different Models

Suppose an online store has three Bounded Contexts: Catalog, Sales, and Inventory.

| Scope | Core Question | What the Product Model Focuses On |
| --- | --- | --- |
| Catalog | Which items can customers view and find? | Display name, description, images, categories, promotional content |
| Sales | Under what conditions and price can this item be sold? | Selling price, promotion policies, offering conditions, sales unit of measure |
| Inventory | How much stock exists and how much can be reserved or issued? | SKU, storage unit, location, quantity on hand, reserved quantity |

The three models may reference a shared product identifier or SKU, but they do not need to share a single domain object. Catalog can publish product information; Sales translates the necessary information into `SalesProduct`; Inventory manages `StockKeepingUnit` or `InventoryItem` according to inventory rules.

For example, changing a product's marketing description may impact only Catalog. Changing the stock reservation policy impacts Inventory. Changing the selling price impacts Sales. Separating models directs each change to the exact place responsible for it.

### A Concept Can Change Names or Representations

In Catalog, the object may be called `Product` because it represents an item presented to buyers. In Inventory, the key concept may be `StockKeepingUnit` (SKU) or `InventoryItem` because the system needs to manage stock units that can be received, reserved, and issued. Both objects may relate to the same commercial product, but they do not have to be identical.

Another example is "customer". In Sales, `Customer` may be the person or organization placing an order, with a delivery address and purchase history. In Billing, `Account` or `BillToParty` may be the party responsible for payment and invoicing details. An individual buyer may request an invoice issued to a company. Forcing both concepts into a single `Customer` makes the model easily confuse the ordering person with the billing legal entity.

Differences in naming are not an end in themselves. Use different names when meanings or rules differ; if two scopes truly use the same concept with the same definition, do not create artificial differences.

## 3. Distinguishing Bounded Context from Domain and Subdomain

These concepts are related but answer different questions.

| Concept | Answers the Question | E-Commerce Example |
| --- | --- | --- |
| **Domain** | Which business area is the organization operating in? | E-commerce |
| **Subdomain** | What problem areas or business capabilities make up that domain? | Sales, catalog, inventory, payment, shipping |
| **Bounded Context** | Which model and language are valid within which scope? | Sales Context, Inventory Context, Catalog Context |

A subdomain describes how the business problem is divided. A Bounded Context describes the boundary of the model used to solve part of the problem. One subdomain may be supported by one or more Bounded Contexts depending on complexity, system history, and how work is organized. Do not assume that one subdomain must map to exactly one Bounded Context, or that one Bounded Context must correspond to one microservice.

For example, the sales subdomain might need one Bounded Context for order processing and another Bounded Context for pricing policies if the two rule sets have sufficiently different languages, lifecycles, and responsibilities. Conversely, a small system can implement multiple sales capabilities within one Bounded Context if the model remains clear and the rules belong to the same scope.

### Bounded Context Is Not Synonymous with Microservice

Bounded Context is a decision about model and language scope. A microservice is a deployment choice, typically with independent process, deployment, and operations. A Bounded Context can be implemented as:

- A module in a monolithic application with clear modular structure.
- A component in a modular monolith with internal APIs and dedicated data ownership.
- One or more independently deployed services when operational and organizational needs align.

Splitting every Bounded Context into a microservice immediately can add network, monitoring, deployment, error handling, and data synchronization overhead. Conversely, merging multiple incompatible models into an unbounded module also increases coupling. Identify model boundaries first, then choose an appropriate deployment approach.

## 4. Recognizing Where to Place Boundaries

There is no automated formula for finding Bounded Contexts. Boundaries must be discovered through conversations with domain experts, observing workflows, and testing models. Useful signals include:

### Terms Change Meaning

If the same word is defined differently by two groups, that is a signal to inspect the boundary. For example, "order" in Sales may be a purchase request with prices and order lines; in Fulfillment, the work item may be a pick, pack, and ship instruction. Fulfillment does not necessarily need all commercial details of the order.

### Different Rules and Invariants

If two groups protect different rules, sharing one model can blur responsibility boundaries. Sales checks whether an order can be offered and confirmed under sales policies. Inventory checks quantities that can be reserved or issued under warehouse policies. A `SalesProduct` object should not decide physical warehouse quantities if that responsibility belongs to Inventory.

### Different Lifecycles and Data Ownership

Ask who has the authority to create, modify, and confirm a business fact. Catalog may own product name and description; Sales owns selling price; Inventory owns stock on hand and reserved quantity. Other systems may store copies for their own purposes, but it must be clear which source is authoritative for each fact.

### Changes Frequently Move Together or Independently

If two rule groups usually change together and must be checked within the same business transaction, they may belong to the same model. If one group usually changes independently and rarely needs to know internal details of the other, that is a sign a boundary can be separated. Change frequency is supporting evidence, not the sole criterion.

### Business Workflows and Decisions Have Different Owners

People or teams responsible for different policies can suggest boundaries. However, do not simply create one Bounded Context per department. One department may operate multiple models; one model may also require coordination across multiple teams.

### Questions for Discovering Boundaries

During workshops with domain experts, you can ask:

- What business decision or goal is this group solving?
- How are key terms in this workflow defined?
- Which concepts have their own lifecycles and rules?
- Who has the authority to change a business fact?
- When a rule changes, which parts of the model must change together?
- What information does this group need from other systems, and how much latency is acceptable?
- Are there cases where the same word is used with a different meaning in another group?

Answers should be tested with real examples, especially exceptions and edge cases or disputes. Good boundaries explain those cases without needing contradictory rules.

## 5. Context Map: Seeing Relationships Between Models

When multiple Bounded Contexts exist, their relationships must be described. A **Context Map** is a map showing the Bounded Contexts and the integration or dependency relationships between them. It helps teams know which model provides information, which model consumes information, how data crosses boundaries, and where language translation is needed.

A Context Map is not just a diagram of service boxes. A useful map should indicate:

- The name and responsibility of each Bounded Context.
- Upstream/downstream relationships between contexts where dependencies exist.
- The contract or language used when exchanging data.
- Where models need translation or protection via an Anti-Corruption Layer.
- Which dependencies require coordinated changes or can be decoupled.

For example, Catalog publishes product information through an agreed integration language. Sales and Inventory receive that information and translate it into their own models. When Sales confirms an order, it emits an `OrderConfirmed` event; Inventory receives the event and executes the stock reservation workflow according to warehouse rules.

```mermaid
flowchart LR
    C["Catalog Context<br/>Name, description, category"] -->|"ProductPublished<br/>Published Language"| S["Sales Context<br/>Selling price, orders"]
    C -->|"ProductPublished<br/>Published Language"| I["Inventory Context<br/>SKU, quantity, reservation"]
    S -->|"OrderConfirmed<br/>Domain Event"| I
    S -->|"SalesProductId / SKU"| I
```

In this example, Sales does not send its entire domain object to Inventory. It emits the necessary information according to the contract; Inventory interprets that information and applies its own inventory rules. If Catalog changes its internal structure while preserving the published contract, consuming contexts do not necessarily have to change with it.

A Context Map should be treated as a living document. When an integration relationship changes, the team needs to update the map along with the related contracts and responsibilities. An outdated diagram can cause teams to misunderstand dependency directions or believe two models still share a rule that has changed.

## 6. Common Relationship Patterns Between Bounded Contexts

DDD describes several patterns for understanding how contexts collaborate. This is a vocabulary for discussing relationships and design choices; it is not a checklist that must all be applied.

| Pattern | Meaning | When to Consider |
| --- | --- | --- |
| **Partnership** | Two teams depend closely on each other and coordinate changes and planning together | Two contexts need to synchronize to achieve a shared goal |
| **Shared Kernel** | A small part of a model or code is jointly owned by two contexts and changed by agreement | There is a genuinely stable subset of concepts that must be shared |
| **Customer-Supplier** | Upstream context provides capabilities or data; downstream consumes and can negotiate needs | Two teams have a clear provider-consumer relationship |
| **Conformist** | Downstream adopts upstream's model because it cannot or chooses not to influence it | The providing system holds stronger decision-making authority |
| **Anti-Corruption Layer (ACL)** | Downstream places a translation layer to protect its internal model from external language | External model is different or hard to control |
| **Open Host Service (OHS)** | Upstream provides a service interface designed so multiple contexts can integrate | Multiple consumers need a stable contract |
| **Published Language** | Parties exchange data using a published, agreed-upon format or language | Need a data contract independent of internal models |
| **Separate Ways** | Two contexts do not integrate because integration benefits are lower than dependency costs | Duplicate data or independent workflows are acceptable |

### Partnership

Partnership fits when two teams have bidirectional dependencies or must coordinate closely to change a workflow. They need regular communication, aligned planning, and synchronized handling of changes. If one team frequently changes contracts without notifying the other, a Partnership relationship will fail.

### Shared Kernel

A Shared Kernel is a small part of a model or codebase shared between two Bounded Contexts. Because both depend on it, changes must be reviewed and tested by both sides. Do not turn a Shared Kernel into a library holding every shared entity; it should only contain concepts that truly share the same meaning and must stay synchronized.

### Customer-Supplier and Conformist

In a Customer-Supplier relationship, upstream supplies data or capabilities, while downstream consumes them and has a voice regarding its needs. Both teams must agree on prioritization and contract change management.

If downstream cannot influence upstream, it may have to adopt upstream's model. This is Conformist. This approach is simple to coordinate, but it can let downstream's internal model be shaped by terms and structures ill-suited to its own business logic.

### Anti-Corruption Layer

An Anti-Corruption Layer is a translation layer between an external model and an internal model. It can translate field names, status codes, data structures, concepts, and business meanings. As a result, the internal domain model continues to use its own language.

For example, a legacy warehouse system sends statuses **P** and **R**. Sales should not put those codes into `OrderStatus` if they mean something different from order statuses. An adapter can translate them into meaningful outcomes in Sales or reject unsupported values.

### Open Host Service and Published Language

An Open Host Service is an interface designed by upstream so multiple consumers can integrate stably. Published Language is a published language or format for parties to exchange information, such as event schemas or versioned API contracts.

These two patterns often go together: the service publishes a clear contract, and downstream translates that contract into its own model. Integration contracts need intentional versioning and compatibility management.

### Separate Ways

Not every system needs integration. If synchronizing a piece of information brings little value while creating heavy coupling, two contexts can choose Separate Ways. Each side maintains the information needed for its own responsibilities. This decision must weigh the risk of data divergence and operational cost, but sometimes independence is the simpler choice.

## 7. Protecting Boundaries in Source Code and Architecture

Once Bounded Contexts are agreed upon, the boundaries must be reflected in software design. If contexts still directly access each other's internal classes, database tables, and rules, the boundaries exist only on diagrams.

### Organizing Modules Around Models

In a modular monolith, packages or modules can be organized by context:

```text
catalog/
  domain/
  application/
  infrastructure/
sales/
  domain/
  application/
  infrastructure/
inventory/
  domain/
  application/
  infrastructure/
```

Each context owns its model and behavior. External code should not directly access internal entities; it uses application APIs, event contracts, or published integration interfaces.

### Do Not Share Entities Just Because Data Looks Similar

For example, Sales might define:

```java
package sales.domain;

public final class SalesProduct {
    private final SalesProductId id;
    private final String displayName;
    private final Money salePrice;
    private final boolean availableForSale;

    // Behaviors and rules within the sales scope.
}
```

Inventory might define:

```java
package inventory.domain;

public final class InventoryItem {
    private final Sku sku;
    private final StorageUnit storageUnit;
    private int onHandQuantity;
    private int reservedQuantity;

    // Behaviors and rules within the inventory scope.
}
```

The two classes can be linked via SKU or an identifier agreed upon in the integration contract. `SalesProduct` does not need detailed stock quantities; `InventoryItem` does not need marketing descriptions or pricing policies. Each model keeps only the information needed to protect its rules.

### Exchange Through Contracts, Do Not Pass Internal Domain Objects

A context can emit events or expose APIs with the required data. For example, an integration contract might be:

```java
public record OrderConfirmed(
    String orderId,
    List<ConfirmedOrderLine> lines,
    Instant occurredAt
) {}

public record ConfirmedOrderLine(
    String sku,
    int quantity
) {}
```

Inventory receives the event, translates the data into an internal command, and checks reservation capability against warehouse rules. The contract above is neither `InventoryItem` nor the entire `Order` aggregate. It only conveys the event along with the data the recipient needs.

If processing between two contexts happens asynchronously, you must define how to handle duplicate events, transient errors, event ordering, and pending states. An `OrderConfirmed` event does not by itself guarantee that stock has been successfully reserved; the reservation result must be represented by a separate response or event. When a workflow spans multiple contexts, an orchestration process or Saga may be needed to manage progress and compensating actions. Do not assume a single database transaction spans all contexts.

### Each Context Protects Its Own Invariants

A Bounded Context should control the rules it is responsible for. Sales can protect order confirmation rules and accepted prices. Inventory protects rules for quantities that can be reserved and issued. Sales cannot directly modify warehouse quantities by updating the Inventory table; it must request or emit information through the agreed integration interface.

Data boundaries also need to be clear. A context may store a copy of external data for search or display, but must distinguish that copy from authoritative data. For example, Sales may store a snapshot of product name and unit price at order placement time; Inventory remains the authority for stock quantities.

## 8. Process for Designing Bounded Contexts

You can start from a concrete problem following these steps:

1. **Identify the domain and business goals.** Clarify what outcomes the organization is trying to achieve and who participates in the workflows.
2. **Decompose into subdomains.** Identify capability or problem groups such as sales, inventory, payment, and shipping.
3. **Explore each group's language.** Record terms, definitions, examples, states, events, and exceptions.
4. **Find points where meaning shifts.** Compare how groups use the same words, protect rules, and own data.
5. **Propose model boundaries.** Define the responsibilities, terms, and rules that reside inside each Bounded Context.
6. **Test models with real scenarios.** Check normal flows, exceptions, policy changes, and disputed cases.
7. **Draw a Context Map.** Describe upstream/downstream relationships, contracts, dependency directions, and where translation is needed.
8. **Choose implementation approach.** Decide modules, APIs, events, schemas, and data ownership suited to operational needs.
9. **Monitor and adjust.** When language or responsibilities change, revisit boundaries and update the Context Map.

For example, if Sales needs to check stock before confirming an order, workshops must clarify whether that check is an informational query or a reservation commitment. Querying quantity may only provide a snapshot at read time; reserving stock is a rule-governed action that affects allocatable quantity. Distinguishing these two needs leads to more accurate integration contracts.

## 9. Common Mistakes

- **Equating Bounded Context with microservice:** model boundaries can be implemented inside a single application; splitting services requires operational justification.
- **Equating Bounded Context with department:** one department may use multiple models, and one model may require multiple roles to collaborate.
- **Using a single enterprise-wide model:** this typically creates overly broad data classes and blurs semantic differences.
- **Creating too many contexts too early:** splitting by every noun or table increases integration and complexity without creating useful business boundaries.
- **Sharing entities across contexts:** sharing domain objects leaks one context's rules and lifecycle into another.
- **Failing to identify the authoritative data source:** contexts may store copies without clarity on who decides the truth.
- **Exposing internal structures directly over APIs:** changing one class or table can force all consumers to change.
- **Drawing a Context Map and letting it go stale:** a map that no longer reflects current contracts and dependencies causes misunderstandings.
- **Using an ACL for every integration:** translation layers carry cost; use them when you need to protect a model from genuine differences, not as empty layers just to add indirection.

## 10. Boundary Review Checklist

When reviewing a Bounded Context design, check:

- [ ] Are the context's business responsibilities and goals clearly articulated?
- [ ] Do key terms have consistent definitions within the scope?
- [ ] Do the rules and invariants belonging to the context have clear ownership?
- [ ] Which data is the authoritative source, and which data is only a copy?
- [ ] Do other models directly access internal entities or tables?
- [ ] Can integration contracts be understood and versioned independently?
- [ ] Does the Context Map describe dependency directions and relationship types?
- [ ] Have error scenarios, latency, duplicate events, and contract changes been considered?
- [ ] Does the implementation approach fit current scale and operational needs?

## Conclusion

A Bounded Context defines the boundary within which a domain model and ubiquitous language are valid. Boundaries help each group express concepts accurately, protect the rules under its responsibility, and evolve models without forcing the entire system to depend on a single shared structure.

Domain and subdomain help us understand the problem space; Bounded Context defines the scope of a model; Context Map describes how models collaborate. When boundaries are discovered from real language and rules, and then expressed through explicit integration contracts, DDD helps keep systems easier to understand and evolve.

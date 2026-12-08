# Splitting Bounded Contexts by Database Tables or Technical Layers

When reorganizing a sales system, a development team often looks at the database and sees groups of tables such as Customer, Order, Product, and Payment. One seemingly natural split is creating a Customer Context, Order Context, Product Context, and Payment Context, each managing a group of tables. Another approach is creating a Persistence Context containing all repositories and entities, an Application Context containing services, and a Presentation Context containing controllers. Both approaches are easy to start with because they follow existing technical structure.

The problem is that **a Bounded Context is defined by the boundary of a business model and a language with consistent meaning, not by database tables or technical layers**. Tables are how data is stored; Controllers, Services, and Repositories are how code is organized. They can support a Bounded Context, yet do not themselves decide where the context lies.

In Domain-Driven Design (DDD), strategic design finds business models and boundaries that can evolve relatively independently. Tactical design implements the model inside that boundary using Entities, Value Objects, Aggregates, Repositories, and Domain Events. Splitting contexts by individual tables or technical layers often cuts across business rules, scatters the ubiquitous language, and forces multiple groups to coordinate on small changes.

After this lesson, you will be able to:

- Explain why database tables and technical layers are not the primary criteria for defining a Bounded Context.
- Recognize signs of contexts split too finely by table or mixed models inside one large context.
- Distinguish Bounded Context from module, Aggregate, database schema, and deployment unit.
- Discover boundaries based on business capability, ubiquitous language, invariants, workflows, and ownership.
- Understand why the same concept can have different models across contexts.
- Use a Context Map to describe relationships between contexts.
- Organize packages/modules by business capability rather than solely by Controller, Service, and Repository.
- Incrementally transition a system organized by tables or technical layers toward clearer domain boundaries.

## 1. Bounded Context Protects a Model and a Language

A Bounded Context is a boundary within which a domain model and the language used to express that model have consistent meaning. Inside the boundary, terms should be understood in the same sense; rules and behaviors are designed around that shared understanding.

For example, the word Order can appear in many parts of an enterprise:

- Sales understands Order as a buying/selling commitment between customer and business, including finalized price, discounts, and acceptance status.
- Fulfillment understands Order as a request to pick, pack, and deliver goods, including shipping address, packages, and delivery progress.
- Finance understands Order as a basis for revenue reconciliation, receivables, taxes, and accounting documents.

Three groups may all talk about the same real-world order, yet each cares about a different aspect and applies different rules. Forcing all three to share one Order class with every field and every state typically causes the model to bloat, become interdependent, and grow hard to change.

Bounded Contexts allow each group to have a fitting Order model:

~~~text
                 Order in the business world
                              |
             +----------------+----------------+
             |                |                |
             v                v                v
       Sales Context    Fulfillment Context   Finance Context
       SalesOrder       DeliveryOrder         SalesTransaction
       - accepted price - shipment status    - receivable
       - discount       - package             - tax
       - buyer          - delivery address    - reconciliation
~~~

The models can link via identifiers and contracts. They do not need to share the same object graph.

## 2. A Bounded Context Is Not a Database Table

A table represents storage structure. It can hold a model's data, yet cannot fully express that model's language, behavior, policies, lifecycle, or consistency boundary.

A Bounded Context usually contains multiple concepts and multiple tables. For instance, Sales Context may manage:

- SalesOrder
- SalesOrderLine
- Promotion
- PriceSnapshot
- OrderAdjustment
- OrderStatusHistory

These concepts all participate in one business capability: accepting and managing sales orders. Being stored across multiple tables does not create multiple contexts.

Conversely, one table may store a projection, a read model, or data serving multiple technical purposes. Having columns related to multiple concepts in one table also does not prove those concepts belong to the same Bounded Context.

### Example of Splitting by Table

Suppose a system has these tables:

~~~text
customer
customer_address
orders
order_line
payment
shipment
product
inventory
~~~

If the team creates one context per table or table group:

~~~text
Customer Context
Order Context
Payment Context
Shipment Context
Product Context
Inventory Context
~~~

they may inadvertently create too many boundaries. A single Place Order use case must call across many tiny contexts to check customer, product, inventory, pricing, and payment. If those contexts lack genuine business autonomy, splitting finely only adds APIs, mappings, and coordination.

On the other hand, lumping all tables into one context merely because they sit in the same database can turn the model into a Big Ball of Mud: Sales, Inventory, Payment, and Fulfillment all edit one set of entities and depend on one tangled rule set.

### Tables Do Not Determine Ownership

Table names do not tell you which team owns an invariant. For example, the `orders` table may be read by Reporting to generate reports, used by Fulfillment to prepare deliveries, and used by Finance for reconciliation. That does not mean all three co-own Order.

Determine:

- Which context has authority to decide sales order status?
- Which context decides whether stock can be reserved?
- Which context decides whether payment was captured or refunded?
- Which context is responsible for creating shipments?
- Through what contract do other contexts receive information?

Ownership comes from business responsibility, not from SELECT privileges or table placement.

## 3. A Bounded Context Is Not a Technical Layer

Another mistake is splitting the system by technical layer:

~~~text
application/
  controllers/
  services/
  repositories/
  entities/
  dtos/
~~~

Or splitting into modules:

~~~text
presentation-module
application-module
domain-module
infrastructure-module
~~~

This structure may represent architectural layers inside one application, yet does not necessarily reflect Bounded Contexts. Every business change typically cuts across all layers. When layers are split into separate modules or teams, a simple use case can require multiple handoffs.

Example of changing a discount rule:

~~~text
Controller team
      |
      v
Application service team
      |
      v
Domain model team
      |
      v
Repository / database team
~~~

If each layer is owned by a different group, a business change must traverse multiple teams even though the entire change serves a single capability.

### Technical Layers Still Have a Role

DDD does not require eliminating Presentation, Application, Domain, and Infrastructure layers. They are useful for managing dependencies inside a Bounded Context:

~~~text
Sales Context
  api/
  application/
  domain/
  infrastructure/

Inventory Context
  api/
  application/
  domain/
  infrastructure/
~~~

Technical layers answer how code is organized; Bounded Context answers where a business model holds valid meaning. Both organizational dimensions can coexist.

## 4. Signs Contexts Are Being Split by Tables or Layers

Revisit boundaries if the system shows these signs:

- Every table or Aggregate is turned into a separate microservice even with no independent business need.
- A single use case must call across many services just to complete one simple domain decision.
- Services routinely access each other's databases directly.
- A field rename or schema change forces multiple contexts to deploy together.
- The same term is defined by one shared DTO even though teams interpret it differently.
- A context contains only CRUD for one table and owns no clear business rules.
- Teams are organized by Controller, Service, Repository, or Database rather than by capability.
- Domain logic is scattered across controllers, mappers, repository callbacks, and message consumers.
- There are many intermediate interfaces/services with no clear boundary or policy.
- One business change requires editing dozens of packages simply because code is sliced horizontally by layer.

A single sign alone is not enough to conclude a design is wrong. For example, a service managing just one table can make sense if it genuinely represents a small capability with its own lifecycle and ownership. Examine semantics and how things change, not just table or class counts.

## 5. Why Splitting by Tables Often Creates Coupling

### One Business Decision Gets Scattered

Suppose the Order acceptance rule needs to check:

- Is the customer eligible to buy?
- Is the product still allowed for sale?
- Are prices and promotions valid?
- Can inventory be reserved?
- Is the payment method accepted?

If each table is managed by an independent context without clear capability boundaries, Sales must call multiple APIs and combine data itself. The business decision gets pushed outside the contexts, where no single context owns the whole responsibility.

### Transactions Become Distributed Workflows

In a single database, multiple updates can commit in one transaction. When each table is split into separate services and databases, an operation that was previously atomic can become a sequence of requests, events, and compensations.

This is not inherently wrong. Yet if boundaries were drawn solely because tables differed, the system pays distributed-transaction costs without receiving commensurate ownership benefits.

### Contracts Expose Storage Structure

If an API directly returns a row or JPA entity, consumers can come to depend on column names, ORM relationships, and object graph structure. When the schema changes, the contract breaks with it.

Contracts should express business capabilities or events—such as ReserveStock, StockReserved, PaymentCaptured, OrderAccepted. Do not turn APIs into remote table-access layers.

## 6. Why Splitting by Technical Layers Often Creates Coupling

When an entire system is organized by layer, code for the same capability ends up scattered:

~~~text
controllers/
  OrderController
  StockController
  PaymentController

services/
  OrderService
  StockService
  PaymentService

repositories/
  OrderRepository
  StockRepository
  PaymentRepository

entities/
  OrderEntity
  StockEntity
  PaymentEntity
~~~

Readers must jump across many directories to understand a single behavior. If packages are split into independent technical modules, the Sales module cannot fully own its use case and must call across shared Application, Domain, and Persistence layers.

A change to Order can inadvertently impact other modules because they share entities, mappers, or repository base classes.

### Packaging by Feature Does Not Automatically Create a Bounded Context

Organizing packages by feature brings related code closer together:

~~~text
sales/
  controller/
  service/
  repository/
  model/

inventory/
  controller/
  service/
  repository/
  model/
~~~

Yet this is only a sign of capability-based modules. To become a clear Bounded Context, each module also needs a consistent model and language, ownership, contracts, and interaction rules with other contexts.

## 7. Criteria for Finding Appropriate Bounded Contexts

There is no single algorithm for discovering Bounded Contexts. Combine multiple business and technical signals.

### Business Capability

Ask what capabilities the enterprise performs to create value. For example:

- Sales management.
- Inventory management.
- Payment processing.
- Fulfillment and delivery.
- Customer relationship management.
- Accounting and reconciliation.

A capability describes what the business must do, not screens or tables to store. One capability may use multiple tables and multiple Aggregates.

### Ubiquitous Language

Interview domain experts and observe their work to find terms, definitions, and usage. If the same word means different things across groups, that is a signal to examine model boundaries.

For example, Available Stock:

- Inventory may define it as the reservable quantity after subtracting existing reservations.
- Sales may only care about an estimated figure to display to shoppers.
- Warehouse Operations may care about physical counted stock, damaged goods, and goods in transit.

Do not force all groups to share one `availableQuantity` attribute if the calculation and update timing differ.

### Invariants and Consistency Boundaries

Identify which rules must be protected together. For example:

- A reservation must not exceed available quantity.
- A payment capture must not exceed the authorized amount.
- An Order can only be confirmed once required conditions are satisfied.

Invariants reveal which objects must collaborate tightly. They help define Aggregates and may hint at context boundaries. However, a Bounded Context usually contains multiple Aggregates; do not equate an Aggregate boundary with a Bounded Context boundary.

### Lifecycle and Ownership

Ask who creates, modifies, confirms, cancels, and archives the data. Two similarly named concepts with different lifecycles may belong to two models. One group having clear decision authority and accountability is typically a sign of ownership.

### Change Patterns

Observe which parts change together and which have separate cadences:

- Sales changes promotions and pricing policies.
- Inventory changes reservation strategies.
- Fulfillment changes packing and delivery workflows.
- Finance changes tax recognition and reconciliation rules.

If two groups frequently change together due to the same rule, they may belong to the same capability or need clearer contracts. If they change independently, that is a signal models can be separated.

## 8. Distinguishing Subdomain, Bounded Context, Aggregate, and Module

These concepts are related yet not interchangeable.

| Concept | Role | Example |
|---|---|---|
| Subdomain | Part of the business problem space | Sales, Inventory, Billing |
| Bounded Context | Boundary within which a domain model and language hold valid meaning | Sales Context, Inventory Context |
| Aggregate | Consistency boundary of a cluster of domain objects | Order Aggregate |
| Module | Code organization and dependency boundary | `sales` module in Java |
| Database schema | Storage namespace/structure | `sales_schema` |
| Deployment unit | Independent build and runtime unit | `sales-service` |

One subdomain may be realized via one or more Bounded Contexts depending on complexity and system history. One Bounded Context can be organized into multiple internal code modules. One module can contain multiple Aggregates. One database schema can hold multiple tables of the same context.

Do not apply a rigid one-to-one mapping:

~~~text
1 table = 1 Aggregate = 1 Bounded Context = 1 microservice
~~~

This is not a DDD rule. Different boundaries are determined by different questions.

## 9. Example: Order in Sales and Fulfillment

Suppose an e-commerce platform has a flow from ordering to delivery.

### Sales Context

Sales is responsible for selling decisions:

- Customer and sales terms.
- Order lines, finalized prices, and discounts.
- Accepting or rejecting an Order.
- Cancelling orders under sales policy.
- Recording the `OrderAccepted` event.

A simplified model:

~~~java
public class SalesOrder {
    private SalesOrderId id;
    private BuyerId buyerId;
    private List<SalesOrderLine> lines;
    private Money acceptedTotal;
    private SalesOrderStatus status;

    public void accept() {
        ensureDraft();
        ensureHasLines();
        status = SalesOrderStatus.ACCEPTED;
    }
}
~~~

### Fulfillment Context

Fulfillment is responsible for executing delivery:

- Receiving delivery requests.
- Allocating goods into shipments.
- Picking, packing, and dispatching.
- Tracking delivery.
- Handling failed deliveries or returns.

Separate model:

~~~java
public class DeliveryOrder {
    private DeliveryOrderId id;
    private SalesOrderReference salesOrderReference;
    private DeliveryAddress destination;
    private List<PackageLine> packageLines;
    private DeliveryStatus status;

    public void dispatch() {
        ensurePacked();
        status = DeliveryStatus.DISPATCHED;
    }
}
~~~

`SalesOrder` and `DeliveryOrder` relate to the same commercial transaction yet hold different responsibilities. Fulfillment does not need to import the `SalesOrder` Aggregate to change shipment status. It receives a contract like `SalesOrderAccepted` with the needed data.

### Integration Event

~~~json
{
  "eventType": "SalesOrderAccepted",
  "eventId": "evt-1001",
  "orderReference": "SO-2026-1001",
  "acceptedAt": "2026-11-18T09:00:00Z",
  "delivery": {
    "recipient": "Nguyen Van A",
    "address": "12 Example Street"
  },
  "lines": [
    {
      "sku": "SKU-01",
      "quantity": 2
    }
  ]
}
~~~

This is an illustrative contract example. In practice, define which personal data is permitted in transit, schema versioning, idempotency, and retention. Fulfillment translates the event into its internal model rather than treating the payload as a `SalesOrder` entity.

## 10. One Concept Can Have Multiple Models

DDD accepts that the same real-world thing can be modeled differently in each Bounded Context. What matters is that mappings between models are clear.

Example Customer:

| Context | What Does Customer Mean? | Important Data |
|---|---|---|
| Sales | Buyer and commercial terms | Buyer identity, tier, credit terms |
| Support | Person needing assistance | Contact preference, support history |
| Finance | Payment or receivable party | Tax identity, invoice address, balance |
| Marketing | Campaign recipient | Consent, segment, campaign preference |

Do not create one shared Customer entity holding every field and policy. Sharing one common model forces contexts to agree on semantics and changes despite differing needs.

### Using Identifiers and Contracts to Link

Contexts can reference via a stable identifier such as `CustomerId`. When data is needed, they use API or event contracts. Each context translates received data into its own domain types.

Not every field needs immediate synchronization. For example, Support may retain a snapshot of display name; Finance needs the exact billing address at the moment an invoice is issued. Data semantics and timing must be documented clearly.

## 11. Context Map Describes Relationships Between Contexts

After identifying contexts, describe how they interact. A Context Map clarifies upstream/downstream roles, influence over contracts, and how models are translated.

Example:

~~~text
Sales Context
    |
    | SalesOrderAccepted
    v
Fulfillment Context

Payment Context
    |
    | PaymentCaptured / PaymentFailed
    v
Sales Context

Inventory Context
    |
    | StockReserved / StockUnavailable
    v
Sales Context
~~~

This diagram describes integration relationships. It does not mean contexts must be microservices or that every event needs its own broker.

### Common Relationship Types

| Relationship | Meaning | When to Consider |
|---|---|---|
| Partnership | Two teams collaborate closely and co-evolve model/contract | Needs synchronized decisions and change schedules |
| Customer-Supplier | Upstream supplies capability/contract to downstream | Downstream clearly states needs, upstream weighs priorities |
| Conformist | Downstream adopts upstream model | Translation cost is high or upstream is a mandatory standard |
| Anti-Corruption Layer | Downstream translates external contract to internal model | Need to protect domain from unsuitable semantics |
| Open Host Service | Upstream publishes a shared stable API/service contract | Multiple consumers need stable integration |
| Published Language | Shared contract or schema for exchange | Need a managed exchange language |
| Shared Kernel | Portion of model co-owned by two contexts | Only when scope is small and change governance exists |

You do not need every pattern for every pair of contexts. Choose relationships based on ownership, dependency strength, and ability to change.

## 12. Anti-Corruption Layer Protects the Internal Model

If a context must integrate with a legacy system or an upstream with an incompatible model, an Anti-Corruption Layer (ACL) translates the contract before data enters the domain model.

For example, a legacy ERP system sends:

~~~json
{
  "CUST_NO": "000123",
  "ORD_STAT": "C",
  "NET_AMT": 1250000
}
~~~

Sales Context can receive this through an adapter and translate it into:

~~~java
public record ImportedOrder(
    BuyerId buyerId,
    SalesOrderStatus status,
    Money acceptedTotal
) {}
~~~

The ACL is responsible for mapping legacy status codes, currency units, and semantics. The domain model should not carry external systems' column names or quirky rules.

An ACL is not merely a technical mapper. It protects the context's language and rules from influence by another model.

## 13. Organizing Code by Bounded Context While Keeping Internal Layers

A modular monolith can be organized as:

~~~text
application/
  sales/
    api/
    application/
    domain/
    infrastructure/
  inventory/
    api/
    application/
    domain/
    infrastructure/
  fulfillment/
    api/
    application/
    domain/
    infrastructure/
~~~

Or by Gradle module:

~~~text
modules/
  sales/
  inventory/
  fulfillment/
  shared-contracts/
~~~

Each module can have its own Controllers, Application Services, Domain Models, and Repositories. The public API exposes only the capabilities other modules need.

### Example Dependency Rules

~~~text
Sales
  -> Sales public API
  -> Sales application
  -> Sales domain
  -> Sales infrastructure adapters

Fulfillment
  -> Fulfillment public API
  -> Fulfillment application
  -> Fulfillment domain
  -> Fulfillment infrastructure adapters

Cross-context:
  Sales -> Fulfillment contract
~~~

Avoid:

~~~text
Sales -> Fulfillment internal JPA entity
Sales -> Fulfillment repository implementation
Fulfillment -> Sales private domain object
~~~

If two modules must share a contract, place the contract at a clearly owned boundary or create a small published language. Do not move entire domain entities into a shared module.

## 14. Database Schemas Should Follow Ownership, Not Mechanical Context Splits

Once Bounded Contexts are identified, database schemas can reflect ownership:

~~~text
Database cluster
  sales_schema
    sales_order
    sales_order_line
    promotion

  inventory_schema
    stock_item
    reservation

  fulfillment_schema
    delivery_order
    shipment
    package
~~~

This is one deployment option, not a mandatory rule. Contexts can use separate physical databases or share a cluster. What matters is that only the owner is permitted to change its data and invariants.

### One Bounded Context Can Have Multiple Schemas/Tables

Sales Context may require multiple tables, views, event stores, or read models. They still belong to one context if they serve the same model and ownership.

### One Database Can Host Multiple Contexts

In a modular monolith, sharing one database instance can lower operational cost. Separate schemas, database users, or access permissions can prevent other modules from writing directly to internal data.

### Projections Do Not Create a New Bounded Context

A reporting table or read model built from Sales events may belong to Reporting/Data Platform. It does not necessarily become the owner of `SalesOrder`. Distinguish source data, derived data, and business decision authority.

## 15. Do Not Split a Context Just Because One Table Scales Up

A table may become a performance bottleneck. That is a signal to evaluate partitioning, indexing, caching, read replicas, archiving, or changing data access. It does not automatically prove a new Bounded Context is needed.

For example, the `order_line` table has heavy read load from reporting:

- If reporting queries do not need a transaction with Sales, create a projection/read model.
- If write contention is high, inspect Aggregates, transactions, and indexes.
- If historical data is too large, archive according to policy.
- Only if workloads clearly diverge and have separate ownership should you consider an independent capability or service.

Splitting a table into a service can introduce API and consistency problems when the root cause was merely an unoptimized query.

## 16. Do Not Lump Everything Into One Context Just Because It Shares a Database

The opposite direction is equally dangerous. One shared database may hold Sales, Inventory, Payment, and HR data. That does not make them one domain model.

An oversized context often exhibits:

- One model containing many unrelated states.
- One enum used with multiple meanings.
- Multiple teams editing the same Aggregate or entity.
- Business rules living across many services and triggers.
- Every change carrying a broad blast radius.
- Inability to identify the owner of data or decisions.

Split contexts when language, policies, lifecycles, or ownership genuinely differ. Do not split merely because packages or tables have different names.

## 17. Process for Discovering Bounded Contexts

A practical process can begin with a workshop involving domain experts and the development team.

**Step 1: Identify business capabilities.** List what the enterprise must do to create value rather than starting with a list of tables.

**Step 2: Capture language.** Record terms, definitions, examples, and cases where experts understand terms differently.

**Step 3: Trace workflows.** Follow a use case end-to-end: who initiates, who decides, who changes state, and what outcomes are published.

**Step 4: Find invariants.** Identify which rules must be protected together and where decision authority resides.

**Step 5: Identify ownership and lifecycles.** Who creates, edits, cancels, archives, and bears responsibility when data is wrong?

**Step 6: Compare change patterns.** Which parts typically change together? Which parts have independent cadences?

**Step 7: Propose model boundaries.** Sketch contexts, key models, contracts, and relationship hypotheses.

**Step 8: Test with concrete examples.** Walk tough use cases across proposed boundaries. If too many internal queries or shared invariants are needed, revise the boundaries.

**Step 9: Draw the Context Map.** Record upstream/downstream, ACLs, published language, and ownership.

**Step 10: Validate in code.** Establish module boundaries and architecture tests before deciding to split deployments.

## 18. Example: Moving from Table-Based Structure to Bounded Contexts

Suppose an application initially has these packages and tables:

~~~text
CustomerController
CustomerService
CustomerRepository
OrderController
OrderService
OrderRepository
PaymentController
PaymentService
PaymentRepository

customer
orders
payment
shipment
stock
~~~

The team wants to split into one service per repository. Before doing so, trace capabilities:

| Capability | Business Decisions | Potentially Owned Models |
|---|---|---|
| Sell Products | Accept Orders, pricing, and discounts | SalesOrder, Promotion |
| Manage Stock | Reserve and release inventory | StockItem, Reservation |
| Collect Payment | Authorize, capture, refund | PaymentAttempt, Payment |
| Deliver Goods | Pack and deliver | Shipment, DeliveryOrder |
| Support Customer | Intake and resolve support requests | SupportCase, CustomerContact |

Then organize modules:

~~~text
sales/
  domain/
  application/
  api/
  infrastructure/

inventory/
  domain/
  application/
  api/
  infrastructure/

payment/
  domain/
  application/
  api/
  infrastructure/

fulfillment/
  domain/
  application/
  api/
  infrastructure/
~~~

Modules can still run in the same JVM. When needed, Sales calls Inventory through an internal interface or event dispatcher. Moving to HTTP/broker only happens after contracts and reasons for independent deployment are confirmed.

### Testing a Change

Suppose the reservation policy changes: the system must hold stock for 10 minutes instead of 15 minutes.

- If Inventory owns `Reservation` and the timeout policy, the change lives inside Inventory.
- Sales only needs to receive `ReservationAccepted`/`ReservationExpired` if the contract is defined.
- Fulfillment does not need to know how Inventory calculates expiration.
- Reporting can update its projection if hold durations need analysis.

If this change forces edits across every shared repository or entity, current boundaries likely reflect schema rather than business ownership.

## 19. Testing Boundaries with Use Cases and Changes

A boundary that only looks good on a diagram is not necessarily useful. Test it against real changes:

### Cross-Context Use Cases

Ask:

- Which context makes the decision?
- Which context only supplies information?
- Is the outcome published via API or event?
- Must another context's internal tables be read?
- If one context is temporarily unavailable, how does the workflow transition?

### Independent Changes

Simulate:

- Sales changes discount policy.
- Inventory changes how available quantity is calculated.
- Payment switches providers.
- Fulfillment adds a delivery status.

If changing one context repeatedly forces edits to another context's model, revisit the contract or boundary.

### Invariants

Check whether rules are split across multiple contexts without an owner. For instance, if both Sales and Inventory write stock quantities, neither context truly protects the invariant.

## 20. When Do You Need a Shared Kernel vs. an ACL?

You do not always need completely separate models. Some concepts can be shared if semantics are stable and both teams agree to co-own that part.

### Shared Kernel

A Shared Kernel is a small portion of a model agreed upon by contexts. It requires:

- Narrow scope.
- Shared owner and change process.
- Compatibility tests.
- Versioning and upgrade schedules.
- Agreement on semantics.

Do not use a Shared Kernel as a library holding every entity, DTO, and enum.

### Anti-Corruption Layer

Use an ACL when an upstream/legacy model has unsuitable semantics. An ACL converts data and behavior into the internal model, keeping the domain free from external concepts.

If two contexts share a standard identifier and a very stable contract, that contract can be shared without sharing entire domain objects.

## 21. Common Mistakes

**One table is one Bounded Context.** Tables are only storage structures; a context typically owns multiple tables and behaviors.

**One Aggregate is one Bounded Context.** An Aggregate protects invariants within a smaller consistency boundary; a context usually contains multiple Aggregates.

**One technical layer is one Bounded Context.** Controller, Service, and Repository are code organization, not business models.

**One context must be one microservice.** Contexts can run inside a modular monolith. Deployment is a separate decision.

**Using one shared Entity across all contexts.** Identical names do not mean identical semantics or lifecycles.

**Using a shared database as a contract.** Consumers become tied to the owner's schema and internal rules.

**Splitting too finely to achieve loose coupling.** Too many tiny contexts/services increase mapping, network calls, and coordination.

**Lumping everything together due to a shared database.** One shared schema does not prove models share a language or invariants.

**Organizing teams by technical layer.** A single capability change must cross multiple groups, slowing feedback.

**Placing domain rules in controllers or repositories.** Business behavior lacks a clear owner and is easily bypassed from other call paths.

**Creating an oversized Shared Kernel.** Every context becomes locked to the same change cadence.

**Failing to create a Context Map.** Boundaries are drawn yet upstream/downstream relationships and contract responsibilities remain unclear.

## 22. Bounded Context Evaluation Checklist

- [ ] Boundaries are justified by business capability or business model.
- [ ] Terms inside the context have consistent definitions.
- [ ] A domain expert/team is accountable for the model.
- [ ] Key invariants have clear owners.
- [ ] Data and behavior lifecycles are defined.
- [ ] Contexts are not created merely for one table or one package.
- [ ] Aggregate boundaries are distinguished from context boundaries.
- [ ] Contexts do not share domain entities solely because names match.
- [ ] Communication occurs through API/event contracts with clear semantics.
- [ ] Data owners control write authority and schemas.
- [ ] Context Map shows upstream/downstream relationships.
- [ ] ACL or Shared Kernel is used only with clear rationale and scope.
- [ ] Cross-context use cases have a failure/consistency strategy.
- [ ] One context can change without modifying another context's internal implementation.
- [ ] Deployment boundaries are decided separately based on operational needs.

## 23. Self-Check Exercise

An e-commerce system has these tables:

~~~text
customer
customer_address
orders
order_line
payment
stock
shipment
support_ticket
~~~

The development team proposes creating eight Bounded Contexts corresponding to the eight tables. Another group proposes three technical modules: API, Business Logic, and Database.

Answer:

1. Why are the two splits above insufficient grounds for defining Bounded Contexts?
2. Which business capabilities might exist in the system?
3. Must Order in Sales and Fulfillment use the same Entity?
4. Which context should own Reservation and the available-quantity invariant?
5. What information does Payment need to publish to Sales?
6. What Customer data does Support need, and does it need to use Sales's Customer Aggregate?
7. How can Reporting read data without depending on internal schemas?
8. When might a small Shared Kernel be appropriate?
9. Where should an ACL be used if a legacy system sends cryptic status codes?
10. What tests prove the proposed boundaries are sound?

Hints:

| Question | Answer Direction |
|---|---|
| Splitting by table | Does not reflect language, invariants, capability, or ownership |
| Splitting by layer | Only reflects technical organization; fails to encapsulate a cohesive business model |
| Capabilities | Sales, Inventory, Payment, Fulfillment, Customer Support, Reporting |
| Order model | Sales and Fulfillment can have separate models linked via contracts |
| Reservation | Inventory owns Stock and Reservation |
| Payment | Publishes `PaymentAuthorized`, `PaymentCaptured`, or `PaymentFailed` with needed references |
| Support | Uses `CustomerId` and snapshots/API contracts; shares a model only if semantics truly align |
| Reporting | Projections or data pipelines with contracts and ownership |
| Shared Kernel | Only for small, stable, mutually agreed identifier/value contracts |
| ACL | Translates legacy status codes/fields into internal domain terms |
| Verification | Test cross-context use cases, independent changes, invariants, and failure scenarios |

## Conclusion

A Bounded Context is formed around a business model and a language with consistent meaning. Database tables and technical layers can organize data or code inside a context, yet are not sufficient criteria for defining boundaries. Splitting by table easily scatters a single business decision across many places; splitting by technical layer scatters a single capability across many packages and teams.

Start from business capability, ubiquitous language, invariants, lifecycles, ownership, and change patterns. Then describe relationships using a Context Map, protect models with contracts/ACLs where needed, and organize code by context with technical layers inside. A good Bounded Context is not measured by table count or service count; it is judged by whether the model has clear meaning, clear ownership, and can evolve without triggering unnecessary changes elsewhere.

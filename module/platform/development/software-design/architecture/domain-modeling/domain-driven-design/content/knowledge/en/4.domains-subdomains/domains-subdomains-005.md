# Distinguishing Subdomains in the Problem Space from Model Boundaries in the Solution Space

When starting a Domain-Driven Design (DDD) project, the development team often hears two recommendations: divide the business into **subdomains** and divide the system into **bounded contexts**. These two activities are closely related, yet they answer different questions. Subdomains help clarify which groups of business problems the organization is solving. Bounded contexts define the scope within which a domain model and a ubiquitous language can be used consistently in the solution.

If the two concepts are treated as identical, the project team can easily mistake department structure for system boundaries, split every subdomain into a microservice by rote formula, or force every team to share one data model. The result is usually mixed concepts, misplaced rules, and increasingly confusing integrations.

In `DOMAIN_DRIVEN_DESIGN`, strategic design uses subdomains, bounded contexts, and context maps to capture the big picture of the business as well as model boundaries. Tactical design then dives into entities, value objects, aggregates, repositories, and domain events inside a specific context. This article clarifies the boundary between the problem space and the solution space, how to discover each boundary type, how they map to each other, and how to validate whether a decomposition model makes sense.

## 1. Two Questions in Two Different Spaces

### 1.1. The Problem Space: What Must the Organization Understand and Solve?

A **domain** is the sphere of activity in which an organization operates and that it must understand deeply to create value. For instance, for an omnichannel retail enterprise, the domain might include sales, product catalog management, pricing, inventory, delivery, payment, and after-sales care.

A large domain usually contains multiple problem groups with distinct knowledge, goals, and rules. A **subdomain** is a part identified when decomposing the domain into meaningful problem areas. Each subdomain represents a capability or body of business knowledge the organization must understand and handle.

When looking for subdomains, ask:

- Which business capabilities must the organization execute to achieve its goals?
- Which problem groups have distinct rules, terminology, data, and expertise?
- Which capabilities create competitive differentiation? Which support operations? Which can use commodity solutions?
- Even without software, would domain experts still describe this group of work as a distinct part of business operations?

Subdomains exist in how the organization operates and creates value, whether or not software already exists. They help the project team understand **what needs to be solved**.

### 1.2. The Solution Space: Which Models Need Explicit Boundaries?

A **bounded context** is a boundary within which a domain model and ubiquitous language have consistent meaning. Inside that boundary, a term, rule, and data representation are understood in the same way. Across the boundary, the same word may carry a different meaning, data may have a different structure, and rules may be owned by another team.

A bounded context is a solution design and team-collaboration concept. It tells us **which model is valid in which scope**, who is responsible for that model, and what contracts other parts use to communicate with it.

For example, the word "product" can appear in many places:

- In the catalog context, a product has a display name, description, images, brand, and variants.
- In the inventory context, what is tracked may be an SKU at a warehouse, available quantity, and reserved quantity.
- In the sales context, an order line needs quantity, price locked at order time, and applied promotional terms.

These three representations are not three broken copies of one global `Product` object. They reflect three different needs and rule sets. Bounded contexts allow each model to preserve its own meaning while defining how information flows among them.

### 1.3. Direct Comparison

| Perspective | Subdomain | Bounded context |
|---|---|---|
| Belongs to | Problem space | Solution space |
| Primary question | Which groups of business problems must the organization solve? | Which domain model and language are valid within which boundary? |
| Focus | Capabilities, goals, policies, and business knowledge | Consistency of model, language, responsibilities, and integration |
| How to discover | Exploring strategy, workflows, decisions, experts, and business capabilities | Analyzing terms, rules, lifecycles, models, and collaboration needs |
| Output | Map of the domain and its subdomains | Model boundaries along with relationships between contexts |
| Example | Pricing, inventory, after-sales | Pricing Context, Inventory Context, Warranty Context |
| Changes when | Strategy or how the organization creates value changes | Models, responsibilities, language, or deployment approaches change |

One subdomain may be supported by one or more bounded contexts. One bounded context may also contain models serving multiple closely related business areas if they truly share a consistent language and rules. Relationships must be discovered from reality, not predetermined by a rigid mapping rule.

## 2. Decomposing the Domain into Subdomains

### 2.1. Start from Business Goals and Capabilities

Do not start with a list of screens, database tables, engineering teams, or department names. Start from how the organization creates value and the capabilities required to deliver it.

For a retail enterprise, you might ask:

- How do customers discover and understand products?
- How does the enterprise determine prices and promotional campaigns?
- How does the enterprise know how much stock it can commit to sell?
- How are orders received, confirmed, and fulfilled?
- How does the enterprise collect funds and reconcile?
- How are warranties, repairs, and after-sales requests handled?

Each question can open up an area of knowledge. Continue uncovering the rules, decisions, and data that give that area distinct meaning. For example, inventory is not just a quantity table. It may include receiving, warehouse transfers, cycle counting, reservations, damaged goods, available-to-promise stock, and rules for allocating stock to orders.

### 2.2. Signs of a Subdomain

A group of problems may be a subdomain when it exhibits one or more of the following signs:

- Has a distinct business goal and describable outputs.
- Has specialized decisions, policies, or calculations.
- Requires domain expertise that people in other areas cannot automatically substitute.
- Has recurring terminology and classifications.
- Has a relatively clear work lifecycle or set of business events.
- Can be evaluated with distinct metrics or criteria.

No single sign is sufficient to conclude. For example, one department may execute multiple business capabilities; conversely, one capability may involve multiple departments. Subdomain boundaries should reflect the structure of business problems and knowledge, not merely the org chart.

### 2.3. Classifying Core, Supporting, and Generic Subdomains

DDD typically classifies subdomains by strategic role to help the organization decide where to invest capabilities and knowledge.

| Type | Meaning | Identifying Signs | Commonly Suitable Approach |
|---|---|---|---|
| **Core subdomain** | Capability creating competitive advantage or substantial differentiation for the enterprise | Complex rules tied to unique strategy, hard to replace with standard practices | Invest experts, deep discovery, and build a model aligned with strategy |
| **Supporting subdomain** | Capability necessary for operations but not a primary source of differentiation | Has organization-specific rules without creating standout competitive edge | Build fit-for-purpose to meet needs; avoid over-engineering |
| **Generic subdomain** | Capability with relatively common solutions on the market | Standard products, services, or solutions meet the need well | Consider buying, subscribing, or reusing off-the-shelf solutions |

This classification depends on each organization's strategy and context. The same capability can be core at one enterprise yet supporting or generic at another. For example, pricing can be a core capability for a retailer optimizing prices in real time, whereas another enterprise uses fixed price lists and treats pricing as a supporting capability.

Do not use the core label to claim one team is organizationally more important, nor use the generic label to dismiss integration, security, and operational requirements. Classification guides investment and modeling strategy, not people's worth or the priority of every task.

### 2.4. A Subdomain Map Is a Problem Map, Not a Deployment Diagram

A subdomain map can record subdomain names, goals, key policies, experts, degree of differentiation, and open questions. It does not yet need to specify whether each part will be a service, a database, or a deployment unit.

Preliminary example:

| Subdomain | Business Goal | Typical Decisions | Assumed Classification |
|---|---|---|---|
| Product Catalog | Help customers understand and choose the right items | Which variants are sold, which details must be published | Supporting; could be core if curated catalog creates differentiation |
| Pricing and Promotions | Determine applicable prices and offers | Which offers combine, which price is in effect | Core in the price-competing retailer example |
| Inventory Management | Know and control usable stock quantities | How much can be reserved, how discrepancies are handled | Supporting |
| Sales and Orders | Accept buying commitments | Is the order eligible for confirmation, what status comes next | Core or supporting depending on strategy |
| Order Fulfillment | Get goods to the right place on time | Which warehouse handles it, how picking and delivery work | Supporting |
| Payment | Collect and confirm funds | Which transactions count as successful, how refunds are handled | Generic or supporting depending on specificity |
| After-Sales and Warranty | Fulfill post-sale commitments | Which claims qualify for warranty, repair or replace | Supporting; could be core in a service-led model |

The labels in the table are hypotheses for discussion. A real discovery effort must confirm the organization's actual strategy, scope of responsibilities, and operations.

## 3. Finding Bounded Contexts in the Solution Space

Once you understand the problem areas, the project team can investigate how to model them. Do not automatically assign one bounded context per subdomain and stop there. Look for where a single model can maintain consistent language and rules.

### 3.1. Ubiquitous Language Is a Key Signal

**Ubiquitous Language** is the language shared by domain experts and the development team within a bounded context. This language appears in conversations, documentation, model names, code, and tests. It does not mean the entire enterprise must use a single dictionary for every concept.

Look for words that sound the same yet carry different meanings:

- "Product" in catalog means an item described and displayed; in inventory it may be an SKU whose quantity is controlled.
- "Customer" in sales may be the person placing an order; in accounting it may be the party paying and receiving invoices.
- "Delivered" in shipping may mean the carrier reported successful drop-off; in customer care it may only be confirmed after customer feedback.
- "Cancel order" in sales may terminate an order commitment; in payment it may also require voiding an authorization or issuing a refund.

If a term is defined differently depending on role and rules, do not rush to force teams to share one entity or one enum. The divergence may signal models that need separate boundaries.

### 3.2. Questions for Defining Model Boundaries

When examining a candidate bounded context, consider these together:

1. **Language:** Do key terms share the same meaning within this scope? Which concepts must be translated or mapped when communicating with another group?
2. **Rules and invariants:** Which conditions must always hold true? Who has authority to change them and when?
3. **Lifecycle:** Through which states and events are business objects created, changed, and ended?
4. **Ownership:** Which role or team owns the model, policies, and decisions?
5. **Rate of change:** Do rules typically change together or on different cadences?
6. **Integration:** Which parts need external information, require synchronous responses, or can consume asynchronous events?
7. **Consistency:** Which data must be updated together in a single business transaction? Which data can synchronize later?

A sound boundary keeps internal models clear and limits other parts from directly accessing internal details. External consumers receive information through meaningful contracts, such as APIs, published domain events, or an agreed exchange language.

### 3.3. A Bounded Context Is Not Synonymous with a Department, Database, or Microservice

Organizational and technical boundaries can offer clues, yet they do not automatically determine bounded contexts:

- **Department:** one department can manage multiple models; one bounded context may require multiple roles collaborating. Staffing structure also changes over time.
- **Development team:** one team can own several small contexts; a large context may require multiple teams collaborating. Model ownership and coordination mechanisms must be clarified.
- **Database or schema:** splitting a database does not automatically create a ubiquitous language or model boundary. One database may store data for multiple contexts, and one context may use multiple data stores.
- **Microservice:** microservice is a deployment architecture choice. Bounded context is a model and language boundary. One context can be deployed as one or more components; it can also start inside a modular monolith.
- **A table or entity:** having a separate table does not prove a separate context exists. Boundaries must be justified by models and business responsibilities.

If a team proposes "one microservice per department," go back to questions of models, rules, and language. Deployment structure should support discovered domain boundaries, not replace discovery.

## 4. Relationships Between Subdomains and Bounded Contexts

The two concepts are related, yet there is no mandatory one-to-one mapping. Subdomains tell us the problem area; bounded contexts tell us where a model applies. Depending on scale, system history, complexity, and team structure, the relationship can take several forms.

### 4.1. One Subdomain Realized by One Bounded Context

This is a relatively straightforward case when a capability has a clear model and language. For instance, the Pricing subdomain might be supported by `Pricing Context`, which owns price policies, promotional rules, validity windows, and pricing calculation results.

This is often a helpful starting hypothesis. However, it must be re-examined as the system grows or when multiple distinct models emerge within the same problem area.

### 4.2. One Subdomain May Need Multiple Bounded Contexts

One subdomain can contain multiple models with different languages, lifecycles, and rules. For example, the After-Sales subdomain might comprise:

- `Warranty Claims Context`: receiving and evaluating warranty eligibility, determining coverage, and claim outcomes.
- `Repair Scheduling Context`: scheduling technicians, allocating repair capacity, and managing service appointments.

Both contexts support the after-sales capability, yet their central models and rules differ. An approved warranty claim may produce information to schedule a repair, but technician work shifts do not need to become part of the warranty eligibility evaluation model.

One subdomain may also be split across multiple contexts due to a legacy system, two models formed at different times, or teams with distinct responsibilities. In such cases, note integration costs and examine whether current boundaries remain appropriate.

### 4.3. One Bounded Context May Serve Multiple Closely Related Subdomains

In a small system or early phase, closely related capabilities can share one model and language without causing ambiguity. For example, an initial `Billing Context` might handle both invoicing and accounts receivable tracking if those two rule sets share a lifecycle and ownership within the product scope.

That does not merge the underlying business problems into one. Subdomains can still be kept distinct on the problem map to preserve strategic visibility. The bounded context merely reflects that they are currently modeled together within one solution boundary. If rules, language, or independent change needs diverge later, the models can be split.

### 4.4. A Bounded Context Is Not a Mirror Copy of a Subdomain

A bounded context may focus on one part of a model or one specific role. It can also provide an orchestration model consuming outcomes from several other contexts. What matters is defining which rules that context owns and which rules belong to other contexts.

For example, `Order Context` can coordinate order status and record outcomes of inventory reservation and payment. That does not mean it owns all warehouse allocation rules or payment transaction processing. Those decisions still belong to their respective models.

### 4.5. Mapping Relationship Illustration Table

| Subdomain in Problem Space | Candidate Bounded Context | Relationship | Rationale |
|---|---|---|---|
| Pricing | Pricing Context | One-to-one in early phase | One primary model owns pricing rules |
| After-Sales | Warranty Claims Context; Repair Scheduling Context | One-to-many | Eligibility evaluation and repair scheduling have distinct models and lifecycles |
| Sales | Sales Context | Potentially one-to-one | Orders and sales commitments share consistent language in current scope |
| Invoicing; Accounts Receivable | Billing Context | Many-to-one in a small product | Two adjacent capabilities currently share a model and ownership |

These are examples of possible mappings, not mandatory organizational templates. Every relationship requires evidence from business reality and model design.

## 5. End-to-End Example: Omnichannel Retail Enterprise

Suppose a retail enterprise sells through a website and physical stores. Customers can browse products, apply promotions, place orders, pay, receive goods at home or in store, and later submit return or warranty requests.

### 5.1. Looking from the Problem Space

The discovery team and domain experts identify the following subdomains:

| Subdomain | Business Question | Knowledge and Decisions to Explore |
|---|---|---|
| Product Catalog | What do customers need to know to pick items? | Product structure, variants, attributes, publication state |
| Pricing and Promotions | What price applies to this transaction? | Channel pricing, promotion stacking rules, validity, usage limits |
| Inventory | How much stock can we commit? | On-hand stock, available stock, reservations, transfers, damaged items |
| Sales | How can an order be confirmed? | Acceptance rules, order edits, cancellations, customer commitments |
| Order Fulfillment | How are orders picked and delivered? | Warehouse selection, packing, carrier handoff, failed deliveries |
| Payment | How is money collected or refunded? | Authorization, transaction capture, reconciliation, refunds |
| After-Sales | How are post-sale commitments honored? | Returns, warranty, repairs, eligibility checks, and appointments |

This is the problem map. It describes capabilities and questions to understand, not yet saying each capability needs a separate service.

### 5.2. Looking from the Solution Space

After analyzing terminology, lifecycles, and responsibilities, the project team proposes several bounded contexts:

| Bounded context | Core Model and Responsibilities | Selected Meaningful Concepts in Context |
|---|---|---|
| Product Catalog | Manages published item content and structure | Product, Variant, Attribute, Publication Status |
| Pricing | Calculates prices and applies promotions | Price Rule, Promotion, Eligibility, Price Quote |
| Inventory | Manages stock quantities and warehouse reservations | Stock Item, Warehouse, Reservation, Available Quantity |
| Sales / Order | Manages orders and sales commitments to customers | Order, Order Line, Order Status, Cancellation |
| Fulfillment | Executes picking, packing, and shipping | Fulfillment, Shipment, Package, Delivery Attempt |
| Payment | Manages payment collection and refund transactions | Payment Intent, Transaction, Refund, Reconciliation |
| Warranty Claims | Evaluates and processes warranty requests | Warranty Claim, Coverage, Evidence, Claim Decision |
| Repair Scheduling | Schedules and allocates repair capacity | Service Appointment, Technician, Work Slot |

Several subdomains have one corresponding context in the initial proposal. The After-Sales subdomain is split into two contexts because warranty eligibility evaluation and technician scheduling have distinct rules, lifecycles, and languages.

### 5.3. The Same Concept Can Have Different Models

Observe how the word "product" changes across contexts:

| Context | Suitable Model | What Must Be Protected |
|---|---|---|
| Product Catalog | `Product` with description, images, brand, and variants | Published details stay consistent and in the right status |
| Inventory | `StockItem` or `InventoryItem` by SKU and warehouse | Never reserve beyond allocatable quantity per policy |
| Sales / Order | `OrderLine` with item, quantity, and locked price | Order preserves commitments made at placement time |
| Fulfillment | `FulfillmentItem` tied to pick and ship requests | Fulfillment reflects exact quantities to ship and transit status |

Do not create one global `Product` entity and let every context mutate all its attributes. Each context can consume a slice of published data and translate it into a local model serving its own rules.

### 5.4. Context Map Shows How Contexts Coordinate

After defining bounded contexts, the project team must describe the relationships between them. A **context map** is a map of contexts and how they integrate, depend on, or collaborate with one another. It is not a subdomain map; it describes relationships between model boundaries in the solution.

Example of a simple coordination flow:

```mermaid
flowchart LR
    CAT[Product Catalog] -->|Published product info| SALES[Sales / Order]
    PRICE[Pricing] -->|Price quote and promo result| SALES
    SALES -->|Reservation request| INV[Inventory]
    INV -->|Reservation result| SALES
    SALES -->|Payment collection request| PAY[Payment]
    PAY -->|Transaction result| SALES
    SALES -->|Fulfillment request| FUL[Fulfillment]
    FUL -->|Delivery status| SALES
    SALES -->|Order and customer info| WAR[Warranty Claims]
    WAR -->|Approved repair request| REPAIR[Repair Scheduling]
```

The diagram shows high-level communication directions. In real design, you must specify who supplies data, who consumes it, which contracts are published, how errors are handled, and which data is the authoritative source.

Common context map relationship patterns include:

- **Customer-Supplier:** the supplying context is responsible for meeting agreed needs of the consuming context; both parties align on priorities and contracts.
- **Conformist:** the consuming context adopts the model dictated by the supplier, typically when it has little leverage over the supplier.
- **Anti-Corruption Layer (ACL):** a translation layer protecting the internal model from unsuitable language or structures of an external system.
- **Open Host Service and Published Language:** the supplier publishes a stable interface or exchange language so many contexts can integrate.
- **Shared Kernel:** two teams share a small slice of a model and must coordinate closely whenever the shared part changes.
- **Partnership:** two teams depend mutually on each other and coordinate plans and changes together.
- **Separate Ways:** two parts may avoid integration if integration cost outweighs the value gained.

You do not have to label every arrow with a pattern name. Use the context map to clarify dependencies, ownership, contracts, and change risk.

## 6. Practical Process to Go from Subdomains to Bounded Contexts

The two kinds of boundaries should be discovered iteratively with mutual feedback. The steps below establish a testable starting point.

### Step 1: Define Domain Scope and Business Goals

State clearly which field the organization operates in, whom it serves, what value it creates, and what the project's goals are. If the scope is too broad, pick one high-impact business flow to start.

### Step 2: Discover Capabilities and Problem Groups

Interview experts, observe workflows, and read forms, spreadsheets, and operational documents. Record decisions, policies, events, and outcomes. You can use Event Storming or a business capability map to surface knowledge areas.

### Step 3: Propose Subdomains

Group decisions and capabilities that share related goals or knowledge. Name them in business terms, describe the problem each group solves, and state what lies out of scope. Do not rely solely on existing system names as evidence.

### Step 4: Classify Strategic Roles

Evaluate each subdomain as core, supporting, or generic based on competitive strategy and real context. Record rationale, confidence level, and conditions under which the classification might change.

### Step 5: Discover Candidate Languages and Models

Within each area, collect terms, rules, states, lifecycles, and concrete examples. Look for homonyms with different meanings, rules changing independently, and data groups requiring consistency. These form the basis for proposing bounded contexts.

### Step 6: Test Boundaries with Relevant Teams

Walk several real cases across the proposed boundaries. Ask which context owns each decision, which data is shared, who holds change authority, and what happens when two models disagree. If constant explanations via exceptions are needed, boundaries or contracts may be wrong.

### Step 7: Create the Context Map

Draw the bounded contexts, dependency relationships, data directions, and integration mechanisms. Record contracts, suppliers, consumers, and relationship patterns if applicable. Pay particular attention to contexts depending on legacy systems or external vendors.

### Step 8: Validate and Refine

Cross-check the map with domain experts, architects, and developers. Try walking through a cross-context workflow using each party's language. Update whenever mixed models, ambiguous ownership, or boundaries mismatched with business change appear.

```mermaid
flowchart TD
    A[Domain scope and goals] --> B[Discover capabilities, workflows, and decisions]
    B --> C[Propose subdomains]
    C --> D[Classify core / supporting / generic]
    D --> E[Discover language and models]
    E --> F[Propose bounded contexts]
    F --> G[Build context map]
    G --> H[Validate with real cases and teams]
    H -->|Unclear boundaries| E
    H -->|Aligned| I[Update map and design decisions]
```

## 7. Checking Boundary Quality

A neat diagram does not guarantee accurate reflection of the business. Check each boundary type with concrete questions.

### 7.1. Checking Subdomains

- Can the business goal be stated in one clear sentence?
- Which specialized decisions and knowledge prove this area has distinct meaning?
- Is the scope grounded in business problems rather than just department, system, or screen names?
- Does the core/supporting/generic classification align with current strategy?
- Is anything left out or counted in two subdomains with unclear ownership?

### 7.2. Checking Bounded Contexts

- Do key terms carry consistent meaning inside the context?
- Can you pinpoint which model is responsible for each rule?
- Are invariants protected within a clear boundary?
- Does a team own and maintain the ubiquitous language?
- Does the context communicate via explicit contracts instead of ad-hoc access to internal data?
- If a rule changes, is it clear which context must change and which contexts merely receive updated information?

### 7.3. Checking Relationships Between the Two Maps

- Does every critical subdomain have a clear way to be supported in the solution?
- Is any bounded context holding multiple unrelated models merely for deployment convenience?
- Does any subdomain need splitting across contexts due to differing languages, lifecycles, or policies?
- Was any context created solely to match an org chart without a model-based reason?
- Are dependencies between contexts captured in the context map with accountable owners?

You do not need to optimize every boundary upfront. A good model should be clear enough to support current decisions and transparent enough to adjust as domain knowledge grows.

## 8. Common Mistakes

**Equating subdomains with bounded contexts.** This collapses the problem map and solution map into one. Keep both perspectives separate and document the mapping between them.

**Splitting subdomains by department.** Org structure often reflects management history, not necessarily the structure of business knowledge. Follow decisions and capabilities across departments.

**Turning every subdomain into a microservice.** This is a premature deployment decision. First clarify models, language, responsibilities, and independence needs; only then consider deployment topology.

**Trying to build one enterprise-wide shared model.** A term can carry different meanings across contexts. Forcing a shared entity or schema produces optional fields, confusing states, and cross-coupled rules.

**Splitting contexts solely for separate databases or teams.** Infrastructure and team layout are implementation factors. Evaluate them alongside language, invariants, and model ownership.

**Assuming core always means custom-built systems.** Core subdomains require knowledge and strategic control. Build vs. buy still depends on product fit, cost, risk, and operational capability; evaluate that decision separately.

**Treating a context map as just boxes and arrows.** Arrows do not explain who owns data, which contract is used, how failures are handled, or who owns contract changes. Add those details to make the map actionable.

**Treating boundaries as immutable.** Strategy, organizations, and models evolve. Manage maps as continuously tested hypotheses, noting reasons and timestamps for adjustments.

## 9. Recommended Outputs

After a strategic design pass, the team should have the following artifacts:

1. **Domain description:** scope, goals, customers, and value the organization creates.
2. **Subdomain map:** names, goals, scope, typical decisions, and relationships among subdomains.
3. **Strategic classification:** core, supporting, or generic with rationale and confidence levels.
4. **Glossary:** important terms, business definitions, and divergent meanings discovered.
5. **Bounded context list:** core models, responsibilities, language, rules, and owners per context.
6. **Context map:** integration relationships, dependency directions, contracts, and risks.
7. **Open questions:** hypotheses needing expert confirmation and architectural decisions not yet finalized.

Short documentation template for a subdomain:

```yaml
subdomain: Pricing
business_goal: "Determine appropriate prices and offers for a transaction"
scope:
  includes:
    - "Pricing rules by channel and validity period"
    - "Promotion eligibility and stacking rules"
  excludes:
    - "Recording payment transactions"
strategic_classification: Core
reason: "Price optimization capability creates competitive differentiation in the assumed business model"
experts:
  - "Pricing policy owner"
candidate_bounded_contexts:
  - Pricing
open_questions:
  - "How long is a quoted price locked?"
  - "When policies change, are already-confirmed orders affected?"
```

Short documentation template for a bounded context:

```yaml
bounded_context: Pricing
purpose: "Owns pricing models and calculation rules"
ubiquitous_language:
  - "Price Rule"
  - "Promotion"
  - "Eligibility"
  - "Price Quote"
owned_rules:
  - "Promotion eligibility conditions"
  - "Stacking order of offers"
published_contracts:
  - "Price quote result for Sales / Order"
upstream_contexts:
  - "Product Catalog"
downstream_contexts:
  - "Sales / Order"
open_questions:
  - "How to handle a quote expiring while the customer is paying"
```

These templates are discussion aids, not mandatory technical schemas. What matters is that readers understand scope, responsibilities, evidence, and unresolved questions.

## 10. Self-Check Your Understanding

1. An enterprise has an Inventory Management subdomain. Why can you not conclude it must create an Inventory microservice?
2. The word "customer" means different things in sales and accounting. Is this a sign related to subdomains or bounded contexts? What additional evidence is needed?
3. The After-Sales subdomain is implemented with two bounded contexts: Warranty and Repair Scheduling. What justifies this split?
4. A small team shares one model for invoicing and accounts receivable. Does that merge the two subdomains into one? Explain.
5. Pricing is a core subdomain at Enterprise A yet a generic subdomain at Enterprise B. Why can both classifications be valid?
6. A context map has an arrow from Sales to Payment. What extra information is needed to understand integration and each side's responsibilities?

**Suggested answers:**

- Question 1: A subdomain describes a business problem. You must check models, language, invariants, responsibilities, and deployment needs before deciding bounded contexts or microservices.
- Question 2: Language divergence signals that separate bounded contexts may be needed. Investigate rules, lifecycles, ownership, and data translation; a single word difference alone is not conclusive.
- Question 3: Warranty eligibility evaluation and resource scheduling have distinct goals, lifecycles, data, and rules; the two parts only exchange necessary outcomes.
- Question 4: No. The two subdomains still describe two problem groups. One bounded context can temporarily support both if the model and responsibilities are shared consistently.
- Question 5: Classification reflects each organization's strategy and competitive advantage, not a fixed property of a capability across all enterprises.
- Question 6: You need to know who supplies and consumes, which contract or event is exchanged, the authoritative data source, error handling, and who owns contract changes.

## Conclusion

Subdomains and bounded contexts complement each other from two different perspectives. Subdomains help the organization understand problem structure and prioritize investment in business capabilities. Bounded contexts help the development team protect model and language consistency within each solution scope. Keeping both perspectives clear enables the team to design an appropriate context map, avoid vague global models, and make implementation decisions grounded in verified business understanding.

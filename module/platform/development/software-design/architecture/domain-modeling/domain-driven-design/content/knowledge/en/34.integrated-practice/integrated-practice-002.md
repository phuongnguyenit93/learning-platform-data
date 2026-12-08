# Building Ubiquitous Language and Classifying Subdomains

Domain-Driven Design (DDD) starts by understanding the business problem and how the organization creates value. Before choosing aggregates, repositories, or frameworks, the team needs to know which activities the business performs, which concepts are meaningful, what rules govern decisions, and which capabilities create competitive advantage. Two key strategic activities are building a **Ubiquitous Language** and **classifying subdomains**.

Ubiquitous Language enables domain experts and the development team to communicate using the same terminology system within a bounded context. When an expert says “reserve stock”, “authorize payment”, or “confirm order”, the code, tests, documentation, and discussions must reflect the exact meaning of those actions. Subdomains help break down a large domain into problem areas with different goals and strategic significance, thereby determining where to invest in deep modeling, where standard solutions suffice, and where to simplify.

These two activities are closely linked but do not replace each other. A shared language clarifies a part of the business; subdomain classification shows the strategic role of that part. A Bounded Context defines the boundary within which a consistent model and language apply. This lesson guides a team from domain discovery, creating a glossary, identifying subdomains, classifying Core/Supporting/Generic, to defining bounded contexts and validating the results with an end-to-end case study.

## 1. Practice Objectives

After completing this practice exercise, the team should be able to:

- Describe the domain and business goals in plain, understandable language.
- Gather terms, actions, events, states, and rules from domain experts.
- Build a Ubiquitous Language with clear definitions within each bounded context.
- Detect synonyms, homonyms, and ambiguous terms.
- Distinguish between domain, subdomain, and bounded context.
- Partition a domain into subdomains by business capabilities and problem areas.
- Classify subdomains into Core, Supporting, and Generic based on strategy.
- Justify decisions to invest, build in-house, buy a solution, or integrate external services.
- Connect discovery outcomes with context maps, backlogs, and domain models.

The output is not a pretty glossary list or diagram. The output must help the team make well-grounded design and development decisions.

## 2. Start from the Domain and Business Goals

A **Domain** is the problem space and business activities an organization participates in. A domain can be broad, consisting of many different capabilities and processes.

For example, an e-commerce domain might include:

- Attracting and supporting buyers.
- Managing the product catalog.
- Product search and discovery.
- Pricing and promotions.
- Ordering and order management.
- Inventory management.
- Payment and refunds.
- Packing, shipping, and delivery.
- Customer support and complaint handling.
- Reporting and reconciliation.

If a team starts only by asking “what tables should we create?”, they easily miss the goals and rules of the activities above. Start with these questions:

1. Who does the organization serve?
2. What outcomes do customers need to achieve?
3. Through which activities does the organization create value?
4. What makes customers choose this organization over competitors?
5. Which capabilities must be tightly controlled because they directly affect revenue, risk, or reputation?
6. Which parts are simply necessary conditions for operations?

### 2.1. Distinguish Goals from Solutions

“Build a sales app” describes a solution. “Help customers find the right product, buy at a suitable price, and receive deliveries on time” describes a clearer business outcome.

Goals help the team avoid confusing the domain with the current system. An organization can replace its website, ERP, or payment provider, yet the domain and business goals still remain.

### 2.2. Define the Practice Scope

There is no need to discover the entire enterprise in a single session. Choose a domain specific enough for deep discussion—for example, an online retail platform, digital banking, logistics management, or medical appointment booking. Clearly record the scope, customer segments, products, and geographic region under consideration.

## 3. Distinguish Domain, Subdomain, and Bounded Context

These three concepts are often used interchangeably, yet they answer different questions:

| Concept | Perspective | Main Question | E-commerce Example |
| --- | --- | --- | --- |
| Domain | Problem space | What problem area is the organization solving? | E-commerce |
| Subdomain | Problem space | What problem parts/capabilities make up the large domain? | Pricing, order management, inventory |
| Bounded Context | Solution/model space | Where do a model and language have a consistent boundary? | Sales, Inventory, Billing |

### 3.1. Domain is the Big Picture

The domain encompasses the goals, processes, rules, people, and capabilities an organization needs to operate. A domain does not necessarily correspond to one piece of software or one database.

### 3.2. Subdomains Break Down the Problem

A subdomain is a part of the domain with its own goals and rules. For instance, inventory management focuses on knowing where stock is, how much is available, and which reservations are valid. Pricing focuses on how to determine prices and promotions for a transaction.

Subdomains help the team prioritize investment and select solution-building strategies.

### 3.3. Bounded Contexts Define Model Boundaries

A Bounded Context defines where a model and Ubiquitous Language have consistent meaning. It is typically designed to support one or several subdomains, though the relationship is not strictly one-to-one.

For example:

- The Fulfillment subdomain may be implemented across an Inventory Context and a Shipping Context.
- A Sales Context may contain capabilities related to ordering and sales policies if they share an appropriate model.
- A legacy system may have multiple bounded contexts handling the same subdomain due to organizational history or different models.

The key is not to derive bounded contexts purely from subdomain names or database tables. You must examine language, invariants, ownership, and how the model evolves.

### 3.4. Common Relationship, Not a Rigid Rule

Subdomains describe parts of the problem to solve; bounded contexts describe the model boundaries used to solve them. In simple cases, one subdomain may be supported by one bounded context. When processes or ownership are more complex, one subdomain may require multiple contexts, or one context may support several closely related capabilities.

## 4. Domain Discovery with Experts

Ubiquitous Language cannot be created merely by naming classes. The team must discover how experts think and make decisions in their work.

Potential participants:

- Domain expert: someone who understands rules and exceptions.
- Operations staff: people who execute the daily workflows.
- Product owner/business owner: people who set goals and priorities.
- Developer/analyst: people who translate knowledge into models and verify feasibility.
- Support, sales, finance, or partners: people who see edge cases the development team might overlook.

### 4.1. Scenario-Based Interviewing

Instead of asking “what are the steps in the ordering process?”, ask the expert to recount a specific order:

- Which products did the customer select?
- When was the price determined?
- When was the order considered placed?
- What conditions caused the order to be confirmed?
- Where was stock reserved and for how long?
- When payment was declined, what happened?
- Who is allowed to cancel an order?
- If the customer changed the address after packing, how was it handled?

Concrete scenarios reveal terms, events, states, and rules far more accurately than generic process descriptions.

### 4.2. Ask “Why?” and “When Not?”

When an expert says “an order must be checked before confirmation”, ask:

- Which conditions are checked?
- Who or which system performs the check?
- Are there cases where this step is skipped?
- Do check results expire?
- What if data changes after the check?
- Can it be re-checked?

These questions help uncover concepts like OrderValidation, Reservation, PaymentAuthorization, or ApprovalPolicy.

### 4.3. Record Experts' Verbatim Words Before Standardizing

Do not rush to replace an expert's terms with technical jargon. Record the words actually used, such as “hold stock”, “lock order”, “reconcile”, or “soft cancel”. Only afterwards ask for their meanings and align on usage within the context.

If the team arbitrarily turns “reserve stock” into “deduct inventory” when the two actions have different semantics, the model will be wrong right from its language.

## 5. Gather Nouns, Verbs, Events, and States

A structured discovery technique is categorizing words that emerge during discussions.

| Category | Question | Example |
| --- | --- | --- |
| Noun/concept | Who or what has meaning? | Buyer, Order, Product, Reservation |
| Verb/behavior | What does a person or system do? | Place, Confirm, Reserve, Capture |
| Event | What has happened? | OrderPlaced, StockReserved |
| State | What condition is an object in? | Draft, Confirmed, AwaitingPayment |
| Rule | What must hold true? | Do not confirm an empty order |
| Policy | Which rule determines an outcome? | Free shipping by customer segment |
| Role | Who is responsible or permitted to act? | Buyer, Approver, WarehouseOperator |

### 5.1. Verbs Often Reveal Domain Behavior

“Place order”, “confirm order”, “authorize payment”, “capture funds”, “reserve stock”, and “hand off shipment” are distinct behaviors. If the code only has `updateStatus()`, the meaning of the action can be obscured.

### 5.2. Events Must Express Facts That Have Occurred

`ReserveStock` is a command requesting to reserve stock. `StockReserved` is an event recording that stock has been reserved. Do not use these two names interchangeably. Distinguishing commands and events helps the team speak precisely about requests and outcomes.

### 5.3. States Need Clear Semantics

`PAID` could mean either authorized or captured. If experts distinguish between those two steps, the model must distinguish them too. A single generic enum should not lump distinct facts together just because the UI wants to display one short label.

## 6. Building the Ubiquitous Language

**Ubiquitous Language** is the system of terminology shared by domain experts and developers in discussions, documentation, design, code, and tests within a bounded context.

A shared language is not a dictionary written by an analyst and handed to developers. It emerges continuously through discussion, examples, modeling, and validation.

A good term needs to:

- Have a clear definition within the context.
- Include examples and boundary cases.
- Be distinguished from closely related terms.
- Be used consistently in code and conversation.
- Have an owner or maintainer when semantics change.

### 6.1. Glossary Example for Sales Context

| Term | Definition | Not synonymous with |
| --- | --- | --- |
| Buyer | Entity performing a purchase transaction in Sales | Payer or UserAccount |
| Cart | Set of selections not yet a placed order | Order |
| Order | Purchase commitment recorded by Sales | Shipment |
| Place Order | Recording a purchase request as an Order | Confirm Order |
| Confirm Order | Accepting an order after meeting Sales conditions | Payment Authorized |
| Order Total | Total amount determined by the order's pricing policy | Captured amount |
| Cancel Order | Terminating an order per cancellation policy | Refund Payment |

Definitions must be confirmed with experts. The table is only an example illustrating how to write a glossary.

### 6.2. Synonyms

If groups use “purchase”, “buy order”, and “order” to refer to the same concept, choose one canonical term within the context. The remaining words can be noted as aliases or terms to avoid.

Standardization keeps the code free of classes like `PurchaseOrder`, `SalesOrder`, and `Order` all representing one concept with no semantic difference.

### 6.3. Homonyms

One word can carry different meanings across contexts:

| Word | Sales | Billing | Shipping |
| --- | --- | --- | --- |
| Customer | Buyer in the transaction | Party responsible for payment | Recipient who may be referenced |
| Order | Purchase commitment | Transaction reference needing collection | Delivery request created from an order |
| Completed | Sales process finished per Sales definition | Payment obligation completed | Delivery completed |

Do not force contexts to use a single global definition if reality differs. The same word may be used in casual conversation, but models and contracts must specify the context and semantics.

### 6.4. Ambiguous Terms That Need Clarification

Words like “processed”, “completed”, “valid”, “paid”, “available”, or “approved” are often too broad. Ask specifically what happened, who confirmed it, and which conditions were satisfied.

## 7. Bringing Ubiquitous Language into Code and Tests

Ubiquitous Language only has value when used in the model and actual behaviors.

For example, method names:

~~~java
order.place();
order.confirm();
order.cancel(reason);
~~~

express intent more clearly than:

~~~java
order.updateStatus("DONE");
order.setFlag(true);
~~~

Event names:

~~~java
OrderPlaced
OrderConfirmed
OrderCancelled
~~~

Test names:

~~~java
shouldNotConfirmAnOrderWithoutLines
shouldRejectCancellationAfterShipmentHandoff
~~~

Good names help readers understand behavior without reading the implementation first.

### 7.1. Avoid Injecting Technical Details into Domain Names

Names like `OrderJpaEntity`, `OrderKafkaMessage`, or `OrderDto` may fit in the adapter/infrastructure layer. In the domain model, favor business concept names like `Order`, `Reservation`, or `PaymentAuthorization`. Do not let storage technology define the domain's language.

### 7.2. Not Every Term Needs a Class

A glossary may contain roles, processes, states, or concepts that do not require a separate class. Create a type only when it has identity, value semantics, behavior, rules, or clear value in the model.

## 8. Decomposing a Domain into Subdomains

After understanding the domain landscape, the team identifies problem areas with distinct goals. You can start from business capabilities or value-creating activities, then check whether they have distinct rules and expertise.

For e-commerce, an initial decomposition might include:

- Product Discovery: helping buyers find and evaluate products.
- Merchandising: organizing how products are presented.
- Pricing and Promotion: determining prices and offers for a transaction.
- Order Management: recording and managing purchase commitments.
- Inventory Management: managing stock and reservations.
- Payment Management: authorizing, capturing, and refunding.
- Fulfillment and Delivery: preparing and delivering orders.
- Customer Support: handling inquiries and complaints.
- Reporting and Reconciliation: aggregating and reconciling.

### 8.1. Subdomains Should Reflect Capabilities and Rules

A group of tables like `orders`, `order_lines`, and `order_status_history` is not enough to prove a subdomain exists. Describe the capability: organizing intake of purchase commitments, determining commercial state, checking confirmation conditions, and handling cancellations.

### 8.2. Split by Goal, Not by Screen

One screen may display data from multiple subdomains. Conversely, one subdomain may support multiple screens and flows. UI navigation is not the primary criterion for domain decomposition.

### 8.3. Over-Splitting Is Also a Problem

If every step of a process is named as a separate subdomain, the team can create too many boundaries without clear ownership or distinct goals. Split only when there are significant differences in capability, rules, expertise, or reasons to change.

## 9. Classifying Core, Supporting, and Generic Subdomains

Once you have a list of subdomains, the team evaluates the strategic role of each part.

### 9.1. Core Subdomain

A Core Subdomain is the part that creates competitive advantage or key differentiating value for the organization. This is usually where the organization needs to invest in domain experts, deep modeling, and custom development capability.

For example, in a retail platform competing on personalization and conversion optimization:

- Recommendation and Product Discovery may be Core.
- Dynamic Pricing or Promotion Optimization may be Core.
- Proprietary demand forecasting capability may be Core.

Core is not determined by lines of code or technical difficulty. A complex algorithm that creates no strategic differentiation is not necessarily Core.

### 9.2. Supporting Subdomain

A Supporting Subdomain is necessary for the organization to operate or to support the Core Domain, though by itself it does not create primary competitive advantage.

Examples:

- Order processing workflows following the company's specific policies.
- Internal product catalog management.
- Coordinating customer care.
- Supplier onboarding workflows.

Supporting may need custom development because of bespoke processes, yet usually does not need as deep a modeling investment as Core. It can be simplified, built on existing platforms, or adapted from off-the-shelf solutions.

### 9.3. Generic Subdomain

A Generic Subdomain is a common capability that provides no significant differentiation and usually has standard solutions available on the market.

Examples may include:

- Standard identity authentication.
- Basic email/SMS notifications.
- File storage.
- Payments via a standard gateway.
- Standard access control management.

These examples depend on organizational strategy. For a payments company, Payment Processing may be Core. For a retailer using an external payment gateway, payment integration may be Generic.

### 9.4. Comparison Table

| Criterion | Core | Supporting | Generic |
| --- | --- | --- | --- |
| Strategic value | Creates key differentiation | Supports core capabilities | Common commodity/service |
| Domain expertise investment | High | Moderate as needed | Usually lower |
| Implementation approach | Prioritize in-house capability & deep modeling | Customize just enough | Buy, rent, or integrate off-the-shelf |
| Risk if done poorly | Loss of competitive advantage | Reduced operational efficiency | Higher cost or lower service quality |
| Illustrative example | Unique recommendation engine | Custom onboarding workflow | Standard email delivery |

## 10. How to Evaluate Whether a Subdomain Is Truly Core

Do not classify based solely on a gut feeling that “this part is important”. Evaluate with several questions:

1. Do customers choose us because of this capability?
2. Is this capability significantly different from competitors?
3. Does it directly contribute to revenue, profit margin, customer retention, or strategic risk reduction?
4. Does the organization hold proprietary know-how, data, or processes that are hard to copy?
5. If we bought a standard product, would the organization lose advantage or have to change key business practices?
6. Do we have the team and experts capable of sustaining this capability?
7. Is the investment proportional to the value created?

### 10.1. Use an Evaluation Matrix to Support Discussion

You can score qualitatively or on a 1–5 scale across dimensions:

| Dimension | Question |
| --- | --- |
| Differentiation | Does the capability stand out in the market? |
| Strategic impact | How strongly does it affect long-term goals? |
| Customer value | Do customers recognize and value it? |
| Proprietary knowledge | Does the organization have unique knowledge/data/processes? |
| Market availability | Are suitable standard solutions available? |
| Change frequency | Do rules need to change frequently to stay competitive? |

Scores only help compare and clarify assumptions. Do not mechanically sum points and declare Core without strategic reasoning.

### 10.2. Complexity Does Not Equal Core

A very complex legacy system may merely be Supporting or Generic. Complexity can come from technical debt, outdated workflows, or difficult integrations. Core is a question of advantage and strategy, not lines of code.

### 10.3. Classification Can Change Over Time

As the market, strategy, or business model changes, subdomains can shift categories. A capability that was once Generic can become Core when the organization invests to differentiate. A once-critical capability can become a commodity when the market standardizes.

Therefore, record the evaluation date, assumptions, and confirmer, and review whenever strategy changes.

## 11. Case Study: E-Commerce Platform

Suppose an online retail business wants to increase conversion rates and customer retention. They compete on recommending the right products, offering suitable prices/promotions, and reliable delivery.

### 11.1. Define Goals

- Help customers find suitable products faster.
- Increase purchase rate and order value.
- Keep pricing experience transparent.
- Reduce order cancellations due to stockouts.
- Deliver on time as committed.
- Resolve complaints and refunds clearly.

### 11.2. Decompose into Subdomains

| Subdomain | Goal | Key Rules / Expertise |
| --- | --- | --- |
| Product Discovery | Help customers find suitable products | Search relevance, ranking, personalization |
| Merchandising | Organize catalog and display | Campaigns, placement, assortment |
| Pricing & Promotion | Determine prices and promotions | Price rules, eligibility, stacking |
| Order Management | Manage purchase commitments | Place, confirm, amend, cancel |
| Inventory Management | Manage available stock | Reservation, allocation, release |
| Payment Management | Manage payment obligations | Authorize, capture, void, refund |
| Fulfillment & Delivery | Prepare and deliver goods | Pick, pack, handoff, delivery |
| Customer Support | Support and resolve issues | Cases, complaints, return coordination |
| Reporting & Reconciliation | Track and reconcile | Revenue, settlement, operational metrics |

### 11.3. Strategic Classification

Assuming the business competes primarily on personalization, promotion optimization, and product discovery experience:

| Subdomain | Hypothetical Classification | Rationale |
| --- | --- | --- |
| Product Discovery | Core | Recommendation and ranking capabilities differentiate |
| Pricing & Promotion | Core | Flexible pricing policies drive conversion and margins |
| Merchandising | Supporting | Required for catalog and campaign operations |
| Order Management | Supporting | Necessary to execute transactions but can follow standard workflows |
| Inventory Management | Supporting | Important to prevent overselling; not primary differentiator in this assumption |
| Payment Management | Generic | Uses standard providers integrated via contracts |
| Fulfillment & Delivery | Supporting | Has specific workflows but can rely on logistics partners |
| Customer Support | Supporting | Supports customer experience and retention |
| Reporting & Reconciliation | Supporting/Generic | Depends on differentiation of analytics and financial regulations |

This classification is not a universal conclusion for every e-commerce business. If a company owns a superior logistics network, Fulfillment may be Core. If a company provides payment services, Payment Management may be Core. Teams must base decisions on actual strategy.

## 12. From Subdomains to Bounded Contexts

After classifying subdomains, the team identifies suitable model boundaries. A Bounded Context is not just another name for a subdomain; it is a design decision about where a model holds true.

An illustrative mapping:

| Subdomain | Proposed Bounded Context | Notes |
| --- | --- | --- |
| Product Discovery | Discovery Context | Has its own ranking and recommendation models |
| Merchandising | Catalog/Merchandising Context | Can separate Catalog if ownership differs |
| Pricing & Promotion | Pricing Context | Owns price quotes and promotion eligibility |
| Order Management | Sales Context | Owns Order aggregate and commercial state |
| Inventory Management | Inventory Context | Owns Stock and Reservation |
| Payment Management | Billing Context | Owns payment lifecycle |
| Fulfillment & Delivery | Shipping Context | Owns Shipment and Delivery |
| Customer Support | Support Context | References IDs and snapshots from other contexts |
| Reporting & Reconciliation | Reporting Context or data platform | Consumes events/projections from owners |

### 12.1. One Subdomain May Need Multiple Contexts

Fulfillment & Delivery can be split into Inventory Context and Shipping Context because stock management and delivery coordination have different invariants, data, and rates of change.

### 12.2. One Context May Support Multiple Closely Related Capabilities

Sales Context can own both ordering and certain commercial rules tightly coupled to Order. If Pricing has an independent model and policies that change separately, splitting out Pricing Context may make more sense.

### 12.3. Bounded Contexts Must Be Validated by Model Boundaries

Verify:

- Is terminology within the context consistent?
- Do Aggregates protect clear invariants?
- Does the context have its own owner and data lifecycle?
- Can internal changes happen with minimal impact on other contexts?
- Are contracts between contexts sufficiently small and clear?
- Are different definitions being forced together?

## 13. Building a Context Map from Real Relationships

After identifying contexts, the team describes how they collaborate. A Context Map is not merely boxes connected by arrows; it records relationships, dependency directions, and how models are protected.

~~~mermaid
flowchart LR
    DISC[Discovery Context] -->|Product information contract| CAT[Catalog Context]
    SALES[Sales Context] -->|ReserveStock command| INV[Inventory Context]
    SALES -->|AuthorizePayment command| BILL[Billing Context]
    INV -->|StockReserved / Rejected| SALES
    BILL -->|PaymentAuthorized / Declined| SALES
    SALES -->|OrderPlaced event| SHIP[Shipping Context]
    INV -->|Reservation result| SHIP
    BILL -->|Payment status event| REPORT[Reporting Context]
    SALES -->|Order events| REPORT
    SHIP -->|Shipment events| REPORT
    SUPPORT[Support Context] -->|Query contracts / projections| SALES
    SUPPORT -->|Query contracts / projections| SHIP
~~~

This diagram is illustrative. In actual implementation, you must specify exactly who issues commands, who publishes events, which events are facts, and which flows are coordinated by a Process Manager.

### 13.1. Upstream and Downstream

Upstream is the context providing models or information to another context. Downstream is the context consuming that information. This relationship clarifies which side is responsible for publishing contracts and which side must protect its internal model.

### 13.2. Anti-Corruption Layer

If a consumer must ingest an external model with different semantics, an ACL translates the data into internal language. For example, Billing receives `OrderPlaced` from Sales but stores only an `InvoiceRequest` with fields needed for invoicing, without using Sales's `Order` aggregate as its own model.

### 13.3. Published Language

Published Language is a documented language/contract published for other contexts to integrate against, such as event schemas or API contracts. It can be based on the producer's Ubiquitous Language but should be designed for stable, versioned communication with clear semantics.

## 14. Connecting Subdomains to Software Development Strategy

Subdomain classification helps decide what kind of capability to invest in:

| Subdomain Type | Common Investment Direction | Architectural Question |
| --- | --- | --- |
| Core | Invest domain experts, modelers, engineers; deep modeling and thorough testing | How to create and protect differentiation? |
| Supporting | Build just enough for custom workflows; consider configuration or off-the-shelf tools | Which parts truly need customization? |
| Generic | Buy, rent, or use standard services or packages | How to integrate and manage dependency risks? |

### 14.1. Core Does Not Mean Building Everything from Scratch

A Core subdomain can use standard libraries, cloud services, or infrastructure. What must be owned is the logic and capability that creates differentiation. For example, a company may use standard databases and message brokers while building its ranking algorithms in-house.

### 14.2. Generic Does Not Mean Unimportant

Authentication or payments may not create differentiation, yet failures there still cause major consequences. Generic capabilities often require high reliability, security, and strong integration control; it simply means the organization does not need to reinvent common capabilities.

### 14.3. Supporting Does Not Mean Sloppy Work

Supporting subdomains can contain highly specific workflows. The team must invest enough to meet operational needs and protect against risk, without draining Core resources to build an over-engineered custom platform for non-differentiating capabilities.

## 15. Workshop Procedure for Building Ubiquitous Language

An initial workshop can last from 90 minutes to half a day depending on scope. Invite at least one domain expert with practical experience, a facilitator, and the developers/analysts who will build the model.

### Preparation

- Choose a specific process or capability.
- Prepare real examples and error scenarios.
- Invite the right people authorized to explain rules.
- Prepare a board to record terms, events, commands, states, and questions.
- Agree that the initial glossary is a hypothesis to be validated.

### Part 1: Walk Through the Process

Have the expert describe a successful scenario and a failure scenario. The facilitator records events that occurred, actions, and states.

### Part 2: Collect Terms

Record nouns, verbs, roles, states, and rules. Do not debate class names yet.

### Part 3: Clarify Meanings

For each term, ask for its definition, examples, conditions, and easily confused terms. Flag unaligned terms.

### Part 4: Standardize the Language

Choose the canonical term within the context scope. Record aliases and terms to avoid.

### Part 5: Test Against Scenarios

Introduce boundary cases to see if definitions are clear enough. If two people interpret differently, add semantics or split concepts.

### Part 6: Translate into Model and Tests

Pick a few high-value behaviors to model. Write tests expressing the agreed rules and link them to the glossary.

### Workshop Outputs

- Context-scoped glossary.
- List of open questions.
- Confirmed examples and rules.
- Key domain events/commands.
- List of concepts to model.
- Designated maintainers responsible for updates.

## 16. Workshop Procedure for Classifying Subdomains

This workshop focuses on problems and strategy, not starting from classes or databases.

### Step 1: Record Business Goals

Write down outcomes the organization needs to achieve, such as increasing conversion, reducing delivery time, or lowering fraud risk.

### Step 2: List Business Capabilities

The team lists capabilities needed to achieve those goals. A value stream or end-to-end flow can be used to avoid missing supporting capabilities.

### Step 3: Group into Subdomains

Group capabilities with related goals, rules, and expertise. Name them in business language.

### Step 4: Determine Strategic Differentiation

For each subdomain, ask whether it creates advantage, holds proprietary know-how, impacts customers, and has suitable standard solutions.

### Step 5: Classify Core/Supporting/Generic

Record the category, rationale, assumptions, and confidence level. If information is insufficient, mark “undetermined” rather than forcing a classification.

### Step 6: Define Investment Direction

Decide which parts need specialized teams and deep models, which parts use standard solutions, and which parts need custom workflows kept simple.

### Step 7: Identify Owners and Preliminary Bounded Contexts

Assign responsible teams and propose model boundaries. Validate against language, invariants, data ownership, and integration relationships.

### Step 8: Review Against Strategy

Domain owners/product leadership confirm that classifications reflect real strategy, not technical preferences.

## 17. Integrated Output Documentation Set

After both workshops, the team should have a concise, interconnected set of documents:

| Artifact | Content | Suggested Owner |
| --- | --- | --- |
| Domain overview | Goals, customers, scope | Product/domain owner |
| Subdomain map | Problem areas and relationships | Domain analyst + experts |
| Subdomain classification | Core/Supporting/Generic and rationale | Business/domain leadership |
| Context map | Bounded Contexts and integration relationships | Architecture/domain teams |
| Ubiquitous Language glossary | Terms and definitions by context | Owning team + domain expert |
| Open questions | Unconfirmed assumptions | Facilitator/owner |
| Decision log/ADR | Decisions and trade-offs | Authorized decision-maker |
| Example/test catalog | Illustrative scenarios and rules | Developer + domain expert |

### 17.1. Link Instead of Duplicate

The glossary, context map, and ADRs can live in separate documents, but they should link to one another. Avoid copying the same definition into multiple places and letting them drift apart.

### 17.2. Documentation Must Reflect the Current Model

When a term or boundary changes, update the related code, tests, glossary, and contracts. Documentation must not remain merely an artifact of an old workshop.

## 18. Examples of Moving from Ambiguous to Precise Language

The phrases below frequently appear in discussions yet lack precision:

| Ambiguous Phrase | Clarifying Question | Potentially More Precise Expression |
| --- | --- | --- |
| Order is paid | Authorized or captured? | `PaymentAuthorized` or `PaymentCaptured` |
| Stock deducted | Reserved, picked, or shipped? | `StockReserved`, `ItemsPicked`, or `ShipmentDispatched` |
| Order done | Sales finished, payment finished, or delivery finished? | `OrderConfirmed`, `PaymentCaptured`, `DeliveryCompleted` |
| Valid customer | Valid to log in, buy on credit, or receive promotion? | `AccountVerified`, `EligibleForCredit`, `PromotionEligible` |
| Order cancelled | Cancelled before or after capture/delivery? | `OrderCancelled`, `PaymentRefundRequested`, `ReturnInitiated` |
| Final price | List price, post-promotion price, or collected amount? | `ListPrice`, `QuotedPrice`, `OrderTotal`, `CapturedAmount` |

English names are not mandatory in every organization. What matters is that chosen terms have clear meanings and are used consistently within the context. Code names may use English per project convention, while the glossary should explain them precisely in the language domain experts understand.

## 19. Validating Language and Classification with Scenarios

A glossary with definitions alone may not be enough. Test it with examples:

### Scenario A: Payment Is Authorized but Not Yet Captured

Ask:

- Does Sales consider the order paid?
- What state is Billing in?
- Can Shipping create a shipment?
- When the order is cancelled, do we void or refund?

If teams give different answers, clarify semantics and contracts.

### Scenario B: Stock Is Reserved, Then Customer Cancels Order

Ask:

- Who issues the release reservation command?
- Can a reservation expire automatically?
- Which event does Inventory record?
- When does Sales change Order status?

This scenario checks the boundary between Order and Reservation.

### Scenario C: Business Strategy Changes

If the organization shifts from general retail to competing on ultra-fast delivery, Inventory allocation or Delivery optimization may become Core. The team must revisit the classification rather than keeping old labels out of habit.

## 20. Evaluating Ubiquitous Language Quality

A Ubiquitous Language has high quality when:

- Domain experts and developers understand the exact same meaning when using a term.
- A term has a definition and examples in the right context.
- Closely related terms are clearly distinguished.
- Behavior names express business intent.
- Events express facts that have happened.
- States have clear meanings and transitions.
- Code, tests, APIs, and documentation do not contradict each other.
- Terms can evolve when new insights emerge.

You can use several check questions:

1. When reading a method name, does the domain expert understand the action?
2. When reading an event, does the consumer know which fact occurred?
3. Are there any fields/statuses that two teams interpret differently?
4. Is any word used for multiple distinct concepts?
5. Where can a newcomer find definitions and owners?

## 21. Evaluating Subdomain Classification Quality

Subdomain classification has high quality when:

- Subdomains describe meaningful problems/capabilities.
- Each subdomain has a relatively clear goal and scope.
- Core is justified by strategic advantage, not merely technical difficulty.
- Supporting and Generic are not neglected regarding reliability/risk.
- Classification rationales are documented.
- Owners and investment directions exist.
- Uncertain assumptions are flagged.
- Review triggers exist when strategy changes.

If every subdomain is marked Core, the team has not truly prioritized. If Generic is chosen only because a vendor exists, check whether the solution meets regulatory, integration, and risk requirements.

## 22. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Using one global glossary for all contexts | Forces distinct concepts into one definition | Maintain Ubiquitous Language per bounded context |
| Letting developers invent names without expert confirmation | Code uses inaccurate business terminology | Run workshops and validate with examples |
| Collecting only nouns | Misses behaviors, events, and rules | Record verbs, states, events, and policies too |
| Using commands and events interchangeably | Blurs requests with facts that occurred | Name commands as intent, events as facts |
| Treating Domain, Subdomain, and Bounded Context as identical | Wrong problem/solution space boundaries | Define domain, problem areas, and model boundaries separately |
| Splitting subdomains by screen or table | Decomposes by UI/storage instead of capability | Start from business capabilities and rules |
| Classifying Core by code complexity | Misallocated investment | Evaluate advantage, customer value, and strategy |
| Calling everything important Core | Loses ability to prioritize | Compare differentiation and market availability |
| Treating Generic as unimportant | Neglects security, reliability, and compliance | Use standard solutions while managing risk seriously |
| Forcing 1-to-1 subdomain–context mapping | Ignores ownership and real models | Validate via language, invariants, and integration |
| Failing to record assumptions and confidence | Temporary classifications treated as facts | Document rationale, owner, and review date |
| Creating a glossary and never updating it | Code and docs gradually drift apart | Tie language updates to model/contract changes |
| Using generic status names like DONE/PAID | Consumers misread business facts | Name according to specific semantics |

## 23. Integrated Practice Workflow

A team can follow this sequence to go from domain overview to Ubiquitous Language and subdomain classification.

### Step 1: Choose Domain and Goals

Briefly state who the organization serves, what value it creates, and what scope is under review.

### Step 2: Invite Domain Experts and Operations Staff

Select people who understand both routine rules and exceptions. Designate a facilitator and a scribe.

### Step 3: Walk Through Real Processes

Pick success, failure, and exception cases. Record events, commands, states, actors, and decisions.

### Step 4: Collect and Clarify Terminology

Record nouns, verbs, states, policies, and rules. Look for synonyms, homonyms, and ambiguous words.

### Step 5: Draft Context-Scoped Glossary

Define terms, examples, easily confused terms, and owners. Mark unresolved points.

### Step 6: List Business Capabilities

Identify capabilities required to create customer value and run operations.

### Step 7: Group into Subdomains

Group capabilities with related goals and expertise. Check boundaries against real rules and processes.

### Step 8: Classify Core/Supporting/Generic

Assess competitive advantage, customer value, proprietary know-how, market availability, and investment level.

### Step 9: Define Bounded Contexts and Owners

Propose model boundaries, responsible teams, public contracts, and related contexts.

### Step 10: Draw the Context Map

Document upstream/downstream, Published Language, ACLs, and orchestration/choreography relationships if needed.

### Step 11: Validate with Scenarios and Tests

Use real examples to test the glossary, policies, state transitions, and event semantics. Turn critical rules into tests.

### Step 12: Record Decisions and Investment Plan

Store classification rationales, assumptions, owners, build/buy/integrate directions, and review dates.

### Step 13: Maintain and Revisit

When strategy, markets, or processes change, update the subdomain map, glossary, context map, and model.

## 24. Practice Principles

When building Ubiquitous Language and classifying subdomains, remember:

- **Start from business goals.** Domains are understood through the problems and value an organization creates.
- **Discover through real scenarios.** Exceptions and decisions expose hidden rules.
- **Maintain Ubiquitous Language per context.** Do not force one word to mean the same thing everywhere.
- **Capture nouns, verbs, events, and states.** Models must express behavior, not just data.
- **Distinguish commands from events.** One requests action; the other records a fact.
- **Distinguish domain, subdomain, and bounded context.** Problem space and model boundary are two different lenses.
- **Decompose by capability and rules.** Do not split solely by screens, tables, or teams.
- **Classify Core by strategic advantage.** Technical complexity is not enough to conclude Core.
- **Invest appropriately in Supporting and Generic.** You do not have to build everything yourself, yet risk still requires management.
- **Do not force one-to-one mappings.** Determine contexts from language, invariants, ownership, and change patterns.
- **Record rationales and assumptions.** Classifications need justification and review dates.
- **Embed language into code, tests, and contracts.** A glossary cannot replace an executable model.
- **Link artifacts together.** Subdomain maps, context maps, glossaries, ADRs, and tests must reinforce each other.
- **Update as understanding evolves.** DDD is a continuous learning process.

Ubiquitous Language helps members speak the same meaning within each bounded context; subdomain classification helps the organization see which capabilities differentiate and warrant deep investment. When a team explores both alongside domain experts, clearly separates problem space from model boundaries, and validates with concrete examples, the result is more than documentation. It becomes the foundation for designing contexts, assigning ownership, choosing build/buy options, and focusing resources on strategically valuable capabilities.

## 25. Self-Check Questions

1. What is Ubiquitous Language, and why must it be maintained within a bounded context?
2. Distinguish Domain, Subdomain, and Bounded Context using an example you know.
3. Why can a word like Customer or Order have different meanings across contexts?
4. What techniques help elicit terms, behaviors, events, and invariants from domain experts?
5. Distinguish command, event, and state using an ordering example.
6. How do Core, Supporting, and Generic Subdomains differ in strategic role?
7. Why is technical complexity insufficient to conclude a subdomain is Core?
8. In what situations can one subdomain be implemented across multiple bounded contexts?
9. How do you determine when a subdomain can use a standard solution instead of custom development?
10. How do Published Language and Anti-Corruption Layers support relationships between contexts?
11. Which artifacts should be produced after workshops on Ubiquitous Language and subdomain classification?
12. How do you validate a glossary using scenarios and tests?
13. When business strategy changes, how should subdomain classifications be revisited?
14. Choose a real domain, build a glossary for at least one context, decompose the domain into subdomains, classify Core/Supporting/Generic, and propose bounded contexts along with a context map.

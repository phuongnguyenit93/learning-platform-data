# Why the Same Term Can Have Different Meanings Across Contexts

In an organization, multiple departments often use the same word to talk about their work. The word "customer" may appear in sales, customer support, accounting, and delivery. The word "product" may be used in merchandising catalogs, warehouse management, pricing, and warranty. Everyone understands the word based on their own experience, yet what they are referring to can differ in purpose, attributes, lifecycle, and rules.

Domain-Driven Design (DDD) treats this as a natural characteristic of a complex business domain. A term does not have to carry a single definition across the entire system. Within each **bounded context**, a term belongs to one model and its meaning is defined by the language, rules, and responsibilities of that context. The same word can mean something different in another context without making the model wrong, provided the boundaries and exchange mechanisms between contexts are made explicit.

This lesson explains why those differences arise, how to recognize them, how to model meanings per bounded context, and how to transfer information across contexts without losing business meaning.

## 1. A Bounded Context Defines the Scope of a Model

A large business domain usually contains multiple capabilities and departments with different goals. Trying to describe all of them using a single model forces the team to invent overly generic concepts packed with unrelated attributes and rules. The result is often a model that is hard to understand, hard to change, and inaccurate in reflecting how each department works.

A **bounded context** is the boundary within which a domain model and ubiquitous language are defined, used, and maintained consistently. Inside that boundary, the team can understand a term with a specific meaning, attaching corresponding behaviors and rules to it. When crossing the boundary into another context, the same term may be understood under a different model.

For example, an online retail business might have bounded contexts such as:

- **Sales:** manages sales opportunities, buyers, orders, and sales policies.
- **Catalog:** manages product descriptions, categorization, and how products are presented.
- **Warehouse:** manages inventory, storage locations, picking, and packing.
- **Billing/Payment:** manages receivables, transactions, invoices, and refunds.
- **Customer Support:** manages support requests, interaction history, and service commitments.

These contexts may all refer to the same customer or product, yet they do not necessarily need the same `Customer` or `Product` model. Each context selects the information and rules required to fulfill its own responsibilities.

A bounded context is not merely a package, a service, a database, or a group of people. It is a boundary of model and language. In a system, one bounded context may be deployed across one or more technical components; conversely, one application or database may contain multiple models as long as their language boundaries remain clearly defined.

## 2. Why Does the Same Word Have Multiple Meanings?

Differences in meaning usually stem from departments viewing the same real-world entity through different goals and responsibilities. Common reasons include:

### 2.1. Each Department Solves a Different Problem

A sales department needs to know who wants to buy, which products that person is interested in, and whether a deal can be closed. Accounting needs to know which legal entity holds the payment obligation, whether there is a credit limit, and what receivables remain open. Delivery needs to know who will receive the goods, at which address, and who can sign for delivery.

Three departments may all use the word "customer", yet their business questions differ. Consequently, the information deemed important and the applicable rules also differ.

### 2.2. Each Context Has Its Own Responsibilities and Decision Authority

The sales context may be responsible for confirming an order. The warehouse context is responsible for confirming picking and packing. The payment context is responsible for recording transactions and determining whether funds have been paid. No context should unilaterally make decisions on behalf of the context that owns those rules.

If contexts share a single model without clarifying ownership, a change in one department can inadvertently alter the behavior of another. Bounded context boundaries help identify which model owns which rules.

### 2.3. The Same Object Has Different Lifecycles

An object is viewed through a lifecycle tailored to the work of each context. In sales, an order might go through draft, confirmed, cancelled, or completed states. In the warehouse, a picking task might be pending, in progress, packed, or halted. Both lifecycles are related, yet they are not identical.

Forcing them into a single shared status such as `OrderStatus` leads teams to create mixed states like `WAITING_FOR_PICKING`, `PAYMENT_FAILED`, `RETURNED_TO_SENDER`, and `CANCELLED_BY_CUSTOMER`. These states may belong to completely different workflows and owners.

### 2.4. Different Rules and Invariants

In the sales context, a customer may be allowed to place an order when sales conditions are met. In the credit context, that same customer may be constrained by a credit balance limit. In the customer support context, staff can accept a ticket even if the customer has overdue invoices.

Each context protects the invariants needed for its responsibilities. Differences in rules cause the same term to represent different structures and behaviors.

### 2.5. Different Levels of Detail and Data Requirements

The product catalog needs display names, descriptions, images, and categories. The warehouse needs item codes, storage units, available quantities, and bin locations. Pricing needs price lists, applicability conditions, effective dates, and discount rules. No context needs all of the data from all other contexts just because they all talk about "product".

Choosing the right level of detail keeps models compact and focused. A context can use a reduced representation of a concept managed by another context.

## 3. Example: "Customer" Across Bounded Contexts

"Customer" is a familiar example because most enterprise systems have multiple departments interacting with customers. However, that does not mean every department needs to use the same customer model.

| Bounded context | What does "Customer" mean? | Key Information | Typical Rules or Behaviors |
| --- | --- | --- | --- |
| Sales | Person or organization participating in a purchase transaction | Needs, segment, sales terms, contact person | Are they eligible to create or confirm an order? |
| Payment | Party bearing payment obligation | Payment details, limits, balance, credit terms | Can a receivable or refund be recorded? |
| Delivery | Recipient or delivery destination | Recipient name, address, delivery instructions, time window | Can delivery be made to this address and recipient confirmed? |
| Customer Support | Party submitting requests and interacting with the organization | Contact history, support tickets, priority level | Which requests need to be accepted and handled first? |

In sales, a company can be the customer even though the contact placing the order is an employee. In delivery, the recipient may be a different individual. In payment, the legal entity responsible for paying may be a parent company. If the model only has a single `Customer` with one `name` field, the team will struggle to represent these relationships accurately.

A design might consist of separate models:

```text
Sales context
  Buyer
    - buyerId
    - salesSegment
    - salesEligibility

Payment context
  PayerAccount
    - payerAccountId
    - creditLimit
    - outstandingBalance

Delivery context
  Recipient
    - recipientName
    - deliveryAddress
    - deliveryInstructions

Support context
  SupportCustomer
    - supportCustomerId
    - contactHistory
    - supportPreferences
```

The names above are illustrative examples. An organization can choose different terms based on its actual language. What matters is that each model accurately expresses the responsibilities and rules of the context that owns it.

Models can reference a shared global customer code if the organization has an appropriate identification mechanism. However, holding a shared reference code does not mean they must share one entity, the same data structure, or the same lifecycle. Identifiers link information together; bounded contexts still determine the meaning of internal models.

## 4. Example: "Product" and "Order" Also Change by Context

### 4.1. Product in Catalog, Warehouse, and Pricing

In the catalog context, a product is something presented to buyers. The model cares about name, description, images, display attributes, and categorization. In the warehouse context, the managed unit may be an SKU or storage unit; what matters is quantity, location, and fulfillment availability. In the pricing context, a product is examined alongside price lists, currency, validity periods, and discount conditions.

| Context | Understanding of "Product" | Questions the Model Must Answer |
| --- | --- | --- |
| Catalog | Product presented to buyers | What name, description, and display attributes does the product have? |
| Warehouse | Goods or SKU requiring physical management | How many units remain, where are they located, and can they be picked? |
| Pricing | Subject to which a pricing policy applies | Which price is valid for this customer and time? |
| Warranty | Sold product or device requiring support | Is it covered under warranty and still within the warranty period? |

One catalog product can have multiple SKUs, and one SKU can have multiple batches in the warehouse. Selling prices can vary over time or by customer segment. If all these concepts are merged into a single `Product`, the model easily becomes bloated and hard to protect rules around.

### 4.2. Order in Sales and Warehouse

In the sales context, `Order` represents a customer's purchase commitment and rules regarding pricing, discounts, confirmation, or cancellation. In the warehouse context, the main job is picking, packing, and handing over goods. The warehouse may manage a `PickingTask` or `FulfillmentOrder` with its own statuses.

One sales order can generate multiple picking tasks if goods reside in multiple warehouses. One picking task might contain only a subset of the order's line items. When the warehouse confirms packing is complete, it does not necessarily mean the sales order is finished. Both contexts must exchange status through explicit contracts.

For example, when sales emits the `OrderConfirmed` event, the warehouse can create a picking task. When the warehouse emits `PickingCompleted`, sales or delivery coordination can continue the workflow. Each context uses terms reflecting its own responsibilities.

## 5. Different Meanings Across Contexts Are Not a Contradiction

When the same word has multiple meanings, newcomers often assume the organization needs to pick one "correct" definition and force every department to use it. This mindset overlooks the fact that each department may be solving a different problem.

Distinguish between two situations:

- **Ambiguity within a single context:** the same group uses the word "order" sometimes for a purchase commitment and other times for a picking slip without clear conventions. This is a problem to fix because the model and language inside the same boundary lack consistency.
- **Intentional difference between contexts:** sales uses "order" for a purchase commitment, while the warehouse uses "picking task" for internal work. Both models may relate to the same transaction, yet each model answers a different question. This is a valid difference if explicitly defined and integrated.

Therefore, the question to ask is not "Does this word have a single correct meaning?", but rather "In which context, who uses this word, to describe what, and under which rules?".

Difference also does not mean every context must invent completely different names. Two contexts can use the same word if the meaning fits in each place. What must be avoided is assuming that identical names prove identical models, or that different names prove two concepts are unrelated.

## 6. Ubiquitous Language Is Maintained Within Each Bounded Context

**Ubiquitous Language** is the language shared by domain experts and the development team within a bounded context. It appears in conversations, documentation, examples, models, class names, methods, events, and tests.

Ubiquitous Language is scoped. A term agreed upon in the sales context does not automatically become the standard definition for the warehouse context. Each context can maintain its own glossary recording:

- The canonical term and its definition in the context.
- Aliases or legacy names still encountered in documents and data.
- Terms easily confused with the current concept.
- Related rules, states, and behaviors.
- Corresponding terms in other contexts, if any.
- The person or role responsible for confirming the meaning.

For example, the word "customer" may be recorded in the sales context glossary as "person or organization participating in a purchase transaction". In the payment context, this word may be replaced by "payer" if that term expresses legal and financial responsibilities more accurately.

Documenting differences helps new members understand that the models serve different goals. It also helps teams avoid accidentally reusing a definition where it no longer holds true.

## 7. How Do Contexts Communicate with Each Other?

Each bounded context owns its internal model and rules. Nevertheless, enterprise workflows often span multiple contexts. Sales needs the warehouse to execute picking; the warehouse needs to know which order lines to prepare; payment needs to know about monetary obligations incurred; customer support needs to know transaction processing history.

To coordinate, contexts need an integration contract. This contract defines what information is sent, what it means, when it is sent, and how to handle changes or invalid data.

### 7.1. Communicating via Business Events

One context can publish an event describing something that happened in its model. Another context consumes the event and translates it into an action or concept suitable for its internal model.

```text
Sales context                    Warehouse context
--------------                    -----------------
OrderConfirmed  --------------->  CreatePickingTask
                                  (create picking task)

PickingCompleted <-------------  PickingCompleted
                                  (picking completed)
```

Event names and payloads must have clear meaning in the contract. The receiving context should not assume a `status` field has the same meaning as a similarly named field in the sending context. Where needed, the receiving context uses a translator to interpret the information in its own language.

### 7.2. Translating Models at the Boundary

A context can translate data from an external contract into its internal model. For example, an `OrderConfirmed` event from sales can be mapped to a `PickingTask` in the warehouse. The warehouse stores a reference code to the sales order for traceability, while picking rules remain part of the warehouse model.

When an external system has a complex model or one ill-suited to internal language, the team can use an **Anti-Corruption Layer (ACL)** to translate data and meaning. This layer protects the receiving context's model from depending directly on the sending context's structure and terminology.

Not every integration requires a dedicated anti-corruption layer. For small and stable contracts, a simple adapter or mapper may suffice. Translation structures should be proportional to the degree of divergence and risk between the two models.

### 7.3. Context Maps Clarify Relationships Between Models

A **Context Map** describes bounded contexts and the relationships between them. It helps teams see which context provides information, which consumes it, where dependencies lie, and how both sides coordinate.

A context map does not merely draw boxes and arrows. The team must clarify contracts, decision authority, and how language is translated. Relationship patterns such as Customer-Supplier, Conformist, Published Language, Shared Kernel, or Anti-Corruption Layer help describe common collaboration styles. Choosing a pattern depends on control, negotiation power, and each side's need to protect its model.

For example, if the sales context publishes events in a stable language, the warehouse context can consume the published contract and map it to the warehouse model. If the receiving context must conform to an external vendor's model, the team needs to consider how to protect internal language from unwanted changes or unsuitable concepts.

## 8. How to Discover and Decide Meanings by Context

When a term appears across multiple departments, the team can use the following process to determine whether it represents different concepts.

### Step 1: Collect Real-World Usage

Record words used in meetings, forms, reports, APIs, and operational procedures. Note who uses them, in which department, in which situation, and what decision is being made.

Do not start by imposing a unified definition. Keep the original phrasing to uncover real-world differences.

### Step 2: Ask About Goals and Responsibilities

For each usage, ask: "What is this department trying to accomplish?", "Who is accountable for the outcome?", and "What decision needs to be made?". If goals and responsibilities differ, the model may require separate concepts.

### Step 3: Compare Information, Behavior, and Lifecycle

Create a table comparing required attributes, behaviors, states, rules, and events. Pay special attention to cases where one context would have to change its model when another context changes.

If two models only differ in a few presentation fields while sharing the same goal, identity, and rules, splitting may not be necessary yet. If they have separate lifecycles and invariants, that is strong evidence of distinct models.

### Step 4: Define Bounded Context Boundaries

The team identifies where a consistent language and model are required. Boundaries should be based on business capabilities, responsibilities, rules, and how work is organized. Do not split contexts simply because two teams have two databases, and do not merge them simply because they share one database table.

### Step 5: Align Terminology Within Each Context

Domain experts confirm definitions and usage. The development team brings those terms into models, source code, and tests. If the same word is used with two meanings inside one context, choose a clearer name or establish conventions to eliminate ambiguity.

### Step 6: Define Contracts Between Contexts

Determine what information needs to be shared, which context owns the authoritative source, which events or APIs are used, and how translation to the receiving model works. Avoid sharing internal entities or structures directly when two contexts have different models.

### Step 7: Validate with Real-World Scenarios

Pick normal cases and exceptions to test definitions. For example, the same customer ordering for someone else to receive, one legal entity paying for multiple buying units, or one product having multiple SKUs. If the model cannot explain the scenario, the team needs to revisit definitions or boundaries.

### Step 8: Maintain as the Business Evolves

When departmental responsibilities, workflows, or policies change, the team reviews models and inter-context contracts. A word may change meaning over time; glossaries, integration documentation, source code, and tests must be kept in sync.

## 9. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Trying to find one definition for every department | Model becomes overly generic and fails to protect specific rules | Define terms within each bounded context |
| Using one shared entity for every context | Unrelated attributes and behaviors get mixed together | Build separate models by responsibility; use IDs or contracts to link when needed |
| Assuming identical names mean identical concepts | Ignores differences in lifecycle, goals, and rules | Compare behaviors, invariants, and usage context |
| Assuming different names always mean unrelated concepts | Creates duplicate models and unnecessary translation | Check purpose and rules before splitting |
| Sharing internal structures directly over APIs | Changes in one context ripple into another | Publish clear contracts and translate at boundaries |
| Using one status field for multiple workflows | Ambiguous statuses and invalid state transitions | Let each context own the lifecycle of its own model |
| Not documenting language differences | New members and integration teams misuse terms | Maintain per-context glossaries and a context map |
| Splitting contexts solely by org chart or infrastructure | Technical boundaries fail to reflect model boundaries | Base boundaries on capabilities, rules, and business responsibilities |

A shared model can be useful when parties genuinely share the same concept and jointly take responsibility for maintaining it. However, reuse should stem from alignment on meaning and rules, not merely from a desire to avoid writing duplicate code.

## 10. Practical Principles

When working with terms that appear across multiple contexts, teams should keep these principles in mind:

- **Meaning is always tied to context.** Ask who is using the word, in which workflow, and to make what decision.
- **Each bounded context owns its model.** The context decides which attributes, behaviors, and invariants are necessary for its responsibilities.
- **Ubiquitous language is scoped.** Align terminology within the respective context; note differences when the same word appears elsewhere.
- **Same name does not prove same model.** Check goals, lifecycle, behavior, and rules before sharing structures.
- **Different names do not automatically require two models.** Verify whether they truly represent different concepts.
- **Keep data and rule ownership clear.** Whichever context is responsible for a decision protects the corresponding rules.
- **Integrate with meaningful contracts.** Share necessary information and translate at boundaries; avoid letting contexts depend on each other's internal details.
- **Validate with scenarios.** Use examples and counterexamples to confirm each definition fits real work.
- **Update as understanding evolves.** Models and ubiquitous language must grow alongside the business.

In DDD, having the same term carry different meanings across bounded contexts is predictable in a complex domain. By defining model boundaries, clarifying each context's goals and rules, and defining exchange contracts between them, teams can keep language clear while coordinating the entire system.

## 11. Self-Check Questions

1. What does a bounded context define in DDD, and why is it not merely a service or database?
2. Name at least three reasons why the same term can carry different meanings across departments.
3. Why might "customer" in sales, payment, and delivery need separate models?
4. Distinguish ambiguity within a single bounded context from intentional differences between two bounded contexts.
5. Why can two contexts reference the same customer code yet still maintain separate entities and lifecycles?
6. Explain the difference between "product" in catalog and "product" in warehouse.
7. When a sales order is confirmed, why might the warehouse create a `PickingTask` instead of sharing the `Order` entity?
8. What information and relationships between bounded contexts does a context map help clarify?
9. How does an Anti-Corruption Layer help protect the receiving context's model?
10. Pick a term used by multiple departments in an organization, describe its meaning in at least two contexts, and propose an appropriate exchange contract.

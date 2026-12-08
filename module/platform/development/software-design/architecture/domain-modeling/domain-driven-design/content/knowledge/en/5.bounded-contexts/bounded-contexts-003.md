# Defining Boundaries by Language, Rules, Data, and Responsibilities

In Domain-Driven Design (DDD), a **Bounded Context** is the boundary within which a domain model and the language used to express it have consistent meaning. Defining boundaries accurately helps development teams know which term is used with which meaning, which rules must be protected together, which data belongs under which part's authority, and who is accountable for business outcomes.

There is no mechanical formula for dividing a system into Bounded Contexts. A practical approach is to observe four dimensions simultaneously:

1. **Language:** Do terms share the same meaning and usage?
2. **Rules:** Do policies, lifecycles, and validity conditions belong to the same model?
3. **Data:** Which part is the authoritative source for creating and modifying data?
4. **Responsibilities:** Which business capabilities and outcomes need to be managed as a cohesive scope?

These four dimensions complement one another. Looking only at table names, class structures, or org charts often leads to wrong boundaries. You need to examine them in real business scenarios, then verify whether the proposed models express behaviors and cross-part coordination well.

## 1. What Problem Does Bounded Context Solve?

In an enterprise, the same term can carry different meanings depending on the department and usage purpose. For example, the word `Customer` may refer to:

- The buyer and details needed for placing orders in Sales.
- The invoice recipient, tax ID, and payment terms in Billing.
- The person submitting support tickets and interaction history in Customer Support.

If all meanings are combined into a global `Customer` model, the class easily accumulates attributes and rules from multiple departments. A change in Billing can affect Sales even though the two sides only share a small subset of information. Teams also struggle to agree on a single definition because each side is solving a different problem.

Bounded Context allows each scope to have a model and Ubiquitous Language tailored to its responsibilities. A term can be used across multiple contexts, while its meaning, attributes, and rules are defined within each context.

```mermaid
flowchart LR
    subgraph SALES["Sales Context"]
        S1["Customer<br/>purchasing profile"]
        S2["Place Order"]
    end
    subgraph BILLING["Billing Context"]
        B1["BillToParty<br/>invoicing details"]
        B2["Issue Invoice"]
    end
    subgraph SUPPORT["Support Context"]
        C1["CustomerProfile<br/>support history"]
        C2["Handle Support Case"]
    end
    S2 -->|"placed order details"| B2
    S1 -.->|"required contact details"| C1
```

Each context can have its own representation while still exchanging information with other contexts via defined contracts. Bounded Context limits the semantic scope of a model; it does not prevent parts of the enterprise from collaborating.

### 1.1. Bounded Context and Subdomain Are Not the Same Concept

A **Subdomain** describes a part of the business problem space in the enterprise world. A **Bounded Context** describes the boundary of the software model and language used to solve part of that problem.

The two concepts are related but do not necessarily correspond one-to-one:

- One Subdomain can be modeled across multiple Bounded Contexts when it contains models or responsibilities that need separation.
- One Bounded Context can support one or multiple related business capabilities.
- Subdomain decomposition helps understand the problem structure; Bounded Context division defines where a model is valid.

For example, the sales Subdomain might include product cataloging, ordering, and promotion management. The team might decide Product Catalog and Ordering are two Bounded Contexts because their product representations, applicable rules, and data lifecycles differ. This is a business-driven modeling decision, not a mandatory rule that every Subdomain must have its own single context.

### 1.2. Model Boundaries Are Not Automatically Deployment Boundaries

Bounded Context is not synonymous with microservice, database, Java module, or a staff team. Those elements can be organized to align with contexts, but they are separate architectural and organizational decisions.

A Bounded Context can live inside a modular monolith application. Multiple contexts can also be deployed within the same physical database if model and data ownership remain clear. When independent deployment is needed, a context can become a service. What matters is that models and contracts between scopes are defined before choosing packaging.

## 2. Four Dimensions for Identifying Boundaries

### 2.1. Language: Do Terms Share the Same Meaning?

Collect words experts commonly use in conversations, workflows, and real-world scenarios. For each term, clarify:

- Which object, role, state, or action does it refer to?
- Who uses this term and in which activity?
- Does it have the same definition across departments?
- Are the important attributes and classifications the same?
- Are there identical words expressing two different concepts?

For example, `Product` in Product Catalog may be an item presented for customers to search, with display name, description, images, and category. In Inventory, the object to manage may be `StockKeepingUnit` or `StockItem`, focusing on item code, warehouse, sellable quantity, and reserved quantity.

Two contexts can use the same product code for cross-referencing without sharing a single `Product` class. One side cares about how the product is presented; the other cares about how stock quantities are managed.

Signs to consider splitting contexts:

- One word is used with two different definitions.
- Statuses have the same name but different meanings or transition conditions.
- One group needs attributes that another group does not use or interprets differently.
- A term constantly needs re-explanation whenever departments communicate.

Differences in wording are a signal to investigate, not the sole reason to split. Two teams might use different words for the same concept out of habit; in that case, align the language instead of creating another context.

### 2.2. Rules: Do Validity Conditions and Lifecycles Share the Same Model?

Language shows how parties name things; rules show when things are allowed to happen. Two parts may share a noun yet have different policies and invariants.

Investigate:

- Conditions to create, modify, confirm, or cancel objects.
- Valid states and transitions in the lifecycle.
- Invariants that must always hold true.
- Policies for calculation, categorization, approval, and exceptions.
- Which operations must be kept consistent within the same transaction.

Example with orders:

| Business Scope | Typical Rules |
|---|---|
| Ordering | Order must have at least one line item before placement; shipped orders cannot be cancelled via standard flow |
| Payment | A collection request must reference a valid payment; total captured amount must not exceed remaining due |
| Inventory | Reservable quantity must not exceed available stock; a reservation has an expiration time |
| Shipping | Create a shipment only when required delivery details exist; delivery status follows carrier milestones |

These rules may relate to the same order, yet they do not necessarily belong to one model. Ordering is responsible for valid order placement. Payment is responsible for transaction status and limits. Inventory is responsible for stock quantities. Shipping is responsible for the delivery process.

An important way to recognize boundaries is examining **which rules must be protected together**. If an action needs to update multiple pieces of data to uphold the invariants of the same model, that may indicate they belong to the same consistency boundary. If parts can change independently and coordinate via events or workflows, they may belong to separate contexts.

Distinguish Bounded Context from Aggregate. A Bounded Context bounds where a model and language are valid. An Aggregate defines a cluster of objects and a transactional consistency boundary inside a model. A context typically contains multiple Aggregates; do not create one context per Aggregate.

### 2.3. Data: Who Owns the Authoritative Data Source?

Data is an important signal because it shows which part is responsible for creating, validating, and maintaining business truth. For each type of data, ask:

- Who creates the data and who is allowed to modify it?
- Which system or context is the authoritative source?
- Who decides whether the data is valid?
- Where does the data lifecycle begin and end?
- What do other parts need this data for?
- Are there specific requirements for security, retention, or audit history?

Example:

| Data | Owning Context | Other Contexts That May Need It |
|---|---|---|
| Order contents, placement status | Ordering | Payment, Inventory, Shipping |
| Transactions, authorizations, and refunds | Payment | Ordering, Customer Support |
| Available quantities and reservations | Inventory | Ordering, Product Catalog |
| Shipments, tracking numbers, and delivery status | Shipping | Ordering, Customer Support |
| Display name, description, and product category | Product Catalog | Ordering, Search |

"Owning" means the context is responsible for maintaining the meaning and correctness of the data. It does not mean the data may only exist in one place. Other contexts can store copies, projections, or read models for querying, provided they know where the source data comes from and how copies are updated.

For example, Ordering can store product name and price at the time the customer places the order to preserve order contents. Product Catalog still owns current product descriptions. The two values serve different purposes: the snapshot in the order reflects a transaction that occurred, while Catalog reflects currently published product information.

Do not divide Bounded Contexts just by looking at database tables. One table can contain data from multiple business concepts; multiple tables can serve one model. Dividing schemas or databases should follow decisions on ownership and model boundaries.

### 2.4. Responsibilities: Which Scope Is Accountable for Which Outcome?

Responsibility describes the business capability that a scope must fulfill. Express responsibilities in terms of meaningful business outcomes, such as:

- Ordering is responsible for accepting and managing the order lifecycle.
- Payment is responsible for executing and tracking monetary transactions.
- Inventory is responsible for knowing available stock and managing reservations.
- Shipping is responsible for getting goods to the delivery address and updating delivery progress.

A clear responsibility usually has:

- An articulable business goal.
- Decisions and rules belonging to that scope.
- Data that must be owned to make decisions.
- Behaviors the scope provides to other parties.
- An identifiable point of accountability for maintaining the model.

Pay attention to **decision authority**. If Ordering is allowed to place orders while Inventory holds the authority to decide how much stock can be reserved, Ordering should not update inventory counts itself. It sends a reservation request and waits for the result from Inventory.

Good boundaries allow a team to change the model within its area of responsibility without needing to coordinate edits across every remaining part. However, do not force boundaries to mirror current departmental org charts. Organizational structures can change; models need to reflect more durable business capabilities and rules.

## 3. Combining the Four Dimensions to Propose Bounded Contexts

The four dimensions are not four independent steps, but four lenses for testing the same boundary hypothesis.

```mermaid
flowchart TD
    A["Observe real business workflows"] --> B["Collect terms and meanings"]
    A --> C["Identify rules and lifecycles"]
    A --> D["Map data and ownership"]
    A --> E["Define capabilities and responsibilities"]
    B --> F["Propose Bounded Context boundaries"]
    C --> F
    D --> F
    E --> F
    F --> G["Test scenarios and dependencies"]
    G --> H{"Are models consistent and responsibilities clear?"}
    H -->|Yes| I["Document contexts and integration contracts"]
    H -->|Not yet| J["Adjust terms, rules, or boundaries"]
    J --> B
    J --> C
    J --> D
    J --> E
```

A reliable boundary usually has the following traits:

- Terms inside the context have clear and consistent definitions.
- Core rules can be expressed without constantly borrowing another context's model.
- It is clear which data the context is responsible for maintaining.
- The responsibilities and decisions owned by the context can be described clearly.
- Frequent changes inside the context do not force other contexts to modify their internal models.
- Outbound dependencies can be expressed via defined contracts and integration mechanisms.

If a boundary only makes sense from one dimension while contradicting the others, reconsider it. For instance, two departments using different words while following the same policy, sharing one lifecycle, and having no need to change independently; creating two contexts may just increase translation overhead.

## 4. Practical Example: Defining Contexts for an E-Commerce System

Suppose an e-commerce platform enables customers to find products, place orders, pay, reserve stock, and ship orders. Initially, the development team may see nouns like `Customer`, `Product`, `Order`, `Payment`, `Stock`, and `Shipment`.

Relying only on nouns makes it easy to create one large model with tightly coupled classes. Let us apply the four dimensions to find boundaries.

### 4.1. Collect Language and Behaviors

Experts describe several actions:

- Merchandising **publishes** products to the catalog.
- Customers **place** orders.
- Payment **authorizes** or **captures** payments.
- Inventory **reserves** or **releases** stock.
- Shipping **dispatches** and **delivers** shipments.

These verbs indicate that different parts of the business are making separate decisions. They also suggest that a single generic concept like `Order` should not decide everything from payment to stock reservation and delivery.

### 4.2. Identify Rules and Ownership

| Proposed Context | Language and Model | Rules and Responsibilities | Owned Data |
|---|---|---|---|
| Product Catalog | Product, Category, PublishedProduct | Manage product details and publication status | Name, description, images, categories |
| Ordering | Order, OrderLine, PlaceOrder | Validate order contents and lifecycle | Orders, order lines, price snapshot at placement |
| Payment | Payment, Authorization, Capture, Refund | Manage authorization, capture, and refunds | Transactions and payment statuses |
| Inventory | StockItem, Reservation, AvailableQuantity | Manage available quantity and reservation expiration | Quantities, warehouse locations, reservations |
| Shipping | Shipment, Parcel, Delivery | Build shipments and track shipping status | Tracking codes, shipments, delivery progress |

This table is an initial hypothesis. The team needs to confirm with experts that the terms, policies, and responsibilities actually exist as described. For instance, one business might merge Product Catalog and Merchandising if they share one model and owning team; another business might separate them when policies and lifecycles diverge clearly.

### 4.3. Draw Boundaries and Exchange Contracts

```mermaid
flowchart LR
    PC["Product Catalog<br/>Product Published"]
    O["Ordering<br/>Order Placed"]
    I["Inventory<br/>Stock Reserved"]
    P["Payment<br/>Payment Authorized"]
    S["Shipping<br/>Shipment Dispatched"]
    PC -->|"Product information"| O
    O -->|"OrderPlaced"| I
    O -->|"OrderPlaced"| P
    I -->|"StockReserved / StockUnavailable"| O
    P -->|"PaymentAuthorized / PaymentFailed"| O
    O -->|"ReadyToShip"| S
    S -->|"ShipmentDispatched / Delivered"| O
```

The diagram shows each context publishing the necessary information so another part can continue its work. Ordering can emit `OrderPlaced`; Inventory processes the reservation request and returns the result; Payment executes payment policies; Shipping receives required info once the order is eligible to ship.

The messages above are only illustrative names for integration contracts. In real implementation, you must define payloads, identifiers, versions, emission timing, duplicate handling, and error states. In particular, do not assume contexts update successfully within a single database transaction.

### 4.4. Do Not Share Entities Just Because of a Shared Noun

Ordering and Payment may both mention an order, yet they need different models. Payment typically only needs an order reference ID, the amount to process, and transaction details. It does not need to own the entire product list, shipping address, or order modification rules.

Illustrative example:

```java
// Ordering Context
public record OrderId(String value) {}

public class Order {
    private final OrderId id;
    private OrderStatus status;
    private final List<OrderLine> lines;

    public OrderId id() {
        return id;
    }

    public boolean isPlaced() {
        return status == OrderStatus.PLACED;
    }
}
```

```java
// Payment Context
public record PaymentId(String value) {}

public class Payment {
    private final PaymentId id;
    private final String orderReference;
    private final Money amount;
    private PaymentStatus status;

    public void authorize() {
        if (status != PaymentStatus.PENDING) {
            throw new IllegalStateException(
                "Only a pending payment can be authorized"
            );
        }
        // Invoke or coordinate authorization policy according to the Payment model.
    }
}
```

The two models can relate through `OrderId` or a reference code exchanged via contract. Payment does not need to import Ordering's `Order` entity. In real code, identifier types and integration DTOs should be explicitly designed per contract; the example above simply illustrates the principle of model independence.

## 5. Practical Workflow for Identifying Boundaries

You can apply the following workflow to a specific business flow. Iterate and refine your hypothesis as more information emerges.

### Step 1: Pick a Meaningful Business Flow

Choose a flow with a clear goal, such as placing an order, processing a refund, or accepting a warranty claim. Do not start by splitting the whole system along existing technical modules.

Record actors, starting point, expected outcome, and key exception branches.

### Step 2: Collect Nouns, Verbs, and States

Record terms used by experts. For each noun, describe its meaning; for each verb, note actor, conditions, and outcome; for each state, identify the event or action that transitions the object into that state.

Example:

| Term | Meaning in Workflow | Questions to Confirm |
|---|---|---|
| Order | Request submitted by customer to purchase goods | When does an order take effect? |
| Place order | Action of placing an order | Which conditions must be satisfied? |
| Reserve stock | Hold stock quantity for an order | Does a reservation expire? |
| Authorize payment | Confirm ability to collect funds | How does it differ from capture? |
| Shipment | Batch of goods handed over to carrier | Who creates it and who updates its status? |

### Step 3: Group Rules That Share the Same Context

List invariants, policies, and lifecycles. Group rules that must be understood and changed together. Mark rules that relate only via outcomes or exchanged data.

If an operation frequently needs to inspect and modify multiple objects to protect the same invariant, that may indicate the objects belong to the same model or Aggregate. If the operation only coordinates multiple independent policies, an application process or business workflow coordinating contexts may be needed.

### Step 4: Map Data and Decision Authority

For each data type, identify where it is created, where it is modified, and where valid decisions are made. Distinguish authoritative data sources from copies serving reads or reporting.

If two contexts both update the same business fact without authority rules, the boundary is unclear. Agree on one owner and define how other parts send requests or receive updates.

### Step 5: Group Responsibilities into Meaningful Scopes

Write each group's responsibility in the form "accountable for which outcome?". Avoid scope names that only describe technology like `DatabaseModule`, `RESTLayer`, or `CommonService`.

A context should have a scope clear enough that the team can answer: what does it decide, what data does it own, what behaviors does it provide, and who must it coordinate with?

### Step 6: Propose Boundaries and Test with Scenarios

Draw the proposed contexts. Then take several real-world scenarios to test:

- When a rule changes, which context is responsible?
- Is a term understood consistently inside each context?
- Does data have a clear owning source?
- Does one context need to know internal model details of another context?
- When one context is temporarily unavailable, how should the rest handle it?
- Are two contexts being split solely because of different names or technologies?

If these cannot be answered, adjust boundaries or clarify rules further.

### Step 7: Define Integration Contracts and Document the Context Map

For each relationship between two contexts, record provider, consumer, data or events exchanged, and how models are translated. APIs, messages, events, or an appropriate synchronization mechanism can be used.

If an external model does not match internal language, consider an Anti-Corruption Layer (ACL) for translation. Do not let domain classes of one context depend directly on domain classes of another.

### Step 8: Validate Through Implementation and Adjust

Use an end-to-end flow to verify whether boundaries keep models clear and independently changeable. Watch for places requiring cross-data access, sharing domain classes, or modifying multiple contexts just because one internal rule changed.

Bounded Context boundaries are the result of discovery. They can change as the business gains deeper understanding of the domain or when responsibilities and strategies change.

## 6. When to Split, Merge, or Keep Contexts Unchanged?

### 6.1. Signs to Consider Splitting

Consider splitting when multiple signals appear together:

- Central terms carry different meanings and cannot be unified into one useful definition.
- Rules and lifecycles change for different business reasons.
- Data has different owners and decision authorities.
- One team needs to change its model frequently without impacting other teams.
- A shared model contains many conditional branches just to serve different departments.
- Integrations can be described by clear contracts instead of sharing internal structures.

### 6.2. Signs to Merge or Not Split Yet

Some proposed contexts may be split too small:

- Two parts use the same language, same rules, and same lifecycle.
- They always have to change together to ensure a business outcome.
- The boundary creates multiple integration contracts without delivering ownership or independent changeability.
- Differences are merely code organization, framework, or database choices.
- There is no clear business reason to maintain two separate models.

There is no need to split a context just because it has many classes or tables. Source code inside a context can be organized into appropriate packages, modules, or Aggregates.

### 6.3. Watch Out for Contexts That Are Too Large

An overly large context often shows signs such as:

- Language contains many overlapping terms.
- One class or service serves multiple workflows with different policies.
- Small changes by one team impact many unrelated parts.
- Ownership of data and decisions is unclear.
- Teams frequently argue over the definition of the same term.

Look for sub-models and responsibilities that can be separated. However, inspect business relationships before splitting to avoid turning one large context into many small but tightly coupled contexts.

### 6.4. Watch Out for Contexts That Are Too Small

An overly small context can create:

- Excessive communication and data translation.
- Many hard-to-maintain contracts.
- A simple workflow having to traverse multiple contexts.
- Lack of ability to make autonomous decisions or own meaningful data.
- Changes always requiring simultaneous deployments across multiple places.

If a boundary only increases coordination overhead without clarifying the model, consider merging.

## 7. Common Mistakes When Defining Boundaries

**Splitting contexts by database tables.** Table structures do not define business meaning on their own. Start from language, rules, and data ownership.

**Splitting contexts mechanically by department.** One department may oversee multiple capabilities; multiple departments may also participate in one capability. Identify business responsibilities first.

**Sharing one model because parties share a noun.** `Customer`, `Product`, or `Order` may carry different meanings. Compare attributes, behaviors, lifecycles, and rules before deciding to share.

**Splitting contexts solely due to different technologies.** Two parts using different databases or frameworks do not necessarily need two business models. Technology is an implementation factor, not the sole basis for defining a Bounded Context.

**Letting multiple contexts own the same data.** Without clarity on who holds decision authority, data can conflict. Identify the authoritative source and how copies are updated.

**Confusing context with Aggregate.** A context can contain multiple Aggregates. An Aggregate protects invariants within a smaller consistency boundary; a context protects the consistency of a model and language.

**Splitting into microservices too early.** Deployment separation adds communication, monitoring, deployment, and error-handling overhead. Validate model boundaries first, then pick an appropriate deployment approach.

**Failing to define contracts between contexts.** If parts still directly access each other's domain classes or database tables, boundaries exist only on diagrams. Define appropriate APIs, messages, events, or ACLs.

## 8. Bounded Context Evaluation Checklist

Use the following questions when reviewing a proposed boundary.

**Language**

- Do central terms have clear definitions inside the context?
- Have identical words with different meanings been distinguished?
- Are behaviors expressed using meaningful business verbs?
- Can the context's language be confirmed by domain experts?

**Rules**

- Are core invariants and policies identified?
- Who is responsible for deciding whether an action is valid?
- Are states and transitions clear?
- Are rules that need to be consistent together placed in the appropriate model?

**Data**

- Which context owns the authoritative data source?
- Who is allowed to create and modify data?
- Where are copies and read models updated from?
- Is there any place where multiple contexts write to the same business fact?

**Responsibilities and Integration**

- Which business outcomes is the context accountable for?
- Are decision authority and accountability clear?
- Through which contracts do other contexts interact?
- Is an ACL needed to protect internal language?
- Can changes in one context be contained within a reasonable scope?

**Boundary Suitability**

- Are boundaries based on business domain rather than technical structures?
- Are there too many small contexts forced to coordinate tightly?
- Is one overly large context bundling multiple different models?
- Can the boundaries be validated through a real business flow?

## 9. Conclusion

Defining Bounded Contexts is the process of finding where a business model can maintain consistent language, rules, data, and responsibilities. Language reveals differences in meaning; rules show which decisions need protection; data shows where the source of truth belongs; responsibilities clarify which scope is accountable for business outcomes.

Start from real workflows, gather terms and behaviors, clarify invariants, establish data ownership, and then group related capabilities into meaningful scopes. Next, test boundaries using end-to-end scenarios and integration contracts. A good Bounded Context makes the model easy to understand within its scope while enabling other parts to collaborate without depending on each other's internal details.

# Customer–Supplier: Negotiating Needs Between Provider and Consumer

In Domain-Driven Design (DDD), **Customer–Supplier** is a relationship type between two Bounded Contexts in which one side provides capabilities, data, or a model for the other side to use. The providing side is called **upstream (Supplier)**; the using side is **downstream (Customer)**. The key aspect of this relationship is that both sides have a dependency and need to coordinate so that the consumer's needs are considered in the provider's plans, contracts, and changes.

The name Customer here refers solely to the role of a context consuming the output of another context, not necessarily a retail customer purchasing the business's products. Similarly, Supplier does not necessarily mean an external commercial vendor. Both sides can be two internal teams co-developing a large system.

Customer–Supplier clarifies who provides, who consumes, which party can influence development priorities, and how both sides negotiate when needs or models change. This relationship is especially useful when one Bounded Context needs to rely on data or services owned by another Bounded Context.

## 1. What Is Customer–Supplier in a Context Map?

A **Context Map** describes Bounded Contexts and the relationships between them. In a Customer–Supplier relationship:

- **Supplier / upstream:** owns the provided model, data, or capability; responsible for developing and maintaining output according to an agreed contract.
- **Customer / downstream:** depends on the Supplier's output to execute its own business logic; states needs, clarifies usage, and verifies whether output meets requirements.

For example, `Catalog Context` owns product information and provides product data to `Order Context`. Order needs certain details like product ID, display name, and pricing info appropriate at order time. Catalog is upstream because it provides data; Order is downstream because it consumes that data.

```mermaid
flowchart LR
    C[Catalog Context\nSupplier / Upstream] -->|Product information contract| O[Order Context\nCustomer / Downstream]
    O -.->|Needs and feedback| C
```

The solid arrow shows the direction of data or capability provision. The dashed arrow shows downstream providing needs and feedback for upstream to consider. This is a collaborative relationship between two teams; simply having an API called from A to B does not automatically constitute an effective Customer–Supplier relationship.

### 1.1. Why Distinguish Upstream and Downstream?

When roles are not clearly defined, teams commonly encounter situations like:

- Downstream waits for a new data field without knowing which team holds authority to add it.
- Upstream alters data structures without realizing other teams depend on them.
- Two teams argue over integration failures without agreeing on which contract is standard.
- Downstream repeatedly writes translation code or workarounds because its needs are left out of upstream's plans.
- Upstream receives numerous ad-hoc requests without knowing which needs are truly critical to its customers.

Naming roles helps teams determine where to begin discussions, who owns decisions, and what mechanisms are needed to handle changes.

### 1.2. Distinguishing Business Customers from Customer in This Relationship

A business has end customers buying goods, but in a Context Map, Customer is the role of a Bounded Context consuming a model or service from another Bounded Context. For example:

- `Order Context` can be a Customer of `Catalog Context`.
- `Payment Context` can be a Customer of `Order Context` if it needs payment requests along with order information.
- An internal team can be a Customer of a data platform operated by another team.

Thus, Customer–Supplier describes dependency relationships between contexts or teams, not commercial sales relationships between the business and end buyers.

## 2. What Responsibilities Do Both Sides Have?

Customer–Supplier only works well when both sides actively fulfill their responsibilities. Downstream cannot simply submit a wishlist and expect upstream to guess its meaning; upstream cannot simply publish a technical model and assume downstream will adapt on its own.

### 2.1. Supplier (Upstream) Responsibilities

The Supplier owns the model and capability it provides. Typical responsibilities include:

- Clarifying data, behaviors, and limits of the provided capability.
- Publishing the integration contract, including structure, semantics, possible errors, and change procedures.
- Understanding downstream's critical needs and factoring them into development plans.
- Announcing impactful changes, providing migration roadmaps, and supporting testing when needed.
- Ensuring output remains consistent with the model the Supplier is accountable for.
- Discussing when downstream requests conflict with upstream rules or goals.

The Supplier does not have to accept every request. The Supplier needs to explain impacts and negotiate scope, timing, or delivery methods to avoid corrupting the model it owns.

### 2.2. Customer (Downstream) Responsibilities

The Customer uses the Supplier's capability to solve its own problems. Typical responsibilities include:

- Describing needs via business scenarios, not just requests to add a field or endpoint.
- Explaining priority levels, impact if unmet, and target delivery dates.
- Understanding the current contract, validating output, and reporting issues with reproducible examples.
- Not assuming the Supplier's internal data can be directly accessed or modified.
- Coordinating compatibility testing when the Supplier changes the contract.
- Taking responsibility for mapping data into its own internal model when needed.

Downstream must retain decision-making authority over how data is used in its model. Depending on a Supplier does not mean copying upstream's entire model.

### 2.3. Shared Responsibilities

Both sides must align on:

- The business objective supported by the integration.
- Terminology and semantics of exchanged data.
- Contracts, compatibility rules, and change notification methods.
- Priorities and timelines for fulfilling requirements.
- Approaches to testing, incident handling, and conflict resolution.

This is a dependent collaborative relationship. If only one side understands the contract, or if the contract exists only in a few developers' heads, integration risk grows over time.

## 3. Negotiating Needs Between Customer and Supplier

The word "negotiating" in Customer–Supplier does not merely mean bargaining over time or cost. Both sides need to clarify needs, value, model impact, feasibility, and priority order.

### 3.1. Downstream Presents Needs with Business Context

A request like "Catalog should add an `availableQuantity` field to the API" does not tell the Supplier why downstream needs that data, what the number means, or at what moments it can change.

The request should be phrased more completely:

"When a customer confirms an order, Order needs to know whether the product can be sold. Warehouse stock can change concurrently across multiple orders, so Order needs a reservation outcome valid for a set duration, rather than just reading a stock count at query time."

This description helps both sides realize the actual need might be a `reserveInventory()` behavior owned by Inventory, rather than just adding a quantity field to Catalog.

### 3.2. Supplier Evaluates Needs Against Its Model and Capacity

The Supplier needs to check whether the request fits its responsibilities and model. Questions to ask:

- Does the request reflect a rule owned by the Supplier?
- Do other downstream customers need the same capability?
- Does adding the new field or behavior expose internal details?
- Are there impacts on performance, security, data, or compatibility?
- Can it be fulfilled via an existing contract or a better representation?
- When can it be deployed without risking existing consumers?

The Supplier can propose an alternative solution to the initial request if that solution satisfies the business goal while preserving model consistency.

### 3.3. Evaluating Priority and Cost

Both sides should clarify the value and cost of the request. A useful comparison covers:

| Criterion | Question |
| --- | --- |
| Business value | If fulfilled, which workflow or outcome improves? |
| Urgency | Are there business milestones, regulations, or dependencies to meet? |
| Impact scope | How many flows and Bounded Contexts use this capability? |
| Change cost | Where must models, data, APIs, tests, and operations change? |
| Risk | If changed incorrectly or late, what are the consequences? |
| Alternatives | Can downstream's workflow be adjusted or an existing contract used? |

Prioritization should not rely solely on request volume or the loudest team. Priority must be based on business impact, Supplier responsibilities, and effects on other downstreams.

### 3.4. Agreeing on Negotiation Outcomes

Outcomes may include:

- Supplier commits to providing the new capability in a specific version or milestone.
- Both sides agree on an alternative solution meeting the same need.
- The requirement is split into phases to reduce risk.
- Downstream adjusts its own workflow or model.
- The request is deferred or declined, with reasons and alternatives if available.

What matters is clear decisions: who is responsible, how the contract changes, which side needs modifications, and how results are verified.

## 4. Influence and Balance in the Relationship

The name Customer–Supplier suggests downstream can influence upstream's plans, yet actual influence depends on control and organizational context.

### 4.1. When Customer Has Strong Influence

If the Supplier is built primarily to serve one critical downstream, the Customer may hold substantial sway over prioritization. For example, an internal payment platform built to serve the flagship sales system; changes in Order may become top priorities in Payment's plan.

In this situation, the Supplier needs to proactively understand the Customer's roadmap and incorporate needs into plans. Still, the Customer must respect the Supplier's accountability for its model and service quality.

### 4.2. When Supplier Serves Multiple Customers

A shared catalog platform might serve Order, Search, Recommendation, and Reporting. Each downstream has different needs. The Supplier must balance requests, avoiding designing a model optimized solely for one party that creates hardship for others.

Customers need to describe the value and scope of requests so the Supplier can compare them against collective needs. A product representative or API governance mechanism may be needed to decide priorities.

### 4.3. When Supplier Holds Dominant Control

If downstream lacks alternatives, the Supplier might dictate models and release schedules with little regard for downstream needs. Downstream then often has to adapt, build translation layers itself, or delay features.

This is a sign of an imbalanced Customer–Supplier relationship. Both sides may need to renegotiate commitment levels, planning participation mechanisms, change roadmaps, or consider ways to protect downstream's model.

### 4.4. When the Relationship No Longer Fits

If the two sides cannot align on priorities, the Supplier continually breaks contracts, or the Customer must rely on unstable internal details, teams should re-evaluate the relationship type in the Context Map. Another mechanism like Conformist, Anti-Corruption Layer, or Partnership may be needed depending on actual control and collaboration levels.

Do not label a relationship Customer–Supplier merely because one side calls the other's API. The label must reflect how the two teams coordinate and influence development plans.

## 5. Integration Contracts Between Two Parties

Customer–Supplier requires a contract clear enough for downstream to use the capability without guessing structures or semantics. Contracts can be APIs, events, message schemas, exchange files, or internal interfaces. Specific technology does not determine the nature of the relationship.

### 5.1. What Should a Contract Describe?

Depending on integration type, a contract typically needs to specify:

- **Semantics:** what each field, status, command, and event represents.
- **Format:** data types, structures, units of measure, time zones, encoding rules, and required fields.
- **Identifiers:** how entities are identified and referenced across boundaries.
- **Conditions:** preconditions, invariants, limits, and validation rules.
- **Outcomes:** success responses, business rejections, and technical errors.
- **Timing:** response deadlines, data latency, effective times, and late-data handling.
- **Compatibility:** adding, removing, or changing fields; versioning and legacy support windows.
- **Operations:** rate limits, security, observability, retries, and incident handling.

A good contract enables downstream to understand data meaning, not just which properties exist in JSON.

### 5.2. Example Stock Reservation Contract

Suppose Order needs to ask Inventory to hold a quantity of products. An illustrative contract could be:

```json
{
  "reservationId": "res-123",
  "orderId": "ord-456",
  "items": [
    {
      "productId": "sku-789",
      "quantity": 2
    }
  ],
  "expiresAt": "2026-11-18T10:30:00Z"
}
```

Output can indicate whether the hold was accepted or rejected due to insufficient stock. In a real contract, clearly specify that `expiresAt` is a UTC expiration timestamp, `reservationId` is used to query or release holds, and whether duplicate requests are handled idempotently.

The key point is that Order does not read or update Inventory's stock tables directly. Order sends a request per contract, while Inventory decides whether stock can be reserved because Inventory owns inventory rules and data.

### 5.3. Distinguishing Public Contracts from Internal Models

The Supplier does not need to expose all Entities, database tables, or internal structures. The contract should only provide information and behaviors needed by downstream. This allows the Supplier to alter internal storage or organization without forcing every Customer to change along.

Downstream can translate the contract into its own model via adapters or mapping layers. For example, Inventory returns `ReservationAccepted`; Order can translate that into internal status `WAITING_FOR_PAYMENT` if Order's rules require payment after stock reservation.

### 5.4. Controlling Contract Changes

Contract changes should be assessed by impact level:

- Adding optional fields can remain compatible with existing downstreams if parties handle unknown fields properly.
- Renaming or removing fields is usually a breaking change.
- Changing the meaning of a status can be dangerous even when JSON structure stays identical.
- Changing event ordering or emission timing can break downstream workflows.

The Supplier should publish change plans and legacy version support deadlines. Downstream should run contract tests and avoid relying on uncommitted details.

## 6. Customer–Supplier Collaboration Process

A collaborative workflow can be executed in the following steps:

### Step 1: Downstream Records the Need

Customer describes the business scenario, desired outcome, needed data, target availability date, and impact if unmet. Attach real examples or expected tests.

### Step 2: Both Sides Confirm Ownership Scope

Identify which rules belong to the Supplier, which belong to the Customer, and which data is the source of truth. If the request touches a decision the Supplier does not own, route it to the right party or design collaboration with the responsible context.

### Step 3: Jointly Analyze Contract and Options

Both sides clarify semantics, communication methods, errors, consistency, and impact on other Customers. The Supplier proposes an approach; the Customer confirms it satisfies the business scenario.

### Step 4: Negotiate Priorities and Roadmap

Align on priority level, version, release milestone, compatibility, and required resources. If unable to fulfill yet, record workarounds and risks.

### Step 5: Develop and Test the Contract

The Supplier implements changes within its scope. Both sides use shared examples, contract tests, or integration environments to verify semantics and behavior. Downstream verifies compatibility with its internal model.

### Step 6: Release and Monitor

The Supplier announces changes, provides upgrade guides, and monitors integration errors. The Customer deploys per plan, observes outcomes, and reports unhandled cases.

### Step 7: Reflect and Adjust the Relationship

After several integrations, both sides evaluate whether negotiation is effective, needs are adequately addressed, and contracts are stable. If collaboration no longer fits, update the Context Map or operational agreements.

```mermaid
sequenceDiagram
    participant D as Customer / Downstream
    participant U as Supplier / Upstream
    D->>U: State business scenario and need
    U->>D: Clarify scope, rules, and current contract
    D->>U: Confirm value, priority, and examples
    U->>D: Propose approach and roadmap
    D->>U: Align on contract and acceptance criteria
    U->>U: Develop and test provided capability
    U-->>D: Release version / announce changes
    D->>U: Integration testing and feedback
```

The process does not necessarily require a separate meeting for every request. Shared backlogs, API docs, contract tests, and technical communication channels can be used. What matters is having a place where decisions and accountable owners are recorded.

## 7. End-to-End Example: Catalog Supplying Data to Order

Suppose an e-commerce system has two Bounded Contexts:

- `Catalog Context` manages product information for display and search.
- `Order Context` manages orders and needs to record products selected by customers.

Initially, Order pulled information directly from Catalog, including `productId`, name, and current price. When Catalog updated a name or price, historical orders displayed the new data too. The team caught the problem when support needed to explain the exact amount a customer agreed to pay at order placement time.

### 7.1. Customer States the Need

Order is downstream and describes the scenario:

"When a customer places an order, Order needs to store the product description and price applied to that transaction. Later, Catalog might change the name, image, or list price, yet order history must reflect the information at the time of ordering."

This requirement shows Order needs a data snapshot suited to transactions, not for Catalog to stop updating products.

### 7.2. Supplier Clarifies Responsibilities

Catalog confirms it owns current product information, including display name and list price. Catalog does not own the final price Order applies after promotions or transaction conditions. Both sides agree on a contract providing needed details at order creation time.

Order stores `productId`, product name at order time, and the transaction price determined per Order policy. Catalog continues managing current product information.

### 7.3. Aligning on Contract and Model

The contract can supply versioned product data or a time-limited quote outcome. Both sides must clarify which price Catalog supplies, which price Pricing or Order computes, when data takes effect, and how discontinued products are handled.

Order's model can use a Value Object like `OrderLineSnapshot` or immutable attributes on `OrderLine` to hold transaction data. Catalog does not need to know Order's internal structure.

### 7.4. Verifying Outcomes

Both sides agree on scenarios:

| Scenario | Expected Outcome |
| --- | --- |
| Customer places order at current price | Order stores the price applied to the transaction. |
| Catalog renames product after ordering | Old orders still display the name recorded at order time. |
| Catalog changes list price | Transaction prices of old orders do not automatically change. |
| Product discontinued before ordering | Order cannot create a valid order for that product per policy. |

These examples can become contract tests and business tests for Order. As a result, the two contexts have a clear contract, with each side retaining ownership of its model and data.

## 8. Customer–Supplier vs. Other Context Map Relationship Types

Customer–Supplier can be confused with several other relationships because all describe one context depending on another. However, the difference lies in collaboration levels and influence.

| Relationship | Key Characteristics | When Suitable |
| --- | --- | --- |
| **Customer–Supplier** | Downstream states needs and can influence upstream priorities; both sides negotiate contracts and plans. | Both teams can collaborate and Supplier can factor in Customer needs. |
| **Conformist** | Downstream accepts upstream's model and contract, with little ability to influence upstream decisions. | Supplier holds dominant control or is an external platform hard for Customer to change. |
| **Partnership** | Two teams depend on each other and coordinate tightly toward shared goals; change plans must stay synchronized. | Both contexts jointly influence outcomes and must adjust to each other. |
| **Anti-Corruption Layer (ACL)** | Downstream builds a translation layer to protect its internal model from an unsuitable upstream model. | Need to consume an external model without letting it dominate internal language. |

These relationships are not strictly mutually exclusive at every level. For example, two teams may use a Customer–Supplier mechanism in planning while downstream still uses an ACL to translate the model. Still, when drawing a Context Map, depict the dominant relationship between two contexts rather than stacking multiple unexplained labels.

## 9. Risks and How to Handle Ineffective Collaboration

### 9.1. Supplier Does Not Respond to Customer Needs

Downstream repeatedly submits requests without knowing whether they are considered. Both sides should agree on intake channels, decision-makers, priority criteria, and notification when declining or deferring. If the Supplier cannot serve specialized needs, downstream must evaluate dependency levels and ways to protect its model.

### 9.2. Customer Demands Internal Details

Downstream may demand access to database tables, internal fields, or technical statuses of the Supplier. The Supplier should ask for the business goal behind the request and provide a more suitable stable contract. Contracts should not turn implementation details into public commitments if downstream does not genuinely need them.

### 9.3. Contract Changes Without Notification

A minor semantic change can cause downstream to misprocess even when the API still returns HTTP success codes. Both sides need versioning or compatibility policies, advance notice, contract tests, and migration periods.

### 9.4. Downstream Depends on Multiple Suppliers

A context may consume data from several upstreams. When sources have differing latencies or definitions, downstream needs to identify the source of truth for each concept, how data is merged, and how to handle an unavailable source.

### 9.5. Supplier Has Multiple Customers with Conflicting Needs

The Supplier must avoid stuffing every request into a complex shared model. It can provide a stable core contract alongside controlled extension capabilities. If needs truly belong to different domains, evaluate splitting models or Bounded Contexts.

### 9.6. Nobody Accountable for Decisions

When both sides participate yet nobody has authority to finalize semantics or change schedules, decisions stall. Identify the model owner, contract approver, and release owner for each deployment.

## 10. Checklist for Establishing a Customer–Supplier Relationship

Before adding a relationship to a Context Map or modifying a contract, teams can check:

- [ ] Clearly identified upstream and downstream Bounded Contexts.
- [ ] Described the capability or data provided by the Supplier.
- [ ] Clarified Customer's business needs and usage scenarios.
- [ ] Both sides understand who owns the data and related rules.
- [ ] Semantics of fields, statuses, commands, and events are aligned.
- [ ] Contract clearly specifies errors, conditions, timing, and compatibility.
- [ ] Mechanism exists for Customer to voice needs and influence Supplier priorities.
- [ ] Way exists to evaluate conflicting requests across multiple Customers.
- [ ] Plan exists for notifications, testing, and migration when contracts change.
- [ ] Accountable owners exist for decisions and incident handling.
- [ ] Context Map accurately reflects actual collaboration relationships.

A checklist is a starting point for conversation. A relationship is only truly effective when both sides maintain transparency around needs, ownership, commitments, and changes.

## 11. Conclusion

Customer–Supplier describes a relationship between a Bounded Context providing a capability and a Bounded Context using that capability. The Supplier is upstream, owning the provided model and contract; the Customer is downstream, expressing needs and verifying outputs within its business domain. Both sides must negotiate value, scope, priorities, contracts, and change roadmaps.

This relationship works when downstream's needs are considered, upstream maintains model consistency, and both clearly understand their responsibilities. A Context Map is therefore not just a diagram of dependency arrows; it shows how teams coordinate and manage change. When influence or collaboration levels shift, teams must re-evaluate the Customer–Supplier relationship and choose appropriate ways to protect models.
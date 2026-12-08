# Upstream, Downstream, and Influence Over Contracts

When multiple bounded contexts need to coordinate, each context must know which model or service it depends on, who provides information, who consumes information, and how both sides can influence the integration approach. In Domain-Driven Design (DDD), the concepts of **upstream** and **downstream** help express that dependency relationship. They also help project teams see asymmetries in influence: one team may control a model and contract that another team must follow, or two teams may negotiate together to protect each other's needs.

Understanding this relationship properly is crucial when building a **context map**. An arrow between two bounded contexts is only useful when readers understand what it represents, who is responsible for the contract, how changes are communicated, and what feedback mechanisms the consumer has. If those questions are ignored, a small upstream change can break a downstream workflow without anyone noticing until the system fails at runtime.

In `DOMAIN_DRIVEN_DESIGN`, strategic design uses subdomains, bounded contexts, and context maps to describe models and the relationships between them; tactical design delves into entities, value objects, aggregates, repositories, and domain events within each context. This lesson focuses on upstream/downstream relationships, ownership and influence over contracts, common integration patterns, and how to manage changes across teams.

## 1. What Are Upstream and Downstream?

### 1.1. Upstream: The Provider of Capabilities or Information

A bounded context is considered **upstream** relative to another context when a model, data, service, or decision it owns is used by the other context. Upstream is where a piece of information meaningful to the consumer originates or is managed.

For example, `Product Catalog` manages display names, descriptions, images, and publication statuses of products. `Sales / Order` needs that information so customers can select items and place orders. In this relationship, Product Catalog is upstream of Sales / Order regarding published catalog information.

Upstream is typically responsible for:

- Maintaining the model and rules within its scope.
- Determining what information is published externally.
- Defining the meaning, structure, and usage conditions of the provided contract.
- Notifying changes that affect consumers as agreed.
- Maintaining the quality, correctness, and operability of the provided capability.

Upstream does not mean one system always calls the other's API. Information can flow through synchronous APIs, message brokers, events, file exchanges, or another integration process. The upstream/downstream relationship speaks to model dependency and responsibility, not merely network call direction.

### 1.2. Downstream: The Consumer and Dependent Party

A bounded context is **downstream** when it uses information or capabilities from an upstream context to fulfill its responsibilities. Downstream may need data, calculation results, events, or behaviors provided by upstream.

For example, `Sales / Order` uses product information published from `Product Catalog`. Sales / Order needs item SKUs, display names, variants, and sellable statuses to process orders. Sales / Order is downstream of Product Catalog in this relationship.

Downstream is typically responsible for:

- Clarifying the information and behavior it genuinely needs from the provider.
- Properly understanding contract semantics and handling states, errors, or missing data cases.
- Translating external data into a local model suited to its own language when necessary.
- Managing impact when upstream changes or deprecates part of a contract.
- Informing upstream of needs, integration errors, and planned changes on the consumer side.

Downstream is not necessarily a passive party. In a good collaborative relationship, it can propose data fields, request clearer semantics, negotiate release timing, or co-shape the contract. Actual influence depends on organizational relationships and the chosen integration pattern.

### 1.3. Dependency Relationship Is Not Identical to Data Flow

A context can be upstream relative to a second context while simultaneously being downstream relative to a third context. Relationships must be evaluated per context pair and per exchanged capability.

For example:

- `Product Catalog` is upstream of `Sales / Order` when publishing product information.
- `Pricing` is upstream of `Sales / Order` when providing price quotes.
- `Sales / Order` can be upstream of `Fulfillment` when issuing fulfillment requests.
- `Fulfillment` can in turn be upstream of `Sales / Order` for delivery status update events.

In the last example, the two contexts exchange information in both directions at different times. Two separate provider/consumer relationships can be described, rather than forcing a single absolute upstream/downstream label onto both contexts.

```mermaid
flowchart LR
    CAT[Product Catalog] -->|Product information| ORDER[Sales / Order]
    PRICE[Pricing] -->|Price quote| ORDER
    ORDER -->|Fulfillment request| FUL[Fulfillment]
    FUL -->|Delivery status| ORDER
```

When drawing a context map, clearly record what is exchanged and the meaning of the arrow. Drawing only a connecting line without explaining the relationship can cause readers to confuse data direction with dependency direction or ownership direction.

## 2. Contracts Between Bounded Contexts

### 2.1. A Contract Is More Than API Structure

A **Contract** (integration contract) is an agreement on how one context provides information or behavior to another context and how the consumer uses it. A contract can be expressed via OpenAPI, AsyncAPI, event schemas, protocol documentation, file exchange rules, or a business agreement between two teams.

A complete contract typically has multiple layers:

| Layer | Content to Align On | Example Questions |
|---|---|---|
| Business semantics | Meaning of terms, statuses, metrics, and events | Is `AvailableQuantity` physical stock or stock commit-to-sell? |
| Data structure | Fields, data types, formats, units, required and optional fields | Is monetary amount an integer in minor units or a decimal? |
| Behavior | Invocation conditions, outcomes, state transitions, published business rules | Under what conditions can a reservation request be rejected? |
| Timing | Effective time, deadlines, ordering, latency, and expiration time | How long is a price quote held? |
| Errors and recovery | Error codes, retries, timeouts, idempotency, deduplication, and compensation | Does resending a payment request create a second transaction? |
| Operations and security | Authentication, authorization, rate limits, SLA/SLO, monitoring, and support | Who can access the data and who receives alerts when the service fails? |
| Change management | Versioning, backward compatibility, notifications, transition periods, and deprecation | When removing a field, how long does downstream have to migrate? |

An API with a valid schema can still break business logic if the two sides interpret meaning differently. For instance, upstream changes `Delivered` from "carrier reported successful delivery" to "customer confirmed receipt" without renaming the field. Technically, the schema did not change; in business terms, downstream's behavior could change drastically.

### 2.2. Who Owns the Contract?

Normally, upstream owns the internal model and is responsible for publishing a contract it can guarantee. Downstream owns its own internal model and decides how to consume, translate, or store received information.

Ownership should be distinguished by scope:

- **Internal model:** managed by the respective bounded context. Other contexts should not arbitrarily modify its internal data.
- **Published contract:** upstream is responsible for the correctness and compatibility commitments of what it provides.
- **Consumption needs:** downstream is responsible for describing its needs, testing usage, and reporting change impacts.
- **Shared parts:** if both sides genuinely share part of a model, that scope requires a clear co-governance and change synchronization process.

Upstream owning the contract does not mean upstream always has the right to unilaterally change anything. If downstream depends on the contract to fulfill customer commitments, changes may require negotiation, notification, transition periods, and compatibility plans. Conversely, downstream should not demand upstream expose every internal field merely because it might be useful in an isolated case.

### 2.3. Influence Differs from Ownership

**Ownership** answers who is responsible for maintaining and guaranteeing the contract. **Influence** answers who has a voice in determining content, priorities, release schedules, and how the contract changes.

A downstream team may not own an upstream service yet still influence the contract by:

- Clearly stating use cases and business impact when a capability is missing.
- Proposing necessary semantics or data fields, accompanied by concrete examples.
- Providing consumer-side contract tests to indicate actual expectations.
- Participating in change reviews, aligning on compatibility levels and transition timing.
- Negotiating development priorities within a customer-supplier or partnership relationship.
- Proposing a translation layer on the downstream side when upstream cannot meet specific requirements.

Influence does not mean downstream has the right to impose its internal model onto upstream. A good request describes business needs and expected outcomes, leaving upstream to decide how to fulfill them while still protecting model consistency.

## 3. Degree of Influence in Context Mapping Relationships

DDD provides several relationship patterns to express how teams collaborate. They help predict degrees of influence and ways to protect models, but do not replace concrete agreements between parties.

### 3.1. Customer-Supplier: Downstream Has a Voice in Priorities

In a **Customer-Supplier** relationship, upstream acts as the supplier and downstream is the customer (internal customer). The supplier provides capabilities or data; the customer states needs and impact so both sides agree on priorities.

This relationship is useful when upstream can accommodate downstream's needs and both have motivation to collaborate. Downstream can participate in planning, clarify requirements, propose priority order, and agree on acceptance criteria. The supplier remains responsible for the design and quality of its model.

Example: `Inventory` provides stock reservation capabilities for `Sales / Order`. Sales needs to know reservation results fast enough to decide whether an order can be confirmed. The two teams agree that responses must distinguish `Reserved`, `InsufficientStock`, and `TemporarilyUnavailable`, while aligning on response times and how retried requests are handled.

This relationship is only effective when the supplier genuinely listens to downstream needs and has a mechanism to handle prioritization. If upstream lacks the capacity to respond or motivation to collaborate, merely calling downstream a customer does not create real influence.

### 3.2. Partnership: Both Sides Coordinate Jointly

**Partnership** fits when two contexts depend tightly on each other and neither side can safely change without coordinating with the other. Teams plan together, share information, and adjust contracts on an aligned schedule.

For example, `Sales / Order` and `Fulfillment` jointly change the in-store pickup workflow. An order status change may affect how warehouse staff pick items and how sales staff notify customers. Both teams must jointly define events, statuses, emission timing, and how to handle cases when the store cannot complete delivery.

Partnership demands continuous coordination. Without clear responsibilities, consensus-building can become a bottleneck where every minor change requires a joint meeting. Teams must agree on the scope of joint governance and how to handle disagreements.

### 3.3. Conformist: Downstream Accepts Upstream's Model

In a **Conformist** relationship, downstream accepts upstream's model and contract because it lacks sufficient ability or reason to change them. Downstream adapts its representations and rules to fit the supply source.

For example, an external shipping service only provides statuses `PICKED_UP`, `IN_TRANSIT`, `DELIVERED`, `FAILED`. The Fulfillment context accepts that status set for integration, even though its internal model might otherwise distinguish finer-grained statuses.

Conformist reduces negotiation overhead but makes downstream dependent on upstream's phrasing and change cadence. If external semantics are unsuitable, downstream should consider an ACL to prevent that interpretation from leaking into the internal domain model.

### 3.4. Anti-Corruption Layer: Downstream Protects Its Model

An **Anti-Corruption Layer (ACL)** is a translation layer at the boundary that prevents downstream's internal model from being contaminated by unsuitable concepts, structures, or rules from upstream. An ACL can translate field names, map statuses, convert units, combine data, or hide details specific to an external system.

For example, a shipping provider returns `DELIVERED` when the driver marks delivery complete. The Customer Care context only considers an order "received by customer" when additional confirmation proof exists. An ACL can translate the external status into `CarrierReportedDelivered`, allowing the customer care model to apply its own confirmation rules.

An ACL is not a way to hide every integration problem. It needs clear translation rules, tests, and an owner. If logic inside the ACL grows continuously, the team should evaluate whether they are protecting an intentionally different model or compensating for an unstable contract.

### 3.5. Open Host Service and Published Language: Upstream Proactively Publishes a Contract

With **Open Host Service (OHS)**, upstream provides an interface designed for multiple consumers to use. Rather than building a custom interface for each downstream, upstream publishes a service with clear access rules and compatibility guarantees.

**Published Language** is a defined and published exchange language so contexts can understand data under the same conventions. It can be a JSON schema, event format, glossary, or an exchange model independent of upstream's internal model.

For example, Pricing publishes `PriceQuote` with quote ID, amount, currency, creation time, and expiration time. Sales, Kiosk, and Mobile App can all use this contract. Pricing still owns the pricing model and calculation rules; Published Language only describes how results are exchanged.

OHS and Published Language reduce dependency on internal structures, but upstream must invest in designing, documenting, and versioning the published interface.

### 3.6. Shared Kernel: Jointly Owning Part of a Model

A **Shared Kernel** is part of a model or codebase shared and jointly managed by two contexts. It can help avoid repetitive translation for a genuinely stable concept with shared meaning.

For example, two contexts may agree to share a small library containing a `Currency` type and currency unit representation rules. However, sharing entire global `Customer` or `Product` entities can introduce unwanted coupling if both sides have different lifecycles and rules.

Shared Kernel reduces autonomy: a change can affect all parties simultaneously. Therefore, teams must precisely define the shared part, approvers, review process, versioning, and compatibility testing.

### 3.7. Separate Ways: Not Integrating When Value Is Insufficient

**Separate Ways** is the choice for two contexts not to integrate directly when the benefits are lower than the cost of maintaining the relationship. Both sides can keep separate data or workflows, accepting some duplicated effort if that is simpler and safer.

For example, a low-priority internal report may periodically import data from a published source instead of building real-time integration. However, acceptable latency must be clearly defined, and Separate Ways should be avoided when both sides must uphold the same immediate business commitment.

### 3.8. Quick Comparison of Relationship Patterns

| Relationship Pattern | Roles and Influence | Contract Handling | Main Risk |
|---|---|---|---|
| Customer-Supplier | Downstream has a voice in needs and priorities; upstream supplies | Negotiate requirements, schedule, and acceptance criteria | Supplier does not truly address customer priorities |
| Partnership | Both sides collaborate and co-coordinate | Co-design, release, and manage changes | Overly tight coupling, hard to make decisions |
| Conformist | Downstream accepts upstream's model | Follow the contract published by upstream | External semantics leak into internal model |
| Anti-Corruption Layer | Downstream protects its model | Translate and control contract at boundary | Complex translation layer, hard to maintain |
| Open Host Service / Published Language | Upstream proactively publishes for multiple consumers | Managed interface and exchange language | Shared contract fails to meet all needs or is hard to change |
| Shared Kernel | Parties co-own a small part | Changes require joint review and coordination | Cross-dependencies and synchronized releases |
| Separate Ways | No integration relationship to maintain | No direct contract | Data or processes diverge when sync is actually needed |

## 4. End-to-End Example: Inventory Reservation Contract

Suppose `Sales / Order` needs to check and reserve stock before confirming an order. `Inventory` owns quantities per warehouse and allocation rules. Both contexts need to agree on a reservation contract.

### 4.1. Clarifying Each Side's Responsibilities

`Inventory` is responsible for:

- Calculating reservable quantities according to inventory rules.
- Protecting the invariant of never allocating beyond allowed capacity.
- Creating and managing the reservation lifecycle.
- Publishing reservation results and statuses.

`Sales / Order` is responsible for:

- Sending reservation requests matching the order.
- Deciding how to handle the order based on results from Inventory.
- Not directly modifying stock counts or marking reservations successful itself.
- Handling timeouts, late responses, and retried requests according to the contract.

Inventory is upstream for the reservation capability; Sales / Order is downstream. Sales can influence the contract by describing order confirmation needs, wait times, and out-of-stock handling. Inventory decides how to protect invariants inside the inventory model.

### 4.2. Defining a Candidate Contract

A reservation request could be represented as follows:

```json
{
  "reservationRequestId": "rr-2026-00042",
  "orderId": "ord-10082",
  "items": [
    {
      "sku": "SKU-RED-M",
      "warehouseId": "WH-HCM-01",
      "quantity": 2
    }
  ],
  "expiresAt": "2026-11-18T10:30:00+07:00"
}
```

The result could be published as a response or event:

```json
{
  "reservationId": "res-50018",
  "reservationRequestId": "rr-2026-00042",
  "status": "RESERVED",
  "items": [
    {
      "sku": "SKU-RED-M",
      "warehouseId": "WH-HCM-01",
      "reservedQuantity": 2
    }
  ],
  "expiresAt": "2026-11-18T10:30:00+07:00"
}
```

This is an illustrative example only. An actual contract needs agreement on the following points:

- Within what scope is `reservationRequestId` unique, and how is it used to prevent duplicate reservations on retry?
- Is `quantity` an integer, are fractional units allowed, and where is the unit of measure defined?
- Is `warehouseId` chosen by Sales or allocated by Inventory? If Inventory selects it, must the response return the selected warehouse?
- Who determines `expiresAt`? Does a reservation expire automatically or require a release command?
- What are the exact meanings of `RESERVED`, `INSUFFICIENT_STOCK`, `REJECTED`, and `EXPIRED`?
- If a request times out after Inventory already reserved stock successfully, how does Sales look up the result?
- If an order is cancelled after reservation, via what action does Sales request a release?

These questions concern contract semantics and behavior; they cannot be resolved merely by agreeing on JSON field names.

### 4.3. Contract Negotiation and Influence

Sales might state a need: "When creating an order, we need to know quickly whether stock has been reserved; if stock is insufficient, we need to know if another warehouse can be tried." Inventory might respond that warehouse allocation is a rule owned by Inventory and propose returning one of `RESERVED`, `INSUFFICIENT_STOCK`, or `NO_ELIGIBLE_WAREHOUSE`.

Both sides continue aligning:

1. Sales does not directly specify stock counts or write to Inventory tables.
2. Inventory is responsible for deciding whether stock can be reserved and returning a reservation ID.
3. Sales provides the order ID and a unique request ID to support tracing and retries.
4. Both sides define timeouts, reservation duration, release operations, and handling of late results.
5. Both sides agree on release schedules and notification procedures if contract fields or statuses change.

The result is a contract that meets Sales's goals while keeping ownership of inventory rules in Inventory. Downstream has exercised real influence over the interface, semantics, and operations; upstream remains responsible for its model.

### 4.4. When Upstream Changes the Contract

Suppose Inventory needs to add a `PENDING_REVIEW` status when an item must be verified by warehouse staff. If the new status is added without notification, Sales might treat the unknown status as an error or mistake it for `REJECTED`.

The change process should include:

- Inventory describes the reason, semantics, and impact of the new status.
- Sales evaluates the impact on the order confirmation flow and provides handling requirements.
- Both sides agree on compatible behavior, e.g., Sales treats `PENDING_REVIEW` as a non-terminal state and waits for the next event.
- Contracts, documentation, tests, and dashboards are updated.
- Release follows an agreed rollout plan; monitor errors and compatibility post-deployment.

If a change breaks compatibility, a new version or transition period is needed. Downstream should never be forced to guess the meaning of a new value.

## 5. Managing Contract Changes in a Controlled Manner

### 5.1. Distinguishing Compatible vs. Breaking Changes

Whether a change is compatible or breaking also depends on how consumers use the contract, not just the schema.

| Change | Potentially Compatible When | Potentially Breaking When |
|---|---|---|
| Adding an optional field | Consumer ignores unknown fields and producer does not require consumer to send it | Consumer generates code or validates from a closed schema, rejecting new fields |
| Adding an enum or status value | Consumer has a branch handling unknown values | Consumer assumes enum only has old values and errors on new values |
| Renaming or removing a field | Usually requires versioning or transition | Consumer still reads the old field |
| Changing type or unit | Conversion rules and compatibility period exist | Consumer interprets money, time, or quantity under the old unit |
| Changing semantics while keeping schema | Only compatible if actual meaning does not change for consumers | Consumer relies on old meaning for business decisions |
| Changing event order or emission timing | Consumer does not depend on order or contract specifies new order | Consumer assumes events always arrive in strict order or immediately |

Semantic changes are particularly risky because schema validation tools may not detect them. Reviews must use business language and concrete examples.

### 5.2. A Contract Change Process

The following process can be applied to APIs, events, or exchange formats:

1. **Proposal:** upstream describes the problem, reason for change, scope, and affected consuming contexts.
2. **Assessment:** downstream checks the contract against current use cases, rules, and tests.
3. **Agreement:** both sides decide on semantics, compatibility, versioning, release timing, and migration deadline.
4. **Test updates:** add schema checks, contract tests, integration tests, and business examples.
5. **Release:** deploy in compatible order; when needed, producer supports old and new contracts in parallel during transition.
6. **Monitoring:** monitor consumers still using old versions, translation errors, and anomalous events.
7. **Deprecation:** only remove the old contract once affected consumers have migrated or a risk-acceptance decision is made.

```mermaid
flowchart TD
    A[Upstream proposes change] --> B[List affected downstreams]
    B --> C[Downstream assesses use cases and impact]
    C --> D[Align on semantics and compatibility]
    D --> E[Contract tests and release plan]
    E --> F[Release and monitor]
    F --> G{Any consumers on old contract?}
    G -->|Yes| H[Continue transition period]
    H --> F
    G -->|No| I[Deprecate old version]
```

### 5.3. Contract Testing and Consumer-Driven Contracts

**Contract testing** verifies alignment between how a producer publishes a contract and how consumers use it. It helps catch changes that break integration early.

Common forms include:

- **Provider contract test:** verifies upstream genuinely fulfills its published structure and behavior.
- **Consumer contract test:** captures the fields, statuses, and behavior downstream needs to execute its use cases.
- **Consumer-driven contract:** consumer proactively publishes concrete expectations; provider uses those expectations to evaluate compatibility before releasing.
- **Schema compatibility check:** validates schema changes against selected compatibility rules.
- **End-to-end or integration test:** verifies an important multi-context collaborative flow.

Consumer-driven contracts give downstream a clear voice through automated runnable examples. However, individual consumers must not force upstream to retain every custom detail. The provider must synthesize needs, separate common requirements from exceptions, and protect its model.

Contract tests also do not replace semantic testing. A response can satisfy a schema while carrying the wrong meaning. Therefore, tests should cover representative business cases, boundary states, errors, timeouts, retries, and delayed events.

### 5.4. Versioning and Transition Periods

Not every change requires bumping a major version. What matters is selecting a clear versioning policy suited to the contract type:

- APIs can carry versions in URLs, headers, or media types.
- Event schemas can have `schemaVersion` and forward/backward compatibility rules.
- Exchange files can carry versions in metadata or format names.
- Business language changes require documenting semantic changes even when technical structures remain unchanged.

A deprecation plan should clearly specify until when the old contract remains supported, which consumers must migrate, how progress is tracked, and who approves decommissioning. A useful transition period must be based on realistic release cycles and upgrade capabilities of consumers.

## 6. Influence in Difficult Situations

### 6.1. Downstream Needs Data Upstream Does Not Want to Expose

Start by asking what decision downstream needs to make. The consumer might be requesting too many internal fields when it only needs a result computed by upstream. Upstream can provide a specialized operation or view instead of opening up its entire model.

For example, Sales does not necessarily need to read all inventory tables. It may only need a `CanReserve` outcome along with a reason and reservation deadline. This keeps ownership of allocation rules in Inventory.

### 6.2. Upstream Changes Faster Than Downstream Can Keep Up

If upstream releases continuously while downstream requires long testing cycles, both sides need to agree on release windows, advance notices, stable versions, and compatibility mechanisms. Adapters on the downstream side can cushion impact, but adapters do not eliminate the need for contract management.

### 6.3. Upstream Serves Many Different Consumers

One upstream may serve multiple downstreams with different needs. If a single contract becomes increasingly complex, upstream should identify shared language and data, then consider OHS, Published Language, or distinct purposeful published views. Avoid building an omnibus API with dozens of optional fields just to satisfy every consumer.

### 6.4. Lacking Equal Bargaining Power

When upstream is an external vendor or a legacy system, downstream may not be able to change the contract. Practical options then include Conformist, ACL, purchasing an alternative service, or reducing dependency. Record risks, switching costs, and operational limits rather than assuming both parties can negotiate as equal partners.

### 6.5. One Context Is Both Upstream and Downstream

In a multi-context ecosystem, a context often holds many different relationships. Document each relationship by contract content and use case. Do not slap a single label onto a context and assume it applies to every other system.

## 7. Documenting Relationships in a Context Map

A context map should enable readers to answer: which context provides what, which context consumes it, which pattern the relationship follows, who owns the contract, and how changes are coordinated.

A relationship record may include:

| Field | Meaning |
|---|---|
| Upstream context | Context owning the provided capability or information |
| Downstream context | Context consuming the capability or information |
| Contract / Published Language | API, event, schema, or exchange rules |
| Business meaning | Business meaning of the information and behavior |
| Relationship pattern | Customer-Supplier, Conformist, ACL, Partnership, OHS, Shared Kernel, or other suitable pattern |
| Contract owner | Role responsible for publishing and maintaining the contract |
| Consumer expectations | Important needs and use cases of downstream |
| Change policy | Review, versioning, notification, and deprecation approach |
| Operational agreement | Timeout, retry, SLA/SLO, security, monitoring, and support |
| Open risks | Dependency points, limits, and unresolved questions |

Example of a concise record:

```yaml
relationship: Inventory_to_SalesOrder
upstream_context: Inventory
downstream_context: SalesOrder
pattern: CustomerSupplier
contract:
  name: Reservation API
  purpose: "Request stock reservation and receive reservation outcome"
  owner: Inventory
  consumer: SalesOrder
business_semantics:
  - "Reserved means quantity has been held for an order for a defined duration"
  - "InsufficientStock means the requested quantity cannot be fully held"
consumer_expectations:
  - "Outcome can be queried using reservationRequestId"
  - "Retried requests do not create duplicate reservations"
change_policy:
  - "Announce breaking changes before release"
  - "Consumer contract tests must pass before deployment"
operational_agreement:
  - "Align on timeout, retry, and reservation release mechanism"
open_risks:
  - "Need to define behavior when reservation expires during payment"
```

This template is a collaboration document, not a mandatory deployment configuration. It can be linked with OpenAPI, AsyncAPI, a schema registry, architecture docs, or the organization's contract test repository.

## 8. Common Mistakes

**Understanding upstream as the system called first.** Upstream/downstream describes dependency and model provision/consumption relationships. Specify which capability is provided rather than inferring from API call order.

**Assuming upstream owns the contract and can change it arbitrarily.** Upstream owns and guarantees the published part, yet must respect consumers relying on commitments. Changes require impact assessment and a rollout plan.

**Assuming downstream has no influence.** Consumers can provide evidence, use cases, contract tests, and participate in negotiations. Actual influence should be recorded realistically.

**Turning the internal model into a public contract.** This makes upstream hard to change and forces downstreams to depend on unnecessary details. Design a suitable Published Language or API view.

**Using too broad a Shared Kernel.** Sharing many entities and rules creates cross-dependencies. Share only small parts with genuinely shared meaning and co-governance processes.

**Using an ACL to hide all changes.** An ACL must reflect clear translation rules. If upstream changes frequently or semantics are ambiguous, address the root cause in the relationship and contract.

**Testing only schemas.** A valid schema does not guarantee correct statuses, units, timing, and business meaning. Supplement with examples and behavioral tests.

**Lacking a deprecation policy.** Old contracts lingering forever increase operational costs. Identify consumers, migration deadlines, and removal criteria.

**Not knowing who is responsible when integration fails.** Each relationship needs upstream and downstream points of contact and an incident coordination process.

## 9. Checklist and Self-Check Questions

Before considering a relationship between two contexts clearly designed, check:

- [ ] Clearly identified the capability or information provided.
- [ ] Identified upstream and downstream for each specific contract.
- [ ] Distinguished dependency direction from call direction or data direction.
- [ ] Aligned on semantics of fields, statuses, events, and units.
- [ ] Clarified who owns the model, who owns the contract, and who consumes it.
- [ ] Recorded downstream's needs and influence.
- [ ] Chosen a relationship pattern matching actual collaboration capability.
- [ ] Defined handling for errors, timeouts, retries, and late data.
- [ ] Established contract tests and key business examples.
- [ ] Agreed on versioning, notification, deprecation, and consumer support.
- [ ] Recorded responsible owners and open risks.

Self-check questions:

1. `Inventory` publishes the `StockReserved` event to `Sales / Order`. Which context is upstream for this event and why?
2. Sales asks Inventory to publish all stock quantities by warehouse. Is there a way to meet the business need while keeping ownership of inventory rules in Inventory?
3. A shipping provider only supports a fixed status set. When should Conformist be used and when should an ACL be placed?
4. Why can adding an enum value be a breaking change even if the schema remains valid?
5. How do consumer-driven contract tests help downstream influence a contract? What are their limitations?
6. When two contexts co-own part of a model, what additional mechanisms are needed to prevent Shared Kernel from becoming a source of cross-dependency?

**Suggested answers:**

- Question 1: Inventory is upstream because it owns and publishes the reservation outcome; Sales / Order consumes the event to update the order workflow. Event emission direction is not the sole criterion; ownership and meaning of the data form the basis.
- Question 2: Clarify what decision Sales needs to make. Inventory can provide availability results or reservation capabilities instead of exposing all internal data and rules.
- Question 3: Conformist fits when downstream can accept external semantics. ACL fits when it is necessary to translate or protect the internal model from unsuitable representations.
- Question 4: Consumers may assume only old values exist and not know how to handle new statuses. An unknown-value policy and compatibility testing are required.
- Question 5: Consumers publish testable expectations; providers use them to verify the contract meets use cases. It does not allow consumers to impose internal details or replace semantic negotiation.
- Question 6: Keep the Shared Kernel small, establish shared ownership, mandatory reviews, versioning, and impact testing across all consuming parties.

## Conclusion

Upstream and downstream clarify provider, consumer, and dependency relationships between bounded contexts. Contracts are commitments covering semantics, data, behavior, timing, operations, and change. Upstream usually owns the model and published contract; downstream owns its usage and local model while exercising influence through needs, testing, and negotiation. A context map is valuable when it reflects both these relationships and responsibilities, enabling teams to evolve the system while preserving domain model consistency.
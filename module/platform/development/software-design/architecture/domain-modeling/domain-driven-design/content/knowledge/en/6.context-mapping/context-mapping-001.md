# Context Map and Dependency Relationships

In Domain-Driven Design (DDD), each **Bounded Context** defines a boundary within which a domain model and a shared language have consistent meaning. When a system has multiple Bounded Contexts, models do not exist in complete isolation: they may exchange data, provide capabilities, share part of a model, or depend on each other's decisions.

A **Context Map** is a map that describes the Bounded Contexts and the relationships between them. It helps development teams see who provides information or capabilities to whom, how models are exchanged, which team holds decision-making authority, and where mechanisms are needed to protect the domain model. This map is a strategic design tool, while also providing a basis for designing integrations and organizing collaboration between teams.

A Context Map is useful when it can answer these questions:

- What Bounded Contexts exist within the scope of the system?
- What part of the business domain is each context responsible for?
- Which context provides data or services to which context?
- Which party has influence over the model, contracts, and change schedule?
- Do both parties share a common language and model, or is translation required?
- Is a dependency causing one team to slow down or forcing it to change along with another team?
- What collaboration or integration approach should be applied to protect the consistency of each model?

## 1. Bounded Context and Why a Context Map Is Needed

### 1.1. A Bounded Context Is the Boundary of a Model

A Bounded Context is a boundary within which a domain model, terminology, and rules are consistently defined. A term may carry different meanings in different contexts.

For example, in e-commerce:

- In the **Catalog Context**, `Product` describes the product being showcased: name, description, images, attributes, and category.
- In the **Inventory Context**, a product is viewed in terms of SKU, sellable quantity, storage location, and reservation status.
- In the **Ordering Context**, an order line item needs product information at the time of ordering, quantity, locked-in unit price, and related conditions.
- In the **Shipping Context**, goods are represented by package, weight, dimensions, address, and delivery requirements.

The same physical product may appear across these models, but each context only retains the concepts and rules necessary for its responsibility. If every team is forced to use a single `Product` model, changes in inventory can affect the catalog, while shipping requirements can make the ordering model hard to understand.

### 1.2. Context Map Shows Relationships Between Boundaries

Once Bounded Contexts have been identified, teams need to understand how they relate to one another. A Context Map places the contexts onto a single picture and represents the relationships between them.

A Context Map can record:

- **Boundaries and ownership:** context name, business responsibility, and owning team.
- **Dependency direction:** the upstream context provides capabilities or information; the downstream context consumes and is affected by them.
- **Relationship pattern:** two teams collaborating, sharing a model, one party supplying another, or the consuming party having to adapt to the supplier's model.
- **Integration mechanism:** API, events, batch, file exchange, or manual process.
- **Model protection approach:** data translation, Published Language, Open Host Service, or Anti-Corruption Layer.
- **Issues needing improvement:** tight coupling, unsynchronized changes, ambiguous language, or lack of contract ownership.

A Context Map does not necessarily describe every technical component in full detail. It focuses on the relationships between models and the teams responsible for them. Implementation details such as topics, endpoints, databases, or protocols can be linked in separate technical documentation.

### 1.3. A Context Map Is Not an Org Chart or Microservice Diagram

One department may own multiple Bounded Contexts; conversely, a single Bounded Context may require participation from multiple teams. Similarly, one Bounded Context may be deployed as multiple services, or multiple contexts may coexist within a single application.

Therefore:

- Do not infer Bounded Contexts solely from organizational structure.
- Do not assume every microservice is a Bounded Context.
- Do not draw an arrow merely because two services call each other's APIs; understand the underlying business relationship and decision-making authority.
- Do not use a Context Map to replace data flow diagrams, deployment diagrams, or network diagrams.

A technical diagram can show which system calls which system. A Context Map needs to additionally explain business meaning, model dependencies, and how teams manage those relationships.

## 2. Upstream and Downstream

Upstream and downstream are two relative roles in a relationship between contexts.

### Upstream

An **Upstream Context** is the side that provides capabilities, data, or a model upon which another context depends. Changes in upstream can affect downstream.

For example, the Catalog Context publishes product information so the Search Context can build indexes. In this relationship, Catalog is upstream relative to Search.

Upstream is typically responsible for:

- Defining and maintaining the model it owns.
- Publishing the contract or exchange mechanism that downstream can use.
- Notifying changes that affect consumers.
- Coordinating testing and incident handling according to the agreement between parties.

Upstream does not mean a higher-ranking manager, a more important team, or having total control over downstream. It is simply a role within a specific dependency relationship.

### Downstream

A **Downstream Context** is the side that consumes capabilities or information from upstream. It must handle the impact when upstream changes, unless both sides have appropriate coordination or isolation mechanisms.

For example, the Checkout Context uses pricing information from the Pricing Context to create an order. In this relationship, Pricing is upstream and Checkout is downstream.

Downstream needs to clarify:

- What data or behavior is actually needed from upstream?
- Which data structures, terms, or rules does it depend on?
- What level of latency, missing data, or version changes can be tolerated?
- How should the external model be translated into the internal model?
- Who is responsible when the contract changes or data is invalid?

### 2.1. Relationship Direction Is Not Equivalent to Data Flow Direction

A context can send data back to upstream, such as feedback, status, or processing results. The upstream/downstream roles describe dependency on capabilities and the authority to shape the model, not merely the direction of message transmission.

A relationship may involve multiple data flows, yet it is still necessary to clearly identify who provides the model or service that the other side depends on. If two contexts genuinely make decisions together and must coordinate closely, consider a Partnership instead of forcing one side to be labeled dominant.

### 2.2. A Context Can Hold Multiple Roles

The upstream or downstream role is determined per relationship pair. A single context can be upstream relative to one context while being downstream relative to another.

For example:

- Catalog is upstream relative to Search.
- Catalog can be downstream relative to Supplier Integration if it receives product information from suppliers.
- Ordering can be downstream relative to Pricing and Inventory, yet upstream relative to Fulfillment when emitting order-confirmed events.

When drawing a map, record the role on each relationship instead of attaching a fixed upstream/downstream label to an entire context.

## 3. Bounded Context Relationship Patterns

DDD provides several patterns to describe how teams and models collaborate. A pattern is not a decorative label; it expresses influence, how knowledge is shared, and how models are protected. A real-world relationship may combine multiple patterns across different dimensions.

### 3.1. Partnership

Partnership arises when two teams depend significantly on each other and need to succeed together. Neither side can unilaterally decide every change without severely impacting the other.

The two teams typically:

- Plan related changes together.
- Align on goals, priorities, and release schedules.
- Coordinate integration testing and incident handling.
- Discuss early when either side wants to change a model or contract.

Example: The Pricing Context and Promotion Context jointly share responsibility for calculating the final price of a complex campaign. A change in promotion stacking rules can affect both sides, so both teams need to coordinate design and releases.

Partnership fits when two-way dependency is substantive and both teams are capable of collaborating. If a relationship is merely called a Partnership without coordination mechanisms, shared schedules, and clear responsibilities, the two teams can still end up waiting on each other.

### 3.2. Shared Kernel

A Shared Kernel is a small part of a model or codebase jointly shared by two Bounded Contexts. Because a change in the shared part can affect both contexts, teams must agree on ownership and coordinate changes.

A Shared Kernel may include:

- A set of domain concepts understood identically by both sides.
- A few stable data types or value objects.
- A shared piece of source code with a shared testing process.
- A set of rules or schemas managed together.

Example: The Ordering Context and Billing Context agree to share a small library containing a `Money` representation with currency rules, precision, and basic arithmetic operations. Concepts of orders and invoices remain in each context's own model.

A Shared Kernel must be kept small and controlled:

- Only share parts that truly have the same business meaning.
- Have clear ownership and a change approval process.
- Run compatibility tests for all consuming contexts.
- Avoid putting an entire context's model into a shared library.

If two teams cannot coordinate change schedules, a Shared Kernel easily becomes a source of coupling and reduces independent development capability.

### 3.3. Customer-Supplier

In a Customer-Supplier relationship, upstream acts as the supplier and downstream acts as the customer using upstream's capabilities. Downstream can voice its needs and influence upstream's priorities through a clear working relationship.

Example: The Reporting Context needs order data from the Ordering Context. Reporting is the customer of the data; Ordering is the supplier. The two teams agree on the fields, events, latency, and change schedule that Reporting needs.

This relationship typically includes:

- A list of needs from downstream.
- Agreements on priorities, timelines, and service quality.
- A data or API contract.
- Notification and version management mechanisms.
- A feedback process when upstream fails to meet commitments.

Customer-Supplier works when both parties can negotiate and upstream is willing to consider downstream's needs. If upstream only prioritizes its own goals and does not accommodate downstream's needs, the relationship may turn into Conformist.

### 3.4. Conformist

Conformist occurs when downstream adopts upstream's model and representation without asking upstream to change to suit its own needs. Downstream builds its model based on the received data or contract.

Example: An internal application consumes a shipping provider's API. The API only provides a fixed delivery status model; the internal application uses those statuses directly because it has no ability to negotiate with the provider.

Benefits:

- Simpler integration since little translation layer needs to be built.
- Lower cost of designing and maintaining an intermediate model.
- Can suit generic problems or external capabilities that are not differentiators.

Risks:

- Upstream's model may not fit the internal language.
- Changes from upstream can propagate directly into downstream.
- Downstream may become locked into the provider's classifications, statuses, or assumptions.

Conformist is a deliberate choice when the cost of translation exceeds the benefit of protecting the model. If upstream's model distorts downstream's core concepts, consider an Anti-Corruption Layer.

### 3.5. Anti-Corruption Layer (ACL)

An Anti-Corruption Layer is a translation layer that protects downstream's internal model from an external model. It translates terminology, data structures, and business meaning from upstream into representations suited for downstream.

Example: A payment provider returns statuses `authorized`, `captured`, `voided`, `refunded` along with proprietary error codes. The Payment Integration Context translates them into internal concepts such as `PaymentAuthorized`, `PaymentSettled`, `PaymentCancelled`, or `RefundCompleted`, matching the exact meaning required by the internal payment domain.

An ACL may include:

- Adapters or gateways to communicate with the external system.
- Translators to convert schemas, enums, error codes, and units of measure.
- Mappers to convert between external and internal models.
- Rules to handle semantic differences, missing data, and communication errors.
- Contract tests to detect changes from upstream.

An ACL is not just renaming JSON fields. It must translate business meaning. For instance, a carrier's `shipped` status should not be mapped to `Delivered` if the goods have only just left the warehouse.

An ACL is especially useful when:

- Upstream is outside the organization's control.
- Upstream's model does not fit the internal language.
- The internal model is a core domain and needs protection.
- The provider may change schemas, statuses, or interpretations.

An ACL carries development and operational costs. For a simple, stable integration with minimal impact on the domain model, a large translation layer may not be worthwhile. Build an ACL where it protects critical consistency.

### 3.6. Open Host Service (OHS)

An Open Host Service is an interface or set of services designed by upstream so that multiple different contexts can integrate in a consistent way. Rather than creating a custom interface for each client, upstream publishes an intentional, managed service.

Example: The Catalog Context provides a product query API, a category lookup API, and a product-change event stream for Search, Recommendation, and Ordering.

A good OHS needs:

- A clear, stable, and documented contract.
- Defined access permissions, rate limits, and operational commitments.
- Compatibility and version management policies.
- Data provided in accordance with the published language committed by upstream.
- Support for multiple downstreams without letting each depend on internal details.

OHS is how upstream opens access for other contexts to use its capabilities. It does not have to be a REST API; it can be synchronous APIs, events, protocols, or other access mechanisms suited to the business domain.

### 3.7. Published Language (PL)

A Published Language is a published exchange language so independent contexts can understand and use it. It is typically expressed through schemas, message formats, terminology, and interpretation rules.

Example: The Ordering Context publishes an `OrderConfirmed` event with a versioned schema, order ID, confirmation timestamp, order line items, and locked-in pricing information. The Fulfillment Context and Customer Notification Context can consume that event without knowing Ordering's internal structure.

Published Language helps:

- Reduce dependency on upstream's internal model.
- Enable multiple downstreams to understand the same contract.
- Manage schema versions and changes intentionally.
- Establish a foundation for contract testing and asynchronous integration.

Published Language requires clear semantics. A syntactically valid schema can still cause misunderstandings if `status`, `amount`, or `effectiveAt` lack consistent business definitions.

OHS and Published Language often go together: OHS provides the public service, while PL defines the language used in communication. However, they are two distinct ideas. OHS focuses on how the service is delivered; PL focuses on how exchanged information is represented.

### 3.8. Separate Ways

Separate Ways describes the choice to let two contexts solve their needs independently without direct integration. This can make sense when the benefit of integration is lower than the cost of coordination and dependency.

Example: The HR department and the product analytics system both need a list of public holidays, but there is no business requirement for a single real-time data source. Each side can manage a dataset tailored to its own needs, provided discrepancies pose no significant risk.

Separate Ways can help:

- Reduce dependencies between teams.
- Allow each context to choose its own model and change cadence.
- Avoid integrating merely because two systems hold similar-looking data.

In return, duplicated data, repeated rules, or inconsistent results may occur. Evaluate discrepancy costs, synchronization needs, and business risks before choosing this option.

### 3.9. Comparing the Patterns

| Pattern | Primary Relationship | Model Handling | When to Consider |
|---|---|---|---|
| Partnership | Two teams coordinate closely and share responsibility for success | Agree on changes and coordinate design | Two-way dependency, aligned goals |
| Shared Kernel | Two contexts jointly own a small part of model/code | Controlled sharing and joint testing | A genuinely identical model part and good team collaboration |
| Customer-Supplier | Upstream supplies, downstream has a voice regarding needs | Contracts and priorities are negotiated | Upstream can accommodate internal customer needs |
| Conformist | Downstream accepts upstream's model | Directly use the provided model | Cannot negotiate and translation cost is negligible |
| Anti-Corruption Layer | Downstream protects its own model | Translate and convert semantics | Upstream's model is unsuitable or risks distorting the domain |
| Open Host Service | Upstream provides a shared interface | Public service and stable contract | Multiple downstreams need access to the same capability |
| Published Language | Parties exchange via a published language/schema | Schemas or messages with semantics and versioning | Need independent communication via APIs or events |
| Separate Ways | Two contexts do not integrate | Each side maintains its own model | Integration value is lower than dependency cost |

The patterns are not mutually exclusive. For instance, a Customer-Supplier relationship can use OHS and PL on the provider side; downstream can still use an ACL to translate PL into its internal model. A Shared Kernel can exist between two Partnership teams. Explicitly document which aspect of the relationship each pattern describes.

## 4. How to Read and Draw a Context Map

There is no single mandatory geometric notation for every Context Map. What matters is that the map has a legend, clear dependency directions, and understandable pattern names. Teams should agree on how to read arrows before using the map in discussions.

A simple convention:

- Each box is a Bounded Context.
- An arrow from upstream to downstream represents the direction of dependency on provided capabilities or models.
- The label on the arrow states the relationship pattern.
- Include the name of the team owning the context if helpful.
- Notes on APIs, events, schemas, or integration mechanisms can be added, without letting technical details overshadow business meaning.

Example diagram:

~~~mermaid
flowchart LR
    Catalog["Catalog Context<br/>Catalog Team"]
    Search["Search Context<br/>Discovery Team"]
    Ordering["Ordering Context<br/>Commerce Team"]
    Pricing["Pricing Context<br/>Pricing Team"]
    Inventory["Inventory Context<br/>Supply Team"]
    Fulfillment["Fulfillment Context<br/>Logistics Team"]
    Payment["Payment Provider<br/>External"]

    Catalog -->|"OHS + Published Language"| Search
    Pricing -->|"Customer-Supplier"| Ordering
    Inventory -->|"Published Language / Events"| Ordering
    Ordering -->|"Published Language: OrderConfirmed"| Fulfillment
    Payment -->|"Conformist or ACL on integration side"| Ordering
~~~

This diagram illustrates some possible relationships. It does not claim every e-commerce system has this exact structure. When applying it to a real system, confirm owners, contracts, dependency directions, and patterns through discussions with the teams.

### 4.1. Distinguishing Dependency Direction from Message Direction

In the diagram above, Ordering consumes prices from Pricing, so Pricing is upstream relative to Ordering. Yet Ordering may still send order information or feedback back to Pricing. Having messages flow in the opposite direction does not automatically reverse the upstream/downstream roles.

If one context both provides and consumes important capabilities of another context, draw separate relationships and explain each clearly. Avoid cramming everything into a single ambiguous arrow.

### 4.2. Annotating Relationships on the Map

For each connection, you can record:

| Information | Example |
|---|---|
| Upstream | Pricing Context |
| Downstream | Ordering Context |
| Exchanged capability | Price calculation for shopping cart |
| Pattern | Customer-Supplier |
| Interface | Quote API |
| Exchange language | Price Quote schema |
| Change authority | Pricing owns pricing rules; both teams align on contract changes |
| Quality of service | Agreed response time and availability |
| Risk | Rule changes cause orders to recalculate prices |
| Control mechanism | Contract tests, versioning, and change notifications |

Not every Context Map needs every column. Choose enough information for teams to understand the relationship and decide on next steps.

## 5. Process for Building a Context Map

### Step 1: Define the Goal and Scope of the Map

Clarify whether the map serves domain discovery, integration design, restructuring, or improving team collaboration. Define the products, systems, business groups, and timeframe within scope.

An enterprise-wide map can be useful for strategy but too large for detailed discussion. You can create an overview map first, then create sub-maps for a specific journey or business area.

### Step 2: List the Bounded Contexts

For each context, record its name, purpose, key language, responsibilities, owner, and boundaries. If a team uses multiple meanings for the same term, clarify them before concluding that the context is stable.

Do not rush to merge two contexts just because they share a database or a data object. Likewise, do not rush to split a context just because two teams use different technologies.

### Step 3: Find Actual Dependencies

Ask each team:

- Which context needs data or decisions from another context to fulfill its responsibilities?
- Is data fetched on demand, via events, on a schedule, or manually?
- Who owns the definitions and rules of the data?
- If the provider changes, how is the consumer affected?
- Are there hidden dependencies via database tables, reports, files, or staff operations?

Observe business flows and incident cases to uncover dependencies that system diagrams might not show.

### Step 4: Identify Upstream, Downstream, and Influence

For each context pair, identify who provides the capability or model, who consumes it, and who has authority over change decisions. If both sides depend on each other and need coordination, record bidirectional collaboration.

Do not rely solely on API call direction. A context may call another context's API while actually being the party that shapes the contract or owns the policy. Ask who controls the model and who must adapt when changes occur.

### Step 5: Choose Patterns to Describe Relationships

Discuss how the two sides work together:

- Do they coordinate like a Partnership?
- Do they share part of a model like a Shared Kernel?
- Can downstream negotiate needs like Customer-Supplier?
- Is downstream forced to accept the model like Conformist?
- Is an ACL needed to protect the internal model?
- Should upstream publish an OHS and PL?
- Can Separate Ways be chosen because integration is not worthwhile?

A single relationship can have different collaboration and integration patterns. For example, two teams may have a Customer-Supplier relationship for prioritization while exchanging data using a Published Language.

### Step 6: Document Integration Mechanisms and Contracts

For relationships requiring integration, specify interfaces, schemas, events, frequency, latency, access permissions, error handling, backward compatibility, and change processes. Identify which data is the source of truth and which context is responsible for validating data meaning.

### Step 7: Mark Risks and Bottlenecks

Look for relationships with:

- Dependency on an upstream team without responsiveness commitments.
- Multiple downstreams impacted together by unannounced changes.
- A shared model that is too large or hard to change.
- Exchanged data lacking clear semantics or an owner.
- One context having to directly understand another context's internal model.
- Manual integration or data duplication creating hard-to-control discrepancies.

### Step 8: Validate with Teams and Maintain the Map

Present the map to context owners and relevant teams for verification. Confirm names, responsibilities, patterns, dependency directions, and contracts. Record the update date, verifier, and remaining assumptions.

The Context Map needs to be updated when new contexts emerge, ownership changes, models change, providers change, or a dependency is removed. If the map no longer reflects reality, it will lead to flawed architectural decisions.

## 6. Example Analyzing a Specific Relationship

Suppose the Ordering Context needs to know available inventory before confirming an order.

### 6.1. Describe the Business Need

Ordering needs to know whether products can be sold at the time a customer places an order. Inventory owns quantity, reservation, adjustment, and stock status information. Ordering should not calculate inventory itself from Inventory's internal tables.

### 6.2. Identify Roles

- Inventory is upstream because it owns inventory capabilities and rules.
- Ordering is downstream because it uses the result to decide whether to accept the order.
- Both sides need to agree on the meanings of `available`, `reserved`, and `out of stock`.

### 6.3. Choose Patterns

If the Ordering team can negotiate needs and Inventory commits to providing a suitable contract, the relationship can be Customer-Supplier. Inventory can provide an API for checking and reserving stock, or publish events via a Published Language.

If Inventory is an external vendor system with a hard-to-change model, Ordering can place an ACL at the integration boundary to translate statuses and terms into its internal model.

If both teams frequently must jointly design reservation and order confirmation rules, they may need a Partnership mechanism for related changes. This collaboration pattern does not necessarily replace the OHS/PL contract used for integration.

### 6.4. Clarify the Contract

An inventory contract needs to clarify:

- Is `availableQuantity` the sellable quantity or the physical quantity in the warehouse?
- When checking inventory, is the quantity immediately reserved or is it only a point-in-time result?
- How long does a reservation last?
- What happens if two customers order the last item at the same time?
- When a reservation request fails, what error codes and information does Ordering receive?
- Does Inventory emit an event when a reservation expires or is cancelled?
- How does Ordering handle delayed or duplicate responses?

These questions show that an integration contract must describe business semantics and lifecycles, not merely list data fields.

## 7. Using Context Map to Identify and Improve Dependencies

A Context Map does not just document the current state. It helps teams see where collaboration or model boundaries need to change.

### Overly Tight Coupling

If downstream accesses the database directly or uses upstream's internal classes, internal changes can cause cascading failures. Consider a public contract, Published Language, or ACL depending on the degree of protection needed.

### Upstream Becomes a Bottleneck

If multiple downstreams must wait for one upstream team to prioritize changes, system-wide delivery time can stretch. Clarify needs, commitments, and prioritization under Customer-Supplier; if both sides depend deeply on each other, consider Partnership.

### Shared Kernel Grows Too Large

When the shared part contains more and more concepts, every change requires multi-team coordination. Review which concepts truly share the same meaning, which should belong to separate models, and what should be exchanged via contracts.

### External Model Distorts Internal Domain

If downstream must directly use a vendor's status codes, terminology, or structures, the internal model easily reflects external constraints. An ACL can provide an intentional translation layer.

### Integration Does Not Create Enough Value

Two contexts may hold some similar data without needing immediate synchronization. If integration, operational, and coordination costs exceed the benefits, Separate Ways can be a sensible choice.

### Missing Published Language

If each downstream independently interprets an ambiguous schema, the same field can take on multiple interpretations. Publish terminology, schemas, versioning rules, and valid examples.

## 8. Impact on Team Strategy and System Design

Relationships in a Context Map reflect how collaboration is organized. This is a vital part of strategic design.

- **Partnership** requires aligned goals and coordinated planning across teams.
- **Shared Kernel** requires shared ownership and joint testing mechanisms.
- **Customer-Supplier** requires managing needs, priorities, and service commitments.
- **Conformist** requires downstream to accept a degree of dependency on upstream's model.
- **ACL** requires downstream to invest in translating and protecting its own model.
- **OHS and PL** require upstream to manage public interfaces and exchange languages.
- **Separate Ways** requires the organization to accept a controlled level of duplication or divergence.

From there, teams can examine:

- Who owns each Bounded Context and integration contract?
- Which team has decision-making authority over model changes?
- Which changes require coordination before release?
- Which contexts need independent deployment?
- Which contexts need regular domain expert involvement?
- Which teams need to invest in contract testing, observability, and integration error handling?

A Context Map can also help uncover organizational risks: one team supporting too many downstreams, multiple teams editing the same model, or a critical capability lacking clear ownership.

## 9. Common Mistakes When Building a Context Map

**Only drawing boxes and connecting lines.** A map without clear meanings, dependency directions, and patterns is hard to use for decision-making. Document the responsibilities and rationale of each relationship.

**Confusing upstream with the system sending requests.** API call direction does not always reflect authority to shape the model. Identify who owns the capability and who must adapt when the contract changes.

**Treating one context as upstream in every relationship.** Upstream/downstream roles depend on the context pair and capability in question. A context can hold multiple roles.

**Using a single shared model for all contexts.** Identical words do not prove identical meanings. Share only when concepts truly share semantics and the benefit outweighs coordination cost.

**Creating an ACL for every integration.** An ACL adds value when protecting a model or translating semantics is needed. Using it for every simple case increases code and operational overhead.

**Treating OHS as just a REST API.** OHS is a public service designed for multiple clients. Its implementation can be an API, events, or another mechanism.

**Treating Published Language as just a schema.** A schema needs semantics, compatibility rules, and interpretation guidelines. Otherwise, parties can still misunderstand each other despite valid structure.

**Confusing Shared Kernel with a shared utility library.** A Shared Kernel is a model part shared by contexts, requiring change and business-meaning management. A shared technical library is not automatically a Shared Kernel.

**Integrating everything just because you can.** Every integration adds contracts, operations, and dependencies. Prove the value before connecting two contexts.

**Not updating the map.** An outdated Context Map can mislead newcomers about ownership and dependency paths. Identify who updates it and what events trigger a review.

## 10. Context Map Documentation Template

You can start with a simple table:

| Upstream | Downstream | Capability or Information | Pattern | Exchange Mechanism | Risks / Action Items |
|---|---|---|---|---|---|
| Catalog | Search | Product and category information | OHS + Published Language | API and events | Manage schema versioning |
| Pricing | Ordering | Price quotes and applicable conditions | Customer-Supplier | Quote API | Define quote validity period |
| Inventory | Ordering | Stock reservation capability | Customer-Supplier | API and events | Handle concurrent reservations and expiration |
| Ordering | Fulfillment | Confirmed orders | Published Language | Domain Event | Manage duplicate events and ordering |
| Payment Provider | Payment Integration | Payment transaction results | Conformist + ACL | External API | Translate statuses and error codes |

This table is an example. In a real system, confirm each relationship with context owners and record the source of information.

Minimal template for a context:

~~~text
BOUNDED CONTEXT
- Name:
- Business purpose:
- Responsibilities:
- Key terminology:
- Owning team / person:
- Out of scope:

RELATIONSHIPS WITH OTHER CONTEXTS
- Upstream:
- Downstream:
- Exchanged capability or data:
- Pattern:
- Contract / exchange language:
- Model translation approach:
- Change authority and coordination mechanism:
- Unresolved risks and issues:

MAP MANAGEMENT
- Verifier:
- Updated date:
- Review triggers:
~~~

## 11. Self-Check Criteria

Before using a Context Map to guide design or team organization, ask yourself:

- Does each box genuinely represent a Bounded Context with a consistent model and meaningful language?
- Are the responsibilities and owners of each context clear?
- Does each relationship explain the capability or model that downstream depends on?
- Are upstream and downstream roles defined per relationship?
- Has dependency direction been distinguished from data or request transmission direction?
- Does the chosen pattern reflect how teams actually collaborate and their influence?
- Do exchange contracts have semantics, versions, and compatibility rules?
- Does the internal model need protection via an ACL?
- Is sharing a Shared Kernel genuinely worth the coordination cost?
- Have hidden dependencies, bottlenecks, and manual integrations been identified?
- Does the map have a legend, verifier, and update date?
- Has it been decided who will update the map when boundaries or relationships change?

A good Context Map helps everyone understand how domain models relate to each other and who is responsible for each relationship. When dependencies are clearly visible, teams can choose appropriate collaboration methods, manage contracts intentionally, and protect the distinct language of each Bounded Context across the entire Domain-Driven Design system.
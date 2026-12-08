# Managing Context Maps, Glossaries, and Business Examples Alongside Code

Domain-Driven Design (DDD) requires continuous collaboration among domain experts, developers, testers, architects, and teams owning different Bounded Contexts. A domain model is useful only when everyone shares the same understanding, knows responsibility boundaries, and can trace a business rule to how it is enforced in the system.

Three types of documentation maintain that shared understanding: the **Context Map**, the **glossary (Ubiquitous Language)**, and **business examples**. The Context Map shows how models and teams relate to one another. The glossary clarifies what a term means inside each context. Business examples show what outcomes rules produce in concrete situations. When these artifacts are linked with code, API contracts, and tests, they become a verifiable part of development rather than forgotten notes.

This lesson explains how to build, use, and maintain those three documentation types in a DDD team. The running example uses an e-commerce platform with Sales, Inventory, Payments, and Delivery; illustrative context names and rules should be adapted to your organization’s actual language.

## Learning Objectives

After this lesson, you will be able to:

- Explain the distinct roles of a Context Map, a glossary, and business examples.
- Run workshops to discover contexts, upstream/downstream relationships, and integration contracts.
- Record term meanings per Bounded Context instead of forcing a global definition.
- Use examples, counterexamples, and decision tables to clarify business rules.
- Link terms and examples to Aggregates, packages, APIs, event schemas, and tests.
- Identify the owner, status, version, and review triggers for each artifact.
- Keep documentation close to code via docs-as-code and review practices.
- Detect stale, contradictory, or behavior-drifted documentation.
- Resolve terminology disagreements across teams while preserving model boundaries.
- Create traceability from business questions to decisions and tests.

## 1. Three Artifact Types Answer Three Different Questions

Do not cram everything into one architecture diagram or one long wiki page. Each artifact answers a specific question and should link to the others.

| Artifact | Primary Question | Content to Record | Primary Audience |
| --- | --- | --- | --- |
| Context Map | How do Bounded Contexts relate and depend on each other? | Boundaries, relationships, upstream/downstream, contracts, integration mechanisms, owners | Domain experts, architects, team leads, developers |
| Glossary / Ubiquitous Language | What does a term mean in this context? | Definitions, examples, counterexamples, synonyms, code/API names | Whole team and stakeholders |
| Business Examples | How are rules applied in concrete situations? | Given/When/Then, decision tables, input data, outcomes, exceptions | Domain experts, developers, testers, product owners |

These three artifacts complement one another:

- The Context Map shows that Sales receives stock reservation results from Inventory over an integration contract.
- The glossary explains that Reservation is a time-bounded commitment to hold stock, while Order is a purchase request owned by Sales.
- Business Examples specify when an Order moves to `PENDING_CONFIRMATION`, when it becomes `CONFIRMED`, and what happens if the reservation expires.

No single artifact replaces the other two. A Context Map does not explain every rule inside a use case. A glossary does not describe full processing flows. Business examples do not by themselves establish ownership across teams.

## 2. A Context Map Maps Relationships Between Models

A Context Map describes how Bounded Contexts interact and influence each other. It helps teams recognize where integration contracts exist, where language translation is required, and where dependencies pose risks.

A Context Map may include:

- Bounded Context names and the business capabilities they own.
- Teams or roles accountable for each context.
- Data sources and decisions owned by each context.
- Relationships between contexts.
- Upstream and downstream roles in each relationship.
- Integration Contracts: APIs, commands, events, or batch interfaces.
- How language/data is translated at boundaries.
- Related risks, assumptions, and architectural decisions.

### E-Commerce Context Map Example

Suppose the system has these contexts:

| Bounded Context | Primary Responsibility | Owned Data / Decisions |
| --- | --- | --- |
| Catalog | Product information and presentation | Product description, category, searchable attributes |
| Sales | Purchase intake and Order lifecycle | Order, OrderLine, accepted order prices |
| Inventory | Allocatable stock and reservations | Stock allocation, Reservation, expiry |
| Payments | Authorizing, capturing, and refunding money | Payment, Authorization, Capture, Refund |
| Delivery | Creating and tracking shipments | Shipment, carrier booking, delivery status |

Relationships can be recorded as follows:

| Upstream | Downstream | Relationship | Contract |
| --- | --- | --- | --- |
| Catalog | Sales | Published Language / Open Host Service | Product query/API and ProductChanged event |
| Inventory | Sales | Customer-Supplier | ReserveStock command, InventoryReserved/ReservationRejected |
| Payments | Sales | Customer-Supplier | AuthorizePayment command, PaymentAuthorized/PaymentDeclined |
| Sales | Delivery | Customer-Supplier | CreateShipment command, ShipmentCreated |
| Delivery | Sales | Published Language | Shipment status events |

This table is illustrative. Upstream/downstream must be determined by decision authority and the power to change contracts within a specific organization—not inferred solely from arrow directions in a diagram.

### Context Map Diagram

~~~mermaid
flowchart LR
    Catalog["Catalog Context"] -->|"Product API / events"| Sales["Sales Context"]
    Sales -->|"ReserveStock command"| Inventory["Inventory Context"]
    Inventory -->|"Reservation result"| Sales
    Sales -->|"AuthorizePayment command"| Payments["Payments Context"]
    Payments -->|"Payment result"| Sales
    Sales -->|"CreateShipment command"| Delivery["Delivery Context"]
    Delivery -->|"Shipment events"| Sales
~~~

The diagram is only a high-level view. Alongside each relationship, documentation should note contract ownership, versioning, retry mechanisms, timeouts, and handling when a consumer cannot proceed.

### Specifying Relationship Patterns

A Context Map can use relationship patterns to describe how two teams collaborate:

| Pattern | Collaboration Meaning | What to Document |
| --- | --- | --- |
| Partnership | Two teams coordinate and succeed/fail together toward a shared goal | Shared goal, how changes are coordinated, decision makers |
| Shared Kernel | Two teams jointly own a controlled shared part of the model | Shared model scope, review rights, change process |
| Customer-Supplier | Upstream provides capabilities/contracts; downstream consumes | Downstream needs, upstream commitments, priorities and SLAs |
| Conformist | Downstream adopts the upstream model without controlling it | Dependency risks, change limits, plans to reduce coupling |
| Anti-Corruption Layer (ACL) | Downstream translates external models into internal language | Mapping, adapter placement, rules blocking external model leakage |
| Open Host Service (OHS) | Upstream provides a stable interface for multiple consumers | API/event contracts, versions, compatibility |
| Published Language | Parties use a documented, shared exchange language | Schema, semantics, versions, payload examples |
| Separate Ways | Two contexts need no direct integration | Non-shared data, independence rationale, responsibility limits |

There is no need to label every connector with a pattern. Use patterns only when they explain power dynamics, accountability, or risks in the relationship.

### Distinguishing Data Direction from Dependency Direction

An event may flow from Inventory to Sales while Sales sends commands to Inventory. Bidirectional messaging does not erase ownership: Inventory still decides whether a Reservation is created; Sales still decides Order status. Record who owns each decision and who consumes each outcome instead of merely drawing arrows.

## 3. Running Workshops to Create and Update the Context Map

A Context Map should not be drawn alone by someone looking only at service diagrams. It needs people who understand the business, people accountable for models, people familiar with integration, and representatives from involved teams.

### Before the Workshop

Prepare:

- An important business workflow, such as Place Order.
- A list of terms currently causing confusion.
- Events that occur and commands commonly sent.
- Existing APIs or event contracts.
- Pain points around coordinating releases, incidents, or schema changes.
- Representatives from upstream and downstream teams.

Do not start with the list of existing microservices. Start with business activities and decisions so existing deployment boundaries are not mistaken for proper model boundaries.

### During the Workshop

A useful workflow:

1. List business capabilities and the outcomes each capability is accountable for.
2. Group behaviors, terms, and rules into Bounded Contexts with consistent models.
3. Identify owners of data and decisions in each context.
4. Draw relationships and mark upstream/downstream.
5. Select relationship patterns where they clarify collaboration.
6. Record API, command, event, or batch contracts in use.
7. Mark language translation points, ACLs, shared kernels, and snapshot data.
8. List unresolved questions and owners accountable for answering them.

### After the Workshop

- Place the diagram where teams can review and edit it.
- Assign identifiers to contexts and relationships if traceability is needed.
- Link to relevant glossaries, contracts, ADRs, and examples.
- Record update date, owner, and confirmation status.
- Turn unclear questions into verification tasks rather than turning assumptions into facts.

### Context Maps Must Describe Changeable Relationships

A relationship record can include these fields:

| Field | Example |
| --- | --- |
| Relationship ID | REL-SALES-INVENTORY |
| Upstream | Inventory |
| Downstream | Sales |
| Pattern | Customer-Supplier |
| Contract | ReserveStock v1, InventoryReserved v1 |
| Transport | HTTP command + broker event |
| Translation | Sales Reservation Result Adapter |
| Owner | Inventory integration owner |
| Failure behavior | Timeout, retry with same idempotency key, PENDING state |
| Review trigger | Change to reservation lifecycle or contract schema |

These fields clarify what must be known when a team intends to modify a contract. Not everything has to sit on the diagram; details can live in a table linked from the diagram.

## 4. Glossaries and Ubiquitous Language Must Be Bound to Contexts

Ubiquitous Language is the shared language used in conversations, documentation, and code within a Bounded Context. A glossary records terms so newcomers, other teams, and stakeholders understand proper usage.

Crucially, **one word can carry different meanings across different contexts**. Do not create a system-wide dictionary forcing every team to share one definition if their models differ.

### Example: Same Word, Different Models

| Term | Catalog Context | Sales Context | Inventory Context |
| --- | --- | --- | --- |
| Product | Item described and searched | Product info snapshotted into OrderLine at purchase time | Allocatable SKU/stock item |
| Available | Displayable or purchasable per catalog rules | Checkout can proceed per received info | Quantity reservable at check time |
| Price | Displayed or list price | Accepted price stored on the order | May have no meaning in stock model |
| Reservation | May not exist in context | Reservation result referenced in workflow | Commitment holding stock until expiry |
| Customer | Customer profile and segment | Party placing Order subject to sales terms | May be only a reference for allocation policy |

A glossary does not aim to collapse all words into one model. It helps spot where words look identical while meanings differ and records how translation occurs across boundaries.

### Glossary Entry Template

A term should contain enough information for readers to use it properly:

| Field | Content |
| --- | --- |
| Term ID | SALES-TERM-ORDER |
| Term | Order |
| Context | Sales |
| Definition | Purchase request accepted by Sales with managed lifecycle |
| Examples | Order in DRAFT, PENDING_CONFIRMATION, CONFIRMED |
| Counterexamples | An unsubmitted Cart is not an Order |
| Related terms | OrderLine, Confirmation, Cancellation |
| Code mapping | `sales.order.Order`, `OrderStatus` |
| API/event mapping | `OrderPlaced`, `OrderConfirmed` |
| Owner | Sales domain owner |
| Status | Proposed / Confirmed / Deprecated |
| Last reviewed | Most recent review date |

This template can be simplified for small projects. The most critical fields are term, context, definition, examples/counterexamples, and owner.

### Define Using Examples and Counterexamples

The definition “Reservation is holding stock” is still too vague. Clarify it:

- Example: Inventory holds 3 units of SKU A for Order 123 until 10:30 UTC.
- Counterexample: Sales reads availability = 3 without sending a reserve command; that is not a Reservation.
- States: `REQUESTED`, `RESERVED`, `RELEASED`, `EXPIRED`.
- Owner: Inventory Context.
- Condition: only a Reservation in `RESERVED` state and not yet expired can be confirmed under policy.

Examples and counterexamples distinguish a concept from closely related terms.

### Avoid Ambiguous Synonyms

If the team uses “đơn,” “order,” “purchase,” and “booking” interchangeably, establish which word is primary inside the context and which are aliases or different concepts. Never assume near-synonyms refer to the same term.

A good glossary also lists terms not to use in a context if they cause confusion. For instance, in Inventory, use `StockItem` or `SKU` instead of `Product` if the model does not manage Catalog’s commercial descriptions.

## 5. Business Examples Turn Terms into Verifiable Rules

The glossary explains concepts; business examples explain how concepts operate in concrete situations. Examples must be detailed enough for domain experts to confirm and for developers/testers to convert into testable behavior.

A good example typically includes:

- Context and initial state.
- Triggering condition or event.
- Requested action.
- Expected outcome.
- Emitted side effects or events.
- Rejection cases and reasons.
- Timestamps, quantities, currencies, or versions if they affect the decision.

### Example Mapping

Example Mapping is a collaborative technique to clarify a user story using four cards/groups:

- **Story:** the behavior under discussion.
- **Rules:** business rules governing the behavior.
- **Examples:** scenarios illustrating each rule.
- **Questions:** unclear items needing expert confirmation.

Example story: “Confirm an order once stock is reserved and payment is authorized.”

| Group | Content |
| --- | --- |
| Story | Sales confirms Order after fulfillment conditions are met |
| Rule 1 | Order is confirmed only when Inventory holds a valid Reservation |
| Rule 2 | Reservation must still be valid when Sales processes the result |
| Rule 3 | Payment must have AUTHORIZED status per Payments contract |
| Example | Reservation R-10 active and Payment P-20 AUTHORIZED → Order can be CONFIRMED |
| Example | Reservation EXPIRED → Order cannot be CONFIRMED |
| Question | If Payment is AUTHORIZED but reservation expires before confirmation, what compensation runs? |

Unanswered questions must be recorded with an assignee and verification deadline. Never plug in a technical guess and treat it as business policy.

### Given/When/Then

Once rules are clear, they can be expressed as structured examples:

~~~gherkin
Feature: Confirm an order

  Rule: An order requires a valid inventory reservation
    Scenario: Confirm when reservation and payment are valid
      Given order "ORD-123" is pending confirmation
      And reservation "RES-10" is reserved until "10:30Z"
      And payment "PAY-20" is authorized
      When Sales processes the fulfillment result at "10:15Z"
      Then order "ORD-123" becomes confirmed
      And an OrderConfirmed event is recorded

    Scenario: Reject confirmation after reservation expiry
      Given order "ORD-123" is pending confirmation
      And reservation "RES-10" expired at "10:00Z"
      And payment "PAY-20" is authorized
      When Sales processes the fulfillment result at "10:15Z"
      Then order "ORD-123" is not confirmed
      And the reason is "RESERVATION_EXPIRED"
~~~

Gherkin is a way to express examples; it does not automatically prove tests ran. Step definitions must invoke actual application use cases or test adapters, not just verify string matches.

### Decision Table for Stock Reservation Timing

| Reservation status | Not expired? | Payment status | Sales outcome |
| --- | --- | --- | --- |
| RESERVED | Yes | AUTHORIZED | Can confirm if Order remains valid |
| RESERVED | No | AUTHORIZED | Do not confirm; handle authorization per workflow |
| RELEASED | No | AUTHORIZED | Do not confirm |
| RESERVED | Yes | DECLINED | Do not confirm; request reservation release |
| EXPIRED | No | PENDING | Wait or close upon deadline |

Tables should cover meaningful business combinations rather than uselessly enumerating every data permutation. Domain experts confirm outcomes; developers determine execution; testers ensure branches are verified.

## 6. Linking Context Maps, Glossaries, Examples, and Code

Documentation becomes useful when readers can travel from concept to implemented behavior and back.

A traceability path might look like:

1. Context Map shows Sales depends on Inventory via the Reservation contract.
2. Glossary defines Reservation, Reserved, Expired, and Order.
3. Example Mapping captures the rule that Order requires a valid Reservation.
4. API/event contract defines Reservation ID, status, `expiresAt`, and version.
5. Application code processes the result.
6. Tests prove every example and counterexample.

### Example Mapping from Terms to Code

| Business concept | Context | Code artifact | Contract/test |
| --- | --- | --- | --- |
| Order | Sales | `sales.order.Order` | `OrderAggregateTest` |
| Reservation | Inventory | `inventory.reservation.Reservation` | `ReservationExpiryTest` |
| Reservation result | Sales integration adapter | `ReservationGateway` | `ReservationContractTest` |
| Order confirmation rule | Sales | `ConfirmOrder` | `ConfirmOrderAcceptanceTest` |
| Order confirmed | Sales | `OrderConfirmed` | `OrderEventMappingTest` |

Class names are not business definitions. The glossary explains meaning; code implements execution. If code and glossary no longer align, identify which artifact is wrong and fix both in the same change.

### Java Example at the Sales Boundary

Sales does not query Inventory tables. It uses a port expressing its business need:

~~~java
public interface ReservationGateway {
    ReservationEvidence findReservation(ReservationId reservationId);
}

// Value Object owned by the Sales context.
public record ReservationEvidence(
    ReservationId reservationId,
    boolean reserved,
    Instant expiresAt
) {
    public boolean isValidAt(Instant now) {
        return reserved && now.isBefore(expiresAt);
    }
}

public record PaymentAuthorizationEvidence(boolean authorized) {}
~~~

The integration adapter translates external status into Sales’s language. For example, it might map `InventoryReservationStatus.RESERVED` to `ReservationEvidence(reservationId, true, expiresAt)`. Inventory’s enum appears only inside the adapter; the Sales aggregate never depends on Inventory’s internal domain types.

Application service orchestrates the use case:

~~~java
public final class ConfirmOrder {
    private final OrderRepository orders;
    private final ReservationGateway reservations;
    private final PaymentGateway payments;

    public ConfirmOrder(
        OrderRepository orders,
        ReservationGateway reservations,
        PaymentGateway payments
    ) {
        this.orders = orders;
        this.reservations = reservations;
        this.payments = payments;
    }

    public void handle(ConfirmOrderCommand command) {
        Order order = orders.get(command.orderId());

        ReservationEvidence reservation =
            reservations.findReservation(order.reservationId());

        PaymentAuthorizationEvidence payment =
            payments.findPayment(order.paymentId());

        order.confirm(
            reservation,
            payment,
            command.processedAt()
        );

        orders.save(order);
    }
}
~~~

The aggregate protects local decisions based on received contract data:

~~~java
public void confirm(
    ReservationEvidence reservation,
    PaymentAuthorizationEvidence payment,
    Instant now
) {
    if (status != OrderStatus.PENDING_CONFIRMATION) {
        throw new OrderCannotBeConfirmed(id, status);
    }
    if (!reservation.isValidAt(now)) {
        throw new ReservationNotValid(id);
    }
    if (!payment.authorized()) {
        throw new PaymentNotAuthorized(id);
    }

    status = OrderStatus.CONFIRMED;
    domainEvents.add(new OrderConfirmed(id, now));
}
~~~

This example is simplified to illustrate mapping. In asynchronous systems, Sales typically receives outcomes via Integration Events and persists workflow state; it should not call multiple synchronous APIs inside an Aggregate or hold database transactions open across network calls. The application layer must handle timeouts, versioning, idempotency, and late-arriving outcomes. Confirmation must rely on sufficiently fresh data per the agreed contract.

### Linking with Stable IDs

IDs such as these can be used:

- Context: `CTX-SALES`, `CTX-INVENTORY`.
- Relationship: `REL-SALES-INVENTORY`.
- Term: `TERM-INVENTORY-RESERVATION`.
- Rule: `RULE-SALES-CONFIRM-ORDER-01`.
- Example: `EX-SALES-CONFIRM-ORDER-VALID-01`.
- Contract: `CONTRACT-INVENTORY-RESERVATION-V1`.
- Decision: `ADR-024-RESERVATION-OWNERSHIP`.

Stable IDs allow linking from docs to PRs, tests, ADRs, and contracts even when titles or file paths change. Do not create IDs for every sentence; use them only where cross-artifact traceability adds value.

## 7. Recording Relationships and Decisions, Not Just Final Results

The Context Map and glossary answer “how do we currently understand the model?” An Architecture Decision Record (ADR) or decision log answers “why was this approach chosen and what alternatives were considered?”

A decision record may capture:

- Relevant contexts and relationships.
- Problem to solve.
- Options considered.
- Decision and rationale.
- Consequences, risks, and revisit conditions.
- Participants and decision date.

For example, the team decides Inventory owns `Reservation` because Inventory controls quantities and expiry. Sales stores only the reservation reference and outcome. Another option was letting Sales manage stock quantities directly; that was rejected because Sales does not own allocation data and would risk race conditions.

An ADR is not the place to repeat the entire glossary or code. It records decision rationale and links to detailed artifacts.

### When Is an ADR Needed?

- Selecting or changing a Bounded Context boundary.
- Shifting a relationship from Conformist to ACL.
- Creating or removing a Shared Kernel.
- Switching from synchronous APIs to event-driven integration.
- Changing source of truth or data ownership.
- Modifying a contract affecting multiple consumers.
- Accepting consistency lag or a new failure mode.

No ADR is needed for minor renames. Use one when a decision has long-term impact or needs preserved context for future readers.

## 8. Organizing Documentation Near Source Code

Documentation should be easy to find, easy to review, and updated alongside related changes. One approach is storing Markdown, Mermaid, OpenAPI, AsyncAPI, and ADRs inside the context repository or a clearly owned documentation repository.

Example structure:

~~~text
docs/
  domain/
    context-map/
      overview.md
      relationships/
        sales-inventory.md
        sales-payments.md
    glossary/
      sales.md
      inventory.md
      payments.md
    examples/
      sales/
        confirm-order.md
      inventory/
        reserve-stock.md
    decisions/
      ADR-024-reservation-ownership.md
  contracts/
    inventory/
      reserve-stock.yaml
      inventory-reserved.schema.json
~~~

This is a suggested layout, not a mandatory structure. Docs can live in each repo when contexts have independent owners. If the Context Map requires a system-wide view, a summary page linking to each context’s authoritative source is helpful.

### Docs-as-Code

Storing text documentation in Git brings:

- Pull requests and reviews just like code.
- Change history and authorship.
- Clear diffs for glossaries, diagrams, and examples.
- Links to commits, tests, and contracts.
- Automated format, link, and schema checks in CI.
- Easy branch-based previews.

However, docs-as-code does not mean every domain expert must edit Markdown directly. They can review content via PRs, workshops, or collaboration tools; developers or technical writers help turn outcomes into versioned artifacts.

### What Can Be Checked Automatically?

CI can verify:

- Markdown formatting errors or broken internal links.
- Mermaid diagram syntax parsing.
- Valid OpenAPI/AsyncAPI/schemas.
- Unique IDs in example files.
- Required context and owner fields in glossary entries.
- Contract examples matching schemas.
- Tests referencing rule/example IDs if traceability is enforced.

CI cannot verify whether a definition matches business meaning. Domain expert review remains essential.

## 9. Collaboration Workflow from Discovery to Code Change

A working cycle can follow these steps:

### Before Writing Code

1. Product owner or domain expert describes the scenario and desired outcome.
2. Team clarifies terms and updates the glossary if concepts are new or ambiguous.
3. Update the Context Map if changes affect boundaries or inter-context relationships.
4. Use Example Mapping to identify rules, examples, counterexamples, and questions.
5. Record an architectural decision if long-term trade-offs exist.

### During Implementation

1. Name classes, methods, events, and packages using the context’s Ubiquitous Language.
2. Keep Aggregates protecting the invariants described in rules.
3. Define contracts and mappings at integration boundaries.
4. Write tests from confirmed business examples.
5. When new edge cases emerge, return to domain experts to verify.

### During Review and Release

1. Reviewers check whether code expresses the proper terminology.
2. Domain experts confirm rules and examples remain accurate.
3. Team owners review Context Map/contracts if relationships changed.
4. Update glossary, examples, ADRs, and schemas in the same change when needed.
5. Post-deployment, observe actual behavior and note gaps against initial assumptions.

Not every PR needs to touch all three artifacts. Update only affected documentation, while checking impact on related artifacts.

## 10. Managing Change and Term Lifecycles

Terms and context relationships evolve as the organization deepens its domain understanding. Glossaries need statuses to distinguish agreed definitions from exploratory hypotheses.

A simple lifecycle:

| Status | Meaning | How to Use |
| --- | --- | --- |
| Proposed | Term or definition being proposed | Used in discussion, not yet standard |
| Confirmed | Agreed by domain experts and team | Used in code, contracts, and documentation |
| Deprecated | No longer recommended | Kept only to explain legacy docs and migrations |
| Retired | No longer used in the current system | Archived if needed for audit |

When changing a term:

- Determine whether it is a rename or a change in meaning.
- If only a rename, keep aliases and mappings during transition.
- If meaning changed, create a new definition or differentiate by context/version.
- Find code, APIs, events, tests, and docs using the old term.
- Plan consumer migration.
- Mark the old term Deprecated with a review date.

### Review Triggers for Context Maps

Do not review mechanically on a schedule if nothing changed. Review when:

- Adding or removing a Bounded Context.
- Changing upstream/downstream roles or owning teams.
- Changing API/event contracts.
- An incident occurs due to misunderstood semantics.
- Transferring data ownership.
- Splitting or merging modules/services.
- One context starts depending directly on another context’s internal schema.

### Review Triggers for Glossaries and Examples

- Domain experts change a policy.
- New exceptions appear.
- A word is used with two different meanings.
- Tests repeatedly need workarounds because examples no longer reflect rules.
- Support/operations routinely explain outcomes differently from documentation.
- Code and documentation use different names without a mapping.

## 11. Handling Disagreements Between Teams

Terminology disagreements are not necessarily communication failures. They often signal that teams are modeling different aspects of the same real-world entity.

For instance, Catalog calls a `Product` an item with descriptions, images, and categories. Inventory uses `SKU` to manage storable units. Sales uses `Product Snapshot` to preserve the name and price at order time. Trying to build one shared `Product` class for all three contexts bloats the model and couples every team to everyone else’s changes.

How to handle it:

1. Ask which business decision each team is solving.
2. Record the term’s definition in each context.
3. Specify what information passes through the integration contract.
4. Identify who translates the model and at which boundary.
5. Use Shared Kernel only when two teams truly co-own a small part of the model with a joint change process.
6. If no integration is needed, consider Separate Ways.

### Using an ACL to Protect Internal Language

When upstream has an unsuitable model, downstream can use an Anti-Corruption Layer to translate.

For example, a shipping provider returns statuses like `IN_TRANSIT_3` or `DELIVERY_EXCEPTION_X`. Delivery Context translates them into domain states such as `IN_TRANSIT` or `DELIVERY_ATTEMPT_FAILED`. Sales receives only the contract it needs without understanding all internal provider codes.

The glossary should note external terms, internal terms, and mappings so the team knows where translation lives. Never let partner field names leak across Aggregates.

## 12. Distinguishing Living Docs from Historical Records

Current Context Maps and glossaries must reflect how the system operates today. ADRs, workshop notes, and superseded decisions provide history explaining why the model evolved.

Never edit historical records to pretend an old decision never existed. Create a new decision superseding the prior one and update the current map.

One way to organize:

- **Current model:** active Context Map and glossary.
- **Examples/specifications:** active tested rules and scenarios.
- **Decision history:** ADRs and superseded decisions.
- **Migration notes:** mappings from old terms/contracts to new ones.

This prevents newcomers from mistaking historical decisions for current policy.

## 13. Common Mistakes

- **Drawing a Context Map without owners/contracts:** diagrams fail to show who is accountable when things change.
- **Using a single global glossary:** obscures language differences across Bounded Contexts.
- **Defining terms by class names:** code can change, so business meaning must be explained independently.
- **Documenting only happy paths:** exceptions and time boundaries remain guesswork.
- **Writing meeting notes instead of business examples:** minutes are not verifiable specifications.
- **Creating docs detached from PRs/reviews:** documentation quickly drifts away from code.
- **Letting developers decide business meaning alone:** without expert confirmation, assumptions become wrong rules.
- **Overusing Shared Kernels:** forces every team to synchronize changes.
- **Treating every event as a Published Language:** internal events and integration contracts serve different purposes.
- **Exposing internal models in contracts:** consumers depend on details upstream needs freedom to change.
- **Ignoring deprecated terms:** old terms persist in code, dashboards, and conversations.
- **Automating checks without expert review:** CI checks syntax, not business semantics.
- **Keeping multiple copies of the same definition:** nobody knows which source is authoritative.

## 14. Process for Establishing a DDD Documentation System

Start small with one critical workflow and expand gradually:

1. **Choose a workflow.** Pick a journey involving key decisions or multiple contexts.
2. **Identify contexts.** Record capabilities, owners, and sources of truth.
3. **Map relationships.** Identify upstream/downstream, relationship patterns, and contracts.
4. **Build context-scoped glossaries.** Record definitions, examples, counterexamples, and code/API mappings.
5. **Run Example Mapping.** Separate stories, rules, examples, and questions.
6. **Turn examples into tests.** Use Given/When/Then, decision tables, and boundary tests.
7. **Link artifacts.** Connect term/rule/example IDs to ADRs, contracts, packages, and tests.
8. **Store where ownership is clear.** Pick a repository or workspace teams can review.
9. **Establish reviews.** Identify domain experts, context owners, and technical reviewers.
10. **Integrate automated checks.** Validate Markdown, diagrams, schemas, links, and IDs.
11. **Monitor drift.** Whenever code, contracts, or business rules change, identify docs to update.
12. **Review on triggers.** Update the Context Map, glossary, and examples when boundaries or rules shift.

Review checklist:

- [ ] Does the Context Map clearly state Bounded Contexts, capabilities, and owners?
- [ ] Do relationships specify upstream/downstream and concrete contracts?
- [ ] Are relationship patterns used when they clarify collaboration?
- [ ] Does the glossary record meanings per context?
- [ ] Do terms include examples, counterexamples, and related terms?
- [ ] Do code/API names map back to domain terms?
- [ ] Do business examples cover happy paths, rejections, and boundary cases?
- [ ] Are rules and examples confirmed by domain experts?
- [ ] Can you trace from an example to Aggregates, contracts, and tests?
- [ ] Do ADRs capture rationale for decisions with long-term consequences?
- [ ] Does each artifact have an owner, status, and review trigger?
- [ ] Do PRs/CI catch broken links, schemas, or drifted docs?
- [ ] Is current documentation separated from historical decisions?
- [ ] Do contexts preserve their own languages with clear mappings at integration boundaries?

## Conclusion

Context Maps, glossaries, and business examples form a mutually reinforcing collaboration system. The Context Map clarifies boundaries and relationships between models. The glossary keeps Ubiquitous Language precise per Bounded Context. Business examples turn rules and exceptions into scenarios that domain experts can confirm and testers can verify.

Link these artifacts to Aggregates, packages, API/event contracts, ADRs, and tests using stable references. Place documentation close to code reviews and change workflows, with clear owners and statuses, and review whenever the business or integration relationships change. The goal is not to produce high volumes of documentation; the goal is to help everyone understand the same decisions, know who owns them, and trace them to running system behavior.

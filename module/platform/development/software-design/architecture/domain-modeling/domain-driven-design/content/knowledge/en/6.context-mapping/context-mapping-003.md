# Partnership: Two Teams Collaborating and Sharing Responsibility

In an enterprise system, multiple bounded contexts may collaborate to produce an outcome that customers or operators care about. One team handles orders, another handles order fulfillment; one team manages contracts, another manages payments; one team provides product data, another uses that data to make selling decisions. Each team has its own model and rules, yet the final outcome depends on how the teams coordinate.

In Domain-Driven Design (DDD), **Partnership** is a relationship type in a Context Map that describes two development teams coordinating closely and sharing responsibility for the integration outcome between contexts. Both teams must synchronize plans, discuss changes, and jointly resolve emerging issues. The success of one party depends significantly on the cooperation of the other.

Partnership is particularly useful when two bounded contexts have two-way dependencies or jointly participate in an important business capability, and neither side can unilaterally decide every change without impacting the other. This relationship needs to be reflected in how work is organized, how integration contracts are designed, and how changes are managed—not just as a connecting line on a diagram.

## 1. What Is Partnership in a Context Map?

A Context Map describes bounded contexts, model boundaries, and the relationships between them. Beyond identifying which context communicates with which, the map shows how involved teams coordinate, who holds authority to shape contracts, and the degree of dependency between models.

In a Partnership relationship, two teams treat the shared outcome as a shared responsibility. They jointly plan changes that affect integration, align on how contracts evolve, and coordinate when one side needs to change its model or behavior. Neither team is treated as a passive customer merely submitting requests to the other.

For example, the Order Management team owns the order model and the Fulfillment team owns the order fulfillment model. When the business wants to support partial order delivery, this change can affect both contexts. The Order Management team needs to represent partial delivery options and customer commitment statuses; the Fulfillment team needs to accept deliverable quantities, allocate stock, and report fulfillment results. Both teams must jointly define the meaning of related statuses and events.

Partnership does not mean the two teams must share a single domain model, a single database, or a single codebase. Each bounded context still retains its own language, data, and internal rules. What the two teams share responsibility for is coordination and the outcome at the boundary between contexts.

### Signs of a Partnership Relationship

- Both teams share closely related business goals and are mutually impacted when the integration flow fails.
- Changes in one context frequently require adjustments or coordination in the other context.
- Both teams can jointly participate in decisions about contracts, release schedules, and change handling.
- Development plans are synchronized on dependent portions, rather than each team optimizing only its own backlog.
- Both teams jointly investigate cross-context incidents and monitor end-to-end outcome quality.
- Frequent communication helps detect differences in terminology, rules, and business assumptions early.

A relationship that merely carries the label "partnership" in documentation without actual coordination mechanisms does not deliver the benefits of this pattern. Commitment in time, decision-making authority, and responsibility from both teams is required.

## 2. How Does Partnership Differ from Other Context Map Relationships?

The key when choosing a relationship in a Context Map is understanding how teams influence one another. Partnership is not simply two systems having mutually calling APIs. It describes how two teams organize their development relationship.

| Relationship | Collaboration Approach | Authority to Shape Models and Contracts | When Typically Suitable |
|---|---|---|---|
| **Partnership** | Two teams coordinate and share responsibility for a joint outcome | Jointly discuss and synchronize changes affecting both sides | Two-way dependency, shared goals, and substantive collaboration capability on both sides |
| **Customer-Supplier** | Downstream states needs; upstream weighs them and plans fulfillment | Upstream holds considerable initiative; downstream needs must be prioritized | One team provides capabilities to multiple consuming teams and can manage supply plans |
| **Conformist** | Downstream accepts the model defined by upstream | Downstream adapts to upstream's model | Negotiation or translation cost is high, upstream model is acceptable |
| **Anti-Corruption Layer (ACL)** | Downstream protects its internal model using a translation layer | Downstream controls its model and translates data from upstream | External model differs or changes risk polluting the internal domain model |
| **Shared Kernel** | Two teams agree to share part of a model or codebase | Shared portion requires a joint change process | Model portion is genuinely stable and teams accept tight coordination costs |

### Partnership vs. Customer-Supplier

In a Customer-Supplier relationship, one team provides a service or model and the other consumes it. The downstream team needs to communicate needs and can negotiate priorities, yet upstream still retains the right to organize its own roadmap. If upstream serves multiple internal customers, not every request can be prioritized.

In a Partnership, both teams jointly plan the interdependent portions of work. A major change on one side needs to be reviewed with the other side so both can release and operate successfully. Coordination responsibility is clearly bidirectional.

### Partnership vs. Shared Kernel

Partnership is a collaborative relationship between teams; Shared Kernel is a way two contexts share part of a model or code. Two teams can be partners without sharing any domain entity, value object, or library. Conversely, two teams may share a library while lacking genuine collaboration mechanisms.

If Shared Kernel is chosen, any change to the shared part can impact both contexts. Edit permissions, review processes, versioning, and release methods must be agreed upon. Do not create a Shared Kernel merely to symbolize that two teams are collaborating.

### Partnership vs. ACL

An ACL is a design pattern at the integration boundary aimed at translating an external model into an internal model. Partnership is an organizational and coordination relationship between teams. Two teams can maintain a Partnership while still using an ACL on one side if the two contexts' models differ significantly. Collaborating together does not require the two models to be identical.

## 3. When Should Partnership Be Used?

Partnership is appropriate when there are solid grounds to believe two teams need ongoing coordination and the benefits of synchronization outweigh coordination costs.

### Two Contexts Jointly Produce a Business Outcome

An end-to-end process may span multiple contexts. Customers care that their order is delivered accurately and completely, not how many internal systems exist. If Order Management and Fulfillment jointly affect the ability to fulfill that commitment, both teams need to look at the shared outcome.

### Changes on One Side Often Impact the Other

For instance, adding partial delivery, changing how inventory is reserved, or allowing cancellation after packing starts can alter contracts and rules across both contexts. If such changes occur frequently, early coordination prevents one team from finishing development only to discover the other team cannot support it.

### Both Sides Have Authority and Capacity to Contribute

Partnership works when both teams have members who understand the business domain, hold decision-making authority within their scope, and can allocate resources for coordination. If one team cannot participate in planning or lacks authority to adjust its roadmap, a Customer-Supplier relationship may reflect reality better.

### Goals and Priorities Can Be Aligned

Both teams need to align on what matters to the business: fulfillment rate, response time, data accuracy, resilience, or customer experience. If each team optimizes only local metrics, they might hit individual KPIs while degrading end-to-end outcome quality.

Do not choose Partnership merely because two systems are technically connected or two teams talk frequently. If the interface is stable, dependencies change rarely, and one team simply uses a standard service from the other, Customer-Supplier or a simpler relationship may suffice.

## 4. How to Organize Two Teams in a Partnership

Partnership must be translated into concrete operational agreements. The two teams do not need to merge into one team, yet must know when joint decisions are needed and who is responsible for each part.

### Align on Shared Goals

Identify one or more end-to-end outcomes for which both teams share responsibility. For example:

- Percentage of orders fulfilled according to commitment.
- Percentage of fulfillment requests accepted successfully.
- Time from order confirmation to fulfillment initiation.
- Discrepancy rate between committed quantities and actual deliverable quantities.
- Time to detect and recover when integration incidents occur.

Metrics should reflect business outcomes. Avoid measuring only successful API call counts or closed tickets per team, as those numbers do not tell whether customers received the desired outcome.

### Synchronize Plans and Roadmaps

Both teams should share development plans sufficiently to identify dependencies. When a change may impact the integration contract, the proposing team should notify early, stating goals, desired timing, and decisions requiring the other team's participation.

Not all work in both backlogs needs joint planning. Only changes impacting models, contracts, data, operations, or end-to-end commitments require deep synchronization. This helps preserve each team's autonomy.

### Jointly Clarify Boundary Terminology and Rules

Two teams may use the same term with different meanings. For example, "order received" might mean Order Management accepted the order, whereas Fulfillment understands it as the request entering the warehouse workflow. Without clarification, teams can misinterpret statuses and commitments.

Agree on definitions of terms appearing in integration contracts, state transition conditions, and the meaning of each event. The internal model of each context remains managed by its owning team.

### Establish Decision-Making Mechanisms

Distinguish between decisions within one context's scope and decisions requiring consensus between both teams.

| Decision Type | Suggested Handling |
|---|---|
| Internal rules of a context | Owning context team decides after consulting relevant business experts |
| Integration contract changes | Both teams jointly assess impact, align on versioning and migration plans |
| Changes impacting end-to-end workflows | Work with domain experts and stakeholders to define desired behavior |
| Dependent release schedules | Both teams align on ordering, timing, compatibility, and rollback plans |
| Cross-context incidents | Both teams investigate together; one coordinator handles progress and outcome updates |

Not every decision requires unanimous agreement from every member. Establish beforehand who holds final decision authority when consensus cannot be reached, especially on budget, product priorities, or risk acceptance.

## 5. Collaborating on Integration Contract Design Between Contexts

Partnership shows in how two teams jointly develop and maintain contracts. Contracts can be synchronous APIs, asynchronous messages, published domain events, or a combination of mechanisms.

### Start from Business Semantics

Before choosing JSON fields or endpoints, agree on:

- What does the event or request represent in the business domain?
- Who originates and owns that information?
- What conditions must hold true before sending?
- What must the receiving side do upon receipt?
- In what form is the outcome reported back?
- What happens when a request is rejected, expires, or is partially processed?

For example, `OrderConfirmed` should express a clearly meaningful event in Order Management. It should not be emitted merely because an HTTP request returned status 200. Teams must define under which business rules an order is genuinely confirmed and at what moment that event becomes fact.

### Co-Design Schemas and Versioning

Both teams jointly review message structures, required fields, optional fields, formats, identifiers, timestamps, correlation IDs, and versioning policies. Agree on how to add fields, alter meanings, deprecate old versions, and notify consumers.

A compatible change is usually easier to deploy than a breaking change, yet adding a field can still alter semantics if consumers misinterpret it. Therefore, review field names, definitions, and business examples, not merely whether a schema validates.

### Ensure Error Handling and Deduplication

For asynchronous integration, messages may arrive late, duplicated, or out of order. Both teams need to align on:

- How does the consumer handle messages idempotently when receiving the same message multiple times?
- How are retries, backoff, timeouts, and dead-letter queues managed?
- How are lost or unprocessed messages detected?
- When a request is only partially fulfilled, how does the sender know?
- Is periodic reconciliation needed between the two contexts?
- When one side goes down, does the other wait, reject, or allow specific workflows to proceed?

Do not promise system-wide "exactly once" processing if underlying infrastructure only guarantees at-least-once delivery. Design around actual delivery semantics and duplicate prevention.

### Maintain Compatibility During Releases

Both teams should agree on release rules such as parallel support for old and new versions, deprecation notice periods, contract tests in pipelines, and rollback plans. If a change must be deployed simultaneously, specify the release window and coordinator.

In many cases, deployment can follow a safe sequence: expand consumers to understand both old and new formats, then have producers start emitting the new format, monitor results, and finally remove the old format. Specific deployment mechanics depend on technology and contract compatibility levels.

## 6. Example: Order Management and Fulfillment Executing Orders Together

Suppose a retail enterprise has two bounded contexts:

- **Order Management:** manages orders, customer choices, committed value, and order lifecycle.
- **Fulfillment:** manages fulfillment requests, stock allocation, packing, carrier handover, and fulfillment results.

Both teams realize the business needs to support partial order delivery. Customers can agree to receive available items first, while remaining items are handled later or cancelled per policy. This change impacts order statuses, committed quantities, warehouse stock allocation, and feedback information.

If Order Management changes its model independently and demands Fulfillment accept it, the warehouse team may lack time or capability to support new statuses. If Fulfillment unilaterally decides to ship only full orders, the ordering system may display inaccurate commitments. Both teams must explore rules together before implementing.

### Clarifying Each Context's Responsibilities

| Aspect | Order Management | Fulfillment |
|---|---|---|
| Owned model | Orders, delivery preferences, customer commitments | Fulfillment requests, allocations, packing, shipments |
| Internal rules | Confirmation, cancellation, partial-delivery acceptance conditions | Fulfillment capacity, quantity allocation, shortage handling |
| Information sent across boundary | Confirmed order and line items eligible for fulfillment | Acceptance outcome, fulfilled quantities, exceptions, delivery statuses |
| Coordination responsibility | Provide semantically accurate requests and process results from Fulfillment | Accept per contract and report reconcilable outcomes |

Both teams jointly decide how partial delivery is represented in the integration contract, while each team retains ownership of its internal rules. Order Management decides which option the customer approved; Fulfillment decides how to allocate and execute within the boundaries of the received request.

### Illustrative Event Flow Design

An exchange flow could look like this:

1. Order Management confirms the order per its rules and emits `OrderConfirmed`.
2. Fulfillment receives the event, creates a fulfillment request, and checks allocation capacity.
3. Fulfillment emits `FulfillmentAccepted` when the request is accepted, or a rejection outcome with a clear business reason.
4. During execution, Fulfillment emits progress events such as `ItemsAllocated`, `ShipmentPartiallyDispatched`, or equivalent events in the agreed language.
5. Order Management interprets the results to update order details and notify the customer appropriately.

The event names above are examples only. Both teams must align on their meanings and emission timing. `FulfillmentAccepted` does not necessarily mean goods have been packed or handed over to a carrier. Failing to distinguish milestones clearly can cause the system to display completion prematurely.

```mermaid
sequenceDiagram
    participant O as Order Management
    participant F as Fulfillment
    O->>F: OrderConfirmed
    Note over O,F: Both teams align on event meaning and contract
    F->>F: Create request and allocate stock
    alt Can accept
        F-->>O: FulfillmentAccepted
        F-->>O: ShipmentProgress / PartialDispatch
    else Cannot accept
        F-->>O: FulfillmentRejected(reason)
    end
    O->>O: Update order per business outcome
```

### Coordinating Changes and Incidents

When adding partial delivery capabilities, both teams plan releases together. Order Management may deploy storing customer preferences first; Fulfillment adds partial allocation and quantity reporting. Contracts are extended so old consumers do not fail during the transition period.

If Fulfillment stops processing messages, both teams jointly identify pending orders, which messages need resending, and how to reconcile. Order Management does not conclude goods were delivered merely because a request was sent. Fulfillment provides actual statuses and reference IDs so both sides can trace them.

Both teams also track end-to-end metrics such as on-commitment fulfillment rate, count of orders with status mismatches, and exception resolution time. Each team still keeps its own internal metrics, without using them to obscure boundary problems.

## 7. Maintaining Partnership Across the Development Lifecycle

### In Discovery and Business Analysis

Invite representatives from both teams to discovery sessions for flows impacting both contexts. Use concrete examples, event storming, or workshops to clarify events, commands, rules, exceptions, and terminology. Document disagreements instead of arbitrarily picking one interpretation.

Business experts must participate when decisions involve customer commitments or business policies. Technical teams can propose representations and integration designs, without unilaterally altering business meaning for API convenience.

### In Design and Development

Conduct joint reviews for integration contracts and changes affecting both sides. Contract-first approaches, consumer-driven contract testing, or message examples can help both teams understand identical behavior. Each team continues internal development at its own pace when contracts are unaffected.

When a change touches business invariants of both contexts, hold a joint design session to clarify responsibilities. Avoid resolving conflicts by creating a shared model for everything if both sides' businesses are genuinely distinct.

### In Testing and Release

Both teams jointly define integration scenarios covering success, rejection, partial processing, timeouts, duplicate deliveries, delayed messages, invalid data, and recovery. Contract tests can run independently in pipelines; end-to-end tests verify that contexts coordinate accurately in near-production environments.

Before release, review deployment ordering, backward compatibility, dashboards, alerts, and rollback plans. If one side releases slowly, ensure mechanisms exist to keep the system operating safely during transition.

### In Operations

Establish incident coordination channels and error triage rules. When an incident occurs, both teams jointly identify affected transactions, each context's state, and recovery actions. Post-incident reports should focus on systemic root causes, contract or coordination gaps, and preventive actions with assigned owners.

Partnerships also need periodic review. If dependency diminishes, contracts stabilize, or one team shifts to providing standard services for many teams, the relationship can transition to Customer-Supplier. If teams no longer share goals or cannot sustain coordination resources, re-evaluate team organization rather than keeping the Partnership label out of inertia.

## 8. Agreements to Establish Between Two Teams

A short operational agreement turns a collaborative relationship into verifiable actions. Contents may include:

| Topic | Agreement to Clarify |
|---|---|
| Shared goal | Business outcomes and end-to-end metrics both teams jointly own |
| Ownership scope | Internal rules, data, models, and decisions belonging to each context |
| Integration contract | APIs, events, schemas, semantics, versioning, and compatibility policies |
| Change management | Notification, impact assessment, review, and approval processes |
| Planning | Roadmap sync cadence, advance notice periods, and dependency handling |
| Testing | Contract tests, integration tests, test data, and exception scenarios |
| Release | Deployment order, version support, rollback, and coordinator |
| Operations | Dashboards, alerts, incident triage, reconciliation, and recovery |
| Disagreement resolution | Decision authority and escalation paths when consensus fails |

Avoid creating heavyweight processes for every context pair. Adjust formality according to importance, change frequency, and relationship risk.

### Sample Partnership Agreement

```yaml
partnership:
  name: "Order Management - Fulfillment"
  contexts:
    - "Order Management"
    - "Fulfillment"
  shared_outcome: "Fulfill orders according to customer commitment"
  ownership:
    order_management:
      - "Orders and customer delivery choices"
      - "Order confirmation and cancellation conditions"
    fulfillment:
      - "Fulfillment requests and stock allocation"
      - "Packing and carrier handover statuses"
  joint_responsibilities:
    - "Designing and evolving integration contracts"
    - "Planning changes impacting both contexts"
    - "Cross-context testing and incident resolution"
  contract:
    style: "Events"
    version_policy: "Backward compatible during transition period"
    duplicate_handling: "Consumer handles idempotently"
  coordination:
    cadence: "Sync on cross-context changes and periodic review"
    escalation_owner: "Product representatives from both teams"
  shared_metrics:
    - "On-commitment order fulfillment rate"
    - "Cross-context exception resolution time"
```

This is a reference template. Team names, contracts, metrics, and coordination cadences must reflect actual organization. Do not copy the template verbatim if two contexts operate differently.

## 9. Common Risks and Pitfalls

### Using the Partnership Name Without Shared Responsibility

Two teams meet regularly, yet each only cares about its own KPIs. When integration fails, they blame each other because nobody owns the end-to-end outcome. Define shared goals, investigation methods, and a coordinator.

### Seeking Consensus on Everything Slows Development

If every small change requires approval from both teams, Partnership becomes a bottleneck. Limit joint decisions to contracts, semantics, data, or behaviors affecting both sides. Internal rules remain decided by the owning context team.

### Blurring Bounded Context Boundaries

Collaboration does not mean sharing every entity, database, or domain service. Sharing models too broadly causes both contexts to lose independent evolution and makes changes on one side trigger cascading impacts. Share only what is genuinely needed with clear justification.

### Planning Together Without Managing Contracts

Two teams may synchronize meeting calendars yet still interpret statuses, event timing, or field meanings differently. Contracts require definitions, examples, versions, tests, and change rules maintained as a shared boundary product.

### Relying on Verbal Communication

Agreements existing only in meetings are easily lost when staff changes. Document decisions, business examples, contracts, and responsibilities where both teams can access them.

### Failing to Resolve Priority Disagreements

When two teams have differing roadmaps, delaying decisions can stall an entire business flow. Establish priority criteria, decision authority, and ways to record risks if a change is postponed.

### Ignoring Coordination Costs

Partnership requires time from experts, engineers, and product managers on both sides. If the benefit of coordination does not justify the cost, a Customer-Supplier relationship with a stable contract may be more effective.

## 10. Evaluating Whether Partnership Is Working Effectively

Both business outcomes and collaboration quality can be examined. Evaluation questions include:

- Do both teams share an understanding of end-to-end goals and metrics?
- Are two-sided changes detected before deployment?
- Are integration contracts updated, reviewed, and tested by relevant parties?
- Does each context retain clear ownership of its model and data?
- When incidents happen, can both teams trace and recover without finger-pointing?
- Do blocked decisions have an assigned owner and resolution deadline?
- Does coordination cost align with dependency levels and end-to-end benefits?

A healthy Partnership typically reduces release surprises, cuts errors from contract misunderstandings, and helps teams process changes faster. If meetings increase while integration errors, wait times, and priority conflicts fail to drop, adjust the coordination mechanism.

## 11. Checklist When Putting Partnership into a Context Map

Before choosing Partnership for two bounded contexts, verify:

- Do both teams have a shared business outcome or sufficiently large two-way dependency?
- Do both have representatives who understand the business domain and hold decision authority within their scope?
- Can both teams synchronize roadmaps and allocate resources for cross-context changes?
- Is ownership of domain models, data, and internal rules clear for each context?
- Do integration contracts have clear semantics, versions, examples, and change policies?
- Are mechanisms in place for duplicate messages, delayed messages, errors, reconciliation, and recovery?
- Do both teams have shared tests and end-to-end metrics?
- Is there a process for resolving disagreements and coordinating incidents?
- Is coordination cost reasonable compared to the benefits of Partnership?
- Is the relationship revisited when dependency levels or organizational structures change?

Partnership helps teams turn dependencies between bounded contexts into an intentional collaborative relationship. Both teams share responsibility for the intersection and end-to-end outcome while preserving ownership of each context's model and rules. When shared goals, contracts, plans, and incident handling are clearly aligned, the Context Map reflects how the organization truly works together, rather than merely depicting technical connections.
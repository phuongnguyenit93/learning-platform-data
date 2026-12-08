# Model Ownership and Cross-Team Change Intake

In an organization developing multiple bounded contexts, a domain model is not merely the property of one developer or one repository. It is the outcome of shared understanding among domain experts, product owners, architects, and development teams. When multiple teams work on related parts of a domain, a change in one context can affect terms, rules, events, or contracts that another context relies on.

Without clear ownership of the model and a process for proposing changes, common issues arise: the same term is defined differently, one team changes an event and breaks consumers, a shared kernel becomes a dumping ground where anyone adds classes arbitrarily, or every decision gets stuck waiting on a central committee. DDD requires close collaboration as well as clear ownership so teams can evolve independently within their own boundaries.

**Model ownership** is the assignment of teams and roles accountable for maintaining the correctness, language, invariants, and evolution of a model within a bounded context. **Cross-team change** is any change affecting a model, contract, or workflow that multiple teams depend on. A change intake process should help teams understand the problem, assess impact, negotiate options, record decisions, roll out compatibly, and monitor post-release behavior.

This lesson covers assigning model ownership by bounded context, the roles of domain experts and model stewards, managing shared kernels, cross-team change intake, managing API/event contracts, recording decisions with ADRs, coordinating rollout and deprecation, resolving disagreements, and maintaining useful documentation without heavy bureaucracy.

## 1. Why Is Model Ownership Necessary?

Each bounded context has its own model and Ubiquitous Language. The owning team must be accountable for the concepts, behaviors, and data within that boundary. Other teams may consume published contracts or information, but they should not unilaterally alter the owner’s internal model.

For example, in an e-commerce system:

- Sales owns `Order`, order confirmation rules, price at order time, and commercial status.
- Inventory owns `StockItem`, `Reservation`, `AvailableQuantity`, and stock reservation rules.
- Billing owns `PaymentAuthorization`, `Capture`, `Refund`, and payment status.
- Shipping owns `Shipment`, `DeliveryWindow`, and delivery rules.

A change in Sales—such as splitting Order status into multiple fulfillment statuses—may impact Shipping and Billing if those contexts consume events or query contracts. However, that does not grant Shipping the right to edit the Order model directly. Sales remains the owner of the Order model; consumers participate by giving feedback on contract impact.

### 1.1. Ownership Creates Accountability, Not Information Monopoly

The owning team is responsible for:

- Understanding and maintaining the context’s language.
- Protecting model invariants and semantics.
- Deciding internal changes within the context scope.
- Publishing and maintaining contracts for consumers.
- Communicating changes that affect other teams.
- Resolving bugs or migrations related to data owned by the context.

Consumer teams retain the right to ask questions, challenge assumptions, and propose changes. Ownership does not mean an owner can ignore integration needs; it means there is one clear party ultimately accountable for model consistency.

### 1.2. Do Not Tie Ownership to a Single Individual

If only one person understands the model, that person becomes a bottleneck and a departure risk. Ownership should belong to a team or role group with backups, documentation, review practices, and the ability to transfer responsibility when members change.

## 2. Distinguishing Bounded Contexts, Teams, and Ownership

A Bounded Context is a business model boundary. A team is an organizational unit responsible for building and operating software. These two boundaries should be intentionally aligned, though they do not have to be strictly one-to-one.

| Concept | Responsibility | Example |
| --- | --- | --- |
| Bounded Context | Owns consistent language and model | Sales, Billing |
| Owning team | Maintains model, code, data, and contracts | Sales team |
| Domain expert | Explains rules and real-world cases | Sales operations specialist |
| Consumer team | Consumes contracts and reports needs | Shipping team |
| Model steward | Supports language, docs, and change workflows | Team-designated steward |
| Architecture/community group | Sets shared principles and helps resolve cross-context issues | DDD community |

### 2.1. One Team May Own Multiple Contexts

In a small organization, one team might oversee both Sales and Pricing. That does not mean the two contexts must share a single model. Each context still needs its own ownership, language, and contracts.

### 2.2. One Context May Require Multiple Collaborating Teams

If a large bounded context is developed by multiple teams, divide ownership by capability or subdomain inside the context and clarify who owns the shared parts of the model. If multiple teams modify the same aggregate or govern the same invariant, stronger coordination mechanisms are required.

### 2.3. Avoid Splitting Ownership by File or Layer

Having one team own controllers, another own entities, and a third own repositories fragments business accountability. When a rule changes, no single team owns the full outcome. Prefer ownership by capability/bounded context over splits by technical layer.

## 3. Defining the Scope of Model Ownership

Ownership must be concrete so everyone knows which team decides and which teams must be consulted.

A context ownership map might record:

| Component | Owner | Consumers/Stakeholders | How Changes Happen |
| --- | --- | --- | --- |
| Domain terms | Owning team + domain expert | Integrating teams | Discuss and update glossary |
| Aggregates and invariants | Owning team | Application/consumer teams | Review domain behavior and tests |
| Domain events | Owning team | Event consumers | Contract review and versioning |
| Public API/query contract | Owning team | API consumers | Compatibility review |
| Database schema/data | Owning team | Data/reporting consumers | Migrations and access controls |
| Shared Kernel | Co-owning teams | Participating teams | Joint change agreement |

### 3.1. Model Owner vs. Integration Contract Owner

Usually, the team owning a bounded context also owns the contracts it publishes. However, cross-org contracts or schemas governed jointly by multiple producers/consumers may need a dedicated stewardship group. Either way, specify who decides semantics, who maintains implementation, and who notifies consumers.

### 3.2. Decision Authority Must Include Operational Accountability

If a team decides to alter an event schema without tracking broken consumers, that authority is incomplete. Owners must monitor adoption, compatibility, deprecation, and post-release incidents.

## 4. Roles of Domain Experts, Developers, and Model Stewards

A healthy model relies on collaboration across several roles:

| Role | Primary Contribution | Should Not Be Delegated |
| --- | --- | --- |
| Domain expert | Explains business rules, exceptions, priorities, and terms | Deciding code structure or database layout alone |
| Product owner/business owner | Goals, value, scope, and prioritization | Replacing detailed semantics validation |
| Developer/domain modeler | Translates understanding into models, behaviors, and tests | Guessing rules when evidence is missing |
| Owning team lead | Coordinates decisions and quality inside the context | Approving every minor unnecessary change |
| Model steward | Maintains glossary, decision logs, and consistency | Becoming the sole person allowed to understand the model |
| Consumer team | Describes integration impact and usage needs | Dictating the producer’s internal implementation |

### 4.1. Domain Experts Must Participate in Semantic Decisions

A change like renaming an internal class can be decided by developers. Changing what “paid” means, order cancellation conditions, or revenue recognition timing must be confirmed by domain experts.

### 4.2. Model Stewards Support Rather Than Replace Owners

A model steward can organize the glossary, capture new terms, facilitate workshops, and remind teams to update documentation. Decision authority still stays with owners and roles authorized by the organization.

### 4.3. Maintain Clear Backups and Communication Channels

Each context should have a primary owner and a backup contact. Documentation should point to the team channel or work-tracking system in use. Never rely on private messages that newcomers cannot discover.

## 5. Ubiquitous Language Is a Governed Context Asset

Ubiquitous Language is the shared language between domain experts and developers inside a bounded context. It must be maintained as the business evolves.

A useful glossary can record:

| Term | Definition in Context | Example | Easily Confused Terms |
| --- | --- | --- | --- |
| Order | Purchase commitment recorded in Sales | Order ORD-501 | Shipment |
| Confirmed Order | Order that passed Sales confirmation criteria | Confirmed order | Payment Authorized |
| Reservation | Stock quantity held by Inventory for a request | RES-81 | Available Stock |
| Payment Authorized | Transaction approved for authorization by payment provider | PAY-91 | Payment Captured |
| Shipment | Shipping unit managed by Shipping | SHP-31 | Order |

### 5.1. A Word Can Have Different Meanings in Different Contexts

“Customer” in Sales may be the buyer; in Billing, the party responsible for payment; in Identity, an authenticated user account. Do not force contexts into one shared definition when semantics differ.

### 5.2. Record Terms to Avoid

The glossary can flag easily confused pairs like Order/Shipment, Authorized/Captured, and Available/Reserved. This helps API and event authors avoid generic terms that invite misunderstanding.

### 5.3. Update the Glossary Alongside Code and Contracts

When a term changes meaning, review domain models, tests, API/event schemas, dashboards, and operational docs. Updating only the glossary without updating contracts or code creates two conflicting sources of truth.

## 6. Classifying Changes Before Requesting Coordination

Not every change needs a cross-team process. Proper classification avoids bureaucracy for internal edits while catching high-impact changes early.

| Change Type | Example | Who Must Be Involved |
| --- | --- | --- |
| Internal implementation | Refactoring classes, packages, or query plans without changing semantics | Owning team |
| Local domain behavior | Adding an internal invariant that does not affect contracts | Owning team + domain expert |
| Published contract additive | Adding an optional field or a new event | Owner + affected consumers |
| Contract breaking | Removing fields, changing types or semantics | Owner + all relevant consumers |
| Shared Kernel | Changing a shared value object or policy | Co-owning teams |
| Cross-context workflow | Changing ordering of reservation, payment, and shipping | Participating owners + domain experts |
| Data ownership/schema | Moving tables or write ownership | Owner, consumers, data/operations |

### 6.1. Internal Changes May Not Need an RFC

If a change does not affect public behavior, contracts, historical data, or consumers, the owning team can decide via standard code review. Never mandate cross-team meetings for an internal refactor.

### 6.2. Treat Semantic Changes Seriously Even When Schemas Stay Identical

If the `OrderConfirmed` event keeps the exact same name and fields yet changes meaning from “Sales confirmed the order” to “order is ready to ship,” that is a breaking contract change. Consumers may act incorrectly even though the JSON is unchanged.

## 7. Cross-Team Change Intake Process

A practical workflow can follow these steps:

~~~mermaid
flowchart TD
    A[Propose change] --> B[Owning team classifies scope]
    B --> C{Affects other contracts/contexts?}
    C -->|No| D[Owner handles internally]
    C -->|Yes| E[Impact assessment]
    E --> F[Consult domain experts and consumer owners]
    F --> G[Propose options and trade-offs]
    G --> H[Review and decide]
    H --> I[Decision record + migration plan]
    I --> J[Implement + contract tests]
    J --> K[Roll out and monitor]
    K --> L[Deprecate legacy parts if needed]
~~~

### 7.1. Step 1: State the Business Problem Clearly

A proposal should describe:

- The current situation and what is causing pain.
- Who is affected and how.
- Concrete examples or supporting data.
- Desired business outcome.
- Deadlines or drivers behind the change.

Avoid opening with “we need to change field X” without explaining why. The initial technical fix might not be the best solution to the underlying problem.

### 7.2. Step 2: Identify Owners and Consumers

The owning team confirms which context owns the concept. List all consumers of the API/event/schema and affected workflows. If consumers are unknown, use contract registries, telemetry, repository searches, and ask adjacent teams.

### 7.3. Step 3: Analyze Impact

Assess impact across:

- Ubiquitous Language and concept definitions.
- Aggregates, invariants, policies, and domain events.
- API/query/event contracts.
- Database schemas and historical data.
- Workflows/process managers and compensations.
- Consumer code, dashboards, reports, and jobs.
- Security, auditing, observability, and operations.

### 7.4. Step 4: Propose Options

Present at least the preferred option and rationale. For major changes, compare several alternatives on compatibility, cost, risk, complexity, and timeline. Do not invent artificial alternatives for straightforward changes.

### 7.5. Step 5: Consult the Right People

Invite domain experts to validate semantics, consumer owners to assess impact, and the owning team to decide implementation. Do not invite the entire organization to every change.

### 7.6. Step 6: Record the Decision and Plan

Document the decision, rationale, scope, new contract, migration steps, accountable owners, and completion criteria. For significant changes, use an Architecture Decision Record (ADR) or RFC per team convention.

### 7.7. Step 7: Implement, Test, and Monitor

Execute along a compatible rollout path. Verify provider/consumer contracts, integration tests, metrics, and adoption. Remove legacy contracts only after deprecation criteria are met.

## 8. Cross-Team Change Proposal Template

A concise yet informative proposal can follow this structure:

~~~markdown
# Change proposal: [Change Name]

## Problem
Describe the business problem and current situation.

## Desired outcome
Expected results and how success is measured.

## Owning context
Context and team accountable for the model/contract.

## Affected contexts and consumers
Impacted teams, APIs, events, schemas, and workflows.

## Domain meaning
Changed terms, invariants, policies, or state transitions.

## Options
Key options and trade-offs.

## Proposed approach
Recommended option and rationale.

## Compatibility and migration
Versioning, rollout, deprecation, backfill, or data migration.

## Tests and observability
Contract tests, integration tests, metrics, and alerts.

## Owners and timeline
Accountable owners, coordination milestones, and completion criteria.
~~~

Not every section needs equal length. If a change simply adds a new event, migration can be brief. If it changes the semantics of a payment status, impact and compatibility require deeper detail.

## 9. Cross-Context Impact Assessment

A single change can ripple across multiple layers. For example, Sales wants to replace `OrderConfirmed` with `OrderReadyForFulfillment`.

The team must ask:

1. What fact did the old event express?
2. Is the new fact genuinely different semantically, or just a rename?
3. Does Billing use this event to trigger payment capture or merely record the order?
4. Does Shipping use it to create a shipment or wait for stock reservation?
5. Does Reporting calculate revenue from this event?
6. Which consumers are still on older versions?
7. Do historical data or event replays require keeping the old event?
8. Should a new event run in parallel during transition?

### 9.1. Impact Map

Dependencies can be mapped like this:

| Component | Impact | Owner to Confirm |
| --- | --- | --- |
| Sales Order aggregate | Changes when the fact is emitted | Sales |
| Sales integration event | Adds/changes contract | Sales |
| Billing consumer | May capture payment earlier/later | Billing |
| Shipping consumer | May create shipments under new conditions | Shipping |
| Reporting projection | Shifts metric calculation milestone | Data/Reporting |
| Customer notification | Changes notification wording | Customer Experience |

### 9.2. Distinguish Direct Dependencies from Semantic Dependencies

A consumer may import zero producer classes yet still depend heavily on an event’s meaning. Code search alone cannot reveal all dependencies; ask consumer owners how they interpret events and make business decisions.

## 10. Decision Rights and Responsibility Matrix

Not every participant holds approval rights over everything. Use a responsibility matrix to avoid both extremes: owners breaking contracts unilaterally, and every team holding veto power over everything.

| Decision | Accountable | Consulted | Informed |
| --- | --- | --- | --- |
| Internal implementation change | Owning team | Relevant members | Broad notice unnecessary |
| Internal invariant/semantics change | Owning team + business owner per org policy | Domain experts | Consumers if affected |
| Public contract change | Contract owner | Consumer owners, domain experts | Relevant teams |
| Shared Kernel change | Co-owning teams per agreement | Consumers | Using teams |
| Cross-context workflow change | Designated process/workflow owner | Participant owners | Stakeholders |
| Data or cutover change | Data owner/technical owner | Consumers, operations, security | Affected parties |

### 10.1. One Accountable Final Decision Maker

For every change, know who holds final decision accountability within the assigned scope—whether the owning team lead, product/domain owner, or contract owner. Without clear accountability, discussions drag on without closure.

### 10.2. Consumers Raise Risks; They Do Not Own the Producer’s Model

Consumers can report that a new contract cannot be adopted within the proposed window or that new semantics break their workflow. The producer should listen and may adjust rollout timing. However, consumers should not dictate specific internal entities or database schemas for the producer.

## 11. Changing API and Event Contracts

Public contracts are critical coordination points between teams. Every contract needs an owner, a consumer list, a versioning policy, compatibility rules, and a deprecation process.

### 11.1. Usually Compatible Changes

Some changes can remain compatible if consumers and tooling support them:

- Adding a new endpoint.
- Adding an optional response field when consumers ignore unknown fields.
- Adding a new event without altering existing events.
- Adding optional metadata.
- Improving observability without changing semantics.

Never assume every new field is automatically safe. Consumers may use strict schemas or generated clients that reject unrecognized fields.

### 11.2. Usually Breaking Changes

- Removing or renaming an active field.
- Changing data types, units, or formats.
- Adding a required request field.
- Changing event or status semantics.
- Changing workflow ordering or semantics.
- Altering error codes or validations in ways clients cannot handle.
- Removing an endpoint or stopping event publication.

### 11.3. Semantics Are Part of the Contract

An `OrderPaid` event could mean funds were captured, or merely authorized. Those two states differ commercially. If a producer changes event usage without changing schema, consumers can take wrong actions.

### 11.4. Contract Tests and Consumer-Driven Contracts

Provider contract tests verify that the implementation honors its published schema/contract. Consumer-driven contract tests record the exact interactions consumers rely upon. Together they catch breaking changes before release.

Contract tests do not replace business conversations. They verify shape and interaction; domain experts must still confirm meaning.

## 12. Deprecation and Consumer Migration

Retiring an old contract requires a transition window:

1. Publish the new contract and the reason for change.
2. Run the new contract alongside the old one if necessary.
3. Provide mappings and migration examples.
4. Notify consumer owners and announce deprecation milestones.
5. Monitor traffic/versions per consumer.
6. Support consumers in migrating and running contract tests.
7. Confirm no legitimate consumers remain on the old contract.
8. Shut down the old contract and clean up code after the announced deadline.

### 12.1. Deprecation Needs a Deadline and an Owner

A “deprecated” notice without a sunset date or owner is easily forgotten. Document the target sunset date, extension criteria, remaining consumers, and who decides final shutdown.

### 12.2. Quiet Consumers Are Not Necessarily Inactive

A month-end job or external partner may not appear in daily traffic. Before deleting a contract, verify across full business cycles and integration registries.

### 12.3. Avoid Forcing Lockstep Upgrades Unless Required

Supporting two versions temporarily enables teams to deploy independently. Maintaining too many versions, however, carries cost. Support windows should balance consumer autonomy against producer operability.

## 13. Shared Kernels Require Explicit Co-Ownership Rules

A Shared Kernel is a part of the model explicitly shared across multiple bounded contexts. It can hold value objects or contracts whose semantics genuinely match. Because it has multiple owners, changing a Shared Kernel requires clearer governance than an ordinary utility library.

### 13.1. Share Only When Semantics Truly Align

Two contexts may share `Money` if currency, precision, and arithmetic rules match. Yet two contexts both having a `Customer` class does not mean they should share a single `Customer` model.

### 13.2. Define Who Proposes and Who Decides

Participating teams must agree on:

- Shared Kernel scope.
- Owners/stewards and co-owning group.
- Review rules.
- Versioning and compatibility.
- Release cadence.
- Conflict resolution when contexts’ needs diverge.

### 13.3. Keep the Shared Kernel Small

If a Shared Kernel keeps absorbing models just because “multiple places use them,” it becomes a coupling point. When semantics start diverging, splitting models and adding boundary mappings is usually healthier.

## 14. Architecture Decision Records and Decision Logs

Cross-team decisions must preserve rationale so future maintainers understand why the team picked that approach.

An **Architecture Decision Record (ADR)** typically records:

- Context and problem.
- Chosen decision.
- Alternatives considered.
- Rationale and trade-offs.
- Positive and negative consequences.
- Decision status.
- Accountable owners and decision date.

Example structure:

~~~markdown
# ADR-024: Sales Publishes OrderPlaced for Inventory

## Status
Accepted

## Context
Inventory needs to know when an order is recorded to start stock reservation.

## Decision
Sales publishes the OrderPlaced integration event after the order transaction commits.
Inventory consumes the event and creates reservations through its own model.

## Alternatives
- Inventory queries the orders table directly.
- Sales calls Inventory synchronously inside the order-placement transaction.

## Consequences
- The two contexts no longer share write ownership.
- Inventory processes asynchronously and requires idempotency.
- The workflow must monitor event lag and reservation rejections.
~~~

### 14.1. ADRs Record Decisions, Not Transcripts of Every Meeting

Do not transcribe every remark. Keep enough context, rationale, decision, and consequences for readers to grasp the choice. Link to proposals, issues, or contracts for extra details.

### 14.2. Decisions Can Be Superseded

When conditions change, old ADRs should not be deleted or rewritten as if they never existed. Create a new ADR referencing the prior one and mark the old one superseded/replaced.

### 14.3. Record Decisions Not to Change

Sometimes a team evaluates and decides to keep the current contract. Recording the rationale prevents the same proposal from being rehashed without new evidence.

## 15. RFCs, ADRs, Glossaries, and Contract Docs Serve Different Roles

Different documents serve different purposes:

| Document | Purpose | Timing |
| --- | --- | --- |
| Change proposal/RFC | Invite feedback on a problem and options | Before decision |
| ADR | Record the decision and trade-offs | After decision |
| Ubiquitous Language glossary | Define terms within a context | Maintained continuously |
| API/event contract | Describe public interactions | Alongside code and releases |
| Runbook/migration guide | Guide operations and transition | Before rollout |
| Decision log | Look up decisions over time | Continuously |

Never use one giant document to replace all of them. Each artifact needs an owner, storage location, and links to related sources.

## 16. Running Cross-Team Workshops and Discussions

When a change spans multiple contexts, a short workshop helps align semantics and business flows before debating implementation.

A working session can cover:

1. Present the scenario and business goal.
2. Identify context owners and participants.
3. Clarify terms and facts/events.
4. Sketch current flow and desired flow.
5. Identify invariants and accountability points.
6. Record unconfirmed questions.
7. Compare options and trade-offs.
8. Lock in owners, next decisions, and deadlines.

### 16.1. Use Event Storming When Flows Need Clarity

Event Storming helps when a change affects chains of events, commands, policies, and actors. It reveals which steps belong to which context and where a Process Manager is needed. Workshop results should be turned into contracts, decision records, and tests; never leave sticky notes as the sole documentation.

### 16.2. Bring Examples Instead of Abstract Terms Alone

A debate over “order status” easily drags on because each team pictures something different. Concrete examples like “authorized but not yet captured” or “stock reserved but shipment not yet created” expose semantic differences quickly.

### 16.3. Record Unanswered Questions

Do not force decisions when data is missing. Record the question, verifier, and deadline. An interim decision can be used if risks and revisit conditions are explicit.

## 17. Resolving Disagreements Across Teams

Disagreements commonly arise because:

- Each context optimizes for different goals.
- One word means different things across models.
- Consumers want immediate data while producers can publish only asynchronously.
- A change increases operational burden on one team.
- Ownership of a cross-context workflow is unclear.
- Sides rely on different assumptions or datasets.

A systematic approach:

1. Separate the business problem from the proposed technical solution.
2. Agree on term definitions and examples.
3. Clarify invariants and owner responsibilities.
4. Lay out options with trade-offs.
5. Evaluate against user goals, risks, and system-wide cost.
6. Designate the person authorized to decide within the agreed scope.
7. Record the decision and revisit conditions.

### 17.1. Do Not Hide Disagreements Behind a Shared Model

If Sales and Billing disagree on what `Customer` means, creating a shared `Customer` class solves nothing. It just hides two different semantics inside one structure. Keep separate models and define the contract exchanged between them.

### 17.2. Escalating When Consensus Fails

If a disagreement affects multiple contexts or poses organizational risk, escalate to domain owners, product leadership, or an architecture group. Escalation should bring the problem, options, trade-offs, and impacts—not simply ask “please decide for us.”

### 17.3. Interim Decisions Are Acceptable

When progress is needed, teams can choose a reversible option with a clear expiration and revisit condition. Never let an interim decision become permanent simply because nobody revisits the document.

## 18. Coordinating Change Rollout

Once decided, translate the decision into an actionable plan:

- Work items per owning team.
- Deployment ordering and dependencies.
- Shared contract tests or test fixtures.
- Feature flags or compatibility windows if needed.
- Data migrations/backfills if semantics or schemas changed.
- Monitoring dashboards and alerts.
- On-call responders if rollout hits issues.
- Completion and deprecation criteria.

### 18.1. Producers and Consumers Can Deploy Sequentially

For additive changes, typically deploy the producer supporting the new contract first, then let consumers adopt it. For breaking changes, add new fields/endpoints alongside old ones, migrate consumers, and only then remove old parts.

### 18.2. Verify Compatibility in CI

Provider contract tests confirm the producer still honors contracts. Consumer-driven contract tests verify the producer does not break registered consumer needs. Schema compatibility checks can be automated in pipelines.

### 18.3. Do Not Rely on Verbal Announcements

A meeting or chat message can announce a change, yet contracts and migration plans must live somewhere searchable. Absent colleagues and future teams need to find them.

## 19. Managing Documentation as Part of the Model Lifecycle

Useful documentation must evolve alongside the model without creating out-of-sync duplicates.

Establish authoritative sources:

- Glossary defines terminology.
- Code and domain tests enforce behavior/invariants.
- OpenAPI or schema registries publish machine-readable contracts.
- ADRs capture decisions and trade-offs.
- Runbooks guide operations.
- Context maps describe relationships among bounded contexts.

### 19.1. Every Document Needs an Owner and Review Triggers

Documentation needs clear accountability and triggers for review. Review contracts when schemas change or new consumers register. Review glossaries when terms shift or conflicting meanings surface.

### 19.2. Avoid Docs That Only Describe Current Implementation

Documentation should explain semantics and decisions, not just list classes. If code renames a class without changing business meaning, the glossary need not change. If event semantics shift even with unchanged classes, contract docs must be updated.

### 19.3. Link Instead of Copying

An ADR can link to OpenAPI schemas and glossaries. Avoid copying full schemas into multiple wiki pages that then have to be synced manually.

## 20. Metrics for Evaluating Collaboration and Model Ownership

Never measure collaboration quality by meeting counts or page counts. Track outcome-oriented signals instead:

- Number of cross-context breaking changes caught prior to release.
- Lead time from proposal to decision for well-scoped changes.
- Number of affected consumers left unnotified.
- Number of incidents caused by misunderstood event/status semantics.
- Percentage of contracts with listed owners and consumers.
- Percentage of migrations/deprecations completed on schedule.
- Onboarding time for a developer to understand a context’s model.
- Number of out-of-contract cross-dependencies caught in CI.

Use metrics to improve processes, not to pressure teams into hiding issues or submitting fewer proposals.

## 21. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Assigning no model owner | Nobody owns semantics and contracts | Assign an owner to each bounded context |
| One individual holds all knowledge | Bottleneck and bus-factor risk | Team ownership with stewards and backups |
| Teams split by layer while models follow contexts | Fragmented business accountability | Align ownership by capability/context |
| Owner changes contracts without finding consumers | Consumers break after release | Impact assessment and consumer notification |
| Requiring a committee for every change | Slow delivery and bottlenecks | Classify local, additive, and breaking changes |
| Consumers dictate producer internals | Breaks model ownership | Communicate via contracts and semantics |
| Using a shared model to unify all terms | Different semantics get mixed | Keep separate models and map via ACL |
| Shared Kernel without clear co-ownership | One team’s edit surprises another | Define stewards, reviews, and versioning |
| Writing only meeting minutes | Rationale and decisions are lost | Use proposals, ADRs, glossaries, and contracts |
| Treating ADRs as bureaucratic paperwork | Nobody updates or reads them | Keep them short: context, decision, consequences |
| Not recording interim decisions | Workarounds become permanent defaults | Record expiry and revisit triggers |
| Deprecating without measuring usage | Removing contracts consumers still call | Monitor traffic and check periodic cycles |
| Relying on word-of-mouth updates | Absent teams miss changes | Standard docs and changelogs |
| No post-release owner | Integration incidents stall | Assign operational contract owners |
| Measuring collaboration by meeting count | Busywork without outcomes | Measure compatibility, incidents, and decision speed |

## 22. Cross-Team Change Intake Checklist

When a team proposes a change that could affect other contexts, use this checklist:

### Step 1: Define the Problem and Business Value

Describe the situation, affected parties, desired outcome, and real examples. Do not assume the initial solution is the only option.

### Step 2: Identify the Concept Owner

Locate the bounded context owning the relevant model, invariants, data, and contracts. If ownership is unclear, resolve that before altering implementation.

### Step 3: Classify Change Scope

Determine whether the change is internal, local domain behavior, public contract, shared kernel, cross-context workflow, or data ownership. Pick the matching workflow.

### Step 4: List Consumers and Stakeholders

Identify teams, APIs, events, reports, jobs, and partners using the data. Verify through both code search and telemetry.

### Step 5: Assess Impact and Compatibility

Analyze semantics, schemas, data, workflows, versioning, and parallel deployment feasibility. Identify breaking changes and required migrations.

### Step 6: Discuss Options with the Right People

Domain experts confirm business meaning; owners decide the model; consumer owners confirm impact; operations/security join when relevant.

### Step 7: Record the Decision

Create an ADR or decision log entry with context, options, rationale, trade-offs, owners, and review triggers.

### Step 8: Break Down the Plan by Team

Specify producers, consumers, contract tests, deployment order, feature flags, data migrations, and incident responders.

### Step 9: Implement and Monitor

Run tests, roll out in phases, monitor consumer adoption, contract errors, and operational metrics.

### Step 10: Close the Change and Update Docs

Confirm the goal was met, deprecate old parts once criteria pass, update glossaries/contracts/ADRs, and capture post-incident lessons if any occurred.

## 23. Practical Principles

When assigning model ownership and handling cross-team changes, remember:

- **Ownership by bounded context.** One team is accountable for the model, invariants, data, and contracts inside the boundary.
- **Separate owners from consumers.** Consumers give input and verify compatibility without controlling internal implementation.
- **Domain experts confirm semantics.** Never guess business meaning from field names or legacy code.
- **Classify changes before coordinating.** Internal changes skip heavy processes; breaking contracts require impact review.
- **Keep consumers and contract owners visible.** Know who uses what before making changes.
- **Evaluate both structure and semantics.** An unchanged schema can still be a breaking change if meaning shifts.
- **Document decisions with rationale.** RFCs propose, ADRs decide, glossaries hold terms, and contracts specify interactions.
- **Govern Shared Kernels as co-owned assets.** Keep them small with explicit change rules.
- **Roll out compatibly in phases.** Producers support first, consumers migrate, then old contracts deprecate.
- **Assign post-release owners.** Track adoption, lag, errors, and incidents.
- **Resolve disagreements via semantics and trade-offs.** Never hide differences inside a shared model.
- **Keep docs tied to the code lifecycle.** Update contracts, tests, glossaries, and ADRs in the same change.
- **Measure collaboration outcomes.** Value fewer breaking incidents, clearer decisions, and faster onboarding over meeting counts.

Assigning model ownership gives every bounded context a clearly accountable team while keeping cross-team changes grounded in language, contracts, and real impact. A healthy process does not turn every edit into an approval hurdle; it identifies which changes require coordination, invites the right people, records decisions, and rolls out so consumers can adapt. When ownership, contracts, and documentation are maintained together, teams can evolve their own models while keeping the overall system consistent.

## 24. Self-Check Questions

1. Why does every bounded context need a model owner, and what does ownership entail?
2. Distinguish between a bounded context, an owning team, a domain expert, a consumer team, and a model steward.
3. Why do team boundaries not necessarily match bounded context boundaries?
4. Which changes can an owning team decide unilaterally, and which require consulting consumers?
5. Why can a semantic change break a contract even if the schema stays identical?
6. What steps should a cross-team change intake workflow include?
7. Which components beyond producer code must an impact assessment inspect?
8. What rights do consumers have during a contract change, and where do those rights stop?
9. What co-ownership and versioning mechanisms does a Shared Kernel require?
10. How do RFCs, ADRs, glossaries, API/event contracts, and runbooks differ in purpose?
11. What information and conditions must deprecation satisfy before removing a legacy contract?
12. How should disagreements be resolved when two contexts share a term with different semantics?
13. Which metrics reflect collaboration quality better than meeting counts?
14. Choose an event or API change affecting at least two teams and draft a proposal, impact map, decision record, and rollout/deprecation plan.

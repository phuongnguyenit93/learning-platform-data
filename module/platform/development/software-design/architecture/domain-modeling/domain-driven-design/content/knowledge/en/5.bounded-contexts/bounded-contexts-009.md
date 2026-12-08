# Reviewing and Adjusting Boundaries Based on Change Evidence

In Domain-Driven Design (DDD), a **bounded context** defines the boundary within which a domain model and ubiquitous language have consistent meaning. This boundary helps teams know which concept belongs to which model, where rules are protected, and which contracts parts of the system use to communicate.

Bounded context boundaries are not immutable decisions. As strategy, products, workflows, data, organization, or markets evolve, old models may stop reflecting how the business actually operates. Signs such as terms being used with multiple meanings, small changes touching many contexts, duplicated rules, or teams constantly disputing ownership are reasons to re-investigate. However, do not split or merge contexts solely because of a technical metric or an org-chart change. Gather evidence, identify root causes, and evaluate impact before making adjustments.

This lesson presents how to review boundaries using evidence, separate symptoms from causes, select adjustment options, and migrate safely from current models to target models.

## 1. Why Review Bounded Contexts?

Bounded contexts are formed from an understanding of language, rules, and business responsibilities at a point in time. Over time, a business may expand into new markets, add products, alter how it serves customers, acquire a company, outsource a capability, or reorganize teams. Such shifts can bring new insights and render old boundaries unsuitable.

Reviews aim to answer practical questions:

- Does the current model still reflect how domain experts think and make decisions?
- Does a context contain multiple models with conflicting rules or language?
- Are two contexts duplicating the same responsibility and requiring manual synchronization?
- Can teams change what they own without causing unexpected side effects?
- Do integration contracts accurately reflect the needs and data ownership of participating parties?
- Does new evidence suggest a capability needs greater autonomy or a different boundary?

The goal is not creating more contexts. The goal is keeping each model well-scoped, ensuring rules are owned in the right place, and keeping inter-model relationships clear enough for the system to evolve.

## 2. What Characterizes Good Boundaries?

A sound bounded context typically exhibits the following traits:

1. **Consistent language:** key terms have clear meaning within the context. If a word means something different elsewhere, that difference is captured in models or contracts.
2. **Owned rules:** the context and role accountable for each business rule can be identified.
3. **Cohesive model:** data and behavior that must change together are protected within an appropriate boundary.
4. **Intentional dependencies:** contexts exchange data via explicit contracts rather than accessing each other's internal structures arbitrarily.
5. **Scoped changes:** a business change can usually be implemented inside the owning context without editing lots of unrelated places.
6. **Alignment with business responsibilities:** boundaries reflect capabilities and domain knowledge, not merely technical layers or department names.

No context is completely independent. Every system has dependencies. What must be evaluated is whether those dependencies are understood, controlled, and governed by contracts.

## 3. When Should a Review Be Triggered?

There is no need to hold large workshops after every minor change. Reviews should be triggered when recurring evidence shows that models or inter-context relationships are causing friction.

### 3.1. Strategy or Product Changes

The following changes can alter business scope:

- The business expands into a new customer segment or market.
- A capability that used to be supporting becomes a competitive advantage requiring dedicated investment.
- New products require rules significantly different from existing products.
- The business changes revenue model, distribution channels, or service promises.
- A capability previously bought from an external vendor is brought in-house, or vice versa.

For example, a retail system initially serves individual shoppers. When the business adds B2B sales, concepts like "customer", quotes, credit limits, contracts, and order approval workflows may require a different model. This is a signal to re-explore language and rules, not yet proof that a context must be split immediately.

### 3.2. Language and Rules Begin to Diverge

Common signs include:

- The same term is defined differently by teams yet shares a single schema or API.
- One team adds fields or statuses to serve meanings another team does not understand.
- Business documentation and source code describe the same concept differently.
- A rule is duplicated across multiple places because the authoritative source is unclear.
- Teams argue repeatedly over which workflow owns a concept or who is allowed to modify it.

Language differences can reflect two valid models. Do not force teams to use one definition just to keep a schema uniform. Investigate whether they are talking about the same concept from two angles or genuinely two different concepts.

### 3.3. Business Changes Ripple Beyond Expectations

A change in one capability frequently forces multiple contexts to edit code, update data, or deploy simultaneously. This can indicate tight coupling, overly broad shared models, or unclear ownership.

For example, changing how selling price is calculated forces ordering, inventory, reporting, customer support, and payment systems to read the same internal pricing table directly. Investigate whether contexts depend on each other's implementation details and whether each context needs its own price representation suited to its purpose.

### 3.4. Unclear Ownership of Data and Rules

Review when situations like these occur:

- Multiple contexts update the same record or are treated equally as sources of truth.
- Nobody can tell who is responsible for fixing incorrect data.
- A rule is validated in multiple places with inconsistent outcomes.
- Teams must query each other's databases directly to finish workflows.
- Schema changes force teams into manual coordination and frequent disruptions.

These are typically model and data ownership problems. Splitting services while leaving multiple parties writing to the same data store will not automatically fix the issue.

### 3.5. Organizational or Operational Context Shifts

Mergers, team splits, shifting responsibilities, outsourcing, regulatory changes, or new operating models can bring fresh boundary evidence. Still, org structure should not be the sole criterion. One team can own multiple contexts; one context can require multi-team collaboration.

## 4. Gather Evidence Before Drawing Conclusions

A single symptom often has multiple causes. For example, lockstep deployments can stem from improper context boundaries, yet they can also result from release pipelines, API versioning, or testing structure. Therefore, combine multiple sources of evidence.

### 4.1. Business Evidence

Talk with domain experts and practitioners to understand:

- Which terms have shifted meaning or gained new meanings?
- Which decisions currently involve multiple roles?
- Which rules vary by segment, product, region, or contract?
- Which workflows routinely require exceptions or manual workarounds?
- Which capabilities have distinct goals, metrics, and change roadmaps?
- Who bears final accountability when outcomes are wrong?

Ask participants to share specific incidents rather than general remarks like "the system is messy" or "this context is too big". Record examples, timing, roles, and consequences.

### 4.2. Software Change Evidence

Examine change history and release workflows:

- Which business changes routinely touch multiple contexts?
- Do pull requests frequently modify modules with unrelated responsibilities?
- Must multiple components be released simultaneously for a single change to take effect?
- At which boundaries do regressions commonly appear?
- Are there repeated data conversions or manual mapping layers?
- Must teams regularly edit someone else's model to fulfill requirements?

File counts or deployment frequency are only signals. Read the actual changes to distinguish genuine business coupling from coupling caused by code structure, tooling, or release processes.

### 4.3. Data and Integration Evidence

Inspect:

- Which system creates and owns each piece of key data?
- Are there multiple copies with differing meanings or update schedules?
- Do parties interpret the same schema identically?
- Do APIs or events expose unnecessary internal details?
- Do integrations fail often due to differences in status, units, timestamps, or identifiers?
- Is there a reconciliation process to detect data drift across contexts?

Do not assume every data copy is wrong. A context can store projections or reference data to serve its own queries. What must be clear is the authoritative source, the copy's purpose, acceptable latency, and handling when data falls out of sync.

### 4.4. Cross-Team Relationship Evidence

Interview involved teams to learn:

- Which team governs integration contracts?
- When a rule changes, who must notify whom?
- Does any team routinely wait on another team before releasing?
- Are there recurring disputes over data accountability or operational bugs?
- Does a team possess sufficient authority and understanding to change its model without excessive multi-party sign-offs?

Coordination friction can arise from wrong boundaries, yet it can also come from missing product owners, weak change management, or capability gaps. Determine the cause before reaching for architectural reorganization.

## 5. Separating Symptoms, Causes, and Evidence

The table below suggests how to investigate common symptoms:

| Observed Symptom | Possible Causes | Evidence to Look For |
|---|---|---|
| One term has multiple meanings | Two business models merged or glossary unclear | Expert definitions, examples, and rules per role |
| Small changes touch many contexts | Tight coupling, contracts leaking internals, or misplaced responsibilities | Change history, dependency graphs, and API/event payloads |
| Rules duplicated in multiple places | Authoritative source undefined or each context needs distinct policies | Rule owners, variants, and observed discrepancies |
| One context has confusing states | Context houses multiple lifecycles or distinct concepts | State transitions, use cases, and decision-makers |
| Teams clash frequently | Unclear ownership boundaries or weak coordination processes | Disputed decisions, accountabilities, and wait times |
| Deployments must be synchronized | Cross-context transactional constraints or version coupling | Release order, contracts, invariants, and error handling |
| Inconsistent data | Multiple writers or differing definitions | Data lineage, write sources, sync timing, and reconciliation process |

A trustworthy conclusion needs a chain of reasoning: specific observations, independent evidence, verified causes, impact assessment, and change hypothesis. Where evidence is missing, document unknowns and propose ways to verify them.

## 6. Criteria for Evaluating Current Boundaries

For structured comparison, teams can evaluate each context across these dimensions. Avoid mechanical scoring; the purpose is surfacing strengths, weaknesses, and evidence.

### 6.1. Language and Model Consistency

Check whether core terms have clear definitions, whether distinct concepts share one data type, and whether rules contradict inside the same context. If two domain expert groups within a context use the same word yet cannot agree on examples and behavior, the model may span multiple contexts.

### 6.2. Cohesion of Rules and Lifecycles

Do concepts that must change together reside inside the same boundary? Must one transaction protect invariants across multiple data groups? Are rules split down the middle so each side only sees half the state?

If two parts have different lifecycles, decision authority, and rates of change, that can justify splitting. If they must always update consistently and serve a single business goal, splitting may just raise complexity.

### 6.3. Autonomy and Dependency Level

Assess a context's ability to:

- Modify its internal model without requiring other parties to change.
- Release new versions at its own pace while keeping contracts compatible.
- Own and repair its own data.
- Handle integration failures and recover without losing business state.
- Clearly account for responsibility when a cross-context workflow fails.

Autonomy does not mean zero dependencies. A context can depend on information supplied by another context, provided contracts and latency handling are clear.

### 6.4. Rate of Change and Strategic Purpose

Parts with vastly different change frequencies may need different boundaries, particularly when one is a core subdomain and the other is a common utility. Yet high change frequency alone is insufficient to split a context. Verify whether language, rules, and ownership actually differ.

### 6.5. Operational Cost and Distributed Complexity

Splitting contexts typically increases contracts, network communication, monitoring, error handling, deployments, and reconciliation. Merging contexts reduces integration cost at the expense of internal complexity or ownership contention. Compare total cost and risk of both options rather than simply counting services.

## 7. Adjustment Options to Consider

A review does not always end by creating a new context. Several options exist with varying degrees of change.

### 7.1. Keep Boundaries and Clarify Contracts

Choose this when models and ownership still make sense and issues lie in APIs, documentation, versioning, or coordination processes. Actions include:

- Clarifying term definitions and schemas.
- Separating public contracts from internal structures.
- Adding versioning, compatibility rules, and change notification workflows.
- Adding contract tests and integration examples.
- Clarifying data owners and operational accountability.

This is usually the lowest-risk option when evidence does not show wrong model boundaries.

### 7.2. Split a Bounded Context

Split when part of a context holds sufficiently distinct models, language, rules, or ownership to warrant its own boundary. For example, a "Customer Management" context initially served both sales and customer support. As enterprise customer workflows grow with contracts, credit limits, and dedicated approvals, it may become necessary to separate the corporate account management model from the individual buyer profile model.

Before splitting, define:

- The business goal and scope of the new context.
- Terms, rules, and data owned by the new context.
- Which data is only referenced from the old context.
- Contracts used by contexts to exchange data.
- Data migration process and operational responsibilities.
- Which use cases need immediate consistency and which accept eventual consistency.

Do not split just to shrink codebase size or because a team wants independent deployment. Boundaries need clear business and modeling justification.

### 7.3. Merge Contexts

Merging can fit when two contexts in practice share one language, own one lifecycle, and routinely require synchronized changes or transactions. Keeping them separate may create contracts and orchestration delivering no value.

Before merging, verify that teams truly share meanings for terms, rules share the same authority, and merging will not produce an overly large context. Merging does not require combining all database tables or deleting internal modules.

### 7.4. Transfer Ownership of a Concept or Rule

Sometimes overall boundaries are sound, yet a single concept sits in the wrong place. You can transfer ownership of a rule or data to a more authoritative context and expose info via contracts. Distinguish ownership from usage: multiple contexts can use customer data, yet only one context can hold accountability for a specific piece of data.

### 7.5. Keep Two Separate Models with a Translation Layer

If two contexts need to represent the same object differently, unifying schemas is unnecessary. An **Anti-Corruption Layer (ACL)** can translate models, terms, and protocols between both sides. An ACL protects the internal model from unsuitable concepts or structures from external systems.

For example, Sales uses `CustomerAccount` with contract and limit details; Shipping only needs recipient, address, and delivery instructions. An ACL or integration contract can transfer needed data without forcing Shipping to depend on the full account model.

## 8. Assessing Impact on the Context Map

Adjusting a bounded context usually alters relationships with other contexts. Therefore, after proposing new boundaries, update the context map and examine every relationship.

### 8.1. Identify Upstream and Downstream

In an integration relationship, identify the provider of capabilities or models (upstream) and the consumer (downstream). Ask:

- Who governs the content and change cadence of the contract?
- Can the consumer request upstream changes to fit its needs?
- Who is responsible for translation when models differ?
- If upstream goes down or changes schema, how does downstream handle it?

Calling one side upstream does not mean it is more important to the business. It describes the direction of dependency in the integration relationship.

### 8.2. Choose Suitable Relationship Patterns

Common patterns include:

| Pattern | When Appropriate | What to Manage |
|---|---|---|
| Customer-Supplier | Downstream can state needs and both sides coordinate via contract | Priorities, change schedules, and compatibility obligations |
| Conformist | Downstream adopts upstream's model because it cannot influence or translation isn't worth it | Coupling scope and risk when upstream changes |
| Anti-Corruption Layer | Downstream needs to protect its own model from external models | Mappings, translation errors, and evolvability |
| Open Host Service / Published Language | Multiple parties need a public integration interface or language | Versioning, documentation, compatibility, and schema governance |
| Shared Kernel | Two teams genuinely share part of a model and accept joint management | Change rights, testing, and coordinated releases |
| Separate Ways | Integration cost outweighs collaboration value | Intentional duplication and risk of unlinked data |

No pattern is universally best. For example, Shared Kernel reduces duplication while increasing coordination and release coupling. ACL adds mapping overhead while allowing two models to evolve independently. Choose based on dependency strength and business value.

### 8.3. Re-Validate Cross-Context Business Flows

For each key flow, trace commands, events, data, and responses crossing boundaries. Determine:

- Who initiates the action?
- Who makes the authoritative decision?
- When is a change considered complete?
- If a step fails, which business state is preserved?
- Are retries, reconciliation, compensation, or human intervention needed?
- Which information can arrive late or duplicated?

Good boundaries clarify these questions. A context map showing only context names and arrows without responsibilities or contracts provides weak support for architectural decisions.

## 9. Process for Reviewing and Deciding Adjustments

A practical process consists of the following steps.

### Step 1: Document the Current State

List contexts, goals, owners, core models, owned data, contracts, and integration relationships. Use the existing context map as a starting point, then verify with operating teams. Do not assume old diagrams are still accurate.

### Step 2: Describe Specific Signals and Pain Points

Record instances of cascading changes, term conflicts, data drift, integration bugs, cross-team waits, or duplicated rules. Each issue needs timing, scope, impact, and evidence source.

### Step 3: Find Root Causes

Cross-reference business, data, source code, release history, and organizational evidence. Determine whether the problem stems from models, contracts, ownership, tooling, or processes. Avoid jumping straight from a symptom to proposing a service split.

### Step 4: Formulate Boundary Hypotheses

For example: "The corporate customer model has a different lifecycle and rules from individual buyer profiles; therefore it should have its own bounded context." State supporting evidence, counter-evidence, unknowns, and expected impact explicitly.

### Step 5: Compare Options

At a minimum, weigh keeping boundaries and improving contracts, splitting, merging, shifting ownership, or keeping two models with an ACL. Compare by business value, consistency, autonomy, integration cost, migration risk, and operational cost.

### Step 6: Validate with Stakeholders

Invite domain experts, product owners, architects, and relevant operational teams to review. Business authorities must confirm meaning and responsibilities; technical teams assess feasibility and risk. Record decisions, rationale, and remaining disagreements.

### Step 7: Pilot Before Broad Migration

If risk is high, pilot new boundaries on an observable flow or feature group. Measure change lead time, dependencies, latency, integration failures, data quality, and user feedback. Treat pilot outcomes as new evidence to confirm or refine the hypothesis.

### Step 8: Build a Migration Roadmap and Re-Evaluate

Define steps, owners, completion criteria, rollback options, and review dates. After the change, check whether original problems decreased and whether new issues emerged.

## 10. End-to-End Example: Splitting the Enterprise Customer Model

Suppose a retail platform originally served only individual buyers. A `Sales` context managed customer profiles, carts, and orders. When the business expands into wholesale, corporate customers require contracts, multiple users under one account, credit limits, negotiated price lists, and order approval workflows.

### 10.1. Emerging Evidence

Over several months, the team notes:

- Sales staff use "customer" to mean the corporate account; customer support still uses it for the individual contact person.
- One corporate account has multiple orderers and multiple delivery addresses.
- Credit limits are managed by account and contract, whereas individual buyer profiles have no such concept.
- Contract changes routinely force the sales team to edit the individual buyer profile model.
- Finance is responsible for approving credit limits and payment terms.

This evidence indicates the current model merges multiple concepts. Still, the team must verify whether these are variants within one context or a corporate sales capability with a separate lifecycle and ownership.

### 10.2. Hypothesis and Option Evaluation

Hypothesis: corporate account and contract management can become a separate bounded context. This context owns organization accounts, members, contracts, credit limits, and approval states. The individual sales context continues owning individual buyer profiles and consumer checkout experiences.

The team compares:

| Option | Benefits | Costs or Risks |
|---|---|---|
| Keep one context, clarify internal models | Fewer integration changes, simpler data migration | Conflicts may persist if rules and ownership truly differ |
| Split corporate account context | Clearer models and ownership; contract rules evolve independently | Requires integration contracts, data migration, and account-to-buyer linking |
| Use an external service for contract management | Leverages existing capabilities | Risk of unsuitable vendor model, dependency, and customization limits |

A decision is made only after checking workflows, data, approval authorities, and strategic roadmap. If split, the sales context can receive a corporate account identifier plus required details over a contract instead of reading all contract data directly.

### 10.3. Illustrative Context Map After Adjustment

```mermaid
flowchart LR
    B2B[Business Account Context] -->|Account and contract terms| SALES[Sales Context]
    SALES -->|Order and buyer reference| FULFILL[Fulfillment Context]
    FIN[Finance Context] -->|Credit decision| B2B
    SALES -->|Order accepted event| FIN
```

The diagram is a relationship hypothesis for discussion. Clarify who is upstream in each contract, which data is published, which events are sources of truth, and how late credit decisions are handled.

### 10.4. Step-by-Step Migration

1. Align definitions of `BusinessAccount`, `Buyer`, `Contract`, and `CreditLimit` with domain experts.
2. Identify which data the new context owns and which data the sales context needs to reference.
3. Publish versioned integration contracts with clear examples.
4. Move a pilot group of corporate customers onto the new flow.
5. Reconcile data, verify permissions, credit limits, and order statuses.
6. Expand migration once results meet agreed criteria.
7. Decommission the legacy path after confirming no users or workflows still depend on it.

This example shows boundary decisions should stem from differences in language, lifecycle, rules, and ownership. Creating a separate service is only a deployment choice made after models are clarified.

## 11. Transitioning Boundaries Without Disrupting Business

Changing contexts can affect live data, contracts, and running flows. Plan transitions according to risk level.

### 11.1. Use the Strangler Pattern for Incremental Replacement

If part of an old context needs splitting or replacement, migrate one use case at a time to the new model. A routing layer or facade decides whether requests enter the legacy or new path. Once the new scope covers full requirements and data is verified, the legacy path can be retired.

Do not maintain two parallel paths longer than necessary. Define clear exit criteria, owners, and a retirement plan for the old system.

### 11.2. Establish the Authoritative Data Source

During transition, specify which system is allowed to write which data at each stage. Avoid letting two contexts write the same data type without an arbitration mechanism. If data replication is needed, define sync direction, acceptable latency, and drift detection.

Be especially cautious with dual writes: a workflow writing to two independent systems can succeed on one side and fail on the other. Consider emitting events from the data owner, using a transactional outbox, reconciliation jobs, or appropriate compensation rather than assuming two writes always succeed together.

### 11.3. Preserve Compatibility During Transition

Contracts may need to support both old and new consumers for a period. Use backward-compatible changes, versioning, or adapters where appropriate. Monitor actual consumers before removing old fields, events, or endpoints.

### 11.4. Define Recovery Plans

Before migrating, determine:

- Stop or rollback criteria.
- How to restore data and business state.
- How to handle late or duplicate events.
- Who holds authority to decide when discrepancies happen.
- How to reconcile transactions occurring during the transition window.
- Information to log for traceability and explaining decisions.

Rolling back simply is not always possible once data has been written under the new model. Design phased transitions and validate data before widening scope.

## 12. Common Mistakes When Adjusting Boundaries

| Mistake | Consequence | How to Improve |
|---|---|---|
| Splitting contexts just because the codebase is large | Adds contracts and operational cost without improving models | Verify differences in language, rules, and ownership |
| Merging contexts just to cut service count | Mixes differently meaningful models and increases conflicts | Evaluate lifecycles, invariants, and change rates |
| Using org structure as the sole boundary | Contexts shift with every reorganization | Start from domain knowledge and business responsibilities |
| Using one shared schema for every context | Forces distinct models into the same meaning | Allow separate models and translate via contracts |
| Relying on a single symptom | Misdiagnoses root cause and makes needless changes | Gather multi-source evidence and test hypotheses |
| Ignoring distributed overhead | Increases latency, network failures, monitoring, and recovery difficulty | Compare total operational cost before and after |
| Splitting services while arbitrarily sharing a database | Data ownership stays ambiguous | Establish clear write sources and data contracts |
| Having no migration plan | Business disruption or data corruption | Migrate incrementally, reconcile, set stop criteria and recovery plans |
| Failing to update the context map | Team docs and shared understanding quickly go stale | Update diagrams, contracts, owners, and architectural decisions |

## 13. Bounded Context Review Record Template

Teams can use the following template to document the outcome of a review.

```text
Review ID:
Date and participants:
Context under review:
Current business goal:
Core models and terms:
Business/technical owners:

Trigger signals:
Examples and timestamps:
Observed impact:
Evidence sources:

Confirmed root cause:
Boundary hypothesis:
Supporting evidence:
Counter-evidence:
Unknowns:

Options considered:
Selected option:
Rationale and trade-offs:
Affected Context Map relationships:
Affected data and contracts:

Migration plan:
Success criteria:
Stop/rollback conditions:
Accountable owner:
Next review date:
Decision status:
```

The record should separate observations, hypotheses, and decisions. If a new decision is approved only temporarily, record its scope and re-evaluation date.

## 14. Measuring Outcomes After Changes

After adjusting boundaries, do not measure success merely by whether a service was created or deleted. Return to the original problem and measure whether it improved.

Metrics and evidence to track:

- **Change scope:** number of contexts modified for a typical business change.
- **Change lead time:** from requirement agreement to production use.
- **Release coupling:** frequency of lockstep deployments or waiting on other teams.
- **Contract quality:** integration errors, compatibility bugs, and incidents from schema misinterpretation.
- **Data consistency:** discrepancies, detection time, and reconciliation time.
- **Ownership:** share of critical rules and data with clear owners.
- **Business impact:** improvements in processing time, service quality, cost, or customer experience.
- **Operational cost:** effort spent on monitoring, incident response, integration support, and infrastructure upkeep.

Do not optimize a single metric in isolation. For instance, reducing contexts touched may come with a sharp rise in network calls or latency. Evaluate model quality, change speed, reliability, and cost together.

## 15. Maintaining Boundaries as Evolvable Decisions

Context boundaries should be reviewed when strategy shifts significantly, when recurring evidence shows models no longer fit, or on an agreed architectural cadence. Avoid redesigning the entire system on a fixed schedule if no new signals exist.

A practical management habit is keeping a brief profile for each context: goals, language, key rules, owned data, owners, integration contracts, and open assumptions. When a major change occurs, the team updates the profile and reviews related Context Map relationships.

Boundary decisions should also be stored with their rationale and evidence. This helps future teams understand why models were split or merged, recognize conditions that warrant revisiting the decision, and avoid repeating settled debates.

## 16. Connecting to Other Parts of DDD

Reviewing bounded contexts is a **strategic design** activity. It draws on understanding of domain, subdomain, ubiquitous language, and how models relate to one another. When a boundary changes, the context map must be updated to show upstream/downstream relationships, contracts, and translation approaches between models.

Inside each context, **tactical design** expresses rules via entities, value objects, aggregates, repositories, and domain events. When boundaries shift, review which aggregate genuinely owns invariants, which events are published, and which data is merely referenced. Do not copy an old model verbatim into a new context without inspecting meaning and responsibilities.

A good bounded context is not defined by size or deployment technology. It is defined by a model and language with consistent meaning, owned rules, and an integration boundary that parties can understand and manage. Evidence-based reviews keep boundaries serving the business as the organization evolves.

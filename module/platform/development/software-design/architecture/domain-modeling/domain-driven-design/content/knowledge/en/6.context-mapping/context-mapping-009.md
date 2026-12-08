# Separate Ways: Intentionally Not Integrating When It Brings No Value

When mapping bounded contexts in Domain-Driven Design (DDD), project teams often focus on connection lines: which context provides data, which consumes it, and which APIs or events must be designed. Yet not every pair of related contexts within the same organization needs to integrate. Sometimes, the best design is to let them operate independently and **intentionally build no integration relationship**.

In DDD, this choice is called **Separate Ways**. It is a relationship pattern in context mapping: two bounded contexts establish no direct integration because the benefits of connecting do not justify the costs of building, operating, and maintaining the dependency. Each context continues evolving its own model, language, and workflows.

Separate Ways is not ignoring an important business dependency or postponing a mandatory integration. It is an intentional architectural decision grounded in understanding what both sides need from each other, what value integration would unlock, and what risks arise from staying independent. This lesson explains the meaning of Separate Ways, how to evaluate it, how to document it on a context map, and signs indicating the decision should be revisited.

In `DOMAIN_DRIVEN_DESIGN`, strategic design helps identify subdomains, bounded contexts, and relationships between models; tactical design helps build entities, value objects, aggregates, repositories, and domain events inside each context. Separate Ways belongs to the strategic design perspective: it helps teams decide which boundaries need communication and which can remain independent.

## 1. What Is Separate Ways?

### 1.1. Definition

**Separate Ways** is the choice to keep two bounded contexts from integrating directly when there is insufficient business value to justify the costs and dependencies created by integration. Each context independently manages its model, data, rules, lifecycle, and evolution within its own scope.

For example, a retail enterprise has a `Store Training` context managing store employee training programs and a `Warehouse Maintenance` context managing warehouse equipment maintenance schedules. If these two capabilities do not need to exchange data to make business decisions, the enterprise can keep them independent. Belonging to the same company or sharing location information does not automatically create a reason to integrate.

Separate Ways does not mean two contexts are never mentioned together by people. It means the team decides not to maintain an integration contract between those models. If an executive report aggregates data from both, that report can be generated via a separate process without turning both contexts into a shared domain model. Evaluate separately whether that reporting workflow becomes a valuable integration need.

### 1.2. Where Does Separate Ways Sit in a Context Map?

A context map describes bounded contexts and relationships between them. With Separate Ways, the team records that two contexts were evaluated and no direct integration relationship was established within the current scope.

```mermaid
flowchart LR
    A[Store Training Context]
    B[Warehouse Maintenance Context]
    A -.->|Separate Ways: no integration contract| B
```

The dashed line in the diagram simply indicates that both contexts were evaluated and a decision was made not to integrate; it does not represent data flows, APIs, or events. If there is no significant business relationship, the context map can also present them as standalone contexts accompanied by a Separate Ways decision note.

### 1.3. How Does Separate Ways Differ from Other Choices?

| Choice | Nature | When Suitable |
|---|---|---|
| Separate Ways | Establish no integration between two contexts | No sufficiently valuable exchange need or dependency cost exceeds benefit |
| Conformist | Downstream accepts upstream's model | Dependency is needed yet downstream cannot significantly influence upstream's model |
| Anti-Corruption Layer (ACL) | Translate models at the boundary to protect internal model | Dependency exists yet external language or structure is unsuitable |
| Customer-Supplier | Upstream supplies, downstream has a voice on needs and priorities | Both sides must collaborate to meet downstream use cases |
| Partnership | Both sides co-coordinate changes and plans | Two contexts depend tightly and require frequent coordination |
| Shared Kernel | Both sides jointly manage a small model portion | Genuinely shared model portion that can be co-governed |

The key distinction is: Separate Ways is chosen when **no integration relationship is needed**. Conformist, ACL, Customer-Supplier, and Partnership all assume some form of dependency or exchange must be managed.

## 2. Why Can Intentionally Not Integrating Be the Right Choice?

Integration creates value when it enables better decisions, reduces manual effort, raises service quality, or fulfills a business obligation. Yet integration also creates long-term costs and constraints. A new connection must be designed, secured, tested, monitored, supported, upgraded, and coordinated when errors happen.

If two contexts rarely exchange data, or exchanged info does not alter decisions on the receiving side, integration may merely add another dependency point.

### 2.1. Integration Value Must Be Concretely Demonstrated

Before proposing an integration, identify which business outcome will improve:

- Can a decision be made faster or more accurately?
- Will customers receive a more seamless experience?
- Does it eliminate significant duplicate data entry, discrepancies, or operational cost?
- Does it satisfy legal, control, audit, or service-level requirements?
- Must specific data synchronize to prevent conflicting decisions across both sides?
- Is there a workflow that genuinely cannot complete without information from the other context?

If you cannot clearly state who needs what information, at what moment, and what decision will be made from it, the integration need may not be clear enough yet.

### 2.2. Integration Costs Are More Than Coding Costs

Account for the full lifecycle of an integration relationship:

| Cost Category | Examples |
|---|---|
| Initial development | API or event design, data mapping, error handling, security, deployment |
| Operations | Infrastructure, monitoring, alerting, on-call support, incident handling and recovery |
| Coordination | Semantic alignment meetings, release planning, cross-team bug investigation |
| Change management | Versioning, backward compatibility, migration, deprecation, consumer updates |
| Dependency | Delays when upstream fails, release schedule shifts, provider capacity limits |
| Data quality | Sync lag, duplicate records, missing data, wrong units, or differing interpretations |
| Security and compliance | Access control, sharing personal data, access auditing, retention periods |

An integration that looks tiny at first can become a commitment maintained for many years. Therefore, compare projected value against total cost of ownership and dependency risks, rather than just days of coding.

### 2.3. Independence Protects Ability to Change

When two contexts do not depend on each other's contracts, each team can:

- Change models and rules within its own scope with less coordination.
- Choose technology and release cadences matching its own needs.
- Avoid introducing terms from other contexts into its internal model.
- Contain failures from cascading across integration chains.
- Keep data ownership and accountability clear.

Independence does not automatically make a system simple. Each context still must operate well and may incur some duplication cost. Yet if parties do not need to share decisions or real-time data, avoiding integration can substantially reduce overall complexity.

## 3. When Should Separate Ways Be Considered?

Separate Ways typically fits when most of the following conditions hold:

### 3.1. No Direct Business Dependency

Both contexts have independent goals and workflows. One context's output is not a necessary input for the other context's decisions. One context can keep operating even if the other shuts down.

For instance, store staff training schedules do not need maintenance status of every packing machine in the central warehouse to decide which employees need a retail safety course. Two workflows might both use location lists, yet without cross-updates or cross-controls, there is no reason yet to build integration.

### 3.2. Exchanged Information Rarely Alters Decisions

One context may take interest in another context's data, yet interest alone does not create an integration need. If info only serves an occasional reference report, a periodic aggregation workflow may suffice. Check whether that report is a standalone need or masks a real operational dependency.

### 3.3. Benefits Are Lower Than Total Costs

Integration might save a few manual steps yet require maintaining schemas, mappings, monitoring, and release schedules across two teams. If usage is rare, impact is small, and acceptable independent handling exists, not integrating can be rational.

### 3.4. Both Sides Need Different Models and Change Cadences

One context may alter terms, structures, or workflows frequently; the other may need long-term stability. If connecting forces both sides to synchronize changes without commensurate value, staying independent protects autonomy.

### 3.5. Data and Process Independence Is Acceptable

Separate Ways fits when each context can maintain its authoritative data source without continuously syncing business state with the other side. If both share responsibility for a customer commitment or legal obligation, verify carefully before deciding not to integrate.

### 3.6. No Mandatory Requirement to Connect

Legal, internal control, security, audit, or service-contract obligations may mandate data exchange. If such obligations exist, cost alone cannot justify skipping it. Verify requirements and fulfill them with minimal necessary integration.

## 4. Example: Two Independent Capabilities in a Retail Business

Suppose a retail enterprise has two bounded contexts:

- `Store Training` manages courses, schedules, materials, enrollments, and store employee training results.
- `Warehouse Maintenance` manages warehouse equipment, maintenance plans, technician schedules, spare parts, and completion records.

Both contexts belong to the same enterprise and may store location codes. However, training workflows do not need to read equipment maintenance schedules to assign employee courses. Maintenance workflows do not need training scores to schedule machine servicing.

### 4.1. Separate Models and Data

| Perspective | Store Training | Warehouse Maintenance |
|---|---|---|
| Goal | Ensure employees have needed knowledge and skills | Ensure warehouse equipment stays maintained and operational |
| Central concepts | Employee, course, enrollment, learning outcome | Equipment, maintenance plan, work order, execution record |
| Typical rules | Eligibility, completion deadlines, passing criteria | Maintenance intervals, priority levels, acceptance criteria |
| Authoritative data source | Training records | Equipment and maintenance records |
| Change cadence | Follows training curriculum and HR policies | Follows equipment condition and warehouse operations |
| Decisions needed from other context | None in current scope | None in current scope |

Both models may contain `LocationId`, yet that does not require sharing a `Location` entity or integrating directly. If needed, each context can store location codes under agreed enterprise conventions, with definitions and ownership documented appropriately.

### 4.2. Context Map with Separate Ways

```mermaid
flowchart TB
    subgraph A[Training domain]
        T[Store Training Context]
    end
    subgraph B[Maintenance domain]
        M[Warehouse Maintenance Context]
    end
    T -.->|Separate Ways| M
```

There is no API syncing courses into maintenance schedules, no training event altering maintenance work orders, and no process writing directly from one context into the other. Each context can deploy, test, and release on its own schedule.

### 4.3. What If Management Wants a Combined Report?

Consolidated reporting needs must be evaluated separately. An analytics system can receive approved datasets on a schedule to summarize HR and operational metrics. That reporting system represents a distinct data need with different goals, access permissions, latency, and responsibilities.

Creating a reporting data pipeline does not automatically mean the two bounded contexts must depend directly on one another. However, if reports start driving real-time operational decisions or require synchronized states, the relationship has changed and the context map must be revisited.

## 5. Analyzing a Separate Ways Decision

To avoid making Separate Ways an arbitrary gut call, document both integration value and maintenance costs.

### 5.1. Identify the Need Before Choosing a Solution

Describe the need using this template:

> Which role needs what information from which context, at what moment, to make what decision or complete what task?

If this sentence cannot be completed with a real scenario, do not design APIs or events yet. Integration requests sometimes stem from a desire that "every system should connect" without a concrete use case.

### 5.2. Comparing Value and Cost

An evaluation table can use these criteria:

| Criterion | Evaluation Question | Signal Leaning Toward Separate Ways |
|---|---|---|
| Business value | What outcome does integration improve? | Cannot identify a better decision or outcome |
| Frequency | How often does the exchange need arise? | Rarely needed or strictly informational |
| Timeliness | How fresh must the information be? | Does not need immediate or near-real-time sync |
| Consistency | Must both sides uphold a single shared state? | No invariants or commitments spanning both contexts |
| Lifecycle cost | How much do dev, ops, security, and upgrades cost? | Maintenance costs exceed expected benefits |
| Autonomy | Does integration slow changes on one side? | Both sides need independent evolution |
| Risk | Does not integrating cause violations, drift, or customer impact? | Risks are controllable and acceptable |
| Alternatives | Is there a simpler handling approach? | Independent workflows or separate reports suffice |

A qualitative comparison can be used:

```text
Net value of integration
  = Expected business benefit
    - Development and operational costs
    - Coordination and change costs
    - Risks from dependency and data sharing
```

This is a thinking framework, not an exact financial formula. For high-impact decisions, quantify benefits, incident probabilities, operational costs, and compliance obligations using real data.

### 5.3. Specify Scope of the Decision

Separate Ways should state concrete scope and assumptions:

- Which two contexts are kept independent?
- Which use cases were reviewed?
- Which data or capabilities currently do not need exchange?
- Are there exceptions or obligations needing another coordination channel?
- Who owns the decision and when must it be reviewed?

This prevents others from misunderstanding that two contexts are permanently banned from integrating under future scenarios.

## 6. What Must Be Clarified Before Deciding Not to Integrate?

### 6.1. Hidden Dependencies via Humans

Two systems might not call each other's APIs while employees regularly export data from one and import it into the other. That is still coordination and carries costs, error risks, latency, and data accountability.

Observe actual workflows:

- Who exports, who receives, and who verifies data?
- Is data edited or transformed prior to import?
- If a file is missing or wrong, who detects and fixes it?
- Does work halt when the responsible person is absent?
- Are there timing commitments or legal controls tied to data transfers?

If manual operations happen frequently and affect key decisions, the team must re-evaluate integration value. Do not call it Separate Ways while ignoring an existing dependency path.

### 6.2. Duplicated Data and Authoritative Sources

Two independent contexts may store similar facts, yet must distinguish:

- **Local data:** data managed by a context to serve its own model and rules.
- **Reference data:** codes or values identifying external objects, potentially supplied via shared conventions or common sources.
- **Data copy:** information copied for a specific purpose; must clarify who owns the origin and whether copies need updates.

If two contexts both claim ownership of an organization-wide attribute, such as an employee's legal status, conflicts can emerge. Identify the authoritative source or consider minimal integration. Separate Ways is not an excuse to create two competing sources of truth for the same business commitment.

### 6.3. Legal, Control, and Security Obligations

Not integrating can reduce data-sharing scope, yet does not automatically resolve governance duties. Verify storage, audit, access control, retention period, and reporting rules. If data must be exchanged, share only the minimum needed with clear purpose and accountability.

### 6.4. Cross-Context Commitments

If two contexts participate in the same customer journey or business commitment, check whether they must coordinate to ensure outcomes. For example, if warehouse equipment maintenance status determines whether orders can ship on time, the two capabilities may already share an operational dependency. Evaluate an appropriate status contract or coordination workflow rather than assuming complete independence.

### 6.5. Do Not Confuse Separate Ways with Lack of Integration Capability

Sometimes teams choose not to integrate merely due to lacking budget, access rights, or technology. That may be a temporary decision or constraint, not a conclusion that integration brings no value.

Clearly record the reason:

- Insufficient business need: Separate Ways may be a strategic choice.
- Need exists but current cost is too high: record the trade-off and review triggers.
- Mandatory need exists but cannot yet execute: record risks, interim measures, and accountable owner.

## 7. Maintaining Independent Contexts

Choosing Separate Ways does not end architectural accountability. Each context still needs clear boundaries, ownership, and operations.

### 7.1. Maintain Distinct Language and Models

Each context preserves its own Ubiquitous Language, rules, and internal model. Do not create a shared domain layer merely to share names when business meanings differ. If using a common reference code, align on identification conventions without pulling in entire shared models.

### 7.2. Preserve Data Ownership

Each context is accountable for authoritative data within its scope. Teams do not write directly into each other's databases. If reference data is needed, clarify the source, purpose, and usage boundaries.

### 7.3. Manage Manual Workflows If Any Exist

If parties still exchange information through people, document who performs it, frequency, format, error checks, and audit trails. A manual workflow should not become an unowned integration path.

### 7.4. Monitor Signs of Emerging Dependencies

As business evolves, two contexts may begin needing each other's information. Watch for signs such as:

- Staff routinely enter identical data into two places.
- Decisions stall waiting to ask another team.
- Manual reports become daily operational inputs.
- Discrepancies between two data sources impact customers or finances.
- Changes in one context repeatedly force workflow adjustments in the other.

These signs are prompts to re-evaluate the relationship, not automatic mandates to build APIs.

## 8. When Should Separate Ways Be Revisited?

A Separate Ways decision may be right today yet not forever. Revisit it when:

1. Two contexts start participating in the same journey or business commitment.
2. One context needs data from the other to make high-impact decisions.
3. Manual operations between both sides become frequent, costly, or error-prone.
4. Data discrepancies cause losses, complaints, or control violations.
5. New legal or contractual obligations mandate data sharing.
6. Integration costs drop markedly thanks to shared platforms or capabilities.
7. A strategic shift requires tighter coordination between both capabilities.

When revisiting, you do not have to jump straight to direct integration. Compare options: stay independent, controlled exchange workflows, periodic reporting, Published Language, Open Host Service, Customer-Supplier, or ACL. Choose the smallest option that meets needs while preserving model ownership.

## 9. Template for Recording a Separate Ways Decision

A decision not to integrate should be documented like a reasoned architectural decision. The template below helps future teams understand why two contexts were kept independent:

```yaml
decision_id: STORE_TRAINING_AND_WAREHOUSE_MAINTENANCE
relationship_pattern: SeparateWays
contexts:
  - StoreTraining
  - WarehouseMaintenance
business_scope:
  - "Manage store employee training"
  - "Manage warehouse equipment maintenance"
integration_need:
  statement: "No business decision requires direct data from the other context within current scope"
  use_cases_reviewed:
    - "Schedule training and record learning outcomes"
    - "Plan and sign off equipment maintenance"
decision: "Do not build a direct integration contract"
rationale:
  - "Both contexts have independent goals, lifecycles, and rules"
  - "Data exchange does not significantly improve current business decisions"
  - "Integration adds operational and coordination costs"
data_ownership:
  StoreTraining: "Training records and learning outcomes"
  WarehouseMaintenance: "Equipment records and maintenance work orders"
constraints:
  - "Do not write data directly into the other context"
  - "If consolidated reporting arises, evaluate data needs separately"
review_triggers:
  - "A workflow emerges needing maintenance status to determine training schedules"
  - "Legal or control obligations require data exchange"
owner: "Domain architects and business representatives of both contexts"
review_date: "Undetermined"
open_questions: []
```

This template is an illustrative decision record, not a mandatory schema. Adapt it to how your organization manages architectural decisions and record actual accountable owners.

## 10. Checklist and Self-Check Questions

Before finalizing Separate Ways, verify:

- [ ] Clearly identified both bounded contexts and each context's goal.
- [ ] Explored use cases that might require exchanging data or behavior.
- [ ] Verified no key business commitments suffer from hidden dependencies.
- [ ] Assessed integration value against total lifecycle cost.
- [ ] Identified authoritative data sources and each context's responsibilities.
- [ ] Checked existing manual workflows, file exchanges, and reports.
- [ ] Reviewed legal, security, audit, and retention requirements.
- [ ] Documented rationale for Separate Ways and applicable scope.
- [ ] Defined signs or triggers requiring the decision to be revisited.
- [ ] Assigned an owner accountable for reviewing the decision.

Self-check questions:

1. Two bounded contexts belong to the same company. Why is that insufficient to conclude they must integrate?
2. A team routinely exports CSVs from context A and imports them into context B. Can the two contexts be considered Separate Ways? What needs investigation?
3. When does a periodic report not invalidate a Separate Ways decision between two source contexts?
4. If two contexts both store `LocationId`, must they share a `Location` entity?
5. A new legal requirement mandates data exchange between two contexts. What should the team do with the old Separate Ways decision?
6. Why does lacking integration budget not automatically prove Separate Ways is the best strategic choice?

**Suggested answers:**

- Question 1: Organizational ties do not prove model or use-case dependencies. Check whether data or behavior from the other side is needed for any business decision.
- Question 2: CSVs are a manual exchange channel and potentially a hidden dependency. Check frequency, owner, impact of errors or delays, and which decisions consume that data.
- Question 3: When the report serves analytics, tolerates latency, and does not drive immediate operational decisions; manage its goals, access controls, and separate data feeds.
- Question 4: No. Both can follow a shared reference code convention while keeping local models. Only share models when justified with proper co-governance.
- Question 5: Verify obligation scope, evaluate minimal data needed, update the context map, and replace the old decision with an appropriate integration approach.
- Question 6: That may merely be a temporary constraint. Record the need, risks, interim workarounds, and review triggers so resource limits are not mistaken for business-value conclusions.

## Conclusion

Separate Ways is an intentional choice to keep two bounded contexts independent when there is insufficient business value to justify integration. This decision must rest on use cases, value, lifecycle costs, data ownership, hidden dependencies, and organizational obligations. Documenting rationale alongside review triggers keeps the context map reflective of real strategic choices and avoids unnecessary connections. When business needs evolve, teams can reassess and select an integration relationship suited to the new model.
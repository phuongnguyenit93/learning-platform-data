# Coordinating Multiple Teams: Evaluating Coordination Costs When Adding Teams or Management Layers

A workshop registration platform is built by two teams: one owning registration and data, the other owning learner experience. Feature delivery lags demand; leadership considers forming a third integration team and adding an extra approval layer for all changes. The intent is boosting capacity and cutting risk. Yet a user story—“Display accurate registration status”—might end up waiting on three backlogs, two API handoffs, one test environment, and two signatures. Everyone stays busy, while users still receive no complete Increment.

**Adding teams or management layers does not automatically speed things up or slow them down.** A new team can own an independent value domain, relieve specialist overload, or build shared platforms. New management can settle strategic conflicts, grow capabilities, delegate authority, and control risk. Yet every new organizational boundary **can also** add communication, decision waits, handoffs, integration work, and rework. To evaluate fairly, compare **marginal product-level gains** against **system-level coordination costs**, rather than just counting people or meetings.

This lesson focuses directly on **evaluating coordination costs when adding teams or management layers** in the **Multi-Team Coordination** chapter. It belongs to the **AGILE_DEVELOPMENT** module: understanding Agile values and principles to deliver software early, continuously, and adaptively via feedback; practicing user stories, backlogs, Scrum, Kanban, XP, and flow metrics for effective coordination. All numbers, team names, and experiment results below are **hypothetical examples**, not empirical evidence from a real company or exact predictive laws.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **execution capacity**, **communication cost**, **handoff cost**, **wait time**, **integration/rework cost**, and **governance cost**.
2. Use the potential connection-pair count **n(n − 1)/2** within its proper bounds, never mistaking it for meeting counts or a productivity formula.
3. Map **dependencies across teams and decision levels**; classify sequential, shared-resource, bidirectional, and synchronized-timing dependencies.
4. Calculate the **critical path** on an example with parallel tasks and evaluate the effect of sequential approvals.
5. Distinguish **person-hours** from **elapsed wait**, avoiding adding incompatible units or double-counting costs.
6. Explain why **queues, WIP, blocked time, work item age, throughput, and cycle time** reflect coordination cost better than busyness scorecards.
7. Analyze both **benefits of management** and how a new approval layer can create bottlenecks.
8. Compare adding a team, adding people, platform/self-service, shifting ownership, automating contract tests, cutting WIP, and delegating authority.
9. Connect organizational options to Product Goal, Product Backlog, Definition of Done, Scrum, Kanban, and XP.
10. Formulate hypotheses and a **small organizational improvement experiment** with baselines, guardrails, inference limits, and review triggers.
11. Interpret quantitative business cases cautiously without treating every story as equal value.
12. Practice proposing organizational options while stating clearly what is known, unknown, trade-offs, and decision-reversal criteria.

## 2. What Is Coordination Cost?

### 2.1. Coordination Is a Means to Shared Results

A workshop registration edit may involve product owners, UI developers, registration business logic, databases, testing, and operations. Without dialogue, the API might return `PENDING` while UI displays “Confirmed,” or two concurrent requests race for the last seat and corrupt data.

Thus **not every meeting, review, or cross-team interaction is waste**. A security review can prevent severe outages. Thirty minutes of pair programming can avert days of coding against conflicting assumptions. The aim is **cutting unnecessary coordination and shrinking latency on mandatory coordination**, while preserving correctness and value creation.

### 2.2. Six Cost Categories to Keep Separate

| Category | Observable Phenomenon | Appropriate Measurement | Note |
| --- | --- | --- | --- |
| **Direct communication** | Meetings, workshops, contract discussions | Attendance time, person-hours, decisions made | Can be highly worthwhile |
| **Feedback / decision waits** | Stories, PRs, or requests sitting idle | Elapsed blocked time, decision latency | Does not mean recipients sit idle |
| **Handoffs** | Items crossing multiple teams/backlogs | Handoff counts, latency, missing-context bugs | Multiple handoffs are not always independent |
| **Integration / rework** | Contract drift, red CI, integration fixes | Rework, integration defects, recovery time | Must be read alongside quality and difficulty |
| **Governance / control** | Approvals, risk tracking, resource allocation | Approval time, risk harm prevented | Includes mandatory security/compliance duties |
| **Cognitive / context switch** | Split ownership, reprioritizing, querying many experts | WIP, team interviews, key-person reliance | Hard to reduce entirely to hours or money |

### 2.3. Separating Useful Interactions from Needless Queues

A cross-team meeting pays off when it:
- Resolves a critical disagreement.
- Produces contracts and test criteria understood identically.
- Surfaces a hard-to-reverse risk.
- Picks a decision or owned experiment.
- Records outcomes so others need not ask again.

A queue merits scrutiny when:
- Every story awaits the same signer who catches no new risks.
- Teams pass statuses across meetings where nobody holds decision authority.
- One team must hand off to another despite being able to verify via contract tests.
- People holding real context cannot speak directly with decision-makers.
- Simple questions climb through multiple reporting layers.

**Coordination cost is a property of workflow design**, not a moral failing of individuals inside that system.

## 3. Team Capacity and Value Delivery Do Not Scale Linearly

### 3.1. Local Optimization Can Slow the System

Suppose:
- UI Team closed 6 tasks under its internal Definition of Done.
- API Team closed 7 tasks, yet the UI contract remains unfinalized.
- QA Team holds 9 items awaiting the integration environment.
- Zero complete registration slices qualify for release.

By per-team throughput, all three look “productive.” At the product level, users still experience no reliable registration flow. Distinguish:

- **Local completion:** component done per internal steps.
- **Product completion:** integrated Increment meeting the shared Definition of Done.
- **Product outcome:** learners receive value and system invariants hold.

Adding headcount without changing dependency structure can **increase started work faster than finished work**.

### 3.2. Capacity Mental Model

~~~text
Staff & tooling capability
    -> Capacity to execute work pieces
    -> Ability to integrate, verify, and release
    -> Valuable Increment delivered
    -> User feedback and outcomes
~~~

A bottleneck in contracts, integration, or approvals caps overall output even with spare local coding capacity. This is a **systems lens**, not an arithmetic productivity formula.

### 3.3. Specialization Brings Both Gains and Costs

Specialization can:
- Let deep experts solve hard problems.
- Reduce duplicated infrastructure work.
- Supply independent reviews on high-risk choices.
- Clarify career paths and skill management.

Yet splitting a value slice into “frontend → backend → QA → ops” queues can:
- Force one story across multiple backlogs.
- Trigger priority clashes.
- Push integration bugs to cycle end.
- Hide from the Product Owner when an Increment is truly Done.

**Evaluate boundaries by value stream, not org charts.**

## 4. Communication Pair Model: n(n − 1)/2

### 4.1. Exact Formula and Meaning

With **n nodes** where every pair **can communicate directly**, maximum unordered pairs equal:

~~~text
P(n) = n × (n − 1) / 2

P(4) = 4 × 3 / 2  = 6
P(7) = 7 × 6 / 2  = 21
P(8) = 8 × 7 / 2  = 28
~~~

Treating each team as a node, growing from **4 to 7 teams** raises **potential team pairs** from 6 to 21—adding **15 pairs**, or a **250% increase in potential pairs**.

**Never conclude meetings or coordination costs jump 250%.** In practice, not every team works with every other team; clear contracts make two-team interactions lightweight; meanwhile, one deeply coupled bidirectional pair can cost more than several loosely coupled pairs.

### 4.2. Using Dependency Matrices Instead of Guessing from Headcount

Suppose four teams:
- **A:** learner experience.
- **B:** registration and capacity.
- **C:** notifications.
- **D:** platform and operations.

| Team | A | B | C | D |
| --- | --- | --- | --- | --- |
| **A** | — | High | Medium | Low |
| **B** | High | — | High | Medium |
| **C** | Medium | High | — | Medium |
| **D** | Low | Medium | Medium | — |

This matrix is **hypothetical** and qualitative. Dependency intensity can be scored using:
- Stories needing simultaneous edits in two places.
- Frequency of API contract shifts.
- Blocked time waiting on the other team.
- Integration rework counts.
- Degree of shared data/resource access.
- Risk when one side changes independently.

Never turn “High = 3 points” into three days or three million currency units without measured validation. The aim is spotting **high-leverage edges to investigate**.

### 4.3. Communication Edges Also Carry Value

Two teams talking often can signal **healthy collaboration**: co-solving hard bugs, protecting contracts, or sharing skills. Never sever edges merely to make diagrams sparser. Ask **what shared understanding or risk control that interaction builds**.

## 5. Dependency Maps: Four Patterns Driving Cost

| Pattern | Description | Workshop Example | Potential Cost |
| --- | --- | --- | --- |
| **Sequential** | B starts only after A hands off output | UI awaits API contract | Cascading wait time |
| **Shared resource** | Multiple teams need one person/env | Two teams wait for one integration env | Queues and priority fights |
| **Bidirectional** | A and B repeatedly adjust to each other | UI and API tweak `PENDING` across rounds | Rework and back-and-forth loops |
| **Synchronized timing** | Multiple changes must land together | Schema migration across client versions | Blocked releases, compatibility risk |

A simple edit turns very costly when hitting all four patterns.

### 5.1. Mapping Workflow

~~~mermaid
flowchart LR
    A[Product Backlog] --> B[UI Team]
    B --> C[Wait for API contract]
    C --> D[Registration Team]
    D --> E[Wait for integration]
    E --> F[Testing]
    F --> G[Release approval]
    G --> H[Increment for learners]
    H --> I[User feedback]
~~~

This depicts a **possible anti-pattern**, not a mandatory flow. If UI and Registration co-build a vertical slice or test contracts early, several waits disappear.

### 5.2. Reading Maps by Risk, Not Arrow Count

Ask:
1. Why must A wait on B?
2. Can answers arrive early via **contracts, examples, or tests**?
3. Into which queue do requests enter, and who prioritizes?
4. Which team holds decision rights?
5. If one step lags, can other work proceed **in parallel**?
6. Does data/architecture force simultaneous edits?
7. Is an independent safety check needed at this boundary?
8. Which arrows exist solely due to org structure rather than product needs?

## 6. Critical Path: Separating Parallel Work from Sequential Waits

### 6.1. A Hypothetical Schedule Small Enough to Compute by Hand

| ID | Task | Dependencies | Duration |
| --- | --- | --- | ---: |
| **A** | Lock status contract | None | 1 day |
| **B** | Build API | A | 3 days |
| **C** | Build UI | A | 2 days |
| **D** | Integration and testing | B and C | 2 days |
| **E** | Release validation | D | 1 day |

Assume all durations are **consistent working days**, zero queues, and tasks start immediately once dependencies finish.

~~~mermaid
flowchart LR
    A["A: Contract (1d)"] --> B["B: API (3d)"]
    A --> C["C: UI (2d)"]
    B --> D["D: Integration (2d)"]
    C --> D
    D --> E["E: Release validation (1d)"]
~~~

Critical path:

~~~text
A + max(B, C) + D + E
= 1 + max(3, 2) + 2 + 1
= 7 working days
~~~

Never sum **1 + 3 + 2 + 2 + 1 = 9 days** because API and UI run in parallel after the contract.

### 6.2. What Does a New Approval Layer Do?

If **two sequential approvals** follow E, each waiting one working day without overlap:

~~~text
Prior duration: 7 days
Wait for two sequential approvals: +2 days
New duration: 9 days
Modeled increase: (9−7)/7 ≈ 28.6%
~~~

This is a **hypothetical scenario**, not a forecast that adding two managers slows every project 28.6%. If one approval runs parallel to E, impact shrinks. If an approval prevents a severe data outage, weigh its **protective value**.

### 6.3. Person-Hours Do Not Equal Elapsed Wait

An approval might require **10 minutes of reading effort** yet wait in an inbox for **one working day**:

- **Effort:** 10 minutes = 1/6 person-hour.
- **Elapsed wait:** 1 day before the item can advance.

An 8-person, 45-minute meeting costs **8 × 45/60 = 6 person-hours**, yet might eliminate days of waiting by settling a key issue.

**Never add 6 person-hours and 2 elapsed wait days into one “hour cost.”** Both metrics answer different questions. Nor does one wait day mean eight lost labor hours: blocked staff may do other useful work.

## 7. Queues, WIP, and Little’s Law: How Coordination Costs Compound

### 7.1. When Arrivals Exceed Resolution Rate

Suppose a contract-review queue:
- Receives **8 requests/week**.
- Resolves **6 requests/week**.
- Conditions, difficulty, and rates hold steady in this illustration.

~~~text
Backlog grows roughly = 8 − 6 = 2 requests/week
After 4 weeks: grows by 4 × 2 = 8 requests
~~~

This cannot predict **exact wait times for individual items**, which depend on arrival bursts, priority rules, difficulty, and service order. Yet it shows queues never stabilize long-term when arrival rates persistently exceed service rates.

### 7.2. Why Pulling More Work Makes Things Worse

When UI waits on API yet opens more stories, the API team gets hit with parallel requests. WIP swells, reviewers context-switch constantly, contracts shift mid-flight, and code integrates late. **Every team feels busier while product-level cycle time climbs.**

Sound policies include:
- Capping WIP where work piles up.
- Prioritizing finishing near-Done items over starting new ones.
- Pairing to settle tricky contracts.
- Putting contract tests into CI.
- Splitting oversized items into shippable value slices.

### 7.3. Little’s Law Under Conditions

In a **relatively stable** system with consistent boundaries and fitting data:

~~~text
Average WIP ≈ average throughput rate × average cycle time

Average cycle time ≈ average WIP / average throughput rate
~~~

For example, average WIP of **12 items** and average throughput of **3 items/week** correspond to roughly **12/3 = 4 weeks** average cycle time when assumptions hold.

This is **not a guarantee of exact cycle time per item** or an order that every team hold WIP = 12. Never apply it mechanically when queues grow unboundedly, boundaries shift, or short batches lack steady state.

### 7.4. Metrics to Read Together

| Metric | Question | Limit |
| --- | --- | --- |
| **WIP** | How many started items remain unfinished? | Does not measure individual busyness |
| **Work item age** | How long have un-Done items waited? | Not yet final cycle time |
| **Throughput** | How many items finished in window? | Does not automatically measure value or difficulty |
| **Cycle time distribution** | How long do finished items take and how wide is variance? | Includes only finished items |
| **Blocked time** | How long did items wait on logged dependencies? | Needs clear reasons and calendar/work-hour rules |
| **Decision latency** | How long from complete proposal to decision? | Must separate incomplete-input questions |
| **Integration rework** | How much rework stems from mismatched contracts? | Must classify type and severity |
| **Outcome** | Did users get accurate, timely value? | Never infer causality without proper measurement design |

**A thick Review band on a CFD signals piling inventory**, not proof reviewers work slowly. Inspect item history and blocked reasons.

## 8. Adding Management Layers: Weighing Both Benefits and Costs

### 8.1. Managers Can Create Real Value

A management role can help:
- Set direction and allocate investment across products.
- Allocate resources and build organizational capability.
- Coach, hire, resolve conflicts, and protect team health.
- Govern budgets, security, compliance, or long-term risk.
- Clear impediments beyond any single team’s authority.
- Settle decision disputes across ownership boundaries.

Therefore, claiming “every management layer is waste” is **false**. The real question is: **which concrete gap does the new layer solve that goes unsolved today, and how will we verify its benefit?**

### 8.2. Risks of Sequential Approval Chains

A minor change might travel:
1. Developers submit to team lead.
2. Team lead forwards to manager.
3. Manager routes to committee.
4. Committee queries Developers back.
5. Questions and answers bounce back down each layer.

The cost is **wait time + lost context + round-trip loops**, not just reading minutes. When those closest to problems cannot talk directly to decision authorities, simple questions turn complex.

### 8.3. Delegating by Decision Type and Risk Level

| Decision | Where Direct Context Lives | Reasonable Control |
| --- | --- | --- |
| Rename variables, internal refactoring | Developers | Standard technical reviews and tests |
| How to implement PBIs inside a Sprint | Developers | Self-management inside DoD and shared bounds |
| Product Backlog order for one product | Product Owner | Stakeholder and strategy consultation |
| Shared API contracts | Contract-owning teams | Consultation, contract tests, tie-break authority |
| Sensitive data or access-policy edits | Engineering and safety authorities | Risk-based independent review |
| Major budget, hard-to-reverse org shifts | Empowered leadership | Financial/strategic evaluation |
| Severe production incidents | Incident lead, on-call | Runbook escalation without routine approval waits |

This table is a **thinking template**, not a replacement for real legal or organizational policies. **Low-risk, easily reversible** choices usually merit clear delegation, while **high security, data, or cost** choices may require specialized sign-off.

### 8.4. Two Signatures Do Not Automatically Add Two Layers of Value

If two approval steps read the exact same checklist with identical criteria, the second layer often just adds a queue. Conversely, if one checks **data authorization** and the other checks **rollback readiness**, both lenses can matter.

Ask:
- What specific bug/risk does each approval step catch?
- Can reviews run in parallel instead of sequentially?
- Can repetitive rules be automated?
- Who holds final decision accountability?
- Who backs up an absent approver?
- If removed, what negative consequences might rise?
- Is there evidence of prevented bugs or cut rework?

No universal manager-to-staff ratio or layer count fits **every product**. Evaluate autonomy, risk, coaching needs, and decision realities.

## 9. Adjusting Team Boundaries to Cut Dependencies

### 9.1. Organizational Units Should Target Value Slices Where Feasible

One cross-functional team can own delivering **UI through API to integration tests** for a slice. Fewer handoffs and clearer Done accountability result. Still, shared capabilities and scarce experts need not duplicate inside every team.

Consider:
- Teams owning fairly independent **business domains or value streams**.
- Platform teams providing self-service (CI, environments, observability).
- Temporary enabling teams upskilling TDD/SRE/security.
- Timeboxed direct collaboration for tough migrations or boundaries.
- Contract-first and automated tests when two teams must evolve independently.

### 9.2. Helpful Interaction Patterns When Used Properly

| Pattern | Goal | How to Avoid New Bottlenecks |
| --- | --- | --- |
| **Temporary collaboration** | Two teams co-explore a hard problem | Clear goal, end date, and post-handoff ownership |
| **X-as-a-Service** | One team supplies a stable capability to many | Self-service, docs, contracts, SLE, support path |
| **Facilitating** | Transfer scarce skills/expertise | Coach toward autonomy, never approve every story |
| **Product-domain team** | Own end-to-end results within clear bounds | API/data boundaries, shared DoD, integration |
| **Temporary incident/refactor group** | Focus skills on special risks | Exit criteria and ownership return plan |

Never split microservices purely to make teams independent. When data, transactions, and contracts remain tightly coupled, splitting can **shift costs from repos onto networks, distributed consistency, and operations**.

### 9.3. Inspect Architecture Alongside Team Structure

If every user story forces edits across **four repositories owned by four teams**, ask:
- Can co-changing parts sit inside one boundary?
- Can APIs stabilize so consumers stop waiting every time?
- Can schema compatibility and contract tests apply?
- Is one shared component carrying too many responsibilities?
- Is ownership of data and side effects crystal clear?

This uses the **link between communication structure and software architecture** as a diagnostic signal, not a deterministic law predicting exact results of an org move.

## 10. Options Before Adding Teams or Management Layers

| Option | Potential Benefit | Costs and Limits | When to Trial |
| --- | --- | --- | --- |
| **Add team delivering independent value** | Multiple streams run concurrently | Onboarding, integration, shared prioritization | Demand is fairly independent with clear backlog |
| **Add people to existing team** | Adds skills without new team boundary | Higher intra-team sync and onboarding drag | Enough work and mentoring capacity exist |
| **Shift ownership to vertical slices** | Cuts handoffs between silos | Training, permission shifts, early transition risk | Stories routinely traverse multiple backlogs |
| **Platform self-service** | Cuts duplication and infra dependencies | Build, maintenance, internal product support | Multiple teams share stable infra demand |
| **Timeboxed facilitating team** | Upskills multiple teams | Risks becoming approval gate without exit plan | Temporary technical skill gaps |
| **Contract tests and CI** | Early bug detection, fewer manual checks | Test investment and pipeline reliability | High integration/contract rework |
| **Limit WIP, clarify pull policies** | Finish open work first | Needs habit shifts across teams | Review/integration queues swelling |
| **Clarify/delegate decision rights** | Cuts low-risk decision latency | Needs guardrails and bounds | Repeated multi-step sign-offs |
| **Add management layer with distinct duties** | Strategic/risk governance, people growth | Cost and potential approval-chain drag | Needs exceed current authority/structure |
| **Keep structure, run small trial** | Low reversal cost, fast data | May not solve long-term demand | Root cause still uncertain |

A core rule is **diagnosing the real bottleneck before picking org shapes**. If a red pipeline blocks 10 people, hiring 5 more Developers will not fix the pipeline automatically.

## 11. Measuring Coordination Costs in the Right Units

### 11.1. Hypothetical Workweek Across Three Teams

| Activity | People | Duration / Person | Effort |
| --- | ---: | ---: | ---: |
| API contract alignment meeting | 6 | 45 min | 4.5 person-hours |
| Pre-meeting doc prep | 3 | 30 min | 1.5 person-hours |
| Rework from two differing interpretations | 2 | 3 hrs | 6 person-hours |
| **Logged total** | | | **12 person-hours** |

Math check: **6×45/60 + 3×30/60 + 2×3 = 4.5 + 1.5 + 6 = 12**.

**Never assume all 12 hours are waste.** Meetings and prep can prevent major bugs; the six rework hours might stem from skipping early contract tests. Nor should those six rework hours be double-counted if already logged inside story effort.

### 11.2. Report Elapsed Wait Separately

Suppose an item waits sequentially:
- 1 day for contract.
- 2 days for integration environment.
- 1 day for approval.

If all three are **truly sequential on the critical path**, they can extend delivery by **4 working days**. If overlapped with other work, completion impact is smaller.

Never add **12 person-hours + 4 elapsed wait days** into one single hour count. Report **hands-on effort** separately from **elapsed wait experienced by users**.

### 11.3. Cost of Delay Is a Third Question

Cost of delay is **lost value or rising risk from late arrival**:
- Late permission-bug fixes extend exposure window.
- Launching registration after workshop kickoff misses opportunities.
- Minor non-urgent tweaks lose little value if delayed a few days.

Do not simply multiply wait days by Developer salaries and claim you priced **cost of delay**. Real pricing requires product data, scenarios, uncertainty, and timing.

## 12. Illustrative Business Case: Adding Five Developers and a Third Team

### 12.1. Capacity-Growth Model with Coordination Cost

Suppose:
- Two current teams total **10 Developers**.
- They deliver an average of **12 comparable user stories per month** under the same Definition of Done.
- Adding **5 Developers** forms a third team.
- If completely independent, the new team could add **6 items/month**.
- New dependencies cost an equivalent of **2 items/month**; integration rework costs another **1 item/month**.

~~~text
Current throughput:                           12 items/month
Hypothetical gross capacity added:          +  6 items/month
Hypothetical coordination drag:             −  2 items/month
Hypothetical rework drag:                   −  1 item/month
-------------------------------------------------------------
Scenario effective throughput:                15 items/month
Net gain:                                      3 items/month
~~~

Developer count rose **(15−10)/10 = 50%**, while hypothetical throughput rose **(15−12)/12 = 25%**. This is **not a universal 50%-efficiency law**: +6, −2, and −1 are invented parameters for reasoning practice, unmeasured from any real team.

### 12.2. A Bounded Financial Calculation

If **hypothetical fully loaded cost** per Developer is 60 million VND/month:
- Added staffing cost: **5 × 60 = 300 million VND/month**.
- Under the scenario, net items added: **3 items/month**.
- Descriptive ratio: **300/3 = 100 million VND added staffing cost per net added item in the scenario**.

**This is neither ROI nor the real monetary value of a story.** Items differ in value, complexity, support load, ops cost, and risk. Onboarding, tooling, transition costs, and business returns are omitted. Never use this ratio to judge individual productivity.

### 12.3. Competing Option: Cut Dependencies with the Existing Team

Another option keeps 10 Developers and invests in CI, contract tests, and self-service. Suppose post-transition throughput rises **from 12 to 14 items/month**, requiring tooling investment, training, and upkeep.

We cannot automatically conclude **14 items** beats **15 items**. Compare:
- Real demand and Product Goal.
- Value of the marginal added items.
- Time until new capability stabilizes.
- Independence of work streams.
- Risk of keeping the current setup.
- Long-term operational cost.
- Team reliability and sustainability.

### 12.4. Use Scenarios Instead of Exact Promises

| Scenario | Characteristics | Questions to Check |
| --- | --- | --- |
| **Optimistic** | New team owns a low-dependency domain, steady quality | Does the backlog hold enough independent streams? |
| **Baseline** | Capacity grows alongside handoffs and integration rework | Are waits, defects, and true capacity measurable? |
| **Pessimistic** | New team faces constant approvals, fuzzy ownership, flaky CI | Should boundaries shift or the plan stop? |

**Investment choices need assumptions, scope, test criteria, and review dates**, not just headcount numbers.

## 13. When Adding a Team Truly Creates Value

A new team makes more sense when:

1. A **fairly independent, long-term demand stream** exists—not a temporary task batch.
2. The team can own **value slices** with a clear Definition of Done.
3. Needed specialty cannot be solved efficiently via training or shared platforms.
4. Data/API boundaries are clear enough to avoid simultaneous multi-place edits on every story.
5. Product Goal/priorities align at the appropriate level.
6. Teams hold technical authority inside ownership bounds without begging permission per edit.
7. CI, contract tests, and integration environments are reliable enough.
8. Onboarding capacity exists without stalling existing teams.
9. Incident response and post-release ownership are clear.
10. Gains are judged via **outcomes + quality + flow**, not ticket counts.

### 13.1. Technical Enablement Teams Differ from Approval Teams

An enablement team teaches security tests, TDD, or observability so product teams self-execute within guardrails. If the enabling team insists every PR pass through it to “sign off,” huge queues form.

Good enabling output is **shrinking dependence on itself** over time—not absorbing ever more tickets.

### 13.2. Platform Teams Must Aim for Self-Service

If every team waits for a platform team to build test environments manually, having the platform team may not cut costs. Provide:
- Clear APIs/tools.
- Runnable docs and examples.
- Fitting self-service rights.
- SLE/support paths for exceptions.
- Contract/versioning and rollback rules.
- Clear operational ownership.

## 14. When Adding a Management Layer Is a Reasonable Choice

A management layer can fit when:
- Cross-product budget allocation lacks an accountable owner.
- Strategic goal conflicts exceed any single Product Owner/team’s scope.
- Skill growth, hiring, and people care exceed current manager span.
- Legal, safety, or operational risks demand independent accountability.
- Inter-departmental blockers recur for lack of resolution authority.
- Existing governance produces **unowned decisions**, not merely slow ones.

**The new layer must deliver distinct duties and outcomes**, not just an extra middle signature.

### 14.1. Define Decision Rights Upfront

~~~text
Decision type:
- Who preps evidence and executes directly?
- Who holds final decision authority?
- Who must be consulted?
- Who only needs to be informed?
- When does a choice exceed delegated bounds?
- What triggers independent review?
- Delegation rules?
- Needed-by timing; backup when owner is away?
- Escalation path and where outcomes are logged?
~~~

For multi-team high-risk decisions, use decision logs or ADRs. Never write ADRs for variable renames. The aim is **clear rights, sufficiently fast decisions, and appropriate risk control**.

### 14.2. Measuring Outcomes of Added Management

- Did latency on key decisions drop?
- Are priority conflicts resolved rather than bounced around?
- Were low-risk choices clearly delegated?
- Are quality and incident handling protected?
- Are teams more autonomous, learning, and sustainable?
- Did repeat escalations of identical issues drop?
- Is the Product Goal advancing better?

A new layer adding reports without improving those outcomes **needs review**.

## 15. Scrum When Multiple Scrum Teams Share One Product

### 15.1. One Product Needs Value and Quality Transparency

Per the Scrum Guide 2020, when **multiple Scrum Teams work on one product**, they share **one Product Goal, Product Backlog, and Product Owner**, and **mutually define and adhere to one Definition of Done**. This prevents one team calling Done on merge while another calls Done on unit tests without an integrated Increment.

Mind **product boundaries**: teams on distinct products keep separate Product Goals and Product Backlogs. Never enforce one company-wide org model across truly separate products.

### 15.2. Helpful Coordination Practices

- Refinement clarifies high-dependency PBIs before Sprint Planning.
- Developers jointly spot integration risks, contracts, and DoD implications.
- Build integrated Increments frequently rather than deferring to an “integration Sprint.”
- Inspect Product Goal progress together rather than just summing per-team story points.
- Use Sprint Review for outcomes and stakeholder feedback, not as a mandatory release approval gate.
- Use Retrospectives to inspect waits, handoffs, CI, and quality, choosing improvement trials.

### 15.3. Never Turn Coordination Meetings Into a New Management Layer

A cross-team sync helps clear shared blockers. Formats like **Scrum of Scrums** can fit when useful, yet are **not mandatory events in the Scrum Guide 2020**. Meetings need **issues, empowered problem-solvers, decisions, and actions**—not teams reciting status lists.

## 16. Kanban and XP Cut Coordination Costs

### 16.1. Kanban: Exposing External Queues

A workflow might look like:

~~~text
Ready -> Doing -> External dependency -> Integration -> Verify -> Done
                  |                    |
                  +-- Blocked: API      +-- Blocked: environment
                  +-- Blocked: approval
~~~

Teams must state Started/Finished points, blocked handling, WIP policies, and Done criteria. A started item that gets blocked **remains WIP** inside that boundary—never push it back to Ready just to polish dashboards.

Inspect:
- Work item age and blocked items.
- Cycle time distribution and long tails.
- Product-level throughput.
- CFDs across Review/Integration/Waiting bands.
- Service Level Expectations for standard review requests when suitable history exists.

**An SLE is a distributional expectation, not automatically an SLA or guarantee every request finishes inside threshold.**

### 16.2. XP and Continuous Integration Engineering

Useful practices:
- **TDD:** encodes business behavior and regression checks.
- **Contract tests:** verifies APIs/events across teams.
- **Continuous integration:** integrates early, preventing Sprint-end contract surprises.
- **Pair programming:** solves hard issues directly and spreads knowledge.
- **Simple design / refactoring:** trims unnecessary coupling.
- **Small releases:** tightens feedback loops and limits blast radius.
- **Appropriate collective ownership:** avoids waiting on one specialist for every edit.

### 16.3. Example of a Testable Contract

~~~gherkin
Feature: Workshop registration status

  Scenario: PENDING does not mean seat is reserved
    Given a registration request in PENDING status
    When the client fetches status details
    Then the API returns business status PENDING
    And the client does not display "Seat Confirmed"

  Scenario: API timeout
    Given fetching status fails
    When the client displays feedback
    Then the client does not assume registration is CONFIRMED
~~~

This is an **illustrative specification**, not proof the live system is safe. Permission, integration, transaction, and concurrency tests remain necessary when risks apply.

## 17. Distributed Teams and Cross-Time-Zone Communication Costs

Adding a team in another region adds expertise and working hours, yet **time-zone gaps can turn small questions into multi-day calendar waits** without good handoffs.

Coordination pattern:
1. **Async first:** stories, API contracts, data, expected/actuals, tests, and questions written clearly.
2. **Sync when needed:** huddles with the right people to settle fuzzy, risky, or urgent topics.
3. **Async follow-up:** log rationale, owner, action, deadline, and review location.
4. **Handoffs:** recipients know next steps, untested gaps, risks, and evidence sources.
5. **Incidents:** severity-based on-call and escalation—never expect 24/7 availability from everyone.

Never treat **non-response while the recipient is off-hours** as irresponsibility. Measure **elapsed calendar time** affecting delivery dates separately from **working-hour response time**.

## 18. End-to-End Case: Will Adding an Integration Team Fix the Bottleneck?

### 18.1. Product Goal and Two Existing Teams

- **Team Enrollment:** registration rules, capacity, and data.
- **Team Experience:** UI, statuses, and learner journey.
- **Product Goal:** learners can register, see accurate results, and never get over-confirmed past capacity.

Observed problems: many stories touch UI and API, PRs wait for contract reviews, integration bugs surface late. A proposal suggests adding **Team Integration** plus **manager contract sign-off**.

### 18.2. Diagram of a Risky Option

~~~mermaid
flowchart TD
    PO[Product Backlog] --> EX[Team Experience]
    PO --> EN[Team Enrollment]
    EX --> IN[Team Integration queue]
    EN --> IN
    IN --> AP[Management approval]
    AP --> REL[Release and learner feedback]
~~~

If every story must pass through an Integration queue then an Approval queue, the new team **creates two sequential wait points** despite capable staff. Conversely, if Team Integration builds automation and serves as a self-service platform, it can **cut waits instead of adding them**.

### 18.3. Four-Week Baseline (Hypothetical Data)

| Signal | Hypothetical Baseline | Note |
| --- | ---: | --- |
| Product throughput | 12 user stories Done/month | Same DoD, comparable item types |
| Average WIP | 15 items | Clear Started/Finished |
| Cycle time p85 | 14 calendar days | Consistent sample and formula needed |
| Median blocked time waiting for API contract | 2 working days | Only counting items with this block |
| Items awaiting integration at period end | 7 | Single snapshot, not full trend |
| Integration defects post-merge | 5 | Classified by severity |
| Severe post-release incidents | 1 | Tiny sample; infer no probability |

### 18.4. Three Realistic Options

**A. Create Team Integration as a mandatory gate.** Clear test ownership, yet every story faces handoffs, queues, plus manager approvals.

**B. Keep two teams, upgrade CI and contract tests.** Both keep owning integrated Increments, adding reliable test environments, pairing on tough boundaries, automated checks, and explicit decision rights.

**C. Add an integration-enablement / self-service platform team.** Builds tooling, guides, and test templates for teams while **never holding “Done” sign-off on stories**. Includes a review trigger once capabilities take root.

There is no best choice without knowing **the bottleneck’s root cause**. If tests fail because shared infra lacks capacity, C helps. If bugs stem from two teams failing to agree on API contracts, B may suffice. If a genuinely independent new product stream exists, an **independent value-delivery team** beats all three.

### 18.5. Trialing Before Major Reorganization

Illustrative four-week trial:

1. Pick user-story streams frequently touching both teams.
2. Lock `PENDING`/`CONFIRMED` contracts and data invariants.
3. Put contract/integration tests into CI.
4. Cap WIP in review/integration queues per trial policy.
5. Name who decides contracts and when to escalate.
6. Log item-level blocked time, decision latency, cycle time, and bugs.
7. Protect DoD, data rights, and rollback readiness.
8. Gather learner feedback on shipped Increments.
9. Post-trial, inspect results and unresolved causes.
10. Decide whether platform capacity or a new team is genuinely warranted.

Four weeks is **only an example**; it may yield too few items for stable percentile metrics.

### 18.6. Post-Trial Data and Inference Limits

Suppose the following **purely hypothetical** results appear:

| Signal | Before | After |
| --- | ---: | ---: |
| Product throughput | 12 | 14 items/month |
| Average WIP | 15 | 11 |
| Cycle time p85 | 14 | 11 calendar days |
| Median blocked time waiting on contracts | 2 | 1 working day |
| Integration defects | 5 | 2 |
| Severe incidents | 1 | 1 |

Teams can state:
- Throughput rose **2 items/month** across compared periods.
- Average WIP dropped **4 items**.
- p85 cycle time fell **3 calendar days**.
- Median contract wait fell **1 working day**.
- Integration defects fell by **3**.
- Severe incidents showed **no drop** in this tiny sample.

Yet **we cannot claim the trial alone caused all shifts**. Inspect story types, holidays, incidents, demand shifts, DoD, data quality, CI stability, and live user feedback.

### 18.7. Conditional Decision

A responsible proposal might state:

> “We are not adding a new approval gate for every story yet. Putting contract tests into CI shows signs of cutting waits, so we will continue the trial while keeping DoD intact. If a shared capability proves hard to maintain, we will evaluate a self-service platform team with clear SLEs. If backlogs reveal genuinely independent value streams, we will consider adding a domain-owning team. Every shift requires an owner, guardrails, and a review trigger.”

That is **learning from data** rather than dogmatically endorsing or rejecting adding teams long-term.

## 19. Designing Evidence-Backed Organizational Experiments

### 19.1. From Vague Assumption to Testable Hypothesis

Weak claim: “Adding a team will make us faster.”

Testable claim:

> “If registration-status work uses contract tests and both teams self-integrate instead of awaiting a shared approval gate, comparable items are expected to show lower blocked time and cycle time while data and access defect rates do not rise. We will observe across an adequate data window, log item-type shifts, and decide next steps from results.”

Pair with **baseline, success criteria, owner, and limits** for credible trials.

### 19.2. Minimum Dataset

- **Flow:** WIP, throughput, work item age, cycle time distribution.
- **Dependencies:** handoffs per item, blocked reasons, elapsed waits.
- **Decisions:** when needed, decision authority, decision latency.
- **Quality:** integration defects, post-release bugs, CI reliability, rework.
- **Product:** useful Increments, feedback, Product Goal outcomes.
- **People:** shift changes, cognitive load, single-person reliance, sustainable pace.
- **Cost:** onboarding time, tooling, operations, organizational cost.

Never use online hours or message response latency to **rank individuals**. Measure system structure to improve, never to build surveillance culture.

### 19.3. Confounders in Pre/Post Comparisons

Numbers shift due to:
- Differing work item types and sizes.
- Product Backlog prioritizing harder work.
- New hires onboarding.
- Holidays or production outages.
- Stricter DoD quality bars.
- Changes in item counting or Finished timestamps.
- CI or release environment changes.
- Seasonal customer demand.

Hence **before/after is observational**, not causal proof. Publish sample sizes, periods, boundaries, and concurrent changes.

### 19.4. Non-Negotiable Guardrails

An experiment boosting throughput **must never trade away**:
- Never over-confirming beyond capacity invariants.
- Data permissions and security.
- Definition of Done and Increment quality.
- Incident recoverability.
- Sustainable pace.
- Clarity on ownership and Product Goal.

If a critical guardrail fails, **stop/adjust before expanding the org change** without waiting for throughput charts to look nicer.

## 20. Common Mistakes

| Mistake | Why Wrong | Fix |
| --- | --- | --- |
| Assuming +50% staff yields +50% output | Ignores dependencies and onboarding | Hypothesis model, measure flow/outcomes |
| Treating n(n−1)/2 as meeting count | Only counts potential pairs | Map real dependency network |
| Calling all communication waste | Loses feedback, reviews, safety | Measure decision/control value |
| Measuring only meeting hours | Misses queues and rework | Track effort, wait, and rework separately |
| Summing all parallel durations | Wrong critical path | Draw dependency graph |
| Optimizing per-team throughput | No guaranteed Increment | Measure product-level Done |
| Starting lots of stories so everyone stays busy | WIP and queues swell | Cap WIP, prioritize finishing |
| Making an Integration team a gate on all work | Builds a new bottleneck | Automate, self-serve |
| Routing every PR through managers | Queue disproportionate to risk | Delegate and review by risk |
| Dropping security reviews for speed | Raises data exposure risk | Keep fitting guardrails |
| Missing decision owners | Endless unclosed debates | Define rights and escalation |
| Splitting one microservice per team | Increases ops and distributed coupling | Pick boundaries by domain/data |
| Multiple teams editing fuzzy contracts | Continuous rework | Contract-first, compatibility tests |
| Relying on one expert for every choice | Key-person bottleneck | Coaching, pairing, authorized backups |
| Treating story counts as dollar value | Items differ in value/size | Product outcomes and cost of delay |
| Omitting onboarding drag | Over-optimistic business cases | Time-phased scenarios |
| Stripping blocked items from WIP | Fake pretty dashboards | Keep honest data |
| Watching only completed items | Misses stuck aging items | Track work item age |
| Claiming victory from two short periods | Ignores confounders | State limits and keep observing |
| Multiplying cross-team status meetings | Cuts deep-work time | Meet strictly at decision points |
| Adding managers solely as reporting tiers | Leaves root causes untouched | Measurable duties and outcomes |
| Measuring speed while ignoring defects | Incentivizes unsafe shipping | DoD, quality, recovery |
| Org structure lacking review triggers | Keeps paying overhead as needs shift | Decision logs, trials, review checkpoints |

## 21. Guided Practice Exercises

### 21.1. Exercise A — Compute Communication Pairs (10 min)

A product grows from **4 teams to 7 teams**.

1. Calculate potential team pairs before/after.
2. Compute absolute increase and percentage increase.
3. Explain why you cannot conclude meetings increase by the same percentage.
4. Name three kinds of evidence to collect.

**Answer:** P(4) = **6**, P(7) = **21**, adding **15 pairs**, a **250% increase over initial pairs**. That is **connection opportunity**, not observed reality; collect dependency edges, blocked time, and integration/rework data.

### 21.2. Exercise B — Person-Hours vs. Decision Waits (10 min)

An 8-person meeting lasts 45 minutes. Later, a story awaits approval for two working days; the approver spends 15 minutes reading.

1. Meeting effort?
2. Approval effort?
3. Can you multiply two wait days by eight people to report waste?
4. When does approval push out the delivery date?

**Answer:** Meeting **8 × 45/60 = 6 person-hours**; approval **15/60 = 0.25 person-hour**. Two days is **elapsed wait**, not wasted person-days. It delays delivery if sitting on the critical path without overlap.

### 21.3. Exercise C — Critical Path (15 min)

A = 1 day; B = 3 days after A; C = 2 days after A; D = 2 days after B and C; E = 1 day after D.

1. Total diagram duration?
2. Two sequential 1-day approvals after E: new total?
3. One approval parallel to E, the second after both E and the first approval: new total?
4. Why not add B + C?

**Answer:** **7 days**, **9 days**, **8 days** under stated assumptions. B/C run in parallel so take **max(3, 2)**.

### 21.4. Exercise D — Review Queue (10 min)

8 review requests arrive per week; 6 get processed per week. Conditions hold steady.

1. How much does backlog grow after four weeks?
2. What if an added team sends more requests while review capacity stays flat?
3. Can you infer exact completion time for individual requests?
4. Name two improvement trials.

**Answer:** Grows roughly **(8 − 6) × 4 = 8 requests**. Backlog grows faster if arrivals rise; insufficient data to predict single-item time. Can trial **automated contract tests, self-service, low-risk delegation, WIP policies** depending on cause.

### 21.5. Exercise E — Business Case for Adding a Team (15 min)

Two teams have 10 Developers and 12 items/month throughput. Adding 5 Developers assumes +6 items/month capacity, −2 coordination drag, −1 rework drag.

1. Compute new throughput.
2. Compute percentage growth in staff and throughput.
3. If each person carries a hypothetical 60M VND/month loaded cost, what is added cost?
4. Can you immediately declare this good or bad?
5. What outcomes/quality data are needed?

**Answer:** **15 items/month**, staff **+50%**, throughput **+25%**, hypothetical staffing cost **+300M VND/month**. Insufficient to decide because assumptions are untested, items vary in value, and onboarding plus Product Goals matter.

### 21.6. Exercise F — What Should a New Management Layer Approve? (15 min)

Consider:
- Changing a UI label.
- Modifying a shared API contract.
- Changing personal-data view permissions.
- Over-budget infrastructure spending.

Propose **who decides, who must be consulted, when independent approval is required, and escalation rules**.

**Hint:** Low-risk edits delegate inside guardrails. Data rights or large budgets require proper authority. Never add managers to sign off every PR.

### 21.7. Exercise G — Drawing a Dependency Matrix (20 min)

Across UI, Enrollment, Notifications, and Platform:
1. Pick three recent stories (or hypothetical ones).
2. Draw real dependency edges, not every possible pair.
3. Log blocked time, reason, and contract.
4. Pick an edge reducible via tests, self-service, or boundary shift.
5. Pick one risk that must not be skipped.
6. Propose a small experiment and review date.

**Guiding answer:** Matrix includes **explanations for every major edge**, not an unsourced score table.

### 21.8. Exercise H — Organizational Experiment (20 min)

CFD shows the Review band thickening, p85 cycle time lengthening, and flat throughput. Leadership proposes adding a QA team and a manager.

Draft a proposal covering:
- Impacted Product Goal.
- Three testable hypotheses for causes.
- Baseline WIP, age, blocked time, quality.
- One improvement trial prior to reorganizing.
- Guardrails.
- Criteria to add vs. not add team/manager.
- Owner and next decision date.

**Hint:** Separate missing expertise from workflow or test bottlenecks. Adding people only helps when addressing the real constraint.

### 21.9. Exercise I — Concise Option Comparison (15 min)

Compare two options:
- A: New Integration Team; every story passes approval.
- B: Shared contract tests and CI; teams own integrated Done.

Compare:
- Dependencies added/cut.
- Expected wait time.
- Learning and operational costs.
- Data risks.
- Independent working capability.
- Verification methods.
- Stop/reversal conditions.

Never use connection-pair count as the sole reason to pick B.

### 21.10. Exercise J — Presenting Conclusions to Stakeholders (15 min)

Write a short memo answering:
- What do we know vs. not know?
- Why does local team throughput differ from product throughput?
- Which problem will a new team/layer solve?
- Which new handoffs/approvals might emerge?
- Which benefits and costs of delay remain unquantified?
- Which low-reversal trial should run first?
- Which data will keep or pivot the proposal?

### 21.11. Self-Assessment Rubric

| Criterion | Needs Work | Acceptable | Strong |
| --- | --- | --- | --- |
| **Coordination cost** | Mixes all costs into one hour count | Separates person-hours, waits, rework | Grasps critical path and risk-protection value |
| **Team connections** | Treats P(n) as meeting count | Computes P(n) with proper bounds | Maps real dependency graphs |
| **Flow** | Watches only team velocity | Tracks product throughput, WIP, cycle time | Combines age, quality, and outcomes |
| **Management** | Assumes signatures needed for every edit | Aligns decision rights to risk | Cuts queues, grows autonomy, verifies gains |
| **Structure** | Adds headcount on gut feel | Compares ownership/platform/automation options | Runs conditional trials factoring switching costs |
| **Agile** | Boosts task output only | Ties to DoD and Product Goal | Adapts on evidence, delivers sustainable value |

## 22. Ready-to-Use Templates

### 22.1. Cross-Team Dependency Log Sheet

~~~text
Product Goal / item:
Team A / Team B:
Output needed from other team:
Dependency type: sequential / shared / bidirectional / sync:
Contract source and owner:
Started/Finished per workflow:
Blocked start/exit timestamps:
Elapsed wait and working-hour context:
Direct coordination person-hours (if needed):
Rework or integration defects:
Final decision owner:
Escalation mechanism:
Risk if review step is dropped:
Dependency-reduction proposal:
Verification criteria:
~~~

### 22.2. Organizational Change Comparison Sheet

~~~text
Problem and Product Goal:
Current flow/quality data:
Product boundary and DoD:
Observed bottlenecks/queues:
Root-cause hypotheses:
Option A:
Option B:
Option C (if needed):
For each option:
- Expected benefits
- Added or removed handoffs/decision layers
- Team boundaries and contracts
- Transition/onboarding costs
- Long-term operational costs
- Data, permission, and quality guardrails
- Unknowns
- Trial method and review trigger
Decision owner:
~~~

### 22.3. Decision-Rights Card

~~~text
Decision type:
Impact scope:
Direct executors:
Final decision authority:
Mandatory consultees:
Informed-only parties:
Threshold for independent review:
Delegation rules:
Needed-by timing:
Backup when owner is away:
Escalation mechanism:
Decision log / ADR:
Review trigger:
~~~

### 22.4. Coordination-Cost Reduction Experiment Sheet

~~~text
Experiment ID:
Product Goal and scoped work:
Baseline: WIP, throughput, cycle time, age:
Baseline: blocked waits, handoffs, decision latency:
Baseline: integration defects/incidents:
Hypothesis:
Small intervention:
Owner and participating teams:
Planned start/end dates:
Confounders to record:
Guardrails and stop triggers:
Post-trial data, sample size, limits:
Decision (keep/tune/stop/expand):
Re-check milestone:
~~~

### 22.5. Post-Restructuring Review Sheet

~~~text
Before and after structure:
Change objective:
Effective date and transition costs:
New team ownership and dependencies:
Approval steps and decision rights:
Throughput, WIP, cycle time distribution:
Work item age and blocked time:
Integration/quality incidents:
User feedback and outcomes:
Team feedback on sustainability:
Concurrent changes in same period:
What can vs. cannot be concluded:
Keep/adjust/reverse decision:
~~~

Templates are **learning and decision tools**, not mandatory Scrum procedures. Scale detail to the decision’s impact.

## 23. Checklist Before Adding a Team or Management Layer

**Understand the Problem:**

- [ ] Delayed Product Goal and user value are explicitly stated.
- [ ] Local team outputs are separated from truly Done Increments.
- [ ] Work items, Started, Finished, and DoD are defined consistently.
- [ ] WIP, throughput, cycle time, and work item age data exist.
- [ ] Review, integration, approval, and rework queues have been observed.
- [ ] Capacity shortages are distinguished from workflow bottlenecks.
- [ ] Key assumptions are logged separately from observed facts.

**Evaluate Costs:**

- [ ] `n(n−1)/2` is used solely as potential connection pairs.
- [ ] A real dependency graph/matrix exists.
- [ ] Person-hours and elapsed wait are kept separate.
- [ ] Parallel activities are not summed into a false critical path.
- [ ] Risk-reduction value of reviews is weighed alongside wait cost.
- [ ] Onboarding, tooling, ops, and switching costs are factored in.
- [ ] Throughput or story points are not treated as monetary value themselves.

**Design Teams / Governance:**

- [ ] New team holds a clear value stream/capability and ownership.
- [ ] No new gate added for every story where self-service works.
- [ ] API/data contracts and integration remain verifiable.
- [ ] Temporary collaboration considered instead of permanent layers where apt.
- [ ] New management layer holds distinct duties and outcomes.
- [ ] Low-risk choices delegate cleanly within fitting guardrails.
- [ ] Mandatory data, security, and safety controls remain intact.
- [ ] Decision owners and cross-team escalation paths are explicit.
- [ ] Multiple Scrum Teams on one product share Product Goal, backlog, and DoD.
- [ ] CI, contract tests, pairing, and WIP policies weighed before adding approvals.

**Verify and Improve:**

- [ ] At least two options compared, not just “add people or not.”
- [ ] Baseline, hypothesis, metrics, and trial horizon defined.
- [ ] Guardrails for quality, users, and sustainable pace are explicit.
- [ ] Keep, tune, or reversal criteria established.
- [ ] Causal claims avoided from tiny before/after tables.
- [ ] Outcomes judged via **product flow, quality, and outcomes**, not isolated team KPIs.

**Conclusion:** Adding teams or management layers is a **work-system design choice**. Gains can flow from deeper expertise, independent value streams, clearer delegation, and risk protection. Costs can arise from handoffs, queues, sequential decisions, integration, and rework. A responsible assessment **maps real dependencies, separates effort from waiting, examines critical paths and flow metrics, compares options, and trials low-reversal changes with guardrails**. Anchored on the Product Goal, quality, and early feedback, multiple teams can collaborate to ship better software without turning coordination itself into a new bottleneck.

# Handling Hard Deadlines and Negotiable Scope

An Agile team building a learning platform has a partner-committed launch to open workshop registration on **December 15**. Three weeks remain, and several capabilities are incomplete: seat reservation, status lookup, confirmation emails, advanced search, report exports, and a monthly calendar view. Stakeholders insist "everything must finish on that date"; Developers worry concurrency testing and access checks are unfinished; the Product Owner must decide what truly has to work on launch day. If the team merely replies "Agile means flexible deadlines," they risk breaking a real commitment. If they try to ship everything by skipping tests, they risk delivering **an unreliable system** on time.

**Handling hard deadlines and negotiable scope** is the craft of **clarifying non-negotiable constraints, offering scope and implementation options, protecting quality, and forecasting honestly to authorized decision-makers**. Agile never promises that any arbitrary pile of work fits inside any deadline. Agile provides ways to **get feedback early, shrink batch sizes, and adapt to real evidence** to maximize value within known limits.

This lesson belongs to the **Governance and Constraints** chapter of **AGILE_DEVELOPMENT**. It links Agile values and principles with **Product Backlog, user stories, Scrum, Kanban, XP, workflow, continuous quality, and incremental release**. It uses a consistent workshop scenario alongside constraint classifiers, decision templates, forecasting examples, diagrams, and exercises.

## 1. Learning Objectives

After studying this lesson, you can:

1. Distinguish **truly mandatory deadlines**, planning milestones, target wishes, and assumptions requiring verification.
2. Identify constraint types: **time, legal/contractual, budget, quality, security, capacity, dependencies, and operations**.
3. Separate **mandatory outcomes** from desired feature lists, defining a **minimum safe, valuable scope**.
4. Negotiate scope using evidence, stating explicitly **what stays, defers, changes, or drops** and the consequences of each option.
5. Forecast using capacity and flow data, expressing **uncertainty, assumptions, risks, and decision gates** instead of false commitments.
6. Distinguish **Sprint Goal, Sprint Backlog, Product Goal, and Definition of Done** when changes hit near a hard milestone.
7. Plan verification, integration, phased rollout, and recovery **without trading away quality standards**.
8. Establish governance and decision paths when deadlines, scope, and safety collide.
9. Apply the workshop example, trade-off tables, and checklists to guide tough stakeholder conversations.

## 2. Agile Does Not Mean Everything Is Flexible

Agile values **responding to change over following a plan**, yet never claims teams can ignore contracts, safety duties, budget caps, or immovable customer events. Real constraints come from external reality:

- **Scheduled events:** Registration portals must be live before orientation or a conference.
- **Contractual obligations:** A specified capability must be delivered by an agreed date.
- **Regulations / audits:** Records, evidence, or controls must be ready by effective dates.
- **Partner dependencies:** Legacy APIs sunset or vendors close migration windows.
- **Financial limits:** Budgets are capped rather than infinitely extendable.
- **Safety and quality:** User data cannot be exposed or transactions corrupted just to ship fast.

**What Agile does well is expose options and risks sooner**, not pretend limits do not exist.

### 2.1. Distinguish How "Hard" a Deadline Really Is

Both statements below get called "hard deadlines," yet mean very different things:

1. "Our partner stops accepting legacy API traffic on date D; after that, the current system breaks." → An **external dependency event** requiring verification and response.
2. "I want a monthly calendar view by date D so reports look nice." → A **management target or wish**, not automatically non-negotiable.

Even in the first case, **the date may be fixed while the solution is not**. Teams may choose minimal integration, controlled manual fallback, narrower service scope, or another valid, safe transition path.

### 2.2. Do Not Use Agile as an Excuse for Broken Promises

If a team knows early that scope exceeds capacity yet stays silent until right before the milestone and says "Agile doesn't commit," that is **a lack of transparency**, not smart adaptation. Responsible planning **re-evaluates frequently, surfaces risk while options still exist, and informs authorized deciders**.

## 3. Four Opening Questions When Facing a Hard Deadline

Before rushing or cutting features, clarify:

| Question | Purpose | Workshop Example |
| --- | --- | --- |
| **Why does this date exist?** | Separate real constraints from wishes | Event partner publicly announced registration opening |
| **What must be true on that date?** | Identify required outcomes and acceptance rules | Eligible learners reserve seats accurately and see status |
| **What choices remain open?** | Find negotiation space in scope or implementation | Reminder emails, monthly calendar, advanced filters can come later |
| **Who holds decision authority?** | Prevent unauthorized changes to contracts, quality, or priorities | Product Owner, contract rep, security/ops per policy |

An immovable date does not freeze every feature, assumption, or implementation detail.

## 4. Constraint Classification: Fixed, Conditional, Negotiable

Avoid simplistic "hard/soft" labels that hide nuance. A constraint can be **fixed within a specific scope** while allowing **alternative ways to comply**.

| Constraint Category | Example | Verification Questions | Viable Options |
| --- | --- | --- | --- |
| **Verified external date** | Partner API retires legacy version on date D | Official notice/contract? Exact impacted scope? | Switch integration path, drop secondary features, approved bridge |
| **Safety / compliance duty** | Access control and data protection mandatory | Which standard applies? Who confirms? | Preserve controls, narrow scope, or keep feature disabled |
| **Maximum budget** | Cap on vendor spend and staffing | Which scope is funded; who approves changes? | Trim scope, change approach, escalate funding decision |
| **Team capacity** | Only one data specialist available for three weeks | Any backup, competing work, wait times? | Cut WIP, prioritize bottleneck, pairing, adjust scope |
| **Dependencies** | Partner must finish contract tests before opening | Exact input needed, by when, any SLA? | Early spike, mock/contract tests, fallback plan |
| **Product wishes** | Monthly calendar, advanced filters | Required for initial outcome? | Defer, slice, drop from first release |
| **Internal milestones** | Want full demo at Sprint Review | Transparency check or contract condition? | Demo Done Increment; honestly note unfinished items |

### 4.1. Never Guess Legal Obligations

For statutory, contractual, or audit deadlines, engineering teams must **identify authoritative sources and involve qualified domain/legal authorities**. Never infer "the law requires all features complete on date D" from hearsay.

### 4.2. Constraints Can Shift After Formal Decisions

"Cannot move" sometimes means **engineering lacks authority to move it**, not that nobody can renegotiate. If contracts, compliance scope, or launch dates need revision, **bring options and impact to authorized owners**; never alter them unilaterally or assume sign-off.

## 5. Recording Constraints as Verifiable Facts

When a deadline arrives only as "must finish before date D," the team lacks data to forecast and manage risk.

### 5.1. Constraint Record Template

~~~text
CONSTRAINT NAME:
SOURCE: Contract / event / regulation / internal decision / dependency
MANDATORY REQUIREMENT:
DATE / MILESTONE / TIMEZONE AND EFFECTIVE CONDITIONS:
SOURCE DOCUMENT OR EVIDENCE:
AUTHORITY TO CONFIRM:
AFFECTED USERS AND SYSTEMS:
PASS / FAIL CRITERIA:
ASSUMPTIONS NEEDING VERIFICATION:
RISK IF MISSED:
NEGOTIABLE ELEMENTS:
DEPENDENCIES / PRIOR CHECKPOINTS:
MITIGATION OPTIONS:
CURRENT DECISION / OWNER:
REVIEW DATE:
~~~

This template is a **learning tool**, not a mandatory Scrum artifact. Keep detail proportional to risk.

### 5.2. Example Record for Registration Opening

| Field | Illustrative Value |
| --- | --- |
| Constraint | Open registration on Dec 15 per partner schedule |
| Mandatory | Valid registration path, capacity control, trustworthy status |
| Milestone | Dec 15; exact hour and timezone must be confirmed |
| Evidence | Event schedule and commitment verified by authorized owner |
| Negotiable parts | UI polish, reminder emails, advanced filters, staged cohort timing |
| Non-negotiable | Data protection, authorization, confirmation accuracy |
| Dependencies | Load testing, verified workshop catalog, ops access |
| Decision makers | Product Owner for product scope; contract/legal and ops owners per mandate |
| Review point | After integration test / risk review at scheduled date |

This example **asserts no specific legal duty**, and dates serve purely for learning.

## 6. Fix the Required Outcome, Negotiate Solution and Scope

When a date is fixed, the first move is not "grab the shortest stories." Ask: **"What must users or recipients be able to do on that day?"**

### 6.1. Breaking Down a Large Request

Stakeholder says:

> "On Dec 15 we must have the full workshop system: registration, emails, filters, monthly calendar, cancellations, reports, dashboards, and external integration."

The team clarifies:

| Capability | Needed for Safe Launch? | Rationale or Condition |
| --- | --- | --- |
| View eligible workshops with open seats | **Yes** | Learners must pick the right session |
| Reserve exactly one seat and see clear status | **Yes** | Core behavior; needs consistency and authorization |
| View one's own registrations | **Usually needed** | Cuts ambiguity, aids reconciliation |
| Support path when errors/failures occur | **Yes, appropriately** | Route to assist affected learners |
| Pre-session reminder emails | Deferrable | Mandatory only if contract/product terms require |
| Multi-layer monthly calendar | Deferrable | Not needed for valid registration if simple list works |
| Advanced filtering | Deferrable | Simple curated list can substitute initially |
| Full analytics dashboard | Splittable | Verify mandatory reports; advanced analytics come later |
| Cancellation mechanism | Must clarify | May be a business obligation; never drop by default |

**These labels are example assumptions**, not fixed rules for every product. If contracts mandate email or immediate self-service cancellation on launch day, they belong in mandatory scope.

### 6.2. Minimum Viable Scope vs. "Ship Broken Work and Call It MVP"

**Minimum viable scope** under a hard deadline must:

1. Deliver valuable behavior or satisfy obligations.
2. Meet corresponding **acceptance and quality criteria**.
3. Be verifiable, integrated, and operable within explicit limits.
4. Handle essential failure and edge cases.
5. Never rely on an unready secondary feature lacking an approved workaround.

**Minimum** refers to the number of capabilities chosen, **not permission to lower minimum safety**.

### 6.3. Keep One Complete Core Rather Than Many Half-Built Pieces

A system with a registration UI, half-finished APIs, and pretty emails over an untested database is **not a complete value slice**. A simple "view open seats → reserve one seat → confirm accurately → check status" flow—tested and operable—is far more trustworthy.

## 7. Separating "Must-Have," "Should-Have," "Could-Have," and "Won't-Now"

One scope-negotiation tool classifies items by necessity for **a specific milestone**, similar to MoSCoW:

| Tier | Meaning for This Milestone | Workshop Example |
| --- | --- | --- |
| **Must** | Without it, the outcome/obligation fails or cannot operate safely | Accurate seat confirmation; access control; reconcilable state |
| **Should** | High value, yet an approved temporary workaround/delay exists | Confirmation email if in-app status is clear and no other constraint binds |
| **Could** | Helpful if capacity permits, without harming Must items | Advanced filters, sharing widgets |
| **Won't now** | Excluded from this release; open for future review | Complex monthly calendar, deep personalization |

### 7.1. "Must" Demands Justification

If everything is labeled Must, **prioritization disappears**. For each Must, ask:

- If missing, which **mandatory outcome** breaks?
- Is there a specific legal/contractual requirement or concrete risk?
- Does a simpler option still satisfy the condition?
- Who holds authority to confirm it as Must?
- If it cannot finish, what is the **fallback plan**?

### 7.2. Prioritization Is Not a Simple Vote

In Scrum, the Product Owner is accountable for maximizing value and ordering the Product Backlog. Yet for compliance obligations, operational readiness, and commitments outside PO scope, **relevant authorities must participate**. Never drop security controls just because Could items get more votes.

## 8. Three Valid Levers When Time Is Truly Fixed

When the date holds, choose among valid variables without **pretending quality is optional**.

### 8.1. Lever 1 — Scope

- Defer lower-need capabilities.
- Reduce business variants only when still valid.
- Limit experience variants in the initial release.
- Replace full automation with a simpler workflow **that is approved and verified**.
- Stage phases so users still get a complete result at each step.

### 8.2. Lever 2 — Implementation Approach

- Pick simpler technical designs within acceptable bounds.
- Integrate and test early to retire risk.
- Use contract tests to catch dependency drift early, yet **never claim real integration is verified** until tested against real systems.
- Swarm on bottlenecks: early reviews, pairing, joint blocker removal.
- Automate repetitive steps to preserve feedback cadence.

### 8.3. Lever 3 — User Rollout Plan

- Open to one eligible group first, expanding as guardrails pass.
- Use feature flags or phased release where valid.
- Prepare support/load-relief processes for launch window.
- Negotiate target-audience or service-scope limits **if commitments allow**.
- Prepare honest messaging if a capability is not yet enabled.

### 8.4. Levers Never to Use as "Shortcuts"

- Skipping critical data or authorization tests.
- Marking PBIs Done before meeting Definition of Done.
- Fudging progress numbers or hiding open defects.
- Assuming sustained overtime acts as fixed extra capacity.
- Deploying untested code hoping production catches bugs.
- Unilaterally altering contractual duties or user rights.
- Throwing extra people in at the last minute without accounting for coordination and onboarding cost.

## 9. Protecting Quality Does Not Mean Freezing Every Technical Detail

**Quality** covers attributes an Increment needs to be trustworthy and fit for purpose. Part is **mandatory**; other parts can adapt to real risk and usage.

| Dimension | What Must Be Protected | What Can Be Designed Differently |
| --- | --- | --- |
| Registration accuracy | Never overbook capacity or create conflicting records | Choice of transaction, locking, or constraint mechanism after review |
| Authorization | No unauthorized viewing/editing of others' data | Module structure or auth library choice |
| User feedback | Accurate, understandable status | Minimalist list instead of rich monthly calendar |
| Operability | Detect, respond to, and recover from major errors | Automation depth and tiering matched to risk |
| Testing | Sufficient evidence for high-risk behaviors | Mix of fast unit, integration, and exploratory tests by defect type |
| Maintainability | Avoid uncontrolled risk to future changes | Defer non-essential architectural optimizations |

### 9.1. "Cutting Polish" Differs from "Cutting Safety"

Teams can cut animations, non-core UI styling, or extra theme variants. Never call dropping audit logs, access checks, or duplicate prevention "cutting polish."

### 9.2. Do Not Treat Arbitrary Test Thresholds as Proof of Safety

"90% coverage" does not prove concurrent transactions work; "green pipeline" only confirms **configured checks** passed. Ground verification in **product risk and appropriate evidence**.

## 10. Using the Backlog as a Scope-Decision Tool

The **Product Backlog** is an ordered list of what is needed to improve the product. Under a hard deadline, clarify how each item connects to outcomes, risks, and dependencies.

### 10.1. Product Backlog Decision Table

| PBI | Supported Outcome / Duty | Risk / Dependency | Evidence Status | First-Milestone Decision |
| --- | --- | --- | --- | --- |
| View eligible workshops | Learners pick right session | Schedule/capacity data | Basic flow tested | Keep |
| Reserve last open seat | Core transaction | Concurrency, data, permissions | Concurrency test failing | Keep and prioritize verification |
| View own registration | Clear status | Data access rights | API in review | Keep in minimal scope |
| Reminder email | Post-registration convenience | Partner email service | No contract test yet | Defer if non-mandatory |
| Advanced filters | Browsing convenience | UI interactions | No essential evidence | Defer |
| Mandatory report export | Reporting commitment | Format/timing unconfirmed | Requirements unclear | **Clarify immediately** before deciding |

### 10.2. Avoid Mechanical Scoring

Value/cost matrices help discussion, yet **legal and safety duties must not lose out simply because their "business value" is hard to score**. Mandatory constraints sit at the decision boundary before ranking discretionary value.

### 10.3. "Defer" Must Be Concrete

Deferring an item means:

- Removing it from the current delivery commitment.
- Documenting the reason, assumptions, and user impact.
- Naming who holds authority to re-order it later.
- Updating relevant stakeholders.
- Checking that no hidden Must dependency looks falsely resolved.

Never label a **mandatory safety item** as "next Sprint" if doing so leaves the current release unfit.

## 11. Vertical Slicing for Early Value

Hard deadlines quickly expose the flaw of **"finish all backend → finish UI → test at the end."**

### 11.1. Example Verifiable Slices

| Slice | Complete Value | Required Verification |
| --- | --- | --- |
| A. View eligible workshops | Learners see sessions they qualify for with open seats | Data, display, and access rules |
| B. Register in open workshop | Valid request confirmed accurately | Rules, transactions, concurrency, errors, status |
| C. View own registration | Learners verify outcome | Authorization and data consistency |
| D. Cancel per policy | Learners release seats cleanly | Cutoff rules, status, access, data |
| E. Reminder emails | Learners miss fewer sessions | Email contract, send status, data rights |

If the first milestone only needs A+B+C, the team achieves an **end-to-end flow**, deciding D and E by actual obligation and priority.

### 11.2. Technical Tasks Do Not Equal an Increment

Tasks like "create DB table," "write controller," and "build UI" may be needed, yet **individual tasks rarely yield usable value**. A vertical slice must be **integrated and meet completion standards**.

### 11.3. Connect to Early Feedback

Once A runs, check if learners grasp workshop eligibility. Once B is ready, run integration tests and verify transaction paths. Once C finishes, test the user journey. **Never wait for all Could items to finish before gathering feedback.**

## 12. Scrum: Hold the Sprint Goal, Negotiate Sprint Backlog Scope

In Scrum, the **Product Goal** is the product's long-term objective; the **Sprint Goal** is the single objective for a Sprint; the **Sprint Backlog** comprises the Sprint Goal, selected PBIs, and Developers' execution plan.

### 12.1. What Can Change Mid-Sprint?

Scrum Guide 2020 specifies during a Sprint:

- **No changes are made that would endanger the Sprint Goal.**
- **Quality does not decrease.**
- The Product Backlog is **refined as needed**.
- Scope may be **clarified and renegotiated with the Product Owner** as more is learned.

Thus, if a secondary PBI exceeds capacity, Developers can negotiate scope with the Product Owner while **preserving the Sprint Goal and DoD**. Never quietly delete an acceptance criterion to keep a burndown chart looking tidy.

### 12.2. A Sprint Goal Is Not a Complete Feature List

Example Sprint Goal:

> "Eligible learners can register for an open workshop and receive trustworthy status."

Reminder emails or monthly calendars may be optional relative to this Sprint Goal **once confirmed free of binding obligations**. If registration turns out to rely on a cancellation or reporting rule, clarify before cutting.

### 12.3. When the Sprint Goal Becomes Obsolete

**Canceling a Sprint** happens only if **the Sprint Goal becomes obsolete**; **only the Product Owner holds authority to cancel a Sprint**. An approaching deadline or one unfinished PBI **does not automatically warrant Sprint cancellation**. When the Sprint Goal stays achievable by adjusting scope without dropping quality, favor adapting the plan.

### 12.4. Definition of Done Is Not a Difficulty Slider

If a PBI misses Definition of Done, it **cannot be counted as an Increment Done**. At Sprint end, unfinished work returns to the Product Backlog for reconsideration; never extend the Sprint or assume it rolls into the next Sprint automatically.

External release deadlines **do not void DoD**; temporary workarounds must still meet quality standards and obligations matching agreed scope.

## 13. Kanban: Manage Flow Capacity Instead of Counting "Busy" People

A team can have every Developer coding while every PBI queues behind one data reviewer or test environment. **Starting more work never raises completion capacity.**

### 13.1. Example Board

| Ready | Developing | Waiting for review | Testing / integration | Done |
| --- | --- | --- | --- | --- |
| Advanced filters | Last-seat registration | View own registration | Workshop list | Workshop details |

With little time left, the board must expose **what is waiting**, not just open cards.

### 13.2. Four Useful Metrics

| Metric | What It Reveals | How to Prevent Misuse |
| --- | --- | --- |
| **WIP** | Are too many items open simultaneously? | Never turn per-person WIP into productivity scorecards |
| **Throughput** | How many items truly finish per Done policy? | Never count "dev complete" tasks as Increments |
| **Work item age** | Which open items are aging before Done? | Ask about blockers and support, never blame authors |
| **Cycle time** | How long completed items take in defined flow? | Inspect distributions/work types; never treat an average as a guarantee |

### 13.3. An Illustrative WIP Limit

Suppose the team trials a limit of **3 PBIs in Developing** and **2 PBIs in Review**. When Review hits capacity, Developers help clarify tests, prep environments, or clear blockers instead of pulling another Could item.

These numbers are **illustrative only**, not universal WIP standards. Review limits against real data and work nature.

## 14. Forecasting: Give Feasible Ranges, Not Fake Date Promises

With a fixed date, forecasting asks:

> "Given current capacity, data, and conditions, how much of **Must scope** can finish, and with what uncertainties?"

Never start by adding optimistic estimates and demanding people hit the sum.

### 14.1. Useful Forecasting Inputs

- Throughput/cycle time of **comparable PBIs under the same Done policy**.
- Real net capacity: PTO, on-call, incidents, support load, dependencies.
- Size, novelty, and risk of remaining PBIs.
- Time required for reviews, integration testing, security, and ops readiness.
- Readiness of partners and test environments.
- History of requirement churn and rework rates.

### 14.2. Data-Based Capacity Example

Suppose over six recent weeks, a team finished relatively comparable PBIs:

| Week | PBIs Done |
| --- | ---: |
| 1 | 4 |
| 2 | 5 |
| 3 | 3 |
| 4 | 4 |
| 5 | 6 |
| 6 | 2 |

Mean:

\[
\bar{t}=\frac{4+5+3+4+6+2}{6}=4\ \text{PBIs/week}.
\]

With three weeks left, rough arithmetic of **12 PBIs** frames discussion. Yet **never conclude 12 PBIs are guaranteed**: remaining items may be larger or more coupled, and week six dropping to two items may signal active risk.

### 14.3. Separate Must and Could in Forecasts

Suppose remaining work includes:

- 6 Must PBIs, 2 carrying high data risk.
- 4 Should PBIs.
- 8 Could PBIs.

Comparing **6 + 4 + 8 = 18 PBIs** against a rough average of 12 immediately shows full scope won't fit at similar sizing. Even **6 Must** is not automatically safe if integration risks run deep. **Assess mandatory items closely, test high risks early, and update forecasts.**

### 14.4. Update Forecasts When New Facts Emerge

If integration tests uncover a concurrency bug, the forecast must **shift transparently**. Never keep an internal date and report "on track" by loosening Done ahead of testing.

### 14.5. Never Convert Forecasts into Individual Quotas

Throughput is a property of the **workflow system**, not "each Developer must close four PBIs." Team capacity depends on collaboration, queues, reviews, testing, and risk—never divisible evenly per head.

## 15. Probabilistic and Distribution Forecasting: When Is It Useful?

A single average hides variance. With suitable data, teams can run **throughput-based simulations** to see distributions of likely outcomes.

### 15.1. Communicating Results Responsibly

Instead of:

> "Guaranteed 10 PBIs finished on date D."

Say:

> "Based on historical data for similar PBIs and current assumptions, completion scenarios span a range. Feasibility of Must scope requires reconfirmation after integration testing on date X; open dependencies could shift the forecast."

If quoting confidence percentages, explain **method, data, assumptions, and limits**. Never invent **"85% confident"** from intuition and present it as statistics.

### 15.2. When Complex Simulation Adds Little

- Historical sample is tiny or current conditions shifted sharply.
- Remaining PBIs differ radically from completed ones.
- Definition of Done shifted across periods.
- External dependencies dominate almost all lead time.
- Decision-makers need an answer on one obvious Must risk first.

In such cases, **dependency maps, early risk slices, and scenario forecasts beat pretty probability charts built on weak inputs**.

## 16. Surfacing and Handling Dependencies Before They Become the Critical Path

Hard deadlines are frequently derailed by work **outside the team's direct control**.

| Dependency | Risk | Early Action |
| --- | --- | --- |
| Partner API | Contract differs from expectations, tokens/test accounts arrive late | Verify contracts, set integration checkpoints, escalation path |
| Database / schema | Migration needs data validation or downtime | Test on representative data, confirm rollback and approvers |
| Security / access | Learner data review incomplete | Engage specialists early; lock criteria and review dates |
| Infra / CI | Unstable test environments | Fix reliability, prepare fixtures and runners |
| Business design | Unclear duplicate/cancellation rules | Clarify with examples before coding |
| Specialized reviewers | Single expert knows data mechanics | Pairing, early reviews, lower WIP, skilled backup |
| Support / operations | No one ready to handle launch issues | Runbooks, access, on-call roster, escalation path |

### 16.1. Do Not Wait Until "Our Side Is Finished"

If a dependency is needed before date D, **test or verify it early**, even before building the full feature—such as calling a partner endpoint with a minimal contract in staging before writing the whole module.

### 16.2. Mocks Do Not Replace Real Integration Proof

Mocks or stubs reduce dev blocking, yet only test **the team's own assumptions**. Before claiming required quality completion, run real integration checks and state limits explicitly if any remain pending.

### 16.3. Prepare Valid Fallback Plans

If the partner misses the API date:

- Which parts can run independently?
- Is there a safe, permitted, reconcilable temporary intake option?
- Should we limit user cohorts or keep the dependent feature off?
- Who approves commitment changes or customer communications?

**Never invent an uncontrolled manual workaround lacking data safeguards just to claim the deadline was met.**

## 17. Decision Loop When Deadline and Scope Collide

A practical flow keeps teams out of circular debates over "add people" vs. "skip QA."

~~~mermaid
flowchart TD
    A["Request to finish before date D"] --> B["Verify source and decision authority"]
    B --> C{"Are milestone and outcome truly mandatory?"}
    C -->|"Unclear"| D["Clarify commitment, pass criteria, risks"]
    D --> B
    C -->|"Yes"| E["Separate Must/Should/Could and minimum quality"]
    E --> F["Check capacity, dependencies, data, environments"]
    F --> G{"Viable path for Must scope?"}
    G -->|"Yes, with risks"| H["Pick slices, cut WIP, verify early"]
    H --> I["Track progress to Done and guardrails"]
    I --> J{"Did evidence shift?"}
    J -->|"Yes"| F
    J -->|"No"| K["Controlled release per criteria"]
    G -->|"No"| L["Propose options: cut scope, alt solution, phased launch, renegotiate"]
    L --> M["Escalate to authorized decider"]
    M --> N{"Option approved?"}
    N -->|"Yes"| H
    N -->|"No"| O["Report unmet risk; protect users and compliance"]
~~~

### 17.1. "Unfeasible" Is a Fact to Govern

If mandatory conditions **cannot finish safely within remaining time and budget**, state so early. You cannot solve an overconstrained problem by demanding **all scope, fixed deadline, and full quality** when capacity and dependencies forbid it.

### 17.2. Engineers Do Not Declare Negotiations Complete Alone

A proposal like "only open registration to 100 learners" may work technically yet **fail contractual or user obligations**. Authorized owners must review and approve it.

## 18. Decision Governance: Clear Accountability and Authority

Near hard dates, decisions touch **product value, commercial commitments, safety risks, operability, and cost**. Unclear authority triggers two extremes:

- **Rogue action:** Developers drop a contractual rule or enable an under-tested feature.
- **Endless waiting:** Minor choices stall in multi-tier approvals despite sitting inside team self-management.

### 18.1. Responsibility Map by Decision Type

| Decision | Typical Primary Owner / Function | Parties to Coordinate |
| --- | --- | --- |
| Product Backlog ordering, value maximization | **Product Owner** in Scrum | Developers, stakeholders, domain experts |
| Technical plan, Increment creation, capacity forecast | **Developers** in Scrum | Product Owner and needed specialists |
| Clarifying Sprint Goal and in-Sprint scope adjustments | **Scrum Team**, scope negotiated between Developers and PO | Stakeholders when impact is major |
| Verifying and amending contracts/commitments | Commitment owner / org delegate | Product Owner, legal/commercial, customer |
| Accepting security or compliance risk | Policy-designated authority | Security, risk governance, engineering, product |
| Release go/no-go decision | Delegated role or board per org/risk | Product, engineering, security, operations |
| Emergency incident response | Incident commander/lead per process | Operations, engineering, security, support |
| Improving Scrum effectiveness | Scrum Team; Scrum Master owns team effectiveness | Groups causing or clearing impediments |

**This table is a reference pattern, not a rigid Scrum RACI.** Organizations may combine roles, yet authority over external obligations and safety must stay explicit.

### 18.2. Product Owner Is Not Authorized to Override All Controls

The Product Owner owns value ordering and Product Backlog management. That never confers power to **waive security rules, rewrite contracts, or push production releases outside policy**.

Conversely, safety approvals must not strip the Product Owner into a passive order-taker unable to make value trade-offs.

### 18.3. Bring Options to Decision-Makers, Not Just Problems

Instead of sending:

> "We can't make it. Please advise."

Send:

> "The date-D registration launch stays as committed. A+B+C forms the minimum path to the outcome; D and E can defer if the commitment owner confirms. A last-seat concurrency bug surfaced in testing and must be fixed before release. We recommend Option 1, needing a decision by date X; without an approved option, we cannot certify full launch readiness."

**Data, options, trade-offs, and decision deadlines** actively reduce risk rather than passing the buck.

## 19. Dialogue Pattern for Negotiating Scope with Stakeholders

Productive negotiation opens not with "what do we cut?" but by **anchoring the outcome, constraints, and concrete options**.

### 19.1. Conversation Script

> **Stakeholder:** "Dec 15 must have monthly calendar, emails, cancellations, and registration."
>
> **Product Owner:** "I want to verify our success bar for that day. Is the external commitment that learners can register accurately, or did the contract enumerate every feature listed?"
>
> **Commitment manager:** "The contract requires the registration portal, confirmation status, and support workflow; monthly calendar isn't mandated."
>
> **Developers:** "Seat reservation and permissions are in integration testing now. Given current capacity, the monthly calendar competes with finishing the core flow. We can ship a verified simple list view and defer the calendar."
>
> **Stakeholder:** "But confirmation emails reassure learners."
>
> **Product Owner:** "True—that's high value. We can provide clear in-app confirmation and status lookup for launch while confirming with the commitment owner whether email is mandatory. If mandatory, we'll adjust elsewhere rather than cutting data tests."
>
> **Commitment manager:** "I'll confirm in writing before date X."

This conversation relies on **facts, evidence, confirmation rights, and deadlines**—not "Developers pushing back" or "stakeholders forcing extra hours."

### 19.2. Phrases to Avoid vs. Decision-Oriented Alternatives

| Friction-Prone Statement | Decision-Enabling Statement |
| --- | --- |
| "We're Agile so we don't commit." | "We honor confirmed commitments and update forecasts from evidence alongside scope options." |
| "Everything is equally critical." | "Let's identify what causes the milestone to fail if missing vs. what can follow." |
| "Adding people will make it faster." | "Where is the bottleneck—can newcomers help in time left, or will onboarding slow us?" |
| "QA is slowing delivery." | "What risks did testing uncover? How do we pull verification earlier?" |
| "If late, just release and fix later." | "Which residual risks are allowed, who accepts them, and what blocks release?" |
| "This deadline is unreasonable." | "What is the date's source, success criteria, and negotiable space?" |

### 19.3. Never Confuse Negotiation with Obscuring Facts

Deferring email is only valid when **affected users, substitute status mechanisms, and authorized sign-off are recorded**. Never shrink scope silently while letting stakeholders believe the full suite is shipping.

## 20. Option Comparison Table: Evidence-Based Trade-Offs

For tough calls, present two or three options showing **impact on value, quality, cost, and risk**.

| Illustrative Option | Content at Date D | Benefits | Risks / Limits | Conditions to Choose |
| --- | --- | --- | --- | --- |
| **A. Core slice** | View workshops, reserve seat accurately, view status, basic support | Protects outcome and quality focus | Lacks email / rich calendar | Commitments permit; tests and ops pass |
| **B. Core + email** | A plus verified email alerts | More complete UX | Vendor dependency, timeout/duplicate risk | Enough time to integrate and test faults |
| **C. Phased opening** | Early eligible cohort gets core flow; expand as guardrails hold | Caps blast radius of unforeseen issues | May not satisfy "open to all" milestone | Approved by authority and compliant |
| **D. Renegotiate date / scope** | Formally revise commitment | Prevents unsafe delivery | Commercial, reputational, partner impact | Authorized owners negotiate and approve |
| **E. Hold release until safe** | Pause/delay unsafe launch | Protects users and data | Misses target date; manage fallout | No release option meets minimum safety |

**Option A is not universally right.** If mandatory terms require email, A falls short; if the system still risks overbooking capacity, A, B, and C are all unsafe.

### 20.1. Every Option Needs Decision Gates

Example:

- Date X: Contract owner confirms whether email is mandatory.
- Date Y: Run integration tests and verify data.
- Date Z: Decide to expand or trigger fallback.

Schedule dates X, Y, and Z against **project reality**, not assuming "one day before release" works.

## 21. Phased Releases: Lower Risk Without Changing Obligations

**Deploy** places code/config into an environment; **release** enables users to use a capability; **exposure** occurs when users actually interact with it. These three can be decoupled.

### 21.1. Options to Consider

- **Internal pilot:** Staff or authorized testers run the journey in a suitable environment.
- **Limited release:** Open to a small group with clear safety criteria and consent.
- **Canary rollout:** Watch product/operational signals while ramping traffic.
- **Feature flag:** Keep new behavior dark or scoped per control rules.
- **Core first:** Ship Must capabilities meeting DoD; Could items follow later.
- **Controlled manual fallback:** Only when authorized, staffed, auditable, and data-reconcilable.

### 21.2. Feature Flags Do Not Waive Testing

If an authorization check is untested, never say **"enable for 5% of users to test."** Narrow release limits blast radius of **unforeseen risks**, never legitimizes exposing users to known hazards.

### 21.3. Rollback Does Not Undo Data Mutations

If the app already confirmed two bookings for one seat, reverting code **will not erase conflicting records**. Plans need:

- How to identify affected users and transactions.
- Remediation, reconciliation, and cleanup procedures under authority.
- Support coordination and required notifications.
- Post-recovery verification against authoritative data.
- Lessons fed back into tests, pipelines, and runbooks.

### 21.4. Do Not Use Phased Release to "Game Deadlines"

If contracts guarantee registration for all eligible learners on date D, opening to 5% **may breach commitments**. Verify legal/commercial acceptability of phased plans with commitment owners beforehand.

## 22. Quality Gates and "Go/No-Go" Before a Hard Milestone

A **quality gate** checks verification rules before merging, packaging, or enabling a feature. **Go/no-go** is an authorized release decision weighing full evidence and risk.

### 22.1. Example Quality Gate for Workshop Registration

| Condition | Evidence | If Unmet |
| --- | --- | --- |
| Build and mandatory checks pass | Pipeline on exact commit/artifact | Fix, investigate, or run justified exception process |
| Zero overbooking | Transaction/concurrency tests on real mechanism | Do not enable flow with corruption risk |
| Zero unauthorized data access | Authorization tests and peer review | Never release unverified access logic |
| Clear, accurate status flow | Acceptance tests / journey checks | Narrow scope or finish verification |
| Support ready for severe errors | Runbook, telemetry, Support channel | Complete before opening needed scope |
| Partner dependencies verified | Contract and integration tests | Trigger approved fallback or hold release |
| Recovery plan understood | Procedures/drills suited to risk | Investigate bounds prior to release |
| Commitments verified | Confirmed scope/time/audience | Do not declare milestone met |

### 22.2. Technical Gates Do Not Replace Governance Decisions

A green pipeline confirms configured checks passed. It cannot verify **contractual scope, target audience, notice duties, or business impact**.

Conversely, a manager saying "Go" **never erases unverified risk**; if mandatory safety conditions fail, state explicitly what is missing and what valid options remain.

### 22.3. Know When to Stop

**No-go** is a responsible decision when no safe delivery option exists. It does not invalidate team effort; log **risks, impacts, notified parties, and action plans**, updating commitments via proper authority.

## 23. Integrating Backlog, Release Plan, and Risk Board

The Product Backlog answers **"what else does the product need?"**, the Sprint Backlog answers **"what do Developers plan to hit the Sprint Goal?"**, and release/risk tracking answers **"what conditions must hold to deliver safely at an external milestone?"**

### 23.1. Pre-Deadline Decision Tracker

| Item / Condition | Milestone Tier | Status | Risk | Next Step | Decision Owner |
| --- | --- | --- | --- | --- | --- |
| Reserve last seat | Must | Fixing concurrency bug | Corrupt data | Fix, retest, assess risk | Developers + release authority |
| View own registration | Must unless alt status exists | Awaiting auth review | Data leak | Review + two-account test | Developers / security specialist |
| Email integration | Should or Must per contract | Partner dependency | Slow or mis-sent | Verify duty and contract | PO / commitment owner |
| Monthly calendar | Could | Not started | Starves core capacity | Defer by agreement | PO |
| Support error intake | Must at baseline level | Missing runbook | Users unsupported | Draft runbook and rehearse | Operations / Support |
| Confirm contract scope | Must | Awaiting reply | Wrong scope | Escalate to owner, set deadline | Commitment owner |

### 23.2. Use Honest, Explicit Statuses

**"Coding," "awaiting test," "in review," "blocked," and "Done"** need clear rules. Never relabel statuses to flatter charts; PBIs marked "dev done" waiting in test remain **unshipped WIP**.

### 23.3. Major Risks Need Action Owners

A cell saying "risk: high" is useless alone. Specify:

- Triggers or conditions causing the risk.
- Impact on outcomes, users, and milestone.
- Mitigation before date D.
- Collaborators and decision authority.
- Verification evidence and review date.

## 24. Avoiding Overtime Pressure and Multitasking Traps

When dates stay fixed, pressure easily turns into **"boost output 30%."** Yet:

- Focus and daily hours have limits.
- Integration, review, and testing form real bottlenecks.
- Late staffing incurs onboarding and coordination drag.
- Sustained overtime raises defects and impairs incident response.
- Context switching across many PBIs destroys deep focus.

### 24.1. Sensible Ways to Increase Completion Odds

1. **Stop pulling Could items** while Must items sit blocked.
2. **Targeted swarming:** Skilled members clear top blockers together.
3. **Review early:** Avoid dumping huge PRs right before the date.
4. **Keep CI trustworthy:** Catch integration bugs while changes stay small.
5. **Prep tests and environments during refinement.**
6. **Slice usable increments** and verify DoD piece by piece.
7. **Resolve open decisions promptly** so teams don't stall waiting on PO or partners.
8. **Update forecasts** rather than defending obsolete targets.

### 24.2. When Does Adding Staff Help?

Only when work is **independent, newcomers already hold needed skills, environments/onboarding are ready, and raw headcount is truly the bottleneck**. Never assume linear scaling ("two more people doubles speed").

## 25. Connecting Deadlines to Change Governance and Communication

Often the biggest risk isn't missing solutions—it's **stakeholders operating under mismatched scope expectations**.

### 25.1. What to Communicate When Scope Changes

- **Unchanged:** Verified date, outcome, or obligation.
- **Changed:** Items deferred, redesigned, or phased.
- **Why:** Value, risk, dependency, capacity, and fresh data.
- **Impact:** Users/partners, support, operations, reporting.
- **Evidence:** Tests, forecasts, Done status, contract checks.
- **Decision makers:** Who approved within authority?
- **Review point:** When new data arrives and what might shift the call?

### 25.2. Scope Notice Template

~~~text
SUBJECT: Scope adjustment for workshop launch at milestone D
ORIGINAL MILESTONE / COMMITMENT SOURCE:
UNCHANGED OUTCOMES AND CONDITIONS:

SCOPE RETAINED AT MILESTONE:
- Accurate registration without overbooking
- Authorized registration status lookup
- Appropriate support/ops path

SCOPE PROPOSED TO DEFER / ADJUST:
- Advanced monthly calendar -> post-milestone
- Advanced filters -> post-milestone
- Email -> awaiting confirmation whether Must obligation

EVIDENCE:
- Capacity / flow:
- DoD, integration/security test status:
- Dependencies and risks:

OPTIONS NEEDING DECISION:
- A: Full safe core scope
- B: Phased rollout if approved
- C: Renegotiate commitment if A/B unfeasible

DECISION AUTHORITY / DECISION DEADLINE:
USER AND COMMUNICATIONS IMPACT:
NEXT UPDATE:
~~~

**Sending a notice does not amend a contract.** Complete formal change procedures with authorized roles before treating revised scope as approved.

### 25.3. Never Wait for "Good News" to Update

An early warning forecast preserves options: trim scope, pivot, unblock dependencies, or renegotiate. Smoothing forecasts until date D **steals stakeholders' reaction window**.

## 26. End-to-End Scenario: Workshop Platform with Dec 15 Date

**Educational premise:** A partner announced **Dec 15** registration launch, and confirmed obligations require eligible learners to **register accurately, see trustworthy status, and access support if issues occur**. Extras like an advanced monthly calendar **are not confirmed obligations**.

The team has three weeks, one Product Owner, Developers with varied skills, and security/ops support, plus an external email vendor.

### 26.1. Initial Scope

| PBI ID | Capability | Initial View | Open Questions |
| --- | --- | --- | --- |
| W1 | View eligible workshops | Must | How does seat-count data refresh? |
| W2 | Reserve seat accurately | Must | Concurrency and transaction rollback |
| W3 | View own status | Must | Access permissions and consistency |
| W4 | Cancel registration | Needs check | Mandatory at launch or later? |
| W5 | Confirmation email | Should | Does partner mandate email? |
| W6 | Monthly calendar | Could | Needed for launch outcome? |
| W7 | Advanced filters | Could | More valuable than core flow? |
| W8 | Reporting dashboard | Split Must/Should | Which reports must exist at launch? |
| W9 | Minimal runbook/monitoring | Risk-driven Must | Is error responder assigned? |

### 26.2. Commitment Verification Results

The team obtains three evidenced answers:

1. **Dec 15 launch date** stays fixed under current mechanisms.
2. Core needs at that date are **accurate registration, trustworthy status, and support**.
3. **Reminder emails, monthly calendar, and advanced filters** are unconfirmed as Dec 15 mandates.

Meanwhile, cancellation and reporting rules are being **clarified by authorities**, so they are not assumed Could.

### 26.3. Day-One Technical Evidence

- W1 is nearly Done.
- W2 has an API, yet last-seat concurrency tests fail.
- W3 awaits access-control review.
- Email service lacks real contract tests.
- Staging is slow and one CI job is flaky.
- The bottleneck is transaction reviewers and test infra—not a shortage of coding tasks.

**Immediate priorities:** Stop starting W6/W7, clarify W4/W8, prioritize fixing/testing W2/W3, stabilize verification infra, and prep Support.

### 26.4. Week-by-Week Options Plan

| Week | Focus | Evidence Desired |
| --- | --- | --- |
| **Week 1** | Confirm Must scope; concurrency spike; clarify W4/W8; stabilize tests/CI | Major risks surfaced early; clear decisions and dependencies |
| **Week 2** | Complete W1–W3 slices, verify permissions/transactions; minimal runbook; review with Support | Core Increment meets DoD or gaps are exact |
| **Week 3** | Release checks, user/partner trials, conditional go/no-go; add Should only if safe | Authorized release decision; comms and recovery ready |

This table is an **illustrative roadmap**; inspect and adapt as facts evolve. Never push all integration to the last day of week 3.

### 26.5. Why Avoid "70% of Features Complete"?

If seven of nine PBIs finish while W2 still allows overbooking, **mandatory outcomes still fail**. Conversely, if W1/W2/W3/W9 meet DoD and W4/W8 duties are handled properly, launch can deliver value even without Could bells and whistles.

**Counting Done features** aids tracking yet never substitutes for safety and value gates.

### 26.6. Options Before Decision Day

**Scenario A — Must passes:** Hit Dec 15 with approved core scope; release and monitor guardrails.

**Scenario B — Extras lag:** Defer W5/W6/W7 and extras by agreement; never weaken DoD to force everything in.

**Scenario C — W2 tests still fail:** Never launch a data-corruption path. Present narrow/alt options to authorities; if no safe option fits commitments, report **unable to meet full milestone** and trigger commitment adjustment and user care.

**Scenario D — Partner demands full-audience access:** Never pretend a 5% pilot fulfills an all-users contract. Verify mandatory service scope and execute approved plans.

## 27. Quantitative Example of Scope Trade-Offs

Suppose **15 working days** remain, with net team capacity adjusted for PTO, support, and operations. Checking dependencies, the team estimates **illustrative effort ranges**:

| Item | Illustrative Team-Day Range | Notes |
| --- | ---: | --- |
| Verify and fix reservation flow | 5–9 | Data risk, concurrency tests |
| Status lookup + authorization | 3–5 | Access review and tests |
| Release prep / runbook / support | 2–4 | Not "non-project overhead" |
| Confirmation email | 3–6 | Partner dependency |
| Monthly calendar / advanced filters | 5–9 | Outside minimum outcome |

Ranges are **fictionalized data**, not real project estimates. They do not sum linearly like single-person hours and involve parallel paths and sequential dependencies.

### 27.1. Total Effort Days Differ from Calendar Completion

The rough sum for the first three core items is:

\[
(5+3+2)\text{ to }(9+5+4)=10\text{ to }18
\]

team-days, **which never guarantees 10–18 calendar days**. Parallelism, dependency order, test queues, and specialist bottlenecks make calendar time diverge from arithmetic sums.

Forcing email and calendar adds **8–15 team-days**, amplifying uncertainty and capacity contention.

### 27.2. Deciding on Ranges and Risk

A prudent choice is **prioritizing the three core parts and verifying dependencies early**, rather than filling remaining days with Should/Could extras. If W2 proves harder, the team retains margin instead of getting trapped in half-finished WIP.

### 27.3. Never Assume Overtime Yields Linear Capacity

A Developer working 12-hour days in the final week grows fatigued and error-prone; security reviewers or test environments stay bottlenecked. Extra hours **do not remove dependencies or uncertainty**.

## 28. Tracking Risk via Verification Milestones, Not Just End Dates

A plan saying only "finish W2 on Dec 10" warns too late. Track **leading signals** of readiness.

### 28.1. Example Early Information Gates

| Gate | Verification Question | Decision If Unmet |
| --- | --- | --- |
| Before deep coding | Agreed on concurrency, status, and access rules? | Clarify or narrow scope; don't guess |
| After first test slice | Can tests reproduce the last-seat race? | Adjust design / bring in specialist |
| Before wide integration | Is partner contract verified? | Try alternative path or defer dependent item |
| Before release candidate | Does Must scope meet DoD on target artifact? | Do not report complete |
| Before user enablement | Evidence for safety, access, Support, recovery? | Go/no-go per authority |
| Post-release | Are guardrails and outcomes as expected? | Halt expansion / fix / adapt backlog |

### 28.2. Update Cadence Should Match Risk

Daily syncs make sense near high-risk dates, yet **never turn Daily Scrum into a management hour-reporting call**. Developers inspect Sprint Goal progress and adapt plans; stakeholders receive separate decision/risk updates at the right level.

## 29. Lessons When a Plan Is No Longer Feasible

Sometimes reasonable effort still yields no option that is **on time, compliant, and safe**. Acknowledge the **trade-off triangle**:

- **Hold date + hold quality:** Adjust scope or implementation within permitted limits.
- **Hold scope + hold quality:** Add valid resources/conditions or adjust date if authorized and feasible.
- **Hold date + hold scope at all costs:** When capacity/dependencies forbid it, that is a **wish**, not a plan; cutting quality is never the default lever.

### 29.1. When Obligations Truly Cannot Shift

If deadline, scope duties, and quality bars are genuinely immovable yet capacity falls short, **escalate early with evidence**, explore valid workarounds, and manage contractual/operational consequences under authority.

**No Agile framework turns an impossible math problem into a feasible one by renaming tasks.**

### 29.2. "Do Not Release" Also Needs a Plan

If registration cannot open safely:

- Who decides no-go and under which process?
- Who notifies partners and users?
- Are authorized support channels or temporary alternatives available?
- How are existing transactions and data protected?
- When are go conditions re-verified?
- What planning causes require improvement?

Holding a release is a **governed choice requiring preparation**, not abandoning the system.

## 30. Common Mistakes

| Mistake | Why Dangerous | Correction |
| --- | --- | --- |
| "Agile doesn't keep deadlines" | Breaks obligations and partner trust | Verify constraints, govern early |
| "Fixed deadline means fixed full scope" | Eliminates valid options | Separate mandatory outcomes from solutions |
| "Stakeholder said Must so it's Must" | Destroys prioritization | Require rationale, source, and authority |
| "No document found, so ignore it" | Real obligations may still exist | Verify with commitment owners |
| "Minimum scope means skipping tests" | Ships bugs to users | Cut capabilities, never cut quality |
| "Split everything into small tasks" | Many tasks Done, zero Increments | Valuable vertical slices and DoD |
| "Percent of Done PBIs equals obligation readiness" | One key Must may still fail | Track success conditions and risks |
| "Late hiring guarantees speedup" | Onboarding, coordination, bottlenecks | Assess work type, skills, dependencies |
| "Overtime is free capacity" | Raises bugs, breaks sustainable pace | Adjust scope/WIP and collaboration |
| "Green pipeline means safe to release" | Checks miss contracts and business value | Combine tech gates and governance |
| "Rollback erases all effects" | Written data and sent alerts persist | Reconcile, mitigate, recover properly |
| "5% pilot fulfills full commitment" | May breach service-scope obligations | Get authorized approval first |
| "QA slows us down; test post-release" | Severe defects hit users | Risk-based testing in every slice |
| "Mock passes mean partner integration works" | Unverified real contract and environment | Appropriate contract/integration tests |
| "Tidy burndown proves Sprint Goal met" | Points never prove Done Increments | Inspect Sprint Goal and DoD |
| "Keep old forecast despite new blockers" | Misses window to adapt | Update forecasts with evidence |
| "PO prioritization overrides all controls" | Breaches safety/contract authority | Separate Product Backlog from other authorities |
| "Every small choice needs senior approval" | Slows adaptation inside self-management | Clarify decision rights |
| "Cancel Sprint if one PBI slips" | Misuses Scrum, loses adaptation | Only PO cancels if Sprint Goal obsolete |
| "Count nearly-done PBIs as Increments" | Destroys transparency, ships defects | Exclude work failing DoD |
| "Treat No-go as personal failure" | Encourages hiding risks | Govern and fix systemic causes |
| "Change scope without telling stakeholders" | Stakeholders hold stale expectations | Document decisions, impact, and notify |
| "Treat effort estimates as calendar days" | Misreads dependencies and capacity | Distinguish effort, elapsed time, uncertainty |
| "Fix every minor bug before deadline" | Misaligns priorities without risk lens | Triage by DoD, severity, and obligations |
| "Defer critical bugs as out-of-Sprint work" | Harms live users | Trigger incident response immediately |

## 31. Planning Checklist Under Hard Deadlines

This is a **practice template**, not a mandatory governance form of any Agile framework.

~~~text
VERIFY CONSTRAINTS
[ ] Deadline has a confirmed source and owner?
[ ] Milestone specifies exact date, timezone, and effective terms?
[ ] Date, outcome, quality, and scope are distinguished?
[ ] Legal/contractual duties checked with qualified specialists?
[ ] Authorized owner identified to adjust commitments or approve options?

SELECT SCOPE
[ ] Minimum outcome described as observable user behavior?
[ ] Every Must backed by rationale and evidence?
[ ] Should/Could/Won't-now agreed and documented?
[ ] Hidden dependencies between Must and Should checked?
[ ] First slice is usable and meets Done?

FORECAST AND FLOW
[ ] Net capacity, on-call, PTO, and dependencies accounted for?
[ ] Historical data matches item nature and Done boundaries?
[ ] Estimate ranges and uncertainties stated clearly?
[ ] WIP, work item age, and blockers visible?
[ ] Early verification gates set for major risks?
[ ] Contingency ready if forecasts no longer hold?

QUALITY / RELEASE
[ ] DoD and quality gates never lowered just to make the date?
[ ] Business, concurrency, and authorization tests match risk?
[ ] Critical dependencies and environments verified?
[ ] Release plan, monitoring, Support, and recovery ready?
[ ] Go/no-go criteria and decision-maker clear?
[ ] Phased options confirmed compliant with commitments?

GOVERNANCE / COMMUNICATION
[ ] Backlog owner, contract owner, and release authority distinct and clear?
[ ] Options state benefits, risks, impacts, and prerequisites?
[ ] Proposed scope changes approved by proper authority?
[ ] Stakeholders and users updated honestly?
[ ] Early review checkpoints set instead of waiting until final day?

IMPROVEMENT
[ ] Release / No-go outcomes verified with evidence?
[ ] Lessons fed back into backlog, tests, runbooks, and retrospectives?
[ ] Metrics never punish people for surfacing risk early?
~~~

Do not turn checkboxes into daily signature rituals. The goal is **never overlooking critical decision conditions** when deadline pressure tempts trading real quality for output counts.

## 32. Exercise 1 — Classify Constraints Before Negotiating

**Context:** A training platform plans to launch registration on Dec 15. In a meeting, participants state:

1. "Our partner published the date; it cannot change."
2. "We must have a monthly calendar because users like calendars."
3. "Learner registration data must never leak."
4. "Confirmation emails are needed because we usually send emails."
5. "The vendor shuts down the legacy API at month end."
6. "This phase cannot exceed the approved budget."
7. "If concurrency tests aren't ready, open to 100 people first."
8. "Reports must match the committed format."

### Questions

1. For each statement, what is an **evidenced constraint**, a **wish**, and an **item needing verification**?
2. Which constraints require contract/legal specialist confirmation?
3. Why isn't "open to 100 people" safe when overbooking risk is already known?
4. What source, date, scope, or decision right should be logged for each?
5. Propose one Should/Could item deferrable without breaking the outcome.
6. Write one question clarifying whether email is a value need or a binding obligation.

### Solution Guidance

Do not accept every "must" as proven fact. **Data protection** is a core quality/risk boundary; **API retirement** is an external constraint needing official notice verification; **monthly calendar** is usually a solution wish needing value validation; **report format** may be Must if contractually confirmed.

Limited rollout never replaces fixing a known hazardous bug. Secure safe behavior and authorized sign-off before user exposure.

## 33. Exercise 2 — Pick a Minimum Safe Scope

**Prompt:** Three weeks remain. Slice A (view workshops) is Done; B (reserve seat) fails concurrency tests; C (view status) awaits access review; D (email) lacks integration tests; E (filters) is coded but not Done; F (runbook) is untested.

Stakeholders demand demoing A–F on the final day. Verified obligations only require **valid registration, accurate status, support channel, and data protection**.

### Tasks

1. Classify A–F as Must/Should/Could for the first milestone with conditions.
2. What must **finish before pulling any new PBIs**?
3. Why doesn't E ("code complete") count as an Increment without DoD?
4. What verification do B and C require?
5. Why does F matter under a hard deadline?
6. Should the team finish D before B because D is easier?
7. If B misses Done at Sprint end, how does Scrum handle it?
8. Write a brief scope update for stakeholders.

### Solution Guidance

**A** is Done. **B/C** are core yet unverified; prioritize fixing and testing their specific risks. **F** underpins operational support at launch; polish depends on risk and policy. **D/E** can defer absent other duties. "Code complete" is not Done; renaming never turns unverified work into an Increment.

In Scrum, unfinished work returns to the Product Backlog for review; never extend Sprints to finish everything. Adapt the Sprint Goal and plan within Scrum rules.

## 34. Exercise 3 — Deciding When Must Scope Cannot All Ship

**Context:** Four days before launch, integration tests show two learners can both claim the last seat. A data specialist offers a tested fix needing more time. The partner insists on keeping the date. A manager proposes:

> "Disable that CI test, open to 10% of users first. If issues occur, roll back. Mark the PBI Done for the status report."

### Questions

1. Which parts of the proposal are **invalid quality shortcuts**?
2. Why doesn't capping at 10% make a concurrency bug safe?
3. Why might code rollback fail to restore clean data state?
4. Which options can be proposed to the commitment owner, and what must be checked?
5. Who holds authority over contract changes, test verification, and release?
6. If no viable path exists, what must a no-go notice contain?
7. When the Sprint Goal stays valuable, does one unfinished PBI justify canceling the Sprint?
8. Write a brief, blameless risk and next-action note.

### Solution Guidance

Never disable tests to hide defects, fake Done status, or push known data-corruption flaws to production behind small cohorts. **Prioritize fixing/testing**, evaluate safe workarounds, and **escalate scope/date choices to authorized owners**. If no option satisfies quality and duties, declare unable to certify go. **A Sprint is canceled only when the Sprint Goal becomes obsolete, and only by the Product Owner**—not because one PBI is four days behind.

## 35. Exercise 4 — Forecasting Without Forcing Productivity

**Prompt:** Six-week throughput is **4, 5, 3, 4, 6, 2 PBIs/week**. Three weeks left, 6 Must PBIs and 12 Should/Could PBIs remain. Two Must PBIs have integration risk; the main reviewer leaves on PTO soon.

### Questions

1. Calculate historical average throughput.
2. What hidden assumptions lie behind "12 PBIs in three weeks"?
3. Why could even 6 Must PBIs miss despite 6 < 12?
4. When should dependencies and review capacity be checked?
5. Propose a WIP limit or swarming action.
6. Choose three guardrails to keep while cutting cycle time.
7. Why do scenario forecasts outperform a fixed promise?
8. How should newly discovered risk be reported to stakeholders?

### Solution Guidance

Mean throughput is **4 PBIs/week** in the sample, yet items vary in complexity, Done effort, and dependencies. One sole reviewer going on PTO can stall multiple Must items regardless of total count.

Better to **inspect Must items closely, test integrations early, lower WIP, assign backup reviewers, and update forecasts from evidence**, upholding data, authorization, and stability guardrails. Never turn "4 PBIs/week" into per-Developer quotas.

## 36. Self-Check Questions

1. Why can an external deadline stay fixed while solution scope retains options?
2. Distinguish verified constraint, assumption, internal target, and stakeholder wish.
3. What belongs in a constraint record to prevent vague debates?
4. How does a "mandatory outcome" differ from an initial feature list?
5. When can a Should feature become a Must?
6. How does minimum viable scope differ from "cutting quality to hit the date"?
7. Which levers are legitimate when time is fixed?
8. Why do adding people or overtime fail to speed work linearly?
9. Does a code-complete PBI failing DoD count as an Increment?
10. How does the Sprint Goal differ from the Product Goal and Sprint Backlog items?
11. During a Sprint, with whom is scope negotiated and what limits remain inviolable?
12. What triggers Sprint cancellation in Scrum, and who holds authority?
13. How do the four Kanban flow metrics expose risk near a deadline?
14. What assumptions underlie average-throughput forecasting?
15. Why don't effort-days equal calendar elapsed days?
16. What do partner API mocks help prove, and what do they leave unproven?
17. Who holds authority over contractual changes or compliance risk acceptance?
18. Which risks do feature flags and canaries reduce, and which do they not?
19. Why does code rollback fail to undo all data consequences?
20. What evidence categories belong in a go/no-go check?
21. When a Must item proves unfeasible, what options must be presented?
22. Why does uncommunicated scope change destroy trust?
23. How can an early bad-news forecast help stakeholders decide sooner?
24. If no safe release path exists on launch day, what is the responsible action?

## 37. Remember: Protect Non-Negotiables, Negotiate What Can Move

**Handling hard deadlines and negotiable scope** never means choosing between **"keep the promise at any price"** and **"Agile ignores deadlines."** Responsible practice verifies **constraint sources, success bars, decision rights, capacity, and risks to protect**—then proposes verifiable scope or delivery alternatives.

Core principles:

1. **Validate dates and obligations:** Separate real dates, internal targets, and unverified assumptions.
2. **Hold outcomes, not frozen solutions:** One small, complete slice beats many broken features.
3. **Negotiate scope transparently:** Decide Must/Should/Could via rationale, authority, and real impact.
4. **Never use quality as a slush fund:** Protect data, authorization, DoD, and risk verification.
5. **Prioritize flow to completion:** Lower WIP, clear blockers, integrate and test early.
6. **Forecast with uncertainty:** Share data, assumptions, options, and gates; avoid false promises.
7. **Separate decision rights:** Product Owner, Developers, commitment owners, security, and ops hold distinct mandates.
8. **Use phased releases only when valid:** Pilots, canaries, and flags never replace tests or unilaterally alter contracts.
9. **Escalate unfeasibility early:** Present trade-offs to authorized owners; never hide risk behind charts or fake Done labels.
10. **Learn from outcomes:** Inspect outcomes and guardrails after release or no-go; improve scoping and feedback loops.

Before accepting one more item near a deadline, ask: **"What must be true on this date, who confirms it, what choices remain open, and what evidence proves the chosen slice is fit to ship?"** Answering that enables Agile teams to **honor commitments responsibly, deliver incremental value, and adapt to reality without trading away safety or user trust**.

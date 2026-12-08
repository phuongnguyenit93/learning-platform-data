# Short-Horizon Planning Based on Capacity, Dependencies, and Uncertainty

A team building an online learning platform wants to finish a new enrollment flow in two weeks. The Product Owner presents six valuable Product Backlog Items (PBIs); Developers estimate an average workload of roughly 40 person-days, while the team has five people and a Sprint of ten working days. A manager concludes: "Five people times ten days equals 50 person-days, so everything will finish."

Yet two Developers take partial leave, one handles production on-call support, the test environment is unstable, and the new payment API depends on a vendor who has not confirmed the contract. Near Sprint end, all six PBIs sit in progress, with zero slices meeting the Definition of Done (DoD). The team stayed **busy**, yet learners **still cannot use the feature**.

The mistake was not merely arithmetic. The plan conflated:

- **Nominal capacity:** headcount times calendar days.
- **Actual capacity:** time and expertise genuinely available for work in the period.
- **Dependencies:** prerequisites required from other teams, services, decisions, or vendors.
- **Uncertainty:** unknowns able to alter work, solutions, and priority order.
- **Completion standard:** finished code or tasks do not automatically create a usable Increment.

Good short-horizon Agile planning does not aim for 100% individual utilization. It helps teams **select valuable outcomes, limit starting work, surface prerequisites and risks early, build quality software, and adapt when new evidence arrives**.

This lesson belongs to the **Integrated Practice** chapter of the **AGILE_DEVELOPMENT** module. The module explores Agile values and principles in adaptive software development, incremental delivery, early feedback, and continuous improvement—combining user stories, backlogs, Scrum, Kanban, XP, and flow metrics to pick suitable collaboration methods. Rather than merely counting person-days, this lesson weaves **product goals, backlog refinement, capacity, dependencies, risks, Sprint Planning, Kanban flow, and technical quality** into one complete practice.

> **Core message:** A short-horizon plan is an **evidence-based hypothesis for reaching a goal**, not a promise that every estimate is exact. Protecting goals, quality, and learning matters more than filling capacity or "closing" many tickets.

## Learning Objectives

After this lesson, you can:

1. Distinguish **nominal capacity, available capacity, skill-constrained capacity, demand, throughput, and finishability**.
2. Build a realistic short-period capacity sheet accounting for leave, production support, cross-team duties, and non-PBI time without double counting.
3. Identify, model, and prioritize **internal, cross-team, external, decision, data, and environment dependencies**.
4. Distinguish **enumerable risks** from **unknown uncertainties**, using ranges, scenarios, and explicit assumptions instead of promising fixed dates.
5. From Product Goal and Product Backlog, break work into **valuable vertical slices**, define acceptance criteria/DoD, and select forecasted scope by capacity.
6. Run **Sprint Planning per Scrum Guide 2020**: why the Sprint is valuable, what can be Done, how it gets done—upholding Sprint Goal and Developer/PO accountabilities faithfully.
7. Apply **Kanban WIP, work item age, throughput, cycle time, and policies** so short-horizon plans do not turn into lists of started work.
8. Handle mid-period changes: incidents, delayed APIs, wrong assumptions, capacity drops, value shifts; know when to cut scope, slice, replan, or escalate.
9. Design verification signals around **Increment, quality, flow, and outcomes** instead of equating story points to hours or measuring busyness.
10. Draft and critique a two-week plan for a scenario with multiple PBIs, five Developers, and realistic dependencies.

## 1. What Questions Does Short-Horizon Planning Answer in Agile?

Planning does not vanish in Agile. The difference is teams **do not assume every future detail is known upfront** and create checkpoints to update choices from feedback.

### 1.1. Six Questions of a Useful Plan

| Question | Meaning | Example in Learning Platform |
|---|---|---|
| **Why?** | Value objective or critical risk | Eligible learners self-enroll and open lesson 1 |
| **What?** | Completable, verifiable slice/behavior | Free course enrollment, accurate permissions, open lesson 1 |
| **With what capacity?** | Real available time and skills | Developers have 33 available days, yet API skills cannot swap freely for UI |
| **Dependent on what?** | Prerequisites and permissions needed to finish | Entitlement contract, test environment, PO decisions |
| **What remains unknown?** | Uncertainties and scenarios that may shift | Duplicate callbacks or unclear payment policy |
| **How to verify and adapt?** | Definition of Done, observation, action | CI, integration tests, Sprint Review, work item age |

Without the first question, teams close many valueless tickets. Without the last, plans turn into vanity scorecards disconnected from real software.

### 1.2. Three Planning Horizons Not to Mix

**Product direction:** longer-term outcome the organization seeks; in Scrum, the Product Goal and continuously refined, ordered Product Backlog.

**Short-horizon plan:** one objective and the PBIs/slices likely finishable given current capacity, dependencies, and risks; in Scrum, the Sprint Goal and Sprint Backlog.

**Daily work plan:** Developers decide execution steps, testing, pairing, unblocking, and technical sequencing toward the goal; in Scrum, Daily Scrum inspects and adapts the Sprint Backlog.

When a quarterly plan prescribes every task and day down into Sprints, **agility exists in name only**. Conversely, having only long-term goals without picking concrete slices hurts coordination and progress tracking.

### 1.3. Goal and Scope Are Two Different Things

Example:

- **Goal:** "Learners can enroll in valid free courses and open lesson 1 safely."
- **Planned PBIs:** validate request, save enrollment, grant accurate entitlement, confirmation UI, permission checks, telemetry.
- **Technical tasks:** API updates, migrations, fixtures, contract tests, CI config.

When discovering an API change is needed for correctness, the team can **adjust tasks** without altering the goal. When capacity drops, the team can negotiate **detailed scope** under proper authority. Never silently lower DoD and call an unusable feature Done.

### 1.4. A Plan Is a Set of Testable Assumptions

A short-horizon forecast implicitly assumes:

- Planned people and skills are actually available.
- External prerequisites arrive on time or have fallbacks.
- PBIs are clear enough to slice sensibly.
- Environments/tests allow verifying DoD.
- Abnormal incidents do not exceed absorbable capacity.
- Product Goal and priorities have not fundamentally inverted.

**Write down high-impact assumptions**, without logging trivialities. When an assumption breaks, the team immediately knows why to inspect and adapt.

## 2. Distinguishing Capacity, Demand, Effort, Elapsed Time, and Throughput

These concepts routinely get muddled in planning, producing unverifiable promises.

### 2.1. Practical Glossary Table

| Concept | Interpretation | Illustrative Unit | Not Equivalent To |
|---|---|---|---|
| **Gross capacity** | Total calendar work time before known deductions | Person-days or hours | Days available for new PBIs |
| **Net / available capacity** | Time usable for scoped work after non-overlapping duties | Person-days or hours | Guarantee every PBI finishes |
| **Skill-constrained capacity** | Real capability by skill, permissions, dependencies | People/time slots per skill | Interchangeable pool of days |
| **Effort estimate** | Estimated work effort needed | Person-days, hours, ranges, or size | Elapsed lead time / cycle time |
| **Elapsed time** | Calendar time from start to finish, including waits | Calendar days | Sum of multiple people's work days |
| **Throughput** | Work items genuinely completed in a period per definition | PBIs/week | Story points or newly started work |
| **WIP** | Work items started but not yet Done | Items | Completed workload |
| **Work item age** | Time an unfinished item has spent in the workflow | Hours/days | Remaining estimated work |
| **Cycle time** | Time from Started to Finished for Done items | Hours/days | Pure hands-on coding time |

In Kanban, metrics need a **Definition of Workflow** and agreed Started/Finished points. Blocked items remain WIP inside the boundary; never remove them just to polish charts.

### 2.2. Do Not Equate Story Points with Person-Days

Story points, if used, are a relative estimation scale reflecting team perception of size/complexity/uncertainty by local convention. They **are not universal hours or person-days**.

Reasoning like this lacks foundation:

> "Last Sprint the team finished 30 points in 60 person-days, so 1 point = 2 person-days; this Sprint has 35 person-days so we will definitely finish 17.5 points."

Due to shifting work types, difficulty, dependencies, slicing, and estimation drift, that ratio **is no physical constant**. Velocity helps teams forecast on relatively stable history, yet never converts reliably into calendar hours, individual benchmarks, or output quotas.

In this lesson, we use **person-days solely to illustrate capacity and effort ranges**. Scrum does not require estimating in person-days. With good flow data, teams can forecast via throughput/cycle time without converting story points.

### 2.3. Five People Do Not Make One "50-Day Person"

If each person has 10 calendar days:

\[
C_{\text{gross}} = 5 \times 10 = 50\ \text{person-days}
\]

Yet:

- An API Developer may not immediately swap in for a tester verifying permissions.
- Five people cannot parallelize one sequential one-day database migration into 0.2 days.
- A PBI waiting three calendar days on a partner takes zero active effort yet stretches cycle time.
- Pair programming puts two people on one task; do not count them as two independent parallel tracks when the goal is shared quality and skill spread.

Total capacity is a **necessary constraint, never sufficient** to prove feasibility. Also inspect **sequencing, concurrency, specialized skills, and mandatory gates**.

### 2.4. "100% Utilization" Can Worsen Flow

If everyone pulls new work the instant they have spare minutes, WIP climbs; when PBIs block at integration, people open fresh PBIs instead of clearing impediments. High-variability systems build huge queues as utilization approaches maximum.

Optimize not for **everyone busy nonstop**, but for **finishing value through DoD with quality and sustainable learning**. Sensible slack for testing, uncertainty, and swarming near-Done items cuts overall delivery time.

### 2.5. Start and Finish Milestones Must Be Clear

Example:

~~~text
PBI-01:
  Requested        : Day 1
  Started          : Day 5
  Implementation   : Days 5–7
  Waiting for API  : Days 8–12
  Verification     : Day 13
  Finished (DoD)   : Day 14
~~~

Counting only three days of coding ignores waiting. Under illustrative milestone markers, real cycle time runs from **Started timestamp to Finished timestamp**, not merely summing hands-on days in a coarse diagram. Keep calendar/working-day rules identical when comparing before–after.

## 3. Calculating Available Capacity Without Turning People into Calendar Cells

This section shows an **illustrative capacity sheet**, not a rigid formula forced onto every organization. In practice, use real schedules, support duties, leave rights, and team history without collecting needless sensitive details.

### 3.1. Define Calculation Scope First

Suppose a Scrum Team has **five Developers** building Increments in a two-week Sprint of **10 working days**; Product Owner and Scrum Master contribute via their accountabilities, yet **do not add into Developer PBI-building capacity** unless doing matching execution work.

The team calculates capacity **for creating Increments and verifying selected PBIs**, subtracting:

1. Planned leave or unavailability.
2. Expected product/production support duties.
3. Required coordination, environment improvements, and work not budgeted inside PBI effort.

Items must be **non-overlapping**. If PBI effort already includes pairing and testing, do not subtract those hours from capacity a second time.

### 3.2. Two-Week Capacity Table

| Developer / Key Strength | Calendar Days | Leave | Planned Support / Incidents | Other Duties Outside PBIs | Available for PBI Scope |
|---|---:|---:|---:|---:|---:|
| **Lan — API, learning permissions** | 10 | 2 | 1 | 1 | **6** |
| **Minh — UI, accessibility** | 10 | 0 | 2 | 1 | **7** |
| **Phương — testing, integration** | 10 | 1 | 1 | 1 | **7** |
| **Quang — full-stack, data** | 10 | 0 | 1 | 2 | **7** |
| **Trang — CI, environments** | 10 | 1 | 1 | 2 | **6** |
| **Total** | **50** | **4** | **6** | **7** | **33** |

In this example:

\[
C_{\text{available}} = 50 - 4 - 6 - 7 = 33\ \text{person-days}
\]

These are hypothetical numbers for planning practice. Items like Scrum events, dependency syncs, or test design must be **accounted consistently**: if deducted under "other duties," exclude them from PBI effort; conversely, testing, refactoring, and pairing done inside PBIs **belong inside PBI effort estimates**.

### 3.3. Account for Skill-Specific Capacity

Five people totaling 33 person-days **does not mean** every task runs interchangeably:

- Sensitive entitlement conditions need Lan/Quang or specialist backing.
- Phương shares quality duty with all Developers, yet holds unique test-environment know-how.
- Trang helps CI, yet not every PBI should become a ticket waiting on Trang.
- Minh can build UI independently, yet needs aligned API contracts and permission tests.

If every PBI needs two days from Lan and Lan only has six days, **skill bottlenecks** must stand out. Teams can pair to spread skills, re-slice work, or cut dependencies—never add other people's days to specialized work they cannot yet execute alone.

### 3.4. Capacity Is Not a Fixed Start-of-Cycle Contract

During a Sprint, things happen:

- Unpredicted production incident.
- Unplanned sick/personal leave.
- Late partner API readiness.
- Tests uncover major risks.
- A Product Backlog Item needs re-clarification.

Then 33 **is no longer current reality**. Update forecasts rather than using initial capacity to blame people for missing "committed days."

### 3.5. Capacity and Buffers

Teams may hold part of available capacity unallocated to new PBIs to absorb:

- Test failures and rework.
- Unclear dependency coordination.
- Manageable urgent requests.
- Edge cases or quality discoveries.

The Scrum Guide requires no fixed buffer percentage. **Pick based on historical variability and current risks**; never treat buffers as a "secret slush fund" hiding overload or excusing skipped DoD.

Filling all 33 person-days to median estimates with zero room to adapt means **betting every single assumption breaks favorably**.

### 3.6. Product Owner and Scrum Master Have Distinct Capacity

In Scrum:

- **Product Owner** needs time to clarify value, order the Product Backlog, and collaborate with stakeholders/Developers.
- **Scrum Master** needs bandwidth to foster Scrum effectiveness, clear impediments, and drive improvement.
- **Developers** self-manage plans for creating Increments across needed specialties.

Never count the Product Owner as "0.5 backend Developer" just to pad capacity tables unless they **actually contribute matching engineering work** while keeping accountabilities intact. Likewise, if the PO is unavailable to clarify decisions mid-Sprint, **that is a critical dependency**, not merely missing person-days.

## 4. Estimating Work to Expose Uncertainty

Estimation does not prove the team knows the exact future. It is **a conversation about scope, risk, options, and capacity**.

### 4.1. Avoid Single-Point Estimates When Risk Is Clear

Example:

| PBI | Value Slice | Illustrative Effort Range | Major Risk |
|---|---|---|---|
| **ENR-01** | Free enrollment & valid lesson-1 access | **10–15 person-days** | Entitlement contract, duplicate data |
| **ENR-02** | Error/ineligible handling in free flow | **6–10 person-days** | Edge cases, accessibility, UX |
| **ENG-01** | Add reusable permission-contract checks to CI | **4–7 person-days** | Test fixtures and environment |
| **ENR-03** | External payment provider, grant valid access | **9–18 person-days** | Unconfirmed sandbox/webhook policy |
| **ANL-01** | Track learner lesson-1 entry event | **3–6 person-days** | Privacy, event definition, data |
| **OPS-01** | Broad deployment pipeline optimization | **5–11 person-days** | Permissions and cross-service impact |

Ranges are **hypothetical**, not industry benchmarks. Adding every range never yields a guaranteed ship date: tasks overlap, wait on gates, compete for specialists, and share dependencies.

### 4.2. What Belongs Inside an Estimate?

A solid effort range specifies:

- Understood business scope and assumptions.
- Design, coding, testing, integration, bug fixes, reviews needed for DoD.
- Data environment and API conditions.
- Unknowns and likely variance.
- What sits **out of scope** needing separate decisions.

If Developers estimate "coding only" while DoD requires tests, security reviews, or migrations, ranges skew systematically low.

### 4.3. Do Not Treat Ranges as Probabilistic Guarantees

A PBI estimated at "6–10 person-days" **does not mean** 90% chance of finishing in ten calendar days. Ranges describe effort under assumptions; deriving probabilities and elapsed time needs suitable historical data and forecasting models.

Never simply divide person-days by headcount into calendar duration because:

- Some work is sequential.
- Specific skills or permissions are limited.
- Waiting and handoffs exist.
- DoD requires integration checks.
- Other items share the same capacity.

### 4.4. Three-Point Estimation and Its Limits

Teams may use three estimates:

- **O (optimistic):** grounded favorable case.
- **M (most likely):** typical expected case under assumptions.
- **P (pessimistic):** plausible unfavorable case, not every imaginable disaster.

Example ENR-01:

~~~text
O = 10 person-days
M = 12 person-days
P = 15 person-days
~~~

Some PERT methods compute:

\[
E=\frac{O+4M+P}{6}
\]

Above:

\[
E=\frac{10+4(12)+15}{6}=\frac{73}{6}\approx12.17
\ \text{person-days}
\]

**This is merely an effort-modeling heuristic, not a statistically verified expectation just because three numbers exist.** Skewed assumptions, correlated risks, and team history can shift reality sharply. Never use 12.17 to two decimal places as a hard Sprint commitment.

### 4.5. Slicing Cuts Uncertainty Better Than "Re-Estimating"

When ENR-03 depends on unclear webhooks, slice into:

1. **Learning spike:** verify sandbox mechanics and security rules.
2. **PENDING state slice:** display honestly without granting fake access.
3. **Valid callback slice:** handle one payment method with verification checks.
4. **Idempotency & recovery slice:** handle duplicate callbacks, timeouts, out-of-order events.

Never call an unverified spike/prototype a working payment Increment. Each user-facing slice declared Done must satisfy matching quality standards. **Spikes reduce future uncertainty**, never replacing product evidence.

### 4.6. Estimation Serves Decisions, Not Grading

Per the Scrum Guide, Developers own sizing PBIs. The Product Owner helps clarify value trade-offs; Developers choose how much feels feasible in Planning.

Proper uses of estimates:

- Spotting PBIs too big to finish with quality.
- Discussing needed expertise or verification.
- Comparing early-value options.
- Informing PO backlog ordering.
- Building conditional forecasts.

Misuses: turning points/days into individual KPIs, inflating estimates to fake velocity, or forcing juniors onto fixed hours when work is poorly understood.

## 5. Managing Dependencies by Verifiable Readiness, Not Promised Dates

Small-effort PBIs still miss Done when prerequisites aren't ready. Planning must examine the **prerequisite graph for creating Increments**, not merely summing effort.

### 5.1. Classifying Dependencies

| Type | Example in Online Learning System | What to Clarify |
|---|---|---|
| **Business / decision** | When is an enrollment eligible for access? | Decision authority, rules, acceptance examples |
| **Technical / contract** | UI needs order status and entitlement API | Schema, status semantics, authorization, versioning |
| **Data** | Migrate existing enrollments to new entitlement source | Source of truth, migration, compatibility |
| **Environment / CI** | Integration tests need sandbox DB and test identities | Provisioner, stability, permissions, test evidence |
| **Specialist skill** | One person knows duplicate callback logic | Pairing plan, docs, reviews, or backup |
| **External** | Payment vendor hasn't supplied sandbox | Contract terms, sourced deadline, fallback |
| **Release / compliance** | Need privacy and payment-policy verification | Mandatory guardrails and decision authorities |

Some dependencies **only need a quick direct chat**. Others demand contracts, tests, and tracking; sprawling dependency spreadsheets with zero action are also waste.

### 5.2. Separate "Must Come Before" from "Nice to Do First"

Example:

- **Must precede:** verifying lesson-1 access requires entitlement rules and permission test environments.
- **Can run in parallel:** drafting UI copy and building test fixtures, once status semantics align.
- **Smart to do early:** investigating vendor callback risks before betting the Sprint Goal on an unclear contract.
- **Not a real dependency:** marketing banners need not finish before testing free enrollment, absent special business rules.

Treating every link as "blocked" spins useless sequential chains. Treating everything as independent lets integration tests catch semantic clashes too late.

### 5.3. Dependency Table with Owners and Evidence

| ID | Needing Item | Prerequisite & Source | Current Status | Delay Impact | Next Step / Owner |
|---|---|---|---|---|---|
| **DEP-01** | ENR-01 | Entitlement rules confirmed by PO & relevant Developers | Assumed; edge cases open | Cannot conclude access is accurate | Example alignment session; PO + Developers |
| **DEP-02** | ENR-01 | Test environment & identity fixtures | Partially ready | Authz/integration tests may slip | Trang & Phương verify on real build |
| **DEP-03** | ENR-02 | UI copy and ineligible-user behavior | Unchecked with learners | Messaging risks confusing users | Minh + PO + UX clarify |
| **DEP-04** | ENR-03 | Partner sandbox / callback contract | Unconfirmed | Cannot test real transactions | PO/partner liaison confirms; don't promise Done |
| **DEP-05** | ENG-01 | Permission to edit CI pipeline | Owned; awaiting policy sign-off | Test automation could block | Trang coordinates with service owner |

This is an **illustrative table**, not mandatory tool UI. On small products, notes right inside PBIs work fine.

### 5.4. Outcome-Oriented Dependency Graph

~~~mermaid
flowchart LR
    G["Sprint Goal:<br/>Free enrollment and authorized lesson-1 access"] --> A["ENR-01: end-to-end journey"]
    A --> R["Entitlement rules"]
    A --> I["Identity + test data"]
    A --> T["Integration / authorization checks"]
    R --> T
    I --> T
    T --> D["Increment meets DoD"]
    A --> D
    X["ENR-03: paid enrollment"] --> P["Partner sandbox"]
    X --> C["Callback contract"]
    P --> C
    C --> V["Security + idempotency tests"]
    V --> Z["Payment increment — later cycle"]
~~~

The graph reveals ENR-03 carries prerequisites **uncontrollable within the cycle**, whereas ENR-01 can control its prerequisites through internal alignment and verification. That explains **excluding ENR-03 from the first Sprint Goal** while info is missing.

### 5.5. Dependency Owner Need Not Be the Task Assignee

For DEP-04:

- Product Owner owns Product Backlog order and value need.
- Developers assess whether contracts/tech are usable.
- Partner liaison may own obtaining sandbox access.
- Security authority sets mandatory compliance rules.

Never write "Team Payments" as owner expecting someone to magically handle it. Name **the contact driving the next step**, keeping Scrum accountabilities intact.

### 5.6. Readiness Is Not Simply a Promised Calendar Date

"Partner says API lands Wednesday" is an **assumption**. "Contract and sandbox live, valid callbacks pass test cases" is **readiness evidence**.

A readiness checklist may check:

1. Specific contract version exists.
2. Suitable test credentials and data exist.
3. Success, error, timeout, duplicate semantics agreed.
4. Communication channel exists for vendor contract changes.
5. Fallback scope/rollback planned if prerequisites slip.

Until met, teams can run risk-reducing discovery yet **never turn an external promise into an unconditional Done commitment**.

### 5.7. Dependency Buffering Differs from Effort Buffering

For an externally blocked PBI, adding two buffer person-days **does not conjure a sandbox**. Instead:

- Verify prerequisites pre-Sprint where possible.
- Pick valuable independent work.
- Maintain fallback options or backlog re-ordering.
- Use well-scoped contracts/mocks to learn while stating limits.
- Escalate when beyond team authority.

**Time/capacity buffers absorb variance**, yet cannot substitute for missing info, contracts, and decision rights.

### 5.8. Eliminate Recurring Dependencies Systemically

If every PBI waits two days for Trang to provision environments, invest in self-service or shared skills. If every PBI edits UI, API, DB across three queues, re-examine team boundaries and contracts.

Do not merely stack daily "dependency syncs" onto queues solvable via automation or structural design.

## 6. Uncertainty: From Risk Lists to Conditional Adjustment Scenarios

Short-horizon planning does not eliminate uncertainty. It **surfaces key assumptions early, trims reducible unknowns, and exposes what stays unknown**.

### 6.1. Two Distinct Sources of Uncertainty

**Epistemic uncertainty (lack of knowledge):**

- Unknown which statuses the partner API returns.
- Unclear course-access rules.
- Unknown how users read PENDING notices.
- Unclear which services a migration touches.

Reducible via refinement, discovery, integration trials, spikes, tests, and contract talks.

**Aleatory variability (inherent randomness / unpredictable variance):**

- Unusual production incidents may strike.
- Testing may uncover trickier bugs than expected.
- External response latency fluctuates.
- Traffic spikes seasonally during enrollment windows.

Handled via sensible reserve capacity, policies, resilience, and distribution-based forecasting—no amount of research turns randomness into exact single numbers.

Real issues often blend both. Use **the distinction to pick responses**, rather than arguing labels per PBI.

### 6.2. A Lean Risk Register with Triggers

| Risk | Trigger Signal | Impact | Mitigation / Option | Watcher |
|---|---|---|---|---|
| Unaligned entitlement rules | Contradicting AC on PENDING/CONFIRMED | Cannot verify DoD | Align with examples pre-integration | PO & Developers |
| Flaky CI integration tests | Non-reproducible failures or shared test data | Late defect detection / false signals | Isolated fixtures, helpful tests; never disable gates | Phương & Trang |
| Incident cuts capacity | On-call pulled into high-priority outage | Less capacity for PBIs | Reforecast; protect Sprint Goal if viable | Scrum Team / incident owner |
| Partner delays sandbox | No verifiable contract pre-Planning | ENR-03 cannot finish | Keep ENR-03 out of goal; targeted spike if helpful | Partner liaison |
| User need differs from guess | Observation reveals a different blocker | Low-value slice | PO revisits order/solution | PO & stakeholders |
| Single specialist bottleneck | All entitlement reviews wait on Lan | Rising age, blocks | Pair, decouple, share contract tests | Developers |

Skip assigning "risk score = 92" from fabricated probabilities. Stating **impact, detectability, and clear action** beats fake numerical precision.

### 6.3. Designing Three Capacity Scenarios

Starting from 33 available person-days:

| Scenario | Condition | Remaining Capacity for Scoped PBIs | Plan Implication |
|---|---|---|---|
| **A — Baseline** | Leave, support, other duties match plan | **33 person-days** | Consider ENR-01, ENR-02, and CI improvement within scope |
| **B — Incident hits** | Extra **6 person-days** above budgeted support | **27 person-days** | Protect core goal; negotiate non-essential ENR-02 or ENG-01 |
| **C — Partner delay** | Payment sandbox still missing; internal capacity intact | **33 person-days**, yet **ENR-03 unfinishable** | Don't pull ENR-03 just because people are free; pick independent/risk work |

Scenario B:

\[
33-6=27\ \text{person-days}
\]

Scenario C shows **available time never solves missing dependencies**. Never equate "33 days = finish ENR-03" when contractual prerequisites lack.

### 6.4. Scenarios Do Not Automatically Have Probabilities

Teams can outline A/B/C without **knowing exact percentages for each**. That is reasonable when data is scarce. Avoid inventing:

> "A is 70%, B 20%, C 10%, so plan success probability is 70%."

Those numbers are guesses, and scenarios can happen **concurrently**: an incident and a sandbox delay can strike together, so they aren't mutually exclusive.

Probabilistic forecasting needs real historical data, correlation assumptions, sampling rules, and reliability checks. Complex simulations **never manufacture missing real data**.

### 6.5. Set Triggers Instead of Waiting Until Cycle End

A sound plan states **when to re-examine**:

- If entitlement contract stalls past initial refinement, bring right people together before coding dependent UI.
- If integration tests fail post-merge, never mark the PBI Done.
- If an incident cuts capacity, update forecasts and negotiate scope.
- If work item age passes historical norms for that work type, check blockers and swarm.
- If user feedback disproves core hypotheses, PO revisits backlog order.

Not every trigger needs a new meeting; **route info to decision authorities quickly**.

### 6.6. Effort Ranges and Correlated Risks

If three PBIs share one test environment, when it breaks **all three slip together**—never assume delays cancel out independently.

Likewise, if Lan must review both ENR-01 and ENR-02, estimating "six days each" does not make them cleanly parallel. Effort ranges **are not calendar ranges**, and shared bottlenecks synchronize delays.

### 6.7. Short Horizon Detailed, Longer Horizon Coarser

Layered planning:

| Horizon | Fitting Detail Level | Used to Decide |
|---|---|---|
| **Today / next few days** | Blockers, tests, dependencies, active WIP | Who helps finish an item to Done |
| **Sprint / couple weeks** | Sprint Goal, priority slices, capacity, scenarios | What has realistic prospects in short cycle |
| **Next few Sprints** | Major product capabilities/risks, dependencies, flow data | Relative order, prerequisites, bounded forecasts |
| **Quarter / half-year** | Product Goal, outcomes, capability investments, hard milestones | Strategic options, without locking all tasks |

**Less detail further out** cuts planning waste on unverified assumptions. That does not dismiss real legal/contract milestones; explicitly separate fixed commitments from adaptive scope.

## 7. Selecting Slices by Value, Capacity, Dependencies, and DoD

Once Product Goal, 33 available person-days, dependencies, and effort ranges are laid out, the team **picks feasible scope**. The Product Owner manages Product Backlog ordering; Developers use capacity and evidence to choose Sprint scope.

### 7.1. Do Not Plan by Simply Adding Effort Ranges

Suppose three items:

- ENR-01: 10–15 person-days.
- ENR-02: 6–10 person-days.
- ENG-01: 4–7 person-days.

Simple effort sum:

\[
10+6+4=20,\qquad15+10+7=32\ \text{person-days}
\]

Against 33 baseline days, 32 looks safe. Yet concluding **all three are guaranteed** fails because:

- Effort ranges are not hard upper bounds.
- All three may need the same specialist or test environment.
- A six-day incident drops capacity to 27.
- Edge cases may trigger rework.
- Effort totals ignore sequencing and calendar time.

That is why **filling capacity to medians as a commitment fails**.

### 7.2. Distinguishing Sprint Goal Core Work from Independent Work

Suppose Product Goal is safe self-enrollment. Proposed Sprint Goal:

> **"Eligible learners enroll in a free course and open lesson 1 in one integrated flow meeting DoD."**

PBIs:

| Item | Role Toward Sprint Goal | Illustrative Decision |
|---|---|---|
| **ENR-01** | **Core** slice achieving Sprint Goal, including needed verification | Selected as centerpiece |
| **ENR-02** | Improves messaging/error paths for free flow | Include minimal DoD/goal slice; keep extensions deferred |
| **ENG-01** | **Reusable** contract-check automation across modules beyond tests already inside ENR-01 | Pull small scope if aiding early Done; defer broader refactor |
| **ENR-03** | New payment provider with missing prerequisites | **Excluded from this Sprint Goal** |
| **ANL-01** | Outcome telemetry and behavior tracking | Minimal event if privacy-safe and needed |
| **OPS-01** | Broad pipeline optimization beyond Sprint Goal | Keep in Product Backlog or fitting service backlog |

**Never strip ENR-01's mandatory checks into ENG-01 and defer ENG-01** just to mark ENR-01 Done. ENR-01 includes its own DoD execution/verification; ENG-01 covers extra reusable tooling estimated separately to prevent double counting.

### 7.3. Selection Order: Value, Risk, and Finishability

A productive conversation:

1. PO explains why ENR-01 advances the Product Goal.
2. Developers confirm entitlement/testing conditions are verifiable in-Sprint.
3. Team trims ENR-01 if oversized while keeping a meaningful slice.
4. Team separates mandatory ENR-02 behavior from convenience polish.
5. Team decides whether a small ENG-01 scope cuts recurring bugs.
6. ENR-03 stays out rather than chasing "100% capacity" while partner unready.
7. Developers pull feasible work respecting history, capacity, uncertainty—leaving room to adapt.

No Scrum Guide formula mandates balancing value, effort, and risk. Tools like WSJF, RICE, or cost of delay help debate while **exposing unreliable inputs**.

### 7.4. Vertical Slicing Over Layer Slicing

**Queue-creating split:**

~~~text
TASK-01: Build enrollment UI
TASK-02: Build enrollment API
TASK-03: Create data tables
TASK-04: Write end-to-end tests
TASK-05: Link to lesson 1
~~~

Tasks may be needed inside implementation, yet **none individually lets learners enroll**.

**Behavior-oriented slicing:**

| Slice | Value / Verification |
|---|---|
| ENR-01A — Valid free enrollment and open lesson 1 | End-to-end from request, data, permissions to access |
| ENR-01B — Prevent duplicate enrollment and report honest status | Guards correctness on repeats |
| ENR-01C — Handle ineligible cases | Never grant false access; guide users clearly |

If ENR-01A skips minimal authorization checks required by DoD, **it is not a DoD-compliant Increment**. Appending A/B/C suffixes alone doesn't prove vertical slicing; verify **each slice has usable behavior and intact quality**.

### 7.5. Express Mandatory vs. Optional Work Accurately

In a plan, "optional" can mean:

- Not required to fulfill the Sprint Goal.
- Valuable yet lower in Product Backlog order.
- Pulled only if real capacity and dependencies allow.

**It never means:** optional security tests, optional DoD, optional callback verification, or random pet tasks anyone grabs. Mandatory quality work belongs inside Done requirements.

### 7.6. Making Room for Risk Reduction

If test-environment instability threatens quality, a small contract-test PBI can **directly support the Sprint Goal** despite adding zero UI. The PO weighs technical value via **safer delivery, shorter waits, and prevented defects**.

Still, avoid invoking "technical importance" to smuggle huge refactoring projects that derail the Sprint Goal. Match technical investment to real risk and small verifiable options.

### 7.7. Plans Must Not Hide Skill-Constrained Capacity

With ENR-01 and ENR-02, Lan has six available days. If both demand six days of Lan's deep review **each**, they cannot finish as-is even if team capacity totals 33.

Options:

- Pair Quang with Lan on entitlement to spread skills.
- Re-order or slice to shrink contract churn.
- Standardize contract tests and focus reviews on critical cases.
- Avoid pulling both items simultaneously if skill capacity cannot support them.

**Never quietly assume a UI Developer will complete security-critical rules lacking proper skill and guardrails.**

## 8. Sprint Planning in Scrum: Why, What, How?

When using Scrum, capacity and dependencies must **serve the Sprint Goal**, never turning Sprint Planning into hour-by-hour task assignment per person.

### 8.1. Three Topics of Sprint Planning

Per **Scrum Guide 2020**, Sprint Planning addresses three topics:

1. **Why is this Sprint valuable?** PO proposes how the product could increase value; the whole Scrum Team defines the **Sprint Goal**.
2. **What can be Done this Sprint?** Developers discuss the Product Backlog with the PO and **Developers select how much work** they forecast completing.
3. **How will the chosen work get Done?** Developers plan enough detail to start, adapting continuously through the Sprint.

The Sprint Goal is the **commitment of the Sprint Backlog**, not a promise that every task/PBI forecast on day one finishes. Quality never decreases and changes never endanger the Sprint Goal; scope is clarified and negotiated with the PO as learning occurs.

### 8.2. Who Owns Which Decisions?

| Decision | Fitting Accountability / Authority | Contributors |
|---|---|---|
| Product Goal and Product Backlog order | **Product Owner** | Developers, stakeholders, specialists |
| Sizing PBIs | **Developers** | PO clarifies value and trade-offs |
| Sprint Goal | **Whole Scrum Team** during Planning | PO proposes value direction |
| PBIs selected for Sprint and execution plan | **Developers** choose volume & Sprint Backlog | PO collaborates on clarity |
| Improvements for Scrum effectiveness | **Scrum Master** owns effectiveness, supports team/PO/org | Scrum Team and organization |
| Specific legal/security guardrails | Per organizational authority/duty | Developers, PO, specialists |

Nobody in a Scrum Team may invoke self-management to **compromise user safety**, nor let outside managers dictate every task and claim Developers "committed."

### 8.3. Sample Product Goal and Sprint Goal

**Product Goal (longer horizon):**

> "Eligible learners independently complete enrollment for supported courses, receive accurate permissions, and open lesson 1 with reliable status."

**Sprint Goal (two-week, illustrative):**

> "Eligible learners enroll in a free course and open lesson 1 through an integrated flow meeting DoD."

This focus keeps:

- ENR-01 central.
- ENR-02 error cases scoped to what keeps behavior accurate.
- ENG-01 confined to useful/needed CI improvements without swallowing the Sprint.
- Unready payment provider ENR-03 outside Sprint Goal dependencies.

**Context note:** if the real product lacks free courses or free flows serve no Product Goal, replace with the **smallest genuinely valuable paid slice**—never invent fake work just to fit a Sprint.

### 8.4. Illustrative Scope Selection with 33 Person-Days

Developers might propose:

| Item | Effort Range | Role in Plan | Conditions to Keep |
|---|---:|---|---|
| **ENR-01** | 10–15 | Core slice for Sprint Goal | Entitlement, data, UI, tests, and DoD |
| **ENR-02** | 6–10 | Extend error/invalid-state handling in goal flow | Mandatory ENR-01 checks stay intact even if ENR-02 trims |
| **ENG-01** | 4–7 | **Reusable** CI contract fixture beyond ENR-01's own tests | Pipeline permissions and test environment |
| **ENR-03** | 9–18 | Deferred while sandbox/contract missing | Needs vendor discovery and verification |

Completing all three spans **20–32 person-days** against 33—leaving barely any headroom at the upper bound. The team can:

1. Prioritize ENR-01 and **truly required** ENR-02 error behavior.
2. Trim ENG-01 extensions if permissions/capacity tighten, while keeping ENR-01's mandatory checks.
3. Pull extra value only **if real capacity opens** without endangering the Sprint Goal.
4. Set early triggers to renegotiate ENR-02 extensions or optional CI polish.

Scrum does not require labeling items "core/optional" or tracking person-days. This illustrates **transparent options and adaptation**, not a new workload contract.

### 8.5. Check Skill Constraints Before Locking Plans

Examine practical questions:

| Question | Example |
|---|---|
| Who verifies entitlement rules and authz tests? | Lan, Quang, and Phương align early instead of waiting on Lan at Sprint end |
| Who helps clarify UI on bad data? | Minh coordinates directly with API builders |
| Who holds CI fixture permissions? | Trang checks policy before making ENG-01 a dependency |
| Who validates learner value? | Product Owner and suitable observation/support sources |
| What if someone is out? | Pair, trim skill-bound scope, never drop quality |

If answers boil down to "some other team's job," a pretty Sprint Goal still lacks end-to-end delivery capability.

### 8.6. Sprint Backlog Is Developers' Adaptive Plan

Illustrative Sprint Backlog:

~~~text
SPRINT GOAL:
  Eligible learners enroll in free course
  and open lesson 1 with accurate permissions.

SELECTED ITEMS (forecast):
  ENR-01 — core end-to-end enrollment
  ENR-02 — error/invalid-state handling within fitting scope
  ENG-01 — reusable CI fixture if conditions allow

IMPLEMENTATION PLAN:
  - Align acceptance examples and data contract
  - Write tests first for critical rules
  - Build small API/DB/UI slices
  - Integrate frequently, verify authz
  - Run CI/integration tests on build
  - Inspect Increment and feedback in Sprint

DEPENDENCIES:
  DEP-01 entitlement semantics
  DEP-02 environment & identities
  DEP-03 error UX/content
  DEP-05 CI pipeline permission

TRIGGERS:
  - Contract unclear: pause dependent UI to align
  - Incident cuts capacity: reforecast
  - Quality gate fails: never mark PBI Done
  - New product feedback: review scope/value with PO
~~~

Technical plans inside the Sprint Backlog **need not script every hour of every remaining day**. Developers adapt as they learn to achieve the Sprint Goal.

### 8.7. Timeboxes and Scrum Cadence

The Scrum Guide sets Sprints at **one month or less**, running consecutively. Within a Sprint:

- **Sprint Planning:** sets goal, selects work, plans delivery.
- **Daily Scrum:** 15 minutes for Developers to inspect progress toward Sprint Goal and adapt Sprint Backlog.
- **Sprint Review:** Scrum Team and stakeholders inspect outcomes and adapt.
- **Sprint Retrospective:** plans ways to increase quality and effectiveness.

Product Backlog refinement is an **ongoing activity**, not a formal fixed-timebox event.

Never run a "testing Sprint" after a "dev Sprint" to make up for missing DoD. PBIs missing DoD **are not part of a Done Increment**.

### 8.8. Daily Scrum: Focus on Goal Progress and Blockers

**Unhelpful:**

> "Lan coded four hours, Minh drew UI three hours, Phương ran eight tests."

**More helpful:**

> "To hit the Sprint Goal, we still lack entitlement verification for ineligible users. Contract tests fail. Today Lan, Quang, and Phương will reproduce together; Minh will pause new UI states for now. If permission policy stays unconfirmed before our clarification check, PO needs to align with the right stakeholder."

Detailed debugging moves right after Daily Scrum; Daily need not solve everything inside 15 minutes.

### 8.9. Sprint Review and Retrospective Inspect Two Different Dimensions

**Review:** Which Increment met DoD? Can learners complete the flow? Did broken assumptions or new insights prompt the PO to reorder the Product Backlog?

**Retrospective:** What in teamwork, contracts, environments, WIP, and decision rights helped or hindered the Sprint Goal? What concrete change will we test next Sprint?

Review is not a release-approval gate. Increments meeting DoD can release before Review per policy, while **Done, released, and outcome observed** remain distinct milestones.

## 9. Short-Horizon Planning with Kanban for Continuous Flow

Not every team works in Sprints. Operations teams handling continuous incidents, requests, and platform enablement may lack fixed Sprint Goals yet still need **capacity, dependency, and uncertainty forecasting**.

### 9.1. Start with Service and Definition of Workflow

Example service: "Provide stable test environments so product teams ship software safely."

Illustrative workflow:

~~~text
Requested -> Ready -> In Progress -> Verification -> Finished
                           |
                           +-- Blocked (record owner, reason, age)

Policies:
  - Pull items when fitting capacity opens; never push unlimited work.
  - Published WIP limits with review mechanism.
  - Urgent incidents follow severity and class of service.
  - Finished means service criteria met, not merely code merged.
  - Blocked items remain inside WIP boundary if Started.
  - Replenishment/service review uses feedback and flow data.
~~~

States and policies are **design examples**, not a universal Kanban template. Specify item types, start/finish points, WIP limits, handling rules, SLE where fitting, and workflow improvement mechanisms.

### 9.2. Kanban Capacity Is Not Fixed Weekly Ticket Quotas

A team with 20 available person-days should not promise "20 tickets/week" when:

- Some tickets take one hour, others three days.
- Urgent incidents arrive.
- Tickets wait on product-team permissions.
- Risk and verification vary widely.

Teams can combine **historical throughput of comparable work items**, work item age, WIP, and SLEs for **conditional forecasts**. Capacity still flags staffing shortages without replacing flow observation.

### 9.3. Four Core Kanban Flow Metrics

| Metric | Practical Question | Pitfall to Avoid |
|---|---|---|
| **WIP** | How many items are Started yet unfinished? | Hiding blocked items or double-counting states |
| **Throughput** | How many items Finished in a period? | Counting each subtask as a service delivery |
| **Work Item Age** | How long has an unfinished item stayed in workflow? | Checking Done items only and missing very stale work |
| **Cycle Time** | How long did Finished items take from Started? | Counting hands-on time only, dropping queues |

An SLE pairs **duration and probability**—e.g., "85% of Type X requests Finish within 12 calendar days"—**only when** backed by supporting data and assumptions. It is never a guarantee for every item.

### 9.4. Policies for Urgent Work and Dependencies

Sound policies state:

1. **Expedite:** reserved for predefined severities; expose impact on normal items.
2. **Blocked:** log reason, owner, and unblock criteria; keep inside WIP.
3. **Capacity:** reserve bandwidth for reliability/incidents per historical variance.
4. **Pull:** start new work only when matching skills and WIP limits permit.
5. **Feedback:** when age/SLE approaches thresholds, collaborate to unblock and update forecasts.

Never allow an unbounded "urgent" lane. Calling everything urgent destroys policy.

### 9.5. Blending Kanban Practices with Scrum

A Scrum Team with a Sprint Goal yet excessive unfinished PBIs can adopt:

- Explicit Started/Done definitions on the board.
- Sensible WIP limits.
- Work item age tracking to spot stuck items.
- Throughput/cycle time for historical forecast limits.
- Finish-first policies before pulling new work.

These practices **complement Scrum**, preserving Product Goal, Sprint Goal, Scrum accountabilities, and Scrum events.

### 9.6. Planned vs. Unplanned Work May Need Separate Visibility

If one team builds features and handles incidents, distinguish:

| Stream | What to Watch | Possible Blend |
|---|---|---|
| Features/Increments toward Product Goal | Goal, DoD, dependencies, feedback | Scrum with Sprint Goals where viable |
| Urgent incidents | Severity, containment, response/recovery | Kanban/incident policies and on-call |
| Routine service requests | Demand, age, WIP, SLE, service quality | Kanban with replenishment |
| Platform improvements | Impact on product teams, self-service | Ordered Product Backlog or service improvements |

This does not automatically justify splitting into four teams. Inspect **team boundaries, skills, and decision rights** before altering org charts.

## 10. Changing Plans When Reality Diverges from Forecasts

Good short-horizon plans **never eliminate the need to adapt**; they clarify what to adjust and what to protect.

### 10.1. Event A: Extra Incident Cuts Capacity

From a 33-person-day baseline, a mid-Sprint incident consumes six extra person-days:

\[
C_{\text{updated}}=33-6=27\ \text{person-days}
\]

Never say "we committed to 33, so work nights to catch up." Instead:

1. Contain incident impact per policy and authority.
2. Update remaining capacity **from today onward**, avoiding subtracting sunk days twice.
3. Check whether ENR-01 can still satisfy the Sprint Goal and DoD.
4. Renegotiate ENR-02 scope or non-essential ENG-01 reuse.
5. Keep progress toward Sprint Goal and unfinished items transparent.
6. In Retrospective, check whether on-call capacity models reflect reality.

**Never lower DoD** or mark near-Done PBIs complete just to preserve burndown charts.

### 10.2. Event B: Delayed API Dependency

ENR-03 needs an external sandbox unavailable this Sprint. Sensible choices:

- Never pull it into the Sprint just for nice effort estimates.
- Focus on ENR-01 or another independent slice.
- Run a tiny spike verifying contracts without calling it production payment.
- PO updates ordering on new evidence.
- If impacting multiple items, escalate to the right service/vendor owner.

**Invalid:** reporting "90% Done" for behavior untestable end-to-end against real sources.

### 10.3. Event C: Testing Uncovers a Critical Bug

ENR-01 code merged, yet integration tests show account B can read A's permissions.

Required actions:

1. Do not count the PBI as meeting DoD.
2. Fix per risk severity and security procedures.
3. Inspect business rules, cross-identity tests, and data sources.
4. Adjust plans to dedicate capacity to fixing properly rather than starting unneeded UI.
5. PO and Developers discuss scope, yet **never negotiate away mandatory permission checks**.

Effort buffers never substitute for an **early quality strategy**.

### 10.4. Event D: Learner Feedback Disproves a Hypothesis

The team believed learners abandoned because they missed the "Open Lesson" button. Observation shows learners saw the button yet lacked granted entitlements.

Response:

- PO revisits the problem and priorities.
- Developers assess data risks and fix paths.
- If the Sprint Goal stays "open lesson 1 with right permissions," adapt implementation to address the real cause.
- If the Sprint Goal becomes obsolete, Scrum Guide vests **Product Owner with Sprint-cancellation authority**—never cancel merely because a task got harder.
- Let new evidence improve the Product Backlog and future plans.

Agile aims at **data-driven adaptation**, not defending original plans at all costs.

### 10.5. Event E: Unexpected Team Member Absence

When the contract specialist is out:

1. Identify affected capabilities.
2. Check if docs/tests/owners let others proceed safely.
3. Pair or seek authorized specialist help.
4. Re-order or cut scope if unsafe to continue.
5. Never dump all risk onto "someone new learns it all in one day."

Post-Sprint, inspect **knowledge sharing** or contracts to lower single-person bottlenecks.

### 10.6. Replanning Does Not Mean Changing the Sprint Goal Daily

In Scrum:

- **Sprint Goal** provides focus and value stability inside the Sprint.
- **Sprint Backlog** is adapted by Developers as they learn.
- **Product Owner** helps clarify/negotiate scope as needed.
- **DoD** protects quality.
- A Sprint can be cancelled **only if the Sprint Goal becomes obsolete**, under PO authority.

If goals flip daily over stakeholder whims, examine **Product Backlog ordering, authority, and work types**—never mistake chaos for agility.

### 10.7. Updating Forecasts with Latest Data

When assumptions change, a concise update records:

~~~text
REFORECAST DATE:
  [Date/window, decision needed]

CURRENT GOAL:
  [Sprint Goal or service outcome]

DONE WITH EVIDENCE:
  [PBIs meeting DoD, builds, behaviors]

CURRENT WIP / AGE:
  [Unfinished items and ages]

CAPACITY REMAINING:
  [Remaining days/skills; never original baseline]

DEPENDENCIES:
  [Blockers, owners, conditions, risks]

SCENARIOS:
  [Under A/B, what can finish Done vs. not]

QUALITY GUARDRAILS:
  [DoD/security/privacy/operations]

DECISIONS NEEDED:
  [PO/Developers/service owner/authorized manager]

NEXT CHECK:
  [Meaningful milestone, not merely reporting day]
~~~

Use this to **drive a choice**, not as daily administrative paperwork.

## 11. Step-by-Step Integrated Scenario: Two-Week Sprint of the Enrollment Team

> **All numbers, names, durations, and outcomes below are hypothetical** for planning practice. Never treat them as performance standards or real enterprise metrics.

The enrollment team has five Developers: Lan, Minh, Phương, Quang, and Trang. The Product Owner manages one Product Backlog for the product; the Scrum Master supports Scrum effectiveness. The team has run several Sprints with basic CI, though entitlement contracts remain unstandardized.

### 11.1. Pre-Sprint Inputs

**Product Goal:** eligible learners self-enroll and open lesson 1 with accurate permissions across supported flows.

**User context:** some learners received free-enrollment confirmation yet couldn't open lesson 1; others saw unclear statuses or wrong permissions after repeat requests.

**Assumptions:**

- Free courses are meaningful in the real product.
- Entitlement rules are locked early enough by PO and relevant Developers.
- Test environment holds proper identities and permission cases.
- Some production support is budgeted in capacity.
- Paid-provider sandbox is unready and stays out of Sprint Goal dependencies.

### 11.2. Team Capacity Sheet

| Person | Leave | Support | Other Duties | Net Capacity |
|---|---:|---:|---:|---:|
| Lan (API) | 2 | 1 | 1 | **6** |
| Minh (UI) | 0 | 2 | 1 | **7** |
| Phương (integration quality) | 1 | 1 | 1 | **7** |
| Quang (full-stack) | 0 | 1 | 2 | **7** |
| Trang (CI/platform) | 1 | 1 | 2 | **6** |
| **Total** | **4** | **6** | **7** | **33** |

Each person has 10 working days (50 gross person-days). **Deductions are non-overlapping**; testing budgeted inside PBI effort is not subtracted again from net capacity.

### 11.3. Initial Product Backlog

| Illustrative Order | PBI | Value / Risk | Effort Range | Dependency Status |
|---|---|---|---:|---|
| 1 | **ENR-01** — free enrollment and lesson 1 | End-to-end value; accurate rights | 10–15 | DEP-01, DEP-02 need checking |
| 2 | **ENR-02** — ineligible alerts & handling | Avoid confusion / wrong access | 6–10 | DEP-03 UX needs clarity |
| 3 | **ENG-01** — reusable CI contract fixtures | Cuts future contract bugs | 4–7 | DEP-05 needs permissions |
| 4 | **ANL-01** — track lesson-1 entry events | Verify outcomes, protect privacy | 3–6 | Metric contract / consent |
| 5 | **ENR-03** — new payment flow | Future value, high partner risk | 9–18 | DEP-04 unready |
| 6 | **OPS-01** — broad pipeline improvements | Helps multiple teams | 5–11 | Platform rights & priority |

**PO is not forced to follow these exact numbers**; the table models reasoned discussion. Technical PBIs must clarify links to Product Goal and service boundaries.

### 11.4. Pre-Planning Refinement: What Must Be Known?

Team selects ENR-01 to clarify first:

1. Who counts as an "eligible" learner?
2. Does free enrollment grant entitlement instantly or conditionally?
3. How do duplicate requests behave?
4. Can another user read or use that entitlement?
5. Which authoritative source feeds the UI?
6. On API error/timeout, are messages and behavior honest?
7. Which tests prove DoD, and which environments are needed?
8. When does the PO confirm open business conditions?

If core questions remain unanswered, **shrink initial scope or spike/clarify** before pulling an oversized goal into the Sprint.

### 11.5. A Set of Acceptance Examples

~~~gherkin
Feature: Free enrollment and lesson 1 access

  Scenario: Eligible learner enrolls successfully
    Given learner A is eligible to enroll in free course K
    When A requests enrollment in K
    Then the system saves a valid enrollment
    And A receives accurate study permissions per policy
    And A can open lesson 1 of K

  Scenario: Another account cannot view permissions
    Given learner A holds study rights for course K
    And learner B distinct from A is logged in
    When B requests access to A's study rights
    Then the system denies access per authorization rules

  Scenario: Resending request does not create bad enrollment
    Given learner A already holds valid enrollment in course K
    When A resends the enrollment request for K
    Then the system creates no invalid duplicate records/rights
    And reports result consistently per policy
~~~

Gherkin describes **expected behavior**, not test-run proof. Developers still build test code, prepare test data/identities, and execute on real builds/environments.

### 11.6. Sprint Goal and PBI Selection

Post-refinement:

**Sprint Goal:**

> "Eligible learners enroll in a free course and open lesson 1 safely on an integrated Increment."

**Illustrative initial plan:**

- ENR-01 is core.
- ENR-02 takes cases needed for the supported flow; UX polish remains negotiable by capacity.
- ENG-01 tackles reusable fixtures if permissions and time allow; ENR-01's mandatory tests stay inside ENR-01.
- ENR-03 stays unselected because sandbox is unready.

Combined effort across the three considered items is 20–32 person-days against 33 available; the team flags **low confidence in finishing all extended scope** and avoids treating summed ranges as hard promises.

### 11.7. Progression Across Ten Working Days

| Day | New Info / Activity | Decision Toward Sprint Goal |
|---|---|---|
| **1** | Planning locks goal and key assumptions | Prioritize ENR-01; align DoD & permission risks |
| **2** | API–UI–quality pair on states and contracts | Avoid coding two different entitlement meanings |
| **3** | First slice hits CI; authz tests found lacking | Add needed evidence; no premature Done |
| **4** | API contract renames a status field | Sync directly; update contract tests |
| **5** | Production incident draws extra capacity | Reforecast capacity and extended scope; keep DoD |
| **6** | ENR-02 copy/validation still unclear | PO clarifies; pick what goal truly needs |
| **7** | ENR-01 passes core integration checks in right environment | Confirm Done only once full DoD passes |
| **8** | Trial learner flags confusing wording | Adjust copy if inside goal and capacity |
| **9** | Check regressions, permissions, data, Increment | Keep unfinished items transparent |
| **10** | Sprint Review and Retrospective | Inspect product/early outcomes; update backlog & improvements |

This table is **no rigid day-by-day Scrum rule**; it illustrates continuous inspect/adapt. Scrum never forbids creating Increments or getting feedback before Day 10.

### 11.8. Day 5 Incident: Capacity Drops, Yet Sprint Goal Need Not Auto-Change

Suppose the incident takes six person-days **beyond** budgeted support. Updated Sprint capacity is:

\[
33 - 6=27\ \text{person-days}
\]

Never force extra hours saying "you committed to 33." Suppose ENR-01 actually takes 14 days (in range), scoped ENR-02 takes 7, and minimal ENG-01 takes 4—illustrative total effort:

\[
14+7+4=25\ \text{person-days}
\]

Even with 25 below 27, completion **isn't guaranteed**: sequencing, skills, dependencies, and verification remain. If the incident tied up the contract owner or broke test environments, slippage still occurs. The team prioritizes **getting ENR-01 through DoD**, then decides remaining ENR-02/ENG-01 capacity.

### 11.9. Sprint Outcomes May Differ from Forecasts

Suppose at Sprint end:

- **ENR-01 Done:** eligible learners enroll and open lesson 1 on an integrated Increment meeting DoD.
- **ENR-02 partially Done:** a usable invalid-state slice met DoD; extra cases return to Product Backlog or further refinement.
- **ENG-01 not Done:** reusable CI fixture stalled on platform permissions, not reported complete; ENR-01's own mandatory checks ran and passed.
- **ENR-03 not started:** external prerequisites unmet; avoided pointless WIP.

**The Sprint Goal can be considered achieved** if ENR-01 delivers the stated capability to DoD, even without finishing every forecasted PBI. PO and Developers record remaining scope transparently rather than inflating "100% finished" reports.

### 11.10. Review Asks More Than Closed Ticket Count

At Sprint Review, stakeholders can inspect:

1. Can a new learner enroll in a valid free course?
2. Afterward, do access permissions match the authoritative data source?
3. Are unauthorized users cleanly denied?
4. Do learners grasp status and next steps?
5. Which cohort is supported vs. unsupported?
6. Which feedback shifts Product Backlog order for next Sprint?

For unreleased features, conclude **Increment DoD and test-environment feedback** strictly per evidence—never claim platform-wide learner outcomes improved.

### 11.11. Retrospective Picks the Right Systemic Fix

Observations:

- DEP-01 cleared quickly via direct conversation, cutting confusion.
- DEP-02 dragged because test identities lacked self-service creation.
- ENG-01 hit platform pipeline permissions.
- Unplanned incidents swung capacity.

Small improvement experiment:

> "Over the next two Sprints, standardize entitlement test identities/contract fixtures, align CI permissions with the service owner, and track when integration mismatches are caught alongside work item age. Do not open extra PBIs while current slice quality gates fail."

This combines **technical, collaborative, and planning gains**—far stronger than telling people "estimate better" when environments and dependencies caused the drag.

### 11.12. Post-Sprint, Next Sprint Forecasts Must Update

The team learned:

- Permission edge cases missing from early refinement.
- Known test-environment constraints.
- Variable on-call load.
- Service-level CI automation permissions.
- Learners needing clearer guidance when ineligible.

These lessons reshape **PBI slicing, risk assumptions, capacity reserves, and Product Backlog order**. Never copy old estimates untouched into the next Sprint.

## 12. Connecting Short-Horizon Plans with Quality and Outcomes

Plans tracking only Done counts risk optimizing local outputs, especially under deadline heat. **Delivery capability** must pair with **value and quality**.

### 12.1. Four Evidence Layers

| Layer | Question | Evidence |
|---|---|---|
| **Goal progress** | Were Sprint Goal / Product Goal advanced? | Verified slices, transparent trade-offs |
| **Increment quality** | Is there usable software meeting DoD? | Integration/authz tests, reviews, build evidence |
| **Flow** | How much WIP/age carried items Started to Done? | WIP, throughput, work item age, cycle time, blockers |
| **Outcomes** | Did learners achieve real results? | Valid enrollments, right access, lesson entry, incidents, feedback |

**Never substitute one layer for the rest.** Rising throughput proves zero value if tickets add little; higher conversion never excuses permission bugs; high test counts never guarantee risk protection.

### 12.2. Outcome Metric Contract for Enrollment Flow

Suppose the team tracks the share of eligible learners entering lesson 1 **within 24 hours of successful enrollment**:

\[
\text{Lesson-1 entry rate}
=\frac{\text{Valid enrollments with lesson-1 entry within 24 hours}}
{\text{Valid enrollments observed for a full 24-hour window}}
\times 100\%
\]

Definitions required:

- Count per enrollment attempt or per unique learner?
- Which source defines "valid"?
- What timestamp starts the 24-hour clock?
- Are brand-new enrollments under 24 hours old excluded consistently from the cohort?
- Are free and paid learners combined?
- How are lesson-entry events mapped accurately without duplicates?
- Does tracking comply with privacy, retention, and access rules?

Someone enrolled two minutes before reporting cutoff **must not be counted as failing the 24-hour goal**. Outcome metrics often lag Sprints; that does not render Sprint Review useless as long as Increments and early signals are checked honestly.

### 12.3. Quality Cannot Be Offset by Quantity

A dashboard might show:

~~~text
PBIs Done:            8
Tests passed:         450
Conversion observed:  88%
Authz incidents:      1 severe
~~~

You cannot declare "total Sprint success" from the first three lines. **One severe authorization incident demands policy response**; no scorecard math trades user risk for throughput.

### 12.4. Metric Contract for Flow

~~~text
FLOW METRIC:
  Cycle Time — PBI integrated practice v1

POPULATION:
  Product Backlog Items of comparable type and granularity.

STARTED:
  Timestamp item enters active delivery.

FINISHED:
  Timestamp item meets product workflow DoD.

UNIT:
  Calendar hours/days; clear timezone and data cutoff.

BLOCKED:
  Included in cycle time inside boundary.

REOPEN:
  Published rule for final Done timestamp and rework.

EXCLUDE:
  Cancelled/duplicates per consistent policy; never delete to polish numbers.

CONTEXT:
  Work mix, DoD version, workflow, CI/staff/vendor shifts.
~~~

Never compare "Done before = code merged" against "Done after = DoD met" as one continuous line. A smart **quality standard upgrade** can temporarily dip throughput without indicating worse product capability.

### 12.5. Work Item Age Must Include Unfinished Items

Suppose four Done PBIs show cycle times of **3, 5, 6, 8 calendar days**. Median cycle time is:

\[
\frac{5+6}{2}=5.5\ \text{calendar days}
\]

Yet two unfinished WIP PBIs sit at **14 and 19 days**. Never claim "every PBI takes only 5.5 days"; hard items stuck in progress haven't entered the Completed set. Inspect blockers, dependencies, and ways to help finish them.

### 12.6. Throughput Differs from Velocity

Throughput counts **Done work items** per period; story points/velocity are internal estimation conventions if used. Splitting one PBI into four closed tasks:

- May yield **four Done tasks**.
- Yet zero **DoD-compliant PBIs**.
- Never report "PBI throughput quadrupled" simply from splitting finer.

Forecasting via throughput requires **relatively consistent item units** alongside work mix, flow state, and quality checks.

### 12.7. Do Not Infer Effectiveness from Simple Correlation

If after three Sprints cycle time drops while the team also:

- Added a CI specialist.
- Shifted from hard features to small UI tweaks.
- Changed Definition of Done.
- Stabilized test environments.
- Changed PBI slicing.

...you cannot credit "capacity-based Sprint Planning boosted productivity 40%." Document concurrent shifts, watch multiple cycles, and triangulate evidence.

**Measurement exists to guide better next decisions**, not manufacture flashy causal claims beyond data.

### 12.8. Mid-Sprint Health Checks Are Not Compliance Checklists

Quick mid-Sprint check:

| Question | If Worrisome |
|---|---|
| Is Sprint Goal still feasible with remaining capacity? | Reforecast and negotiate scope |
| Is a near-Done PBI blocked by something small? | Swarm to unblock before starting new work |
| Are critical checks being skipped? | Halt claiming Done; address quality |
| Is an external dependency un-updated? | Name owner, criteria, fallback |
| Did user feedback disprove an assumption? | PO revisits order/solution |
| Do flow/outcome metrics share definitions? | Fix metric contract before concluding |

No one-hour meeting needed to answer six questions. What matters is **taking action when signals shift**.

## 13. Decision Rights, Alignment Cadence, and Multi-Team Forecasting

Short-horizon plans fail not only from Developer estimation errors, but from **decisions outside team control** or competing priorities across teams. Good coordination clarifies **who decides what and what proves Ready/Done**.

### 13.1. Minimal Decision-Rights Map

| Decision | Core Accountability in Context | Participants |
|---|---|---|
| Product value, Product Backlog order in Scrum | **Product Owner** | Stakeholders, Developers, specialists |
| Sizing and Sprint workload selection | **Developers** | PO clarifies value; Scrum Team sets Sprint Goal |
| Execution plan and Sprint Backlog updates | **Developers** | PO when scope/value shifts |
| Scrum effectiveness and process improvement | **Scrum Master** | Scrum Team and organization |
| Entitlement rules & business behavior | Business/product authority; PO owns value/backlog | Developers, legal/security specialists when needed |
| Cross-product API/service contracts | Service owners & org authorities | Consuming product teams |
| Mandatory safety/legal gates | Authorized organizational/regulatory roles | PO, Developers, operations |
| Release choices and rollout scope | Per org release policy and authority | PO, Developers, ops, required controls |

This is a **practical responsibility map**, adding zero new Scrum accountabilities. PO does not approve every class/commit; Developers do not rewrite business priorities; Scrum Master does not become a task-assigning boss.

### 13.2. Cross-Product Dependencies Cannot Be Solved by One Product's PO

Suppose the enrollment Product Team needs a new API from **Developer Platform** serving five products. As an independent product/service, Platform maintains its own backlog, owners, and operational policies.

Useful service agreements define:

- Goal for using the service and user impact.
- Contracts and compatible change rules.
- Priority tier, service expectations, intake path.
- Conflict-resolution decision owner.
- Fallbacks when prerequisites slip.
- Verification and incident reporting.

Never assume the learner-product PO can hijack all platform priorities just for their Sprint Goal.

### 13.3. Alignment Cadence Follows Decision Needs

| Activity | Decision Question | When Useful |
|---|---|---|
| **Multi-party refinement** | What PBI behaviors, dependencies, ACs remain unclear? | Before pulling risky PBIs |
| **Sprint Planning** (Scrum) | Why Sprint valuable, what can be Done, how? | Start of each Sprint |
| **Daily Scrum** (Scrum) | Progress toward Sprint Goal; daily plan tweaks? | Every workday, 15 min |
| **Brief dependency sync** | What blocks, who helps, exit criteria? | When real cross-team links exist |
| **CI / Integration feedback** | Do contracts, tests, and data pass? | Frequently per change |
| **Sprint Review** (Scrum) | What does Increment show; backlog updates? | End of Sprint |
| **Retrospective** (Scrum) | How to improve process/quality? | End of Sprint |
| **Service review** | How are WIP/age/SLE and service quality? | Per Kanban flow policy |

Not every row demands a separate recurring meeting. Short decision records, contract tests, or direct chats often **cut wait time** better than crowded daily syncs.

### 13.4. When a Blocker Requires Escalation

Escalation is not "dumping work on bosses," but routing a decision **to the right authority**:

1. Which PBI and goal are impacted?
2. Which specific condition stays unmet?
3. What unblocking steps has the team already tried?
4. Is the decision about permissions, contracts, budget, risk, or priority?
5. What options and trade-offs exist?
6. Absent a decision, what will the team do to uphold quality?

Example:

> "ENG-01 is blocked on CI pipeline permissions owned by platform. To integrate entitlement safely, ENR-01 already runs mandatory checks in current workflows; reusable fixtures may slip. We need the platform owner to confirm self-service permissions/policy. If unresolved by our check milestone, we keep ENR-01's DoD intact and move ENG-01 back to the Product Backlog for later priority."

This presents an **evidence-backed choice**, not merely "blocked."

### 13.5. Separating Start Date, Done Date, and Decision Milestones

A PBI can:

- Start once contracts clear.
- Finish when DoD and evidence pass.
- Release when policy permits.
- Have outcomes evaluated once users gain enough usage window.

Contractual release deadlines do not automatically validate all product hypotheses. Sprint ends are not mandatory release dates. **Good plans separate these milestones** to avoid vague promises.

### 13.6. Dealing with Mandatory Deadlines

Suppose September 1 cohort kickoff requires enrollment support for a specific group.

The team must:

1. Verify **minimum obligations**, mandatory cases, and guardrails.
2. Order high-value and high-risk slices early.
3. Build Increments and verify early instead of waiting until final week.
4. Forecast from data and assumptions, exposing unverified dependencies.
5. Trim scope **where permitted**; never waive legal/contract duties.
6. When scope cannot shrink, escalate capacity, time, option trade-offs to proper authorities.

Never promise simultaneously **fixed date, fixed full scope, fixed resources, unchanged risk, and absolute quality** without basis. Agile manages uncertainty—it never turns fantasy into certainty.

### 13.7. Planned vs. Urgent Work Needs Clear Policy

Teams can define:

- **Product slices:** serving Sprint Goal or Product Goal.
- **Production incidents:** handled per severity and incident process.
- **Support / routine requests:** per service policy and WIP.
- **Technical improvements:** ordered by risk and Increment capability.

When urgent incidents consume capacity, never "hide" spent effort. **Log forecast and goal impacts**, and inspect routing/on-call design if disruptions recur.

## 14. Twenty Short-Horizon Planning Anti-Patterns

### 14.1. "Five People, Ten Days Means 50 Days for PBIs"

**Why wrong:** ignores leave, on-call, duties, and skills.

**Fix:** compute non-overlapping gross/net capacity; inspect skills and dependencies; reforecast when conditions shift.

### 14.2. "One Story Point Equals Fixed Hours"

**Why wrong:** turns relative sizing into exact physical units.

**Fix:** keep points internal/bounded or forecast via flow data; never mandate point-to-hour KPI conversions.

### 14.3. "Total Effort Below Capacity Means Guaranteed Done"

**Why wrong:** ignores sequencing, specialties, environments, data, and variance.

**Fix:** map dependencies, spot skill bottlenecks and DoD, use grounded scenarios/buffers.

### 14.4. "More Granular Estimates Mean Certain Futures"

**Why wrong:** adding decimal places never cures missing API or demand knowledge.

**Fix:** slice, verify contracts/discovery, use ranges, update assumptions.

### 14.5. "Keep Everyone 100% Utilized"

**Why wrong:** spikes WIP and queues; nobody helps finish near-Done items.

**Fix:** limit WIP, prioritize finishing, keep slack for risk.

### 14.6. "Finish UI Tasks Now, Test Next Sprint"

**Why wrong:** calls Code Complete an Increment Done despite failing DoD.

**Fix:** slice vertically, integrate and test early by risk; keep DoD inside every slice.

### 14.7. "Every PBI Is Locked Day One of the Sprint"

**Why wrong:** confuses selected PBIs with the Sprint Backlog's true commitment.

**Fix:** Sprint Goal is the commitment; Developers adapt plans and negotiate scope with PO as they learn without cutting quality.

### 14.8. "Anything Goes Because Agile Is Flexible"

**Why wrong:** destroys Sprint Goal focus; loudest voice hijacks backlog.

**Fix:** protect goal focus, priority authority, and urgent-work policies.

### 14.9. "Adding Person-Days Solves Missing External APIs"

**Why wrong:** internal effort cannot conjure vendor deliverables.

**Fix:** verify contracts/sandboxes, pick independent items, timeboxed spikes, escalate.

### 14.10. "Green Mocks Mean Real Payments Are Done"

**Why wrong:** stubs never prove live transaction integration.

**Fix:** use mocks strictly for bounded learning; verify against real targets before Done/release.

### 14.11. "Hide Blocked Items Outside WIP to Pretty Up Flow"

**Why wrong:** masks in-boundary queues and pulls too much new work.

**Fix:** track blocked inside Definition of Workflow, watch age/owners, clear impediments.

### 14.12. "Four Closed Subtasks Equal Four PBIs"

**Why wrong:** alters measurement units to fake higher throughput.

**Fix:** enforce metric contracts, consistent item types, no double-counting parent/subtasks.

### 14.13. "Fast Done PBIs Mean the Whole System Is Fast"

**Why wrong:** survivorship bias ignoring stuck old WIP items.

**Fix:** inspect WIP, age, cycle time, blocked items, DoD within identical boundaries.

### 14.14. "Writing 80% Makes a Forecast Probabilistic"

**Why wrong:** percentages lacking historical data, correlations, and windows.

**Fix:** distinguish scenarios from probabilistic forecasts; publish probabilities only with valid data and limits.

### 14.15. "All Risks Are Independent"

**Why wrong:** many PBIs share one environment, specialist, or vendor.

**Fix:** inspect shared dependency graphs, correlated delays, and bottleneck-relief options.

### 14.16. "Retrospective Just Demands Better Estimates"

**Why wrong:** real drags may be DoD, CI, dependencies, or permissions.

**Fix:** inspect data; pick one owned, verifiable improvement instead of lecturing people on guessing better.

### 14.17. "Sprint Review Is a Release-Approval Gate"

**Why wrong:** confuses outcome inspection/adaptation with deployment approval, delaying feedback.

**Fix:** separate DoD Increments, policy-governed releases, and observed outcomes.

### 14.18. "PO Alone Owns Value; QA Alone Owns Quality"

**Why wrong:** breaks collaboration and Developers' accountability for Increments.

**Fix:** PO owns value/Backlog; Developers own DoD Increments, with specialists aiding clarity and verification.

### 14.19. "Adding Scrum Events Automatically Solves Dependencies"

**Why wrong:** meetings cannot replace decision rights, environments, contracts, or clean boundaries.

**Fix:** fix owners, exit criteria, API contracts, CI, self-service; meetings are only tools.

### 14.20. "One Good Sprint Proves the New Process Boosted Productivity"

**Why wrong:** work mix, staffing, tracking, and environments likely shifted together.

**Fix:** observe multiple consistent cycles, quality/outcomes, and confounders; state measured conclusions modestly.

## 15. Historical Data Forecasting: Useful, Never Prophecy

Alongside capacity and effort ranges, teams can use **throughput and cycle time** when workflows, item types, and Definition of Done remain sufficiently stable. The aim is not guaranteeing ship dates, but adding an **empirical check on scope choices**.

### 15.1. Eight-Week Throughput Example

Suppose one team finishes DoD-compliant PBIs across recent weeks:

| Week | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| PBI Throughput | 3 | 2 | 4 | 3 | 5 | 2 | 3 | 4 |

Total **26 PBIs / 8 weeks**, average:

\[
\bar{T}=\frac{3+2+4+3+5+2+3+4}{8}
=\frac{26}{8}=3.25\ \text{PBIs/week}
\]

3.25 **does not mean** every week guarantees 3.25 PBIs or one PBI takes 0.31 weeks. It is an **average across a small sample**, requiring consistent work types and definitions.

### 15.2. Historical Two-Week Windows Reveal Variance

Non-overlapping two-week pairs:

| Two-Week Window | Done PBIs |
|---|---:|
| Weeks 1–2 | 3 + 2 = **5** |
| Weeks 3–4 | 4 + 3 = **7** |
| Weeks 5–6 | 5 + 2 = **7** |
| Weeks 7–8 | 3 + 4 = **7** |

In these **four historical windows**, observed throughput ranged **5, 7, 7, 7 PBIs / 2 weeks**. That **does not guarantee** the next cycle stays 5–7—especially if PBIs get harder or incidents strike.

If the team must deliver **one unique high-risk integration PBI**, item counts from four weeks of minor bugs **offer poor prediction** for it. Separate work classes or gather supplementary evidence.

### 15.3. Item-Count Forecasts Need Conditions

A strong forecast statement:

> "Across recent two-week windows, the team completed 5–7 similarly defined PBIs. For a backlog of comparably sized items without major capacity/dependency shifts and unchanged DoD, history suggests that range is plausible—**not a commitment**. For ENR-03 awaiting an unready vendor, this history does not resolve external gates."

Never drop **"assuming..."** just to print a crisp single number for reports.

### 15.4. Monte Carlo Simulation Helps When Data Is Sufficient

An advanced option simulates many throughput/cycle-time draws from historical samples to estimate completion distributions.

Conceptual steps:

1. Maintain **consistent work-item units and workflow**.
2. Gather historical throughput across fitting intervals, checking missing/skewed data.
3. Assess **work mix and relative stability** against upcoming backlog.
4. Repeatedly resample/generate scenarios under explicit assumptions.
5. Compute distributions for items Done by a date or time to finish a set.
6. Test sensitivity to throughput dips, delayed dependencies, capacity shifts.
7. Present outputs alongside **assumptions, data sources, quality guardrails, and unmodeled risks**.

**Never fabricate 85% or 95% confidence without running a model on sound data.** Coupled items, rare big disruptions, and shifting PBI sizes break naive sampling. Thousands of iterations still mislead if source data isn't representative.

### 15.5. Cross-Check Capacity Forecasts Against Flow Forecasts

| Capacity / Effort View | Flow / Historical View | Synthesis Question |
|---|---|---|
| 33 available person-days | 5–7 Done PBIs / 2 weeks historically | Are work items and DoD comparable? |
| ENR-01 needs 10–15 effort | Cycle time may include contract waits | Which dependencies stretch duration? |
| Lan has only 6 available days | Items block on entitlement reviews | Is there a specialist bottleneck? |
| Reasonable incident buffer | WIP and work item age rising | Is the team starting too much? |
| CI upgrades take effort this week | Cycle time/quality may improve next cycle | What mechanism & evidence back tech investment? |

When both views clash, **investigate assumptions** instead of picking whichever makes the plan look prettier. Low capacity with high past throughput might mean smaller past items; high capacity with low throughput might signal dependencies or tighter DoD.

### 15.6. Responsible Forecasting Rules

- Always state **item type, Definition of Done, start/end, period, and source data**.
- Include unfinished items; never cherry-pick fast ones.
- Never lump small bugs with big migrations without checking representativeness.
- Log staff, provider, environment, and org changes.
- Never weaponize estimates or forecasts as personal KPIs.
- Keep quality and user permissions as guardrails.
- State only the certainty real data supports, nothing higher.
- Use forecasts to **adjust scope/order and reduce risk**, not override PO or Developers.

## 16. Direct-Use Templates for Short-Horizon Planning

These templates are **practice aids**, not mandatory new Scrum or Kanban artifacts. Condense or embed them inside existing Product Backlogs, Sprint Backlogs, and service boards.

### 16.1. Short-Horizon Planning Canvas

~~~text
PRODUCT / SERVICE:
  [Users, boundaries, value]

SHORT-HORIZON GOAL:
  [Sprint Goal / service outcome, why valuable]

OUTCOME / QUALITY:
  [User outcome, DoD, guardrails]

HORIZON:
  [Sprint / weeks / check milestone]

CAPACITY:
  Gross:
  Known leave/support/other:
  Net:
  Skill bottlenecks:
  Important uncertainty:

SELECTED WORK / OPTIONS:
  Core:
  Valuable but adjustable:
  Not selected and why:

DEPENDENCIES:
  [Owner, contract, ready condition, impact]

RISK SCENARIOS:
  [Base, incident, vendor delay, quality discovery]

WORKFLOW & WIP:
  [Started, Finished, policies, blocked]

FEEDBACK:
  [Review, user feedback, service signals]

TRIGGERS TO REPLAN:
  [When and who can decide]

UNKNOWNS:
  [What has not been verified]
~~~

### 16.2. Non-Double-Counting Capacity Sheet

| Person / Function | Calendar Days | Leave | Support | Other Duties Outside PBIs | Capacity for PBIs | Skills / Bottleneck |
|---|---:|---:|---:|---:|---:|---|
| A | | | | | | |
| B | | | | | | |
| C | | | | | | |
| **Total** | | | | | | |

Check questions:

1. Are entries **calendar hours/days** or person-days? Consistent units?
2. Are support duties already counted in any PBI effort?
3. Where are Scrum events, CI maintenance, testing, and pairing budgeted?
4. Who holds essential permissions/skills, and can knowledge be shared?
5. Does capacity update when incidents or unplanned leave hit?
6. Is this sheet pressuring people into hourly logging or cutting learning/quality time?

If the last answer is yes, **fix how the sheet is used**, not the math.

### 16.3. Dependency Card

~~~text
DEP ID:
  [Unique name, linked PBI]

VALUE / GOAL AFFECTED:
  [Sprint Goal, PBI, user impact]

NEEDED FROM:
  [Service/team/person with authority]

REQUIRED BEHAVIOR:
  [Contract, API, data, decision, permission]

READY WHEN:
  [Verifiable condition]

CURRENT EVIDENCE:
  [What exists vs. missing]

OWNER FOR NEXT STEP:
  [Concrete contact, review date if any]

IF DELAYED:
  [Alternative slice, spike, escalation, scope change]

QUALITY / SECURITY IMPACT:
  [Tests, authz, privacy, policy]
~~~

Close a Dependency Card **once conditions truly pass**, not merely upon a promise email.

### 16.4. Estimate & Assumption Card

~~~text
PBI:
  [Behavior / outcome]

EFFORT ESTIMATE:
  [Range and unit, if used]

ASSUMED IN SCOPE:
  [Code, tests, integration, data, DoD review]

OUT OF SCOPE:
  [Avoid double counting, yet keep DoD intact]

UNKNOWNS:
  [Product, technical, dependency, operational]

SKILL BOTTLENECK:
  [Who/what capability is needed to support]

DATA CONFIDENCE:
  [Comparable history vs. team judgment]

SPLITTING OPTIONS:
  [Valuable vertical slices]

CHECKPOINT:
  [When new info triggers re-estimation]
~~~

Tiny routine PBIs need not fill this out. **High-dependency, hard-to-split, high-risk** items benefit most.

### 16.5. Scenario Decision Table

| Scenario | Trigger Condition | Capacity / Dependency | What Stays Protected | Adjustable Scope | Decision Authority |
|---|---|---|---|---|---|
| Baseline | Main assumptions hold | Net per data | Sprint Goal, DoD | Expand if capacity opens | Developers + PO per accountability |
| Incident | High-priority outage | Capacity drops | Harm containment, quality | Defer non-essential work | Incident owner, Developers, PO |
| Vendor delay | Sandbox/contract missing | Dependent item cannot finish | Never fake Done | Independent slice / spike | PO & Developers, vendor owner |
| Quality risk | Security test fails | Needs extra fix/verify | DoD and permissions | Defer optional features | Developers, PO, guardrail role |
| User feedback | Hypothesis disproven | Value/order shifts | Outcome/quality | Negotiate scope or goal per rules | PO, Scrum Team |

Never present scenarios as **only one can happen at a time**. Incidents and vendor delays can strike simultaneously.

### 16.6. Mid-Sprint Reforecast Card

~~~text
AS-OF:
  [Update timestamp]

CURRENT SPRINT GOAL:
  [Goal—still valuable?]

DONE AT DoD:
  [Items, build/test evidence]

ACTIVE WIP / AGE:
  [Unfinished items, blocker owners]

REMAINING CAPACITY:
  [From today + skills; never initial gross]

CHANGED ASSUMPTIONS:
  [Incident, vendor, environment, product feedback]

OPTIONS:
  [A: protect core & finish DoD
   B: negotiate scope
   C: escalate, ...]

TRADE-OFFS:
  [Value, quality, time, dependency]

DECISION & OWNER:
  [Who holds authority and what was agreed]

NEXT CHECK:
  [Point bringing fresh evidence]
~~~

### 16.7. Sprint Review / Service Review Evidence

~~~text
GOAL:
  [Product Goal, Sprint Goal, or service outcome]

COMPLETED WITH EVIDENCE:
  [Increments meeting DoD / Finished service items per policy]

NOT COMPLETED:
  [WIP, age, blocked, risks]

USER / SERVICE FEEDBACK:
  [Observations, segments, methods, limits]

QUALITY:
  [Tests, incidents, open risks]

FLOW:
  [Metric names, units, start/end, window]

WHAT CHANGED OUR ASSUMPTIONS:
  [Product, dependency, capacity, environment]

NEXT PRIORITY / IMPROVEMENT:
  [Decision and accountable owner]
~~~

### 16.8. Retrospective Experiment Card

~~~text
PROBLEM OBSERVED:
  [Example: PBIs waiting on test identities > 5 days]

EVIDENCE:
  [Age, test failures, dependency, user impact]

HYPOTHESIS:
  [If self-service fixtures exist, waits & integration bugs fall]

ONE SMALL CHANGE:
  [Specific experiment for one or two cycles]

GUARDRAILS:
  [DoD, security, privacy, release safety]

MEASURE:
  [Work item age, errors, time to Done, quality]

OTHER POSSIBLE CAUSES:
  [Work mix, staffing, vendor, CI]

REVIEW:
  [Keep, adjust, expand, stop]
~~~

### 16.9. Conditional Plan Announcement

**Overly rigid announcement:**

> "This Sprint five people have 50 person-days, will finish 40 person-days of work, and deliver every item by the end of week two."

**More useful announcement:**

> "Our Sprint Goal is enabling eligible learners to enroll in a free course and open lesson 1 on an Increment meeting DoD. After known commitments, Developers have roughly 33 available person-days, with key risks around the entitlement contract and test environment. We are prioritizing ENR-01, necessary error handling, and scoped CI improvements—leaving ENR-03 out of the Sprint Goal while its sandbox stays unready. If incidents cut capacity or tests catch permission bugs, we will update plans, negotiate extended scope, and hold DoD intact. Sprint Review will use real Increments and feedback to adjust the Product Backlog."

The second version creates **transparency and sound decision-making** instead of brittle math promises.

## 17. 120-Minute Workshop: Planning, Facing Turbulence, and Adapting

This workshop runs on hypothetical data for the learning platform. **It is not a mandatory Scrum event** and does not replace real Sprint Planning. Facilitators can adjust roles or times by participant level.

### 17.1. Inputs for Study Groups

**Product Goal:**

> Eligible learners self-enroll and open lesson 1 with accurate data and permissions across supported flows.

**Sprint length:** 10 working days.

**Staffing:** 5 Developers, 50 gross person-days. Leave 4, known support 6, non-overlapping other duties 7, leaving **33 person-days**.

**Backlog:**

| PBI | Effort Range | Value | Key Dependency |
|---|---:|---|---|
| ENR-01 | 10–15 | Free enrollment and lesson 1 | Entitlement, integration identities |
| ENR-02 | 6–10 | Clear invalid-state handling | Error UX/AC |
| ENG-01 | 4–7 | Reusable contract fixtures | Pipeline permissions |
| ENR-03 | 9–18 | New payment provider | Unconfirmed sandbox |
| ANL-01 | 3–6 | Track lesson-1 entry events | Metric contract, privacy |
| OPS-01 | 5–11 | Broad pipeline optimization | Platform owner & priority |

**Guardrails:** no false permissions, no learner data leaks, never mark PBIs Done short of DoD, never treat vendor mocks as real payment confirmation.

### 17.2. Group Roles

- **Product Owner:** explains value, orders Product Backlog, clarifies trade-offs.
- **Developers API/data:** assesses entitlement, contracts, data sources, skills.
- **Developers UI/UX:** assesses user experience and error states.
- **Developers quality/integration:** assesses DoD, test environments, test evidence.
- **Facilitator / Scrum Master:** protects timebox, fosters inspect/adapt, clarifies impediments.
- **Observer / stakeholder:** brings user needs or external risks without injecting tasks into Sprint Backlog.

One person may play multiple roles in the workshop, while keeping **formal Scrum accountabilities clear** when analyzing real practice.

### 17.3. Workshop Schedule

| Minutes | Activity | Output to Produce |
|---|---|---|
| **0–10** | Review inputs and set Product Goal/guardrails | One value goal statement and top risks |
| **10–25** | Compute net capacity; log non-overlapping assumptions | Capacity sheet + skill bottlenecks |
| **25–40** | Analyze dependencies and Ready criteria | Dependency map with owners |
| **40–55** | Inspect effort ranges, slice, pick goal | Sprint Goal and reasoned PBIs |
| **55–70** | Plan test/CI/DoD for core slice | Illustrative Sprint Backlog |
| **70–85** | Draw event cards; reforecast | Updated scenario and trade-offs |
| **85–100** | Apply WIP limits, simulate Daily & blocked items | One decision helping items reach Done |
| **100–110** | Simulate Sprint Review / Retrospective | Evidence and one small improvement |
| **110–120** | Present and critique conclusions | Decision record and open risks |

### 17.4. Turbulence Event Cards

**Card A — Incident:**

> Day 5 brings a critical incident costing six extra person-days beyond budgeted support.

Update cycle capacity from **33 down to 27 person-days**. Specify which scope stays protected, what adjusts, and who decides.

**Card B — Vendor Uncertainty:**

> Provider says sandbox "may arrive late next week," with no contract or test data yet.

May the team pull ENR-03 into the Sprint Goal? What Ready evidence must exist before promising a real Increment?

**Card C — Security Failure:**

> API authz test reveals learner B can read learner A's study rights.

Can the PBI be called Done if UI runs nicely? How should the team handle and expose the risk?

**Card D — Learner Data:**

> Interviewed learners say the main issue isn't the "Open Lesson" button, but missing entitlements post-enrollment.

Should the PO alter priorities? How should the team adjust in-Sprint while keeping the Sprint Goal?

**Card E — Specialist Absence:**

> Lan needs two extra days off next week; nobody else independently reviews entitlement contracts yet.

Does the 33-day plan hold? Propose pairing, scope trimming, or safe specialist backup.

**Card F — Changed Definition of Done:**

> Previously "Done" meant code merged. Starting this Sprint it requires integration and authorization evidence.

Can raw before–after throughput/cycle time be compared directly? Why or why not?

### 17.5. Required Group Deliverables

1. **A sound Product Goal and Sprint Goal** with verification criteria.
2. **Net capacity table** highlighting skill limits and zero double-counting.
3. **PBI selection table:** why core was chosen, what stayed out.
4. **Dependency graph/card** with owners and Ready criteria.
5. **Scope-fitting DoD** and three acceptance examples, including one error/permission case.
6. **A reforecast** post-event card showing keep/adjust scope options.
7. **Four evidence layers:** goal progress, Increment/quality, flow, outcome.
8. **One Retrospective experiment** with verification design.

No need to build actual repos or live CI pipelines during a workshop lacking tech infra. Yet solutions must prove **understanding of real-product verification**, not merely slides saying "done."

### 17.6. Grading Rubric

| Criterion | Needs Work | Meets | Strong |
|---|---|---|---|
| **Goal** | Ticket/point list only | Clear product outcome | Links Product Goal/Sprint Goal to DoD and outcomes |
| **Capacity** | Headcount × calendar | Accurate, consistent deductions | Accounts for skill bottlenecks, uncertainty, updates |
| **Dependencies** | Just "waiting on other team" | Owner, criteria, impact | Contracts, dependency-cutting options, triggers |
| **Estimation** | Single fixed number | Range with assumptions | Grasps effort vs. elapsed and shared risks |
| **Work Selection** | Stuffs capacity | Picks valuable slice | Core/adjustable split, protects DoD when capacity falls |
| **Tech / Quality** | Merged = Done | Tests/integration per DoD | Covers failure/authz, contracts, release conditions |
| **Replanning** | Forces overtime to hold numbers | Updates capacity/scope | Clear trade-offs, rights, and evidence |
| **Measurement** | Points/tickets only | Tracks WIP/age/DoD/outcome | Metric contracts and inference limits |
| **Learning** | Blames bad estimates | Concrete improvement | Hypothesis, owner, feedback, guardrails |

### 17.7. What Facilitators Watch For

Fewer selected PBIs is not automatically "better." Strong plans **justify rationale and conditions**. Watch whether learners:

- Distinguish 33 person-days from finishability.
- Spot ENR-03 is blocked despite spare capacity.
- Recognize ENR-01 cannot be Done while authz tests fail.
- Report Sprint Goal unmet honestly if real evidence falls short.
- Know Scrum never demands burning 100% capacity or closing every selected PBI.
- Use feedback to adapt plans without sacrificing quality.

### 17.8. An Acceptable Workshop Solution

**Proposal:**

- Focus Sprint Goal on ENR-01 as a user-facing slice.
- Take essential ENR-02 error handling; treat reusable ENG-01 as adjustable once mandatory checks are safe.
- Exclude ENR-03 until sandbox/contract are testable.
- Resolve DEP-01/02 in the first half of the Sprint.
- Keep WIP low so ENR-01 hits DoD before pulling extra PBIs.
- When incidents cut capacity, negotiate scope with PO; never drop permission checks.
- Inspect real Increments with stakeholders and track outcomes over an adequate cohort window.

**Condition:** if free flows bring no value to real product users, **swap the core slice** instead of clinging to an artificial example. That proves learners anchor planning in **real product value**.

## 18. Practice Exercises

### Exercise A — Calculating Net Capacity Without Double Counting

A team has four Developers, each with 10 working days. Total leave is 3 days, production support 5 days, non-PBI ops duties 4 days, and mandatory training 2 days. Items **do not overlap**, and PBI work is estimated separately.

**Task:** calculate gross capacity and net capacity for PBI scope. Can net capacity promise completing any work below that effort?

<details>
<summary>Suggested Answer</summary>

Gross capacity: \(4\times10=40\) person-days. Total deductions: \(3+5+4+2=14\), net capacity \(40-14=26\) person-days. This reflects time capacity under stated assumptions, **not a completion guarantee**: skills, sequencing, environments, DoD, and uncertainty still govern outcomes. If any item is already inside PBI estimates, remove it from deductions to avoid double counting.

</details>

### Exercise B — Capacity Exceeds Effort Yet Work Still Slips

Team has 33 person-days. Three PBIs have typical efforts of 15, 9, and 7 person-days; all three require entitlement review from one Developer with only 5 available days, totaling 8 projected review days.

**Task:** can all three be safely locked as Done? Propose two ways to ease the bottleneck.

<details>
<summary>Suggested Answer</summary>

Typical effort sum \(15+9+7=31\) is below 33, yet three PBIs demand **8 review days** from **5 days** of specialist availability—making the plan infeasible as-is. Options: slice/reduce contract churn via contract tests, pair to enable qualified second reviewers, or re-order/trim PBI count. Keep verification accountability and guardrails intact; never expect unqualified people to approve security solo without support.

</details>

### Exercise C — Are Story Points Work Hours?

Last Sprint the team completed 28 story points across 40 available person-days. This Sprint has 30 person-days. A manager demands committing 21 points because \(28/40\times30=21\).

**Task:** explain the flaw and how to build a better forecast.

<details>
<summary>Suggested Answer</summary>

Math yields 21, yet story points are relative sizing conventions lacking fixed conversion to person-days. Work mix, PBI sizes, dependencies, and DoD shift. Historical velocity of the **same team** offers a bounded signal; inspect net capacity, skills, PBI readiness, flow/WIP, and DoD rather than enforcing 21 points as a promise.

</details>

### Exercise D — Effort vs. Elapsed Time

A PBI takes three Developer work days, plus four calendar days waiting for partner sandbox credentials and two calendar days for integration/verification. Assume intervals **run sequentially without overlap** in calendar days.

**Task:** why shouldn't the PBI be reported as "took three days"? Compute total elapsed time under assumptions.

<details>
<summary>Suggested Answer</summary>

If one Developer works three consecutive calendar days, then waits four, then verifies two, illustrative elapsed time is **9 calendar days**. Three measures active work effort only, omitting queues/verification. On real data, measure **Finished − Started timestamps**, as steps can overlap, work hours may not match calendar days, and cutoffs vary.

</details>

### Exercise E — Incident Cuts Capacity

Baseline capacity of 33 person-days already subtracted six days of planned support. A new incident consumes eight extra person-days beyond plan.

**Task:** what is updated total-period capacity? What should change and what must stay intact?

<details>
<summary>Suggested Answer</summary>

Updated total capacity \(33-8=25\) person-days. Update **remaining capacity from the current point**, inspect Sprint Goal/DoD, WIP, dependencies, and negotiate non-essential scope with the Product Owner. Never force overtime against the original 33, never lower DoD, and never fake unfinished PBIs as Done. Handle critical incidents per security/ops policy first.

</details>

### Exercise F — Dependency Tables Need Conditions

ENR-03 waits on a vendor sandbox. Ticket says "Partner team will hand over soon" with no API contract, test data, or tracker.

**Task:** rewrite as a dependency with owner, Ready criteria, and fallback.

<details>
<summary>Suggested Answer</summary>

Example: "DEP-04: ENR-03 needs vendor-confirmed sandbox version S and webhook contract covering success/pending/failed statuses, timeouts, duplicate handling, auth method, and test data. Next-step owner is the named partner liaison; Developers verify via contract/integration tests. Until ready, keep ENR-03 out of Sprint Goal conditions; run bounded discovery/spike or pick independent PBIs. Record revisit date and Product Goal impact." A promised date **never replaces Ready evidence**.

</details>

### Exercise G — Counting WIP When Blocked Is a State vs. Label

A workflow has 2 items in Progress, 3 in Verification, and 1 Blocked. In case one, Blocked is a **distinct** item from the two columns; in case two, Blocked is merely a label on one item already in Verification.

**Task:** compute WIP in each case.

<details>
<summary>Suggested Answer</summary>

If Blocked is a separate item inside the boundary, WIP \(2+3+1=6\). If Blocked is just a label on one of the three Verification items, WIP \(2+3=5\) without double-counting. Items Started and unfinished never drop out of WIP simply because they await dependencies.

</details>

### Exercise H — Done Cycle Time vs. Unfinished Item Age

Four Done PBIs have cycle times **3, 5, 6, 8 calendar days**. Two unfinished PBIs have work item ages **14 and 19 days**.

**Task:** calculate median cycle time of the four Done items and write an accurate conclusion.

<details>
<summary>Suggested Answer</summary>

Median \(=(5+6)/2=5.5\) calendar days. Conclusion: "In the sample of four Done PBIs, median cycle time is 5.5 days; two active PBIs aged 14 and 19 days require inspecting dependencies, blockers, and DoD. We cannot conclude the whole workflow now takes only 5.5 days." This avoids survivorship bias dropping stalled hard work.

</details>

### Exercise I — How Does Scrum Select Workload?

At Sprint Planning, the Product Owner hands over 12 PBIs and demands Developers sign a Done commitment for all 12 because "Product Backlog order is set."

**Task:** per Scrum Guide 2020, who decides selected volume, what is the Sprint Backlog's commitment, and how do teams handle new learnings?

<details>
<summary>Suggested Answer</summary>

Product Owner owns Product Backlog and maximizing value; **Developers select the amount of work** forecastable for the Sprint in conversation with the PO, weighing capacity and experience. **Sprint Goal** is the commitment of the Sprint Backlog. As insights arrive, Developers adapt plans and negotiate/clarify scope with the PO without endangering the Sprint Goal or lowering quality. No rule forces committing every presented PBI.

</details>

### Exercise J — Spare Capacity Without Sandbox

Late in week one, Developers have spare days. Payment PBI ENR-03 tops the wish list, yet sandbox and webhook contract remain missing.

**Task:** should the team pull it just because capacity is free? Propose two value-creating or risk-reducing alternatives without faking Done.

<details>
<summary>Suggested Answer</summary>

Do not pull ENR-03 promising Done when mandatory prerequisites lack. You can (1) run a bounded spike verifying auth, statuses, and contract docs—labeling output strictly learning; (2) pull an independent slice like honest PENDING states, entitlement rules, or test-environment upgrades if product priority and DoD align. PO sets order; Developers judge feasibility; chase partner with named owner and Ready gates.

</details>

### Exercise K — Three-Point Estimate Is Not a Promise

An item has optimistic 4 person-days, most likely 7, pessimistic 16.

**Task:** compute PERT heuristic \((O+4M+P)/6\). Can we guarantee completion in that exact figure?

<details>
<summary>Suggested Answer</summary>

\[
E=\frac{4+4(7)+16}{6}=\frac{48}{6}=8\ \text{person-days}
\]

This is an **effort estimate from an illustrative formula**, not a guarantee of finishing in eight calendar or exact person-days. Account for dependencies, technical sequence, skill constraints, DoD, distributions, and real variance. Unbacked three-point guesses never conjure hard probabilities.

</details>

### Exercise L — Prioritizing One Slice vs. Multiple Tasks

Team has UI-01, API-01, DB-01, and QA-01, each tiny. A manager demands all four move Done, even though learners still cannot open lesson 1.

**Task:** propose at least one vertical-slice PBI and minimal acceptance conditions.

<details>
<summary>Suggested Answer</summary>

Example PBI: "Eligible learners enroll in a free course and open lesson 1 in one end-to-end journey." Acceptance conditions: save valid enrollment, grant rule-compliant entitlement, open lesson 1 properly, deny unauthorized users, handle duplicate submits cleanly, display honest status. UI/API/DB/tests are implementation tasks, not standalone Increments. Verify full DoD on an integrated build.

</details>

### Exercise M — Using Historical Throughput Cautiously

Eight recent weeks had throughput **3, 2, 4, 3, 5, 2, 3, 4 PBIs** under consistent definitions, yet next Sprint includes a major data migration with zero historical precedent.

**Task:** compute weekly average throughput. Why shouldn't the migration be forecast using that average?

<details>
<summary>Suggested Answer</summary>

Total \(3+2+4+3+5+2+3+4=26\), average \(26/8=3.25\) PBIs/week. History reflects past work mixes, not an unprecedented migration carrying distinct data risks and dependencies. Separate item types, inspect DoD, spike/validate the migration, or forecast separately with explicit assumptions—never claim "definitely 6.5 PBIs Done in two weeks."

</details>

### Exercise N — Scenarios Can Occur Simultaneously

A plan lists three scenarios: A baseline, B six-day incident, C sandbox delay blocking ENR-03. Someone assigns A 70%, B 20%, C 10% and concludes only one can happen.

**Task:** explain the modeling flaw and propose proper scenario framing.

<details>
<summary>Suggested Answer</summary>

Incidents and sandbox delays **can happen together**, so A/B/C are not mutually exclusive. 70/20/10 percentages lack data basis. Model independent or correlated events conditionally with triggers and impacts: capacity can drop to 27 while ENR-03 simultaneously stalls on sandbox. Build probabilistic models only with trusted data and clear assumptions; meanwhile use conditional scenarios to pick scope and fallbacks.

</details>

### Exercise O — Outcome Cohort Lacking Observation Time

Out of 100 valid enrollments **observed a full 24 hours**, 80 opened lesson 1 within 24h. Another 20 brand-new enrollments haven't reached 24 hours yet; outcomes unknown.

**Task:** compute rate on the mature cohort. Why omit the 20 new ones instead of counting them as failures?

<details>
<summary>Suggested Answer</summary>

Mature-cohort rate is \(80/100\times100\%=80\%\). Dividing by 120 yields a distorted \(80/120\approx66.67\%\), conflating incomplete observation with failure. Keep cohort rules, cutoffs, units, and tracking consistent, inspecting those 20 once their 24h window closes. Never drop true failures to pad rates either.

</details>

### Exercise P — Has a PBI Met Done?

ENR-01 integrated UI/API and lets learner A open lesson 1, yet testing account B reveals B can fetch A's entitlement data. The PO wants to mark Done anyway and fix security later.

**Task:** recommend the right DoD and planning decision.

<details>
<summary>Suggested Answer</summary>

ENR-01 cannot meet DoD with an unresolved critical authorization defect breaching quality/guardrails. Developers coordinate fixes, retest on proper builds, and expose impact; PO may adjust non-essential order/scope yet cannot waive mandatory security controls to push tickets Done. If live in production, handle via security/incident procedures under proper authority.

</details>

### Exercise Q — Should the Sprint Be Cancelled?

A Scrum Team pursues the Sprint Goal "Free course enrollment and lesson 1 access." Mid-Sprint, the company exits free courses entirely, making the goal valueless; in a second case, an API merely proves harder than expected.

**Task:** contrast both situations and identify who holds cancellation authority per Scrum Guide.

<details>
<summary>Suggested Answer</summary>

If the Sprint Goal truly **becomes obsolete** because free courses cease existing, cancelling the Sprint is justified; the **Product Owner holds authority to cancel**. If an API simply takes longer while the goal stays valuable, Developers adapt plans and negotiate scope with the PO rather than cancelling. Never use Sprint cancellation to dodge missed Sprint Goals or cover bad estimates.

</details>

### Exercise R — Drafting an Honest Reforecast Decision

Halfway through the Sprint, one core item still needs authz tests, two stretch items aren't Done, a new incident cut capacity, and a partner hasn't supplied a sandbox. A stakeholder demands committing to all original PBIs anyway.

**Task:** write a concise update covering goal, Done evidence, capacity/dependencies, options, and guardrails.

<details>
<summary>Suggested Answer</summary>

Example:

> "Our Sprint Goal remains enabling eligible learners to enroll free and open lesson 1 on an Increment meeting DoD. Core work isn't Done yet because authz verification remains open; unfinished stretch items aren't counted complete. A new incident reduced available capacity, and the partner payment sandbox stays unready. Developers are prioritizing finishing permission verification and will coordinate with the PO on deferrable error-handling/CI extensions; ENR-03 is excluded from this cycle's delivery scope. We will update forecasts from remaining capacity and work item age at the next checkpoint. We will not drop DoD or report mocks as real integration."

The key is **stating facts and conditional decisions**, never waving initial effort numbers to force work whose conditions changed.

</details>

## 19. Self-Assessment Checklist for Responsible Short-Horizon Planning

Pick **one real Product Goal or service outcome** and answer with evidence. This checklist is neither a mandatory Agile maturity score nor a tool to reward/punish Developers. Questions uncover **weak assumptions before turning them into commitments**.

### 19.1. Value and Scope

1. Can we describe the **users and outcomes** we aim for?
2. Do we separate Product Goal, Sprint Goal, or service outcome from task lists?
3. Are key PBIs sliced into **valuable slices**?
4. Do acceptance examples cover success, error, and authorization appropriately?
5. Does the PO maintain a meaningful Product Backlog order if using Scrum?
6. Does everyone know what **must pass to call an Increment Done**?
7. Do we separate core scope from extensions without making **DoD optional**?
8. Can goals be verified via software behavior and feedback instead of ticket counts?

### 19.2. Available Capacity

9. Is gross capacity calculated clearly by period, headcount, and time unit?
10. Are leave, support, and other duties deducted properly **without double counting**?
11. Do PBI efforts include testing, integration, and work needed for DoD?
12. Is Developer capacity distinguished from PO/SM contributions?
13. Are bottleneck skills, permissions, or specialist reviews visible?
14. Do we avoid assuming person-days swap freely across specialties?
15. Do we avoid converting story points into hours/days as fixed constants?
16. Does capacity update when incidents or unplanned absences hit?
17. Is there sensible slack for historical variance instead of 100% utilization?
18. Do we separate total effort from elapsed time and waiting?

### 19.3. Dependencies and Readiness

19. Have high-value PBIs checked **business, technical, data, environment, and external dependencies**?
20. Does each dependency have a clear next-step owner?
21. Are **verifiable Ready conditions** used instead of mere calendar promises?
22. Do contracts/tests protect semantics across component boundaries?
23. Are mandatory sequential links separated from parallelizable work?
24. Are shared specialists, environments, or providers spotted across PBIs?
25. Are fallbacks ready if dependencies slip: slicing, spikes, alternate items, escalation?
26. Are **evidence limits** of mocks/spikes explicit—never called production-Done Increments?
27. Are recurring queues reduced via automation, pairing, or ownership shifts where sensible?
28. Are decisions outside team authority routed to decision-makers with trade-offs and impact?

### 19.4. Uncertainty and Forecasting

29. Do key estimates state ranges, units, and assumptions?
30. Are high-risk PBIs sliced smaller or tested upfront?
31. Are unknowns across users, tech, data, and providers visible?
32. Are capacity-drop scenarios modeled for incidents or variance?
33. Do we remember scenarios can **strike simultaneously**?
34. Do we avoid fabricating exact probabilities without reliable data?
35. Do throughput/cycle-time forecasts match work types, DoD, and periods?
36. Are clear triggers set to update forecasts when conditions shift?

### 19.5. Execution and Adaptation

37. In Scrum, is the Sprint Goal valuable and set by the Scrum Team at Planning?
38. Do Developers select workload and adapt the Sprint Backlog within their accountability?
39. Is the Sprint Goal protected while allowing scope clarification/negotiation as learning grows?
40. Do we avoid lowering DoD to hit plans?
41. Do Daily Scrums or flow reviews move items to Done instead of reading status?
42. Are WIP/blocked items visible inside bounds without double-counting or hiding?
43. Does the team prioritize finishing near-Done items before opening fresh work?
44. When incidents strike, does the team respond per policy and update capacity/plans?
45. Are unfinished work, Done Increments, released features, and observed outcomes kept distinct?
46. Do Retrospectives/service reviews pick one hypothesis-backed improvement with a checkpoint?

### 19.6. Data, Quality, and Decisions

47. Does DoD include necessary technical/security/data checks for scope?
48. Do WIP, throughput, age, and cycle time use consistent Definitions of Workflow and units?
49. Do we track **unfinished item age** to prevent survivorship bias?
50. Do we avoid comparing story points across teams or making ticket counts individual KPIs?
51. Do outcomes specify numerator, denominator, cohort, window, and cutoff?
52. Do we avoid counting immature cohorts lacking observation time as failures?
53. When comparing before–after, do we inspect shifting work mixes, DoD, capacity, environments?
54. Are open risks and data limits stated before declaring success?
55. Do plans and forecasts lead to **better user choices** while protecting quality and team learning?

If many answers stay unclear, never start by making a **more detailed plan**. Pick **one blocked PBI**, clarify its goal and Done criteria, compute capacity able to finish it, surface dependencies/risks, and trial one small step. Evidence from that trial grounds the next plan.

## 20. Summary

- **Short-horizon plans are conditional forecasts**, never ironclad promises that estimates hold and everything finishes.
- **Value precedes capacity:** user goals and DoD guide slice selection; never pull work just to fill calendars.
- **Gross capacity differs from net capacity.** Account for leave, support, non-overlapping duties, and skill/permission constraints. Five people for ten days never equals 50 interchangeable PBI days.
- **Story points are not work hours.** Use internal sizing/velocity within bounds; flow metrics require consistent Definitions of Workflow and work-item types.
- **Effort differs from elapsed time.** Queues for APIs, data, decisions, and environments dominate cycle time even when coding is fast.
- **Dependencies require readiness conditions and owners:** "API promised soon" is not a testable contract; effort buffers cannot conjure sandboxes.
- **Expose uncertainty via ranges, assumptions, scenarios, and triggers.** Never invent probabilities or assume simultaneous risks stay separate.
- **Vertical slicing and early integration tests** deliver Increments rather than unusable layer tasks. Mandatory DoD checks are never optional scope.
- **In Scrum, Sprint Goal is the Sprint Backlog commitment.** Developers select volume and adapt plans; PO owns value/backlog; SM fosters Scrum effectiveness. Scope clarifies and adapts without endangering the Sprint Goal or cutting quality.
- **Kanban manages continuous flow:** explicit policies, WIP limits, throughput, work item age, cycle time, and data-backed SLEs—also complementing Scrum.
- **Reforecasting is responsible professionalism:** when incidents cut capacity, vendors slip, or tests catch bugs, update info, negotiate scope, and keep guardrails intact instead of forcing crunch to protect stale numbers.
- **Measure goal, Increment/quality, flow, and outcomes together.** Never let ticket counts, story points, test counts, or busyness substitute for user outcomes.
- **Planning improves through learning:** Sprint Review/Retrospective or service reviews feed outcomes into new ordering, contract/CI fixes, and sharper forecast data.

When planning the next few weeks, ask:

> **"What is the most important user outcome? Given real available capacity, skills, and dependencies, which slice can meet DoD? Which assumptions break easiest, what signals trigger replanning, and who decides without trading off quality?"**

Answering with **data, clear conditions, and real Increment capability** enables responsible coordination even when the future stays uncertain.

## Guiding References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/): foundational values on working software, interactions, customer collaboration, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html): frequent delivery, sustainable pace, technical quality, and continuous improvement.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html): Sprint Planning (Why/What/How), Product Goal, Sprint Goal, Product Backlog, Sprint Backlog, Increment, DoD, and accountabilities.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/): Definition of Workflow, WIP, throughput, work item age, cycle time, and Service Level Expectation.
- [Scrum.org — The Kanban Guide for Scrum Teams](https://www.scrum.org/resources/kanban-guide-scrum-teams): complementing Scrum with Kanban flow management.
- **Daniel S. Vacanti — _Actionable Agile Metrics for Predictability_**: flow data, throughput/cycle time, work item aging, and conditional forecasting.
- **Daniel S. Vacanti — _When Will It Be Done?_**: pragmatic forecasting questions and appropriate simulation/uncertainty use.
- **Jeff Patton & Peter Economy — _User Story Mapping_**: user journeys, valuable vertical slicing, and Product Backlog ordering.
- **Kent Beck & Cynthia Andres — _Extreme Programming Explained: Embrace Change_** (2nd ed.): small changes, testing, simple design, CI, and technical feedback.
- **Kent Beck — _Test-Driven Development: By Example_**: Red–Green–Refactor loops for building and verifying behavior.
- **Gene Kim, Jez Humble, Patrick Debois & John Willis — _The DevOps Handbook_**: cutting queues, raising integration quality, and feedback across delivery streams.
- [DORA](https://dora.dev/): software delivery and reliability research; read metric definitions carefully in context.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/): specifying behavior and verification examples, distinct from executable test code.
- **Matthew Skelton & Manuel Pais — _Team Topologies: Organizing Business and Technology Teams for Fast Flow_**: team boundaries, cognitive load, dependencies, and product/platform collaboration.
- [W3C Web Accessibility Initiative](https://www.w3.org/WAI/): accessibility standards and practices for inclusive web experiences.

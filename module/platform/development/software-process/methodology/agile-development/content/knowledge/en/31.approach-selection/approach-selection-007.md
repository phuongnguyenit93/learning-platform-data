# Combining Predictive and Adaptive Planning Under Concrete Constraints

## 1. One Project, Two Seemingly Opposite Planning Needs

A training organization wants to launch an online learning platform before term start. The project has three conditions:

- **Announced term-start date:** Enrollment and lesson-opening flows must be reliable enough before that milestone.
- **Fixed budget and contract limits:** There is a list of deliverables, acceptance criteria, and designated change approvers.
- **Learner behavior is not yet fully understood:** It is unclear whether learners need confirmation emails, recommendation dashboards, or a direct link to the first lesson.

If the team details every screen, API, and task for all 12 weeks on day one and rejects all feedback, it may deliver exactly what was guessed while **learners still cannot start their course**. Conversely, if the team allows nonstop changes without tracking milestones, costs, and obligations, **the term-start date or acceptance criteria may be violated**.

So which approach should you choose?

**You do not have to pick one extreme.** You can maintain predictive planning for **what is known, critical dependencies, and mandatory commitments**, while using adaptive planning for **uncertain solutions, prioritizable scope, and hypotheses needing testing**.

Within the **Approach Selection** chapter of **AGILE_DEVELOPMENT**, this lesson guides combining planning techniques while upholding Agile principles: early feedback, incremental delivery, customer collaboration, and continuous improvement. Practices like **user stories, Product Backlog, Scrum, Kanban, XP, and workflow measurement** execute the adaptive plan; predictive planning governs constraints that cannot be ignored.

**Core principle:** *Fix what is truly mandatory, forecast what can be estimated, validate what is unknown, and change only within proper authority.*

## 2. Three Planning Approaches: Predictive, Adaptive, and Hybrid

### 2.1. Predictive Planning

**Predictive** planning typically starts by clarifying scope, deliverables, dependency chains, resources, milestones, and execution plans substantially upfront before implementation. Plans update under formal control when changes arise.

Fits better when:

- Deliverables are stable and well described.
- External dependencies follow fixed schedules and procedures.
- Hardware, infrastructure, approvals, or audits require early booking.
- Acceptance evidence must trace back to a baseline.
- Trial-and-error carries heavy cost or impact and must be evaluated beforehand.

**Strengths:** Transparent milestones, accountability, budgets, and dependencies; straightforward obligation reporting.

**Limitations:** If demand or solution assumptions prove wrong, detailed plans go stale quickly. Detailed forecasts do not manufacture certainty.

### 2.2. Adaptive Planning

**Adaptive** planning uses feedback loops and plans to the current level of knowledge. The team maintains a **clear goal**, finishes small slices, observes results, and adjusts ordering and implementation.

Fits better when:

- User demand must be validated through real usage.
- Implementation or design still has multiple viable options.
- Changes can be integrated, tested, and released incrementally.
- Experiment cost is low and course correction is relatively straightforward.
- The Product Backlog retains flexibility within authorized bounds.

**Strengths:** Early learning, avoids heavy investment in wrong solutions, delivers partial value early.

**Limitations:** Without governing milestones, costs, dependencies, and mandatory standards, a team can run many experiments yet miss a critical obligation.

### 2.3. Hybrid Planning

**Hybrid** is the intentional coordination of:

1. Planning at the **commitment, boundary, and mandatory-event layer**.
2. Incremental planning at the **solution, execution-order, and learning layer**.
3. **Decision, synchronization, and change-control mechanisms** bridging both layers.

Hybrid **is not an official Scrum framework name**, nor is there one universal recipe for every project. An organization can use monthly milestone plans, an ordered Product Backlog, two-week Sprints, Kanban for operational support, and CI/XP for engineering without inventing dozens of extra ceremonies.

| Question | Predictive | Adaptive | Well-Designed Hybrid |
|---|---|---|---|
| **Targets and obligations** | Define baseline and milestones | Define outcomes; adapt from learning | Keep real obligations; learn how to reach outcomes |
| **Detailed scope** | Defined early when info suffices | Clarified gradually by priority | Lock mandatory parts; clarify uncertain parts progressively |
| **Forecasting** | By schedule, resources, dependencies | By throughput/cycle time and real data | Cross-check empirical forecasts against milestones/budget |
| **Inspection** | At control milestones | Continuously via Increments/feedback | Frequent quality evidence serving both |
| **Change** | Change control against baseline | Backlog inspection/adaptation | Classify changes by authority; never conflate the two |
| **Primary risk** | Rigidity against new information | Drifting away from hard obligations | Creating conflicting reporting systems or heavy approval layers |

## 3. Do Not Choose via an "Agile vs. Non-Agile Project" Label

The question "should this project use Waterfall or Agile?" is usually too broad. **Different parts of the same project can carry different levels of uncertainty and constraint.**

Learning platform examples:

| Item | Nature | Planning Approach to Consider |
|---|---|---|
| Announced term-start date | Time constraint | Clear milestone plan and contingency options |
| Learner data access permissions | Mandatory safety control | Requirements, tests, authorized approvals, and evidence |
| Procuring dedicated servers | Vendor lead time and procurement | Schedule, order, and track milestones early |
| Post-enrollment experience | Uncertain demand/solution choice | Prototypes, user stories, early feedback |
| Duplicate-enrollment prevention | Business invariant and technical risk | Early technical experiments + transaction tests |
| Contractually mandated admin reports | Defined deliverable | Trace baseline, slice Done increments, check milestones |
| Personalized course recommendations | Unverified value | Test small if within scope/authority; no large commitments |
| Handling production bugs | Uneven arrivals | Kanban, urgency triage, and WIP limits |

**Choose planning by work characteristics**, not method prestige or pressure to be "100% Agile."

## 4. Two Decision Axes: Uncertainty and Constraint

A two-dimensional map helps frame decisions:

- **Uncertainty:** How well do we understand demand and solution? Can we learn from feedback?
- **Constraint:** How flexible are time, price, scope, regulations, technology, or external parties?

| | **Low / Adjustable Constraints** | **High / Hard-to-Adjust Constraints** |
|---|---|---|
| **Low Uncertainty** | Keep planning simple, deliver fast; avoid extra ceremony | Forecast and control milestones while still integrating/testing early |
| **High Uncertainty** | Experiments, discovery, adaptive backlog | **Controlled Hybrid:** clarify assumptions early, protect mandatory milestones, keep decision gates and forecasts transparent |

### 4.1. Separate Demand Uncertainty from Technical Uncertainty

**Demand uncertainty:** Do learners want emails or just in-app confirmation?

**Technical uncertainty:** Can the customer account system's API handle retries and the new permission flow?

The two require different learning tactics:

- For demand: interviews, usability tests, measuring activation, prototypes.
- For engineering: spikes, contract/integration tests, data tests, proofs of concept in permitted environments.

Without separating them, a team might build UI prototypes to fix **data consistency**, or run technical spikes to decide **user value**.

### 4.2. Look at Decision Reversibility

Editing UI copy is easy to reverse. A destructive data migration across millions of rows or signing a server purchase contract is very hard to reverse.

For hard-to-reverse decisions, invest more in **verification and evidence before committing**, even when running Scrum and delivering incrementally.

### 4.3. The Map Is a Discussion Tool, Not a Method-Picking Machine

Do not score each axis 1–5 and conclude "3.8 points = must use hybrid." Qualitative mapping surfaces assumptions; final choices must weigh people, skills, systems, trial cost, sign-off authority, and cost of failure.

## 5. Classify Constraints Before Locking the Plan

A constraint may be a **mandatory invariant**, a negotiable target, or merely an unverified assumption. Confusing the three makes plans needlessly rigid or violates non-negotiable terms.

| Constraint | Example | What to Verify |
|---|---|---|
| **External deadline** | Announced term start | Can launch happen in phases? Consequences if missed? |
| **Budget cap** | Approved total cost | Adjustable internal scope; process to request extras? |
| **Contractual scope** | Admin reports are required deliverables | Which clauses allow swaps? Who approves? |
| **Data safety and permissions** | Account A must never read B's enrollments | Mandatory checks and sign-off authorities? |
| **Technology/architecture** | Must integrate with existing account system | Real docs, APIs, environments, and access rights? |
| **Third-party vendor** | Waiting on sandbox or hardware | Lead time, delay risk, backup plans? |
| **Team capability** | Only one person holds prod migration rights | Support plan, skill transfer, appropriate controls? |
| **Product quality** | Increments must meet DoD | Quality evidence needed per slice? |
| **Business goal** | Increase learner activation | Desired outcome or rigid contractual term? |

### 5.1. Difference Between Target, Forecast, and Commitment

- **Target:** What the organization wants to happen, e.g., raise rate of learners starting lesson one.
- **Forecast:** What is likely to happen given current data, assumptions, and uncertainty.
- **Commitment/obligation:** What must be delivered per agreement, accountability, or applicable law/regulation.

Never doctor a forecast to look pretty against targets. Equally, never assume an overdue forecast **automatically grants permission** to alter obligations.

### 5.2. "Non-Negotiable" Needs Grounding

If a stakeholder says "scope must stay fixed," ask **which scope, under which clause or authority**. Some items cannot change; others can adjust via formal procedures. Asking to understand boundaries **differs from trying to dodge constraints**.

## 6. Design a Three-Tier Plan Instead of One Giant Detailed Schedule

A practical structure is **three-tier planning**:

1. **Commitment / governance tier:** Goals, limits, milestones, obligations, authorities, and quality standards.
2. **Directional / rolling-wave tier:** Product capabilities, dependencies, risks, and period-level forecasts.
3. **Execution / adaptive tier:** Product Backlog, Sprint Backlog, Kanban workflow, testing, and daily feedback.

~~~mermaid
flowchart TD
    A["Tier 1: Obligations, milestones, budget, authority"] --> B["Tier 2: Roadmap, dependencies, period forecasts"]
    B --> C["Tier 3: User stories, Sprint/Kanban, testing"]
    C --> D["Done Increments and usage feedback"]
    D --> E["Real data: quality, throughput, risks"]
    E --> B
    E --> F{"Change exceeds authority/baseline?"}
    F -->|"No"| C
    F -->|"Yes"| G["Change control and authorized decision"]
    G --> A
~~~

Tiers must communicate two ways. If execution discovers an external API is broken, the **milestone plan** must get the update. If a milestone legitimately shifts, **roadmap and backlog** must update too.

### 6.1. Do Not Create Three Conflicting "Sources of Truth"

A common error is holding three divergent lists:

- Contract says deliver Report A.
- Roadmap lists Dashboard B.
- Product Backlog holds only tasks for API C.

Nobody knows whether A was validly replaced. Maintain **just-enough traceability**, clear decision owners, and recorded baseline changes.

### 6.2. Each Tier Needs a Different Level of Detail

You do not need to list every unit test six months out. Yet you must know **which week data-access approval is needed**, because delayed permissions can stall all integration testing.

**Detail where decisions are hard to reverse and risk is high; stay flexible where information will grow through doing.**

## 7. Rolling-Wave Planning: Detailed Near-Term, Directional Far-Term

**Rolling-wave planning** plans near-term, well-understood work in detail while keeping farther horizons at the level of capabilities, dependencies, assumptions, and forecast ranges. After each learning loop, update the next horizon.

12-week project example:

| Horizon | Appropriate Detail Level | Example |
|---|---|---|
| **Weeks 1–2** | Clear PBIs, acceptance examples, tests, near dependencies | Free enrollment and accurate confirmation |
| **Weeks 3–4** | Planned slices; progressively refined | First-lesson access, permission testing |
| **Weeks 5–8** | Planned capabilities, quality gates, dependencies | Learning progress, basic reporting |
| **Weeks 9–12** | Acceptance milestones, risks, contingencies; details come later | System testing, docs, handover |

**Note:** If the contract already locked all deliverables, rolling-wave **does not make weeks 9–12 deliverables optional**. It simply defers detailed implementation choices until enough information exists.

### 7.1. Shifting Planning Window

After Sprint 1, the team knows:

- Timeout states are trickier than expected.
- Learners struggle to find the open-lesson button.
- External auth API needs extra checks.

The near plan adjusts: prioritize bug fixes and permission verification. The far plan **re-evaluates milestone impact**, rather than pretending old charts still reflect reality.

### 7.2. Avoid "Plans That Never Get Updated"

If everyone knows integration will take two extra weeks while the roadmap still flashes green on the original date, the plan has lost decision value. Keep the original baseline to **trace obligations**, while updating the **current forecast** and analyzing the variance.

### 7.3. Also Avoid "Rebuilding the Entire Plan Every Week"

Not every new detail requires replanning every milestone. Update only where decisions, risks, scope, or resources are impacted, avoiding administrative overhead that outweighs value.

## 8. Baseline, Forecast, and Backlog: Three Artifacts Never to Confuse

| Concept | Purpose | Example |
|---|---|---|
| **Approved baseline** | Defines obligations/limits and reference point | Contract requires H-01 through H-06 before final milestone |
| **Current forecast** | Predicts what can finish when based on current evidence | H-04 risks delay if environment stays unready |
| **Product Backlog** | Ordered list of what is needed to improve the product | Enrollment, lesson entry, progress, reporting slices |
| **Sprint Backlog** | Sprint Goal, selected PBIs, and Developer-managed plan | Enrollment slice and duplicate-prevention tests |
| **Risk/decision log** | Tracks assumptions, blockers, decision owners | Waiting on API access, CR altering report |

### 8.1. Example of a Plan Variance

Baseline: "Deliver account integration by end of week 6."

Week 3 forecast: "Given current APIs and sandbox provisioning dates, integration testing may finish **after week 6**; uncertainty remains high."

Right action: clarify dependencies, run contract tests, update plans, and **escalate** through proper channels. Never quietly edit the baseline to "week 8" and pretend nothing slipped.

### 8.2. Backlogs Can Adapt While Preserving Scope Traceability

A compact mapping table:

| Obligation ID | Behavior / Deliverable | Related PBIs | Status per DoD | Milestone Risk |
|---|---|---|---|---|
| H-01 | Enrollment and confirmation | STORY-01, STORY-03 | One PBI missing timeout test | Medium |
| H-02 | Lesson entry and progress rights | STORY-05, STORY-07 | Clarifying API | High |
| H-03 | Admin reporting | STORY-09, STORY-10 | Not started | Needs forecast |
| H-04 | Security / handover evidence | TEST-01, DOC-02 | Partially gathered | Needs coordination |

IDs are illustrative, not mandatory Scrum formats. The aim is **transparent obligation tracking without turning the Product Backlog into a line-by-line contract clone**.

### 8.3. When Changes Take Effect

When a change request is duly approved, update:

1. Effective baseline document and effective date.
2. Product Backlog, acceptance examples, and tests.
3. Milestone, cost, dependency, and resource forecasts.
4. Acceptance evidence and related accountabilities.

Never let one spreadsheet say "agreed" while engineers keep building against old criteria.

## 9. Planning from Outcomes Back to Vertical Slices

A **vertical slice** is a slice small enough to cut across necessary layers and deliver valuable behavior, instead of delivering one unusable technical layer.

### 9.1. Wrong Example: Planning by Department

~~~text
Weeks 1–3: finish all UI.
Weeks 4–6: finish all backend.
Weeks 7–8: write all database tables.
Weeks 9–10: integration testing.
Weeks 11–12: bug fixing and acceptance.
~~~

Such plans build queues and uncover integration clashes in week 9. "UI Done" does not mean learners can enroll.

### 9.2. Better Example: Phasing by Usability

| Slice | Useful Behavior | Required Evidence |
|---|---|---|
| **A — Free enrollment** | Learners save enrollment and get accurate confirmation | API + DB + UI + retry/concurrency tests |
| **B — View enrolled courses** | Learners see accurate account-scoped lists | Data and authorization tests |
| **C — Open first lesson** | Authorized learners open lessons with proper error notices | Integration/authorization tests |
| **D — Continue learning** | Progress saves and restores reliably | Sync tests, no backward overwrites |
| **E — Mandatory reporting** | Admins view reports matching signed criteria | Data reconciliation and acceptance tests |

### 9.3. Small Slices Must Never Drop Quality

Never call PBI A Done if only a mock UI runs while the backend fails to guard duplicate enrollments. In Scrum, **Definition of Done is the commitment of the Increment**; work below DoD is not a Done Increment.

### 9.4. Value Slicing Does Not Grant Authority to Change Scope

If H-03 admin reporting is a binding obligation, delivering slices A–D and getting early feedback **does not turn H-03 optional**. Altering deliverables requires proper authority and change records.

## 10. Separate Work Plans, Risk Plans, and Decision Plans

A strong project plan asks not just "who codes what on which day?" but also:

- **Which risks must be retired early?**
- **What can only be learned by testing?**
- **Whose decision could block everything else?**
- **Which evidence gates continuing?**

| Plan Type | Example | Impact on Flow |
|---|---|---|
| **Work plan** | Build enrollment, lesson entry, reporting | Shows capabilities to deliver |
| **Risk-reduction plan** | Test race conditions, data rights, shaky APIs | Cuts late failure risk |
| **Decision plan** | Confirm report templates, scope-change authority | Prevents end-of-cycle decision bottlenecks |
| **Dependency plan** | Request sandboxes, review contracts, buy hardware | Manages external work |
| **Evidence/acceptance plan** | Tests, docs, security reviews, sign-off records | Builds proof incrementally instead of cramming at the end |

### 10.1. Front-Load High Risks

Suppose an external auth API risks returning bad permissions. Waiting until week 10 to test integration leaves **far fewer recovery options**. Build a small integration slice, test permissions, and verify contracts early.

### 10.2. Discovery Is Not a License to Delay Delivery

Spikes or prototypes reduce uncertainty, yet need:

- A clear question.
- Bounded scope and time.
- Concrete learning outputs.
- Next-decision criteria.
- Approved data, environments, and budget.

Never let Sprint after Sprint stay pure research without advancing usable Increments when delivery is required.

## 11. Milestones and Control Gates: Add Evidence, Not Reporting Layers

A predictive plan may contain **milestones** and **governance gates** (condition-based decision points). They differ:

- **Milestone:** a target date or state, e.g., integration environment ready before week 4.
- **Gate:** a decision made after inspecting evidence, e.g., rolling out to real data only once permissions and safety tests pass.

### 11.1. Good Gates Rest on Real Risks

| Reference Gate | Decision Question | Useful Evidence |
|---|---|---|
| **Pre-partner integration** | Are API contracts/versions clear enough? | Contract tests, environment, accountable owner |
| **Pre-data migration** | Are test plans, backup/restore, and permissions sound? | Migration script, rehearsal results, approval |
| **Pre-learner rollout** | Do enrollment/lesson flows meet DoD and release rules? | Integration/security tests, monitoring, recovery plan |
| **Pre-contract acceptance** | Does evidence meet clauses and procedures? | Test reports, traceability, authorized signers |

These gates are **examples**, not universal laws or mandatory Scrum events. Gates fail whenever they check "slides submitted" instead of real evidence.

### 11.2. Gates Differ from Sprint Reviews

**Sprint Review** lets the Scrum Team and stakeholders inspect Sprint outcomes and collaborate on next steps. A **Gate** may reuse Review evidence while carrying **separate approval authority and obligations**. Never assume a demo satisfies legal acceptance formalities.

### 11.3. Avoid Sequential Stage-Gates That Choke Feedback

If every small slice waits for a monthly board meeting even to tweak permitted UI copy, the organization manufactures needless queues. Delegate **everyday adjustments** and reserve gates for **genuine risks and obligations**.

## 12. Dependency Planning: Critical Path and Workflow

Hard dependencies often dictate completion dates more than coding speed.

### 12.1. When Does Looking at the Critical Path Help?

In dependency scheduling, the **critical path** highlights the chain of tasks likely governing overall schedule duration given a **dependency network and assumed durations**. It helps especially when:

- Buying hardware or awaiting external certifications.
- Infrastructure must finish before integration testing.
- Data access/approvals follow strict mandatory sequence.
- Unavoidable predecessor–successor chains exist.

**The critical path is not immutable:** shifting durations, dependency logic, and resources can shift which path is critical. Track evolving forecasts, not just an initial kickoff diagram.

### 12.2. Illustrative Dependency Example

~~~mermaid
flowchart LR
    A["Agree integration contract<br/>3 days"] --> B["Provision partner sandbox<br/>8 days"]
    B --> C["Integrate API<br/>4 days"]
    C --> D["Test permissions & retries<br/>3 days"]
    D --> E["Release readiness review<br/>2 days"]
    F["Clarify learner UX<br/>4 days"] --> G["UI + acceptance tests<br/>5 days"]
    G --> D
~~~

In this simplified model with parallel branches per arrows, path **A–B–C–D–E** totals:

\[
3+8+4+3+2=20\ \text{days}
\]

Branch **F–G** takes \(4+5=9\) days before reaching D. If both start together, D starts only when **both branches are ready**—here after 15 days on A–B–C. Path A–B–C–D–E is longer.

**This arithmetic example omits holidays, resource contention, duration variance, and other work.** Never treat 20 days as a guaranteed real-world date.

### 12.3. Pair Critical-Path Thinking with Kanban

In the schedule, the 8-day sandbox wait stands out. In execution, Kanban shows **how long the integration item has actually waited**, who owns unblocking, and whether WIP is jammed.

- **Dependency schedule:** exposes milestone risk if a chain slips.
- **Workflow data:** exposes items actually aging and clogging today.

Both views complement each other. Updating Gantt charts while ignoring real Blocked items makes plans look pretty while drifting from reality.

## 13. Estimating, Forecasting, and Uncertainty Analysis: Never Promise Everything with One Number

Planning does not require predicting every coding hour, yet needs enough clarity to decide **viable scope, at-risk milestones, and risk mitigations**.

### 13.1. Distinguish Estimate, Forecast, Target, and Commitment

| Concept | Question | Example |
|---|---|---|
| **Estimate** | How much capacity or effort might one item need? | Integration testing takes 3–5 days once sandbox is ready |
| **Forecast** | Given current state, capacity, and variance, what may finish when? | With current data, week-6 milestone risk is rising |
| **Target** | What do we want to happen? | Have enrollment Increment ready before pilot cohort |
| **Commitment/obligation** | What must be honored? | Contract obligates delivering specified items per criteria |

A sound estimate can still miss due to unknown risks. A forecast shifts as learning grows. A contractual obligation **does not change on its own** when forecasts slip.

### 13.2. Why Story Points Are Not Man-Days or Money

When chosen by a team, story points reflect **relative estimates** within that team's context—never automatic conversions to hours or dollars.

Never use "1 point = 8 hours" to price contracts or **compare velocity across teams**. Cost estimation requires appropriate **capacity, rates, schedules, dependencies, and organizational terms**.

### 13.3. Forecasting Can Start from Throughput

Suppose a team logged throughput over the **past six weeks**, counting reasonably comparable PBIs genuinely meeting DoD:

~~~text
Week 1: 3 PBIs Done
Week 2: 5 PBIs Done
Week 3: 4 PBIs Done
Week 4: 2 PBIs Done
Week 5: 6 PBIs Done
Week 6: 4 PBIs Done
~~~

Mean throughput:

\[
\frac{3+5+4+2+6+4}{6}=\frac{24}{6}=4\ \text{PBIs/week}
\]

With 16 similar PBIs left, dividing \(16/4=4\) weeks is a **rough reference point**, not a certain completion date. Weekly throughput varied 2–6 PBIs, alongside scope changes, dependencies, capacity, work mix, and acceptance windows.

### 13.4. Monte Carlo Can Expose Uncertainty Ranges

Given representative data, one forecasting method is:

1. Select historical throughput from comparable periods.
2. Determine remaining PBI count in forecast scope.
3. Sample many future throughput trajectories from the observed distribution with explicit assumptions.
4. Sum completions per trajectory until target scope finishes.
5. Aggregate simulated period counts into ranges and modeled confidence intervals without faking certainty.

**Never claim "85% certain by week X" from a raw 4 PBIs/week average alone.** Small samples and shifting work mix destabilize simulations. Always state assumptions and limits.

### 13.5. Fixed-Milestone Forecasting

When term start cannot move, the right question is:

> "Given real capacity, DoD, and mandatory obligations, which capabilities can be verified before term start? Which parts face risk, and who holds authority to decide how to respond?"

**If a hard deliverable risks slipping, escalate the risk to decision authority; never quietly drop contract items.**

## 14. Cycle Time, Work Item Age, and SLE Catch Risk Before Deadlines Slip

In Kanban, four core flow metrics apply:

- **Work in Progress (WIP):** items started yet not Done at a point in time.
- **Throughput:** items reaching Done in a period.
- **Work Item Age:** elapsed time since starting for open items.
- **Cycle Time:** elapsed time from start to Done for completed items.

Clear definitions of **workflow, start point, Done point, time unit, and item type** are essential. Code-complete PBIs missing DoD cannot count as Done Increments just to inflate throughput.

### 14.1. Illustrative Cycle Time Sample

Suppose 20 Done PBIs of similar work type show Cycle Times in **working days**, sorted ascending:

~~~text
2, 3, 3, 4, 4, 5, 5, 5, 6, 6,
6, 7, 7, 8, 8, 9, 10, 11, 13, 18
~~~

| Statistic | Value | Interpretation |
|---|---:|---|
| Item count | 20 | Illustrative sample size |
| Median | 6 days | Positions 10 and 11 are both 6 |
| Nearest-rank P85 | 10 days | \(\lceil0.85\times20\rceil=17\), value 10 |
| Nearest-rank P95 | 13 days | \(\lceil0.95\times20\rceil=19\), value 13 |
| Maximum | 18 days | Long tail needing context review |

In this sample, 17/20 items finished in **10 days or less** (85% observed). The team can consider a **Service Level Expectation (SLE)** phrased as:

> "For defined PBI types and workflow boundaries, roughly 85% of items are expected to finish within 10 working days."

An SLE is a **distributional expectation**, not a contractual SLA or promise every item hits Done in 10 days. Small samples teach the method and seed hypotheses; verify representativeness, shifting conditions, and percentile formulas.

### 14.2. Watch Unfinished Work

| Item | Work Item Age | State | Question to Ask |
|---|---:|---|---|
| A — Course enrollment | 9 days | Awaiting review | Can we clear the review queue? |
| B — Account sync | 12 days | Blocked sandbox | Must we escalate this dependency? |
| C — Notice label | 3 days | Testing | Any special risk? |

Item B already **exceeded the reference SLE** and needs investigation. Never calculate "2 days past SLE so -2 days remaining" or "120% done."

**Cycle Time covers only Done items and can hide long-stalled unfinished work.** Always inspect Work Item Age and blocked status alongside milestones.

### 14.3. Little's Law Is an Average Relationship, Not a Delivery Schedule

In a sufficiently stable, consistently measured system:

\[
\overline{\text{WIP}}
\approx
\overline{\text{Throughput}}
\times
\overline{\text{Cycle Time}}
\]

Independent example: average WIP 8 items, throughput 4 items/week corresponds to roughly **2 weeks average Cycle Time**, under applicability bounds.

This supports discussing **finishing active work instead of starting more**, yet neither proves halving WIP instantly doubles speed nor gives P85 or on-time odds for a single item.

## 15. Capacity, Work Calendars, and Buffers: Risk Does Not Vanish Because Calendars Are Full

Predictive plans often measure capacity in person-days or budgets; adaptive plans look at **actual completion rate**. Both must avoid assuming 100% of calendar time builds new features.

### 15.1. Two-Week Capacity Example

A team of 5 Developers runs a two-week Sprint, 10 working days each = **50 nominal person-days**. Pre-Sprint assumptions:

| Capacity Demand | Illustrative Person-Days |
|---|---:|
| Nominal total | 50 |
| Leave and immovable schedules | -5 |
| Expected ops support and incidents | -6 |
| Review/CI/integration, cross-support | -7 |
| Mandatory maintenance and quality work | -7 |
| **Remaining capacity for planning new PBIs** | **25** |

\[
50-5-6-7-7=25\ \text{person-days}
\]

This is an **illustrative model**, not a mandatory Scrum formula. If integration testing is already baked into PBI estimates, **do not subtract it a second time**. Keep capacity category scopes aligned.

### 15.2. Buffers Differ from "Hiding Capacity"

Plans need risk reserves without creating unauthorized slush funds. Valid tools include:

- **Authorized capacity reserve** for variability and outages.
- **Early-warning milestones** to revisit forecasts.
- **Risk-assessed technical fallbacks**.
- **Risk-retirement work** ahead of hard-to-reverse points.
- **Ordering** so essential value reaches Done first.

If budget is locked with zero reserve clause, **surface uncertainty transparently to authorized decision-makers** instead of treating hidden buffers as default slush.

### 15.3. Do Not Optimize for 100% Busy Calendars

If every security, data, or review specialist is booked 100% solid, one tiny dependency question can queue for days. **Optimizing individual utilization slows whole-system flow.**

Watch wait times, WIP, and throughput stability rather than timesheet hours alone.

### 15.4. Unplanned Work Is Not Failure to Plan at All Costs

Production bugs, API permission updates, or new learner findings happen. Good plans:

1. Log unplanned work types and impact levels.
2. Define who can act immediately vs. who must approve.
3. Update PBI completion forecasts and Sprint Goal/milestone risks.
4. Track trends to tune future capacity.

Never overwrite forecasts to erase variance against the baseline.

## 16. Scrum Inside Hybrid Planning: Commitments Are Not Contract Clones

Scrum provides **accountabilities, events, artifacts, and commitments** for delivering value across Sprints. It **does not prescribe Gantt charts, story points, velocity, or specific acceptance paperwork**.

Three commitments:

| Scrum Artifact | Commitment | Role in Hybrid |
|---|---|---|
| **Product Backlog** | **Product Goal** | Anchors product outcomes as information shifts |
| **Sprint Backlog** | **Sprint Goal** | Focuses value created inside the Sprint |
| **Increment** | **Definition of Done** | Ensures anything called Done meets quality standards |

### 16.1. Sprint Plans Differ from Contractual Baselines

The **Sprint Goal** is created by the entire Scrum Team in Sprint Planning; **Developers** select PBIs with the Product Owner and plan execution. Inside the Sprint, Developers **adapt the Sprint Backlog** as they learn.

However, altering signed scope **must go through applicable authority and change control**. A Product Owner cannot unilaterally amend contracts, nor do contracts let buyers micromanage Developer implementation details.

### 16.2. Things Never Altered Arbitrarily Mid-Sprint

Scrum states:

- No changes are made that would endanger the Sprint Goal.
- Quality does not decrease.
- The Product Backlog is refined as needed.
- Scope may be clarified and renegotiated with the Product Owner as more is learned.

If a PBI misses DoD at Sprint end, it **is not a Done Increment**. Never run a dedicated end-of-project "integration & testing Sprint" as a crutch to avoid meeting DoD regularly.

### 16.3. Sprint Review and Contractual Acceptance

**Sprint Review** inspects results and collaborates with stakeholders on Product Backlog adaptations; it does not substitute for legal acceptance signatures. Review Increment evidence can support formal acceptance, yet **the two decisions carry distinct meanings**.

### 16.4. When Contract Milestones Fall Mid-Sprint

Suppose a contract milestone falls in week 7 while Sprints last two weeks. Never assume the contract milestone slides automatically to Sprint end without approval. The team can:

- Plan qualifying slices ahead of week 7.
- Complete and integrate Increments prior to the milestone where feasible.
- Track date risks against true progress.
- Prepare formal acceptance procedures per authority outside Review rhythm if needed.

**Scrum does not guarantee every fixed date is feasible.** Sprints support inspection and adaptation rather than replacing commitment governance.

## 17. Kanban When Multiple Streams and Constraints Coexist

Kanban helps when, alongside product features, **incidents, customer support, change requests, and dependencies flow continuously**.

### 17.1. A Development Workflow

~~~text
Ready -> Development -> Review -> Integration Test -> Done
             WIP           WIP            WIP

Blocked: log explicit cause; started items stay in WIP
unless workflow policy defines otherwise and reports transparently.
~~~

### 17.2. An Independent Decision Workflow

~~~text
Change proposal
 -> Scope/authority check
 -> Impact analysis
 -> Awaiting formal decision
 -> Approved / Rejected
 -> If approved: update baseline and backlog
~~~

Never merge both streams into one "Done" column and infer that **CR approved = software shipped**.

### 17.3. WIP Limits and Pull Policies

If PBIs pile up in Review waiting on one person, WIP limits prompt the team to stop opening more work and finish active items together. For severe outages, define **clear class-of-service/expedite rules** so paused items stay visible.

Do not assume WIP = 2 fits automatically. Experiment against real capacity and workflow, watching Work Item Age, Cycle Time, throughput, and quality.

### 17.4. SLE Differs from Contractual Deadlines

**Service Level Expectation (SLE)** expresses expected completion duration at a probability/definition; **contractual deadline** is a binding constraint carrying legal consequences. Never substitute P85 targets for signed dates.

## 18. XP and Engineering for Safe Execution of the Adaptive Layer

Projects with hard dates need **early technical feedback** even more, because fixing integration bugs near deadlines is vastly costlier.

| XP / Engineering Practice | Which Uncertainty It Reduces | What Must Be Preserved |
|---|---|---|
| **Test-Driven Development** | Business-rule errors caught early | Tests check real behavior, not trivial passes |
| **Continuous Integration** | Late merges and contract clashes | Fast CI feedback; mandatory checks never skipped |
| **Refactoring** | Brittle designs making edits risky | Defined behaviors stay protected |
| **Pair programming/review** | Critical knowledge stuck in one head | Mandatory specialist reviews kept where required |
| **Small releases** | Late user feedback | DoD and release/approval gates |
| **Collective ownership by policy** | Waiting on one lone code owner | Security, merge controls, clear ownership |
| **Contract/integration testing** | UI–API–DB or partner mismatches | Representative data and environments |

### 18.1. Example: "Duplicate Enrollment" and Late-Milestone Risk

Testing only one sunny-day request lets enrollment fail under network timeouts and client retries. Strong verification checks:

- Do two near-concurrent requests create two Active enrollments?
- Do retries obey idempotency policy?
- When persistence outcome is uncertain, does UI show fake success?
- Can another user read enrollment data?
- Do tests exercise the actual DB/system layers at risk?

### 18.2. Gherkin for an Appropriate Slice

~~~gherkin
Feature: Course enrollment and status confirmation

  Scenario: Successful enrollment
    Given a validly logged-in learner
    And course "Java Intro" permits free enrollment
    When the learner submits an enrollment request
    Then the system persists a valid enrollment
    And the learner sees accurate status confirmation

  Scenario: Two near-concurrent requests
    Given the learner has no Active enrollment for this course
    When two enrollment requests arrive nearly simultaneously
    Then the system does not create two duplicate Active enrollments
    And each response conforms to the agreed API contract

  Scenario: Timeout without confirmed persistence result
    Given the client has not received a certain response from the service
    When the learner attempts to enroll
    Then the UI does not falsely state persistence succeeded
    And the learner has a way to check status or retry safely

  Scenario: Another account cannot view private data
    Given account A is logged in
    And the enrollment belongs to account B
    When A attempts to access B's enrollment data
    Then the system denies access per authorization policy
    And leaks none of B's private information
~~~

These are **acceptance criteria examples**, not immediately executable test scripts. Implement tests, environments, and data; real concurrency tests must traverse the persistence/DB boundaries at risk.

### 18.3. Good Engineering Invests in Predictability

Stable CI, small PRs, and trustworthy integration tests cut queuing, catch bugs early, and make **Cycle Time data accurately reflect real work**. Thus XP strengthens not only quality, but also **evidence-based forecasting**.

## 19. Scope Adjustment: Where Are You Flexible vs. Where Do You Need Sign-Off?

In hybrids, classify changes before touching plans:

| Discovery / Change | Impact Scope | Potentially Suitable Handling |
|---|---|---|
| Fix misleading enrollment notice | Within committed behavior | Clarify, prioritize, test within authority |
| Split PBI into two small slices | Execution approach | Developers/PO align; mandatory outputs intact |
| Refactor API without altering behavior | Technical solution | Follow architecture/DoD rules and permissions |
| Reorder PBIs within period | Execution plan | PO and Developers assess Sprint Goal/milestone impact |
| Drop a contract-listed report | Scope baseline | Impact analysis, formal change control if needed |
| Add new certificate system | Potentially new deliverable | Verify scope, authority, and approval first |
| Shift payment milestone | Financial obligation | Contract/authorization workflow |
| Skip permission checks to hit date | Mandatory quality/safety | **Never do on your own**; protect data and manage risk via authority |

### 19.1. Being "In the Backlog" Does Not Equal Contract Approval

The Product Backlog orders and clarifies product improvements. Recording an idea as a PBI **does not authorize the vendor to build, bill, or drop another deliverable**.

### 19.2. Cost-Neutral Changes Can Still Require Sign-Off

Swapping Report A for Dashboard B may keep cost identical yet alters **deliverables and acceptance criteria**. Under a fixed baseline, follow valid approval paths.

### 19.3. Do Not Use Agile to "Bypass" Procurement Rules

Where regulations require formal sign-offs, never build first and ask signatures later. Urgent cases follow **authorized emergency procedures**, not self-made exceptions.

## 20. Hybrid Planning Under Fixed Time, Price, and Scope Contracts

This is tough because **all three major variables are constrained**. Never promise Scrum guarantees delivering everything unconditionally.

### 20.1. Responsible Sequence

1. Identify **mandatory deliverables** and acceptance conditions.
2. Assess capacity, dependencies, and risks against real evidence.
3. Deliver **DoD-compliant value slices** as early as sensibly possible.
4. Keep WIP low, integrate and test continuously to avoid Sprint-end crunches.
5. Re-forecast when new info emerges, logging baseline variances.
6. When milestones or deliverables face risk, prepare **impacted options and authorized decision-makers**.
7. Alter obligations only upon valid approval.

### 20.2. Three Option Groups When Plans Turn Unfeasible

**A. Improve within scope:** strengthen coordination, clear queues, slice finer, cut integration risk, improve CI and tests.

**B. Adjust within existing authority:** reorder work, shift internal schedules, apply permitted capacity, alter verification methods without changing obligations/criteria.

**C. Propose formal changes:** move milestones, adjust price, swap deliverables or acceptance criteria if procedures and authorities allow. Proposals may be approved, rejected, or revised.

There is zero valid option **"mark Done before meeting DoD to hit numbers."**

### 20.3. Comparing Two Ways to Report Risk

**Weak:**

> "The team finished 87% of tasks so we will definitely deliver on time."

Task percentages hide integration quality, unfinished PBIs, blockers, and obligations.

**Better:**

> "Two enrollment slices meet DoD, yet opening lesson one awaits the sandbox and three authorization scenarios remain failing. Under current state, the acceptance milestone is at risk; the team proposes securing environment permissions by Day X, prioritizing integration tests, and escalating options if dependencies stay blocked. Contract baseline has not changed."

### 20.4. State Explicitly What Cannot Be Traded Off

With learner data at stake, hitting dates never allows deleting access controls. Tradeable levers are **permitted scope, priority order, schedules, capacity, and implementation options** via authorized owners.

## 21. When a Predictive Component Sits on the Critical Path

A project may include a tightly scheduled branch—for instance deploying an auth gateway licensed by an external agency.

### 21.1. Coordinating Both Cadences

- **Predictive track:** track filing dates, integration contracts, sandbox provisioning, certification windows, and authorized signers.
- **Adaptive track:** design enrollment and learner slices using permitted mocks/contract tests to learn and cut uncertainty.

**Sync point:** once the real sandbox opens, swap mocks for real verification as planned; if the sandbox slips, update forecasts immediately.

### 21.2. Never Treat Mocks as Final Integration Proof

Mocks enable parallel progress and contract checks, yet **do not prove real-service compatibility**. Where DoD or acceptance requires live integration, mocks cannot pass PBIs as Done.

### 21.3. Keep Blockers Transparent

| Item to Track | Purpose |
|---|---|
| Date dependency was requested | Traces when the team first needed help |
| Owner/group authorized to act | Prevents bouncing work around |
| Definition of "dependency ready" | Sandbox + docs + permissions, not just an email saying "granted" |
| Work Item Age / blocked time | Exposes aging items and impact |
| Target milestone and updated forecast | Reveals critical-path risk |
| Permitted risk-reduction work | Contract tests, synthetic data, compatible design |

Never judge individual performance by blocked time: root causes often sit in external procedures.

## 22. Release Planning in Gated, Multi-Team Environments

Release plans differ from Sprint plans or formal acceptance dates.

| Concept | When Achieved? |
|---|---|
| **Task completed** | Specific technical step finished per team setup |
| **PBI/Increment Done** | Satisfies product Definition of Done |
| **Release-ready** | Satisfies operations, safety, data, rollout, rollback, and required approvals |
| **Released** | Change deployed/enabled per policy |
| **Users receive value** | Usage behavior/outcomes observed appropriately |
| **Contractually accepted** | Formal decision/record executed per contract and authority |

### 22.1. Phased Release Plan Example

| Wave | Illustrative Goal | Key Gate Criteria |
|---|---|---|
| **Internal 1** | Free enrollment in test environment | DoD, synthetic-data tests, permissions |
| **Pilot 2** | Permitted learner group opens lesson one | Security/ops gate, monitoring, support |
| **Expansion 3** | Broad learner group runs stably | Error rates, data integrity, load checks |
| **Milestone sign-off** | Fulfills contractual deliverable | Evidence bundle and authorized signers |

This is illustrative; never assume three waves are mandatory or that pilot success substitutes for legal compliance.

### 22.2. Feature Flags Are Tools, Not Testing Waivers

Feature flags restrict visibility and aid rollbacks, yet:

- Code must still meet quality standards.
- Never hide active data-corrupting bugs behind flags.
- Define config states, telemetry, and recovery paths.
- Acceptance gates and data permissions may still require separate sign-off.

### 22.3. Multiple Scrum Teams on One Product

When multiple Scrum Teams share one product under Scrum, they must **share one Product Goal, Product Backlog, Product Owner, and Definition of Done**. Each team keeps its own Sprint Goal and Sprint Backlog; work integrates into a unified product Increment.

Never let teams report "API/UI parts Done" only to discover near release that pieces fail together.

## 23. Evidence-Based Governance Over Gut-Feel Percent Complete

Hybrid reporting typically serves **two distinct questions**:

1. **Commitment accountability:** What risks face obligations, milestones, budgets, criteria, and approvals?
2. **Value delivery capability:** What meets DoD, are users getting value, and where is flow blocked?

### 23.1. Minimal Decision-Oriented Dashboard

| Block | Question | Needed Data |
|---|---|---|
| **Obligations** | Which mandatory items lack evidence? | Baseline, traceability, acceptance status |
| **Milestones & risks** | Which conditions risk delaying gates? | Dependencies, assumed critical path, updated forecasts |
| **Workflow** | Which items are aging; where is WIP? | Work Item Age, Cycle Time, WIP, throughput |
| **Quality** | Are Done Increments and risk tests passing? | DoD, integration bugs, permissions, CI |
| **User value** | Are learners enrolling and starting study? | Activation, task success, research |
| **Decisions** | Who needs to approve or unblock? | Decision log, CR age, response due dates |

### 23.2. Forecasts Must Not Be Painted Fake Green

If a gate requires a security review lacking schedule and environment, reporting "90% tasks done" hides milestone risk. State instead:

> "Feature coding progressed, yet required security assessment lacks evidence and gates rollout. Current milestone is at risk; authorized leads must confirm schedule and plan."

### 23.3. Metrics Require Boundaries and Data Sources

"6-day Cycle Time" needs start/end points, calendar vs. working days, PBI types, and unchanged DoD. "Activation up 10%" needs cohort counts, numerators/denominators, and user-source consistency.

Whenever boundaries shift, record history and avoid directly comparing mismatched series.

### 23.4. Never Weaponize Metrics for Individual Rewards/Penalties

WIP, Cycle Time, and throughput reflect dependencies, reviews, environments, approvals, and quality. Use them to **improve the system**, never to rank Developers, POs, or specialists by a single metric.

## 24. Plan-Update Cadences and Decision Mechanisms

A lightweight coordination structure uses **purpose-built cadences**, rather than one giant meeting handling everything.

| Reference Cadence | What to Inspect | Useful Action |
|---|---|---|
| **Daily / flow-based** | Blockers, red CI, high Work Item Age | Unblock, swarm to finish, respond to incidents |
| **Within Sprint** | Sprint Goal progress, DoD, engineering changes | Developers adapt Sprint Backlog |
| **Every Sprint Review** | Increments, feedback, Product Goal | PO/team discuss Product Backlog adjustments |
| **Every Sprint Retrospective** | Practices, collaboration, quality | Pick one or two testable improvements |
| **Weekly or by milestone** | External dependencies, baseline vs. forecast, CRs | Decision-makers act or escalate |
| **Before governance gates** | Safety/release/acceptance readiness | Present evidence and obtain valid sign-offs |

These cadences are **suggestions**, not new Scrum events or legal approval deadlines. Severe outages never wait for weekly meetings.

### 24.1. Distinguish Two Types of Decisions

**In-authority product operations:** PO adjusts order, Developers decide *How*, team tunes WIP policies.

**Obligation/mandatory-risk changes:** contract manager, procurement, legal, security, sponsor, or designated owners per real governance documents.

Sprint Review attendees do not automatically gain contract-signing power.

### 24.2. Short Decision Brief

~~~text
Decision needed:
  Can an enrollment pilot open before the term-start milestone?

Existing evidence:
  Enrollment Increment meets DoD in permitted environment.
  Study-permission integration tests on partner sandbox remain pending.

Unknowns / risks:
  Sandbox ready date; verification results on live service.

Related baseline / milestones:
  H-01/H-02 and pre-rollout safety criteria.

Options:
  A. Hold milestone; prioritize clearing dependency and testing.
  B. Small-scope pilot if gates permit, using no unauthorized data.
  C. Propose milestone/obligation adjustment via formal process if needed.

Decision-makers:
  Product Owner for backlog order;
  release/security/contract authorities for respective bounds.

Re-check point and criteria:
  Once sandbox and test evidence are verified.
~~~

### 24.3. Early Escalation Is Not Admitting Failure

Surfacing forecast delays to the right decision-makers **while options still exist** shows responsibility. Hiding bad forecasts until due dates pass destroys legitimate adaptation options.

## 25. End-to-End Scenario: 12-Week Online Learning Platform Launch

Examine a **hypothetical** project combining predictive and adaptive planning:

- **12 weeks** until term start.
- Total budget and contractual deliverables approved.
- Must provide enrollment, lesson-access rights, progress tracking, admin reports, and security/handover evidence per defined criteria.
- Partner auth API lacks a stable sandbox.
- Early survey leaves unclear whether learners prefer confirmation emails or in-app guidance.
- Engineering team has 5 Developers plus agreed specialist support.

**All numbers and IDs across the scenario are illustrative**, not a real project or contract.

### 25.1. Separate Fixed Elements from What Needs Learning

| Condition | Category | Planning Approach |
|---|---|---|
| Term start and acceptance milestones | Binding constraint | Milestone tracking, dependency checks, contingencies |
| Account and data protection | Mandatory quality standard | Threat modeling, tests, authorized reviews |
| Contracted report catalog | Obligation baseline | PBI traceability, change control if altered |
| How learners find lesson one | Demand uncertainty | Prototypes/usability tests, activation analysis |
| How API handles timeouts | Technical uncertainty | Spikes/contract tests, early error testing |
| UI/API/DB build sequence | Engineering choice | Vertical slices, CI, self-service tests |
| Report UI details | Design flexibility to clarify | Refinement with authorized stakeholders |

### 25.2. Product Goal and Heterogeneous Obligations

Reference Product Goal:

> "New learners can enroll in courses and start studying smoothly with reliable status and access rights."

This steers **product outcomes**. Contracts may also mandate admin reports or handover documentation. Those obligations **do not vanish** once the Product Goal is reached.

### 25.3. Three-Tier Plan Sketch

| Tier | Illustrative Content |
|---|---|
| **Commitments** | 12-week milestone, H-01 enrollment, H-02 study rights, H-03 progress, H-04 reporting, H-05 security/handover |
| **Rolling wave** | Month 1 integration/risks & enrollment; Month 2 progress/reporting; Month 3 verification/migration/handover |
| **Execution** | Sprint Goals, valuable PBIs, CI/tests, WIP, daily feedback and clarification |

### 25.4. Conditional Roadmap

| Phase | Target Outcome | Dependency & Verification Conditions |
|---|---|---|
| **Weeks 1–2** | Usable basic enrollment Increment in permitted env | DoD, duplicate/retry tests, initial auth contract |
| **Weeks 3–4** | Permissioned lesson-one access + learner feedback | Partner sandbox, authorization tests, UX |
| **Weeks 5–6** | Study progress and sync | Update invariants, trial migration, integration tests |
| **Weeks 7–8** | Admin reports per criteria | Data reconciliation, report tests, business feedback |
| **Weeks 9–10** | Broad integration and release-risk checks | Performance, permissions, rollback, ops support |
| **Weeks 11–12** | Authorized acceptance/handover package | Evidence, docs, authorized sign-offs |

**This is a tentative roadmap, not an ironclad schedule.** If the contract sets an earlier gate or needs multi-week security testing, adjust sequencing. Never defer all testing to weeks 9–10: relevant verification runs inside each slice to satisfy DoD.

### 25.5. Sprint 1: Tackle Major Risks Early

A Sprint Goal might be:

> "Learners can enroll in a free course and see consistent status across key usage scenarios."

PBIs selected in Sprint Planning cover enrollment persistence, retry handling, UI confirmation, and authorization testing. Developers plan UI/API/DB and tests **across one vertical slice** rather than building layers separately.

Learning questions:

- Is the partner login contract clear enough?
- Does the DB prevent duplicate Active enrollments?
- Do learners understand success, failure, and uncertain states?

### 25.6. New Information Emerges After Two Sprints

Suppose:

1. Learners do not care about emails as assumed; they care far more about the open-lesson-one button.
2. Partner API sandbox slips two weeks.
3. Mandatory admin report details remain unclarified.
4. Enrollment PBIs show rising Work Item Age waiting on integration testing.

Classify responses:

| Finding | In-Authority Adaptation | Constraint Governance Needed |
|---|---|---|
| Emails unneeded in journey | Prioritize path to lesson one; verify UX | Check whether email is a contract deliverable before dropping |
| Sandbox delayed | Contract-test with mocks; unblock; prep data | Update milestone forecast; escalate partner delay |
| Reports unclear | Example-based refinement | Confirm acceptance criteria interpretation |
| Age rising on test waits | Cap WIP; swarm on reviews and test data | If obligation milestone is threatened, alert early |

### 25.7. Reporting Predictive and Adaptive Progress Together

> "After two Sprints, the team produced an enrollment Increment partially verified in permitted environments; however, study-permission tests via the partner sandbox remain incomplete so dependent functionality has not met DoD. User feedback favors prioritizing lesson-one navigation within permitted scope. Sandbox delay puts the integration milestone at risk; the team proposes clearing dependencies, maintaining mock-backed contract tests, and seeking obligation-impact review if needed. The contract baseline stays unchanged; forecasts will update once a verified sandbox date arrives."

Never call non-DoD items Done, commit to obligation swaps without approval, or conceal risks.

## 26. Scenario Planning: What Happens If Assumptions Fail?

Good hybrid plans go beyond "expected scenarios"; they specify **early triggers and response options**.

### 26.1. Three Scenarios for the Auth Sandbox

| Scenario | Trigger Condition | Potentially Fitting Response |
|---|---|---|
| **A — On schedule** | Sandbox usable before agreed milestone | Integrate/test early; hold plan if other risks stay clear |
| **B — Short delay** | Sandbox slips a few days; API contract clear | Mock/contract tests, prioritize low-dependency PBIs, update forecast |
| **C — Severe delay/instability** | No reliable env for weeks | Escalate, propose valid workarounds, assess milestone/obligation impact |

Never claim "mocks pass so real integration acceptance is met" under Scenario C. If live integration is mandatory, escalate to decision authority.

### 26.2. Triggers Instead of Generic Warnings

Examples of team-agreed **action triggers**:

- Testable API contract missing by target date → contact partner and log risk.
- Dependent PBI Work Item Age nears reference SLE → prioritize unblocking and flag risk.
- Key authorization check fails → withhold DoD Done; mitigate by risk severity.
- Mandatory deliverable forecast crosses milestone → draft Decision Brief for authorities.
- Trial learners fail to finish enrollment → inspect UX and API errors before building course recommenders.

**Specific dates and thresholds must fit context**, never copied across products.

### 26.3. Contingencies Are Not Busywork

Sound contingencies **retire real risks** within authority. Building contract tests while waiting on sandboxes cuts later integration time. Coding unrelated screens just to "keep everyone busy" raises WIP without helping hit milestones.

## 27. Change Workflow Template Where Baselines Meet the Product Backlog

Unplanned requests can flow as follows:

~~~mermaid
flowchart TD
    A["New feedback / request / risk"] --> B["Describe behavior, evidence, and impact"]
    B --> C{"Affects obligations / price / milestones / quality?"}
    C -->|"Unclear"| D["Verify baseline and authority"]
    D --> C
    C -->|"No"| E["PO/Developers clarify and order within authority"]
    C -->|"Yes"| F["Analyze options, cost, milestones, risks"]
    F --> G["Submit to authority via change control"]
    G --> H{"Approved?"}
    H -->|"Yes"| I["Update baseline, forecast, backlog, tests"]
    H -->|"No"| J["Keep active commitments; pick valid alternative"]
    E --> K["Plan Increments and verify DoD"]
    I --> K
    J --> K
    K --> L["Gather feedback, measure, inspect next"]
    L --> A
~~~

### 27.1. Compact Change / Decision Brief

~~~text
Decision ID:
  ...

Context and evidence:
  ...

Impacted user behavior or obligations:
  ...

Related baseline / milestones / acceptance criteria:
  ...

Option A within current scope:
  Value, cost, risk, timeline ...

Option B requiring contract change (if any):
  Scope, price, milestones, quality, authority ...

Assumptions / uncertainty:
  ...

Forecast and Sprint Goal / Product Goal impact:
  ...

Authorized decision-maker:
  ...

Status: clarifying / pending approval / approved / rejected

Decision, rationale, effective date:
  ...

Items to update: baseline / backlog / tests / roadmap ...

Owner and review checkpoint:
  ...
~~~

This is a working template; **it does not replace mandated legal or procurement forms**.

### 27.2. Do Not Equate Opinions with Valid Decisions

A business rep saying "let's add email!" is useful feedback. It is not automatically **an approved budget, scope, or acceptance-criteria amendment**. Log and triage collaboratively; implementing blindly risks unauthorized obligations.

## 28. Misconceptions When Combining Predictive and Adaptive Planning

**1. "Predictive always opposes Agile."** Milestone and dependency plans help when risks demand forecasting; failure comes from refusing to adapt when new evidence arrives.

**2. "Adaptive means zero planning."** Product Goals, Sprint Planning, backlogs, and updated forecasts are active planning.

**3. "Hybrid means running every ceremony from every framework."** Pick practices serving goals rather than stacking bureaucracy.

**4. "If you have a Gantt chart, you cannot use Scrum."** Scheduling tools serve constraints; they do not decide whether a Scrum Team builds Increments and adapts effectively.

**5. "Having Sprints lets contracts change automatically."** Product Backlog authority differs from contract-amendment authority.

**6. "If price and date are fixed, scope is always flexible."** Scope may also be a hard contractual clause.

**7. "If all three variables are fixed, Agile guarantees delivering all of them."** No method manufactures extra time or deletes risk.

**8. "Milestone dates equal forecasts."** Committed milestones and evidence-based forecasts must stay distinct.

**9. "A slipping forecast means moving the deadline unilaterally."** Decisions require proper authority.

**10. "Detailing every task for 12 weeks removes risk."** Unverified task detail manufactures fake certainty.

**11. "Rolling wave means ignoring far-off items."** Far obligations, dependencies, and milestones stay tracked; only premature micro-detail waits.

**12. "Roadmaps replace Product Backlogs."** Roadmaps show direction; backlogs order and refine product work.

**13. "Backlogs replace legal baselines."** A backlog alone does not amend legal obligations.

**14. "All work should run sequentially across frontend, backend, and database columns."** Vertical slices cut queues and bring early feedback.

**15. "A mock UI counts as a Done Increment."** Insufficient if DoD demands real integration and verification.

**16. "Holding a testing Sprint at project end works fine."** Deferring tests raises late defect risk; continuous integration must stay active.

**17. "Scrum mandates story points or velocity."** Scrum prescribes neither.

**18. "Team velocities rank productivity."** Point scales vary by team and context; never compare directly.

**19. "Average throughput equals a guaranteed finish date."** Variance, work mix, and dependencies create uncertainty.

**20. "P85 cycle time works as a contractual SLA."** SLEs and contractual obligations differ.

**21. "Work Item Age 9/10 of SLE means 90% done."** Age measures elapsed time, not work progress.

**22. "Little's Law predicts P85 for one PBI."** Average laws yield neither percentiles nor single-item deadlines.

**23. "Cut WIP by renaming columns."** Measurement boundaries must mirror real work.

**24. "Gates only need pretty slide decks."** Gates add value only with real evidence and clear authority.

**25. "Sprint Review equals contractual acceptance."** Scrum Reviews and legal sign-offs share evidence yet carry distinct accountabilities.

**26. "Procurement must approve every PBI split."** Proper delegation lets teams adapt within bounds without endless queues.

**27. "Product Owners can lower DoD to meet dates."** Quality must never drop in Sprints; mandatory safety duties remain binding.

**28. "Prototypes and mocks let us skip live-service tests."** When DoD/acceptance demands live integration, mocks cannot substitute.

**29. "Nominal capacity is 100% new features."** Account for leave, support, tests, CI, quality, and incidents.

**30. "Buffers are extra money to spend freely."** Reserves must fit real budgets and authority.

**31. "Running more parallel projects makes everyone faster."** WIP and queues slow flow.

**32. "Small changes never need approval."** One small button can alter data obligations or acceptance criteria.

**33. "Skip CRs because CRs aren't Agile."** Proper change control protects collaboration and transparency.

**34. "90% tasks Done means 90% user value achieved."** Task ratios prove neither Increments nor outcomes.

**35. "Clicking enroll means learners started studying."** Define activation and observe real behavior.

**36. "One summary dashboard suffices for all decisions."** Weigh questions, context, data, risks, and authority.

**37. "Changing governance only means swapping tools."** Roles, authority, policies, and collaborative behaviors are central.

**38. "More sync meetings mean tighter control."** Meetings failing to decide or unblock just grow queues.

**39. "High risk means ignoring feedback and heads-down coding."** High risk typically demands *earlier* information within safe authorized bounds.

**40. "Before–after numbers prove causality."** Account for work mix, sample sizes, and confounders.

**41. "Hybrid is a badge guaranteeing success."** Results depend on operational design, people, and real risk handling.

## 29. Scenario Exercise A: Choosing Planning Approaches by Work Type

A team prepares a 12-week online learning platform launch. Work items:

| ID | Work Item | Characteristics |
|---|---|---|
| A | Partner SSO integration | Sandbox and access approvals carry external dates |
| B | Post-enrollment screen design | Learners disagree on preferred confirmation channel |
| C | Duplicate-enrollment prevention | Must protect data invariants and concurrency tests |
| D | SOW-mandated admin reports | Criteria exist in contract yet need detailed examples |
| E | Personalized course recommendations | Unverified outcome; unsure if in scope |
| F | Learner data migration | High risk; rollback and data permissions need checks |
| G | Ongoing production bug support | Exact volume unpredictable upfront |

### Questions

1. For each ID A–G, choose predictive, adaptive, or hybrid leaning and explain.
2. Which items need crisp milestones/criteria ahead of major development?
3. Which items need small discovery or spikes to cut uncertainty?
4. If many users ask for E yet it sits outside the SOW, can the team build it right away?
5. Why can neither C nor F be verified Done from passing unit tests alone?
6. Name two safe **parallel tracks** while awaiting SSO without faking Done reports.
7. Who orders the Product Backlog, who amends contracts, and who organizes execution?
8. Sketch a **conditional roadmap** for the first four weeks.

### Suggested Answers

**Q1:** A leans predictive on external dependencies/gates, while contract tests proceed incrementally. B leans adaptive via UX experiments. C is hybrid: invariants/DoD fixed, early technical spikes and vertical slicing. D is hybrid: binding deliverable yet incremental refinement and delivery. E is adaptive if discovery is authorized, potentially unapproved for build. F leans predictive on safety/migration planning combined with automated tests and incremental rehearsals. G fits Kanban with risk-based ordering and reserved capacity.

**Q2:** A needs sandbox/access milestones; D needs acceptance milestones and evidence; F needs data checks, backups, rollbacks, and sign-offs; C needs quality gates ahead of live launch.

**Q3:** B needs usability/prototypes; A needs API contract tests; C needs concurrency/retry spikes; E needs product-value and scope checks.

**Q4:** Not automatically. Log in Product Backlog/decision log, confirm discovery/build authority; if obligations/price/dates shift, route through formal approvals.

**Q5:** C requires database-layer concurrency and idempotency testing; F requires migration tests, legacy data checks, permissions, and recovery rehearsals. Unit tests alone miss live behavior.

**Q6:** Contract tests against approved mocks; UX flow on dummy data for usability checks; preparing test data or clarifying permission rules. **Never call live integration Done before DoD is met.**

**Q7:** Under Scrum, the Product Owner owns the Product Backlog; Developers self-manage execution; amending contractual obligations belongs to authorized signers per real governance.

**Q8:** Weeks 1–2 test enrollment and error flows in permitted envs, clarifying permissions/APIs; weeks 3–4 trial lesson-one entry and real integration **if sandbox opens**, otherwise update forecasts and retire other risks. Track binding milestones separately.

## 30. Scenario Exercise B: Bounded Calculations and Forecasting

A team has six weeks of throughput:

~~~text
3, 5, 4, 2, 6, 4 PBIs Done/week
~~~

Another Done item set has Cycle Times in working days:

~~~text
2, 3, 3, 4, 4, 5, 5, 5, 6, 6,
6, 7, 7, 8, 8, 9, 10, 11, 13, 18
~~~

16 fairly uniform PBIs remain in plan, including one integration item sitting at **12 days Work Item Age** blocked on a sandbox. Baseline requires delivering before an agreed milestone.

### Questions

1. What is the six-week average throughput?
2. From that average, what is the rough reference for 16 PBIs in weeks? Can you promise that date?
3. Compute median Cycle Time and nearest-rank P85/P95.
4. How can a reference SLE be phrased?
5. What does a 12-day Work Item Age mean against a 10-day P85 SLE?
6. Why is an unfinished item missing from Done-item Cycle Time samples?
7. Can Little's Law forecast P95 for a single item?
8. If the Product Owner wants to swap 4 mandatory PBIs for 4 new PBIs of equal count, what must you ask?
9. Draft an honest milestone risk report offering actionable options.

### Suggested Answers

**Q1:** \((3+5+4+2+6+4)/6=24/6=4\) PBIs/week.

**Q2:** \(16/4=4\) weeks is a **rough reference**, not a promise. History swung 2–6 items/week; backlog, capacity, dependencies, and work mix can shift.

**Q3:** Median **6 days**; nearest-rank P85 at position \(\lceil0.85\times20\rceil=17\) is **10 days**, P95 at position 19 is **13 days**.

**Q4:** "For defined PBI types and start-to-DoD boundaries, roughly 85% of items are expected to finish within 10 working days." Note this is a hypothesis from an illustrative sample needing updates as data grows.

**Q5:** The item passed the SLE threshold; unblock and inspect milestone risk. Never conclude individual delay odds are 85% or compute \(10-12=-2\) days left.

**Q6:** Cycle Time is complete only when items reach Done. Open items can drag on, making Done-only stats look rosy; watch Work Item Age too.

**Q7:** No. Little's Law links **averages** of WIP, throughput, and cycle time under fitting conditions, giving neither P95 nor individual deadlines.

**Q8:** Do the 4 new PBIs carry equivalent obligations/behavior/cost? Do they alter Product Goal, signed scope, quality, dates, or acceptance? Who holds approval rights? **Swapping 4 for 4 proves zero validity.**

**Q9 — Sample report:**

> "Historical average throughput is 4 PBIs/week, giving a rough 4-week reference for 16 remaining PBIs excluding full dependency variance. One integration item sits at 12 days Age waiting on the sandbox, past the 10-day P85 reference SLE. The team proposes unblocking with the partner, prioritizing integration testing, and refreshing forecasts upon sandbox delivery; if binding milestones face risk, options will escalate via authorized owners rather than altering baselines unilaterally."

## 31. Scenario Exercise C: Quality and Contracts Both Under Pressure

In the Sprint before term start:

| Item | Hypothetical Status |
|---|---|
| Normal enrollment | UI/API work in test env |
| Timeout retry | Not yet safe against duplicate writes |
| Authorization | Test fails against another account's data |
| Open first lesson | Not yet integrated with real entitlement API |
| Admin reports | Missing contractual evidence |
| Release gate | Mandatory safety approval absent |

One party urges:

> "To hit the date, skip authorization checks temporarily, mark all tickets Done, launch first, and patch later."

### Questions

1. Where does this proposal fail DoD and user-risk principles?
2. Is the Sprint Goal met if only UI runs?
3. What can Developers/PO adjust within authority without breaking obligations?
4. Can a limited pilot or feature flag launch? What conditions apply?
5. When must contract, security, or release authorities decide?
6. Draft a short Decision Brief listing **three valid or approval-requiring options**.
7. Post-Sprint, which metrics help forecast improvements rather than blaming people?
8. How must the team react if a bug impacts real data?

### Suggested Answers

**Q1:** Nothing marks Done without DoD; skipping authorization once bugs are known risks real data harm. Quality never drops inside Sprints.

**Q2:** Insufficient evidence. Sprint Goals target valuable outcomes, not screen/code counts. If permissions and confirmation remain unreliable, keep gaps transparent.

**Q3:** Re-plan engineering, prioritize bug fixes, lower WIP, swarm integration, adapt Sprint Backlog toward Sprint Goal; discuss scope with PO and check contract boundaries.

**Q4:** Only for slices that **meet DoD and every applicable safety/release condition**. Feature flags never sanitize leaky data paths.

**Q5:** Whenever changing milestones, deliverables, price, acceptance, data permissions, or mandatory release criteria; involve authorized owners per governance docs.

**Q6:** (A) Hold milestone and focus on retiring risks/gathering evidence if feasible. (B) Open only a DoD-compliant approved subset leaking zero data, if policy and contract allow. (C) Escalate milestone or obligation adjustments through formal change control if unachievable within authority. Never propose "drop DoD."

**Q7:** Work Item Age, blocked time by cause, Cycle Time, genuinely Done throughput, regressions, CI feedback time, usage outcomes, and stability; never rank Developers.

**Q8:** Protect users and data first, respond per authority, log timeline and evidence, recover safely, then investigate root causes and prevent recurrence. Never wait for Sprint Retrospective to handle active harm.

## 32. One-Page Hybrid Planning Template

Teams can maintain a concise **Hybrid Planning Brief** aligning planning tiers. This is an **educational template**, not a legal record or mandatory Scrum artifact.

~~~text
Product / value stream name:
  ...

Product Goal / outcome:
  ...

Users and problem:
  ...

Obligation baseline / authoritative sources:
  - Mandatory deliverables: ...
  - Budget/deadlines: ...
  - DoD/quality and compliance: ...
  - Authorized approvers: ...

Assumptions and uncertainties to test:
  - User demand: ...
  - Integration/engineering: ...
  - Resources/partners: ...

Milestones and governance gates:
  - Milestone: ...  Criteria: ...  Decision-maker: ...

Critical dependency paths:
  - Dependency: ...  Owner: ...  Deadline/trigger: ...

Rolling-wave plan:
  - Near: PBIs/acceptance examples targeting Done in 1–2 Sprints
  - Mid: capabilities and dependencies to clarify
  - Far: obligations, risks, and forecast ranges—no fake micro-detail

Forecasting data:
  - Workflow and measurement boundaries: ...
  - Throughput/Cycle Time/Work Item Age/WIP: ...
  - Scope and assumptions: ...
  - Scenarios/risks: ...

Feedback and verification:
  - Usability/research/outcomes: ...
  - CI/contract/integration tests: ...
  - DoD evidence: ...

Changes and decisions:
  - Clarifications within authority: ...
  - Items needing change control: ...

Guardrails:
  - Data, security, quality, permissions, sustainable pace: ...

Review cadences and checkpoints:
  - Daily/Sprint/Review: ...
  - Governance gate/contract checks: ...
  - Early-warning triggers: ...

Collaborators and next actions:
  ...
~~~

### 32.1. How to Use This Template

Never turn the brief into a 30-page document requiring signatures before every Sprint. Keep **just enough info for decisions** and update when:

- Baselines amend validly.
- Forecasts shift substantially.
- Dependencies appear or clear.
- New user data changes priority.
- A gate, DoD, or quality standard is affected.

### 32.2. A Short Planning Sync

Agenda prompts:

1. **Goals and obligations:** What stays fixed?
2. **Done:** Which value slices met DoD?
3. **New evidence:** What did users and systems reveal?
4. **Forecast:** Where do milestone risks sit, and how uncertain?
5. **Dependencies:** Who unblocks under what authority?
6. **Decisions:** What can the team act on now vs. needing sign-off?
7. **Guardrails:** Are any quality/data risks degrading?

Close with **actions and review checkpoints**, not mere status updates.

## 33. Checklist for Selecting and Operating Hybrid Plans

### A. Understand Context

1. **Product Goal:** Is user outcome clearer than a feature checklist?
2. **Obligations:** Which items are genuinely locked by contract or regulation?
3. **Authority:** Who reorders backlogs vs. who amends baselines?
4. **Uncertainty:** Are unknowns demand, engineering, or dependencies?
5. **Reversibility:** Which choices are hard to undo and need upfront proof?
6. **Permitted testing:** Do data, environments, and rights support discovery/spikes?
7. **Feasibility:** Is the plan at risk of failing to satisfy all constraints at once?

### B. Design the Plan

8. **Three tiers:** Are commitments, roadmaps/forecasts, and execution separated?
9. **Baseline:** Are original obligations and valid amendments preserved?
10. **Rolling-wave:** Near detailed; far kept directional with assumptions?
11. **Vertical slices:** Do PBIs deliver usable value rather than layer-only tasks?
12. **Dependencies:** Are owners, ready definitions, and target dates named?
13. **Critical path:** Are non-parallelizable chains identified?
14. **Risk work:** Are major uncertainties retired before irreversible steps?
15. **Quality work:** Are tests, CI, data, and security inside capacity/DoD?
16. **Buffers:** Do reserves fit real budget and authority?
17. **Gates:** Are criteria and decision-makers explicit?

### C. Data and Forecasting

18. **Workflow:** Are Start/Done, units, and item types clear?
19. **WIP:** Are open items and queues visible?
20. **Work Item Age:** Are unfinished items and blockers watched?
21. **Cycle Time:** Are distributions, long tails, and sample sizes inspected?
22. **Throughput:** Does it count only genuinely DoD-compliant items?
23. **SLE:** Are service expectations separated from contractual deadlines?
24. **Uncertainty:** Do forecasts show assumptions and ranges?
25. **Scope change:** Do forecasts refresh when PBI counts or types shift?
26. **Baseline gap:** Are variances between commitments and forecasts recorded?
27. **No metric abuse:** Are individuals never ranked by velocity/Cycle Time?

### D. Scrum, Kanban, and Engineering

28. **Sprint Goal:** Does a shared Sprint Goal exist and get inspected daily?
29. **Sprint Backlog:** Do Developers own adapting *How* inside Sprints?
30. **DoD:** Is unfinished work never labeled Done?
31. **Review:** Does it capture real feedback without conflating with acceptance sign-off?
32. **Kanban:** Do WIP and blocker policies fit?
33. **XP/CI:** Are edits integrated and tested frequently?
34. **Contract tests:** Are team/partner interfaces verified?
35. **Release:** Are rights, gates, rollbacks, and monitoring clear?

### E. Change Governance and Improvement

36. **Classification:** Are new asks bugs, clarifications, execution tweaks, or obligation changes?
37. **Change control:** Do out-of-authority items route properly?
38. **No build-first-sign-later:** Are unapproved constraint changes blocked from shipping?
39. **Traceability:** Are obligations, PBIs, tests, and sign-offs linked adequately?
40. **Security:** Are mandatory controls preserved under date pressure?
41. **Decision latency:** Do pending decisions have owners and due dates?
42. **Early warning:** Are milestone-risk alert triggers agreed?
43. **Product outcome:** Do users gain real value rather than just code?
44. **Guardrails:** Does speed leave data, defects, and pace unharmed?
45. **Retrospective:** Does data drive planning-policy improvements?
46. **Learning:** When assumptions fail, does the team adapt plans within authority instead of hiding data?

## 34. Summary: Predictive for What Must Be Committed, Adaptive for What Must Be Learned

There is no universal "70% predictive, 30% adaptive" ratio for every project. Sound combination starts from **the nature of each decision and real constraint**, never method labels.

| Pitfall Choice | Better-Grounded Choice |
|---|---|
| Lock every task on day one | Lock needed obligations; refine solutions progressively |
| Ignore contracts because "we're Agile" | Keep baseline and authority alongside Product Backlog |
| Follow plan charts while ignoring true state | Refresh forecasts from WIP, age, throughput, quality |
| Treat velocity as a hard promise | Forecast with data, distributions, and explicit assumptions |
| Deliver single-layer technical outputs | Ship vertical slices genuinely meeting DoD |
| Defer integration and testing until late | Use CI, XP, contract tests, and early risk reduction |
| Let deadlines crush quality | Protect DoD, security, and mandatory constraints |
| Treat Sprint Review as legal acceptance | Separate product feedback from contractual sign-off |
| Immediately add scope on customer asks | Classify, evaluate, and approve within authority |
| Never update plans | Keep baseline, update forecasts, manage variance |
| Route everything through a review board | Delegate routine changes; reserve gates for real risks |
| Call decision queues "slow Developers" | Measure blocked time and clear dependencies |
| Track only Done task counts | Inspect Increments, user outcomes, and quality |
| Hide late forecasts until final day | Escalate early with evidence and options |

**Remember:** A useful synthesis follows **Identify obligations and uncertainties → Set grounded milestones/criteria → Carve value slices → Retire risks early → Deliver DoD Increments → Measure flow and feedback → Update forecasts → Adapt within authority or propose formal changes → Repeat**. Within **AGILE_DEVELOPMENT**, Scrum keeps Product Goal, Sprint Goal, and Increments crisp; Kanban surfaces WIP, work item age, throughput, and queues; XP enables safe change via frequent testing and integration; Lean focuses on end-to-end flow over keeping parts busy. **Responsible prediction does not fight adaptability; disciplined adaptability sharpens forecasting without trading away constraints and obligations that must be respected.**

# Selecting Pilot Teams and Learning-Oriented Experiment Scopes

Which team should an organization choose first when wanting to “transform to Agile”? The strongest team so reports look good, the most struggling team so improvements show up quickly, or the largest team to prove scalability? If chosen poorly, three months later the organization may have held plenty of Daily Scrums, purchased backlog software, and trained new roles—yet still **not know whether the new way of working helps customers receive value earlier and more reliably**.

**A good Agile transformation pilot is not a rehearsal of a framework.** It is a **deliberate experiment in real work**, designed to answer important questions about product value, collaboration capability, technical quality, workflow, and organizational barriers. A pilot must be small enough to observe and adjust, yet real enough for the lessons to hold value.

This lesson belongs to the **Agile Transformation** chapter in the **AGILE_DEVELOPMENT** module. Its content applies Agile objectives: developing software adaptively through early feedback, incremental product delivery, and continuous improvement; practicing user stories, Product Backlogs, Scrum, Kanban, XP, and workflow metrics to choose suitable collaboration approaches.

**Learning objectives:** After this lesson, you will be able to:

- Distinguish **a pilot's learning purpose** from “proving Agile always succeeds.”
- Select pilot teams based on **real work, autonomy, leadership support, integration/release capability, dependency level, and representativeness**.
- Explain why picking **the easiest or the hardest team** can yield misleading conclusions without context.
- Scope experiments around **a user problem and a valuable slice**, avoiding rolling out too many ceremonies at once.
- Write **falsifiable hypotheses**, baselines, and outcome, flow, quality, and guardrail metrics.
- Select **Scrum, Kanban, XP, or a suitable combination of practices** for the work type instead of copying forms.
- Design **decision rights, coaching, stakeholder engagement, and feedback loops** so the pilot has a real chance to learn.
- Judge when to **keep, adjust, pause, stop, or expand** a pilot and what should not be generalized.

## 1. What Is an Agile Transformation Pilot?

**Agile transformation** is the process of improving how an organization recognizes needs, selects valuable work, builds and verifies software, collaborates, learns, and adapts. It can touch **team structure, decision rights, Product Management, engineering practices, prioritization, and operational policies**.

A pilot is a **bounded rollout scope** where the organization intentionally changes certain ways of working and gathers evidence on the results. It is not automatically the entire transformation.

| Perspective | Question | Signs |
| --- | --- | --- |
| **Installing ceremonies** | Do we have Daily, Sprint Planning, and a Scrum board yet? | Checks only attendance, role titles, and tooling |
| **Awareness training** | Do people understand Agile concepts? | Helpful, yet does not prove real work changed |
| **Piloting to learn** | Does changing how we coordinate help deliver better value, lower risk, and adjust faster? | Has hypotheses, real work, measurement, feedback, and decisions |
| **Evidence-based scaling** | Which prerequisites must exist before applying to other teams? | Identifies success mechanisms, limits, and organizational barriers |

**The destination is not “100% of teams use Scrum.”** An organization may need Scrum for product development with clear Product Goals, Kanban for continuous request streams, and XP practices to improve integration, testing, and small releases. Value comes from **evidence-based selection and application**, not the density of Agile terms on an org chart.

## 2. Start from a Problem Worth Solving, Not a List of Ceremonies

A statement like “We need Agile because other companies are doing it” is not enough to pick a pilot. Describe **current pain points and the outcomes the organization needs to change**.

### Four Examples of Real Problems

| Current state | Question to investigate | Desired observable outcome |
| --- | --- | --- |
| Requests take weeks to reach a user-testable build | Are there too many handoffs or overly large work batches? | Shorter time to feedback without lowering quality |
| Teams finish tasks yet product value stays low | Are needs misunderstood or does the backlog lack priority focus? | Users complete key tasks better |
| Integration frequently breaks | Missing CI, contract tests, vertical slices? | Usable Increments increase and regressions drop |
| Priority churn forces constant context switching | Unclear WIP management and decision rights? | Fewer unfinished items; steadier completion and sustainable pace |

Some issues stem from **rules outside the team**: project-locked budgets, lengthy approval gates, no release authority, or overlapping management directives. **Renaming Project Manager to Scrum Master will not fix those automatically**.

### Phrase the Problem in Observable Language

Instead of:

> “The team isn't Agile-mature enough.”

Clarify:

> “From when a learner need is prioritized until a usable Increment is ready for feedback usually takes too long; most time sits in integration and decision waits. The team wants to test smaller batch sizes, a clearer Product Backlog, and early integration to shorten feedback loops while protecting learner data.”

The second statement identifies **the unit of observation, testable mechanisms, and quality constraints**. That forms the foundation for team selection.

## 3. Distinguish Outcome Hypotheses from Process Hypotheses

A strong pilot does not just say “after three Sprints we'll be faster.” You need at least two layers of hypotheses.

**Outcome hypothesis:**

> “If learners receive reliable small improvements and get validated earlier, the rate of resuming from saved progress will improve without increasing data defects.”

**Process hypothesis:**

> “If the team uses one clearly ordered Product Backlog, vertical slicing, and continuous integration testing, clarification and integration wait times will drop, allowing Increments meeting the Definition of Done to reach learners sooner.”

These two hypotheses can diverge:

- **Flow improves yet outcome stays flat:** maybe the product solution misses the need, exposure is too low, or the observation window is too short.
- **Outcome rises while incidents spike:** cannot count as sustainable success if guardrails are breached.
- **Neither outcome nor flow improves:** hypothesis may be wrong, trial adoption incomplete, or organizational barriers are blocking change.
- **Flow improves and quality holds on sparse data:** positive signal, **not enough evidence to generalize**.

### Testable Hypothesis Template

~~~text
SUBJECT:
  Team building save/resume progress capability
  for learners with unfinished lessons.

PROBLEM:
  Items wait long for clarification, review, and integration.

PROPOSED CHANGE:
  One clearly ordered Product Backlog, vertical slices,
  contract tests, and CI on every change.

EXPECTED MECHANISM:
  Fewer handoffs, less rework, earlier defect detection.

EXPECTED OUTCOMES:
  Shorter end-to-end lead time / time to feedback;
  learners get to validate features earlier.

GUARDRAILS:
  No increase in progress-loss bugs, unauthorized access,
  overtime load, or severe incidents.

EVALUATION:
  Compare against baseline using identical definitions;
  log context and concurrent changes.
~~~

**Stating hypotheses before seeing metrics** prevents picking whichever metric looks best afterward and calling the pilot a win.

## 4. What Makes a Suitable Pilot Team?

A pilot team need not be perfect, yet must have **conditions to run a real experiment**. Picking a team just because a manager likes Agile or staff already know Scrum meetings is insufficient.

### Team Selection Criteria

| Criterion | Why it matters | Check question |
| --- | --- | --- |
| **Real problem and value** | Pilot must answer an investment-worthy question | Does the team own a user journey or service needing improvement? |
| **Increment delivery capability** | Finishing local tasks alone cannot measure value | Can they integrate and verify an end-to-end slice? |
| **Appropriate decision rights** | Cannot experiment if every edit crosses multiple tiers | Who decides work order, execution approach, and release? |
| **Leadership support** | Org-level barriers need authorized solvers | Who can clear blockers outside team authority? |
| **Voluntary buy-in and learning commitment** | Improvement requires candid participation | Can the team debate, challenge assumptions, and surface risks? |
| **Intentional representativeness** | Results must inform future scaling contexts | How does this team resemble or differ from follow-on teams? |
| **Manageable dependencies** | Too many dependencies drown out signals | Are there a few real risks to learn from without being impossible? |
| **Sufficient technical skills and support** | Never drop quality just to “run Scrum” | Do tests, CI, environments, and help exist as needed? |
| **Observable data** | Cannot conclude anything if baselines or outcomes stay fuzzy | Can flow, quality, and user feedback be measured? |
| **Safety and appropriate risk** | Pilots must not subject customers to uncontrolled failures | Are guardrails, safe rollouts, and halt rights in place? |

**No team scores maximum on every criterion.** What matters is knowing **strengths, gaps, and needed support**; a struggling team can still fit if the main barrier is precisely what the organization wants to learn how to remove.

## 5. Pick a Representative Team, Not a “Showcase Team”

Three common unbalanced choices:

1. **Best team with fewest dependencies:** Easy to report wins, yet results may not apply to average teams facing systemic blocks.
2. **Most troubled team lacking authority in active crisis:** If the pilot fails, the organization cannot tell Agile-practice flaws apart from harsh initial conditions.
3. **Largest or highest-profile team:** Draws attention, yet organizational complexity slows learning loops to a crawl.

### Avoiding Selection Bias

First describe **“the conditions most target teams face”**: product type, dependency load, skills, deployment rights, quality risk, geographic spread, and leadership backing.

Then choose a team that can:

- Deliver a real slice within measurable bounds.
- Face **a few typical barriers**, enough to practice removing them.
- Hold enough authority or **a clear delegation path** to avoid endless waiting.
- Have capability and safety to test adjustments.
- Document **known differences** from subsequent teams.

### Do Not Let One Team “Represent Everyone”

A web product team with a dedicated Product Owner and clean pipeline **does not automatically represent** a compliance-heavy team or a 24/7 incident team. When generalizing, state:

> “Vertical slicing and early integration appear well-suited for teams with user-facing features, release rights, and similar pipelines. We lack evidence it works the same way for teams waiting on external vendors or handling continuous arrival demand.”

Good pilots establish **applicability conditions and limits**, not “the universal company Agile playbook.”

## 6. Candidate Team Evaluation Matrix

A brief matrix helps stakeholders explain choices using evidence rather than a lead's reputation. Never turn it into a staff-competence test.

### Illustrative 1–3 Descriptive Scale

- **1 — Missing essential prerequisites:** e.g., no verification rights or no access to user feedback.
- **2 — Pilotable with added support:** e.g., one integration dependency exists, yet an accountable owner is assigned.
- **3 — Conditions fairly clear:** Capable of testing within stated scope at manageable risk.

Hypothetical example across three teams:

| Criterion | Team A: learning features | Team B: platform operations | Team C: data migration |
| --- | ---: | ---: | ---: |
| Observable problem / outcome | 3 | 3 | 2 |
| Real slice available to test | 3 | 2 | 1 |
| Decision rights and support | 2 | 2 | 1 |
| Manageable dependencies | 2 | 2 | 1 |
| Quality / safety capability | 3 | 3 | 2 |
| Reasonably early feedback possible | 3 | 2 | 1 |
| **Illustrative total** | **16** | **14** | **8** |

**These scores are neither objective measurements nor a team leaderboard.** Team A may fit an initial pilot on valuable product slicing; Team B may fit a separate **Kanban / incident-flow** pilot with different questions; Team C should not be forced into a process pilot while hard-to-reverse data changes lack safety controls.

### Dig Deeper Than Total Scores

- If Team A is picked, **which barriers need leadership support** so lack of authority does not sink the pilot?
- Does Team B have **different learning goals** needing its own pilot rather than matching Team A's outcomes?
- What does Team C need to become a **safe future candidate**?
- Is Team A too privileged compared to the teams slated for expansion?

**Do not automatically pick the highest score.** A mandatory condition like security, usable Increments, or feedback access **cannot be offset by high marks elsewhere**.

## 7. Secure Organizational Support Commitments Before Starting

A classic transformation mistake is **making the team accountable for improvement while keeping every external barrier intact**. For example, demanding continuous releases while enforcing a monthly release board, or demanding stable Sprint Goals while managers inject ad-hoc work anytime.

### Commitments to Make Explicit

| Commitment | Why needed | Verification signal |
| --- | --- | --- |
| **Product prioritization rights** | Prevents competing managers from pushing clashing lists | One accountable backlog orderer explaining trade-offs |
| **Protect pilot capacity** | Avoids piling pilot duties on top of unchanged workloads | Explicit capacity, on-call, and incident agreements |
| **Workflow adjustment authority** | Cannot test WIP caps or review flow if every tweak needs approvals | Team holds agreed self-management bounds |
| **Clearing external blockers** | Infrastructure dependencies, release rights, budget rules | Authorized leaders respond within reasonable windows |
| **Engineering support** | Quality needs CI, tests, environments, and skills | Real resources allocated, not just classes |
| **Experiment safety** | Reporting bugs must be encouraged rather than hidden | Halt mechanisms and blameless post-incident reviews |
| **Time to learn** | Cannot judge from one week or one meeting | Scheduled review gates and adequate observation windows |

### Leaders Do More Than “Kick Off the Pilot”

Helpful actions include:

- Never using **velocity, commit counts, or hours online** as individual reward/punishment KPIs during the pilot.
- Publishing **conditions and decision rights** delegated to the team.
- Reviewing organization-wide backlogs to **eliminate conflicting priority mandates**.
- Stepping up to resolve barriers within executive authority instead of telling the Scrum Master to “figure it out.”
- Accepting that pilot findings may **disprove the initial hypothesis**.

**A pilot only allowed to “report success” is not a credible learning experiment.**

## 8. Choosing Appropriate Team and Product Boundaries

To learn about incremental software development, choose a scope where **users can benefit from an Increment** or at least verify a concrete business outcome.

### Scopes That Are Too Narrow

- Trying only Daily Scrum for a technical writing group with zero authority to alter work intake.
- Putting tickets on a board without permission to limit WIP or change priority order.
- Building an internal API without knowing which client consumes it or when it integrates.
- Training on user stories without a Product Owner or business expert available to answer questions.

These may serve as **prep steps**, yet are insufficient to evaluate end-to-end Agile transformation outcomes.

### Scopes That Are Too Broad

- Simultaneously changing org charts, budgeting, architecture, and tooling across dozens of teams.
- Swapping frameworks, release policies, and metrics in a single day with no baseline.
- Trying so many “new practices” at once that when outcomes shift **nobody knows what worked**.

### Just-Right Boundaries

A solid choice usually looks like:

> “A team or coordinated group capable of producing **an integrated product slice**, receiving feedback from real users/stakeholders, and tuning practices across a few short cycles under verifiable quality policies.”

If the team depends on another unit to ship, bring **that dependency boundary into the pilot plan**: contracts, environments, wait times, and unblocking owners. Never pretend a team has end-to-end autonomy when it does not.

### Scrum Has Specific Structural Rules

Per the **Scrum Guide 2020**, a Scrum Team is a **self-managing, cross-functional unit** comprising **Product Owner, Scrum Master, and Developers**, typically **10 or fewer people**, focused on one Product Goal. When multiple Scrum Teams work on **one product**, they share **one Product Goal, Product Backlog, Product Owner, and Definition of Done**.

Not every pilot must use Scrum. Yet if you call a pilot a **Scrum pilot**, preserve its core accountabilities, events, artifacts, and commitments rather than renaming a task-reporting setup as Scrum.

## 9. Scope Around a Valuable Slice, Not a Department

**Example:** Learners with unfinished lessons often have to hunt for their spot upon logging in. Some propose piloting “rebuild the entire learning platform,” while others suggest “use a Scrum board just for backend.”

A more learnable option:

> **Pilot:** Improve the “unfinished lesson → reliable progress save → return to exact spot” journey on one connected course group, with safe data, user feedback, and agreed release capability.

### What Does a Vertical Slice Include?

~~~text
Learner completes a step
  -> UI sends save request
  -> Service validates state per contract
  -> Data persisted durably per requirement
  -> Learner reopens on same account
  -> Restores exact confirmed progress
  -> Observe success/errors and feedback
~~~

The slice need not support all course formats, multi-device offline sync, or every conflict policy upfront. Yet it **must be correct and safe** under current constraints: authorization, persistence, error handling, and tests.

### Intentional Scope Table

| In pilot scope | Out of initial cycle scope | Rationale |
| --- | --- | --- |
| One connected save/restore journey | Multi-device offline sync | Unvalidated need for the initial slice |
| Clear, meaningful save-state contract | Plugin framework for every progress rule | Avoid speculative over-engineering |
| Integration with current auth and storage | Replacing the entire database layer | Avoid unnecessary migration risk |
| Unit/integration tests and DoD | Automating every hypothetical future test | Risk-appropriate verification |
| Controlled exposure to a learner cohort | Enabling for 100% of users on day one | Time to observe and safe stop capability |
| Outcome/quality/flow metrics | Individual Developer ranking dashboard | Measure system improvement, not staff surveillance |

**Currently out of scope does not mean “never do.”** The Product Backlog adapts as new evidence and needs emerge. If known risks require pulling an “out-of-scope” item forward for safety, update boundaries instead of hiding behind YAGNI.

## 10. Pilot Scope Covers Both Working Practices and Verifiable Product Slices

Some pilots state only “build feature X” without saying **what working change is being tested**. Others state only “start using Scrum” without product outcomes. Connect both layers.

### Two Backlogs or Two Layers of Work?

In Scrum, the ordered **Product Backlog** serves product improvement. Process improvements like **testing WIP limits, tuning refinement, or fixing CI** can be managed appropriately with visible capacity, without creating a rival “second backlog” fighting product priority. Technical improvements impacting the product can be Product Backlog Items if aligned with the Product Owner and context.

| Layer | Pilot content | Result to verify |
| --- | --- | --- |
| **Product** | Reliable Continue Learning slice | Learners resume smoothly; errors do not rise |
| **Workflow** | Small PBIs, WIP limits, lower review/integration waits | Cycle time, Work Item Age, time to feedback |
| **Engineering** | TDD/BDD at key boundaries, CI, contract tests | Regressions, integration correctness, releasability |
| **Collaboration** | PO and Developers align on examples early; shared decision records | Fewer late questions and misunderstanding rework |
| **Organization** | Path to clear environment blockers and release rights | Lower waits outside team authority |
| **Learning** | Learner observation, Sprint Review, or suitable feedback loops | Product Backlog adapted via evidence |

### Limit Simultaneous Changes

Swapping all tools, team topology, tech stack, and policies at once makes **interpreting results nearly impossible**. Conversely, changing one tiny ceremony too small to **touch the real bottleneck** proves nothing.

A balanced choice is **a coherent bundle of related mechanisms**, e.g., backlog clarification + vertical slicing + early CI to cut time from request to Increment. Record bundled changes and never credit one lone practice for the entire outcome without a design that supports it.

## 11. Picking Experiment Types: Not Every Change Is “Safe to Fail”

A **safe-to-fail experiment** is a bounded trial where, if the hypothesis is wrong, consequences stay contained and the organization gains knowledge. “Safe to fail” **never means** risking user data corruption, dropping security, or ignoring legal duties.

### Classifying Risk Levels

| Level | Example change | Control mechanism |
| --- | --- | --- |
| **Easily reversible, low impact** | Testing a workflow board or refinement format | Baseline, discussion, and review |
| **Cross-team workflow impact** | Changing pull/WIP policy or urgent intake rules | Agree on decision rights; monitor load and dependencies |
| **User behavior impact** | Changing save-status messaging | Meet DoD, test, controlled rollout |
| **Hard-to-reverse data / architecture** | Progress schema migration or account ID changes | Research, migration tests, backup/recovery, proper sign-offs |
| **Severe security or safety risk** | Dropping permission checks for speed | Never run as a pilot; protect mandatory requirements |

### Require a Response Plan

~~~text
EXPERIMENT:
  Grant an eligible learner cohort access to the new resume journey.

ENABLEMENT GATE:
  Increment meets DoD, key tests, and valid telemetry.

GUARDRAILS:
  No data leaks, no false save-success messages,
  reliability and latency within agreed standards.

DETECTION CHANNELS:
  Monitoring, app errors, support feedback, data audits.

HALT AUTHORITY:
  Incident/rollout role per existing policy.

ON INCIDENT:
  Narrow scope / disable capability as appropriate;
  protect and recover data per procedure;
  notify and investigate root causes.

EXPANSION CRITERIA:
  Guardrails hold and sufficient evidence exists for next decision.
~~~

**Toggling a feature flag off does not automatically fix corrupted data already written.** Safe release design must account for hard-to-reverse effects and recovery, not just on/off switches.

## 12. Baseline: Knowing What “Before the Trial” Looked Like

Without a baseline, reporting “post-pilot cycle time is 6 days” reveals neither improvement nor decline. Baselines must be **reasonably consistent** across units, workflow, and observation windows.

### Signals Worth Recording Pre-Pilot

| Lens | Example baseline | Reading conditions |
| --- | --- | --- |
| **Product outcome** | Share of eligible learners resuming accurately | Cohort, 7-day window, exposure, verification rule |
| **Flow** | Cycle time distribution, throughput, WIP, Work Item Age | Started/Done, work types, calendar vs. working days |
| **Waits & dependencies** | Wait times for clarification, review, environments, release | Blocked reasons and handoff points |
| **Quality** | Post-release defects, regressions, severity | Traffic volume and defect-detection capability |
| **Reliability** | Save/read success rate, incidents, recovery time | Technical contracts, relevant SLIs/SLOs |
| **Sustainability** | On-call load, interruptions, recurring overtime | Aggregated, voluntary, privacy-respecting data |
| **Learning speed** | Need recognition to trustworthy usage feedback | Separate release timing from mature outcome windows |

### You Do Not Need “Perfect” Data to Begin

If existing tooling omits Work Item Age, **define it starting today** and observe across early Sprints while noting the lack of historical baseline. Never invent retrospective numbers to fill gaps.

When numbers are sparse, supplement with **journey maps, interviews, incident analysis, and business examples**. State uncertainty instead of waiting for a massive analytics warehouse before learning.

### Never Measure the Wrong Endpoints

| Quantity | Example boundaries |
| --- | --- |
| **PBI cycle time** | From entering “In Progress” to meeting DoD |
| **Delivery lead time** | From need selected/prioritized to usable Increment |
| **Time to release** | From change selection to live user enablement |
| **Time to feedback** | From forming hypothesis to usable data/feedback |
| **Outcome window** | E.g., seven days after eligible user exposure |

Do not use one label “lead time” for all five measures and compare them loosely. **Align start, finish, and unit** first.

## 13. A Small, Balanced Pilot Metric Set

Do not burden teams with dozens of KPIs. A concise set answers three questions: **do users benefit, do teams deliver value earlier, and are quality and pace sustainable?**

### Sample Scorecard

| Category | Metric / question | Role |
| --- | --- | --- |
| **Primary outcome** | Share of eligible learners resuming successfully within 7 days | Verify value |
| **Primary flow** | End-to-end lead time or cycle time of comparable slices | Check flow speed |
| **Dependencies** | Blocked time and Work Item Age | Spot delay mechanisms |
| **Quality** | Progress-loss bugs, regressions, contract tests | Guardrail and diagnosis |
| **Reliability** | Save/read SLI, incident severity, recovery time | Operational guardrail |
| **Sustainable pace** | Interruptions/on-call, voluntary workload feedback | Prevent buying speed with overtime |
| **Learning** | Time to feedback, evidence-based backlog shifts | Check adaptability |

### Separate Outcome Metrics from Activity Metrics

- **“Held 10 Sprint Plannings”** is an activity signal, not proof of useful Sprint Goals.
- **“Completed 150 story points”** is an internal estimate/completion count, not user value.
- **“Resume rate rose without increasing bugs”** is a useful outcome signal when properly measured with stated limits.
- **“API questions clarified early; blocked time dropped”** explains a mechanism behind flow gains.

**Never turn outcomes into individual reward/punishment KPIs.** Rigid metric incentives drive re-counting or hiding bugs, destroying the pilot's ability to learn.

## 14. Defining Metrics So Everyone Means the Same Thing

A **metric contract** keeps Product Owners, Developers, operations, and stakeholders from arguing over mismatched denominators.

### Example Contract for “Successful Resume”

| Field | Example |
| --- | --- |
| **Name** | Successful Resume Within 7 Days |
| **Unit** | Eligible unique learners, not button clicks |
| **Cohort entry** | Has an unfinished lesson prior to entering observation scope |
| **Numerator** | Eligible learners with at least one verified accurate resume within seven days |
| **Denominator** | Total eligible learners in cohort who completed full seven-day window |
| **Observation start** | Cohort entry or pre-defined experience assignment |
| **Data sources** | Exposure events, read/write results, lesson-resume events |
| **Exclusions** | Only pre-defined, justified exclusion rules |
| **Guardrails** | Data corruption, permissions, latency, user-impacting incidents |
| **Limitations** | Unexposed users or missing telemetry can skew analysis |

Formula:

\[
\text{Successful resume rate}
=\frac{\text{Eligible learners resuming successfully within 7 days}}
{\text{Total eligible learners in mature cohort}}
\times100\%.
\]

**Do not restrict the denominator to users who clicked the button** when measuring impact across the whole eligible cohort. Doing so omits users who never saw, understood, or used the feature.

### Data Quality Checks

Teams must verify:

1. Does the “saved” event fire only after confirmed persistence?
2. Do retries, double clicks, or multi-device sync create duplicate events?
3. Are client logs dropped by networks or ad/tracker blockers?
4. Which timezone governs cutoffs, and how are late events handled?
5. Who can view the data; are unnecessary personal fields collected?

**Pseudonymous IDs can still count as personal data if linkable**; obey privacy policies, purpose limits, access controls, and retention rules.

## 15. From Flow Metrics to Lessons on Work Organization

Kanban offers practical measures for understanding what actually changed:

- **WIP (Work in Progress):** Started items not yet Done.
- **Throughput:** Items finished per interval in consistent units.
- **Cycle time:** Elapsed time from Started to Done in the workflow.
- **Work Item Age:** Elapsed time since Started for open items.

### Illustrative Metric Example

Pre-pilot, five comparable stories finished with cycle times of **3, 5, 7, 9, 16 days**:

- Mean = (3 + 5 + 7 + 9 + 16)/5 = **8 days**.
- Median = **7 days**.
- The 16-day story likely hit a blocker worth examining.

Post-pilot, five stories finished in **3, 4, 5, 6, 7 days**:

- Mean = **5 days**.
- Median = **5 days**.

**Completion times look shorter in the example**, yet **five samples per period** cannot support firm conclusions. Inspect story types, ticket splitting, Started/Done boundary shifts, team capacity, incidents, and **stalled open items**.

### Work Item Age Reveals Unfinished Work

If a PBI has been open **20 days** and remains undone, it disappears from completed-item cycle time charts. Never exclude it while declaring “the team got faster.” Check **Work Item Age, blocked time, and WIP** over the same window.

### Little's Law as an Average Relationship

In a workflow system with consistent boundaries and reasonable stability:

\[
\text{Average WIP}
=\text{Average Throughput}\times\text{Average Cycle Time}.
\]

With average WIP of **12 items** and average throughput of **3 items/week**, average cycle time corresponds to **4 weeks**. Yet **capping WIP does not guarantee throughput holds steady or that every PBI finishes in four weeks**. It is a conditional statistical relationship, not a formula for rigid per-item deadlines.

## 16. Measuring User Outcomes Without Mistaking Correlation for Causation

Suppose eligible learner resume rate climbs from **42% pre-pilot to 49% post-pilot**. That shows an **observed 7 percentage-point difference** under consistent measurement, yet does not prove the pilot caused all gains.

Concurrent shifts could include:

- Study-reminder campaigns, pricing changes, or course content updates.
- Exam seasons, holidays, or different incoming learner mixes.
- App versions and feature exposure coverage.
- Telemetry bug fixes or changed success criteria.
- Prioritizing an unusually active user segment for the pilot.

### Levels of Evidence

| Method | Useful for | Insufficient for |
| --- | --- | --- |
| **Before / after** | Spotting shifts and forming hypotheses | Certain causal attribution |
| **Cohort / segment analysis** | Seeing which subgroups differ | Eliminating all unobserved bias |
| **Interviews / usability tests** | Understanding usage, confusion, motivation | Projecting population-wide rates from few users |
| **Randomized controlled A/B** | Estimating impact under valid design | Automatically guaranteeing guardrails or extrapolating across segments |
| **Canary / gradual rollout** | Containing release blast radius | Proving causation by itself |
| **Incident / quality analysis** | Verifying reliability and defect mechanisms | Measuring long-term product value alone |

Process pilots can rarely **randomize an entire organization's way of working**; multiple factors shift at once. Interpret findings through **mechanisms, plausibility, multi-source evidence, and generalization limits**, rather than claiming absolute causation from one chart.

### When Results Disappoint Expectations

If flow speeds up while learners still fail to return, that is **valuable learning**, not necessarily proof to scrap every practice. Maybe the team ships faster yet **the solution still misses the need**, or exposure/timing needs adjustment. The Product Owner adapts value hypotheses while engineers keep practices proven to help quality.

## 17. Designing Pilot Duration and Learning Loops

A pilot needs **loops short enough to course-correct before costs pile up**, yet long enough for meaningful observation. There is no universal rule that “pilots must last 90 days” or “two Sprints is enough.”

### Separate Two Time Horizons

1. **Practice enactment time:** Time for the team to align on norms, adjust workflow, establish tests/CI, and ship real slices.
2. **Outcome measurement time:** An outcome like 28-day learner retention **cannot be judged after three days**; wait for an appropriate window.

For illustration, we use an **example four-Sprint plan with two-week Sprints**, purely as a sample timeline. In Scrum, a Sprint is **one month or less**; pilots pick cadences suited to reality.

### Illustrative Pilot Schedule

| Phase | Focus | Evidence / outputs needed |
| --- | --- | --- |
| **Pre-Sprint 1** | Align problem, team, rights, scope, baseline | Short pilot charter, Product Goal, metric contracts, guardrails |
| **Sprint 1** | Deliver small slice; check backlog and integration env | DoD Increment or blockers with causes and owners |
| **Sprint 2** | Early feedback, example alignment, CI/WIP tweaks as needed | Wait times, defects, lessons learned |
| **Sprint 3** | Controlled integration and release per safety rules | User feedback, exposure, quality signals |
| **Sprint 4** | Review outcomes/limits, decide next adjustment | Contextual baseline comparison, next-cycle decision |
| **Post-pilot if needed** | Close longer outcome windows | Follow-up findings; never force premature conclusions |

**Do not cram every goal inside four Sprints.** If Sprint 1 hits a security flaw, fix it immediately; if an outcome needs 28 days, report **insufficient evidence yet** with a review date instead of inventing conclusions.

### Three Checkpoints

- **Safety check:** Must we pause now to protect users or staff?
- **Learning check:** Are we capturing the right data to test our hypotheses?
- **Scope check:** Should we adjust the backlog/slices as new insights arrive?

An adaptive pilot **allows updating practices and work order on evidence**, while logging changes for later analysis.

## 18. Feedback Loops at Three Levels

Agile cannot live solely in a program-end wrap-up meeting. Pilots need **inspection cadences close to information and accountability**, without adding three layers of status reporting.

~~~mermaid
flowchart TD
    A["Team: work, tests, CI, blocked items"] --> B["Increment and user feedback"]
    B --> C["Product Goal, priorities, value hypotheses"]
    C --> D["Organization: authority, dependencies, policy, capacity"]
    D --> E["Remove barriers / adjust working conditions"]
    E --> A
    B --> A
    C --> B
~~~

| Learning level | Key question | Reasonable action |
| --- | --- | --- |
| **Team / engineering** | Do small changes meet DoD, integrate, and cut waits? | TDD/BDD, CI, refactoring, WIP, collaboration |
| **Product / user** | Are slices valuable, used, and producing outcomes? | Adapt Product Backlog, examples, rollout |
| **Organization** | Which policies or structures block delivery/learning? | Delegate authority, adjust approvals, fund capability, cut dependencies |

### Separate Information from Decision Rights

A dashboard showing rising Work Item Age is a **signal to investigate**, not automatic proof of lazy effort. The Product Owner can reorder the Product Backlog on value; Developers can adjust implementation; leadership may need to clear barriers outside team authority.

**Never route every question through an “Agile Transformation Board.”** If teams need committee sign-off to tweak refinement or low-risk code reviews, the pilot adds queues instead of adaptability.

## 19. If Choosing Scrum: Piloting Transparency, Inspection, and Adaptation

Scrum defines accountabilities, events, artifacts, and commitments. Choosing Scrum makes sense when a team has **a clear product or product scope, a valuable Product Goal, and iterative Increment delivery**.

### Accountabilities Are Not Cosmetic Titles

| Accountability | What to verify in the pilot | Anti-pattern |
| --- | --- | --- |
| **Product Owner** | Can maximize value, manage the Product Backlog, and connect stakeholder feedback? | Merely writing tickets handed down by managers |
| **Developers** | Self-manage execution plans, create DoD Increments, adapt toward Sprint Goal? | Receiving daily granular task assignments from managers |
| **Scrum Master** | Builds Scrum understanding, team effectiveness, removes impediments appropriately? | Tracking attendance or acting as meeting secretary |

### Purposeful Events

| Event | Pilot learning question |
| --- | --- |
| **Sprint Planning** | Does the Sprint Goal connect to the Product Goal and realistic capacity? |
| **Daily Scrum** | Do Developers inspect progress toward the Sprint Goal and adapt plans? |
| **Sprint Review** | Do Scrum Team and stakeholders inspect the Increment and adapt product direction via feedback? |
| **Sprint Retrospective** | Does the team improve quality/effectiveness with concrete tested changes? |

The **Definition of Done** protects calling an Increment complete. Code-complete PBIs lacking DoD tests or integration **must never count as finished Increments** just to polish Sprint charts.

### Do Not Turn a Scrum Pilot into Rote Checklist Compliance

A team can follow exact meeting times and structures while avoiding tough questions in Sprint Review or lacking authority to edit the backlog. In that case, **learning has not occurred** despite punctual meetings.

Scrum Guide 2020 sets maximum timeboxes for a one-month Sprint: Sprint Planning **8 hours**, Sprint Review **4 hours**, Sprint Retrospective **3 hours**, Daily Scrum **15 minutes**. These are **caps, not required durations**, and never replace each event's purpose.

## 20. If Choosing Kanban: Piloting Continuous Demand and Bottlenecks

For operations or support groups facing continuous arrival streams, **Kanban** may fit far better than forcing every request into fixed Sprint commitments. Kanban can also complement Scrum.

### A Pragmatic Kanban Pilot

1. **Define the current workflow**, from eligible request intake to Done.
2. **Visualize all work**, including incidents, bugs, support, and improvements.
3. State **explicit pull policies, priority tiers, expedite rules, and Done criteria**.
4. Measure **WIP, throughput, cycle time, Work Item Age**, and blocked time.
5. Test appropriate WIP caps; help near-Done work finish before pulling new items.
6. Verify quality and sustainable pace rather than hiding bug tickets to inflate flow.
7. Set **SLE (Service Level Expectation)** from historical data, stating range and confidence.

### Example

An operations team has 18 open items and throughput of 3/week. Under **relative stability and consistent units**, Little's Law corresponds to an average cycle time of **6 weeks**.

If the pilot cuts WIP to 12 while throughput **holds at 3/week**, average cycle time corresponds to **4 weeks**. This is **a conditional illustration**, not proof that capping WIP automatically preserves throughput or finishes every request in four weeks.

### Preserve Quality Verification

An ops queue can shrink ticket close times by shifting bugs to “waiting on someone else” or closing before verification. That **is not real flow improvement**. Keep Done boundaries and defect counting honest.

## 21. XP and Technical Capability Cannot Be Ignored

Agile transformations often stall when events change while **capability to build reliable Increments** stays weak. Helpful XP practices:

| Practice | Impact mechanism | Observable signal |
| --- | --- | --- |
| **TDD** | Tests small behavior before/alongside coding for fast feedback | Fewer regressions, safer refactoring |
| **BDD / Example Mapping** | Business, dev, and test align on concrete examples | Less misunderstanding rework, clear acceptance |
| **Continuous Integration** | Integrates small changes frequently | Integration breaks spotted early |
| **Refactoring** | Keeps structure understandable and changeable | Lower fix costs/regression risk in context |
| **Pair programming** | Challenges designs, spreads knowledge | Less expert bottlenecking, earlier bug catches |
| **Small releases** | Cuts batch sizes for faster user feedback | Shorter time to feedback, fewer outages, better recovery |

**TDD does not guarantee correctness by itself**; tests need solid assertions, and integration boundaries and non-functional quality still need protection. **Green CI alone does not prove** durable persistence, proper authorization, or user outcomes.

### Should You Swap Tech Stacks During a Pilot?

Not necessarily. If using Java and a working CI server, usually **start by improving tests, slicing, and integration contracts** rather than swapping stacks just to “be Agile.” If current tooling truly blocks progress, log a technical hypothesis and run a bounded spike.

## 22. Coaching, Shifting Roles, and Psychological Safety

A team may know the Scrum Guide yet still feel awkward **raising unclear questions, self-managing technical choices, and sharing Increment accountability**. Coaching works when it helps people **see problems and practice new capabilities**, not when policing who is “most Agile.”

### Forms of Enablement

- **Teaching:** Explaining roles, Scrum events, Kanban metrics, or test techniques as needed.
- **Mentoring:** Sharing experience and practice options from similar contexts.
- **Coaching:** Asking questions that help the team analyze the system, decide, and learn from feedback.
- **Facilitation:** Keeping discussions purposeful, inclusive, and decision-oriented.
- **Technical enablement:** Hands-on pairing in CI, BDD, testing, and release engineering—not just meeting skills.

### Avoid Turning the Pilot into a Performance Contest

- Never use vague **“Agile maturity” levels** to judge personal character or worth.
- Never score quieter members in Retrospectives as “uncooperative.”
- Never hide incidents to keep pilot charts green.
- Never demand personal health or private life disclosures to explain overload.
- Never record every meeting—especially Retrospectives—without explicit purpose, consent, and clear policies.

**Psychological safety does not mean dodging accountability.** Teams still meet the Definition of Done, verify data, speak honestly on quality, and manage risks. Yet teams must be safe reporting “this trial did not work” without punishment so the organization can learn.

## 23. Leadership, Stakeholders, and Non-Pilot Teams

Pilots do not run in a vacuum. The Product Owner needs stakeholders to validate value, Developers need integration environments, security protects risk, and leadership needs to see **what the pilot is testing**.

### Influence Map

| Stakeholder | What they contribute | What to avoid |
| --- | --- | --- |
| **Users / business reps** | Real problems, feedback, solution checks | Showing up only at kickoff |
| **Product Owner** | Product Goal, Product Backlog order, value trade-offs | Receiving clashing priority lists from managers with no authority |
| **Developers & test/engineering** | Execution, DoD, CI, safety, technical risks | Receiving hourly task assignments from a transformation committee |
| **Scrum Master / coach (if applicable)** | Transparency, self-management, improvement, impediment removal | Acting as ceremony compliance police |
| **Operations / security / data** | Observability, recoverability, mandatory standards | Manually approving every zero-risk small change |
| **Leadership** | Delegation, capacity protection, clearing org constraints | Only demanding “higher velocity” |
| **Dependent teams** | API contracts, shared services, support SLAs | Becoming an unowned infinite queue |

### Minimal Support Agreement

~~~text
PILOT:
  Improve delivery flow of the Continue Learning slice.

VALUE OWNER:
  Product Owner accountable for the Product Backlog.

DEVELOPER AUTHORITY:
  Organize implementation, testing, integration, and technical improvement
  within agreed safety standards.

ORG IMPEDIMENT REMOVER:
  Designated leadership role resolving release rights,
  environments, and cross-team priority clashes.

STAKEHOLDERS:
  Provide timely feedback and inspect Increments.

STOP CONDITIONS:
  Per incident policy and data/safety guardrails.

REVIEW CADENCE:
  End of each short cycle and wrap-up upon sufficient evidence.
~~~

Never invent a new role holding **blanket veto over every technical decision** just for “Agile governance.” Aim for **clear decision rights and fast responses**, not extra approval tiers.

## 24. Logging Decisions and Scope Shifts During the Pilot

An adaptive pilot **is not a frozen plan**, yet neither should goals or metrics shift weekly without explanation.

### Short Change Log

~~~text
DATE / CYCLE:
  Sprint 2.

EVIDENCE:
  Many users confused "Syncing" message;
  errors logged during flaky networks.

CHALLENGED HYPOTHESIS:
  Value can only rise by adding multi-device offline sync.

DECISION:
  Prioritize clarifying save status and reliability checks;
  defer expanding offline scope.

HELD CONSTANT:
  Product Goal, DoD standards, and data guardrails.

NEXT TO MEASURE:
  Accurate resume rate, save errors, and learner feedback.

OWNERS:
  Product Owner updates backlog;
  Developers choose verification and implementation.
~~~

At wrap-up, distinguish effects caused by **product slice changes**, **workflow changes**, **organizational changes**, or external factors. Pilots need not isolate every single practice into a precise number if design does not permit it.

### Avoid Two Extremes

- **Never changing scope:** Building the original plan despite user feedback showing different needs.
- **Undisciplined churn:** Every new stakeholder request alters hypotheses, metrics, and capacity, leaving nothing learnable.

Anchor on the **Product Goal and quality standards**; adapt the path on feedback, log trade-offs, and update forecasts.

## 25. Running Case Study: Selecting a Pilot for an Online Learning Platform

**Hypothetical context:** An organization has three candidate teams:

- **Team A — learning features:** Builds save/resume progress journeys. Has a learner-savvy Product Owner, live users, and basic CI, yet waits on APIs and integration environments.
- **Team B — platform operations:** Handles daily incidents, support requests, and continuous infrastructure edits. Tracks incidents and recovery times, yet work resists fixed Sprint Goals.
- **Team C — data migration:** Executes large-scale migrations involving hard-to-reverse choices. Approvals, security, and recovery plans remain unclear.

Leadership wants to know after two months **how to reorganize work so learners receive value faster while staying safe**.

### 25.1. Flaws in the Initial Proposal

A proposed plan:

> “Pick Team A because they are strongest, run all four Scrum events, buy new tracking software, and require velocity to jump 30% in four Sprints. If met, roll out Scrum company-wide.”

This proposal lacks:

- **Learner problems** and target outcomes.
- Value measures instead of story points.
- Differences between Team A and Teams B/C.
- Mechanisms to fix API and environment waits.
- Quality guardrails and stop rights.
- Criteria for keeping, adjusting, or stopping practices.

**A 30% velocity jump does not prove 30% higher Agile effectiveness**; points are relative team-specific estimates, not standardized productivity or value.

### 25.2. Conditionally Selecting Team A

Team A is picked for an **initial incremental product-development pilot**, not as an “easy win” but because it has:

1. **A real user journey** with an active problem to fix.
2. **Ability to deliver end-to-end slices** once API boundaries receive support.
3. **A Product Owner** able to confirm priorities and feedback.
4. **Data and testing avenues** within an appropriate user scope.
5. **Verifiable quality conditions** with existing CI/tests ready to strengthen.
6. **Typical dependencies** enough to learn about org barriers rather than a staged lab setup.

Entry conditions: leadership agrees on **unblocking integration environments**, curbing unprioritized mid-Sprint injections, and never using velocity for personal evaluation.

Team B is not labeled “less Agile”: it becomes a candidate for **a separate Kanban pilot** focused on WIP, request age, incidents, and reliability. Team C must establish **safe migration standards** before piloting process changes with major data impact.

### 25.3. One-Page Pilot Charter

~~~text
NAME:
  Fast learning on delivering reliable progress-save improvements.

PILOT TEAM:
  Learning-features team plus essential collaborators across
  authentication, data, and environment boundaries.

PRODUCT GOAL:
  Learners resume unfinished lessons without losing progress.

CURRENT PROBLEM:
  Requests wait for clarification and integration; Increments reach learners late.

HYPOTHESIS:
  Value-ordered backlog + vertical slices + CI/integration tests
  cut wait times and yield earlier feedback.

SCOPE:
  Connected save/restore on the same account, accurate save status,
  protected access permissions.

OUT OF SCOPE FOR NOW:
  Multi-device offline sync and replacing the entire data platform.

PRIMARY METRICS:
  End-to-end time to feedback for comparable slices,
  successful resume rate among eligible cohorts.

GUARDRAILS:
  Data-loss bugs, unauthorized access, reliability,
  on-call/overtime burden.

SPONSORS & SUPPORT:
  Product Owner on value; Developers on execution;
  authorized leader clearing org barriers;
  coaching/engineering support as needed.

LEARNING CADENCE:
  Inspect each Sprint; summarize after four illustrative Sprints;
  evaluate longer outcomes once windows mature.

POSSIBLE DECISIONS:
  Keep, adjust, conditionally expand, stop, or try another approach.
~~~

### 25.4. Hypothetical Baseline

Suppose the team collects data for **broadly comparable slices** under consistent boundaries:

| Signal | Baseline | Meaning |
| --- | ---: | --- |
| Typical end-to-end delivery lead time in sample | 24 calendar days | Must inspect distribution and variance, not one average |
| Integration wait time in sample slices | 8 days | Signals a bottleneck |
| Average active PBIs (WIP) | 11 | Potentially too high for finishing capacity |
| Eligible learners resuming successfully | 42% | Outcome metric; needs clear cohort/window |
| Post-release defects medium severity or higher | 7 | Check severity and usage volume |
| After-hours incidents in period | 5 | Operational load signal; never punish responders |

Numbers alone do not explain causes. Add value stream mapping and interviews to understand **real wait intervals**.

### 25.5. Sprint 1: Learning to Build One Sound Slice

The team:

- Clarifies user stories with the Product Owner using **business examples**.
- Writes tests ensuring **save success is never shown before confirmation**.
- Integrates read/write paths with permission checks and safe test fixtures.
- Spots a missing pending-state definition in the API contract.
- Refuses to open extra PBIs while a near-Done slice waits for integration.

One possible result is **missing DoD** due to unclear API contracts. That is not a cue to “mark Done for prettier charts”; log the blocker, decision authority, and impact for organizational resolution.

### 25.6. Sprint 2: Learning About Dependencies and Technical Feedback

The team tests:

- One ordered Product Backlog with clear requirements.
- Contract tests between UI and API.
- Pairing across both technical boundaries.
- Frequent CI runs on small changes.
- Slicing for earlier end-to-end testing.

Measure **blocked time, Work Item Age, and integration defects**, not just build counts. If shared environments still stall for days, the designated org supporter steps in; a pilot cannot “motivate” its way past locked access permissions.

### 25.7. Sprint 3: Reliable Increment and Learner Feedback

Once DoD holds, release safely per policy and verify:

- Whether learners actually encounter the feature.
- Whether save status displays accurately, including timeouts or late responses.
- Whether resume success rates, incidents, and telemetry look trustworthy.
- Whether learners understand status messages.

If data defects exceed safety limits, **stop/narrow scope and investigate per policy**, rather than pushing on for a “neat four-Sprint pilot.”

### 25.8. Sprint 4: Review and Pick Next Step

Suppose across multiple slices, illustrative data shows:

| Signal | Before | After | Cautious reading |
| --- | ---: | ---: | --- |
| Typical delivery lead time (same definition) | 24 days | 16 days | Signals faster delivery; check full distribution |
| Integration wait in sample slices | 8 days | 3 days | Likely a major improvement mechanism |
| Average WIP | 11 | 7 | Suggests less unfinished work |
| Eligible learner resume success | 42% | 47% | 5 percentage-point difference; causality unproven |
| Post-release defects medium or higher | 7 | 5 | Compare exposure, severity, and logging |
| After-hours incidents | 5 | 3 | Inspect severity and counting rules |

**You cannot claim Scrum or CI caused every shift.** Concurrently, stories may have been simpler, environments calmer, or academic terms different. Yet evidence supports asking **which conditions cut waits and what remains uncertain**.

### 25.9. Reasonable Case Study Conclusion

A solid report states:

> “Within hypothetical bounds, the team tested vertical slicing and early integration in real work. Flow signals improved, quality showed no decline under current measures, and learner outcomes trended positively while needing further verification. Remaining barriers to tackle are release authority and post-use feedback data. We propose keeping wait-cutting practices, continuing observation, and testing in one similar context before expanding.”

**Lesson:** A successful pilot need not show every metric rising. It must **help the organization make better next decisions on evidence**, including unknowns and applicability conditions.

## 26. Evaluating Pilots After Results Arrive: Beyond “Pass or Fail”

A pilot must answer **what we learned** before scaling. Use a decision matrix:

| Condition | Interpretation | Decision direction |
| --- | --- | --- |
| Outcomes improve, flow improves, guardrails hold, data credible | Supportive signal to continue | Keep; expand step-by-step to similar contexts |
| Flow improves while outcome stays flat | Solution may miss need, low exposure, or short window | Keep helpful flow fixes; revise value hypothesis |
| Outcome rises while bugs or on-call load breach guardrails | Net value may be harmed | Stop/narrow harmful change; fix and verify |
| Unclear results, missing data | Insufficient basis for conclusion | Fix instrumentation; observe longer with clear limits |
| Blocked mainly by external policies | Pilot exposed organizational constraints | Leadership fixes conditions; never blame team |
| Practices mismatch work type | E.g., fixed Sprint Goals for continuous incidents | Consider Kanban or better-suited practices |
| Learned clearly that a hypothesis is wrong | Produced knowledge preventing wasted investment | Stop or pivot with rationale |

### Seven Wrap-Up Questions

1. **Which hypotheses were supported or challenged?** Separate observations from interpretations.
2. **Did users genuinely benefit?** Without sufficient exposure, do not conclude yet.
3. **Were quality and safety preserved?** Guardrails are not decoration.
4. **Which waits dropped?** Can data and practitioners explain the mechanism?
5. **Is the pace sustainable?** Were pretty numbers bought with overtime?
6. **Which org conditions proved essential?** Product Owner, priority rights, environments, approvals, coaching?
7. **How do other teams resemble or differ from the pilot?** What limits apply to generalization?

### Never Equate “Pilot Ended” with “Accountability Ended”

Once a Product Backlog Item hits Done, **longer-term outcomes** may still need tracking. As a pilot closes, assign who tracks **open outcome windows and committed improvements** so insights do not evaporate when the report closes.

## 27. When to Scale, and What to Scale?

**Successful scaling** does not mean forcing identical ceremonies onto every team. Expand **mechanisms backed by rationale and fitting prerequisites**.

### Evidence-Based Scaling Loop

~~~mermaid
flowchart TD
    A["Pilot: team and real outcomes"] --> B["Lessons + guardrails + limits"]
    B --> C{"Are conditions sufficient in next context?"}
    C -->|Not yet| D["Fix missing conditions / smaller trial"]
    C -->|Yes| E["Pick next team with known differences"]
    E --> F["Adapt practices to work type"]
    F --> G["Measure new baseline and outcomes"]
    G --> H["Re-check mechanisms and generalization limits"]
    H --> B
    D --> A
~~~

### Scaling Readiness Table

| Prerequisite to inspect | Example questions |
| --- | --- |
| **Similar work type** | Does the next team build Product-Goal features or handle continuous incidents? |
| **Increment capability** | Can they integrate/release slices themselves or still wait on many teams? |
| **Prioritization rights** | Is there a Product Owner/value decider with proper authority? |
| **Technical quality** | Are CI, tests, environments, and DoD strong enough to protect changes? |
| **Coaching capacity** | Are supporters available to guide practice and clear early misconceptions? |
| **Org constraints** | Do approval or budgeting rules differ from the pilot team? |
| **Measurement** | Do baselines, data sources, and lawful access exist? |
| **Safety / sustainability** | Are guardrails, ops load, and halt authority clear? |

### Scale Modularly, Never Clone the “Tooling Bundle”

Suppose Team A learns **contract tests and example-based refinement** cut integration waits. The next API-heavy team can test those two mechanisms **without copying A's exact Daily Scrum structure, board software, or column names**.

Conversely, operations Team B can adopt A's lessons on **work visibility and quality**, while choosing Kanban to manage WIP and urgent demands. **Never call B less Agile for skipping Sprints** if B's workflow delivers value and adapts effectively.

### Signs You Need a Second Pilot Before Broad Rollout

- The first team enjoyed **unusual autonomy** most teams lack.
- Most gains came from one **rare star specialist** without knowledge-transfer mechanisms.
- Success rested on **a single small-sample window**.
- Safety or data risks remain unresolved.
- Follow-on teams have **fundamentally different work types**.
- External budgeting or vendor contracts slow feedback in ways the pilot never encountered.

In such cases, a second pilot tests **knowledge-transfer conditions**, rather than “retrying because the first pilot failed.”

## 28. Anti-Patterns When Selecting Pilot Teams and Scopes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| **Picking easiest team for guaranteed win** | Results fail to generalize | Note differences from target teams; pick representative conditions |
| **Picking team in severe crisis** | Cannot isolate why pilot failed | Secure authority, safety, and support first |
| **Picking largest team for visibility** | Huge coordination cost; slow learning | Start with a clearly bounded value stream |
| **Pilot only renames meetings** | Fails to fix product problems | Define target outcomes and testable mechanisms |
| **Pilot is only training classes** | Knowledge untested in real work | Add real slices and feedback loops |
| **Building APIs with no integration path** | Cannot measure user value | Vertical slice or clear integration boundary |
| **Changing whole org at once** | Impossible to tell what worked; high risk | Scope and bound experiments |
| **No real Product Owner / ordering rights** | Conflicting work lists collide | Clarify accountability and trade-offs |
| **Sponsor attends kickoff only** | Org blockers stay stuck | Commit authority-backed impediment removal |
| **Ignoring release queues** | Fast coding, unchanged time to value | Measure end-to-end and clear real bottlenecks |
| **No baseline; fabricating retroactive numbers** | Unreliable conclusions | Start measuring now; state gaps honestly |
| **Setting “velocity +X%” as success** | Inflates points or sacrifices quality | Outcome, flow, quality, and guardrails |
| **Comparing velocity across teams** | Mismatched estimation scales | Use internally for planning when helpful |
| **Calling code-complete Done** | Bugs/integration pile up late | Uphold Definition of Done |
| **Skipping tests to ship early** | Trades speed for data risk | Proper CI, tests, rollouts, recovery |
| **Scaling when main metric rises alongside bugs** | Harms users | Guardrails must act as real gates |
| **Changing hypotheses after seeing good numbers** | Prevents objective validation | Pre-register hypotheses and log edits with rationale |
| **Closing pilot before outcome windows mature** | Premature success/failure claims | Track open outcomes past pilot close |
| **Forbidding reporting “pilot failed”** | Biased reporting | Reward candid learning; never hide errors |
| **Chronic overtime for prettier charts** | Unsustainable pace; rising bugs | Monitor on-call, interruptions, capacity |
| **Using “health” surveys to score individuals** | Destroys trust and privacy | Voluntary, safely aggregated feedback |
| **Treating Scrum as a compliance badge** | Hollow ritualism | Inspect event purpose and Increments |
| **Forcing every stream into Sprints** | Incidents constantly shatter Sprint plans | Match Scrum, Kanban, or hybrid to work |
| **Using coaches as discipline enforcers** | Erodes self-management and dissent | Coach/facilitate to learn, never dictate |
| **Routing every choice through an Agile board** | Adds approvals; lengthens time to feedback | Delegate by risk and accountability |
| **Pilot wins, so clone exact ceremonies everywhere** | Misfits other teams' contexts | Scale mechanisms and conditions, not meeting names |
| **Omitting unknowns** | Successors mistake hypotheses for facts | Log evidence, limits, next experiments |
| **New tools as proof of success** | Higher cost, unchanged value | Measure work outcomes, not tool adoption |
| **Silencing critical voices** | Loses risk warnings and better ideas | Maintain channels for critique and testing |
| **No follow-up owner** | Pilot insights die after the report | Clear backlog and follow-up accountability |

## 29. Practice Exercises: Designing Learnable Pilots

All examples are **hypothetical**. Do not choose an answer just because “Agile is always right”; present **evidence, selection criteria, falsifiable hypotheses, and quality safeguards**.

### Exercise 1 — Real Pilots vs. Ceremony Rollouts

An organization receives three proposals:

1. “For 30 days, every Developer must attend Daily and update tickets on time.”
2. “Over four Sprints, the team tests vertical slicing, early integration, and learner feedback; measuring time to feedback, data bugs, and WIP.”
3. “Train 200 staff on the Agile Manifesto and run an end-of-course exam.”

**Task:** Classify each into **ceremony change**, **evidence-generating pilot**, or **training**, then state what is missing to support a useful transformation.

**Hint:** Proposal (2) has the basis for a real pilot once boundaries, baselines, supporters, and guardrails are clear. (1) and (3) may support learning yet **cannot alone** prove Agile outcomes.

### Exercise 2 — Pick Teams by Criteria, Not Reputation

Three teams:

- **A:** Learning features, clear Product Owner, accessible user feedback, one API dependency.
- **B:** Operations, multiple daily incidents, constantly shifting demand, recovery-time metrics available.
- **C:** Data migration, multi-tier sign-offs, hard-to-reverse conversion risks.

Tasks:

1. Pick the right team for a **Scrum incremental delivery pilot** and list required support.
2. Pick the team suited for a **Kanban / flow pilot**, explaining why.
3. Explain why you **should not force** high-risk change experiments onto a team lacking data safeguards.
4. State **generalization limits** from Team A to Teams B/C.

**Guidance:** A suits Scrum, B suits Kanban for continuous arrival work, C needs safe migration standards first. None of this judges staff capability.

### Exercise 3 — Write Outcome and Process Hypotheses

**Problem:** Learners hunt for their lesson spot; progress PBIs wait on integration and API clarification.

Write:

- One **outcome hypothesis** on learner behavior.
- One **process hypothesis** on workflow improvement.
- Primary metric, one diagnostic signal, and at least two guardrails.
- One condition that could **falsify** or weaken each hypothesis.

**Hint:** If code and Increments reach users faster yet learners still miss the feature, that challenges the **value mechanism**, not necessarily engineering practices.

### Exercise 4 — Scoping a Vertical Slice

Proposed items:

1. Save linear lesson progress with accurate confirmation.
2. Enforce access isolation between two learners.
3. Restore valid progress upon return.
4. Plugin framework for all future course types.
5. Multi-device offline sync with unverified demand.
6. Read/write integration tests.
7. Replace the entire product database.
8. Post-release defect monitoring.

**Task:** Classify into **needed in current slice**, **needs stronger evidence**, or **needs risk/prerequisite investigation**. Explain why security and data integrity are not “features to defer until post-pilot.”

**Guidance:** (1), (2), (3), (6), (8) belong now; (4) and (5) look speculative; (7) requires proof that database replacement is mandatory rather than automatic inclusion.

### Exercise 5 — Draft a One-Page Pilot Charter

Fill the template:

~~~text
PILOT NAME:
  ...

PROBLEM & USERS:
  ...

PRODUCT GOAL:
  ...

SELECTED TEAM:
  ...

WHY THIS TEAM:
  ...

HYPOTHESIS:
  ...

PRODUCT SLICE:
  ...

PRACTICE CHANGES:
  ...

BASELINE:
  ...

OUTCOME & FLOW:
  ...

GUARDRAILS:
  ...

DECISION RIGHTS & SUPPORT:
  ...

STOP / REVIEW CONDITIONS:
  ...

GENERALIZATION LIMITS:
  ...
~~~

**Criterion:** Charters cannot say just “Scrum training and higher velocity.” Must include observable problems, time bounds, quality criteria, and clear accountabilities.

### Exercise 6 — Reading Flow Data on Small Samples

Pre-pilot cycle times for five similar stories: **3, 5, 7, 9, 16 days**. Post-pilot: **3, 4, 5, 6, 7 days**.

**Tasks:**

1. Compute mean and median for each period.
2. If one story has stayed open 20 days, what is wrong with reporting only Done stories?
3. Can we claim “Scrum definitely cut cycle time 37.5%”? Why or why not?
4. Name two data shifts that would make the two periods non-comparable.

**Reference answer:** Before: mean **8 days**, median **7 days**; after: mean **5 days**, median **5 days**. Mean fell **37.5% arithmetically**, yet lacks basis to attribute causation to Scrum. Inspect Work Item Age, boundaries, story mix, sample size, and confounders.

### Exercise 7 — Little's Law Without Overpromising

Assume a fairly stable workflow: average WIP **12**, throughput **3 items/week**.

1. Corresponding average cycle time?
2. If WIP drops to 9 and throughput **truly stays 3/week**, corresponding average cycle time?
3. Why does “capping WIP = 9” not guarantee every PBI finishes within 3 weeks?
4. If WIP counts tasks while throughput counts user stories, is the calculation valid?

**Reference answer:** **4 weeks** and **3 weeks** under conditional assumptions. Invalid if units/boundaries mismatch or the system shifts sharply.

### Exercise 8 — Outcome Rises While Quality Guardrail Breaches

Successful resume rate rises from **42% to 49%**, yet a new change spikes severe progress-loss defects.

Tasks:

- Calculate change in **percentage points** and relative %.
- Explain why pre/post alone cannot credit the pilot for gains.
- Propose **immediate safety actions** per policy and follow-up learning steps.
- State conditions required before continuing/expanding rollout.

**Reference answer:** Up **7 percentage points**, **~16.7% relative** over 42%. Severe data guardrails must be fixed before scaling; verify root causes and measurement integrity.

### Exercise 9 — Clearing External Dependencies

The pilot team has strong CI yet waits on:

- Priority sign-offs from three management levels.
- Shared test environments for two weeks.
- Security approvals lacking published criteria.

**Task:** Build a table of **blocker – authorized solver – change to test – verification metric**. Separate **mandatory controls never to skip** from **inefficient work-organization waits**.

**Criterion:** Do not just answer “Scrum Master clears all blockers.” Decisions belong to Product Owner, Developers, environment owners, or authorized leaders.

### Exercise 10 — Matching Practices to Work Types

Three streams:

| Work stream | Characteristics | Pilot approach chosen |
| --- | --- | --- |
| Learner feature development | Product Goal, iterative Increment opportunities | ... |
| Continuous operations / incidents | Random arrivals, varying urgency | ... |
| Error-prone API integration | Many small edits needing technical verification | ... |

**Task:** Propose **Scrum, Kanban, XP, or complementary practices** and state what to learn. Combinations are fine, provided mechanisms—not just framework names—are explained.

### Exercise 11 — Evaluating Results Before Scaling

Illustrative pilot data:

- Typical lead time dropped **24 → 16 days**.
- Integration wait dropped **8 → 3 days**.
- Learner outcome **42% → 47%**.
- Medium+ defects **7 → 5**.
- After-hours incidents **5 → 3**.
- Some learners remain unexposed to the feature.

**Write a 150–250 word conclusion**:

1. What shows positive signs?
2. What is missing to attribute impact?
3. Do guardrails have enough data; what risks remain?
4. Prerequisites for a second team?
5. Should operations adopt the exact same Scrum events?

**Guidance:** Metrics support **conditional** decisions. Never credit Scrum for everything or clone every ceremony.

### Exercise 12 — Failing Informatively

Suppose the selected team cannot release because a monthly release board controls deployments. Team-level fixes never improved time to feedback.

**Tasks:**

- Which **hypothesis failed**, and what useful lesson remains?
- Which organizational conditions must change?
- Should we swap team members, drop Scrum, or **adopt risk-tiered release approvals** first?
- Redesign the next trial **without dropping safety controls**.

**Evaluation point:** Examine **systemic barriers**, never blame the team or pressure for fabricated wins.

### Exercise 13 — Protecting Sustainable Pace and Privacy

Leadership wants to measure “Agile enthusiasm” via minutes online, daily messages, and camera-on hours.

**Tasks:**

1. Explain why these proxies **prove neither value nor quality**.
2. Propose **work-system metrics** like WIP, blocked time, on-call, and quality.
3. Design a **voluntary, blameless, non-identifying** way to gather team feedback.
4. Distinguish real after-hours incident response from unlimited “always online” demands.

### Exercise 14 — Picking the Next Experiment After User Feedback

Learners use Continue Learning yet complain “Syncing” is confusing. One stakeholder demands immediate multi-device offline sync; another wants to prioritize fixing messaging.

**Tasks:**

- Formulate two corresponding value hypotheses.
- State user signals and risks to verify for each option.
- Explain **who owns Product Backlog ordering** and who picks technical implementation.
- Propose a next slice that preserves the Product Goal.
- Set review timing and criteria.

**Hint:** New feedback can reorder priorities without proving all prior roadmap ideas useless. Weigh value, risk, and opportunity cost.

### Exercise 15 — Conditional Scaling Selection

You must pick a second pilot team from four candidates differing in **work type, release rights, CI tooling, and feedback access**.

Build an evaluation matrix:

| Criterion | Candidate team A | Candidate team B | Candidate team C |
| --- | --- | --- | --- |
| User / customer problem | ... | ... | ... |
| Unit of value and verification opportunity | ... | ... | ... |
| Decision rights and org support | ... | ... | ... |
| Data / quality risk | ... | ... | ... |
| Dependencies and representativeness | ... | ... | ... |
| Baseline and telemetry | ... | ... | ... |
| Transferable practices | ... | ... | ... |

**Conclusion must cover:** Selected team, **entry prerequisites**, what not to copy from pilot one, and what would make you **reverse the decision**.

## 30. Checklist for Selecting Pilot Teams and Experiment Scopes

### A. Purpose and Problem

- [ ] Is there a **real problem** in value, quality, delivery time, or adaptability?
- [ ] Is a **learning pilot** clearly separated from training or ceremony installation?
- [ ] Is there a concrete **Product Goal or customer outcome**, not just higher Agile scores?
- [ ] Does the hypothesis state **practice change → mechanism → outcome**, and is it falsifiable?
- [ ] Are outcome metrics and user scope defined before viewing results?

### B. Team Selection

- [ ] Does the team have **real work and real problems** inside an observable scope?
- [ ] Can they build or coordinate **a valuable, quality-compliant slice**?
- [ ] Is there an empowered **Product Owner / value owner** and business feedback path?
- [ ] Can the team **self-manage execution** within current constraints, or follow a clear delegation path?
- [ ] Is someone with **authority to clear external blockers** committed to helping?
- [ ] Are security, data, and operational risks **managed**, not skipped for speed?
- [ ] Was the team picked **for learning value rather than easy wins or fame**?
- [ ] Are differences from **target scaling teams** documented?
- [ ] Can members raise input, dissent, and bugs **without punishment**?

### C. Pilot Scope and Agreements

- [ ] Does the slice have clear **boundaries, Done criteria, and target users**?
- [ ] Are **in-scope, out-of-scope, and risks needing investigation** separated?
- [ ] Are full frameworks or speculative future architectures avoided?
- [ ] Are testing, authorization, and mandatory quality protected from being deferred under YAGNI?
- [ ] Are practice changes scoped **just enough** to test core mechanisms?
- [ ] Is each Scrum/Kanban/XP practice chosen **to fit the work type**, not from a checklist?
- [ ] Are API, environment, release, and decision dependencies **inside observation scope**?
- [ ] Are **Product Backlog, technical, and incident** decision rights clear?
- [ ] Are **stop/narrow conditions**, halt authority, and incident data procedures defined?

### D. Data and Evaluation

- [ ] Is there a baseline, or an explicit note that **no baseline exists** and tracking starts now?
- [ ] Do flow metrics use consistent **units, Started/Done boundaries, and timeframes**?
- [ ] Do Work Item Age and blocked work stay **visible while unfinished**?
- [ ] Do outcome metrics specify **numerator, denominator, cohort, and observation window**?
- [ ] Are tests/CI, integration bugs, and quality guardrails verified?
- [ ] Does telemetry address **duplicates, drops, late arrivals, and privacy**?
- [ ] Does pilot cadence fit slice delivery while leaving **follow-up plans** for slower outcomes?
- [ ] Are story points, commits, and online time excluded from individual ranking KPIs?
- [ ] Is there a log for **observations, hypotheses, limits, and decisions**?
- [ ] Do conclusions avoid claiming pure before/after causation?

### E. Learning and Scaling

- [ ] Are inspection/adaptation loops active across **team, product, and organization**?
- [ ] Is leadership ready to fix **policy or structural barriers**, not just tell teams to try harder?
- [ ] Are scope/hypothesis adjustments logged **transparently with rationale**?
- [ ] Is disconfirming evidence used rather than hidden?
- [ ] Are **transferable mechanisms** separated from pilot-specific privileges?
- [ ] Are subsequent teams picked around **new learning questions and risks**, not ceremony cloning?
- [ ] Are owners assigned to **track open outcomes and unfinished improvements**?
- [ ] Do success criteria cover **value, quality, adaptability, and sustainability**, not framework rollout speed?

## 31. Review Questions

1. How does an Agile transformation pilot differ from installing Scrum ceremonies?
2. Why shouldn't pilots be evaluated by people trained or Daily Scrums held?
3. What kinds of problems justify running a pilot?
4. How do outcome hypotheses differ from process hypotheses?
5. Why must hypotheses be falsifiable and stated before observing results?
6. Which criteria matter most when picking the first pilot team?
7. Why can picking only the strongest team make results hard to generalize?
8. Why can picking a crisis-ridden, disempowered team make a pilot hard to learn from?
9. Should a team-selection matrix serve as a dialogue tool or a staff leaderboard?
10. Which criteria cannot be offset by high scores elsewhere?
11. What must leaders commit to beyond a kickoff speech?
12. Why do teams lacking priority or release authority struggle in Agile pilots?
13. What makes a pilot scope too narrow or too broad?
14. How does a valuable vertical slice differ from isolated backend/frontend tasks?
15. Why does a pilot need both product scope and working-practice changes?
16. Should you change all tools, structures, and technologies at once? Explain learning limits.
17. How does safe-to-fail differ from risking user data or dropping security?
18. Why might toggling a feature flag off fail to fix corrupted saved data?
19. What does a baseline help assess, and what should you do when none exists?
20. Why distinguish cycle time, delivery lead time, and time to feedback?
21. How do primary outcomes differ from diagnostic metrics and guardrails?
22. Which fields does a metric contract need so teams calculate consistently?
23. Why can analyzing only button clickers introduce bias?
24. What aspects do WIP, throughput, cycle time, and Work Item Age measure?
25. How can an unfinished 20-day story disappear from average cycle time?
26. Under what conditions does Little's Law apply, and why can't it promise per-PBI completion dates?
27. Why doesn't a before/after outcome increase prove the pilot was the sole cause?
28. When flow improves yet outcomes stall, what should the team investigate next?
29. When outcomes rise yet data bugs breach guardrails, what must happen?
30. Why shouldn't a 28-day outcome window be judged after three days?
31. Which core accountabilities, events, and commitments must a Scrum pilot preserve?
32. How many accountabilities exist in a Scrum Team, and what do Product Goal and DoD mean?
33. Which work streams suit Kanban better than forcing fixed Sprint Goals?
34. Which XP practices strengthen capability to deliver reliable Increments?
35. How does coaching differ from compliance policing and individual evaluation?
36. Why is psychological safety vital for pilots to surface unfavorable results?
37. Which impediments require authorized people outside the team?
38. How do you log backlog scope changes without destroying pilot interpretability?
39. In the case study, why did conditionally picking Team A not mean Teams B/C were inferior?
40. Why are contract and environment waits organizational learning data rather than individual skill flaws?
41. Which caveats apply when baseline is 24 days and post-pilot is 16 days?
42. What parts of a pilot transfer to other teams without copying all ceremonies?
43. Why shouldn't a successful pilot impose Scrum on an incident-heavy ops team?
44. When should you run a second pilot instead of scaling broadly right away?
45. Why does closing a pilot still need an owner for open outcomes and commitments?
46. How can you tell an experiment tackles systemic barriers instead of polishing dashboards?
47. If reported bug counts drop, what causes besides better quality must be checked?
48. Why are story points/velocity invalid for comparing productivity across teams?
49. Which measures protect sustainable pace for pilot teams?
50. Under what conditions can an organization conclude **a pilot produced actionable learning** even if its initial hypothesis was disproven?

**Takeaway:** **Selecting Agile pilot teams is not about finding the easiest win to report.** Start with user problems and value-stream barriers, choose teams with real work, sufficient authority, quality capability, sponsorship, and intentional representativeness. Bound the pilot to **a valuable slice and a coherent bundle of mechanism-backed practice changes**, state falsifiable hypotheses, baselines, outcomes, flow metrics, and **safety/sustainability guardrails**. Match Scrum, Kanban, and XP to the work type; preserve self-management while inspecting Increments and user feedback in short loops; adapt on evidence and log reasons. Afterward, **scale helpful mechanisms where prerequisites fit**, never forcing uniform ceremonies onto every team. A pilot succeeds when it helps the organization **learn faster, deliver value more reliably, and make sounder decisions about the next step**, even when early results challenge expectations.

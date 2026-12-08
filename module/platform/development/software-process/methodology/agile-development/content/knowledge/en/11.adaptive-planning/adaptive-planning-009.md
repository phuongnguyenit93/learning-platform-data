# Distinguishing Execution Forecasts from Fixed-Date Commitments in Agile

> **Core idea:** A forecast answers "**Given what we know right now, when is this work *likely* to finish and how uncertain is it?**". A fixed-date commitment answers "**What must exist before an immovable milestone, who is accountable, and how will we manage trade-offs?**". Agile software development needs both honest forecasting and commitment accountability, without turning an estimate into a guaranteed promise.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **estimate**, **forecast**, **target date**, and **fixed-date commitment**.
2. Explain why Agile plans must update when new data arrives, even when the team faces real time constraints.
3. Use **throughput, cycle time, lead time, work item age, and WIP** data to ask better questions and build conditional forecasts.
4. Recognize limits of forecasts based on velocity, averages, percentiles, or Monte Carlo simulation.
5. Clarify **minimum scope, quality, decision gates, dependencies, and fallbacks** ahead of a mandatory release date.
6. Combine **Scrum, Kanban, and XP engineering practices** to cut uncertainty and deliver software incrementally.
7. Communicate forecasts, forecast updates, and deadline risks transparently to the Product Owner, development team, and stakeholders.

## 2. Opening Scenario: "When Will It Be Done?" Has Two Meanings

A team building an online learning platform is preparing a build for a partner pilot. The product lead asks: **"When will the lesson-playback and progress-saving feature be finished?"**

The team could answer:

> "Given current scope and recent weekly data, we expect roughly four to six more weeks. We need to re-check after validating progress sync because it depends on the storage service."

That is a **forecast**: grounded in current data and assumptions, carrying uncertainty, and open to updates.

Yet if the contract states a pilot with specific minimum capabilities must be ready on **2027-06-30**, a different question arises:

> "By 2027-06-30, **which flows** must we deliver, at **what quality bar**, requiring **whose sign-off**, and what happens if one feature runs behind?"

That is the realm of **fixed-date commitment**. An established date may not shift automatically with forecasts, yet **scope, implementation options, sequencing, and risk acceptance** must be managed proactively. If demands cannot be met with current resources and constraints, the team must escalate early so authorized parties can negotiate.

The two answers do not contradict: **forecasts provide evidence to manage commitments**. Mistakes happen when teams turn a forecast of "might finish month-end" into "guaranteed by month-end," or use a deadline's existence to deny real risks.

## 3. Four Concepts to Distinguish

| Concept | Nature | Example | What Must Be Stated |
| --- | --- | --- | --- |
| **Estimate** | Judgment on size, effort, or complexity of a single item | "Progress-save integration may take 3–5 working days." | Basis, contributors, unknowns, and variance range |
| **Forecast** | Projection of future outcomes based on data, assumptions, and modeling | "If throughput and scope stay similar, this PBI group may take 4–6 weeks." | Context, conditions, reference point, confidence, update timing |
| **Target date** | Milestone the team aims to hit; adjustable when new facts emerge | "Aiming to release the trial in June." | Reason for picking date and who decides changes |
| **Fixed-date commitment** | Obligation to meet an established date under specific conditions | "Minimum pilot build must be delivered to partner on 2027-06-30." | Required outcomes, acceptance criteria, owners, consequences if missed, fallback |

**An estimate is not a forecast by itself.** Summing task estimates to name a finish date ignores wait times, dependencies, realistic capacity, bugs, integration, and scope changes.

**A forecast is not a commitment by itself.** Forecasts can change honestly when input conditions change. Accountability means providing evidence, updating early, and explaining why.

**A commitment does not erase uncertainty either.** If a date must hold, teams must actively choose feasible scope and methods—or state clearly when current constraints cannot sustain it.

### 3.1. Commitments About What?

In the Scrum Guide, three **commitments** correspond to three artifacts:

- **Product Backlog → Product Goal:** commitment to a future state of the product.
- **Sprint Backlog → Sprint Goal:** commitment to the single objective of the Sprint.
- **Increment → Definition of Done:** commitment to the quality state required to be considered complete.

These are **not** three promises that every Product Backlog Item (PBI) finishes on a fixed calendar day. **A Sprint has a fixed timebox**, one month or less, yet the Sprint Goal differs from forcing completion of every selected item. Within a Sprint, Developers can clarify or negotiate scope with the Product Owner as understanding grows, provided the Sprint Goal is not endangered and quality never drops.

Contractual commitments, partner obligations, or regulatory dates are **a separate class of constraint** that can coexist with Scrum. Explicitly state which obligations are mandatory and who holds authority to negotiate changes.

## 4. Why Do Software Forecasts Carry Uncertainty?

Software development involves significant discovery. Two user stories both estimated "small" can finish very differently due to external service dependencies, unclarified data, regression defects, or wait times for business answers.

Common sources of uncertainty:

| Source | Symptom | Possible Action |
| --- | --- | --- |
| **Requirement clarity** | Users or stakeholders hold differing expectations of behavior | Clarify with examples, acceptance criteria, small tests |
| **Technical uncertainty** | API, architecture, or data unverified | Timeboxed spikes, early integration testing |
| **Capacity swings** | Leave, incident support, members reassigned | Forecast using realistic capacity, update when shifts occur |
| **External dependencies** | Waiting on environments, data, approvals, or partner teams | Surface dependencies, owners, and decision deadlines |
| **Quality and rework** | Test bugs, wrong requirements, changes causing regressions | Definition of Done, suitable test automation, CI |
| **Scope changes** | Added PBIs, changed rules, or newly discovered missing work | Keep Product Backlog transparent; separate added scope from old forecasts |
| **Item size** | A PBI too big to show progress or forecast well | Split into completable value slices |
| **Wait times and WIP** | Lots in flight yet little actually finishing | Limit WIP, clear bottlenecks, prioritize finishing |

Not all uncertainty can or should be eliminated before starting. Agile creates short feedback loops: clarify near-term work, ship small Increments, inspect reality, and **update forecasts with new evidence**.

### 4.1. Three Questions Before Forecasting

1. **What scope is being forecast?** How many PBIs, what work types, any undiscovered items or growing requests?
2. **Are capacity and workflow comparable enough to past data?** Have team makeup, tools, process, work types, or dependencies shifted sharply?
3. **How is uncertainty expressed?** Point estimate, scenario range, or probability of meeting a specific date?

If these cannot be answered yet, start with a **rough forecast plus assumptions**, avoiding pinning an exact date that projects false certainty.

## 5. Adaptive Planning Across Multiple Horizons

Instead of making one rigid detailed plan for an entire project, increase detail as execution nears.

| Horizon | What to Understand | Reasonable Detail | Update Cadence |
| --- | --- | --- | --- |
| **Product Goal / direction** | Longer-term outcomes for users | Goals, value hypotheses, major risks | When major evidence or context shifts occur |
| **Release / roadmap** | When can capabilities serving a goal likely ship? | Slices, dependencies, decision gates, minimum scope | When throughput, scope, or risks change |
| **Sprint or short cycle** | Over days/weeks, what result must the team achieve? | Concrete goal, selected PBIs, adaptable execution plan | Inspected regularly during the cycle |
| **Workday / active flow** | What is blocked and who needs to coordinate? | Active items, blockers, finishing priorities | As work and facts change |

This exemplifies **rolling-wave planning**: detailed plans for near-term scope, open options for uncertain distant scope. It differs from "not planning"; teams constantly compare goals against what they have learned.

If a deadline cannot move, that milestone acts as a **constraint at the release horizon**, while contents of near-term cycles still adapt to protect a reliable minimum outcome.

## 6. Workflow Metrics Supporting Forecasts

Kanban offers measures showing how work flows through a workflow. Consistent definitions matter far more than picking "textbook" column names.

| Metric | Meaning | Question It Helps Answer |
| --- | --- | --- |
| **Throughput** | Count of **completed** items in a time window | "How many similar items does the team typically finish each week?" |
| **Cycle time** | Time from when an item **starts execution** to completion per team rules | "How long do started items usually take to traverse the workflow?" |
| **Work in Progress (WIP)** | Count of items started but not finished | "Is the team opening too much work relative to finishing capacity?" |
| **Work item age** | Elapsed time since starting for **unfinished items** | "Which item is aging and risking exceeding typical durations?" |
| **Lead time** | Time from a team-defined request/commitment point to completion | "How long do requesters wait from intake?" |

**Note:** lead time definitions vary by organization—some start at submission, others at acceptance. To compare, state start/end boundaries explicitly and stay consistent.

Moving a PBI into "Done" just to polish dashboards before meeting the Definition of Done corrupts metrics and drives overly optimistic forecasts.

### 6.1. Simple Throughput Example

Suppose a team completed relatively uniform PBIs across six recent weeks:

| Week | Completed PBIs |
| --- | ---: |
| 1 | 8 |
| 2 | 10 |
| 3 | 9 |
| 4 | 11 |
| 5 | 7 |
| 6 | 10 |

Total **55 PBIs over six weeks**, averaging roughly **9.2 PBIs/week**. If **38 similar PBIs** remain, a quick calculation is:

\[
\frac{38}{9{,}2} \approx 4{,}1\ \text{weeks}.
\]

Considering observed weekly throughput ranged **7–11 PBIs**, very rough scenarios point to **4–6 weeks** (rounding up to whole weeks). This is a **scenario range**, not a statistical confidence interval or a guarantee of "definitely within six weeks."

Forecasts will shift if the 38 PBIs turn out huge, unsplit, blocked on integration, or hide unknown work. Note the **calculation basis and backlog snapshot time** before making decisions from the output.

### 6.2. Cycle Time Percentiles and Service Level Expectation

Suppose 20 finished PBIs had sorted cycle times (in days):

~~~text
2, 3, 3, 4, 4, 5, 5, 5, 6, 6,
7, 7, 7, 8, 9, 9, 10, 12, 15, 19
~~~

**17 of 20 PBIs (85%)** finished in **10 days or less**. The team can treat "85% of similar items finish within 10 days" as a reference **Service Level Expectation (SLE)** provided measurement rules, item types, and workflow remain comparable. An SLE is a probabilistic flow forecast, not a per-PBI deadline guarantee.

The remaining three items took 12, 15, and 19 days. A stakeholder needing an exact-date item could land in that tail, especially if new risks appear.

**Therefore:**

- Never translate P85 = 10 days as "every PBI finishes before day 10."
- Never apply small-PBI percentiles to an unsplit large epic.
- Never use **one PBI's** cycle time to predict when **all 38 PBIs** finish without looking at throughput, dependencies, and concurrency.
- Never treat 20 samples as permanent proof for all conditions; check trends and representativeness.

An SLE helps set expectations, spot notable work item age, and prompt conversations before work stalls too long.

## 7. Probabilistic Forecasting: From Scenario Ranges to Monte Carlo

### 7.1. When Qualitative Scenarios Suffice

When the backlog is still blurry, data is scarce, or work types vary widely, start with scenarios:

| Scenario | Assumptions | How to Present |
| --- | --- | --- |
| **Favorable** | Few integration bugs, no added scope, throughput holds near recent highs | "Trial build could arrive in roughly four weeks if these conditions hold." |
| **Baseline** | Pace near most weeks' history, some clarification needed | "Plan around five weeks and inspect weekly." |
| **Adverse** | Prolonged dependencies, heavy bugs, or scope growth | "Risks six weeks or more; must adjust scope/resources to keep fixed date." |

Scenarios clarify conditions; they **cannot reliably carry probabilities** without sufficient data or modeling.

### 7.2. How Does Monte Carlo Simulation Work?

With sufficiently representative throughput history, Monte Carlo simulation generates a **distribution of completion durations** by sampling many future runs from historical data or a defined model.

Conceptually:

~~~text
Inputs:
  Remaining PBIs, weekly throughput history,
  scope and team capacity conditions.

For each simulation trial:
  remaining = count of remaining PBIs
  weeks = 0
  While remaining > 0:
      Sample one week's throughput from data/model
      remaining -= sampled throughput
      weeks += 1
  Record weeks

Repeat many times:
  Aggregate week counts across simulated trials.
  Check percentage of trials finishing before decision milestone.
~~~

Example phrasing (**illustrative, not computed from the table above**):

> "Under current model and assumptions, roughly 70% of simulated runs complete the defined scope before the target date. This figure applies only to current scope, history, and sampling method; if scope expands or new dependencies appear, we must re-forecast."

Simulation cannot remove uncertainties from architecture shifts, new requirements, week-to-week correlations, or unprecedented incidents. Use probabilistic outputs to **prepare decisions and contingencies**, not to slap "95% guaranteed" onto weak assumptions.

### 7.3. Matching Confidence Levels to Risk

An internal demo can tolerate higher uncertainty than an irreversible data migration milestone. Clarify **consequences of delay or partial delivery**, who holds authority to accept risk, and appropriate margins.

No single "85%" or "95%" threshold fits every team. Discuss confidence levels in light of impact, contingency cost, and data reliability.

## 8. How to Manage Truly Fixed Deadlines

A fixed milestone can come from a launch conference, contract clause, regulatory obligation, legacy system sunset, or partner schedule. When dates cannot move, turn commitments into **specific verifiable outcomes**, rather than "the entire backlog must be Done."

### 8.1. Identify Non-Negotiables

A release agreement should clarify:

1. **Date and time zone:** e.g., 2027-06-30 at 17:00 ICT, if truly agreed.
2. **Minimum required outcomes:** which users must complete which flows?
3. **Acceptance criteria:** what business conditions and verification evidence?
4. **Mandatory quality standards:** Definition of Done, security, data safety, compliance, and operability.
5. **Negotiable scope:** which features can defer, phase, or use controlled interim workarounds?
6. **Dependencies and owners:** who must supply APIs, data, approvals, environments, or devices?
7. **Decision authority and miss handling:** who can alter scope, move dates, trigger contingencies, or stop release?

If **date, large scope, resources, and quality** are all held rigid while forecasts show infeasibility, surface the contradiction rather than turning it into silent pressure on Developers.

### 8.2. Keep Dates by Managing Scope, Not Hiding Status

A commonly suitable grouping:

- **Must-have:** genuinely indispensable to deliver the committed outcome and meet constraints.
- **Should-have:** high value yet shippable later while core flows stay useful.
- **Could-have:** welcome improvements if capacity allows, not relied upon for main obligations.
- **Not in this wave:** ideas lacking evidence, heavy dependencies, or unrelated to near-term goals.

This is a reference prioritization aid, not an official Scrum ordering rule. Test "Must-have" by asking: **If we drop this item, can users still achieve the minimum goal? Does dropping it break safety bars or committed obligations?**

Never call an item "finished" before meeting DoD. If a temporary workaround is needed, state its scope, limits, risks, and remaining follow-up work explicitly.

### 8.3. When Truly Impossible to Meet

Proactively bring concrete options:

| Option | When to Consider | Trade-off / Risk |
| --- | --- | --- |
| **Trim or split scope** | A minimum flow still delivers value and meets obligations | Secondary features ship later; communicate clearly |
| **Phased release** | Can restrict to a user group or region without breaching obligations | Requires monitoring, rollback capability, and support |
| **Clear dependencies early** | Bottleneck sits in unready environment, API, or decision | May need cross-team coordination |
| **Adjust resources/collaboration** | Skills and work can split effectively | Adding people adds onboarding drag; never speeds linearly |
| **Renegotiate deadline** | Authorized parties accept date adjustment | May impact contracts or partner schedules |
| **Hold release when unsafe** | Severe defects, data loss, or unacceptable risk exist | Must trigger communication channels, backups, and accountability |

**Options never to pick:** relabeling unfinished items Done, skipping critical tests, hiding bugs, or relying on sustained overtime as the default fix for every forecast miss.

## 9. End-to-End Scenario: Fixed Partner Delivery Date

### 9.1. Context

An online learning platform team has the product goal: **newcomers can enroll, open lessons, and continue studying without losing progress**. A partner scheduled delivery of a pilot build on **2027-06-30** (example date).

Full planned list currently holds **38 PBIs**. Past six weeks' throughput was **8, 10, 9, 11, 7, 10 PBIs/week**, though uniform PBI size remains an assumption to check. At planning time, **five weeks** remain until delivery.

### 9.2. Full-Scope Forecast

At the recent high of **11 PBIs/week**, finishing 38 items needs at least roughly **four weeks**. At the observed low of **7 PBIs/week**, it needs roughly **six weeks**. The average around **9.2 PBIs/week** suggests roughly **five weeks** rounded to full weeks.

Conclusion:

> "Under historical conditions and unchanged scope, all 38 PBIs could take roughly 4–6 weeks. With five weeks left until delivery, **completing full scope is not certain enough**. The forecast must update as unknown PBIs clarify and incoming progress data arrives."

This remains a quick throughput check, **not a validated probability distribution**. If several PBIs prove unusually large or hide unresolved dependencies, risk rises further.

### 9.3. Renegotiating Minimum Content

The Product Owner, Developers, and stakeholders agree the pilot must include:

- **Registration and sign-in flow** working accurately for pilot users.
- **Opening the first lesson and saving progress** working on target devices.
- **Error behavior on network/progress-save failure** controlled, never claiming saved success when unconfirmed.
- **Testing, permissions, data safety, and supportability** meeting applicable standards.
- **User guides and support channel** for the partner during trial scope.

After splitting and negotiating, suppose minimum scope equals **24 PBIs** broadly similar to past work. Features like leaderboards, extra UI themes, or advanced analytics move to a later wave.

With throughput of **7–11 PBIs/week**, 24 PBIs might take roughly **3–4 weeks** under straightforward conditions, leaving breathing room within five weeks. This **lowers pressure under current assumptions without guaranteeing the deadline**: defects, dependencies, contract demands, or undiscovered work can still surface.

### 9.4. Setting Conditions and Decision Checkpoints

| Checkpoint | Evidence to Inspect | Decisions Triggered |
| --- | --- | --- |
| After week 1 | PBIs meeting DoD, integration bugs, progress-storage dependency | Refresh forecast, split off secondary features early |
| After week 2 | Does sign-in → open lesson → save progress run end-to-end? | Focus on locking core slice, curb starting new items |
| After week 3 | Regression tests, work item age, severe defects, pilot ops readiness | Trigger limited release path if warranted |
| Before delivery day | Acceptance evidence, deploy status, support, rollback plan | Decide release readiness, or escalate and execute miss handling |

Checkpoints are **decision gates**, not promises that each week's planned items finish every Friday. Update them with new facts while keeping partner obligations transparent.

### 9.5. Sample Stakeholder Forecast Report

~~~text
Goal: Pilot for enroll -> open lesson -> save progress
External deadline: 2027-06-30 (example)
Mandatory scope: 24 clarified PBIs with acceptance conditions
Deferred scope: Remaining 14 PBIs from full plan
Forecast data: recent 6-week throughput = 8, 10, 9, 11, 7, 10
Current assessment: minimum scope has ~3-4 week completion scenario
Conditions: stable backlog, similar work types, no major dependency delays
Top risks: progress-save integration, data checks on connection drop
Signals to watch: throughput, open item age, severe bugs, end-to-end flow
Review checkpoints: end of next week and whenever assumptions shift
Product scope owner: Product Owner per Scrum accountability
Release/risk sign-off: per actual organizational policy and authority
Contingency plan: restrict pilot cohort or negotiate with partner
~~~

This illustrative template does not grant the Product Owner unilateral authority over contracts or safety risks. Contracting, acceptance, and release sign-off must follow real organizational governance.

### 9.6. After Release, Value Must Still Be Validated

Hitting a delivery date only shows a milestone was met. The team still checks whether learners **open lessons, finish lessons, and retain progress** reliably. An Increment passing acceptance criteria and DoD is necessary, yet **does not automatically prove the Product Goal succeeded**.

Through early feedback, Product Backlog ordering can adapt: if users struggle picking lessons, prioritize onboarding UX; if progress-save bugs occur often, fix reliability before adding advanced reports.

## 10. How Do Scrum, Kanban, and XP Support Managing Forecasts?

### 10.1. Scrum: Fixed Sprint Duration, Adaptable Plans

In Scrum:

- **Product Owner** is accountable for maximizing value and effective Product Backlog management.
- **Developers** build and adapt the Sprint Backlog plan, accountable for quality per the Definition of Done.
- **Sprint Planning** shapes the Sprint Goal, selects PBIs, and builds a plan; it does not turn every PBI estimate into a guaranteed completion promise.
- **Daily Scrum** inspects progress toward the Sprint Goal and adapts daily plans.
- **Sprint Review** inspects the Increment and new context to inform Product Backlog adaptation.
- **Sprint Retrospective** improves processes, including how work is clarified and forecast.

Sprints have a fixed length of **one month or less**. If the Sprint Goal becomes obsolete, the Product Owner may cancel the Sprint; that is not a routine tool to "solve" forecasts missing a few PBIs.

**Velocity**, if used, can help forecast **that same team's** capacity under consistent estimation. Story points are not standard hours, nor for comparing team productivity or pressuring velocity upward. When story-splitting habits change, revisit forecasts from older history.

### 10.2. Kanban: Flow-Based Forecasting and Early Delay Signals

Kanban focuses on managing workflow. **Throughput** answers "How many items can likely finish in a timeframe?", while **cycle time/SLE** answers "How long does a started item typically take?". **Work item age** catches an active item moving slower than history before it becomes late.

**WIP limits** help finish in-progress work, cut context switching, and expose bottlenecks. Tune WIP, work classification, and urgent policies from observation—not just to make charts look prettier.

If applying a **fixed-date class of service** in Kanban, a team can give special handling rules to items due by a known milestone. That setup **does not eliminate risk**, nor replace negotiating scope, dependencies, and acceptance conditions.

### 10.3. XP: Reducing Technical Uncertainty for Trustworthy Forecasts

A plan looking feasible can slip badly if late integration uncovers defects. **Extreme Programming (XP)** practices like automated testing, TDD where fitting, continuous integration, refactoring, and technical collaboration help:

- Spot gaps between expected behavior and running software early.
- Deliver integrated slices frequently instead of waiting for end-of-phase merges.
- Cut rework from regression defects.
- Adjust scope more safely when new evidence arrives.

These practices support forecasts by **cutting technical variance and risk**, without guaranteeing every requirement finishes on date regardless of complexity.

## 11. Communicating Forecasts and Risks Without False Commitments

### 11.1. Structured Answers

When stakeholders ask "Will we make it?", answer in four parts:

1. **Scope:** which product slice and completion bar are we discussing?
2. **Current forecast:** date or range, plus confidence and method if data supports.
3. **Assumptions/risks:** what must hold; what factors could alter results?
4. **Actions and update timing:** how is the team cutting uncertainty and when will stakeholders hear next?

Example phrasing:

> "For the agreed enrollment and progress-saving flows, the current forecast is three to four weeks based on the past six weeks' throughput. Partner milestone is five weeks out. Biggest risk is progress-save integration over unstable networks; the team will run end-to-end tests this week and refresh the forecast afterward. Advanced reporting items have been deferred to a later wave."

This beats both unfounded "definitely on time" and unhelpful "impossible to tell" when the team actually holds data for a conditional forecast.

### 11.2. What to Communicate When a Forecast Changes?

| Item | Sample Report |
| --- | --- |
| **What changed** | Uncovered a new API dependency or underestimated progress-sync complexity |
| **Impact** | Full-scope forecast shifted from 4–6 to 5–7 weeks under new assumptions |
| **Commitment effect** | Partner milestone is five weeks away, so scope cuts or negotiation are needed |
| **Options** | Deliver core flow, do limited release, or move milestone via authorized channels |
| **Decision and owner** | Product Owner/authorized roles finalize scope; team updates plan |
| **Review point** | After integration tests and next week's flow metrics |

**Accountability is not keeping the old forecast number frozen.** Accountability is clarifying what changed, why, and which decisions are required.

### 11.3. Never Pressure Data to Look Better

Behaviors that corrupt forecasts:

- Moving PBIs to Done without meeting the Definition of Done.
- Splitting tickets purely to inflate throughput without keeping comparable work units.
- Inflating point estimates to boost velocity without changing value or capacity.
- Excluding blocked PBIs or tough bugs from metrics.
- Averaging a few peak Sprints while ignoring incident weeks.
- Claiming 90% probability without stating model, data, and assumptions.
- Changing "started" or "completed" definitions across periods while comparing them as identical.

Metrics aid planning only when **recorded honestly**.

## 12. Common Misconceptions

| Misconception | Consequence | Appropriate Understanding |
| --- | --- | --- |
| "Agile means no deadline commitments." | Partners cannot coordinate real events or contracts | Deadlines can be managed by defining minimum outcomes and trade-offs |
| "With a deadline, forecasts aren't needed." | Risks stay hidden until the last minute | Use forecasts to track likelihood of meeting commitments |
| "A 5-day estimate guarantees finishing in 5 days." | Confuses estimate with future outcome | State assumptions, variance, wait times, and dependencies |
| "Sprints are fixed-length so every PBI must finish." | Lowered quality or fake Done reporting | Protect Sprint Goal, adjust scope when needed, keep DoD |
| "Higher velocity guarantees earlier delivery." | Incentivizes point inflation, ignores outcomes | Use velocity inside team context; watch quality and real capability |
| "P85 cycle time means 100% finish by that day." | Creates unfounded commitments | P85 is an observed percentile; items still exceed it |
| "Monte Carlo gives exact release dates." | Ignores assumptions on data, variance, and scope | Interpret as a conditional scenario distribution |
| "Adding people late immediately speeds work proportionally." | Coordination, onboarding, and defect costs can climb | Add capacity only when work splits cleanly and payoff is realistic |
| "To hit dates we can skip testing." | Post-release bugs and risks spike | Adjust scope/dates while preserving mandatory quality bars |
| "Reporting risks shows lack of commitment." | Teams hide issues, missing early fixes | Surfacing evidence-based risk is responsible behavior |
| "Scope placed on the roadmap cannot change." | Investing in low-value features after context shifts | Reprioritize backlog based on feedback and real obligations |

## 13. Questions for a Release Planning Session

Before announcing dates, the Product Owner, Developers, and stakeholders can clarify together:

### On Goals and Scope

- Which **Product Goal** or user outcome must this release serve?
- What are the **mandatory** user flows and acceptance criteria?
- Which items are optional extras if time remains?
- Are any business assumptions unverified before locking scope?

### On Data and Risks

- Does throughput/cycle time history represent upcoming work?
- How many PBIs remain unsplit or have unclear dependencies?
- Which active items are blocked or unusually aged?
- Does new scope cover security, data, ops, and testing?

### On Commitments and Options

- Is the date an **internal target** or a **fixed obligation**?
- Who holds authority to move dates, change scope, and approve release?
- What evidence proves the release is complete?
- If forecasts warn of delay, what can defer and when must decisions happen?
- When will forecasts refresh, who gets informed, and where is history kept?

No single marathon meeting is needed for all questions. Gather data asynchronously, focus discussion on unclear points, and record decisions.

## 14. Practice Exercises

### Exercise 1 — Classifying Statements

Classify each statement as **estimate**, **forecast**, **target**, or **fixed-date commitment**, and note missing info:

1. "Based on the last 8 weeks, this backlog portion will likely take 5–7 weeks if no requests are added."
2. "API integration looks like roughly 3 days once full docs arrive."
3. "We want to announce the pilot in August."
4. "The contract requires delivering order-status lookup before 17:00 on 2027-09-15."
5. "I promise 100% of PBIs will finish this Sprint because Sprints are two weeks."

**Hint:** (1) forecast needing uncertainty and assumptions; (2) estimate; (3) target; (4) fixed-date commitment needing acceptance criteria, time zone, and authority; (5) unfounded assertion misunderstanding Scrum commitments.

### Exercise 2 — Forecasting from Throughput

A team has six-week throughput of **8, 10, 9, 11, 7, 10** items/week with **38** similar items left.

1. Calculate total throughput and weekly average.
2. Compute time scenarios from **7** and **11** items/week, rounded up to weeks.
3. Explain why this range **is not yet a deadline probability**.
4. With only five weeks left, propose **two risk-reduction actions** without lowering the Definition of Done.

**Hint:** total 55, average ~9.2/week. Rough scenarios are **4–6 weeks**. Check item sizes, scope, dependencies, bugs, historical data, and consider splitting out a minimum slice.

### Exercise 3 — Reading a Service Level Expectation

Out of 20 completed items, 17 took **10 days or less** after starting; three took longer.

1. What is the observed rate within 10 days?
2. Why cannot the team promise every item finishes within 10 days?
3. What does an active PBI at 13 days open signal?
4. If the workflow changes sharply, what happens to the old SLE?

**Hint:** 85%; this is a forecast signal from observed samples, not a guaranteed deadline. A 13-day work item age calls for checking blockers/dependencies; the SLE must be revisited when data ceases to be representative.

### Exercise 4 — Negotiating a Fixed Delivery Milestone

A partner requires a pilot build on a contracted date. The team forecasts **6–8 weeks** to finish all features, while only **5 weeks** remain.

Write a negotiation plan covering:

- **Minimum flow** genuinely needed and acceptance evidence.
- Features that can defer or phase out.
- Non-negotiable security, data, and quality constraints.
- Two major risks and how to cut uncertainty in week one.
- Next checkpoint, decision-makers, and how to report slippage risks.

**Hint:** never assert "adding people will make it"; cite real impact and capacity. If the contract prohibits scope cuts, authorized parties must conduct renegotiation.

### Exercise 5 — Fixing a Report That Distorts Commitments

A team reports: "Sprint hit 60 story points, so delivery on schedule is guaranteed." Yet several PBIs missed DoD, many integration defects remain unresolved, and the past two weeks both had unplanned emergent work.

**Task:** identify at least **four flaws** in the conclusion; rewrite a brief report covering **scope, data, uncertainty, risks, and update actions**.

**Hint:** story points do not measure outcomes or calendar completion; PBIs missing DoD cannot count as finished Increments; emergent work and integration bugs must factor into forecasts.

### Exercise 6 — Creating a Forecast Card for Your Project

Fill this template using a real project:

~~~text
Product Goal / user outcome:
Delivery date needed and date type (target / fixed commitment):
Minimum scope and acceptance criteria:
Definition of Done:
Remaining items and their uniformity:
Throughput / cycle time data or why data is missing:
Current forecast (range, probability if method-backed):
Forecast assumptions:
Top three risks/dependencies:
Negotiable scope:
Contingency plan:
Decision-makers and people to notify:
Next check date/point:
Evidence that will update the forecast:
~~~

**Self-assessment:** could someone outside the project distinguish **what the team projects**, **what the team committed to**, **conditions to hold the commitment**, and **actions if the forecast shifts**?

## 15. Summary

In Agile, planning is not predicting the future accurately and forbidding change. Teams use **early feedback, incremental delivery, and workflow data** to improve decisions under uncertainty.

Remember these points:

1. **Estimates** describe expected size or effort; **forecasts** describe conditional future outcomes; **targets** are desired milestones; **fixed-date commitments** are constraints managed and satisfied under agreed conditions.
2. **Scrum holds commitments for Product Goal, Sprint Goal, and Definition of Done**; a fixed-duration Sprint does not mean every initial PBI is guaranteed finished.
3. **Throughput, cycle time, WIP, work item age, and SLE** ground teams in real history; Monte Carlo simulations add scenario distributions when data and assumptions fit.
4. **Fixed deadlines need clear minimum scope, acceptance criteria, quality bars, decision authority, and contingencies.** When constraints are infeasible, escalate early and negotiate with facts.
5. **Scrum supports cadenced inspection and adaptation, Kanban supports flow forecasting, and XP cuts technical change risk.** No method turns uncertainty into absolute promises.
6. **Updating forecasts is responsible behavior** when context or evidence shifts. What is dangerous is freezing old numbers and hiding problems.

> **Key question to remember:** "Is this milestone something we *hope to reach*, something we *forecast we can reach*, or something we *committed to meet*—and what evidence separates those three?"

### References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html) — early feedback, incremental value delivery, adaptation, and sustainable pace.
- [The Scrum Guide](https://scrumguides.org/scrum-guide.html) — Product Goal, Sprint Goal, Definition of Done, Sprint timebox, and inspection/adaptation.
- [The Kanban Guide](https://kanbanguides.org/) — throughput, cycle time, work item age, WIP, and Service Level Expectation.
- [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — technical practices enabling frequent integration, testing, and safe change.

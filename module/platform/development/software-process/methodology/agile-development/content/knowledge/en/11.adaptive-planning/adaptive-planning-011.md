# Maintaining Predictability Without Locking Every Detail Upfront

A development team is asked: **"When can the online learning platform launch the new course-enrollment feature?"** Managers need timing to coordinate communications, support, and operations. If the team answers "We're Agile so we don't plan," other groups struggle to prepare. Yet if the team immediately promises an exact date and a list of 40 unclarified features, the plan becomes a chain of unfounded promises: once payment, permission, or learner-behavior snags arise, the team faces choosing between hiding risk, cutting quality, or missing dates.

**Adaptive planning** offers a third path: keep **clear goals, boundaries, inspection cadences, and transparent forecasting**, while allowing unverified details to change. The team plans enough to coordinate and make decisions, builds usable product increments, compares forecasts against real outcomes, and updates choices as new facts arrive.

In the **AGILE_DEVELOPMENT** module, this mindset connects directly to Agile values and principles: prioritizing early feedback, incremental delivery, and continuous improvement. User stories and the Product Backlog capture adjustable options; Scrum uses the Product Goal, Sprint Goal, Increment, and inspection cadences; Kanban uses workflow data to forecast; XP and engineering practices preserve frequent delivery without sacrificing quality.

> **Core message:** Agile does not discard predictability. Agile creates **evidence-backed forecasts useful for decisions and updated as reality evolves**, instead of mistaking a detailed upfront plan for certainty.

## Learning Objectives

After this lesson, you can:

1. Distinguish **goal**, **plan**, **forecast**, **commitment**, **scope**, **timeline**, and **confidence**.
2. Explain why over-specifying the entire future early creates illusory progress, while skipping planning causes poor coordination.
3. Apply **rolling-wave planning**: detailed enough near term for execution, directional and hypothesis-driven further out.
4. Build short- and medium-term forecasts using goals, clarified backlogs, realistic capacity, dependencies, risks, and Increment evidence.
5. Use workflow throughput, cycle time, work item age, WIP, and Service Level Expectation (SLE) in proper context; recognize limits of velocity and story points.
6. Communicate forecasts via **scope, conditions, uncertainty ranges, and review checkpoints**, rather than promising one firm date from weak data.
7. Responsibly adjust priority order, scope, or timing while protecting quality, safety, and mandatory obligations.

## 1. Predictability Does Not Mean Freezing Plans

In software development, stakeholders need predictions to set budgets, coordinate teams, prepare communications, fulfill contracts, and manage risks. That need is legitimate. What is unrealistic is assuming **every requirement, dependency, pace, and user behavior is known for sure on day one**.

### 1.1. Six Concepts to Separate

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Goal** | What meaningful change do we want to achieve? | Learners can self-enroll and start a course |
| **Scope** | Which capabilities/items will be included? | Free course enrollment, status tracking, one payment method |
| **Plan** | How do we intend to coordinate and act? | Clarify flows, slice work, verify integration, release incrementally |
| **Forecast** | Based on current info, which capabilities can likely finish in what range? | With stated capacity and assumptions, expect item group to finish within a week range |
| **Commitment** | What do parties actually take responsibility to uphold or reach per agreement? | Never lower safety bars; inspect progress on cadence; in Scrum stay focused on Sprint Goal |
| **Progress evidence** | What is working, tested, or actually observed? | An Increment meeting Definition of Done and trialed by learners |

A forecast is **decision-support information**, not a guaranteed promise. A commitment must also name **the object of commitment**. There is a vast difference between "the team commits to transparent risk reporting, prioritizing the goal, and upholding quality bars" and "the team guarantees every unclarified feature finishes on exact day X come what may."

### 1.2. What Should Stay Stable vs. What Can Change

| Usually Needs Enough Stability to Align | Can Change When New Information Arrives |
| --- | --- |
| Target user problems and current product goal | UI details and interaction layouts |
| Legal, safety, security, and mandatory quality obligations | Ordering of some Product Backlog Items |
| Roles, decision authority, and coordination mechanisms | Unverified technical implementation options |
| Mandatory milestones or budget caps **if truly fixed** | Scope of non-essential capabilities |
| Forecast review cadence and risk-escalation rules | Feature count inside a release |
| Definition of when an outcome counts as verified | Hypotheses and metrics when gaps emerge |

Not even the product goal is immutable forever. When data proves the initial goal wrong, the Product Owner and accountable authorities must re-evaluate. However, **changing goals daily** destroys focus just as badly as locking every detail upfront.

### 1.3. Why Can a "Very Detailed" Plan Be Less Reliable?

A schedule reading "day 3 finish all APIs, day 8 finish UI, day 12 test, day 15 release" looks precise. Yet granularity creates zero extra knowledge if the team does not know whether the partner API is live, datasets are valid, or users want the designed flow.

When inputs are missing, a day-by-day schedule merely expresses **undisclosed assumptions**. A range forecast stating risks and checkpoints usually serves decisions much better.

The point is not avoiding schedules altogether: deployment dates, testing windows, and training alignment can be very concrete when dates near and evidence is solid. **Detail should grow with proximity and certainty**, not uniformly across every future month.

## 2. Uncertainty Is to Be Managed, Not Hidden

When building products, many questions remain open:

- **Demand:** Which behavior do users genuinely need? Does the planned solution help them?
- **Business scope:** Which cases are mandatory versus later polish?
- **Engineering:** Will architecture, libraries, performance, or integrations hold up?
- **Data:** What is current data quality, ownership, and migration feasibility?
- **Dependencies:** Will other teams, vendors, approvals, or test environments be ready in time?
- **Capacity:** How much real time remains after production support, leave, maintenance, and incidents?
- **Operations:** Can we deploy, monitor, roll back, and support the software safely?
- **Context:** Are regulations, markets, users, or organizational priorities shifting?

Teams do not have to erase every uncertainty before starting. **Teams must spot uncertainty early enough to pick effective risk-reduction steps.**

### 2.1. Three Different Responses to Uncertainty

| Situation | Appropriate Response | Example |
| --- | --- | --- |
| Unknown can be asked and settled quickly | Clarify with knowledgeable people or decision-makers | Expiration policy for verification links |
| Unknown because problem has too many cases | Trim scope and pick a small slice | Support free course enrollment before multiple payment methods, if demand matches |
| Unknown due to technical or market risk | Run timeboxed experiments with learning criteria | Payment-gateway sandbox spike; observe users on a prototype |

A **spike** cuts uncertainty yet does not automatically become a product Increment meeting the Definition of Done. Checking a sandbox API does not mean live payments are ready.

### 2.2. Tie Risks to Impacts and Decisions

Instead of writing "integration risk: high," write:

> **Assumption:** Payment partner sends transaction statuses reliably enough to grant course access.  
> **Unknown:** How the partner handles duplicate callbacks and pending transactions.  
> **Consequence:** Cannot confirm payment status or forecast paid-flow completion.  
> **Action:** Timeboxed sandbox trial testing idempotency and error cases.  
> **Review point:** After trial results and integration decision.

Framing risks this way tells the team whether to **clarify, trim scope, build fallbacks, or refresh forecasts**.

## 3. Rolling-Wave Planning: Detailed Near, Flexible Far

**Rolling-wave planning** plans across multiple horizons. Near, relatively certain work is described clearly enough to execute; distant work stays at goals, desired capabilities, dependencies, and hypotheses. As time passes and new evidence arrives, the team elaborates subsequent pieces.

~~~mermaid
flowchart LR
    A["Product direction\nGoals and hypotheses"] --> B["Medium-term plan\nCapabilities and checkpoints"]
    B --> C["Near-term plan\nClarified backlog"]
    C --> D["Build and test\nQuality Increment"]
    D --> E["Feedback and data\nReal progress"]
    E -. "Update priorities, forecasts" .-> B
    E -. "Adapt Product Backlog" .-> C
    E -. "Validate hypotheses" .-> A
~~~

### 3.1. Three Illustrative Horizons

| Horizon | What Should Be Clear | What Can Stay Open | How to Inspect |
| --- | --- | --- | --- |
| **Near: days to one Sprint or pull cycle** | Immediate goal, completable slices, AC, DoD, dependencies to clear, verification plan | Technical details discovered during build; adjustable task plan | Daily Scrum/flow check, testing, Increment |
| **Medium: multiple Sprints or coming weeks** | Priority capabilities, risks, scope/date forecasts, alignment milestones | Exact order and details of unrefined items | Product reviews, throughput/cycle time data, roadmap check |
| **Far: a quarter or more depending on product** | Desired outcomes, investment themes, constraints, hypotheses to test | Exhaustive feature list, exact estimates, detailed tech specs | Strategic checkpoints, usage results, market data |

These timeframes are **illustrative only**. A system with long certification cycles may need different near-term horizons than a team deploying web updates daily. Never confuse "high-level distant plan" with "ignoring long-lead dependencies." Obligations or dependencies needing long prep must be surfaced early.

### 3.2. Deeply Clarify Only Items Likely to Be Picked Soon

A Product Backlog can hold:

1. Near-term items already carrying user stories, AC, dependencies, and verification plans.
2. Medium-term capabilities described only by problem, value, rough size, and risk.
3. Distant ideas holding hypotheses alone, without specifying every edge case.

Closer to execution, define behaviors, split into **vertical slices**, and check DoD feasibility. When priorities shift, ideas without heavy upfront analysis cause far less waste.

### 3.3. An Outcome-Oriented Roadmap Instead of Locked Feature Lists

| Illustrative Phase | Target Outcome / Capability | Currently Projected | Still Open |
| --- | --- | --- | --- |
| **Now** | Learners enroll in free courses and enter lesson one | Finish end-to-end flow and permission testing | Small UI tweaks from feedback |
| **Next** | Paid learners see clear, accurate, safe transaction status | Integrate one payment method and handle core states | Additional methods; presentation of rare edge cases |
| **Later** | Learners self-resolve complex enrollment cases | Explore refunds, enrollment edits, self-service | Exact solutions and order depend on usage data |

This roadmap informs stakeholders of **direction and alignment points** without implying distant features are promised on exact dates. When a milestone is mandatory, label it a **constraint** and evaluate feasible scope and risk accordingly.

## 4. From Outputs and Goals to a Verifiable Plan

A team can forecast closed ticket counts accurately yet still have no idea what users accomplished. Plans must connect two forms of evidence:

- **Outputs / completion capability:** Increments genuinely meeting DoD, verifiable, usable, and integrated.
- **Outcomes:** Do users actually perform tasks better after the software enters suitable context?

Example: a team wants to reduce friction when new users start studying. They pick a slice "learners access lesson one after enrollment," then monitor how many start studying unaided. If the feature works yet learners still miss the lesson, the team has evidence to reprioritize—whereas locking every screen upfront would make pivoting expensive.

### 4.1. Goals and Options in Scrum

In Scrum, three commitments pair with artifacts:

| Artifact | Commitment | Role in Adaptive Planning |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Long-term direction for product choices and backlog order |
| **Sprint Backlog** | **Sprint Goal** | Preserves one shared Sprint objective as Developers adapt execution |
| **Increment** | **Definition of Done** | Ensures finished work meets quality standards and is inspectable |

**A Sprint Goal is not an immutable ticket list.** In Sprint Planning, the Scrum Team crafts the Sprint Goal while Developers select Product Backlog Items and create a plan. When new facts arrive, Developers adapt the Sprint Backlog and negotiate scope with the Product Owner as needed, protecting the Sprint Goal and never lowering DoD.

**The Product Goal** does not promise every roadmap feature will be built. The Product Backlog continues evolving and reordering as new info arrives; the Product Owner is accountable for maximizing value and effective backlog management.

### 4.2. Difference Between Sprint Plans and Release Forecasts

| Plan Inside a Sprint | Release / Medium-Term Forecast |
| --- | --- |
| Focuses on Sprint Goal and feasibility within the Sprint | Focuses on capabilities deliverable over a period and associated risks |
| Developers own execution plan, adapted as they learn | Requires aligning Product Owner, Developers, and dependencies; sensitive to new facts |
| Uses DoD and Increment as completion proof | Relies on delivered Increments, workflow data, scope, and uncertainty |
| Never turns every task into a fixed promise | Never turns a forecast date into an absolute guarantee under uncertain scope |

Sprint Review inspects the Increment and discusses adaptations. It can lead to Product Backlog or release forecast updates; Sprint Review **is not a mandatory approval gate before releasing** an Increment meeting DoD.

### 4.3. Preventing Plans from Becoming "Illusory Progress"

Suppose a team reports:

> UI 100%, API 90%, database 100%, integration testing 20%.

No reliable average guarantees users can complete any specific task. Instead:

> **Met DoD:** learners browse free courses and enroll successfully.  
> **In progress:** paid transaction status not yet verified end-to-end.  
> **Risk:** partner callbacks remain untested.  
> **Next check:** test sandbox transactions across success, failure, and duplicates.  
> **Forecast impact:** paid flow awaits integration results; release scope revisits after testing.

This tells stakeholders far more for decisions than a blended layer-completion percentage.

## 5. What Makes Forecasts More Trustworthy?

A forecast must stem from **evidence, assumptions, and clear work-unit definitions**.

### 5.1. Define What Is Being Forecast

Before calculating, ask:

- Are we forecasting **one item**, **a capability group**, or **a product goal**?
- Does "finished" mean meeting DoD, deploying to staging, controlled release, or achieving usage outcomes?
- How many items are in scope and have they been split fairly uniformly?
- Does historical data share the same work types, start/end rules, and workflow?
- Are team capacity and major dependencies comparable to the prior period?

One team's ticket-closing speed cannot serve as a promise for another team when splitting habits and context differ.

### 5.2. Use Real History, Not Just Capacity Hopes

Look at **software actually finished** across multiple cycles, not just planned hours or initial story points. A team may stay busy yet wait frequently on approvals; usable delivery capacity is therefore lower than total work hours.

Inspect:

1. Number of relatively comparable items completed per period.
2. Time from item start to completion.
3. WIP levels and age of open items.
4. Unplanned work: production support, urgent bugs, ops rotation.
5. Shifts in staffing, technology, constraints, or item slicing.
6. Impact of incidents and post-release quality.

### 5.3. State Forecast Assumptions Openly

Example:

> "This forecast covers items split similarly to those finished over the past six weeks. It assumes the team keeps roughly similar capacity, no untested integration lacks a test environment, and quality controls stay intact. We will update once sandbox payment testing completes."

If a critical assumption fails, revisit the forecast. **Updating a forecast after new evidence is proper action**, not automatic planning failure.

## 6. Kanban and Workflow Metrics Supporting Forecasts

Kanban views work as a system with states, clear policies, and WIP limits where helpful. In the Kanban Guide, minimum flow metrics are **WIP, throughput, work item age, and cycle time**. They measure different things.

| Metric | Meaning | What Decisions It Supports | Misinterpretation Risk |
| --- | --- | --- | --- |
| **WIP — Work in Progress** | Items started yet unfinished at a point in time | Are we starting too much? Should we finish before pulling more? | Starving flow by dropping WIP too low; ignoring work types |
| **Throughput** | Items completed per time interval | Forecasting how much work a team/flow can finish in coming periods | Splitting tickets artificially to pad counts; mixing non-comparable items |
| **Cycle time** | Time from item start to completion per workflow rules | Seeing processing distribution to support per-item forecasts | Reporting only an average as a promise; omitting start/end bounds |
| **Work item age** | Time an active item has spent in the system since starting | Spotting items open too long so delay risks get handled early | Treating aged items as personal fault rather than finding blockers |

Teams may also track **lead time** from request intake to delivery, capturing pre-start queues too. Tie terms to agreed measurement points; never mix lead time and cycle time without explanation.

### 6.1. Example Throughput Forecast

Suppose a team keeps a fairly steady workflow with consistently sliced items, finishing over six prior weeks:

| Week | Items Meeting Completion Policy |
| --- | ---: |
| 1 | 4 |
| 2 | 5 |
| 3 | 3 |
| 4 | 6 |
| 5 | 4 |
| 6 | 5 |
| **Total** | **27** |

Illustrative average throughput:

\[
\frac{27 \text{ items}}{6 \text{ weeks}} = 4{,}5 \text{ items/week}
\]

If the capability group being forecast holds **24 comparable items**, simple division gives:

\[
\frac{24}{4{,}5} \approx 5{,}33 \text{ weeks}
\]

The figure **5.33 weeks is neither a promise nor a statistical confidence interval**. It is a rough historical average check. At 3 items/week, 24 items take roughly 8 weeks; at 6 items/week, roughly 4 weeks. **4–8 weeks here is an illustrative scenario range based on observed paces, not a proven probability interval.**

Check especially:

- Are the 24 items sliced like historical data?
- Do new payment items carry higher risk than older UI items?
- Will urgent work or external dependencies shift throughput?
- Might some items be cut from scope after feedback?
- Are all items counted complete under consistent quality policies?

If conditions diverge sharply, classify work or revise the model rather than relying on one average.

### 6.2. Scenario Forecasts Instead of a Single Date

A report might present:

| Scenario | Illustrative Assumptions | Roughly How Long for 24 Items? |
| --- | --- | --- |
| **Favorable workflow** | Steady capacity at 6 items/week | About 4 weeks |
| **Historical-average reference** | Average 4.5 items/week | About 5–6 weeks |
| **Constrained workflow** | Capacity only 3 items/week | About 8 weeks |

These scenarios do not represent "certainty" or "85% probability." They frame risk choices: to prepare deployment in five weeks, should the team trim scope, clear dependencies, raise finishing focus, or accept higher schedule risk? Accountable roles decide after weighing assumptions.

### 6.3. Probabilistic Forecasting When Data Suits It

With sufficient stable historical samples, teams can use **Monte Carlo simulation**: sample throughput from historical distributions, sum simulated weeks until reaching remaining items, and repeat many times to get a completion-duration distribution.

Illustrative pseudocode:

~~~text
historical_weekly_throughput = [4, 5, 3, 6, 4, 5]
remaining_items = 24
trial_results = []

repeat many_trials:
    done = 0
    weeks = 0

    while done < remaining_items:
        sample = randomly_select_from(historical_weekly_throughput)
        done = done + sample
        weeks = weeks + 1

    trial_results.append(weeks)

summarize_percentiles(trial_results)
report_assumptions_and_date_of_next_update()
~~~

This is **conceptual pseudocode**, not a calibrated model, and no exact probabilities are computed in this lesson. Historical sampling assumes past data represents the future and weeks can be sampled independently. With only six weeks of data, outputs can swing wildly. Simulation cannot account for unverified dependencies, uneven backlogs, process shifts, or rare major incidents.

If using percentiles, phrase accurately:

> "Under current model and assumptions, roughly N weeks is where simulations show X% of runs finish on or before that point."

Never state it as "guaranteed to finish" or hide input assumptions. When data is thin, **scenario ranges, wide intervals, and clear checkpoints** are more honest.

### 6.4. SLE Is a Service Expectation, Not a Per-Item Deadline Promise

A **Service Level Expectation (SLE)** in Kanban forecasts how long an item takes to traverse a workflow, commonly phrased as **a duration and probability**. Illustrative example:

> "Based on current historical data, roughly 85% of tracked items of this type finish within 8 days of starting."

This is **not a mandatory Kanban rule** and not a promise every item finishes by day eight. Numbers must stem from the team's own data and workflow rules. With only a few comparable observations, an SLE is not yet stable.

When an active item hits day 7 near an 8-day SLE, the team can proactively check dependencies, coordinate unblocking, or update forecasts. **Work item age** triggers action before lateness becomes a done deal.

### 6.5. Forecasting One Item vs. a Group of Items

- **Forecasting one item:** typically inspects cycle time distributions, work item age, and work type.
- **Forecasting a group of items:** typically inspects throughput, remaining items, WIP, and dependencies.
- **Forecasting outcomes:** requires usage telemetry, product trials, and feedback-latency awareness; cannot be inferred from ticket counts.

High throughput does not automatically yield more value if items are sliced arbitrarily or bugs stop users from completing tasks.

## 7. Velocity and Story Points: Conversation Aids, Not Value Metrics

Some Scrum Teams use **story points** for relative sizing and **velocity** to review points finished in past Sprints. These are potentially useful practices, **not mandatory artifacts, metrics, or commitments in the Scrum Guide**.

For instance, if a team typically finishes 18–24 points under its own convention, that aids next-Sprint scope talks. Still:

1. One point on team A never equals one point on team B.
2. Changing scales or slicing smaller alters velocity without changing value.
3. Story points do not capture wait times from dependencies.
4. A Sprint heavy on production incidents reduces product points finished.
5. High point totals do not prove Increments are useful or outcomes improved.

**Never use velocity as a KPI ranking people or pressuring teams to raise point totals each Sprint.** To forecast, teams must understand their own sizing, work mix, and real capacity. Throughput/cycle time can cross-check forecasts, without mixing differing units as interchangeable.

## 8. When a Milestone Date Is Truly Fixed

Not every release date is flexible. Dates can stem from contracts, events, school terms, regulations, or legacy-system sunsets. Agile is never an excuse to ignore those constraints.

### 8.1. Distinguishing "Fixed Date" from "All Scope Fixed"

Suppose a school must open registration before term start day. The timing is real. The team can evaluate:

- **Must have:** learners enroll validly, verify permissions, and view accurate status.
- **Deferrable if non-essential:** advanced course recommendations, deep UI themes, complex analytics.
- **Non-negotiable:** security controls, data correctness, mandatory obligations and quality bars.
- **Limited rollout options:** initial cohort or one supported channel, if legally and operationally sound.

A fixed date leads to **minimum useful, safe scope**—not "every initial request must stay fixed too."

### 8.2. Making the Trade-off Triangle Explicit

| Element | Decision Question |
| --- | --- |
| **Timing** | Is there a mandatory date? If moved, what are contractual/org consequences? |
| **Scope** | Which capabilities create core value, and which variants can wait? |
| **Capacity & cost** | How can we add support or clear dependencies without burnout? |
| **Quality / safety** | Which standards must never be lowered? |
| **Confidence** | What uncertainty remains in the forecast and what risk is acceptable? |

Never treat **quality, security, or safety** as a dial to turn down for schedule slips. Adding headcount late does not guarantee speedup either due to coordination, onboarding, and context sharing.

### 8.3. How to Communicate Fixed Date with Negotiable Scope

> "We are keeping term start day as our coordination milestone. Minimum mandatory scope is enrollment and accessing lesson one with proper permissions. Advanced reporting features are not committed for that date. Current forecasts still depend on payment validation; we will revisit after the integration milestone. DoD and security controls will not be reduced."

This empowers accountable people to **genuinely decide on scope and risk**, instead of receiving an attractive yet data-free schedule.

### 8.4. If Date, Scope, and Budget Are All Locked

When all three major constraints stay rigid amidst heavy uncertainty, teams cannot magically make an unfounded forecast certain. Surface likely consequences, negotiate resources/scope or alternative designs, reassess ability to meet obligations, and propose early validation milestones. Never swap risk analysis for the slogan "Agile will handle it."

## 9. Cutting Schedule Risk via Small, High-Quality Software Drops

Plans built on unintegrated tasks push most risk to the end. Delivering small Increments regularly tests technical and business assumptions earlier.

### 9.1. Slicing Vertically

Instead of:

~~~text
Week 1: Finish all UI
Week 2: Finish all APIs
Week 3: Finish database
Week 4: Full integration and testing
~~~

Consider:

~~~text
Slice 1: Free course enrollment -> access to lesson one
         (UI + API + data + tests)

Slice 2: View enrollment status and essential errors
         (UI + API + data + tests)

Slice 3: Process one supported payment method
         (verify integration + business rules + safety)

Slice 4: Expand methods and valuable variants
         (after learning from earlier slices)
~~~

The first slice delivers real usable behavior, not fake-data screens. Mandatory risks inside the current slice must still be addressed; never "slice smaller" by pushing security tests or critical bugs to later phases.

### 9.2. XP and the Capability to Change Safely

Practices like continuous integration, suitable automated testing, TDD where helpful, refactoring, and small releases cut the risk of requirement shifts breaking the product. Teams do not wait until month-end to discover whether changes integrate cleanly.

For example, if an email-verification bug blocks sign-up, a solid regression suite lets the team fix it rapidly while checking link expiration, duplicate requests, and access permissions remain intact.

**Strong technical capability does not decide product value by itself**, yet lowers the cost of experiments, feedback, and plan adjustments.

### 9.3. Slicing Small While Keeping Correctness

Part of a payment flow must never be reported "working" when:

- Success states are mocked in the UI.
- Course access is granted before reliable confirmation.
- Duplicate callbacks create duplicate transactions or invalid permissions.
- Service errors are masked as success notices.
- Account data can be accessed without authorization.

With only a prototype or sandbox validation, report exact **evidence and limits**. Production release forecasts must rest on real readiness conditions before users touch it.

## 10. Tracking Plans with Feedback Loops and Decision Gates

Adaptive planning needs an **update mechanism**, not merely promises of "staying flexible."

~~~mermaid
flowchart TD
    A["Current goal and forecast"] --> B["Select slice or experiment"]
    B --> C["Build, integrate, test"]
    C --> D["Increment / validation evidence"]
    D --> E["Workflow data and user feedback"]
    E --> F{"Assumptions still hold?"}
    F -->|Yes| G["Update forecast, continue priority"]
    F -->|No / unclear| H["Revisit scope, risk, or approach"]
    H --> I["New decision and checkpoint"]
    G --> A
    I --> A
~~~

### 10.1. Questions for Every Plan Review

1. **What is truly finished?** Which Increments meet DoD, and what capabilities are usable?
2. **What new facts emerged?** From users, technical environments, or dependencies?
3. **Did forecast assumptions shift?** Scope, throughput, staffing, quality, or complexity?
4. **Where does uncertainty sit now?** What is worth testing before forecasting details?
5. **Which decisions must change?** Backlog order, slices, checkpoints, rollout, or release strategy?
6. **Who decides and who needs to know?** Product Owner, Developers, ops, customers, legal, organization?

A review that only displays charts without producing decisions underuses feedback. Still, **deliberately keeping the plan unchanged after inspection** is a valid decision too.

### 10.2. On What Cadence Should Forecasts Update?

Do not update hourly without new evidence. Set cadences like:

- **Daily or flow-based:** check blocked items, work item age, WIP, and progress toward near-term goals.
- **After Sprints or suitable cycles:** inspect Increments, throughput/cycle time, risks, and lessons learned.
- **At dependency milestones:** update immediately on partner sign-offs, integration tests, or major risks.
- **On product/business cadence:** revisit roadmaps, goals, and shifts impacting communications, ops, or contracts.

Match cadence to how fast facts evolve. Failing to refresh when big assumptions break leaves old forecasts misleading; refreshing nonstop without new facts just creates noise.

## 11. End-to-End Scenario: Forecasting Course-Enrollment Launch

> **The scenario and all numbers here are hypothetical for analytical practice.** They are neither historical metrics of a real team nor standards/commitments for any specific product.

An online learning platform plans to open a new term in **8 weeks**. Marketing, support, and operations need to know what enrollment capabilities to prepare for. Initially stakeholders request **40 items**: free enrollment, multiple payment methods, invoicing, promo codes, refunds, course recommendations, admin dashboards, and extras.

### 11.1. Upfront Fixed Planning Approach

The team divides 40 items across eight weeks, saying "finish five items per week." Items vary wildly: changing a button label takes little effort, while partner payments involve many edge cases and dependencies. No evidence shows the team finishes five comparable items weekly.

This plan suffers three flaws:

1. **Forecast disconnected from real capability**, dividing unevenly sized work uniformly.
2. **Scope full of unclarified demands**, unclear which are mandatory for term launch.
3. **Unverified payment and permission dependencies**, piling risk toward the end.

Defending "40 items" at all costs pushes teams to mark unintegrated tickets Done or skip safety bounds. That yields zero real predictability.

### 11.2. Adaptive Approach: Defining the Minimum Outcome

The team works with the Product Owner, Developers, QA, ops, support, and accountable roles to define:

> **Minimum outcome for term launch:** eligible learners can self-enroll in supported courses, see accurate status, and access content properly when enrollment/payment conditions are valid.

Capabilities are grouped:

| Group | Examples | Role in Plan |
| --- | --- | --- |
| **Mandatory for goal & safety** | Create valid-permission enrollments, clear status, reliable integration, essential error handling, security controls | Non-negotiable to claim the flow works |
| **Important yet negotiable scope** | Secondary payment methods, advanced search, extra reports | Select by value and capacity after verifying core |
| **Research or test early** | Partner callbacks, post-payment access grants, current data quality | Cut uncertainty dominating forecasts |
| **Deferrable to later phases** | Rich dashboards, personalized recommendations, rare edge variants | Do not delay minimum outcome just for appearing on day-one list |

**Note:** If a specific payment method is contractually mandatory, it cannot casually move to "later." Grouping must reflect real constraints, not wishful simplification.

### 11.3. Near-Term and Far-Term Planning Differ

| Illustrative Window | Plan | Evidence / Decision Milestone |
| --- | --- | --- |
| **Weeks 1–2** | Finish one enrollment slice or probe critical integration; clarify AC, permissions, DoD | Verifiable Increment or clearly bounded spike results |
| **Weeks 3–4** | Prioritize enrollment status flow and selected payment integration | Transaction test results, duplicate/failure cases, workflow data |
| **Weeks 5–6** | Finish remaining mandatory capabilities, end-to-end tests, clear blockers, ops prep | Usable Increment, safety checks, rollout plan |
| **Weeks 7–8** | Based on reality, add feasible extensions and launch/support prep | Refreshed forecast, goal readiness, final go/no-go decision |

This table is a **directional plan**, not a promise that payment integration finishes in week four. As facts emerge, update scope, order, and forecasts; if safety risks persist, never declare readiness just because week eight arrived.

### 11.4. Using Data to Revisit Scope

Suppose the team inspects its past six similar weeks and sees throughput of **4, 5, 3, 6, 4, 5 items/week**. The backlog holds **24 relatively small, comparable items** serving the chosen goal; unclarified items or dissimilar integrations are tracked separately.

The team can state:

> "For 24 items sized similarly to past data, simple averaging suggests roughly 5–6 weeks. Yet throughput varied from 3 to 6 items/week and dependencies remain uncertain. We will monitor scenarios around 4–8 weeks as an initial risk conversation, not a confidence interval. Specifically, payment forecasts will update after integration verification."

If actual progress warns time may fall short, the Product Owner works with authorized stakeholders to **reorder or trim non-essential scope** instead of lowering DoD. If core capabilities still cannot finish safely before launch, the organization must **decide on contingency plans**.

### 11.5. Suppose New Feedback Arrives After Two Weeks

In learner trials, the team finds many users unsure whether enrollment succeeded because pending-payment status is confusing. Simultaneously, the payment partner sends duplicate callbacks in some cases. These two facts reshape the plan:

- **Prioritize early** clear status indicators and duplicate-callback handling.
- **Defer** advanced analytics dashboards not directly helping enrollment UX.
- **Refresh forecast** with newly clarified work and known integration risks.
- **Adjust validation plan** before declaring the payment flow usable.

The team did not fail because the backlog diverged from day one. On the contrary, early feedback showed what truly needed priority to reach the real goal.

### 11.6. Reporting to Coordinating Teams

> **Coordination milestone:** new term launch in 8 weeks (hypothetical milestone).  
> **Goal:** learners self-enroll and enter lesson one safely with accurate status.  
> **Verified:** basic enrollment works in integrated environment, meeting DoD in stated scope.  
> **Open risks:** payment callback and failure handling; decision pending integration results.  
> **Forecast:** comparable items estimated via throughput; high-risk parts presented separately.  
> **Negotiable scope:** advanced dashboards and non-essential conveniences.  
> **Decisions needed from stakeholders:** approve prioritizing enrollment reliability over extras; confirm contingency plan if partner is unready.  
> **Next update:** after callback tests and next Increment inspection.

Such a report equips marketing and operations far better than a bare "project 75% complete."

## 12. Governing Change Without Losing Accountability

Allowing adaptation never means adding every demand freely or changing Sprint Goals on every whim. You need a **change-decision mechanism**.

### 12.1. Six Priority Questions Before Adding Scope

When a stakeholder asks for an extra report while the team finishes enrollment, ask:

1. Which problem does this solve and what evidence exists?
2. Does it serve the Product Goal or phase goal better than current work?
3. Are there real legal mandates, severe incidents, or costs of delay?
4. If pulled in now, **which item gets pushed back, trimmed, or stopped**?
5. Are the new item's uncertainty and dependencies clarified?
6. Who holds prioritization authority, and who must be informed of consequences?

Skipping question 4 traps organizations in **scope accumulation**: everything is "highest priority" while capacity and time remain finite.

### 12.2. Decisions in Scrum

The Product Owner is accountable for ordering and clarifying the Product Backlog toward the Product Goal. Developers plan, maintain quality, and adapt work toward the Sprint Goal. When new items arrive, the team evaluates against goals, scope, risks, and respective accountabilities.

Avoid:

- Injecting every new request into a Sprint ignoring the Sprint Goal.
- Forcing Developers to keep an old task list when they find a better way to meet the goal.
- Lowering DoD to report completion before announced dates.
- Treating Sprint Review as a mandatory gate before Increments can release.

### 12.3. Decisions in Kanban

Teams define policies for replenishment, priority, work classes, and WIP. When urgent incidents strike, clear escalation rules apply and show impact on open items.

A well-refined item does not have to enter the system immediately when WIP is already high. Often **finishing blocked items** stabilizes forecasts more than pulling an "easy" new ticket.

### 12.4. When Dates or Goals Must Change

When new evidence proves core scope cannot meet the projected date:

1. Disclose changed evidence and broken assumptions.
2. Present feasible options with impacts and risks.
3. Identify non-negotiable constraints.
4. Escalate decisions to authorized roles; do not leave engineers carrying scope beyond their authority.
5. Update roadmap, forecasts, communications, and ops plans.
6. Set the next checkpoint and ownership for gathering evidence.

Planning quality shows in **how early and clearly variances are detected and handled**, not in clinging to a date despite reality.

## 13. Misconceptions to Avoid

### Misconception 1: "Agile means no planning"

Without plans, teams lack shared goals, miss dependency coordination, and leave customers unprepared. Agile needs planning treated as **a path hypothesis** updated empirically.

**Replacement:** Keep goals, inspection cadences, scope, and forecasts at detail matching the horizon.

### Misconception 2: "Day-by-day detailed plans make forecasts accurate"

When work carries uncertainty, granular numbers add apparent precision without adding knowledge.

**Replacement:** Give ranges and assumption-backed scenarios; detail near-term work and test distant risks early.

### Misconception 3: "Once a date is forecast, it cannot change"

A forecast left un-updated after scope or dependency shifts is stale info. Still, changing arbitrarily destroys trust.

**Replacement:** Set review points, record causes, and communicate impact when updating.

### Misconception 4: "Sprint commitment means closing every selected ticket"

The Scrum Guide ties Sprint Backlog commitment to the **Sprint Goal**. Developers adapt plans as they learn to reach the goal while upholding DoD. Never treat the Sprint's initial item list as immutable scope.

**Replacement:** Focus on the Sprint Goal; keep achieved vs. unfinished items transparent.

### Misconception 5: "Higher velocity guarantees earlier release"

Velocity depends on sizing and splitting. Changing scales, adding tiny tickets, or running high WIP can inflate numbers without producing useful Increments.

**Replacement:** Inspect Increments meeting DoD, comparable throughput/cycle time, and usage outcomes.

### Misconception 6: "Monte Carlo tells exact release dates"

Simulations output distributions per model and inputs. They can miss scope changes, dependencies, item size shifts, or unprecedented incidents.

**Replacement:** State assumptions, data sources, validity period, modeled probabilities, and update triggers.

### Misconception 7: "Fixed dates mean locking every feature"

When dates constrain work, separate **mandatory minimums** from deferrable extras. Never trim required quality or obligations.

**Replacement:** Use dates as decision inputs, negotiate scope, and prep contingencies when needed.

### Misconception 8: "Splitting stories small automatically cuts risk"

Many tiny stories may still hinge on one untested integration or represent isolated technical layers unusable alone.

**Replacement:** Slice end-to-end across behaviors or hypotheses, protect essential risk checks, and create genuinely testable Increments.

### Misconception 9: "Running lots in parallel finishes earlier"

High WIP increases context switching, wait times, and unverified work. Starting much does not equal finishing much.

**Replacement:** Govern WIP via policies, watch work item age, prioritize unblocking and finishing.

### Misconception 10: "Forecasting is strictly management's job"

Product Owners understand value and backlog order; Developers understand capacity, sizing, and technical risk; ops or partner teams hold other facts. Forecasts built solely on one group's wishes lack grounding.

**Replacement:** Combine perspectives while keeping clear decision authority and forecast conditions.

### Misconception 11: "Meeting DoD means the outcome is guaranteed"

An Increment meeting DoD proves software capability meets quality bars—not that users like or effectively use it.

**Replacement:** Track feedback and usage results; update the Product Backlog if value hypotheses fail.

### Misconception 12: "Every plan change is a failure"

Some changes reflect early learning that prevented wasting investment on wrong solutions. Others stem from weak coordination or decisions and call for improvement. You cannot judge solely from the fact that a plan evolved.

**Replacement:** Analyze causes, evidence, impact, and how the team improved forecasting or decisions.

## 14. A Transparent Forecast Report Template

The short template below suits status updates tied to a goal or release. Drop fields when work is simple.

~~~text
GOAL / AUDIENCE:
  [What must users be able to do?]

COORDINATION MILESTONE:
  [Mandatory date or forecast date?]

SCOPE:
  Mandatory:
  Negotiable:
  Not yet clear:

VERIFIED SO FAR:
  [Increments meeting DoD, environment, tested behavior]

CURRENT FORECAST:
  [Time range / expected scope / confidence if model-backed]

BASELINE DATA:
  [Throughput / cycle time / capacity / period / Done definition]

ASSUMPTIONS:
  [Backlog sizing, dependencies, capacity, quality]

RISKS AND BLOCKERS:
  [Impact, owner, due date / review point]

DECISIONS NEEDED:
  [Priorities, scope adjustments, option pick, who to consult]

NEXT UPDATE POINT:
  [When / after what evidence]
~~~

### 14.1. Three Forecast Phrasings to Distinguish

| Phrasing | Assessment | How to Improve |
| --- | --- | --- |
| "Definitely all finished on the 30th." | Misleading when scope and risks lack basis | Clarify commitment vs. forecast, scope, and conditions |
| "No idea when it finishes because Agile always changes." | Unhelpful for stakeholder coordination | Share knowns, scenarios, risk-reduction steps, and review points |
| "Based on current data, capability A can likely finish within the forecast range; integration B depends on trial day X. We will update once results arrive." | Testable, transparent on uncertainty, actionable | Maintain evidence; avoid inventing probabilities without models |

Never cite probability numbers like "90%" if purely gut feel or reassurance. If citing model probabilities, disclose the model and validity bounds.

## 15. A Four-Week Adoption Roadmap

A team that routinely promises exact dates yet keeps slipping can try this small improvement path:

| Week | Practical Focus | Actions | Expected Evidence |
| --- | --- | --- | --- |
| **1 — Understand current system** | Separate goals, hard dates, scope, and real capacity | Pick one key flow; inspect finished items, WIP, cycle time, dependencies, and incidents | Definition of Done, contextualized flow data, top unknowns list |
| **2 — Clarify and split** | Create more forecastable scope | Refine near-term items, slice vertically, set AC/DoD, probe key risks | Selectable item set, test milestones, explicit assumptions |
| **3 — Forecast and experiment** | Practice data-backed forecasts and build real Increments | Forecast via scenarios or history, prioritize finishing slices and testing dependencies | Tested Increments, forecast-vs.-actual gaps, lessons |
| **4 — Update and communicate** | Build reliable adaptation cadence | Inspect metrics, feedback, dependencies; reorder/rescope as needed; publish updated forecast | Conditional forecast report, named decision-makers, update checkpoint |

Do not expect four weeks alone to yield statistically strong history. Early goals are **clarifying definitions, collecting consistent data, and improving how uncertainty is discussed**. Model reliability improves over time.

## 16. Practice Exercises

### Exercise A — Distinguishing Plans, Forecasts, and Commitments

A team says:

1. "Over the next two weeks, we focus on letting learners verify emails and enter enrolled courses."
2. "We will prioritize integration, writing tests, and fixing critical bugs before adding extra UI."
3. "Based on current data, remaining items could take roughly five to eight weeks."
4. "We will not drop applicable security checks to hit the release date."

**Task:** Identify the goal, plan, forecast, and quality commitment in those statements. Which statement needs added assumptions?

<details>
<summary>Hint</summary>

Statement 1 states a short-term goal; 2 states an execution plan; 3 is a forecast needing work type, data, scope, and assumptions; 4 is a quality and boundary commitment. In Scrum, a goal can be expressed as a Sprint Goal without implying every backlog item must finish.

</details>

### Exercise B — Forecasting with Throughput Data

A team has weekly historical throughput of **4, 5, 3, 6, 4, 5 items**. **24** comparable items remain.

**Task:** Compute historical average, rough average-based duration, and two scenarios if future pace runs roughly 3 or 6 items/week. Why cannot these figures be called commitments or statistical confidence intervals?

<details>
<summary>Hint</summary>

Total 27 items in 6 weeks, averaging 4.5 items/week. Division 24/4.5 ≈ 5.33 weeks. At 3 items/week it takes ~8 weeks; at 6 items/week ~4 weeks. Outputs are merely scenarios assuming consistent throughput and item similarity without reliable probability distributions; dependencies, capacity, and scope can shift.

</details>

### Exercise C — One Mandatory Milestone, Many Desired Features

A training organization must open enrollment on term start day. Stakeholders request 20 features including learner permissions, free enrollment, payments, course recommendations, and rich dashboards.

**Task:** Propose how to define minimum useful and safe scope, negotiable items, risks needing early checks, and reporting if progress falls short.

<details>
<summary>Hint</summary>

First confirm target users and minimum enrollment behavior, legal duties, access permissions, and real payment rules. Separate mandatory capabilities from recommendations, dashboards, and extras. Probe payment/permission dependencies early. If core capabilities are unsafe or fail DoD, disclose readiness, present scope/rollout/coordination/contingency options to decision-makers; never report fake success.

</details>

### Exercise D — Sprint Goal and Scope Changes

A Scrum Team sets the Sprint Goal: "Users can track account verification status clearly." Mid-Sprint, a stakeholder asks for an admin report, while Developers find a bug displaying "Verified" incorrectly.

**Task:** How should the team decide to preserve both adaptability and accountability?

<details>
<summary>Hint</summary>

Developers focus on fixing the bug directly hurting the Sprint Goal and Increment quality, discussing impact with the Product Owner. The Product Owner weighs the admin report's value and priority for the Product Backlog later. If the report is an urgent obligation, assess constraints and negotiate scope/priorities with authorized roles. Sprint Backlog adapts; Sprint Goal and DoD must not be lowered just to close extra tickets.

</details>

### Exercise E — Forecasting from Unrepresentative History

A maintenance team typically closes roughly five small bugs per week. Next, they must migrate data for a large unfamiliar system. A manager demands using five bugs/week to forecast migration days.

**Task:** Why is that forecast unfounded? What steps produce a more realistic forecast?

<details>
<summary>Hint</summary>

Small bugs and large migrations differ in work units, risk types, and dependencies; bug throughput never predicts migration speed. Clarify data integrity, downtime, rollback, permissions, and dependencies; run trial migration on representative datasets in a proper environment; split into safe verifiable slices; measure real duration and errors, then update scenarios. Without data yet, surface uncertainty rather than inventing false precision.

</details>

### Exercise F — SLE and Work Item Age

A team has an illustrative SLE: "85% of tracked items finish within 8 days of starting." One item has been open 7 days waiting on another team's approval.

**Task:** How should the SLE be interpreted? What should the team do right now, and can you conclude the item will definitely miss 8 days?

<details>
<summary>Hint</summary>

SLE is a probabilistic expectation from the measured system, not a per-item deadline guarantee. Since the item nears day 8, check its age, wait cause, coordinate with approvers, and review options to finish or update forecasts. There is no basis to claim it will definitely miss—nor to ignore it because "day 8 isn't here yet."

</details>

### Exercise G — A Forecast Changed After Feedback

A team forecast completing an enrollment flow in six weeks. After trials, they discover many users need clear pending-status visibility, while course recommendations drew little interest.

**Task:** Should the team keep the backlog unchanged because estimates were done, or adapt? What must be reported to keep stakeholder trust?

<details>
<summary>Hint</summary>

Revisit order based on goals and evidence, prioritizing pending-status clarity if it is the main obstacle and considering deferring recommendations. Report new lessons, completed Increments, scope/forecast impact, remaining assumptions, decision-makers, and next checkpoint. Evidence-based changes build more trust than defending an outdated forecast.

</details>

## 17. Checklist for Evaluating an Adaptive Plan

Use these questions during planning, reviews, or release prep:

1. What outcome must users reach and how do we know the goal remains valuable?
2. Are **mandatory dates**, **forecast dates**, and **review checkpoints** clearly separated?
3. Which backlog parts are **mandatory** versus negotiable?
4. Are near-term selected items clear enough on behavior, size, dependencies, and DoD?
5. Are distant items over-specified beyond available information?
6. Are forecasts built on actual completion data or merely managerial wishes?
7. Are item units, Done definitions, and cycle time/throughput points consistent?
8. Is velocity/story point data used to compare productivity across teams or individuals?
9. Is uncertainty in external dependencies, tech, data, and capacity disclosed?
10. Do major risks have **early validation steps** and clear owners?
11. Is WIP limited and attention paid to aging or long-blocked items?
12. Does a completed slice genuinely yield verifiable product behavior?
13. Does the team preserve quality and security when adjusting scope for key dates?
14. If outcomes fail to improve, can the Product Backlog or product hypotheses change?
15. Does every forecast state assumptions, data, scope, risks, and update timing?
16. Do decision-makers see options and impacts rather than only percentage-complete bars?
17. When constraints become infeasible, does the organization have contingencies or timely decision paths?
18. After comparing forecasts to reality, does the team pick one concrete planning improvement?

If you cannot answer all of them yet, do not invent dozens of forms. Pick **the single assumption dominating your forecast** and design the earliest useful check. Gradually, consistent data and inspection habits make forecasts far more valuable.

## 18. Key Takeaways

- **Agile never means no planning.** Teams need clear direction, yet plans must update when reality brings new information.
- **Forecasts differ from commitments.** Forecasts aid decisions from current data and assumptions; commitments state what lies within each party's responsibility and control.
- **Rolling-wave planning balances detail and uncertainty:** clear near term for execution, directional far out, elaborated closer to execution with evidence.
- **Product Goal, Sprint Goal, and DoD in Scrum serve distinct purposes.** Sprint Goal anchors focus during plan adaptation; DoD protects quality; Product Backlog continuously clarifies and reorders.
- **Kanban gives empirical data for forecasts.** Throughput, cycle time, WIP, work item age, and SLE work when definitions and scope stay comparable; never rely solely on one average or point estimate.
- **Fixed dates do not lock every detail.** Negotiate scope, order, and implementation without hiding risks or dropping mandatory safety bars.
- **Small Increments, reliable tests, and early feedback improve forecasts.** An updated, evidence-backed forecast is far more trustworthy than a frozen promise contradicting reality.

When someone asks "**When will it be done?**", the helpful answer is more than a calendar date. Answer: **"Which capability is done, to what standard, based on what data and assumptions, under which scenarios, and when will we revisit the forecast?"** That is how predictability is maintained without locking every detail upfront.

## Guiding References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/): valuing responding to change and working software.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html): welcoming changing requirements, frequent software delivery, and continuous collaboration.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html): Product Goal, Sprint Goal, Definition of Done, Product Backlog refinement, Sprint Planning, and Sprint Review.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/): WIP, work item age, cycle time, throughput, and Service Level Expectation.
- [Agile Alliance — Glossary](https://agilealliance.org/agile101/agile-glossary/): Agile terminology, planning, user stories, and related practices.

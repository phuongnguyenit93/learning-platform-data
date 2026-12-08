# Rolling-Wave Planning by Level of Understanding

## Learning Objectives

After this lesson, you can:

1. Explain **rolling-wave planning** and why the level of detail should increase as work gets closer to execution.
2. Distinguish long-term goals, release direction, Product Backlog, Sprint plans, and daily plans; identify the decisions needed at each horizon.
3. Turn assumptions and uncertainty into conditional plans, clarify how **forecasts** differ from **commitments**, and know when to replan.
4. Use customer feedback, increments, workflow data, and actual delivery capability to adjust priorities and scope.
5. Practice building a rolling-wave plan for a software project, combining Scrum, Kanban, and appropriate XP practices with risk management and quality standards.

## 1. What Is Rolling-Wave Planning?

In software development, a team often knows relatively clearly **the goal it wants to achieve**, yet does not know all exact features, designs, dependencies, and costs to reach that goal. Users may change priorities after experiencing the product; engineers may uncover new constraints during integration or testing.

**Rolling-wave planning** is an approach to planning across multiple time horizons: **imminent work is clarified to sufficient detail**, while work further out stays at the level of direction, hypotheses, goals, or item groups; as distant work draws nearer, the team updates it with new information and elaborates more detailed plans.

This is not "winging it." The team still needs goals, priorities, budget limits, obligations, major milestones, and ways to measure progress. The difference is **not treating every future prediction as equally certain**.

An easy-to-picture model:

| Horizon | Typical Level of Understanding | Appropriate Plan Detail |
| --- | --- | --- |
| **Long-term** — product direction over the next few quarters | Understand major problems, opportunities, and constraints; solutions may still change | Product Goal, outcomes, initiative groups, mandatory milestones, major risks and assumptions |
| **Medium-term** — the next one or few delivery waves | Know priority needs and key dependencies; some options need validation | Backlog order, minimum scope, dependency plan, conditional forecasts |
| **Near-term** — Sprint or items about to enter the workflow | Have user examples, acceptance criteria, technical options, clearer capacity and blockers | Value slices, Sprint Goal or flow goal, execution plan, testing and quality |
| **Immediate** — today / in progress | Have latest build, test, feedback, and work status results | Coordinate to finish in-progress work, unblock items, adjust implementation |

The timeframes here are illustrative. Actual horizons depend on product lifecycle, feedback speed, risk level, and external obligations. A system requiring certification may need regulatory requirements clarified early even though concrete implementation lies ahead.

### End-to-End Example

An online learning platform team has the **Product Goal**: "Learners can start and continue courses conveniently and reliably on their everyday devices." Initially, they think they need full course downloads for offline viewing. After observing users, they discover the bigger problem is difficulty finding the lesson currently in progress.

If they had fully specified and committed to the entire offline feature upfront, pivoting would have been expensive. With rolling-wave planning, the team keeps the long-term learning goal while **adjusting near-term slices**: first test a "Continue learning" button, verify cross-device progress, and measure return rates; offline downloading remains under exploration until demand evidence is gathered.

## 2. Why Should Plans Reflect the Level of Understanding?

Plans made at different points in time carry different reliability. New data can emerge from user interviews, behavioral analytics, technical spikes, integration testing, or real production operations.

### 2.1. Four Types of Information to Separate

| Type | Meaning | Example |
| --- | --- | --- |
| **Observed facts** | What has already happened, with clear source and scope | "Over the past six weeks, team weekly throughput was 3, 4, 4, 5, 3, 5 items under the same counting rule." |
| **Assumptions** | Unverified conditions currently used for planning | "The partner's progress API will support duplicate update detection." |
| **Forecasts** | Estimates of future outcomes based on data and conditions | "If items are similar and no new dependencies appear, 12 items may take roughly 3–4 weeks at recent pace." |
| **Commitments** | Decisions or obligations confirmed by accountable authorities | "The team will test access permissions before proposing a release." |

A forecast is not an absolute promise. A trustworthy plan explicitly states **conditions that could change the forecast** and who holds authority to adjust scope or delivery milestones.

### 2.2. Things That Can Change

- **Understanding of needs:** Users need a different result than initially assumed.
- **Technical knowledge:** API capabilities, sync complexity, or data constraints only surface after testing.
- **Execution capacity:** Team members handle incidents, take leave, or face cross-team dependencies.
- **Market and organizational conditions:** Contract milestones, regulatory demands, or new business opportunities.
- **Quality and operations:** Regression bugs, performance, security, or load conditions alter risk levels.

**Detailed early planning does not make these uncertainties disappear.** It can only cause the team to mistake the unknown for the finalized.

### 2.3. When Is Earlier Preparation Needed?

Not every decision should wait. Decisions that are hard to reverse or tied to external schedules must be investigated early:

- Signing contracts, preparing certification dossiers, or obtaining licenses.
- Large data migrations and architectural changes that are difficult to roll back.
- Securing partner test environments or procuring hardware with long lead times.
- Obligations regarding security, personal data, safety, and recoverability.

Rolling-wave planning means **putting the right level of detail at the right time**, not delaying critical information just because execution is far out.

## 3. Planning Layers in an Agile Product

Planning layers complement one another without needing to form a heavy paperwork system.

### 3.1. Strategic Layer: Product Goal and Boundaries

First, align on **problem**, **users**, **desired outcome**, and **boundaries**:

> **Product Goal:** In the next development direction, learners can reliably resume their active lesson from their everyday devices.

Observable results may include the rate at which learners reopen the right lesson, time to locate the lesson, and progress-loss errors. Boundaries may include personal data protection, contractual obligations, and operational budget.

Not all screens and endpoints need to be defined at this layer. However, the goal must be clear enough to use when comparing competing resource opportunities.

### 3.2. Release Direction Layer: Outcomes and Options

A **release plan/roadmap** can describe capabilities expected across waves, dependency order, and external milestones. A roadmap should show **intent and confidence levels**, rather than drawing a fixed schedule for every unexamined feature.

Example:

| Planned Wave | Target Outcome | Scope Under Consideration | Uncertainties |
| --- | --- | --- | --- |
| Nearest wave | Reduce effort to relocate studied lessons | "Continue learning" button and latest-lesson data | Mobile behavior, access permissions to legacy courses |
| Next wave | Consistent progress when switching devices | Syncing, duplicate-submit handling, and network errors | Conflict rules, current API capabilities |
| Further wave | Support studying under weak connectivity | One permitted offline content type | Demand, licensing, security, storage cost |

"Further wave" can be replaced if data shows another opportunity yields higher value. Conversely, certification or contractual release milestones must be recorded as **constraints**, not quietly altered.

### 3.3. Product Backlog Layer: Choosing What Is Worth Doing Next

In Scrum, the **Product Backlog** is an ordered, continuously evolving list of what is needed to improve the product; the **Product Owner** is accountable for managing the Product Backlog and maximizing value. Items near execution are typically clarified more thoroughly.

Example:

| Current Order | Product Backlog Item | Evidence Type | Readiness |
| --- | --- | --- | --- |
| 1 | Fix bug causing progress overwrite on retried requests | Reproducible bug directly hurting value | Sufficient examples, acceptance criteria, and test plan to start |
| 2 | "Continue learning" button on home page | User feedback available; scope can be sliced | Need to finalize a few UI examples and access permissions |
| 3 | Sync when two devices update concurrently | Identified risk, rules not yet aligned | Needs business discussion and technical experiment |
| 4 | Offline video download | Demand hypothesis; cost unclear | Keep only at idea and discovery-plan level |

This is an **illustrative ordering**, not a universal prioritization rule. If a severe production defect or new mandatory deadline appears, the Product Backlog and related plans must be revisited.

### 3.4. Sprint Layer: Short-Term Goal and Execution Plan

In Scrum, **Sprint Planning** creates the Sprint Goal and an initial plan toward it. The **Sprint Backlog** comprises the Sprint Goal, the selected Product Backlog Items, and an actionable plan for delivering the Increment; **Developers** adapt the plan as new knowledge emerges.

Example Sprint Goal:

> "Learners with valid progress can reopen the right latest lesson on another device."

The team can select slices, acceptance criteria, testing activities, dependencies to resolve, and collaboration methods to achieve the goal. It is unnecessary to finish the entire backlog or cram in extra features when risks exceed capacity.

**The Sprint Goal is the anchor for adaptation within a Sprint.** Details can be clarified and negotiated with the Product Owner as new things are learned, provided the goal is not endangered. An unrelated new request should usually be evaluated in the Product Backlog rather than automatically inserted mid-Sprint.

### 3.5. Daily Layer: Adjusting Execution from Real Status

The team regularly inspects:

- Which work is waiting on review, testing, or decisions?
- Are there new defects that alter execution order?
- Which dependencies must be followed up immediately so they do not block the goal?
- Can we help finish in-progress work before starting something new?

In Scrum, the **Daily Scrum** helps Developers inspect progress toward the Sprint Goal and adapt the Sprint Backlog as needed. With Kanban, observing workflow and WIP limits exposes bottlenecks, allowing coordination at a suitable cadence without necessarily having Sprints.

## 4. Progressive Detail: What to Clarify First?

One way to plan effectively is to categorize items by **proximity** and **risk**.

| Item Category | Clarification Needed | Not Yet Needed to Lock Down |
| --- | --- | --- |
| Long-term ideas | Users, problem, value hypothesis, major obligations, how to learn more | Every interaction step and screen layout |
| Items under prioritization | Value, urgency, relative size, major dependencies, confidence | Minor technical details not affecting decisions |
| Items about to start | User story or equivalent description, business examples, acceptance criteria, key risks, validator | Details of unrelated unstarted work |
| Items in progress | Relevant rules and exceptions, design, tests, integration, impediments, safety fallbacks | Enhancements outside the selected Sprint Goal/scope |
| Items preparing for release | Quality, test evidence, monitoring/rollback, required records and approvals | Ideas planned for subsequent releases |

**Product Backlog refinement** is an ongoing activity to clarify and break down items as needed. Scrum does not prescribe refinement as a mandatory event with a fixed duration. Teams can use conversations among Product Owner, Developers, Testers, and stakeholders, create concrete examples, or run technical spikes to address unknowns.

### Example of Evolving Clarification

Initial idea: "Allow learners to continue previous lessons."

After one round of discussion: "Learners need to see the most recent lesson they still have access to."

Before Sprint: "When account A has progress in lesson 2 and lesson 4, the system selects the newest valid lesson per agreed rules; account B cannot see A's data."

During execution: "If the API does not confirm a successful save, the UI must show an unsaved state and apply the agreed retry behavior."

Before release: "The scenario above passed tests, has no known authorization bugs, meets the Definition of Done, and satisfies applicable operational requirements."

Each round adds **information needed for the next decision**. If a security rule is vital, clarify it right before implementing the risky part; do not wait until just before release day.

## 5. A Rolling-Wave Planning Loop

Adaptive planning can operate in a loop:

~~~mermaid
flowchart TD
    A["Define Product Goal, outcomes, and boundaries"] --> B["Review evidence, priorities, dependencies, and capacity"]
    B --> C["Choose horizon for decision and nearest slice"]
    C --> D["Clarify just enough, define criteria and risks"]
    D --> E["Execute, integrate, and test"]
    E --> F["Inspect Increment, feedback, and workflow data"]
    F --> G{"Have plan assumptions or conditions changed?"}
    G -- "Yes" --> H["Adjust order, scope, forecast, and approach"]
    G -- "No" --> I["Keep direction, update status and progress"]
    H --> B
    I --> B
~~~

To keep the loop from becoming ceremonial meetings, each plan review should yield **concrete decisions**: keep the goal, reorder items, adjust scope, remove dependencies, increase testing, delay release, or expand experiments.

### Seven Practical Steps

1. **Set the goal:** Align on the product outcome and non-negotiable boundaries.
2. **Gather evidence:** User feedback, current Increment, defect trends, capacity, dependencies, and obligations.
3. **Prioritize by value and risk:** Pick the nearest items that enable learning or deliver value; address mandatory items before they block the entire plan.
4. **Split and clarify just enough:** Choose verifiable user stories/slices; clarify acceptance criteria and the Definition of Done.
5. **Create conditional forecasts:** State scope, data used, expected capacity, and what could change.
6. **Execute and gather feedback:** Integrate, test, demonstrate real results; measure value and quality.
7. **Re-decide:** Update the Product Backlog, Sprint Backlog, or forecast per appropriate authority and timing; record reasons for changes.

A good loop balances **regular inspection cadence** with avoiding constant impulsive reprioritization. Urgent demands like data loss or security vulnerabilities need proper handling mechanisms, even if that requires changing the current plan.

## 6. Planning by Value Instead of Only by Feature Lists

A roadmap full of feature names and target dates can lead people to assume that completing the checklist means achieving the goal. Agile emphasizes **early feedback and incremental products**, because finishing a feature does not prove users improved.

### From Output to Outcome

| Level | Example | How to Check |
| --- | --- | --- |
| **Output** — what is delivered | "Continue learning" button appears on home page | Working functionality meeting acceptance criteria |
| **Outcome** — user result | Learners relocate lessons faster | Measure actions, success rate, feedback, and appropriate data |
| **Impact** — long-term effect | More learners complete courses | Track over a sufficiently long window, accounting for confounding factors |

Instead of immediately committing to "add offline, gamification, and reporting" in one quarter, the team can set the goal "reduce friction in continuing study" and use small experiments to discover how to produce that result.

### Planning Learning Activities Too

Not all near-term work is feature coding. It may require:

- Interviewing learners to identify drop-off causes.
- Prototyping mobile flows and testing button discoverability.
- Running a technical spike to check sync and API conflict resolution.
- Load testing to know latency and limits before peak usage milestones.
- Automating tests or improving pipelines to shorten technical feedback loops.

Learning activities need **a clear question, a reasonable timebox, and a post-result decision**; otherwise, they easily turn into open-ended research.

### Example of a Testable Hypothesis

> "If we place the 'Continue learning' button in a prominent area on the home page, mobile learners will relocate their lessons faster; the team will track right-lesson find rates and interaction times in a trial while checking authorization bugs and performance."

Experiment results may lead the team to expand, adjust, or drop the solution. **That is information that makes the plan better**, not "breaking the plan" in a negative sense.

## 7. Forecasting with Real Data Instead of Artificial Certainty on Dates

Rolling-wave planning still needs to answer **"How soon can we deliver?"** The answer should rely on recent capability and conditions that could affect the forecast, along with an appropriate uncertainty range.

### 7.1. Signals from the Workflow

| Signal | Meaning | Notes |
| --- | --- | --- |
| **Throughput** | Number of items completed in a time period | Requires relatively consistent counting rules and item types. |
| **Cycle time** | Time from starting work to completion per team milestones | Look at distribution and outliers, not only averages. |
| **Lead time** | Time from when a request is logged per convention until delivery | State start/end points explicitly; often includes pre-work wait time. |
| **Work in Progress (WIP)** | Number of items started but not yet finished | Excessive WIP can increase context switching and wait times. |
| **Work item age** | Age of an item still in progress | Helps detect stuck work before it completes. |
| **Velocity** | Story points completed in a Sprint per the team's own estimation | Useful for some internal forecasts; do not use to compare team productivity. |

These signals support **delivery capability** forecasting; they do not directly measure product value. Defects, quality, and user outcomes must be tracked in parallel.

### 7.2. Simple Throughput Example

Suppose a team has six consecutive weeks of data (illustrative, not a real project):

| Week | Completed Items |
| --- | ---: |
| 1 | 3 |
| 2 | 4 |
| 3 | 4 |
| 4 | 5 |
| 5 | 3 |
| 6 | 5 |
| **Total** | **24** |

Average throughput equals **24 / 6 = 4 items/week**, while actual weeks ranged **3–5**. If 12 items of similar size and type remain, rough estimates at these paces are:

- At **4 items/week**: about **3 weeks**.
- At **3 items/week**: about **4 weeks**.
- At **5 items/week**: about **2.4 weeks**, in practice accounting for completion schedules by day or week.

This range is only an **illustrative scenario**, not a statistical confidence interval or a completion promise. Forecasts will miss if the backlog shifts sharply, remaining items are larger, team capacity changes, defects arise, or items become blocked.

With sufficient suitable historical data, teams can examine **cycle time percentiles** or try simulating from throughput distributions to discuss probabilities of finishing before a milestone. Such methods are only useful when assumptions, data suitability, and model limits are openly shared.

### 7.3. Forecast Differs from Commitment

| Statement | Type | How to Improve |
| --- | --- | --- |
| "Definitely delivering all 12 stories on Friday in three weeks." | Unfounded hard commitment when uncertainty remains | Clarify conditions and the truly critical minimum scope. |
| "If recent throughput holds steady and items are similar, the team estimates roughly three weeks." | Conditional forecast | State dependencies, risks, and when it will be updated. |
| "The team commits to testing the authorization flow and not releasing until safety criteria pass." | Action/quality commitment | Tie to Definition of Done and release decision authority. |
| "June 30 is a mandatory regulatory deadline." | External constraint | Plan scope, contingencies, and approval gates to meet that milestone. |

Managers may need delivery milestones to coordinate partners; the team is responsible for providing **transparent forecasts** and trade-off options, not arbitrarily shifting forecast dates or inventing numbers more precise than the data allows.

## 8. Balancing Dates, Scope, and Quality in a Realistic Plan

When time, budget, and scope are all constrained, teams must show how risk is handled.

### 8.1. Fixed Milestone, Adjustable Scope

Suppose a partner needs to pilot the learning platform at month-end. The team can agree on a **minimum scope**:

1. Learners sign in and reopen the right saved lesson.
2. Progress data and access permissions are protected.
3. Error detection and recovery mechanisms exist at release.

Features like smart course recommendations or animations can move to a later wave if they do not directly serve the goal. Core quality remains a **condition**, not something to cut just to hold a date.

### 8.2. Mandatory Scope or Fixed Obligations

When requirements are mandatory due to contracts, safety, or regulations, the team must analyze early, identify dependencies, prepare evidence, and discuss time, resources, or transition options. Scrum/Kanban can still clarify workflow and gather internal feedback, but they do not replace mandatory verification gates.

### 8.3. Quality Is the Boundary of Adaptation

If running software does not meet the **Definition of Done** or safety requirements, it cannot be considered a completed Increment in Scrum. In practice, a team can demo a prototype to learn, but must state clearly that a **prototype** differs from **releasable software**.

XP practices like automated testing, continuous integration, refactoring, and pair programming shorten technical feedback loops and keep the cost of change under control.

### Illustrating the Decision "Triangle"

| Hard Constraint | Adjustable Element | How to Phrase to Stakeholders |
| --- | --- | --- |
| Fixed event date and mandatory safety standards | Optional feature scope | "We will prioritize core flows first; non-essential features move to the next wave." |
| Compliance scope must be complete | Go-live date or resources, within approved limits | "We need to verify dependencies and reassess milestones; verification steps will not be skipped." |
| Budget cannot increase | Scope or timeline, after assessing contracts and opportunity cost | "Select the highest value within allocated resources; state clearly what cannot be delivered yet." |

Do not automatically assume adding headcount reduces duration proportionally. Onboarding time, dependencies, and coordination overhead must also be factored in.

## 9. Managing Risks and Dependencies in Every Planning Horizon

A plan listing only feature names and start/end dates easily misses key obstacles. Make **success conditions** and **adjustment triggers** explicit.

### Minimal Risk/Assumption Log Example

| Issue | Type | Impact If Wrong | Immediate Action | Check Point |
| --- | --- | --- | --- | --- |
| Partner API has duplicate request detection | Technical assumption | Progress could be recorded inconsistently | Contract test and discuss with API team | Before selecting sync stories |
| Learners actually need offline viewing | Value hypothesis | Heavy investment with low usage | Interview and trial one content type | Before expanding offline scope |
| System handles peak-hour load | Operational risk | Affects user experience and partner obligations | Load test with appropriate scenarios | Before high-traffic wave |
| Approval dossier ready prior to release | Mandatory constraint | Cannot release on milestone | Clarify dossier, ownership, and review schedule | At agreed control gates |

A useful log needs **an owner, what must be verified, and a decision timing**. Distant high-impact risks require early investigation; small easily reversible issues can wait until closer to implementation.

### Do Not Wait Until the Final Sprint to Discover Dependencies

If an integration feature needs a partner API, test environment, and security approval, the team can plan to test integrating a slice early. The API delivery milestone can appear in release direction even if exact schemas are not yet finalized.

**Rolling-wave planning does not eliminate dependency planning.** It only avoids over-specifying parts that do not yet require decisions.

## 10. When Should You Replan?

An Agile team does not need to scramble the plan on every new idea. Distinguish **new information with real impact** from **priority noise**.

### Signals Worth Re-examining

- A value hypothesis is disproven by real feedback.
- A severe bug or security risk changes releasability.
- A key dependency is delayed or a hard-to-reverse technical change occurs.
- Throughput/cycle time deviates significantly from forecasts over multiple cycles.
- Organizational goals, contracts, or mandatory deadlines genuinely change.
- The team discovers an item is much larger than initially understood.
- Inspecting the Increment reveals the solution or scope needs adjustment.

### Change Handling Process

1. **State the new fact** with source, timing, and impact.
2. **Identify which goals are affected** and which conditions must still hold.
3. **Propose options:** reorder, split, reduce scope, add support, shift milestone, or handle as urgent.
4. **Clarify decision authority** for Product Backlog, release, budget, and risk.
5. **Update forecasts and inform stakeholders**; never silently change commitments.
6. **Set the next checkpoint** to verify whether the adjustment works.

If the work belongs to an active Sprint, protect the Sprint Goal and follow Scrum's transparency mechanisms. For Kanban, teams can use pull policies and explicit urgency classes to adjust workflow without waiting for Sprint boundaries.

### Example: New Feedback Mid-Sprint

The Sprint Goal is "Learners can reopen the latest saved lesson." Mid-Sprint, the business team wants to add an achievement badge chart. That input is worth capturing in the Product Backlog, but not enough reason to disrupt work toward the Sprint Goal.

Conversely, if it is discovered that account B can view account A's progress, the team must address the authorization bug per actual risk and immediately discuss plan impact. **Do not keep a plan intact by ignoring safety conditions.**

## 11. Combining Scrum, Kanban, and XP for Rolling-Wave Planning

Agile is a system of adaptive values and principles; Scrum, Kanban, and XP support different parts of planning work.

| Approach | Role in Rolling-Wave Planning | Things to Watch |
| --- | --- | --- |
| **Scrum** | Product Goal sets long-term direction; Product Backlog clarified in order; Sprint Planning sets near-term goal and plan; Sprint Review and Retrospective drive adaptation | Sprint Goal maintains focus; a Sprint is not a fixed delivery commitment for every item predicted upfront. |
| **Kanban** | Makes workflow state visible; pull policies, WIP, wait time, and throughput provide data to adjust commitments/forecasts | Avoid using throughput across wildly different work as a firm measure; clarify counting rules. |
| **XP** | Automated tests, CI, refactoring, and pair programming speed up technical feedback, lowering the cost of changing plans | Do not treat coding speed as sufficient without user value feedback. |

### A Practical Combination

A team uses Scrum to focus on a Sprint Goal for the continue-learning flow; tracks a Kanban board and WIP to spot tickets stuck in review; and uses CI and automated tests to build reliable increments. After Sprint Review, the Product Owner reorders the backlog based on feedback. At a broader horizon, the team updates release forecasts as more execution data arrives.

If an operations team receives continuous requests, it can use **Kanban as its primary approach** to forecast work using capacity and item age. There is no need to force everything into artificial Sprints just to call it Agile.

### Plans May Change, Quality Standards Stay Consistent

When adjusting scope, the team must review impacts on:

- User story acceptance criteria and the Definition of Done.
- Regression tests, data integrity, and security.
- Deployment plan, monitoring, support, and rollback where applicable.
- Mandatory contracts, approvals, or documentation.

Safe adaptability depends on technical capability and transparency, not merely rescheduling Sprint Planning.

## 12. Full Scenario: From a Quarterly Direction to the Next Two Sprints

### 12.1. Hypothetical Context

An online learning platform team has a quarterly goal: "Reduce friction when learners return and complete lessons on everyday devices." There are staffing limits and a partner review milestone at period end. During early-quarter planning, proposals include:

- "Continue learning" feature from the home page.
- Lesson position sync across two devices.
- Offline video download.
- Progress reports for enterprise admins.
- Improving lesson page latency during peak hours.

Proposals do not share the same level of understanding. The team knows many learners struggle to find lessons again, but does not know the true demand for offline; the system shows slowness, yet bottlenecks are unidentified.

### 12.2. Long-Term Plan: Defining Outcomes and Risks

| Element | Initial Decision |
| --- | --- |
| Product Goal | Learners can return to studied lessons simply and reliably |
| Outcomes to monitor | Right-lesson reopen rate; time to locate lesson; module completion signals |
| Guardrails | Do not increase progress-loss errors, mis-authorization, or latency beyond acceptable bounds |
| External milestone | Partner review at period end; limits on content to demonstrate and data permissions |
| Assumptions to test | Whether offline demand justifies investment; whether progress API supports safe syncing |
| Undecided | Final full UI, offline storage technology, and fixed feature count |

**Goals and boundaries are clear**, while distant solutions remain open for learning.

### 12.3. Near-Term Plan: Selecting the First Slice

After talking with learners, the team chooses to test a slice:

> **User story:** As a logged-in learner, I want to see my most recently saved lesson on the home page so I can reopen it without searching.

Initial acceptance criteria:

1. If valid progress exists, the system shows the right most recent lesson per confirmed rules.
2. Learners can view only progress and content they have permission to access.
3. When no valid progress exists, the UI does not show a fake lesson.
4. If the progress-reading service fails, the UI displays an appropriate notice rather than claiming data does not exist.

The team frames the Sprint Goal around **reopening the right lesson**, while logging two technical questions on sync conflicts for early investigation before pulling detailed sync stories.

### 12.4. Feedback After the First Sprint

In the Sprint Review, trial users spot the button easily, but some mobile users want to resume at the exact paused video timestamp. Meanwhile, integration testing reveals retried progress-update requests can create out-of-order states.

The team gains two types of new information:

- **Product feedback:** There is a need to investigate video position further, though second-by-second sync may not be required.
- **Technical risk:** Consistency must be resolved before expanding synchronization.

Rolling-wave planning allows the Product Owner to adjust priorities: fix data safety and test a confirmed position-resume slice; offline video remains in exploration.

### 12.5. Plan for the Next Sprint

| Near-Term Priority | Planned Work | Conditions to Pull/Deliver | Verification Method |
| --- | --- | --- | --- |
| 1 | Fix handling of retried progress-update requests | Agree on versioning and data rules | Integration tests for retries and concurrency |
| 2 | Resume saved position on an online video stream | Finalize invalid-data behavior and permissions | User flow tests and short interviews |
| 3 | Prototype learning when connectivity drops | Limited to learning; no release promise | Observe demand and projected cost/risk |

This is a **priority expectation**; the exact Sprint Goal and plan will be created during Sprint Planning based on actual capacity and state. Not all three items necessarily fit in the same Sprint.

### 12.6. Communicating with Partners

An appropriate update:

> "The review-wave goal remains letting learners resume active lessons conveniently and safely. Currently, reopening the right lesson works in the trial build, while progress sync has a data-consistency risk that must be addressed before expanding. The team is prioritizing fixing that risk and validating video-position resume demand. Offline download is in research and not in committed release scope. We will update the forecast after the next integration tests."

The message states **observed results**, **uncertainties**, **priority decisions**, and **next checkpoint**, helping partners see reality instead of treating an old roadmap as an unchangeable promise.

## 13. Counterexamples: When Rolling-Wave Planning Is Misunderstood

### Case A — "No Long-Term Plan Needed"

The team only picks the hottest ticket of the day without a Product Goal or prioritization criteria. The result may be many short-term tasks finished while the product lacks direction.

**How to improve:** Maintain a product goal, boundaries, and major milestones; allow execution details to change as new data arrives.

### Case B — "Changing Plans Constantly Is Agile"

Every new opinion from a manager immediately swaps out in-progress work. The team increases WIP, switches context often, and rarely finishes a slice.

**How to improve:** Establish backlog decision authority, urgency criteria, WIP limits, and review cadences. In Scrum, use the Sprint Goal as an anchor; in Kanban, use transparent pull and expedite policies.

### Case C — "Everything Distant Is Vague, Even Mandatory Obligations"

The project requires security testing and regulatory approval before launch, yet documentation is only prepared in the final week.

**How to improve:** Identify approval gates, data, dependencies, and certification lead times early; update detailed development plans wave by wave.

### Case D — "More Detailed Estimates Mean Higher Accuracy"

The team breaks all distant work into hundreds of tasks with fixed dates without validating demand or integration risks. Whenever change arrives, the whole plan must be reworked.

**How to improve:** Separate proximity from certainty. At distant horizons, use outcomes, hypotheses, and forecast ranges; at near horizons, clarify concrete slices and criteria.

### Case E — "Reducing Scope Means Reducing Quality"

To keep a delivery date, the team skips permission testing or marks items "Done" before meeting the Definition of Done.

**How to improve:** Cut optional features or negotiate milestones while preserving mandatory safety and quality requirements. A demo not yet fit for use must be called a prototype.

## 14. A Ready-to-Use Rolling-Wave Plan Template

There is no need for a massive document suite. A concise record can look like:

~~~text
PRODUCT GOAL:
  Learners reopen active lessons conveniently with reliable progress data.

OUTCOMES TO MEASURE:
  Right-lesson reopen rate; time to relocate lesson; progress-loss errors.

BOUNDARIES:
  Data access permissions; Definition of Done; partner review milestone.

FAR HORIZON (intent, hypotheses):
  Progress sync, studying under weak connectivity.
  Not locking full solutions or per-feature delivery dates.

NEAR HORIZON (priorities, readiness):
  1. Fix duplicate progress-write bug.
  2. Reopen right lesson on another device.
  3. Prototype button placement on mobile.

CURRENT PLAN:
  Sprint Goal or flow goal; slices; acceptance criteria;
  dependencies, owners, tests, and safe release approach.

ASSUMPTIONS / RISKS:
  Partner API supports duplicate update detection -> needs contract test.
  Offline demand unclear -> needs observation of low-connectivity learners.

FORECAST:
  Time range and conditions based on recent execution data;
  do not turn forecast into an absolute commitment without sufficient basis.

NEXT CHECKPOINT:
  After increment review and sync test results.

DECISION AUTHORITY:
  Product Owner decides Product Backlog order;
  Developers build and adapt the execution plan in Scrum;
  accountable roles handle releases, contracts, and mandatory risks.
~~~

This template is useful only if updated with evidence and leading to real decisions; do not fill fields for compliance while ignoring problems users are facing.

## 15. Practice Exercises

### Exercise 1 — Choosing Detail Level per Horizon

A team has a Product Goal: "Learners complete courses conveniently across multiple devices." Ideas include: continue learning, progress sync, offline download, lesson recommendations, and achievement badges.

**Task:** Divide the information into three horizons: long-term direction, backlog prepared for the next few weeks, and items starting immediately. For each horizon, list what **must be known**, what **can stay unknown**, and what **evidence to gather next**.

**Hint:** Do not specify detailed APIs for all five features before knowing which bring value. For imminent items, you need business examples, authorization risks, and acceptance criteria.

### Exercise 2 — Forecasting with Throughput

A team completed weekly item counts of: 4, 3, 5, 4, 2, 6. There are 16 relatively similar items remaining.

**Task:** Calculate average throughput; give a rough conditional forecast; list at least four factors that could change the forecast. Explain why you should not state a guaranteed date based solely on the average.

**Suggested answer:** Total 24 items in six weeks, averaging **4 items/week**; 16 similar items may correspond to roughly **4 weeks** at that average pace. Factors include scope changes, production bugs, item size, leave, dependencies, and historical data quality. This is an illustrative calculation, not a completion probability.

### Exercise 3 — A New Request Mid-Sprint

The team's Sprint Goal is "Learners reopen the right latest lesson." After three days, a business representative asks to add a support chatbot, while a Tester discovers a bug exposing another account's data.

**Task:** Describe how to handle each piece of information: who decides, what must be transparent, which plan needs updating, and what must be verified before delivering an Increment.

**Hint:** The chatbot can be evaluated by the Product Owner in the Product Backlog; the access-permission bug must be handled per actual risk and quality standards. Do not pull both into the Sprint and ignore the Sprint Goal.

### Exercise 4 — Building a Plan for a Fixed Milestone

An organization must run an online exam in six weeks. The software must protect exam submissions and handle expected candidate volume; the team also wants a polished reporting UI.

**Task:** Design a six-week rolling-wave plan: which dependency milestones and tests must start immediately, what minimum scope is needed before exam day, what can be deferred, and what triggers force a forecast review.

**Hint:** Propose load testing, submission flow trials, and data recovery early; do not wait until the final week. Decorative reports can wait if not mandatory obligations. Never cut safety testing just because the date is fixed.

### Exercise 5 — Choosing Scrum, Kanban, and XP Appropriately

A team builds new features toward quarterly goals while receiving many support requests and urgent bugs. Integrations frequently cause regression defects.

**Task:** Propose a combination of Scrum, Kanban, and XP practices. Explain how to maintain goals, limit WIP, accept urgent work, and improve testing. Choose two flow metrics, one quality metric, and one outcome to evaluate after several weeks.

**Hint:** Do not just add more meetings. Define prioritization policies, realistic capacity, CI/testing, and user feedback mechanisms. Check whether changes reduce wait times or defects while still creating value.

## 16. Adaptive Planning Verification Checklist

Before a planning session or forecast update, the team can ask:

- [ ] Are the **Product Goal and desired outcomes** clear, with accountable ownership?
- [ ] Are mandatory milestones, commitments, and conditional forecasts clearly distinguished?
- [ ] Is near-term work clarified enough for safe implementation, without over-specifying distant work?
- [ ] Do critical assumptions and hard-to-reverse risks have early validation plans?
- [ ] Does the Product Backlog reflect value, dependencies, risks, and the latest information?
- [ ] Has the team accounted for realistic capacity, operational work, leave, and impediments?
- [ ] Are throughput/cycle time or other evidence used with clear definitions and stated limits?
- [ ] Can slices be delivered incrementally, tested, and used to gather feedback?
- [ ] Are Definition of Done, security, data, and quality obligations upheld?
- [ ] Are there rules to revisit and change the plan when sufficiently strong signals appear?
- [ ] Is it clear who holds authority over scope, backlog order, release milestones, and risk handling?
- [ ] After the next inspection point, will the team know which hypothesis to **keep, revise, or drop**?

Do not use the checklist as a rigid approval gate for every ticket. It is most valuable when weighing a pretty forecast on paper against real-world conditions.

## 17. Key Takeaways

- **Rolling-wave planning** means clarifying near-term work as needed, keeping distant work at goal and hypothesis level, and adding detail from new evidence.
- **Having direction does not mean having fixed specifications:** the Product Goal and boundaries keep the team focused, while the Product Backlog and execution approach can adapt.
- **Forecasts differ from commitments:** disclose data, conditions, uncertainty, and review timing; never present averages as guaranteed promises.
- **Feedback and Increments generate new information:** Scrum helps inspect goals and adapt the backlog, Kanban makes workflow visible, and XP practices make software changes safer.
- **Invest early in hard-to-reverse risks:** dependencies, data safety, security, certification, and external milestones still need early planning.
- **Disciplined adaptation:** adjust only with evidence, clear decision authority, and follow-up actions; protect quality even when scope or order changes.

When planning an Agile project, ask: **"What do we need to decide right now, what do we already know for sure, what assumptions still need testing, and when must the plan be updated from reality?"**

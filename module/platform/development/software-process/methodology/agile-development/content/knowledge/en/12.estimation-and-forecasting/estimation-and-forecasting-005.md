# Estimating by Size or Range When Information Is Insufficient

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a **rough size estimate** or a **conditional range estimate** is usually better than a falsely precise single number when information is missing.
2. Distinguish **size**, **effort**, **elapsed time**, **forecast**, and **commitment**.
3. Apply T-shirt sizing, relative estimation with story points, comparison against reference items, and scenario-based estimation to support backlog decisions.
4. Clearly state assumptions, risks, dependencies, and confidence levels; recognize when to split a user story or run a bounded discovery activity.
5. Use empirical metrics such as throughput and cycle time to improve forecasts without turning estimates into individual productivity measures.

## 1. The Problem: Needing Decisions Before All Details Are Known

In Agile software development, teams frequently must decide **whether to invest**, **which item to prioritize**, or **what can be delivered before a key milestone** while requirements, design, or dependencies are not yet fully clarified.

Suppose a Product Owner receives three proposals for an e-learning platform:

- Display a **"Resume learning"** button on the homepage.
- Sync study position when a user switches between two devices.
- Allow downloading lessons for offline use.

If the team immediately answers that each feature takes exactly 6, 13, and 21 days without investigating data, permissions, technology, or content licensing, those numbers create an **illusion of certainty**. Conversely, if the team refuses all estimation until specifications are perfect, prioritization decisions stall.

**Estimating by size or range** expresses understanding proportional to current knowledge. For example:

> "The 'Resume learning' button currently looks **small** if the progress API is ready; two-device sync is **medium to large** because conflict rules are unknown; offline mode is **very large / insufficient data for a reliable estimate**. We need a spike to verify licensing and storage constraints before selecting scope."

This statement provides no exact delivery date, yet **is sufficient to compare opportunities and identify what to learn next**.

### Core Principle

> **The precision of an answer should never exceed the certainty of the input information.**

Estimation is a tool supporting conversation and decision-making, not the goal of Agile. For some types of repetitive work, teams can also forecast from workflow data **without assigning story points to every item**.

## 2. Distinguishing Five Easily Confused Concepts

| Concept | Question answered | Example | What not to infer |
| --- | --- | --- | --- |
| **Size** | Compared to other work, how big or complex is this item? | Story A is smaller than Story B per the team's assessment. | Size does not automatically equal a number of days. |
| **Effort** | How much active labor is required to complete the selected scope? | Estimated 5–9 person-days for a slice under stated conditions. | Person-days are not calendar days; adding people does not always cut time proportionally. |
| **Duration / elapsed time** | How long must we wait from start until completion? | Work takes 3 person-days yet waits 8 days on a partner, spanning more than 1 calendar week. | Cannot be derived from effort alone. |
| **Forecast** | Given current data, capacity, and assumptions, when or how much work is likely to finish? | "Projected 3–5 weeks if no new dependencies appear." | Not a guaranteed commitment. |
| **Commitment** | What responsibility does the team or organization confirm, within what boundaries? | "Release only when authorization and data tests meet standards." | Cannot be manufactured by writing an estimate number into a contract. |

In Scrum, the **Sprint Goal** is the commitment tied to the Sprint Backlog—not a rule that "every Product Backlog Item projected at Sprint Planning must finish at all costs." Developers can clarify and negotiate scope as new insights emerge, provided they do not endanger the Sprint Goal.

### Person-Days vs. Calendar Days Example

A piece of work needs **6 person-days** assuming one sufficiently skilled person. Yet if that person only has two days per week for the project and must wait for an integration environment, calendar completion takes much longer. Conversely, independent parts can run in parallel, though coordination and integration still carry overhead.

Therefore, before saying "6 days," ask **whether that means six person-days, six consecutive working days, or six calendar days**, and what resource assumptions apply.

## 3. Why Uncertainty Must Appear in Estimates

A feature can harbor many sources of uncertainty beyond "how long coding takes."

| Source of uncertainty | Signs | Impact on estimation |
| --- | --- | --- |
| **Needs / business** | Unclear what users need; conflicting acceptance criteria | Scope may shift or require experiments before building. |
| **Technical** | Untested API, unfamiliar architecture, no performance data | Work may need spikes and integration tests. |
| **Data** | Unknown migration, access controls, or legacy data state | Triggers extra edge-case handling and rework risk. |
| **Dependencies** | Other teams or vendors have not confirmed capacity or schedules | Lead time may grow even with low internal effort. |
| **Capacity** | Staff also handle operations support or urgent incidents | Projected throughput may differ from history. |
| **Quality / compliance** | Unclear security, audit, load, or operational requirements | May require extra evidence, approval gates, and wait time. |

Some uncertainty shrinks through research; some only surfaces when software is tested in real conditions. Understanding generally grows over time, yet **no law guarantees estimate ranges automatically narrow steadily**. Discovering new risks can make a reasonable range even wider.

### Example: Same Requirement, Two Levels of Knowledge

**Upon first hearing the request:**

> "Allow downloading lessons offline" — could be **L/XL**, with licensing, sync, storage, encryption, and target devices unknown.

**After discovery and a spike:**

> "Only allow downloading permitted PDF files for learners with active access on the current mobile app; no offline note sync" — can be split into several smaller stories, each grounded enough to estimate concretely.

The estimate range changed **because scope and knowledge changed**, not because the team "estimated poorly" the first time.

## 4. Matching Estimation Granularity to the Decision

Do not use the exact same technique for every kind of question.

| Current decision | Information usually sufficient | Example phrasing |
| --- | --- | --- |
| Should we explore an opportunity? | Small/medium/large tier, standout risks, assumed value | "Large, yet high potential impact; needs demand validation." |
| Which Product Backlog Items should be ordered next? | Relative size, dependencies, cost of delay, confidence | "Item A is small with evidence; B is large and needs a spike." |
| Is a slice ready to start in a Sprint or workflow? | User story, examples, acceptance criteria, dependencies, testability | "First slice is clear enough; concurrent sync part is not ready." |
| Can we deliver before a milestone? | Throughput/cycle time data, minimal scope, capacity, conditional forecast | "Under current conditions, several timeframe scenarios exist; will update after API test." |
| Should we commit to a fixed date? | Mandatory scope, decision authority, data, risks, fallback plan, obligations | "Keep the date by adjusting optional scope; do not drop safety criteria." |

### Practical Rules

1. **Ask what upcoming decision is needed** before picking an estimation method.
2. **Clarify only details that can change the decision:** a distant feature rarely needs breaking into 30 tasks.
3. **Express uncertainty** via ranges, conditions, or an "insufficient data" label.
4. **Clarify what must be learned next**, who owns it, and when re-estimation happens.
5. **Use real feedback** to improve forecasting rather than defending outdated numbers.

## 5. Rough Sizing with T-Shirt Sizing

**T-shirt sizing** classifies relative size using labels like **XS, S, M, L, XL**. It is a fast discussion tool when exact hours or dates are unnecessary.

### 5.1. Example Internal Convention Table

| Label | Illustrative understanding | E-learning platform example |
| --- | --- | --- |
| **XS** | Very small change, low risk, few components touched | Update a label and status message with clear criteria. |
| **S** | Single simple behavior, verifiable in a small slice | Display link to most recent lesson from existing data. |
| **M** | Coordinates several components with some edge cases to verify | Add progress save/read flow using a verified API. |
| **L** | Multiple rules or dependencies; needs splitting before execution | Two-device sync including concurrent update handling. |
| **XL** | Scope too big or vague for direct estimation to be useful | Offline mode for all content types and all devices. |

These descriptions are **only one team's example conventions**. Teams with different products, platforms, and skills will have different benchmarks. An XL label usually signals a need to **split or explore further**, not a claim that the item takes a fixed number of weeks.

### 5.2. Quick Execution Steps

1. Pick a few completed, well-understood items as **reference samples**.
2. Read the new item's goal and scope together.
3. Each person picks a label based on the size, complexity, testing, and uncertainty the team agreed to include.
4. When opinions differ, ask **"What makes you see this as larger?"** rather than "Who picked the right label?"
5. Record assumptions, risks, and open items; mark the label tentative if high uncertainty remains.
6. As the item nears execution, split and clarify it; never turn rough labels directly into delivery-date commitments.

**Example:** A developer picks M for progress sync because the API exists; a tester picks XL because the API lacks retry handling. What matters is not averaging to L, but **catching the missed risk** and deciding to test the API first.

### When Does T-Shirt Sizing Fit?

- Comparing multiple ideas during a roadmap or early backlog session.
- Discussing opportunities before work is broken into immediately actionable stories.
- Spotting large items needing discovery or decomposition.

It does not fit rules like "M always equals 3 days, L equals 5 days"; that destroys rough sizing's purpose and hides uncertainty.

## 6. Relative Estimation with Story Points

**Story points** are a relative unit defined by **the team itself** to compare the size of Product Backlog Items. Some teams weigh a blend of effort, complexity, and uncertainty; the team must align on interpretation and apply it consistently.

Common tiers like **1, 2, 3, 5, 8, 13, 21** create increasing spacing as size grows. These are not hours, days, or mandatory formulas. For very large items (e.g., 13 or 21 in the team's convention), splitting is usually far more useful than debating 13 vs. 21.

### 6.1. Using Reference Stories

Suppose a team aligns on:

- **2 points:** Display progress label from an existing API, simple tests.
- **5 points:** Save and display most recent lesson, a few edge cases, stable API.
- **8 points:** Add request-retry handling and integration failure cases.

When encountering "Sync progress across two devices," the group can compare:

> "It is bigger than the 8-point item because it must solve concurrent updates and test network failures. Instead of immediately slapping 13 or 21 on it, we should split slices and verify API capabilities."

**There are no universal story-point values.** Two teams can assign the same story two different point levels while both remain consistent with their own scales.

### 6.2. Planning Poker and Productive Disagreement

A Planning Poker round can run as follows:

1. The Product Owner or domain owner presents the story, outcome, acceptance criteria, and constraints.
2. Developers and implementers/verifiers ask questions.
3. Members estimate **independently before revealing**.
4. Review lowest and highest estimates together, asking about differing assumptions.
5. Refine shared understanding, split work, or pick a tentative estimate if clear enough.

The target is not forcing everyone to pick the same number after repeated rounds. **Disagreement can be a discovery signal**, especially when one person knows a technical dependency or failure case others missed.

### 6.3. What Story Points Do Not Measure

- Do not measure individual working hours.
- Are not a valid basis for comparing productivity across teams with different scales.
- Are not currency to promise "add two people and get 20 more points."
- Do not directly measure customer value.
- Do not prove quality or release readiness.

If scoring story points takes too much time, teams can **count relatively small, consistent items**, look at throughput/cycle time, or use another forecasting approach. Agile does not mandate story points.

## 7. When Should You Estimate with a Range?

A **range estimate** states that plausible outcomes lie between different bounds **under explicitly stated conditions**, rather than pretending a single certain point exists.

Example:

> "With scope limited to syncing **the most recent lesson** via the existing API, and assuming contract tests pass, the team expects **5–9 person-days**. If the API lacks versioning and requires service changes, the range could widen substantially; we need to check before offering a schedule."

The strength of this statement lies not only in "5–9," but in its **scope, assumptions, and change triggers**.

### 7.1. Three Scenarios Instead of One Fixed Number

You can present three scenarios:

| Scenario | Illustrative assumptions | Example effort |
| --- | --- | ---: |
| **Favorable** | API is sufficient, data is clean, no new dependencies | 5 person-days |
| **Baseline** | Needs extra testing and handling of known edge cases | 8 person-days |
| **Unfavorable yet within expected scope** | API needs adjustments, extra error-sync cases and retesting | 13 person-days |

These figures are **hypothetical learning-scenario numbers**, not benchmarks for a real product. Nor is the unfavorable scenario an **absolute ceiling**: unmodeled risks can arise and push work even higher.

Some teams use "optimistic – most likely – pessimistic" or three-point thinking. However, without distribution data, **never convert three points into an 80% or 95% probability**. PERT-style formulas rest on specific modeling assumptions; an "expected value" computed from them is not a guaranteed confidence interval.

### 7.2. Ranges in Person-Days, Calendar Days, or Item Counts?

Always state **units and measurement milestones**:

- **5–9 person-days:** Expected total effort for defined scope; does not fully account for waiting and calendars.
- **2–4 calendar weeks:** Time forecast from start milestone to completion, assuming capacity and dependencies.
- **8–12 equivalent items:** Work volume forecast after splitting; requires defining "equivalent item."

You cannot add mismatched ranges or convert story points into hours via a universal ratio.

### 7.3. How to Record a Decision-Ready Range

~~~text
ITEM: Display and reopen the most recent lesson from another device.
ESTIMATE PURPOSE: Compare scope for the upcoming release.
UNIT: Team person-days for the defined slice.
SCOPE: Online, same account, offline not yet supported.
ROUGH RANGE: 5–9 person-days based on past examples and current system.
CONDITIONS: Progress API already holds required data, no major schema change.
UNKNOWNS: Request-retry mechanism and progress conflict resolution.
RISK: If API lacks versioning support, scope must be re-investigated.
NEXT STEP: Run contract test before detailed implementation planning.
REVIEWERS / TIMING: Developers with Product Owner after test results.
~~~

This range helps the Product Owner see **what could shift the plan**, rather than reading a single number as a promise.

## 8. Should You Split Further or Keep Estimating?

If an item sparks widely divergent assessments, the group is very likely talking about **different scopes**.

### Oversized Item Example

> "Enable offline learning for all videos, PDFs, and quizzes across all devices, syncing when online."

Splittable pieces:

1. Observe offline demand with a low-connectivity user group.
2. Allow downloading **one permitted document type** and accessing it offline.
3. Manage access permissions and expiration for downloaded files.
4. Sync learning status upon reconnecting under explicit rules.
5. Expand to other content types after evaluating value and cost.

Each slice needs clear **user value** and **safety criteria**. Never split as "build database first, deliver unusable functionality later" and call that a value-creating increment. Technical tasks can live inside a single end-to-end story.

### Signals to Split or Explore

- Members hold differing understandings of the story's outcome.
- The item depends on an unconfirmed architectural decision or business rule.
- Multiple independent value streams can be delivered separately.
- The estimate is merely XL / "don't know" yet is about to be used for a near-term milestone commitment.
- A small experiment can eliminate the main risk.

### Timeboxed Spikes to Reduce Uncertainty

Example:

| Component | Illustrative content |
| --- | --- |
| **Question** | Does the current API safely persist progress when two devices send updates close together? |
| **Scope** | Simulate duplicate/concurrent sends in a test environment without touching production data. |
| **Timebox** | Two working days, strictly an illustrative limit for the example. |
| **Evidence** | Contract/integration test results and technical constraints. |
| **Output** | Handling recommendation, remaining risks, backlog slices, and a new range if data suffices. |

A spike **does not guarantee** eliminating all uncertainty. It may reveal the item is larger than thought or require adjusting the Product Goal or scope. A spike's value is **knowledge sufficient to decide the next move**.

## 9. Collaborative Estimation Process When Information Is Missing

Instead of asking individuals for "how many days" at the end of a meeting, the team can hold a brief session:

### Step 1 — Lock Down the Estimation Purpose

Do we just need rough priority ordering, picking an item for discovery, or a release forecast? Different purposes demand different detail levels.

### Step 2 — Align on Scope and Quality Conditions

Review the user story, examples, acceptance criteria, relevant Definition of Done, and boundaries:

- Does this include data migration, security, or network error handling?
- Does it need testing on target devices and integration with other systems?
- Are environment access and business sign-off owners available?

An estimate missing testing and integration must not be presented as the effort to deliver a complete increment.

### Step 3 — Pick a Fitting Representation

- T-shirt sizes for opportunities or distant items.
- Relative/story points for items where the team has benchmarks.
- Conditional person-day or time ranges when discussing resource allocation.
- Throughput/cycle time data to forecast a relatively standardized batch of items.

### Step 4 — Everyone Assesses Independently First

Let relevant specialists pick rough levels privately, avoiding anchoring from senior authority or whoever speaks first.

### Step 5 — Probe Disagreements

Ask the highest and lowest estimators:

- "Which step are you including that others left out?"
- "Under what condition would this be an S instead of an L?"
- "Is there a risk preventing us from **giving a useful range** right now?"
- "If we only build the first slice, how do value and size change?"

### Step 6 — Record Estimate Alongside Assumptions

Example: "M–L by team convention; depends on unverified API; excludes offline; re-evaluate after contract test."

### Step 7 — Decide and Revisit

The Product Owner decides Product Backlog order based on value, risk, and technical input; Developers decide how to build it and provide fitting forecasts. Close with **the slice, next learning step, owner, and review trigger**.

**Avoid** using estimation gaps to judge individuals. The aim is surfacing hidden knowledge and reducing bad decisions.

## 10. Running Example: Estimating Three Product Opportunities

A team is prioritizing changes for an e-learning platform. The goal is helping learners return to lessons faster while keeping access permissions and data accurate.

### 10.1. Round 1 — Only Broad Needs Known

| Opportunity | Rough size | Available evidence | Remaining unknowns |
| --- | --- | --- | --- |
| "Resume learning" button | S–M | Many users report trouble finding prior lessons | Does the current progress API return enough data to display? |
| Two-device sync | L–XL | Feedback mentions losing position when switching devices | Conflict rules, request retries, legacy data |
| Offline learning | XL / insufficient data | Some low-bandwidth users expressed interest | Actual adoption rate, licensing, encryption, storage, sync |

The team should not announce exact delivery dates yet. They can select the "Resume learning" button for early value validation and run a small spike on sync risks while researching offline demand.

### 10.2. Round 2 — After Clarifying a Slice

Suppose discussions confirm:

- The API can return the most recent lesson the learner still has permission to view.
- The first slice only supports **opening the right lesson**, without promising second-by-second timestamp sync.
- Cases with no progress or revoked course access must be checked.
- The trial version must support phones and common browsers for the target group.

Rewritten story:

> **As** a logged-in learner, **I want** to reopen my most recent valid lesson from the homepage **so that** I can continue studying without searching.

Illustrative acceptance criteria:

1. When saved progress exists with active access, the homepage displays the exact lesson per the agreed "most recent" rule.
2. Clicking "Resume learning" opens that exact lesson.
3. When no valid progress exists, no fake lesson is displayed.
4. Progress from other accounts cannot be accessed.
5. Service failures are surfaced clearly rather than falsely reporting the user never studied.

The team can refine the slice from S–M to a clearer relative tier or internal person-day range. Confidence grew **because key rules and dependencies were clarified**, not because the team changed estimation methods.

### 10.3. Round 3 — Discovering Technical Changes

Suppose integration tests reveal the API sometimes returns stale data when learners send rapid consecutive updates. That is new information:

- If opening the most recent lesson with safe stale-data handling suffices, the story can stay small.
- If progress-storage architecture must change to prevent data loss, the sync item becomes bigger than projected.
- The team must inform the Product Owner about shifting **assumptions**, updating backlog order, acceptance criteria, and release forecasts.

A revised estimate differing from the old one **does not automatically prove the initial estimate used a flawed method**. The initial estimate held under the stated conditions; actual conditions changed.

## 11. From Item Estimates to Delivery Time Forecasts

Relative sizes and effort ranges still do not directly answer "when will it be done?" Forecasting requires **actual workflow capacity**, scope, dependencies, calendars, and potential incidents.

### 11.1. Throughput: Counting Completed Work

Suppose a team has six weeks of data with relatively consistent item counting:

| Week | Items completed |
| --- | ---: |
| 1 | 3 |
| 2 | 4 |
| 3 | 2 |
| 4 | 5 |
| 5 | 4 |
| 6 | 3 |
| **Total** | **21** |

Average throughput is **21 / 6 = 3.5 items/week**. If **14 similar items** remain:

- At the average pace: **14 / 3.5 = 4 weeks**.
- If achieving only 2 items/week: **7 weeks**.
- If achieving 5 items/week: **2.8 weeks**.

These are only **three illustrative arithmetic scenarios**, not probability intervals or a 90%-confidence forecast. Crucial conditions are that remaining items match history closely, Done rules stay unchanged, and no major new dependencies arise. Forecasts may still need buffers or scope-trimming options.

If an XL story sits inside those 14 items, **counting all items equally distorts the result**. Split it, group by size, or choose a better-suited forecasting approach.

### 11.2. Cycle Time and Work Item Age

- **Cycle time:** Time from starting work to completing an item per agreed measurement milestones.
- **Work item age:** Elapsed time since an active item started; highlights items at risk of getting stuck.
- **Lead time:** Can be measured from request intake to completion; start point must be explicitly stated.
- **WIP:** Work items started but not yet finished.

For instance, a change needing 2 person-days of effort gets blocked 9 days waiting on an API; cycle time far exceeds effort. Estimating "2 person-days" and promising delivery in 2 days confuses **effort** with **calendar time**.

In **Kanban**, watching cycle time distributions, work item age, and throughput exposes bottlenecks, improves WIP policies, and grounds forecasts in real data. In **Scrum**, this data can also supplement Sprint or release planning; it is not restricted to a single method.

### 11.3. When Enough Data Exists for Probabilistic Forecasting

Some teams use cycle time percentiles or Monte Carlo simulation from throughput history to project completion likelihood before a milestone. This **requires fitting data and transparent assumptions**:

- Item counting and work types remain relatively stable.
- Capacity and flow policies have not shifted enough to invalidate history.
- Dependencies or risks uncaptured by historical data are called out separately.
- Completion points and Definition of Done are applied consistently.

With only a handful of items or rapidly shifting context, never cite a "95% probability" as scientifically grounded. A **range of scenarios with clear conditions** is more honest.

## 12. Using Size and Ranges in Scrum, Kanban, and XP

| Approach | Appropriate application | What to avoid |
| --- | --- | --- |
| **Scrum** | Product Backlog is refined progressively; Developers size PBIs when useful; Sprint Planning relies on goal, capacity, Done, and current info | Treating story points as delivery-date commitments or forcing every Sprint-start item to finish even when new scope appears |
| **Kanban** | Track WIP, throughput, cycle time, work item age; forecast from flow data and clarify pull policies | Forcing story points onto every ticket when empirical data already suffices for forecasting |
| **XP** | TDD, automated testing, CI, refactoring, pair programming reduce defects and speed technical feedback, shrinking uncertainty | Assuming "fast coding" suffices without integration, operations, or user needs |

In the Scrum Guide, Developers are responsible for **sizing Product Backlog Items**; the Product Owner helps them understand value and trade-offs. Using story points, T-shirt sizing, or hours is a **practical choice**, not a Scrum mandate.

### Connection to the Four Agile Values

- **Individuals and interactions:** Estimate via dialogue to uncover differing assumptions instead of top-down numbers.
- **Working software:** Forecasts must include testing, integration, Definition of Done, and usability—not just coding hours.
- **Customer collaboration:** Discuss minimal scope, value, and cost of delay with decision makers.
- **Responding to change:** Update estimates when new evidence arrives instead of hiding plan variance.

Estimation is useful when it enables **responsible decisions**, while inspecting increments and gathering early feedback improves later choices.

## 13. Common Mistakes

| Mistake | Why it is dangerous | How to improve |
| --- | --- | --- |
| **Giving an exact date before understanding scope** | Creates an illusion of certainty; easily treated as a promise | Use size/range labels and state assumptions and uncertainty. |
| **Converting story points to days at a fixed ratio** | Points hold only team-relative meaning and shift with splitting habits | Use actual delivery data; distinguish effort from duration. |
| **Comparing story points across teams** | No shared scale; incentivizes inflating points over creating value | Measure outcomes, quality, and workflow appropriate to each team. |
| **Starting an XL story as a single monolith** | Many risks surface late; slow feedback | Split into valuable slices or run a spike to cut uncertainty. |
| **Hiding risks outside the estimate range** | Recipients see only numbers and misread conditions | Record scope, dependencies, conditions, and review triggers. |
| **Summing person-days and calling them calendar days** | Ignores waits, leave, coordination, review, and testing | Inspect real capacity, dependency calendars, and cycle time data. |
| **Treating all tickets as identical** | Mixed big and small items distort throughput | Split small, standardize policies, or group forecasts. |
| **Using averages as guaranteed deadlines** | Ignores variance and long-tail outcomes | Discuss scenarios, data-backed percentiles, and unmodeled risks. |
| **Using high points as an individual productivity metric** | Encourages point inflation, superficial splits, and hiding bugs | Use estimates for coordination, never individual rewards/penalties. |
| **Skipping testing/DoD to "hit the estimate"** | Shifts quality debt onto users and operations | Adjust scope or schedule while holding mandatory safety standards. |
| **Failing to update after learning something new** | Plans rest on disproven assumptions | Re-estimate when facts impact decisions. |
| **Estimating everything in deep detail** | Wastes time on distant items likely to change or be dropped | Use rough estimates on far horizons; refine as execution nears. |

## 14. Brief Template for Recording a Responsible Estimate

Do not use a lengthy form for every ticket; the template below helps when selecting scope or aligning with stakeholders.

| Field | What to record |
| --- | --- |
| **Decision to support** | Prioritizing, pulling a Sprint item, release forecasting, or negotiating scope? |
| **Item / slice** | User outcome, boundaries, what is excluded. |
| **Unit** | XS/S/M/L/XL, team story points, person-days, calendar days, or items. |
| **Estimate** | A rough tier or conditional range/scenarios. |
| **Reference** | Similar completed stories or relevant historical data. |
| **Key assumptions** | APIs, data, capacity, permissions, dependencies. |
| **Uncertainty** | Unknowns that could alter the conclusion. |
| **Completion standards** | Acceptance criteria, Definition of Done, testing, operations, and related obligations. |
| **Uncertainty reduction step** | Clarify requirements, split, spike, integration test, user interviews. |
| **Review point** | After learning outcomes or when context shifts. |

### A Better Report Statement Than "Definitely Done"

> "With scope limited to opening the most recent lesson on an online device and the existing API verified, the team views this as a small-to-medium item. Two-device sync remains uncertain because conflict-resolution rules are unconfirmed. We will run contract tests and split the item before issuing a release forecast. Any trial slice must meet authorization criteria and the Definition of Done before being considered complete."

This message shows **what is known, what is unknown, decision impact, and the next action**.

## 15. Practice Exercises

### Exercise 1 — Choose an Estimation Approach

A team has three requests:

1. "Add a guidance banner to the homepage" — criteria and implementation are clear.
2. "Sync full study progress across two devices" — conflict rules are missing.
3. "Build offline learning for every course" — demand, licensing, and platforms are unresearched.

**Task:** For each item, pick T-shirt size, relative story points, an effort range, or "not yet reliably estimable" for **initial prioritization**. Explain and state a question or test to deepen understanding.

**Hint:** Item 1 can be compared to completed stories; item 2 needs clarification and might take a rough L; item 3 might simply be tagged XL/unknown and split into discovery opportunities.

### Exercise 2 — Distinguish Size, Effort, and Duration

A developer says: "This takes about 4 person-days; it will definitely be done Thursday." Yet the developer is only available two days this week, and the partner API has no confirmed schedule.

**Task:** Point out the reasoning error, list assumptions needing verification, and rewrite the message as a conditional forecast.

**Hint:** Four person-days do not equal four calendar days. Account for capacity, leave, dependencies, testing, Definition of Done, and blocked states.

### Exercise 3 — Simple Throughput Forecast

A team completes weekly items: **2, 4, 3, 5, 4, 3**. The backlog has **14 items considered similar**.

**Task:** Compute average throughput, state three arithmetic scenarios at paces of 2, average, and 5 items/week. Name at least four factors that could make the forecast wrong.

**Reference answer:** Total **21 items / 6 weeks = 3.5/week**. Corresponding scenarios: **7 weeks**, **4 weeks**, **2.8 weeks**. These are illustrative calculations, **not completion probabilities**. Dependencies, scope shifts, production bugs, differing item sizes, leave, and Done policies can alter reality.

### Exercise 4 — Build Scenario-Based Ranges

The team is considering a learning-progress display feature. One view says existing APIs suffice; another worries legacy data needs migration.

**Task:** Write three scenarios (favorable, baseline, unfavorable), stating **assumptions, needed scope, and triggers** for each. You may use illustrative person-days, provided you explain their origin and avoid arbitrary probabilities.

**Hint:** Identify one test or spike that distinguishes the scenarios earliest, and agree on when to re-evaluate.

### Exercise 5 — Planning Poker with Disagreement

In an estimation session, three people rate "Free course enrollment" at **3, 5, and 13 points**:

- The 3 voter thinks it just adds a button and calls an existing API.
- The 5 voter included duplicate-enrollment confirmation.
- The 13 voter knows the system risks duplicate records on request retries and lacks integration tests.

**Task:** Write a dialogue exploring the disagreement. List at least three acceptance criteria to clarify, and decide whether to re-estimate immediately or run an experiment first.

**Hint:** Do not average (3 + 5 + 13)/3 and round. Check **whether everyone is estimating the same scope** and whether data risks were missed.

### Exercise 6 — Forecasting Around a Fixed Milestone

A school is preparing an online exam in six weeks. The team wants to add a new reporting feature, yet the system lacks load testing and duplicate-submission handling.

**Task:** State what must be clarified immediately, how scope can be split, what data to use for forecasting, and how to report uncertainty to managers. Distinguish the **fixed event date** from **optional feature scope**.

**Hint:** Never use story-point estimates to justify skipping safety tests. Prioritize submission integrity, load testing, and necessary approval gates.

## 16. Pre-Publication Estimate Checklist

- [ ] Have I stated clearly **which decision** the estimate supports?
- [ ] What is in scope, out of scope, and what is the user outcome?
- [ ] Is the unit **size, story points, person-days, calendar days**, or throughput?
- [ ] Are there reference items/data and consistent comparison rules?
- [ ] Have assumptions regarding **APIs, data, capacity, and dependencies** been recorded?
- [ ] Have testing, integration, security, operations, documentation, and Definition of Done been included?
- [ ] Is any uncertainty big enough to require **splitting, a spike, or answering "insufficient data"**?
- [ ] Are ranges/scenarios explicitly conditional without invented probabilities?
- [ ] Did we distinguish forecasts from commitments and mandatory obligations?
- [ ] Were prioritization and milestone decision owners involved?
- [ ] Is there a review checkpoint after feedback or when an assumption breaks?
- [ ] Are metrics used to improve the system rather than compare or punish individuals?

For small work, a few sentences suffice. For work touching money, permissions, data, or external milestones, clarity on assumptions and risks is especially vital.

## 17. Key Takeaways

- **When information is scarce, use relative sizes or conditional ranges**, not a falsely precise single number.
- **Size differs from effort, duration, forecast, and commitment.** Story points are not days and not a cross-team productivity metric.
- **T-shirt sizing** aids early opportunity comparison; **story points** help some teams estimate relatively via benchmarks; **ranges/scenarios** clarify uncertainty's consequences.
- **Disagreement is a learning signal.** When estimates diverge widely, clarify scope, acceptance criteria, and risks instead of forcing one number.
- **Small slices and bounded spikes** reduce uncertainty; every delivered Increment must still meet required quality.
- **Throughput, cycle time, WIP, and real feedback** improve forecasts. When data is sparse or non-comparable, do not fabricate probabilities.
- **Estimates have a shelf life:** when needs, data, or dependencies shift, update forecasts and communicate transparently with stakeholders.

When asked "How long until it's done?" while details are still missing, a professional answer does not have to be a specific calendar date. Reply with: **"Given current scope and known conditions, what is a reasonable size or range, what are we still unsure of, and what step will make our forecast better?"**

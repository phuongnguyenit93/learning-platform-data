# Understanding Velocity in Each Team's Context and Estimation

A team building a Java learning platform uses Scrum. During Sprint Review, a manager asks: "Last Sprint Team A hit 42 story points while Team B hit only 23. Is Team A nearly twice as productive as Team B?" Another person suggests raising Team B's target to 40 points next Sprint to "boost performance."

Those questions sound reasonable because they use numbers. However, **story points have no shared unit across teams**, and **velocity does not measure value, quality, or individual effort**. Two teams can estimate identical work on two different scales, run different Sprint lengths, face different risks, and enforce different completion bars. If velocity is used for ranking, teams easily shift point scoring, ticket splitting, and progress reporting just to hit numeric targets—while learners still receive no better software.

Velocity becomes genuinely useful when answering a different question:

> "Based on how this team estimates and its history of completed work, how can the team **conditionally forecast** work scope over upcoming Sprints?"

This lesson, **"Understanding Velocity in Each Team's Context and Estimation,"** belongs to the **Agile Metrics** chapter of the **AGILE_DEVELOPMENT** module. The module aims at understanding Agile values, principles, and adaptive software development through early feedback, incremental product delivery, and continuous improvement; practicing user stories, backlog, Scrum, Kanban, XP, and workflow measurement. Thus, this lesson does not stop at summing points: we learn how to **estimate to support decisions**, apply velocity within its proper limits, and pair it with **quality, flow metrics, and user outcomes**.

After this lesson, you can:

1. Define **velocity**, story points, and relative estimation, distinguishing them from capacity, effort, throughput, cycle time, forecast, and commitment.
2. Compute velocity under a consistent rule, counting only work **genuinely meeting the Definition of Done** and avoiding double counting.
3. Explain why velocity carries meaning **only inside a team's own context**, with no universal scale to compare teams or individuals.
4. Practice relative estimation through **reference stories, Planning Poker, and uncertainty discussion**.
5. Recognize when to **split a Product Backlog Item**, clarify acceptance criteria, or run a **spike** before estimating.
6. Use historical velocity to create **scope/time forecasts with explicit assumptions and uncertainty**.
7. Adjust planning for leave, incidents, team changes, dependencies, or Definition of Done updates.
8. Compare velocity against **throughput, WIP, cycle time, work item age, and value/quality metrics** to avoid perverse optimization.
9. Spot misuses: turning estimates into deadlines, inflating points, crediting unfinished work, or using points for HR KPIs.
10. Hold realistic conversations with the Product Owner and stakeholders using honest data rather than false-precision commitments.

## 1. What Is Velocity?

**Velocity** in common Agile practice is the **sum of estimated units of Product Backlog Items (PBIs) or user stories completed within one iteration**—usually a Sprint—under that specific team's rules.

When a team uses **story points** and agrees to **count only PBIs meeting the Definition of Done (DoD)**, we can write:

\[
V_s = \sum_{i \in D_s} P_i
\]

Where:

- \(V_s\): actual velocity of Sprint \(s\).
- \(D_s\): set of PBIs meeting DoD in Sprint \(s\), per the team's counting policy.
- \(P_i\): story points the team assigned to PBI \(i\).

**Example:** A Sprint selects five PBIs of 3, 5, 8, 5, and 2 points. At Sprint end, the 3, 5, 5, and 2-point PBIs **meet DoD**; the 8-point PBI remains unfinished.

\[
V = 3+5+5+2 = 15\ \text{points}
\]

Velocity is **15**, not 23. Points for the 8-point PBI **are not partially credited** just because it was coded "80%." Finishing and integrating to DoD matters more than self-reported progress percentages.

### 1.1. What Does Velocity Measure?

It describes **the amount of completed work expressed in internal estimation units** within a Sprint. Collected consistently across multiple Sprints, velocity supplies a **historical signal** for conversations about upcoming scope.

### 1.2. What Does Velocity Not Measure?

Velocity **does not directly measure**:

- Hours an individual worked.
- Individual productivity or capability.
- Business value users received.
- Technical quality, reliability, or security.
- Release frequency or speed of user feedback.
- Absolute efficiency comparable across teams.
- Guaranteed commitments for the next Sprint or release date.

One team might finish 30 points of little-used features, while another finishes 15 points fixing one critical bug blocking learners from submitting assignments. You cannot infer from 30 > 15 that the first team created greater value.

### 1.3. Does Scrum Mandate Velocity?

**No.** The Scrum Guide 2020 does not require story points or velocity. Scrum defines accountabilities, events, artifacts, and commitments; estimating, slicing, and forecasting are **supporting techniques** teams may choose.

A Scrum team can use velocity if it helps Sprint Planning and Product Backlog management. Another team might use throughput and cycle time, especially when items are fairly uniform and workflow data is reliable.

## 2. Distinguishing Story Points, Effort, Time, and Capacity

These concepts relate, yet **cannot substitute for one another**.

| Concept | Question it helps answer | Example | Limitation |
| --- | --- | --- | --- |
| **Story points** | Relative to PBIs this team knows, how big is this PBI? | Story A 3 points, story B 8 points within the same team. | No universal physical unit; does not equal hours. |
| **Effort** | Roughly how much work effort is needed? | Testing and integration require multi-step coordination. | May miss calendar wait times. |
| **Duration** | How long from start to completion? | PBI took 6 calendar days from Develop to Done. | Includes waiting for review, environments, dependencies. |
| **Capacity** | How much availability does the team have next Sprint? | Two Developers on leave, on-call rotation active. | Does not convert linearly to points without data. |
| **Velocity** | Under internal estimation, how many points finished last Sprint? | 18 points met DoD. | Historical observation, not a quota to hit. |
| **Throughput** | How many items finished in a time interval? | 6 PBIs reached Done this week. | Item count shifts with item size/splitting rules. |
| **Cycle time** | How long did each item take from Started to Done? | Median 5 working days. | Started/Done boundaries must be explicit. |
| **Forecast** | Given current data and assumptions, what is likely? | Roughly 3–5 Sprints for conditional scope. | Must disclose uncertainty and change conditions. |
| **Commitment** | What objective and accountability does the team target? | Sprint Goal: learners reopen the right paused lesson. | Does not mean "every selected PBI must finish at any cost." |

### 2.1. Story Points Are Not "Disguised Hours"

Some teams base story points on **relative effort**, while others factor in **complexity and uncertainty**. There is no universal rule like:

> 1 story point = 1 coding hour, or 1 point = 1 person-day.

If a team intentionally estimates in time units, name and use them transparently; **never call them points and convert like hours**, which misleads members and stakeholders into expecting false precision.

### 2.2. "Velocity 20" Does Not Tell How Many Hours a Team Can Work

A Sprint includes learning tech, reviews, handling incidents, operational support, improving CI, and clarifying requirements. Those activities may be essential yet are not always represented by pointed PBIs. Thus velocity **is not a timesheet**, and higher velocity does not equal longer hours.

### 2.3. Capacity Affects Forecasts, Not Auto-Generated Points

If someone takes three days off, the team has lower capacity. Even so, you cannot claim "20% leave means velocity drops by exactly 20%." Work involves collaboration, waiting, pairing, and non-linear dependencies.

**Good practice:** combine capacity info with similar history, uncertainty, and work-type knowledge to discuss scope rather than forcing a mechanical formula.

## 3. Story Points Are a Local Scale for Each Team

Imagine two teams estimating the exact same request: "Learners can reopen a video at their paused position."

- **Team Alpha** uses reference stories where a typical end-to-end progress-save slice is **5 points**.
- **Team Beta** uses a different reference scale and scores a similar slice as **13 points**.

Both can be consistent and useful internally. The gap **does not prove** Team Beta works slower or Alpha is better.

### Why Do Points Differ?

1. **Different reference stories:** teams anchor on different past work.
2. **Different point meanings:** weights on effort, complexity, and uncertainty vary.
3. **Different systems:** legacy code, CI, data, permissions, and dependencies differ.
4. **Different story boundaries:** one team includes end-to-end flow while another slices scope differently.
5. **Different Definition of Done:** test depth, integration, and documentation bars differ.
6. **Different domain experience:** teams familiar with the domain face lower uncertainty.
7. **Different scales:** even when both use 1–2–3–5–8–13, relative spacing may differ.

### 3.1. Example: Two Teams With Very Different Velocities

| Team | Historical velocity | Point usage | Valid conclusion |
| --- | ---: | --- | --- |
| **Alpha** | Roughly 18–24 points/Sprint | Alpha's reference stories, Alpha's DoD. | Use for conditional forecasting for Alpha. |
| **Beta** | Roughly 32–45 points/Sprint | Beta's reference stories, Beta's DoD. | Use for conditional forecasting for Beta. |

**Must not conclude:** Beta is twice as productive as Alpha. Points share no common unit, and the two teams may tackle different goals or risks.

**More useful question:** "How can each team ship quality Increments and get user feedback sooner within its own context?"

### 3.2. One Team Can Lose Comparability Over Time

Velocity across Sprints stays more comparable if:

- Sprint length remains steady.
- Estimation and Done-counting rules stay consistent.
- Team composition and capacity do not swing wildly.
- Work types do not shift abruptly.
- Definition of Done stays intact.
- Backlog slicing follows relatively steady conventions.

If a team switches from two-week to one-week Sprints, replaces half its members, splits a large service, or adds new security checks, older data **may need segmentation** rather than blind averaging.

## 4. Estimate to Make Decisions, Not to Make Promises

The useful goal of estimation is cutting uncertainty in meaningful decisions:

- Is this PBI small enough to fit inside a Sprint?
- Do we need business clarification or a technical trial first?
- Which items can realistically finish together at current capacity?
- Which scope suits validating a value hypothesis early?
- Do dependency or testing risks weaken the forecast?
- If a release milestone exists, what scope-reduction options exist?

**An estimate is not a promise that reality will obey the initial number.**

An 8-point estimate helps the team talk. Turning it into "8 points must finish by Friday" pressures the team to:

- Hide newly discovered work.
- Skip edge cases or lower DoD.
- Artificially split work to report pretty points.
- Pad estimates for safety buffers.
- Avoid high-value work carrying high uncertainty.

That is why **estimates, goals, forecasts, deadlines, and Done status** must remain distinct concepts.

### 4.1. Estimation Does Not Replace Work Slicing

A 34-point story signals "too many unknowns." Usually the best response is not debating whether it is 34 or 40, but asking:

> "What small, complete end-to-end behavior lets us test our key assumption sooner?"

Good vertical slicing improves both estimate clarity and value delivery.

## 5. Setting Up a Relative Estimation Scale

A team might adopt a **modified Fibonacci scale** like 1, 2, 3, 5, 8, 13, 21 or XS/S/M/L/XL tiers. Widening gaps remind everyone that **uncertainty grows with size**, making debates over false precision like 8 vs. 8.5 points pointless.

Point scales are neither Scrum standards nor organization-wide units.

### 5.1. Selecting Reference Stories

A simple approach:

1. Pick 2–4 completed PBIs whose actual work the team remembers clearly.
2. Verify they share the same Definition of Done and sufficiently similar work type.
3. Agree on a relative anchor, e.g., "PBI saving one choice state with end-to-end tests = 3 points."
4. Note the **conditions/complexity** making it a 3 to anchor discussions.
5. Compare new items against those references.
6. When the product shifts markedly, refresh references rather than treating them as immutable.

### 5.2. Illustrative Reference Set for a Learning Platform

| Done or well-specified PBI | Reference points | Why (within this hypothetical team) |
| --- | ---: | --- |
| Learner sees "no progress yet" state with proper permissions on existing page. | **2** | Small behavior, simple data, test path ready. |
| Learner saves and views a lesson selection within one account. | **3** | Data read/write, errors, and basic permission checks. |
| Learner resumes a video at saved position across login sessions. | **5** | Covers UI, API, data, permissions, empty-progress case, and e2e tests. |
| Learner syncs video position across two devices with explicit conflict rules. | **8** | Multiple interaction paths, race conditions, extra integration tests. |
| Offline viewing and safe progress sync upon reconnection. | **13 or needs splitting** | High uncertainty, error states, and data complexity. |

**These points are purely learning assumptions for an illustrative team.** Never use them as a benchmark for other teams or a rule that "every video user story = 5 points."

### 5.3. DoD Must Be Priced Into the Estimate

When a team says "this slice is 5 points," that must cover all work needed to **meet DoD**: appropriate design, code, review, testing, integration, error handling, and mandatory documentation/operations.

Never estimate "coding only is 5 points" and treat testing as extra or push it to next Sprint just for prettier points.

## 6. Planning Poker: Turning Point Disagreements Into Information

**Planning Poker** sparks discussion about scope and uncertainty, not a contest to guess the senior member's number.

### A Planning Poker Round

1. **Product Owner or domain expert** explains goal, behavior, data, and key criteria.
2. Developers ask about boundaries, errors, dependencies, DoD, and knowns.
3. Each member thinks and chooses a point value **independently**.
4. Everyone reveals **simultaneously**, avoiding anchoring on who speaks first.
5. High and low estimators explain their assumptions.
6. The team aligns understanding, adds questions, splits slices, or picks a spike if needed.
7. Re-estimate once info suffices; log open assumptions and confidence.

~~~mermaid
flowchart TD
    A["Describe PBI and user goal"] --> B["Clarify acceptance criteria, DoD, dependencies"]
    B --> C["Each member picks estimate independently"]
    C --> D["Reveal simultaneously"]
    D --> E{"Significant divergence?"}
    E -->|"Yes"| F["Hear high/low estimator assumptions"]
    F --> G{"PBI clear and small enough?"}
    G -->|"Not yet"| H["Ask PO, split slice, or run spike"]
    H --> B
    G -->|"Yes"| C
    E -->|"No"| I["Record estimate and assumptions"]
    I --> J["Ready for scope selection"]
~~~

### 6.1. Example of a 3–5–8 Disagreement

PBI: "Learners can reopen a paused video."

| Member | Estimate | Assumptions they held |
| --- | ---: | --- |
| A | 3 | Only restores position within one login session; API already exists. |
| B | 5 | Must persist across sessions, including access checks and no-progress edge case. |
| C | 8 | Must sync across multiple devices and resolve conflicting timestamps. |

Never **average \((3+5+8)/3 \approx 5.33\)** and call the debate settled. Three people are picturing **three different scopes**.

After discussion, the team can agree on **Slice V1**: "Restore position for one video across login sessions, without multi-device conflict sync; full permission, error, and DoD checks." Then **5 points** fits their reference set, while multi-device sync becomes a later slice prioritized by value.

### 6.2. Divergence Is Not an Estimation Failure

When one person thinks "2" and another thinks "13," that is a **signal exposing differing views of requirements or risk**. The value of Planning Poker lies far more in this conversation than in the final number.

### 6.3. Avoiding Ceremonial Planning Poker

- Never pressure junior members to change votes just because a senior spoke first.
- Never argue for hours over tiny differences that change no decision.
- Never force point voting on every granular task; focus on the forecasting level.
- Never output a number when major info is missing without logging assumptions.
- Never treat vote results as individual contracts.

## 7. Estimating an End-to-End User Story: Gherkin Example

Suppose the team wants to build the PBI:

> **As** a learner authorized for the Java course, **I want** to reopen a video at my saved position, **so that** I don't have to hunt for where I stopped last time.

To estimate sensibly, the team aligns on **behavioral scope** before listing technical tasks.

~~~gherkin
Feature: Resume partially watched video

Scenario: Valid saved position exists
  Given the learner is signed in and authorized for "Lesson A"
  And the system has saved position 05:20 for the learner in "Lesson A"
  When the learner reopens "Lesson A" in another login session
  Then the video can resume at 05:20 within agreed tolerance
  And does not show another learner's position

Scenario: No progress saved yet
  Given the learner is authorized for "Lesson A"
  And no progress is saved for the learner in "Lesson A"
  When the learner opens "Lesson A"
  Then the video starts from the beginning
  And does not falsely state progress was restored

Scenario: Unauthorized to view video
  Given an account not authorized for "Lesson A"
  When that account requests the saved position of "Lesson A"
  Then the system denies according to policy
  And does not disclose private progress data

Scenario: Unable to save position
  Given the learner is authorized to view the video
  And the system encounters an error persisting progress
  When the app sends a save-position request
  Then it does not report false save success
  And provides appropriate status and handling guidance
~~~

When discussing points, Developers consider:

- What existing UI needs updates?
- Do APIs and persistence exist yet?
- Are permission policies ready or is a new path needed?
- What integration tests are required?
- Are "valid position" semantics clear?
- Are concurrency or multiple devices in scope?
- What operational/documentation work is needed for DoD?

If high uncertainty remains after discussion, **the answer is not automatically "pick more points."** Run a short technical spike, clarify contracts, or split slices before pulling into a Sprint.

## 8. Split PBIs Before Trying to Sharpen Estimates

The more rules, dependencies, and error cases packed into one PBI, the wider estimates swing. **Vertical slicing** makes both estimation easier and Increments arrive sooner.

### Example From the Epic "Continue Learning Across All Devices"

| Slice | User value | Internal reference estimate |
| --- | --- | ---: |
| **V1** | Reopen a video at saved position across login sessions; full permissions, errors, and DoD. | 5 |
| **V2** | Quick link on homepage to open in-progress lesson. | 3 |
| **V3** | Sync across two devices with conflict rules. | 8 |
| **V4** | Offline viewing and safe sync on reconnect. | 13 or split further |

Points merely illustrate for the team. More importantly, **V1 is usable** and gathers feedback before investing in V3–V4.

### 8.1. Do Not Split by Technical Layer and Call Each Piece a Value Story

**Weak horizontal split:**

- Database: 3 points.
- Backend API: 5 points.
- Frontend: 5 points.
- QA/integration: 3 points.

After the first three pieces, learners still cannot use anything. Summing 16 points of tasks **does not equal** an end-to-end Increment. Horizontal tasks help coordinate **inside a PBI**, while tracking should preserve integratable, DoD-ready value units.

### 8.2. Trimming Scope Never Means Dropping Essential Controls

V1 does not need offline sync, yet it must still verify permissions and handle errors across supported cases. Never defer "permissions and testing" to a follow-up story just to make V1 fewer points.

### 8.3. One Huge Story Destabilizes Forecasts

If a team usually finishes 2–8 point PBIs yet pulls a 34-point PBI into a Sprint, whether it passes DoD swings Sprint velocity sharply. Usually it is far better to **split into valuable slices that cut uncertainty**, rather than promising a firmer number.

## 9. Calculating Velocity Under a Clear Convention

A team must stay consistent on at least these points:

1. **Unit:** points, not hours.
2. **Scope:** which PBIs are estimated and counted in stats.
3. **Completion bar:** DoD and Done counting point.
4. **Timebox:** which Sprints, of what duration.
5. **Split/merged PBI policy:** prevent double counting and silent formula changes.
6. **Estimation changes:** annotate whenever comparability breaks.
7. **Unplanned work:** how incidents, bugs, support, and needed engineering work are represented.

### 9.1. One Sprint Calculation Table

| PBI | Team estimate | End-of-Sprint result | Points logged to velocity |
| --- | ---: | --- | ---: |
| V1 – Restore video position across sessions | 5 | Met DoD | 5 |
| V2 – "Continue Learning" homepage button | 3 | Met DoD | 3 |
| B1 – Fix unauthorized quiz result bug | 5 | Met DoD | 5 |
| T1 – Improve submission error reporting | 2 | Met DoD | 2 |
| V3 – Multi-device sync | 8 | Did not meet DoD | 0 |
| **Total** | **23** | **4/5 PBIs Done** | **15** |

If the first four PBIs satisfy DoD, velocity under the rule is **15 points**. Coding 7/8 tasks on V3 does not earn 7 credited points.

### 9.2. Unfinished PBIs Rolling Into Next Sprint

Unfinished V3 can be completed next Sprint or re-negotiated in scope. Never **log 6 points this Sprint and 8 points next Sprint** for the same 8-point slice, as that double counts.

A simple practical rule is **crediting all points of a PBI in the Sprint it meets DoD**. If split into new usable slices, re-scope and re-estimate **transparently without double-counting completed parts**.

### 9.3. PBIs Meeting DoD Need Not Be Released Yet

Velocity can be logged once a PBI genuinely sits inside a Done Increment per team rule, **without waiting for Sprint Review or broad rollout**. Still, if product DoD includes specific deployment or operational checks, those must pass. Track **Done → Released → Feedback Observed** separately so rising points are never mistaken for delivered user value.

## 10. Historical Data: Look at Series and Distributions, Not One Sprint

Suppose a Scrum Team runs two-week Sprints with consistent DoD and relative scale, logging five Sprints:

| Sprint | Actual velocity | Illustrative context |
| --- | ---: | --- |
| **S1** | 18 | Normal work pace. |
| **S2** | 22 | Few external dependencies, several small PBIs Done. |
| **S3** | 20 | Normal pace. |
| **S4** | 24 | Some larger PBIs started earlier hit DoD. |
| **S5** | 16 | Integration environment outage and leave. |
| **Total** | **100** | Five Sprints. |

Observed mean velocity:

\[
\bar{V}=\frac{18+22+20+24+16}{5}=20
\]

Sorted observations: **16, 18, 20, 22, 24**, giving:

- **Median:** 20 points/Sprint.
- **Sample min/max:** 16–24 points/Sprint.
- **Observed range:** 8 points.

**Proper interpretation:** across five Sprints under relatively similar conditions, the team averaged **20 points/Sprint**. The 16–24 span is an **observed range**, **not** an 80%, 90%, or 95% prediction interval. Five observations cannot justify assigning statistical confidence levels.

### 10.1. Why Not Treat the Highest Sprint as "True Capacity"?

S4 reached 24 partly because PBIs started earlier happened to finish in S4, or conditions were unusually smooth. Forcing 24 as a **minimum quota** for every Sprint turns one lucky observation into mechanical pressure.

### 10.2. Why Not Treat the Lowest Sprint as Automatic Failure?

S5 finished 16 points perhaps because the team prioritized fixing an unpointed critical bug, upholding quality, or resolving risk. Lower velocity is a **prompt to ask**, never automatic proof of poor performance.

### 10.3. Should You Plot a Trendline?

Plotting velocity series helps spot notable shifts, yet avoid:

- Treating every fluctuation as a trend.
- Demanding the line climb endlessly over time.
- Comparing lines across teams on different scales.
- Attributing causes solely from chart shapes.

A healthy team's velocity **need not rise forever**. When slices stay steady and value ships sustainably, a fairly stable velocity is completely sensible.

## 11. Forecasting Next Sprint With Velocity and Context

Suppose S6 has well-understood candidate PBIs:

| Candidate PBI | Internal points |
| --- | ---: |
| V1 – Resume video across sessions | 5 |
| V2 – "Continue Learning" button | 3 |
| B2 – Fix quiz submission error display | 3 |
| V3 – Two-device sync | 8 |
| O1 – Improve submission telemetry | 2 |
| **Candidate total** | **21** |

Past average is around **20 points**, yet one member has leave and an ongoing incident needs watching. A realistic forecast is not "21 is near 20 so we will finish all of it." Check **Sprint Goal, capacity, priority, dependencies, the 8-point size, and testing time**.

### 11.1. Discussing in Sprint Planning

- **Product Owner** explains why PBIs matter, options, and priority order.
- **Developers** review past data, capacity, DoD, dependencies, and pick feasible PBIs.
- The Scrum Team forms the **Sprint Goal**, and Developers build the **Sprint Backlog** and plan.
- If an 8-point PBI holds high uncertainty, **split vertically** or defer part to keep the goal clear.

An illustrative selection might be **V1 (5), V2 (3), B2 (3), O1 (2)** = **13 points**, rather than pulling all of V3 (8 points) when capacity and dependencies are shaky. That **does not mean the team must hit 13 points to succeed**; focus on the Sprint Goal and Done Increment.

### 11.2. How Should a Forecast Be Communicated?

> "Recent history averages 20 points/Sprint, observed range 16–24 over five Sprints. Next Sprint has lower capacity and V3 carries integration risk. Developers are leaning toward prioritizing V1/V2 and the submission-bug fix to hit the Sprint Goal; remaining scope will adapt as new info emerges. This is a data-informed plan, not a guarantee of a fixed point total."

That is far more honest than "S6 must hit 24 points."

## 12. Multi-Sprint Forecasting: Rough Math and What It Does Not Prove

Suppose the Product Backlog holds a group of PBIs **relatively estimated on the current scale** totaling **70 points**, and average historical velocity is 20 points/Sprint.

Illustrative math:

\[
\frac{70}{20}=3{,}5\ \text{Sprints}
\]

If full Sprints are needed under **total stability assumptions**, rounding up suggests **roughly four Sprints**.

**Do not state:** "Guaranteed release in four Sprints" or "4 Sprints is the deadline the team promised."

### 12.1. Hidden Assumptions in the Division

- Total **70-point** backlog stays relatively stable; no big scope additions/cuts.
- PBIs are estimated on a **consistent scale** and sufficiently clear.
- Upcoming velocity resembles history.
- Sprints share similar length and capacity.
- No major new dependencies, incidents, or constraints arise.
- DoD and quality standards remain intact.
- PBIs can finish incrementally without leaving a big "almost done" block.
- Releases have separate criteria; finishing PBIs does not automatically enable user access.

### 12.2. Why Speak Explicitly About Scope and Uncertainty?

If the backlog contains rough estimates or new needs arise from learner feedback, **70 points** will shift. A good forecast states **what changes the forecast** and value-adjusting options.

Good phrasing:

> "Given the currently understood 70-point scope and team history, roughly four Sprints is a rough calculation for discussion. We will update after each Sprint as backlog, capacity, and risks clarify. We can prioritize releasing a valuable slice before all 70 points reach Done."

### 12.3. Never Turn Past Ranges Into Arbitrary Probabilities

If five Sprints fell within 16–24 points, you cannot claim "90% probability of hitting 16–24." Probabilistic forecasts require **explicit models, suitable data, assumptions, and validation**, plus sufficient observations and variance handling.

A chart or Monte Carlo tool cannot rescue inconsistent inputs or tiny data.

## 13. Forecasting With Real Deadlines: Negotiate Scope, Never Force Points

Some dates are real: regulatory effective dates, launch events, contracts, external platform shifts. **Agile does not erase real deadlines.** The point is **never turning estimates into obligations to finish all scope regardless of new knowledge**.

### Example: Launching "Continue Learning" Before Term Start

The organization has a fixed term-start date. Backlog items:

- **Essential for core experience:** authorized video resume, accurate data, error handling.
- **High value:** "Continue Learning" homepage link.
- **Deferrable:** complex offline sync, advanced analytics.
- **Non-negotiable:** security, access permissions, testing, and related operability.

Appropriate discussion:

1. Identify the **fixed date and rationale**, and who holds authority.
2. Order **the highest-impact outcomes**.
3. Use velocity/capacity/flow data to weigh feasibility and uncertainty.
4. Slice usable increments and **release early** once DoD/release criteria pass.
5. If data shows total scope is infeasible, **adjust scope or release approach**.
6. If risks remain high, communicate options and impacts early, never confessing on the final day.

**Poor choices:** dropping permission tests, inflating estimates to hide risk, demanding chronic overtime, or forcing commitments lacking evidence.

### 13.1. Proper Commitment in Scrum

In Scrum, the **Sprint Goal** is the commitment tied to the Sprint Backlog. Developers work toward that goal, inspecting and adapting daily. Selecting PBIs in Sprint Planning is a **forecast of work** toward the goal, not a contract to finish every PBI at all costs.

When surprises occur, the Scrum Team collaborates and adapts within Sprint Goal and DoD bounds. Velocity **never replaces** accountability for valuable Increments and transparent risk.

## 14. Story Points and Unplanned Work: Avoiding Blind Spots

In real development, teams do not work only on planned user stories:

- Production bugs or urgent incidents.
- Regression testing and data protection.
- CI environment maintenance.
- Reviews, helping other teams, and clearing impediments.
- Training, cutting single-person dependencies, knowledge sharing.
- Refactoring needed for a value slice.
- Discovering new needs and talking with users.

If velocity counts only select PBIs, vital work **never appears as points**. Never conclude from points that members supporting production contributed less.

### 14.1. Should Bugs or Technical Work Get Points?

There is no single mandatory rule. Options:

- If bugs/technical work are managed as scoped PBIs meeting DoD, teams **may estimate them** under a consistent convention.
- If work is small, routine, or unpredictable, teams **may omit points** and track capacity or throughput/work type instead.
- Internal technical tasks **inside a PBI** needed for DoD should not receive separate points that double-count results.
- Urgent work must be **visible and factored into forecasts**, whether pointed or not.

**What matters:** publish the policy before reading velocity; never alter counting rules mid-Sprint just to hit targets.

### 14.2. Example Impact of Incidents

S4 reached 24 points; S5 reached 16. If S5 faced a major data incident pulling Developers onto remediation, lower velocity **does not prove capability fell**. Resolving the incident can be hugely valuable user protection even without story points.

Inspect **incident handling time, risk level, post-fix quality, dependencies, and affected Product Goal areas**, not just Sprint points.

## 15. When PBIs Are Split, Changed, or Re-Estimated

Point rules must adapt when new learning emerges without inviting metric gaming.

### 15.1. Before the Sprint

If an 8-point PBI clarifies and splits into two slices of 3 and 5, the team can **re-estimate based on new scope**, verifying each slice is usable and meets DoD. Never force new points to sum exactly to 8 at all costs: relative estimation is not an arithmetic conservation law.

Still, **log scope adjustments** so forecasts and history aren't misread.

### 15.2. During the Sprint

If a PBI proves too large or hits an unresolvable dependency:

- Developers talk with the PO to adjust **Sprint Backlog scope** while staying aligned with the Sprint Goal.
- Optionally split a **genuinely DoD-ready slice** and return the rest to the Product Backlog for reordering.
- Credit points only for what **truly met DoD** under explicit new-slice sizing; never double-count unfinished parts.
- Never create a "70% done" ticket to assign partial points for optical progress.

### 15.3. After the Sprint

Never arbitrarily **edit points on Done PBIs** to explain why a Sprint "hit quota." If an estimate missed, **learn from wrong assumptions** and refine future estimation or reference stories.

### 15.4. When a Team Changes Scales

If a team shifts from 1–2–3–5–8 or redefines points, before/after velocities **are no longer comparable as one unit**. Annotate the switch point, establish a new baseline, and never divide new points by old points to claim "higher productivity."

## 16. Velocity and Throughput: Two Different Lenses

**Velocity** sums estimated units of Done PBIs. **Throughput** counts Done items in a time interval. Both measure **work-system output**, yet rest on different foundations and biases.

### Same-Sprint Example

| PBI meeting DoD | Story points |
| --- | ---: |
| A | 5 |
| B | 3 |
| C | 2 |
| D | 8 |
| **Total** | **18** |

- **Velocity:** 18 points in the Sprint.
- **Throughput:** 4 PBIs in the Sprint.

If next Sprint the team splits one large PBI into three genuinely valuable Done slices, throughput can rise via **smaller counting units** even though results didn't triple. Similarly, relabeling every 5-point PBI as 10 lifts velocity without changing real work.

### 16.1. When Does Throughput Fit Better?

Throughput fits well when:

- Work items are sliced **fairly uniformly with clear Done rules**.
- The team prefers forecasting from completion rates over debating points.
- Work arrives continuously, fitting Kanban flow management.
- Effects of WIP, blocked time, and batch size need spotting.

If items swing from tiny label tweaks to huge subsystems, raw throughput becomes hard to compare; **categorize items or improve slicing**.

### 16.2. Must You Pick Only One?

No. Teams can keep both if each informs distinct decisions. Yet **never maintain two time-consuming estimation systems** just to fill dashboards. When throughput and cycle time suffice for forecasting, teams may drop points altogether.

## 17. Combining Cycle Time, WIP, and Work Item Age to Spot Causes

Velocity answers **"how many points reached Done?"** It says little about **"where are things waiting, and why?"**

| Flow metric | Practical definition | Supporting question |
| --- | --- | --- |
| **Cycle time** | Time from Started to Done under an agreed Definition of Workflow. | How long does a PBI typically take to finish? |
| **Lead time** | Time from defined request point to completion per team policy. | How long do users/stakeholders wait from need arrival? |
| **WIP** | Started items not yet Done. | Is too much unfinished work clogging flow? |
| **Work item age** | Age of an **unfinished** item since Started. | Which item risks lingering too long? |
| **Blocked time** | Time an item cannot advance due to specific dependencies/conditions. | How long are review, environments, decisions, or tests blocking work? |
| **Throughput** | Items meeting Done in an observation window. | How many items did the system actually finish? |
| **Velocity** | Sum of points of PBIs meeting DoD in a Sprint. | How does history inform point-based forecasts? |

### 17.1. Example: Velocity Drops Due to Queues

A team pulls three PBIs of 5, 8, and 8 points; at Sprint end only the 5-point PBI finishes while both 8-point PBIs wait in review and testing. Sprint velocity = **5**.

Investigate not "who is lazy," but:

- Were the 8-point PBIs too big to slice further?
- Is Review congested with WIP?
- Was the test environment ready?
- Were dependencies flagged early?
- Could Developers team up to finish instead of starting new work?

Focusing on finishing near-Done items may spike next Sprint's points as **previously started PBIs cross DoD**. That isn't sudden productivity magic; check **cycle time and work item age** to understand.

### 17.2. Apply Little's Law Only When Conditions Hold

In a sufficiently stable system with identical measurement boundaries, an approximate relation holds:

\[
\overline{WIP} \approx \lambda \times \overline{CycleTime}
\]

where \(\lambda\) is **average throughput in matching time units**, not story points.

For instance, a steady flow averaging **10 open PBIs** and finishing **2 PBIs/week** corresponds to an average time in flow of roughly:

\[
\overline{CycleTime}\approx\frac{10}{2}=5\ \text{weeks}
\]

This illustrates a system-level relation, **never promising a specific story finishes in five weeks**. If WIP grows unchecked, item sizes vary, or flow is unstable, direct inference misleads.

### 17.3. SLE in Kanban Differs From Personal Deadlines

**Service Level Expectation (SLE)** is a data-based expectation of how long an item may take to finish, usually stated as **a duration and a historical share**.

Illustrative example: "In comparable history, 85% of PBIs of this type reached Done in at most 8 working days." This is an **expectation for tracking risk and managing flow**, never a promise that individuals must finish before day eight.

## 18. From Velocity to Release Scope: Factor In Value and Uncertainty

A Product Backlog may contain 100 points, yet not all 100 carry equal value or need finishing together before release.

### Example Product Goal: "Continue Learning"

| Scope group | Value / constraint | How to decide |
| --- | --- | --- |
| **Restore video position with proper permissions** | Core experience; data cannot be wrong. | Prioritize an end-to-end slice meeting DoD. |
| **Clear "Continue Learning" homepage link** | Helps learners locate paused lesson fast. | Can ship early for feedback. |
| **Multi-device sync** | Helpful when learners use several devices. | Prioritize after gauging demand and risk. |
| **Offline mode** | Suits specific segments/environments. | Invest only with value proof and ops readiness. |
| **Detailed instructor reports** | May serve a separate goal. | Do not bundle automatically into v1 release. |

Velocity informs **whether certain slices can likely finish within a timeframe**. It never decides **which slices are worth building**. That belongs to Product Goal, value, risk, and Product Backlog ordering.

### 18.1. Distinguishing Done – Deployed – Released – Feedback Observed

~~~mermaid
flowchart LR
    A["PBI clarified and estimated"] --> B["Started / In Progress"]
    B --> C["Met DoD: usable Increment"]
    C --> D["Deployed: pushed to environment"]
    D --> E["Released: enabled for user group"]
    E --> F["Feedback Observed: data/feedback gathered"]
    F --> G["Update Product Backlog / decisions"]
~~~

The flow above is an **illustrative model**: in practice, teams may deploy behind flags or run pipeline tests before enabling features, and states may be structured differently. What matters is **never collapsing four distinct milestones into one**.

Velocity usually centers on **Done** per team rule. If Done happens quickly yet releases wait three weeks and nobody inspects feedback, rising velocity **still has not improved product learning**.

## 19. Combining Velocity With Quality and Outcomes

**Good Agile measures inform decisions, not just output tracking.** A sufficient view balances at least three angles:

| Angle | Question | Suggested signals |
| --- | --- | --- |
| **Completion capability / flow** | Does software reach Done steadily with low queueing? | Velocity, throughput, cycle time, WIP, work item age. |
| **Quality and safety** | Are changes accurate, secure, and operationally stable? | Post-release defects, severe incidents, test failures, DoD, recovery capability. |
| **Value and feedback** | Can users do what they need and achieve better results? | Task completion rate, qualitative feedback, lower usage errors, intended adoption. |

### 19.1. Example: "Velocity Rises While Product Degrades"

A team climbs from 20 to 30 points/Sprint after dropping integration testing and redefining DoD as "code merged." Post-release defects jump and fixes consume subsequent Sprints.

This cannot be called meaningful velocity improvement. The team **altered its output definition**, broke quality bars, and pushed work into the future.

### 19.2. Example: "Low Velocity Yet Valuable Outcome"

A team drops from 20 to 14 points while prioritizing a critical permission flaw, writing regression tests, and tightening access controls. If the vulnerability is safely closed and user risk drops, looking only at 14 points **understates real contribution**.

### 19.3. Metrics Do Not Manufacture Causality

If velocity rises while bugs fall concurrently, you cannot claim **higher velocity caused fewer bugs**. Work mix, CI improvements, earlier integration, or other factors could explain it. Analyze context and mechanisms.

## 20. Harm From Turning Velocity Into a Ranking KPI

Velocity easily warps when turned into a **reward/punishment quota**.

### Metric Pressure Feedback Loop

~~~mermaid
flowchart TD
    A["Impose mandatory point quotas / team rankings"] --> B["Pressure to beautify numbers"]
    B --> C["Inflate estimates or splinter tickets"]
    B --> D["Cut testing / defer hard work to next Sprint"]
    C --> E["Reported velocity rises"]
    D --> E
    E --> F["Stakeholders assume capability rose"]
    F --> A
    D --> G["Bugs, rework, and tech debt rise"]
    G --> H["Value-delivery capability drops"]
~~~

This is a **behavioral risk**, not claiming every measured team cheats. Yet when a number becomes the target, how teams **define, estimate, and slice work** shifts to hit numbers without adding value.

### Common Misuses

| Misuse | What can happen | Alternative |
| --- | --- | --- |
| **Comparing velocity across teams.** | Scales and DoDs differ; unfair judgments. | Evaluate each team's outcomes, quality, and delivery in context. |
| **Using points as personal KPIs.** | Hides pairing/help, hoards easy tasks, inflates points. | Contextual performance feedback on contributions, behaviors, and results. |
| **Mandating velocity rise every Sprint.** | Estimate inflation or DoD erosion. | Monitor stability, bottlenecks, and value creation. |
| **Treating points as absolute productivity.** | Mistakes points for hours or physical output. | Annotate local units and forecasting purpose. |
| **Crediting "80% Done" PBIs.** | Fake progress; blurs completion criteria. | Count Done only at DoD under consistent policy. |
| **Raising estimates after Done.** | Rewrites history to hit targets. | Log uncertainty lessons to refine future estimates. |
| **Summing extra points per task inside a PBI.** | Double-counts work toward one result. | Define counting level and eliminate double counting. |
| **Evaluating Scrum Master by rising velocity.** | Rewards gaming numbers over Scrum effectiveness. | Inspect impediment removal, transparency, and team outcomes. |
| **Treating velocity as a deadline.** | Pressures teams into committing unverified scope. | Forecast with assumptions and prioritize scope options. |
| **Using points alone to project payroll/costs.** | Assigns baseless money/hour conversions. | Budget from capacity, time, risk, and real contracts. |

### Questions That Shift the Conversation

Instead of asking **"Why did the team only do 15 points?"**, ask:

> "Which valuable slices met DoD? Which items are blocked? What did the team learn? How should we adjust plans and collaboration so users get value sooner and more safely?"

## 21. When Should You Skip Story Points and Velocity?

Sometimes **estimation overhead outweighs benefit**:

- Small, fairly uniform work items where throughput/cycle time already forecast well.
- Continuous-flow work hard to Sprint-box yet governed by a clear Definition of Workflow.
- Newer teams turning points into endless debates that teach nothing new.
- Mostly incident/maintenance work with high uncertainty and fast-shifting scope.
- Stakeholders pressuring velocity, distorting the data.
- Teams unable to keep steady scales, or restructuring needing a fresh baseline.

### 21.1. No-Estimates Does Not Mean No Forecasting

A team can drop points and still:

1. Slice work small enough with clear DoD.
2. Track Started, Done, cycle time, WIP, and blocked time.
3. Use historical throughput for comparable work types.
4. Discuss scope, risks, dependencies, and capacity.
5. Refresh forecasts as new data arrives.

**Skipping story points** differs completely from **not knowing what you are doing or when results might arrive**.

### 21.2. Flow Metrics Can Also Be Gamed

Rewarding solely on throughput encourages splintering tickets to inflate Done counts. Rewarding solely on cycle time encourages delaying clicking Started. Thus every metric needs **explicit definitions, transparency, and pairing with quality/outcomes**.

## 22. Using Velocity in Sprint Planning Without Harming the Sprint Goal

A pragmatic approach keeping Sprint Planning from turning into an arithmetic exam:

1. **Review Product Goal and candidate Sprint Goal.** Why do these outcomes matter to users?
2. **Review ordered Product Backlog.** PO clarifies PBIs needed for the goal.
3. **Review team's completed history.** Recent velocity, work types, bottlenecks, and uncertainty.
4. **Check upcoming Sprint capacity.** Leave, on-call, dependencies, ops duties, and quality work.
5. **Clarify and split oversized PBIs.** Avoid pulling unverifiable work.
6. **Developers select feasible PBIs** toward the Sprint Goal.
7. **Plan** testing, integration, DoD, and dependency handling.
8. **Inspect and adapt inside the Sprint** as new info emerges, never treating point totals as rigid.

### Illustrative Dialogue

**Product Owner:** "The goal is learners reopening in-progress lessons. I'd like V1 and V2 soon for next week's pilot feedback."

**Developer A:** "History runs ~20 points/Sprint, though two people cover incidents. V3 carries big sync risk; I suggest holding off on pulling V3 right now."

**Developer B:** "V1 is clarified with permissions, errors, and tests. We can finish V1/V2 plus the submission-error bug, then see if capacity allows another slice."

**Scrum Master:** "Review is a bottleneck; let's agree on helping close near-Done PRs before pulling new items."

**PO:** "Agreed on prioritizing a usable 'Continue Learning' goal. If incidents hit, we'll review impact early and adjust scope transparently."

Nobody had to declare "We commit to exactly 20 points." The conversation uses **velocity as a signal**, while deciding on **goals, quality, capacity, and risk**.

## 23. Edge Cases to Watch When Reading Velocity

### 23.1. Large PBIs Finishing After Multiple Sprints

If a 13-point PBI starts in S1 and meets DoD in S3, strict Done-only rules log zero for S1/S2 and 13 in S3. Velocity bounces even though work progressed steadily across Sprints.

**Improvement:** slice smaller valuable increments and inspect cycle time/WIP rather than awarding partial completion points.

### 23.2. New Teams Without History

No reliable data exists to average velocity. Use small slices, capacity awareness, explicit assumptions, and the first few Sprints to gather baselines. **Never borrow another team's velocity** to pressure a new team.

### 23.3. Staffing or Key-Skill Changes

If the sole infrastructure expert takes extended leave, past history no longer reflects dependency resolution speed. Forecast cautiously, share knowledge, and address bottlenecks; **never scale points linearly by headcount**.

### 23.4. Raising the Definition of Done

Adding mandatory security tests or tighter quality bars can temporarily dip velocity. Never treat user protection as "lost productivity" and strip checks to lift points. Annotate the DoD upgrade and inspect overall quality/flow.

### 23.5. Changing Sprint Length

One-week and two-week Sprints **do not share the same window**. Never compare absolute points as equal conditions; segment history or adjust models with explicit assumptions. Even then, **simply doubling one-week points into two-week expectations** does not guarantee accurate forecasts.

### 23.6. Multiple Teams on One Product

Each team can maintain internal points for planning. Across multiple Scrum Teams sharing one product, maintain one Product Goal, Product Backlog, Product Owner, and shared DoD per Scrum; **there is no need to unify story points** to manage value. Cross-team forecasting requires managing dependencies, scope, and system metrics rather than summing mismatched point scales.

### 23.7. Severe Defects or Incidents

Incidents can endanger the Sprint Goal. Log transparently, respond under proper authority and policy, and check forecast impact. Critical risk mitigation **never becomes valueless just because it lacked story points**.

## 24. Non-Misleading Velocity Report Template

~~~text
TEAM / PRODUCT:
  Data-owning team; audience and forecasting purpose.

MEASUREMENT WINDOW:
  Which Sprints, duration, start/end dates.

CONVENTIONS:
  Team-estimated points, counted PBI scope, Done per DoD only.
  Any changes to scale/DoD/counting rules since prior period?

HISTORICAL DATA:
  S1=18, S2=22, S3=20, S4=24, S5=16.
  Mean=20; median=20; observed range=16–24.

CONTEXT:
  Leave, urgent work, dependencies, test environments, large PBIs.

SPRINT GOAL AND VALUE:
  Prioritized user outcome; Increments meeting DoD.

CURRENT FORECAST:
  Candidate scope, assumptions, uncertainty, slicing or scope-cut options.
  Never frame as an absolute commitment or point KPI.

COMPLEMENTARY METRICS:
  WIP, cycle time, blocked time, defects/incidents, user feedback.

WHAT WE LEARNED:
  What shifted forecasts? Which impediments were cleared?

NEXT ACTIONS:
  Adjust backlog, testing, slicing, flow policies, or forecast.
~~~

### 24.1. Concise Stakeholder Summary Example

> "The team uses points as an internal relative scale. Our last five Sprints finished 16–24 points, averaging 20. Next Sprint has lower capacity and one PBI carries integration risk; we will prioritize the 'Continue Learning' slice reaching DoD and update forecasts after integration testing. These numbers are not used to compare teams or evaluate individuals. We also monitor defects, cycle time, and learner feedback to verify whether delivery genuinely helps."

## 25. Practice Exercise: Computing Velocity and Conditional Forecasting

A Scrum team building a **study-advising booking** product runs two-week Sprints using relative story points. DoD requires double-booking prevention tests, access permissions, error handling, and integration.

Data from five past Sprints:

| Sprint | Done PBIs (points) | Unfinished PBIs | Notes |
| --- | --- | --- | --- |
| **S1** | 5 + 3 + 8 | 5 | Normal pace. |
| **S2** | 8 + 5 + 3 + 2 | 8 | One PR awaited review. |
| **S3** | 5 + 8 + 5 + 3 | 13 | Found dependency with calendar system. |
| **S4** | 8 + 5 + 8 | 3 | One production bug required fixing. |
| **S5** | 3 + 5 + 5 + 2 | 8 | One member on leave; slow integration tests. |

Candidate PBIs for Sprint S6:

| PBI | Internal points | Scope |
| --- | ---: | --- |
| **A** | 5 | Learner views permitted available time slots. |
| **B** | 8 | Books valid slot and prevents concurrent double-booking. |
| **C** | 3 | Shows clear error if slot was already taken. |
| **D** | 5 | Sends confirmation after successful booking. |
| **E** | 8 | Syncs calendar with external system lacking finalized contract. |

In S6 two people have partial leave; PBI E depends on a partner. The Product Owner wants learners to **book one valid slot and see clear confirmation** to pilot with a small class.

### Questions

1. Compute velocity for S1–S5, excluding unfinished PBIs.
2. Compute mean, median, and observed range. Should that range be called a 90% confidence interval?
3. Summing A–E gives how many points? Should all be pulled merely because it's near historical average?
4. Write a meaningful Sprint Goal for S6 and propose candidate scope.
5. Which mandatory quality criteria apply to PBI B right in the initial slice?
6. PBI E lacks an external contract. What should happen before locking an estimate?
7. S6 finishes A, B, and C; D misses DoD. What is velocity? Can "D 90% × 5 points" be counted?
8. S6 encounters an unpointed data-safety incident. How should velocity be interpreted?
9. A stakeholder demands S7 hit 30 points because "strong teams grow steadily." How do you respond?
10. If switching from velocity to throughput, what definitions/data must be added?
11. Propose two flow metrics, two quality guardrails, and one product outcome.
12. Write a two-to-three sentence forecast for stakeholders stating assumptions and uncertainty.

## 26. Reference Solution Guide

### 26.1. Computing Done Points

- **S1:** 5 + 3 + 8 = **16**.
- **S2:** 8 + 5 + 3 + 2 = **18**.
- **S3:** 5 + 8 + 5 + 3 = **21**.
- **S4:** 8 + 5 + 8 = **21**.
- **S5:** 3 + 5 + 5 + 2 = **15**.

Sum:

\[
16+18+21+21+15=91
\]

Mean:

\[
\bar{V}=\frac{91}{5}=18{,}2\ \text{points/Sprint}
\]

Sorted: **15, 16, 18, 21, 21**, so **median is 18**, **observed range 15–21**.

Never call 15–21 a **90% confidence interval**. It is merely the min/max across five observations under varying contexts.

### 26.2. Total Scope and Sprint Goal

A–E sum:

\[
5+8+3+5+8=29\ \text{points}
\]

29 points is **much higher** than the five-Sprint average of 18.2. With leave and external dependencies, pulling all into the Sprint as a commitment is unreasonable.

**Candidate Sprint Goal:**

> "Learners can pick a permitted slot, book without double-booking, and receive clear booking feedback so we can pilot the end-to-end flow with one student class."

PBIs **A (5), B (8), C (3)** = **16 points** can form an end-to-end slice assuming data and system rules are clear enough. Developers must still re-assess real risk; no rigid rule guarantees 16 will finish.

PBI D can be considered if capacity/priority allow, while E should clarify contracts and value before entering.

### 26.3. Non-Negotiable Quality for B

- Never create two conflicting bookings under concurrent requests.
- Enforce permissions on slots and booking details.
- Preserve data and transaction integrity.
- Handle errors and retries safely without false success messages.
- Cover critical edge cases and integration tests per DoD.

Never split "concurrency checks" into a later story if valid booking **must prevent duplicates from day one**.

### 26.4. Uncertainty in E

PBI E lacks an external contract. The team can:

- Request docs and clarify data boundaries, errors, permissions, SLA/dependencies.
- Run a timeboxed integration spike to cut uncertainty.
- Split an independently verifiable first slice.
- Present forecasts with assumptions and fallback plans independent of E.

Avoid slapping on a huge point number and pretending risks are solved.

### 26.5. Actual S6

If A, B, C meet DoD and D misses Done, per convention:

\[
V_{S6}=5+8+3=16\ \text{points}
\]

**Do not** credit 4.5 points for D being "90% done," nor add points for internal tasks. If a critical incident consumed capacity, communicate remediation value and Sprint Goal impact transparently; velocity does not capture the Sprint's full value.

### 26.6. Answering the "30 Points Quota" Demand

> "Points are an internal relative scale, not absolute productivity. Over the last five Sprints we completed 15–21 points, averaging 18.2 under differing conditions. Forcing a 30-point quota won't raise capacity automatically and risks incentivizing lower DoD or inflated estimates. We suggest focusing on a safe booking Increment, watching blockers, quality, and learner feedback, and updating forecasts as more data arrives."

### 26.7. Throughput, Flow, and Outcomes

If using throughput, align on **PBI units**, Started/Done points, split/merge policies, and work types; watch Done PBIs, WIP, and cycle time, especially if PBI sizes vary widely.

Suggested signals:

- **Flow:** cycle time Started to Done, blocked time waiting on review/external systems.
- **Quality:** illegal duplicate bookings, unauthorized data-access incidents, or confirmation errors.
- **Outcome:** share of learners completing one valid advising booking in clearly defined pilot/live flows.

### 26.8. Sample Forecast

> "The team averages 18.2 points/Sprint across five Sprints, observed range 15–21, not a guaranteed probability interval. Given S6 leave and E's external contract dependency, Developers will focus on finishing the A–B–C slice first; D/E will be weighed by capacity and new info. We will uphold double-booking tests, permissions, and DoD, updating scope after integration results and learner feedback."

## 27. Knowledge Self-Check

**Q1.** What is velocity when a team uses story points?

**Answer:** Sum of points of PBIs meeting DoD in a Sprint under a consistent convention, used as an internal historical signal for forecasting and learning.

**Q2.** Can Team A = 40 and Team B = 20 prove A is twice as productive?

**Answer:** No. Story points share no common unit across teams; scope, estimation scales, DoD, and contexts can differ.

**Q3.** An 8-point PBI is 90% coded yet lacks DoD testing. Should 7.2 points be credited?

**Answer:** No under Done-only rules. Finish it, or split a DoD-ready valuable slice and record transparently under revised scope without double counting.

**Q4.** Does the Scrum Guide mandate story points or velocity?

**Answer:** No. They are optional techniques aiding estimation and forecasting.

**Q5.** Why should Planning Poker hear from high/low estimators?

**Answer:** Differences expose hidden assumptions on scope, risk, or DoD; sharing helps the team understand the PBI rather than just picking a number.

**Q6.** If a team usually hits 20 points/Sprint, is 20 a commitment next Sprint?

**Answer:** No. It is a historical observation; capacity, PBIs, dependencies, and risks vary. Sprint Goal and DoD stay central.

**Q7.** Velocity drops when fixing an urgent permission bug. Did the team necessarily underperform?

**Answer:** No. Consider user-protection value, unpointed work, quality, and impact on other items.

**Q8.** Are average 20 and range 16–24 over five Sprints a 90% prediction interval?

**Answer:** No. Purely descriptive stats from five observations; no proven probability level.

**Q9.** Do story points and hours share a universal conversion?

**Answer:** No. Points are a local relative scale by team convention, not hours or person-days.

**Q10.** When might throughput fit better than velocity?

**Answer:** When items are sliced relatively uniformly, Definition of Workflow is clear, Started/Done data is reliable, and flow forecasting matters more than point debates.

**Q11.** Why view cycle time and WIP alongside velocity?

**Answer:** Velocity hides queues and work age. Cycle time/WIP reveal bottlenecks and why items stay unfinished.

**Q12.** Raising velocity by skipping integration tests—is that Agile improvement?

**Answer:** No. Weakening DoD to boost points destroys quality and breaks fair comparability; protect usable Increments.

**Q13.** Should the Product Owner order the Product Backlog by velocity instead of value?

**Answer:** No. Velocity informs feasibility forecasts; backlog ordering rests on Product Goal, value, risk, dependencies, and real feedback.

**Q14.** Without velocity history, what should a new team do?

**Answer:** Slice small, discuss assumptions/capacity, deliver Increments, and gather their own data; never borrow another team's points as a productivity benchmark.

**Q15.** Can a Kanban team without Sprints or points forecast?

**Answer:** Yes. Using throughput, cycle time, WIP, SLE, plus explicit work-type and capacity assumptions for conditional forecasts.

## 28. Checklist for Responsible Use of Velocity

### Before Estimating

- [ ] Know which **decision question** needs an estimate; never estimate just to fill reports.
- [ ] Product Backlog Item ties to clear user behavior or outcome.
- [ ] Acceptance criteria suffice for scope discussion, covering key errors/risks.
- [ ] DoD and quality criteria are explicit; estimates do not count coding hours alone.
- [ ] Appropriate reference stories and shared internal point scale exist.
- [ ] If PBI is too big/uncertain, slicing or a spike was considered.
- [ ] Everyone can voice differing assumptions without rank pressure.

### When Recording Velocity

- [ ] Count only PBIs genuinely meeting Done per convention and DoD.
- [ ] Never log partial points for "almost finished" work.
- [ ] Never double-count tasks or split/merged PBIs.
- [ ] Annotate shifts in point scale, team makeup, DoD, and Sprint length.
- [ ] Urgent work, defects, and technical improvements remain visible rather than erased for lacking points.
- [ ] Never compare points across teams or individuals.

### When Forecasting

- [ ] Use **multiple Sprints**, viewing distribution and outliers, not just peak Sprint.
- [ ] State capacity, leave, dependencies, and upcoming work types.
- [ ] Keep calculation assumptions explicit and disclose uncertainty.
- [ ] Never claim statistical confidence levels from a few observations.
- [ ] Consider trimming scope or shipping one valuable slice rather than forcing all scope.
- [ ] Sprint Goal and Product Goal stay more important than point targets.

### When Evaluating Improvement

- [ ] Inspect throughput, cycle time, WIP, and blocked time too.
- [ ] Check post-release defects, security, and Increment quality.
- [ ] Gather feedback on user behavior/outcomes, not output alone.
- [ ] Never lower DoD or inflate estimates to lift velocity.
- [ ] Use data to help teams clear impediments, never building productivity leaderboards.
- [ ] Update forecasts, backlog, and practices as new info arrives.

Checklists are conversation aids, not mandatory approval gates for every tiny estimate. **The goal is helping teams decide and learn better.**

## 29. Key Takeaways

- **Velocity tracks internally estimated work meeting DoD**, typically per Sprint; it measures neither individual productivity nor product value.
- **Scrum does not require story points or velocity.** Teams pick estimation techniques only when they aid practical decisions.
- **Points are relative and team-contextual.** Never compare velocity across teams or auto-convert points to hours.
- **Estimation surfaces uncertainty and informs choices.** Planning Poker shines when exposing differing assumptions, not hunting for one "exact truth."
- **Slice vertically before chasing sharper estimates.** Small, usable PBIs with clear DoD cut risk and accelerate feedback.
- **Velocity counts only genuinely Done work under steady policy.** Never award partial percentages, double-count, or retroactively pad points to hit KPIs.
- **Use multi-Sprint series and context**, never turning peak velocity into a mandatory floor. Past ranges are not probabilistic confidence intervals.
- **Forecasts are conditional projections** grounded in scope, capacity, data, dependencies, and risks; never turn them into rigid deadlines or commitments for every ticket.
- **When facing real deadlines, negotiate scope and value order**, never cutting tests, permissions, or Done standards to chase points.
- **Velocity needs flow metrics, quality, and outcomes alongside.** Throughput, cycle time, WIP, and work item age reveal bottlenecks point totals hide.
- **No-estimates teams can still forecast** using flow data and clear policies; skip points if their cost exceeds benefit.
- **Measurement is a tool for learning and system improvement**, never a quota forcing people to game numbers.

Whenever using velocity, ask: **"Is this number helping our team make better choices about value, quality, and completion capability—or forcing everyone to defend a point quota?"** Treated as a bounded historical signal alongside small vertical slices, early feedback, and flow improvement, velocity supports more honest forecasts and more sustainable adaptive software development.

# Planning Based on Realistic Capacity and Available Data

A software development team can build a very detailed plan and still miss deadlines repeatedly. The reason is not necessarily lack of effort: the team may have counted **every workday as a day for new features**, underestimated support and bug fixing, used a single estimate for highly uncertain work, or treated the pace of one favorable Sprint as permanently sustainable.

In **Agile**, planning is an ongoing activity to pick the next valuable step, align stakeholders, and respond to what was just learned. A good plan relies on **clear goals, genuinely available capacity, observed data, risks, and open assumptions**. Plans can adapt as evidence changes, while standards for quality, safety, and mandatory commitments must still be respected.

This lesson belongs to the **Adaptive Planning** chapter of the **AGILE_DEVELOPMENT** module, where learners practice early feedback, incremental value delivery, and continuous improvement. This planning approach connects directly to user stories, the Product Backlog, Scrum, Kanban, XP, and workflow metrics. The focus is not finding an exact forecasting formula; it is **making useful decisions with appropriate levels of certainty**.

## 1. What Questions Should an Adaptive Plan Answer?

A useful plan clarifies:

1. **Why do this?** Which user or business outcome is currently prioritized?
2. **What to do next?** Which backlog items bring the greatest value or reduce the biggest risks?
3. **Who can do it and with how much capacity?** What is the reality of member availability, skills, support work, dependencies, and actual working time?
4. **What evidence supports the forecast?** How many similar items has the team finished before, how long did they take, and where do delays usually occur?
5. **What is unknown?** Which items are still too large, which technologies are unverified, and which commitments sit outside the team's control?
6. **When do we revisit?** Which events, metrics, or feedback will trigger reordering, rescoping, or shifting timelines?

These questions avoid two extremes: rigid plans unchanged despite shifting reality, and directionless work picking only the latest request.

### Plans Have Multiple Levels of Detail

| Plan Level | Purpose | Information That Must Be Reliable | Adaptability |
| --- | --- | --- | --- |
| **Product direction** | Choose long-term outcomes, major priorities, and constraints | Product Goal, needs, budget, and mandatory dates | Revisited when strategy or market evidence changes |
| **Roadmap / release plan** | Align value milestones, dependencies, and stakeholders | Minimum scope, recent capability, risks, and uncertainty | Adjust sequence or options to protect key outcomes |
| **Sprint plan** if using Scrum | Define Sprint Goal, selected Product Backlog Items, and execution plan | Sufficiently understood work, feasibility in Sprint, Definition of Done | Developers adapt plan as they learn, without endangering Sprint Goal |
| **Flow-based plan** if using Kanban | Pull work when capacity opens, keeping WIP within limits | Pull policies, work item age, throughput, and bottlenecks | Adjusted continuously based on workflow |
| **Daily coordination** | Spot impediments, help each other finish, and adapt work | True status, waiting dependencies, and emerging risks | Frequent; not re-committing per-person finish dates |

**The further out the horizon, the less detail is usually appropriate**, because many needs and solutions remain hypotheses. A mandatory milestone may stay fixed, yet the team still chooses feasible scope and makes consequences transparent.

## 2. Distinguishing Capacity, Workload, and Completion Rate

The concepts below are related but not interchangeable:

| Term | Pragmatic Definition | Example | Do Not Misinterpret As |
| --- | --- | --- | --- |
| **Available capacity** | Portion of time and capability genuinely available for planned work in a period | Person-days left after leave, support, and other obligations | Total calendar days of the whole team |
| **Demand / workload** | All items needing handling, with size, urgency, and skill needs | New stories, production bugs, support, security, maintenance | Only the features the Product Owner wants to add |
| **Velocity** | Total relative estimation units completed in a Sprint per the same team's convention | Team finishes 18 points in a Sprint | Hours worked or productivity to compare across teams |
| **Throughput** | Number of work items completed per time unit under a consistent definition | 5 items meeting Done criteria in one week | Business value or number of large features delivered |
| **Cycle time** | Time an item takes from starting work to completion per measurement policy | A story takes 6 days from entering In Progress to Done | Hours an individual spent typing code |
| **Lead time** | Time from an identified request/order milestone to an agreed completion/delivery milestone | 14 days from request acceptance to delivery | A metric with an identical starting point across all teams |
| **Work item age** | Time an in-progress, unfinished item has existed so far | Story active for 9 days and still waiting on testing | Cycle time of a finished item |
| **WIP** (*work in progress*) | Number of items started but not yet finished | 7 items across In Progress / Testing states | Higher busyness is better |

For example, four people can work full hours yet produce **low throughput** if many items wait on approvals and integration. Conversely, a week finishing many small items is not necessarily more valuable than a week resolving a severe data incident.

A plan must combine **input capacity** with **evidence of actually completed work**, while understanding user outcomes rather than merely counting activities.

## 3. What Data Should Be Gathered Before Planning?

Teams do not need a complex analytics system to begin. What matters most is **data close enough to current context, consistently defined, and used with appropriate confidence**.

### 3.1. Four Foundational Data Groups

| Data Group | What to Collect | Planning Value |
| --- | --- | --- |
| **Capacity** | Available members and skills, leave, operations, support, training, coordination duties | Know how much work the team can accept while preserving quality |
| **Completion history** | PBIs completed per Sprint; weekly throughput; cycle time and work item age | Forecast from evidence rather than gut feel |
| **Quality and interruptions** | Urgent bugs, rework, incidents, wait times for review, testing, deploy, or partners | See effort that is commonly forgotten |
| **Demand and risk** | Product Goal, ordered backlog, item sizes, dependencies, hard deadlines, unverified assumptions | Know what goes first and the forecast's uncertainty |

Never assume an eight-hour workday means eight hours for building new features. User conversations, reviews, testing, helping teammates, and incident response all add value and consume real capacity.

### 3.2. Checking Data Quality Before Using It

Ask:

- **Are start and end points consistent?** If last Sprint counted Done at code-complete while this Sprint requires integration and testing, the two throughput numbers are not directly comparable.
- **Are items comparable?** Changing a button label and rewriting an authorization flow differ in size and risk; counting them identically requires caution.
- **Has the context changed?** Changes in team makeup, tech stack, quality bars, review process, or product type can make older data unrepresentative.
- **Is interrupt work missing?** If support work goes unrecorded, forecasts built solely from new stories will routinely be overly optimistic.
- **Is data distorted by quotas?** When success is measured by closed story count, teams may artificially split work or close items before testing.
- **Is the observation sample large enough?** One favorable Sprint or week cannot represent all future capability.

If answers are unclear, **note that as a limit of the forecast** and improve how data is captured. Never turn raw data into "certain proof" merely because it sits in a table.

## 4. Calculating Realistic Capacity for a Period

Imagine a team of **4 people** and a Sprint of **10 working days**. Theoretical calendar person-days are:

\[
4\ \text{people} \times 10\ \text{working days} = 40\ \text{person-days}.
\]

However, the team knows in advance this Sprint has leave, support shifts, and coordination activities. The table below shows **illustrative figures, not standard ratios for Agile teams**.

| Item | Person-Days | Explanation |
| --- | ---: | --- |
| Total calendar person-days | 40 | 4 people × 10 days |
| Known leave and absences | −5 | Subtract only days actually falling in the Sprint |
| Support rotation, operations, and fixed duties | −7 | Known time unavailable for feature plans |
| Expected coordination, meetings, and training | −6 | Do not double-count against items already subtracted |
| **Initial allocatable capacity** | **22** | 40 − 5 − 7 − 6 |

The figure **22 person-days** is an estimate of available time for selected work; **it does not mean the team will finish exactly 22 story points or 22 PBIs**. Building, reviewing, testing, and fixing defects for selected items must all fit inside that capacity.

If history shows unannounced incidents still occur regularly, the team should account for **variability**: for illustration, holding back part of capacity unallocated for emergent work. There is no fixed "buffer" percentage for every team; reserve levels depend on data and the cost of missing deadlines.

### 4.1. Common Mistakes When Calculating Capacity

1. **Double-counting or omitting work:** Review meetings counted under coordination get subtracted again under support; or on-call work goes uncounted anywhere.
2. **Assuming everyone is fully interchangeable:** Three idle teammates cannot automatically cover the sole specialist on leave if work requires specific permissions or expertise.
3. **Ignoring dependency waits:** The team may have person-days available yet be unable to integrate while a partner API is unready.
4. **Packing 100% of time:** Started work can hit bugs, require learning new tech, or uncover test issues. A packed plan leaves no room to react.
5. **Using capacity to pressure higher velocity:** Capacity reflects availability; velocity is historical output under the team's measurement convention. They do not convert linearly.

Capacity is most useful as a **feasibility check for near-term plans**. Completion history and per-item risks remain essential to judge whether planned volume is reasonable.

## 5. Using Velocity When Working in Sprints

A Scrum team may estimate Product Backlog Items with **story points** and observe points completed per Sprint. Story points express **that specific team's** relative estimation convention, typically reflecting size, complexity, or uncertainty; they are neither a universal time unit nor a mandatory Scrum component.

Suppose the last four Sprints had the same length, same Done rules, and relatively stable context, yielding **illustrative** results:

| Sprint | Points Completed & Meeting DoD |
| --- | ---: |
| 1 | 17 |
| 2 | 22 |
| 3 | 19 |
| 4 | 20 |
| **Average** | **19.5** |

In this example:

\[
\text{Average velocity} = (17+22+19+20)/4 = 19{,}5.
\]

**19.5 points is not a commitment that the next Sprint will deliver 19.5 points.** It is only reference data for planning, with historical variation from 17 to 22 points. If the next Sprint has more absences, new research, or heavy technical debt, expectations should be lowered or risks made explicit.

### Responsible Use of Velocity

- Prioritize the **Sprint Goal** and the Product Backlog Items truly needed to meet it, rather than "filling up to the points."
- Developers consider next-Sprint capacity, in-progress work, PBI understanding, and prior Sprint outcomes before selecting work.
- Count only work **meeting the agreed Definition of Done**; never award points for finishing a single technical layer without a complete Increment.
- Use multi-Sprint variation to discuss delivery capability; never treat the highest peak as a quota to beat.
- If team composition, estimation style, or Done criteria change significantly, **reset how data is interpreted** instead of mixing incompatible metrics.
- Never use velocity or story points to rank individuals or compare productivity across teams.

### Do Not Mechanically Convert Story Points to Hours

If a team completed 20 points with 40 calendar person-days, you cannot conclude "1 point = 2 person-days" and calculate all future items with that formula. Points are relative units across differing skills and risks; calendar days are not execution capacity either. Forcing conversion can make **both measures meaningless**.

## 6. Forecasting with Throughput and Cycle Time in Workflows

Another team does not use story points and instead tracks items completed per week. Over the past six weeks, **illustrative** numbers are:

| Week | Items Completed Under Same Done Definition |
| --- | ---: |
| 1 | 4 |
| 2 | 6 |
| 3 | 5 |
| 4 | 3 |
| 5 | 7 |
| 6 | 5 |
| **Total** | **30** |
| **Weekly average** | **5** |

If the backlog has **12 relatively similar items** clarified enough and not yet started, simple division:

\[
12/5 = 2{,}4\ \text{weeks}
\]

is only a **reference check on work scale**, not a promise to finish in 2.4 weeks. The data shows throughput ranged from **3 to 7 items/week**; new items may be bigger, trigger defects, face dependencies, and sit in queues. If items are still too large or mix disparate work types, clarify/split them before using item counts for forecasting.

### 6.1. Why Looking Only at Averages Often Falls Short

Two teams averaging 5 items/week can have very different variability:

- Team A completes nearly 5 items every single week.
- Team B completes 1 item one week and 9 items another.

Same average, yet different ability to promise short-term milestones and different stakeholder risk. Inspect **historical distribution, outlier weeks, work types, and bottlenecks**, not just a single average.

### 6.2. Cycle Time Answers a Different Question

Throughput reflects completion rate across many items; **cycle time** reflects how long an item waits once started until Done. Example:

| Completed Item | Illustrative Cycle Time |
| --- | ---: |
| Fix confirmation status | 3 days |
| View registration calendar | 5 days |
| Handle cancellation request | 6 days |
| Modify integration API | 12 days |
| Fix post-release data bug | 4 days |

Looking at these five points alone, the team can note "API integration took longer than most other items in the sample." It is not enough evidence to conclude every future API takes 12 days or that the team has an 85% probability within some threshold. Building a **Service Level Expectation (SLE)** from cycle time requires enough observations with clear definitions and context, then openly stating the threshold and observed historical rate rather than guessing.

### 6.3. Work Item Age Warns Before Completion

An item's cycle time is known only once it is Done. While active, **work item age** shows how long a work item has existed since starting. If most similar past work finished in 4–7 days, and a current story is at day 11 waiting on review, the team has reason to inspect bottlenecks or dependencies right away.

Do not just add people or start more work; first ask **why the item is waiting**, and whether you can help finish it, lower WIP, or adjust policies.

## 7. Forecasting with Uncertainty Ranges Instead of One Certain Number

Data-based planning must distinguish **an estimate**, **a scenario**, and **a commitment**.

| Phrasing | Meaning | What to Clarify |
| --- | --- | --- |
| "If average throughput holds, 12 equivalent PBIs take roughly 2–3 weeks" | Scale-check estimate | Are PBIs comparable? Are dependencies waiting or work already in flight? |
| "Under favorable conditions, the nearest milestone could be earlier; if integration or defects arise, later" | Scenario | Which conditions produce each scenario? |
| "Goal is releasing a minimum version before event X; extra features can move later" | Bounded commitment | What is the minimum scope and non-negotiable quality requirements? |
| "P85 milestone calculated from simulation of suitable historical data" | Probabilistic forecast when method-backed | Which data, assumptions, calculation method, and validity scope? |

**Never arbitrarily attach "80% sure" or "P85" to a guessed date.** Probabilities carry meaning only when derived from explicit data and methods, under clear assumptions about future similarity.

### 7.1. Scenario-Based Forecasting

From current information, a team can build three qualitative scenarios:

| Scenario | Illustrative Conditions | Decision Approach |
| --- | --- | --- |
| **Favorable** | Dependencies ready; PBIs small; few urgent interrupts | Can pull the next valuable item after reaching DoD |
| **Baseline** | Capacity and work inflow close to representative history | Select priority items around the goal, keeping scope flexibility |
| **Adverse** | Specialist absent, data defect, integration contract change | Protect minimum scope and quality; revisit order, dates, and dependencies |

Scenarios should include **observable triggers**: if the partner API is unavailable by the agreed date, the team activates stub testing in a suitable environment or shifts to independent items; if a security flaw is found, prioritize fixing it before expanding release.

### 7.2. When Is Monte Carlo Simulation Useful?

With many weeks of fairly representative throughput data, a team can sample from the historical distribution to simulate numerous backlog completion paths and estimate probabilistic date ranges. Still, exercise caution:

- The model helps only if **work units, Done rules, and context remain comparable**.
- Major changes in team makeup, product architecture, dependencies, or item sizes weaken historical sampling assumptions.
- A few weeks of data like the table above **are not enough to establish** an accurate risk distribution.
- Simulation outputs should be refreshed with new data and interpreted alongside risks outside historical patterns.

Not every project needs Monte Carlo. When data is sparse, **range forecasts, explicit conditions, and frequent re-checks** beat a single completion date presented as fact.

## 8. Selecting Work by Capacity and Outcomes, Not Just Packing Items

An ordered Product Backlog tells the team **what is worth doing**, while capacity and workflow data tell **what can be done well in the coming period**. Both questions must be addressed together.

### Example: Workshop Registration Backlog

| Candidate Item | Value or Risk | Planning Notes |
| --- | --- | --- |
| Learner registers for open slot and gets reliable status | Core value flow | First slice must include permissions, overbooking prevention, and essential tests |
| Learner views own registrations | Increases transparency, cuts manual support | Can be a relatively small follow-on slice after registration flow |
| Learner self-cancels under valid conditions | Cuts support effort and seat inaccuracies | Requires clarifying policy and concurrency handling |
| Send confirmation or reminder email | Improves clarity and reduces no-shows | Needs accurate registration status and fallback when email service fails |
| Advanced filters and monthly calendar | May improve convenience | Needs stronger evidence users actually need it |
| Error monitoring, alerting, and registration incident handling | Maintains reliability | Essential observability sits inside DoD/slices; general monitoring can be separate |

A team should not pull "basic registration" into a Sprint saying it will add **permission checks and data consistency in the next Sprint** if planning to release to real users. Slicing must preserve **a complete, safe value flow**, not push quality debt into the future.

### 8.1. One Goal, Multiple Paths

Suppose the team sets the goal: **"Learners register themselves for a workshop and know for sure their seat is confirmed."**

This goal can be achieved via a first slice supporting a simple time-slot list and accurate capacity enforcement; it **does not require** a monthly calendar, promo codes, admin dashboards, and all notification channels upfront. The team prioritizes a good-enough solution, then gathers feedback.

This solves capacity constraints by **adjusting optional scope**, rather than forcing overtime or skipping tests.

### 8.2. Planning by Per-Item Confidence Level

| Understanding State | Reasonable Handling |
| --- | --- |
| **Clear goal, small, few dependencies** | Can pull for implementation if capacity and backlog order fit |
| **Understood value but item too large** | Split into vertical slices with acceptance criteria and DoD |
| **User demand unclear** | Build prototype or targeted interviews; define decision to learn |
| **Unclear tech or integration risk** | Timeboxed spike with explicit results to verify |
| **External dependency lacks reliable timing** | Verify conditions, support path, and fallback; surface uncertainty |
| **Urgent security or data issue** | Assess impact, handle per priority/incident policy, update plan openly |

For high-uncertainty items, "locking down ultra-detailed estimates" is rarely best. A small test can produce **information that makes estimates more realistic** before committing heavy resources.

## 9. End-to-End Scenario: Planning Two Sprints for Workshop Features

Assume a cross-functional team of four members working in two-week Sprints in Scrum. Over the last four Sprints, they finished **4, 5, 3, and 4 Product Backlog Items** under the same Definition of Done. This data serves only as a **rough reference**, because PBIs are not strictly equal in size.

Next Sprint, the team has **22 initial available person-days** as in section 4, lower than normal due to leave and support duties. The Product Owner clarified the Product Goal; Developers checked upcoming items, security risks, and integration feasibility.

### 9.1. Choosing the Goal for the First Sprint

**Illustrative Sprint Goal:** Eligible learners can register for an available workshop and receive consistent status.

To progress toward the goal, the team can pick a small, tightly linked set of PBIs:

1. Display a list of valid workshops with real remaining seats.
2. Register a seat with permission checks, capacity limits, and clear success/failure feedback.
3. Establish minimum required error observability and tests for the opened flow.

Do not treat these as **three independent pieces to glue together at the end**. Components must integrate into an end-to-end slice meeting DoD; the team can split PBIs further if that enables earlier value validation. Exact scope must be decided by Developers in Sprint Planning based on real capacity and understanding.

### 9.2. Options for the Next Sprint

Only after the first Sprint will the team have data on bugs, user interactions, and remaining work. If results are positive, the next Sprint Goal might be: **"Learners view and self-cancel registrations per policy."** If data-loss risks appear, the plan must prioritize root-cause fixes before adding features.

Sketching two Sprints ahead helps **see dependencies and align expectations**, without turning the second Sprint's list into a fixed commitment. Once the first Sprint ends, the team updates data, backlog, and risks, then replans.

### 9.3. A Transparent Planning Brief

> **Near-term goal:** Deliver a verifiable, reliable registration flow. **Capacity:** Next Sprint has 22 available person-days after known obligations; risk of unscheduled support remains. **Data:** Past four Sprints finished 3–5 PBIs each, though sizes varied. **Uncertainties:** Concurrent request handling and seat-status integration. **Decision:** Prioritize safe registration slice; defer advanced filters. **Review checkpoint:** Once concurrency tests and initial build feedback arrive.

Such a message lets stakeholders understand **why scope was selected**, what might change, and what evidence is awaited, rather than merely seeing a green delivery-date table.

## 10. Planning When Deadlines, Scope, or Budget Are Constrained

Not every team has authority to change all variables. Some projects must launch before course start day, meet a regulatory effective date, or stay within budget. Agile remains useful when teams **explicitly state what is fixed and what can adjust**.

| Primary Constraint | Practical Planning Approach | What Must Not Be Traded Away |
| --- | --- | --- |
| **Fixed release date** | Clarify minimum valuable scope, separate mandatory/optional; build small Increments early; track delay signals | Access permissions, data correctness, essential safety checks |
| **Mandatory scope** | Use capacity and historical pace for conditional time/cost ranges; tackle dependencies and risks | Hiding uncertainty to announce an unfounded date |
| **Fixed budget or headcount** | Prioritize value, limit WIP, reduce rework; test small options before big bets | Assuming continuous overtime is a sustainable plan |
| **Many dependencies or approvals** | Make wait milestones, owners, entry/exit criteria, and fallbacks explicit | Marking dependencies "done" before stakeholders confirm |
| **Special quality requirements** | Embed testing, security, ops, and compliance evidence inside items/DoD and release plans | Deferring all verification to a final phase |

### How to Discuss When All Three Factors Are Fixed

If stakeholders demand **fixed date, scope, and budget**, yet work holds high uncertainty, the team must surface trade-offs and limits. You can propose:

- **Option A:** Keep the milestone, deliver safe core flows, defer optional features.
- **Option B:** Keep scope, re-forecast timing based on current capacity and dependencies.
- **Option C:** Validate critical risks first, then re-decide scope or resources with better information.

Adding people does not guarantee proportional schedule compression: new members need onboarding, increase coordination needs, and cannot solve every dependency. If a commitment becomes infeasible with current capacity, the team should **surface it early with evidence and concrete options**, not admit it on the final day.

## 11. How Do Scrum, Kanban, and XP Support Data-Driven Planning?

### 11.1. Scrum: Sprint Goals and Periodic Inspection

In Scrum:

- The Product Owner is accountable for maximizing value and managing an ordered Product Backlog.
- The Scrum Team defines the Sprint Goal during Sprint Planning; Developers select Sprint workload in discussion with the Product Owner and craft the execution plan.
- Developers regularly inspect progress toward the Sprint Goal and adapt the Sprint Backlog.
- Sprint Review inspects the Increment with stakeholders and adapts the Product Backlog; Sprint Retrospective improves how work is done.
- The Sprint Goal focuses attention, while the Definition of Done protects Increment quality.

Velocity and capacity forecasts **can** support Sprint Planning, yet Scrum does not mandate story points or a velocity formula. A Sprint is a cadence for inspection and adaptation, not a promise that all selected PBIs will finish regardless of new data.

### 11.2. Kanban: Managing Workflow as It Actually Happens

Kanban helps teams:

1. Visualize workflow steps and queues.
2. Set suitable **WIP limits** to avoid starting new work while old work remains unfinished.
3. Track throughput, cycle time, work item age, and waiting states.
4. Make pull policies and urgent-item handling explicit.
5. Forecast and improve using workflow data.

For example, if most work waits days for testing, starting more stories will not fix the cause. The team can adjust test capacity, integration style, and item sizing, then observe whether cycle time and stability improve.

### 11.3. XP: Keeping Forecasts from Breaking Under Rework

Extreme Programming (XP) promotes testing, continuous integration, refactoring, simple design, and fast feedback. These technical practices reduce accumulating defects, letting teams build small Increments and adapt plans using real software.

**A plan that moves fast by postponing testing can inflate rework in subsequent Sprints.** Therefore, when measuring completion capability, properly account for the **Definition of Done** and quality—not just newly written code.

### Practices Can Be Combined

A team can use Scrum for Sprint goals and feedback, Kanban flow metrics to expose queues, and XP engineering practices to keep changes safe. Any combination should solve an actual team problem rather than adding ceremonies that bring neither evidence nor value.

## 12. Sources of Plan Drift and How to Respond

| Source of Drift | Signal | Response |
| --- | --- | --- |
| **Using best Sprint as the baseline** | Plans consistently equal or exceed historical maximum | Inspect multiple cycles and variability; adjust to real capacity |
| **Ignoring support and incidents** | Members keep getting pulled off stories, then work overtime | Log work types, allocate response capacity, revisit support policy |
| **Estimating overly large items** | Near Sprint end, work still cannot yield running software | Slice vertically, test risks early, limit WIP |
| **Mixing incompatible data** | Velocity jumps suddenly after changing Done rules | Separate data eras; clarify new measurement rules |
| **Single-person skill bottleneck** | Every item waits on the same specialist | Share knowledge, coordinate early, plan around skill capacity |
| **Constant reprioritization** | Many started-then-abandoned items, rising work item age | Define urgent policies, protect goals, limit active work |
| **External dependencies** | Work stalls even with available teammates | Confirm owners, alignment milestones, and fallbacks |
| **Skipping quality to hold schedule** | Rising defects, heavy rework, risky releases | Uphold DoD; trim optional scope or renegotiate dates |
| **Measuring points/tasks instead of outcomes** | Pretty reports while users still struggle | Add behavioral, defect, and delivered-quality metrics |
| **Treating forecasts as hard promises** | One number repeated without assumptions | Publish ranges, conditions, and forecast update points |
| **Large unexplained buffers** | Capacity held vaguely, hard to prioritize | Use variability history and concrete risks to align reserve levels |
| **Ignoring in-progress work** | Forecasts count only new items, ignoring queued work | Check work item age/WIP; finish open work before starting more |

Adaptive planning is not judged by **every forecast landing on the exact day**. A transparent team may update forecasts often because it uncovered new information; what matters is **evidence-backed forecasting, timely change notices, and improving value delivery**.

## 13. Interpreting Results When Plan and Reality Diverge

When a team delivers less than projected, the first step is not finding who "worked slowly." Analyze:

1. **Were inputs wrong?** Did capacity properly subtract leave, support, meetings, and other duties?
2. **Did workload change?** Did new acceptance criteria, data bugs, security requirements, or dependencies emerge?
3. **Where did workflow wait?** Review, testing, integration, approvals, or user support?
4. **Did quality cause rework?** Did late-found bugs force repeated fixes?
5. **Are units still comparable?** Did the team change DoD, PBI slicing, or roles?
6. **Did the value hypothesis change?** If an item was stopped because feedback showed low value, that may be the right decision.

### Distinguishing Three Different Outcomes

| Outcome | How to Evaluate |
| --- | --- |
| **Missed plan yet learned something crucial** | Can be a useful result if risks are surfaced and direction adjusted |
| **Hit planned PBI count yet quality degraded** | Must not be counted as success merely for hitting volume |
| **Delivered fewer features yet users achieved better outcomes** | Recognize this can be smart prioritization, especially if bugs and rework dropped |

Conclusions must rely on real evidence, not serve as arbitrary excuses to drop commitments. When users or teams depend on milestones, communicate **impacts and next options** clearly.

## 14. Process for Capacity- and Data-Based Planning

### Step 1. Write Target Outcomes and Constraints

Clarify the Product Goal or phase outcome, benefiting users, and non-negotiable rules: policies, quality, security, budget, contracts, key dates. The team's plan must serve the shared goal.

### Step 2. Prepare an Ordered Backlog and Clarify Near-Term Items

Separate core work, optional work, risky work, support, and bugs. Split large PBIs into vertical slices; note assumptions and unclear dependencies. Invest detail proportional to nearness to execution.

### Step 3. Confirm Realistic Capacity

Calculate actual working days, leave, operational duties, support, coordination, and skill availability. Avoid double-counting; list planned work and uncertainty zones explicitly.

### Step 4. Review Recent Completion and Quality Data

Select representative Sprints/weeks with agreed Done criteria; review velocity if using points, or throughput/cycle time/WIP if flow-based. Note incidents, rework, and context shifts.

### Step 5. Select Items Matching Goals and Capacity

Do not pick items just to "hit a volume quota." Prioritize items that create value, cut risk, and can reach DoD. When uncertainty is high, run a small test before locking large scope.

### Step 6. Publish Forecast and Conditions

Present the goal, prioritized scope, capacity level, historical data, risks, and scenarios. Distinguish what is **committed** from what is **projected if conditions hold**.

### Step 7. Execute and Observe Workflow

Lower WIP, help finish items, check defects and dependencies; surface early when changes make the plan infeasible. Protect quality with testing and continuous integration.

### Step 8. Gather Feedback, Revisit Forecasts, and Improve

Evaluate the Increment or experiment results, review workflow metrics, and check user outcomes. Update the backlog, assumptions, scope, and subsequent forecasts. Retrospectives or flow reviews are chances to pick one testable practice improvement.

### Adaptive Planning Loop

~~~mermaid
flowchart TD
    A["Goals and constraints"] --> B["Ordered backlog, near-term clarified"]
    B --> C["Realistic capacity + completion data"]
    C --> D["Select slices and conditional forecast"]
    D --> E["Build, test, and finish to DoD"]
    E --> F["Observe workflow and user outcomes"]
    F --> G{"Did assumptions or context change?"}
    G -->|"Yes"| H["Adjust priorities, scope, or forecast"]
    G -->|"No"| I["Continue goal with new data"]
    H --> B
    I --> C
~~~

The output of each loop is not merely a new plan, but **better understanding of capacity, work, limits, and real value**.

## 15. Short Plan Template for a Sprint or Work Cycle

This template fits when a team needs to document reasoning for stakeholders to review. Do not fill every detailed field if risks and scope are small.

~~~text
PERIOD / SPRINT:
TARGET GOAL:
USERS / EXPECTED VALUE:
NON-NEGOTIABLE CONSTRAINTS:

AVAILABLE CAPACITY:
- Available members / skills:
- Leave / ops rotation / fixed duties:
- Buffer / sources of uncertainty:
- Dependencies that may reduce capacity:

HISTORICAL DATA USED:
- Period and measurement rule:
- Velocity or throughput / cycle time:
- Variability and bottlenecks:
- Differences between history and upcoming period:

PRIORITIZED BACKLOG:
- Slices needed to meet goal:
- Items that can be deferred:
- Quality / security / operational work:
- Assumptions to test early:

FORECAST:
- Conditional scope / timing:
- Baseline and adverse scenarios:
- What is committed; what remains forecast:

VERIFICATION:
- Acceptance criteria / Definition of Done:
- Evidence and reviewers:
- Workflow / user outcome metrics:

REVIEW:
- Signals requiring plan update:
- Timing and owner for communication:
- Decisions after new data arrives:
~~~

Keep this template as a **tool to support conversation and decisions**. Filling every box never replaces dialogue and feedback from working software.

## 16. Applied Exercise: Planning Without Overtime

**Scenario:** A 5-person team is preparing a two-week Sprint to build a learning-progress tracking feature. The team has **illustrative** data:

- Recent Sprints completed **5, 4, 6, 3** PBIs meeting DoD, relatively similar in size yet showing variance.
- One member takes 4 days leave; one member covers support half-time during the Sprint.
- There is a **cross-device progress-loss bug** that must be fixed before expanding features.
- Product Backlog also has proposals: fix progress bug, "Continue learning" button, chart dashboard, leaderboard, study reminder emails, and telemetry for continuation behavior.
- A stakeholder demands the dashboard in this Sprint, though the team does not yet know if it helps learners return.

Plan around these questions:

1. **Capacity:** What extra facts must you ask before knowing Sprint capacity? Why is 5 people × 10 days not capacity for new features?
2. **Data:** What is the four-Sprint average in PBIs? Should the team pull that exact count into the new Sprint knowing someone is on leave and another on support?
3. **Goal:** Which Sprint Goal helps learners practically while staying focused on fixing the data-loss risk?
4. **Priority:** How should the progress-loss bug be weighed against the dashboard? Which item needs testing before full build?
5. **Scope:** Split a slice small enough to help learners find the next lesson while still satisfying required data, authorization, and testing conditions.
6. **Forecast:** How would you tell stakeholders about likely deliverable scope, uncertainties, and review checkpoints?
7. **Feedback:** After the Sprint, if "Continue learning" gets many clicks yet next-lesson completion does not rise, how should the backlog change?

### Suggested Solution Guide

Historical average is:

\[
(5+4+6+3)/4=4{,}5\ \text{PBIs/Sprint}.
\]

This is **not a mandatory target** for the new Sprint: absences, support rotation, complexity, and the bug needing resolution make context different from history. Calculate specific capacity from schedules, skill availability, fixed duties, and remaining risks.

The team can select a goal like **"Learner progress is recorded reliably and learners know the right next lesson to study."** The progress-loss bug directly threatens value and trust, requiring priority based on impact. A small slice for the "Continue learning" button can be built once progress data is accurate, paired with needed behavior telemetry; chart-heavy dashboards and leaderboards should wait for value evidence. Exact work items are selected by Developers during Sprint Planning with the Product Owner, per capacity and Sprint Goal.

If evidence shows learners still stop because the next lesson is too hard, the team should **update hypotheses and the Product Backlog** rather than just tweaking button colors. A responsible forecast states conditions, risks, deferrable parts, and review points.

## 17. Key Takeaways and Self-Check

**Planning based on realistic capacity and available data** means connecting product goals, an ordered backlog, real team capacity, completion evidence, and uncertainty into **an adjustable decision**. Capacity shows available resources; velocity or throughput and cycle time reveal observed completion ability; yet no metric guarantees future results by itself.

Self-check:

1. Why do total calendar person-days not equal backlog capacity in a Sprint?
2. How does velocity differ from throughput, cycle time, and lead time in units and intended use?
3. Why cannot story points convert fixedly to hours or be used to compare teams?
4. If a team's throughput rises while post-release bugs also rise, is the plan truly effective?
5. When having data from only one favorable Sprint, should you publish a completion date at 85% probability? Why or why not?
6. Why inspect work item age and WIP of in-progress items rather than only counting finished items?
7. When a release milestone is fixed yet capacity drops, what should the team negotiate before thinking of cutting testing?
8. How do the Product Backlog, Sprint Goal, and Definition of Done balance priorities, focus, and quality?
9. When new needs or data alter the forecast, what conditions and decisions must be communicated?
10. Give an example where **reducing optional feature scope** delivers value sooner while upholding responsibility to users.

Before locking any plan, ask: **"Which outcome are we committing to, what capacity and data genuinely support this choice, and what signals will prompt us to adjust?"** Good Agile planning does not dodge uncertainty; it makes uncertainty **visible, manageable, and progressively smaller with each product delivery and feedback cycle**.

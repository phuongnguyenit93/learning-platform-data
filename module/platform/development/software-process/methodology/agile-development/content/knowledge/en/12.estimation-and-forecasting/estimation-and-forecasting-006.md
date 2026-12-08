# Estimation and Forecasting: Distinguishing Team Velocity from Productivity and Value Created

A Scrum team just completed 30 story points in a Sprint, up from 20 points the Sprint before. A manager happily concludes: "Productivity jumped 50%, so the product is surely delivering much more value." That conclusion sounds plausible yet **lacks sufficient evidence**. Estimate points may have shifted due to story-splitting habits, completed features might not be used by customers yet, or the previous Sprint spent heavy time handling incidents. In Agile, we must distinguish **completion velocity of estimated work**, **effective working capability**, and **useful outcomes received by users**.

In the **AGILE_DEVELOPMENT** module, teams learn to gather early feedback, deliver software incrementally, and improve continuously using user stories, the Product Backlog, Scrum, Kanban, XP, and workflow metrics. **Velocity** can help a team using story points forecast in the short term, yet it is not a direct measure of human productivity, quality, or product value. To make sound decisions, teams must combine work-completion data with user feedback, quality signals, and delivery context.

This lesson focuses on how to **define, read, use, and avoid abusing velocity**; it also compares velocity against throughput, cycle time, outcomes, and forecasting approaches that explicitly surface uncertainty.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what velocity is, how it is calculated on a team using story points, and when the metric is meaningful.
2. Distinguish **velocity**, **throughput**, **productivity/effectiveness**, **output**, **user outcome**, and **business value**.
3. Calculate velocity from Sprint data and recognize why stories not meeting the Definition of Done are not counted as completed.
4. Explain why story points or velocity must not be used to compare individuals, compare teams, or tie to rewards and penalties.
5. Build forecasts from historical data, work scope, and capacity shifts; express them as **ranges or scenarios** instead of promising a certain date.
6. Select value and quality signals to test whether completing more work actually delivers real benefit.
7. Apply empirical thinking to Scrum planning, Kanban flow, and XP practices to improve sustainable delivery capability.

## 2. Defining Velocity Properly

### 2.1. What Does Velocity Measure?

On a team that **estimates Product Backlog Items in story points**, a Sprint's velocity is typically calculated as:

> **Sprint Velocity = total story points of items completed to the Definition of Done within that Sprint.**

If a team completes three stories estimated at **3**, **5**, and **8** points respectively, Sprint velocity is:

~~~text
Velocity = 3 + 5 + 8 = 16 story points
~~~

Points serve as a **team-agreed relative unit**, not labor hours. Teams may weigh complexity, volume of work, and uncertainty when estimating; the exact considerations should be aligned within the team. Velocity shows **how many points of work met completion standards in a Sprint**, not whether users are satisfied.

**Note on Scrum:** The Scrum Guide does not require story points, velocity, or any specific estimation technique. Velocity is an optional tool commonly used by Scrum teams, not one of Scrum's mandatory accountabilities or artifacts.

### 2.2. Conditions for Velocity Numbers to Be Readable

- **Same team and relatively stable estimation conventions:** when scales or conventions change, mechanical comparison with earlier periods breaks down.
- **Same Sprint length or interpreted per length:** a one-week Sprint cannot sit next to a three-week Sprint as if completion opportunity were identical.
- **Same completion standard:** items count only when meeting the Definition of Done (DoD), not merely when coding finishes.
- **Consistent point scope:** do not arbitrarily add points for unfinished technical tasks or retroactively assign points to emergent work just to boost velocity.
- **Known actual capacity for the period:** leave, operations support, interruptions, or membership shifts cause completed points to fluctuate.
- **Data used for learning and forecasting:** never turn it into a reward/punishment quota, or estimation behavior will distort.

When conditions shift, velocity remains a **historical record**, yet its forecasting power drops. Never rewrite completed points merely to make a chart trend upward.

### 2.3. How Are Unfinished Stories Handled?

Suppose a Sprint has these stories:

| Item | Estimated points | End-of-Sprint status | Points counted in velocity |
| --- | ---: | --- | ---: |
| Register for workshop and receive confirmation | 5 | Meets DoD | 5 |
| View registration status | 3 | Meets DoD | 3 |
| Cancel registration per policy | 8 | In testing, does not meet DoD | 0 |
| Fix date display bug | 2 | Meets DoD | 2 |
| Statistics report | 5 | Coded only, not integrated | 0 |
| **Total** | **23** | | **10** |

**Velocity = 5 + 3 + 2 = 10 points**, not 23. An unfinished 8-point item should not be logged as "70% complete" to add 5.6 points to velocity. If the team splits it into independent slices, each slice must have clear value and DoD; never split artificially just to harvest points.

When the remaining item finishes in the following Sprint, count it strictly under the team's consistent convention at the moment it meets DoD; never double-count points already claimed. If re-estimating remaining work for planning, note the convention shift clearly so time-series data is not misread.

## 3. Velocity, Throughput, Productivity, and Value: Four Distinct Concepts

| Concept | What does it measure or describe? | Appropriate question | What does it not prove on its own? |
| --- | --- | --- | --- |
| **Velocity** | Total relative points of work meeting DoD in a Sprint | "Under this team's own estimation convention, what is completion history?" | Individual productivity, cross-team comparison, customer value |
| **Throughput** | Number of items completed per unit of time, with clear item-type definitions | "In one week, how many items does the team typically finish?" | Difficulty, value per item, quality |
| **Cycle time** | Time from starting work to completion per agreed milestones | "How long is a request taking to move through the workflow?" | Whether the item creates real value |
| **Lead time** | Time from a request-intake milestone until fulfilled per convention | "How long do requesters wait?" | Causes of delay when looking at one number alone |
| **Productivity / effectiveness** | Multidimensional capability to create useful results relative to resources and constraints | "How well, sustainably, and cleanly does the team generate useful outcomes?" | Cannot be replaced by a story-point total |
| **Output** | Software, features, or documentation produced | "What capabilities did the team ship?" | Whether users actually adopt and benefit from them |
| **Outcome** | Change in user behavior, capability, or experience | "Do users complete their task better?" | Long-term business impact in every case |
| **Impact / value** | Meaningful benefit to users, organization, and affected stakeholders | "Is the product advancing key goals?" | Not always measurable immediately or reducible to one number |

These concepts relate to one another, yet **carry no equals sign** between them. Completing 12 tiny cards in a week (throughput 12) does not necessarily create more value than finishing two critical changes that prevent data loss.

### 3.1. Velocity Is Not Typing Speed

Handling a story involves development, testing, review, integration, and meeting DoD. Story points are not "coding hours" and cannot be summed like lines of code. Someone spending time finding critical bugs or helping teammates may finish fewer individual points while enabling the whole team to ship more safely.

### 3.2. Productivity Is Not Simply "Doing More"

"Productivity" is sometimes defined as **output per unit of resource**, yet in software development outputs vary wildly in value, risk, and difficulty. If a team boosts story count while post-release defects spike, rework costs and eroded trust can outweigh any gain.

Evaluating productivity improvements responsibly requires looking at **value and quality of results**, maintenance cost, stability, adaptability, and sustainable team health—things hard to compress into one single score.

### 3.3. Value Is Not Built Into Story Points

A 13-point story may build a feature few people use; a 2-point story fixing a confusing error message may drastically cut support calls. Story points estimate work **for planning purposes**, not "value points" received by customers.

## 4. Numerical Example: Different Velocity Does Not Mean Proportional Value

Consider a hypothetical workshop-registration app. Two consecutive Sprints by **the same team** produce this data:

| Criterion | Sprint A | Sprint B |
| --- | ---: | ---: |
| Velocity | 24 points | 16 points |
| Main completed work | Multiple UI components and internal reports | Fixed registration statuses and prevented duplicate confirmations |
| Share of test learners completing registration | 60% | 80% |
| Registration incidents logged during trial | 5 | 1 |
| Qualitative feedback | Many asked if their registration was confirmed | Most testers understood statuses clearly |

**All data is purely hypothetical** to illustrate metric interpretation, not empirical research from a real product.

Sprint B had **8 fewer velocity points**, yet observed completion and defect results look better. From this table alone, you cannot claim Sprint B earned a specific dollar amount or prove Sprint B's changes were the sole cause: test cohorts, request volume, and measurement setups might differ. Still, the table **is enough to refute the simplistic inference** that "24 points is always more valuable than 16 points."

Questions the team should ask next:

1. Did test users in both Sprints represent the same segment and scenario?
2. Was completion rate measured identically with clear denominators?
3. Did reduced bugs relate directly to the delivered changes?
4. Did Sprint A build foundational work that Sprint B leveraged?
5. Do users continue using and finding the solution helpful weeks later?

A sound evaluation combines **velocity to understand completion capacity**, **quality to protect reliability**, and **outcomes to verify benefit**.

## 5. Why Velocity Must Never Rank Teams or Individuals

### 5.1. Story Points Are Each Team's Relative Scale

Team X may call a story **3 points**; Team Y calls a nearly identical scope **8 points** because their codebases, risks, and estimation habits differ. No universal standard guarantees one point on Team X equals one point on Team Y.

Therefore:

~~~text
Team X: 40 points/Sprint
Team Y: 20 points/Sprint
~~~

You **cannot conclude** X is twice as productive as Y. X and Y may use different scales, classify work differently, run different Sprint lengths, or carry different operational support loads. Even using the Fibonacci sequence, scoring still depends on each team's knowledge and context.

### 5.2. Velocity Is Not an Individual KPI

If a manager demands "each developer must hit 15 points/Sprint," the team quickly encounters:

- Individuals cherry-picking high-point stories and avoiding tough yet low-point work.
- Support, reviews, mentoring, and incident investigation treated as "non-productive."
- Estimates inflated to hit quotas.
- People optimizing for closing personal tickets rather than achieving product goals together.
- Testing, refactoring, or quality issues deferred to keep charts looking good.

In Scrum, **Developers share accountability for creating an Increment meeting DoD**. Velocity reflects team workflow data under local conventions, not individual member contributions.

### 5.3. When Charts Rise Without Real Capability Gains

Suppose a team shifts conventions so every story previously called 3 points is now called 5 points, with unchanged difficulty and execution. Velocity rises roughly **67%** purely from rescaling—not from delivering more value.

This is why teams should never treat velocity as a target that must climb every Sprint. Its proper use is **referencing historical completion to forecast within the exact context that produced the data**.

### 5.4. When Is Lower Velocity Not Bad News?

- The team spent time fixing critical bugs to restore reliability.
- Leave, onboarding, or team structure changes occurred.
- An external dependency blocked stories.
- The team invested in CI quality, automated testing, or paying down technical debt.
- Initially under-understood stories missed DoD.
- The team changed story-splitting habits or verification standards.

Not every case above is "fine": some point to real bottlenecks needing attention. What matters is **investigating root causes**, rather than assuming fewer points mean people worked poorly.

## 6. Using Velocity to Forecast: Useful Yet Conditional

### 6.1. Required Inputs

A velocity-based forecast needs:

1. **A near-term item list**, clarified enough to estimate under the same convention.
2. **Total story points of the scope under review**, without silently pretending undiscovered requirements are already included.
3. **The team's own historical velocity** from Sprints under reasonably comparable conditions.
4. **Known capacity and shifts:** leave, staffing, dependencies, operations support, Sprint length.
5. **Uncertainty** in solution, scope, and data quality.
6. **Rules for updating forecasts** whenever the team learns something new or the Product Backlog reorders.

Distinguish **estimation** (projecting relative size/difficulty of items) from **forecasting** (projecting what can complete when or with what likelihood based on actual delivery capability).

### 6.2. Six-Sprint Historical Example

Suppose a team runs two-week Sprints and completed items are estimated consistently:

| Sprint | Velocity (points) | Context notes |
| --- | ---: | --- |
| 1 | 18 | Normal |
| 2 | 20 | Normal |
| 3 | 16 | Handled a time-consuming dependency |
| 4 | 22 | Completed many small slices |
| 5 | 19 | Normal |
| 6 | 11 | Operational incident and leave |
| **Total** | **106** | |

**Six-Sprint average:** (18 + 20 + 16 + 22 + 19 + 11) / 6 = **106/6 ≈ 17.7 points/Sprint**.

**Median:** sorted 11, 16, 18, 19, 20, 22; median is (18 + 19) / 2 = **18.5 points/Sprint**.

**Observed range:** **11–22 points/Sprint**, where 11 coincided with unusual operational conditions. You cannot delete Sprint 6 just because it lowers the average; if incidents recur regularly, that reality belongs in the forecast.

Suppose the refined backlog has **54 points** left under consistent estimation. A reference calculation:

~~~text
54 / 17.7 ≈ 3.05 Sprints
~~~

Never read this result as a promise to "finish in exactly 3.05 Sprints." Work finishes item by item, velocity fluctuates, scope can shift, and some stories still carry unexamined risks.

Using the two bounds **16–22 points/Sprint** from mostly normal Sprints:

- At 22 points/Sprint: ceil(54/22) = **3 Sprints**.
- At 16 points/Sprint: ceil(54/16) = **4 Sprints**.
- If low-capacity conditions like Sprint 6 recur, at 11 points/Sprint: ceil(54/11) = **5 Sprints**.

**Responsible communication:** "For the current 54-point scope, under conditions close to typical Sprints, the team projects roughly 3–4 Sprints, with a scenario stretching to around 5 Sprints if disruptions like Sprint 6 repeat. We will update after each Sprint as scope and actual delivery clarify."

These are **illustrative scenarios**, not statistical confidence intervals derived from six data points. Claiming completion probabilities before a date requires methods and data reliable enough to support that probability.

### 6.3. Assumptions to Make Explicit

A 3–4 Sprint forecast holds only while:

- No major new stories are added without adjusting scope.
- Quality, Definition of Done, and estimation rules are not altered to chase points.
- Team capacity matches the reference Sprints closely.
- External dependencies are clarified without unaccounted severe blockers.
- The 54-point scope is clear enough, not merely the tip of hidden requirements.

If an assumption shifts, **updating the forecast** is transparent behavior, not failure. Good forecasts include review checkpoints rather than rigid promises that hide new facts.

### 6.4. Do Not Turn an Average into a Promise

Some teams average the last three Sprints; others examine distributions across many Sprints. Neither "three Sprints" nor "six Sprints" is a mandatory standard. Too short a window overreacts to one incident; too long a window reflects outdated practices.

Inspect variance, Sprint length, outliers, and roster changes. How past forecasts differed from actuals is also evidence for improving future forecasts.

## 7. Forecasting by Throughput and Workflow When Story Points Do Not Fit

Not every team uses story points. A Kanban team can track **weekly completed items**, **cycle time**, **work item age**, and **WIP** to forecast from workflow.

### 7.1. Throughput Example

Suppose a team's weekly completed items over six weeks are **3, 5, 4, 4, 2, 6**.

- Total: **24 items in 6 weeks**.
- Average: **4 items/week**.
- Median: **4 items/week**.
- Observed range: **2–6 items/week**.

If **20 roughly similar items** remain, raw division gives 20/4 = **5 weeks**. Yet if weak weeks like the 2-item week repeat, it could take **10 weeks**; at a steady 6 items/week, roughly **4 weeks**. Scenarios reveal variability without proving future distribution boundaries.

Counting items works well when items are split **fairly consistently**, sufficient historical data exists, and workflow types match. If one week holds tiny fixes and the next holds a massive integration, raw throughput misleads.

### 7.2. Cycle Time and Work Item Age

- **Cycle time:** from start of work to completion per team-agreed milestones.
- **Work item age:** elapsed time an in-progress item has spent since starting.
- **WIP:** number of items started but not completed.
- **Throughput:** number of items completed within a period.

An active item aging well past comparable past items signals a need to **inspect bottlenecks**. Lowering WIP helps teams finish open items instead of constantly starting new ones. When forecasting, inspect time distributions, outliers, and distinct work types—not just averages.

### 7.3. Monte Carlo Is an Advanced Option, Not Magic

With sufficient suitable history, teams can simulate many scenarios by **sampling observed throughput** to see the distribution of items likely to finish before target milestones. Results can be expressed as model-estimated probabilities, e.g., "assuming conditions match history, simulation indicates..."

However, models skew badly if backlog size changes, work types shift, data is missing, or future incidents differ sharply from the past. **Simulated probabilities are always conditional**; never treat them as delivery guarantees.

## 8. Estimation Does Not Replace Splitting and Verification

Sharp velocity swings often stem not from slow developers, but from **oversized or unclear stories**. A 13-point item nearly finished yet missing DoD drags one Sprint's points down, then spikes next Sprint when completed. That is batching variance.

Ways to improve:

1. Clarify needs using **user stories** and acceptance criteria.
2. Pick a **useful vertical slice** for users traversing needed technical layers.
3. Define Definition of Done and non-negotiable quality rules.
4. Pull the slice through workflow, limit WIP, and watch blockers.
5. Deliver safely and check with users whether it solved the problem.
6. Use fresh history to update forecasts instead of altering estimates under pressure.

For example, the broad topic "full workshop management" can split into **viewing available sessions**, **submitting registration and seeing results**, **checking one's own status**, and **canceling under policy**. Delivering one working end-to-end flow in a Sprint provides better evidence than half-built unintegrated screens.

Do not split stories into separate "database," "API," and "frontend" cards if value appears only at the very end. Technical tasks remain necessary, yet can serve as execution steps inside a single user-facing slice.

## 9. Measuring Value: What Changes for Users After Delivery?

### 9.1. Connecting Stories to Outcome Hypotheses

Example:

> As a learner registering for a workshop, I want to know whether my request is received or seat-confirmed so I do not need to message organizers after submitting.

A story finishes technically when software meets acceptance criteria and DoD. Yet the **benefit in "Why"** still needs verification:

- Do users understand "received" vs. "confirmed"?
- Did registration completion rate improve?
- Did status-inquiry messages drop?
- Did duplicate confirmations, data leaks, or downtime occur?

Signals to inspect:

| Type | Metric or observation | Question |
| --- | --- | --- |
| **Output** | Released Increment, stories meeting DoD | What new capability is genuinely usable? |
| **Outcome** | Completion rate, users understanding status, inquiry volume | How did user behavior and experience change? |
| **Quality guardrail** | Data bugs, incidents, unauthorized access, rework/retry rates | Was value traded away for defects or risk? |
| **Flow** | Cycle time, WIP, throughput, feedback-to-validation time | Is the team learning and delivering value faster and more steadily? |
| **Impact** | Reduced coordination overhead, better-matched learner attendance | Are organizational goals improving sustainably? |

You cannot use clicks on "Register" alone as proof learners secured seats. Define exact **numerators, denominators, time windows, data sources, and cohorts** before comparing.

### 9.2. Qualitative Feedback Explains What Numbers Leave Unsaid

Suppose completion rate rises yet support calls remain high. Numbers alone do not show why. Status wording may be unclear, users may distrust the screen, or organizer workflows may require extra manual approval.

Observe real user execution and ask neutrally: "How do you interpret this status?", "What would you do next?", "When did you last contact organizers and why?" Avoid leading questions like "This screen is clearer now, right?"

### 9.3. Do Not Credit One Sprint for All Outcomes Without Evidence

An outcome can reflect multiple changes and external factors: promotions, workshop seasonality, participant mix, operational glitches, or process tweaks. Saying "completion rate rose during the observation window" is better grounded than "Sprint 5 boosted productivity/value by exactly 30%" without causal study design.

## 10. Synthesis Example: Delivering Fewer Points Yet Learning Faster

### 10.1. Context

A team builds an online consultation booking platform. Initially, the backlog prioritized admin dashboards and reporting systems. After one usability trial, the team discovered users could not tell **requested slots** apart from **confirmed bookings**.

The team must choose:

- **Option A:** keep building planned high-point items to protect projected velocity.
- **Option B:** prioritize a small slice fixing status messages, add tests, and retest with users before expanding.

If the goal is cutting support inquiry calls, Option B creates a higher-value learning opportunity. Yet do not rely on gut feel alone; define how to verify it.

### 10.2. Evidence-Based Feedback Plan

1. **Hypothesis:** clear "pending confirmation" messaging, expected response time, and next actions will help users understand booking status.
2. **Deliverable:** an end-to-end working slice from request submission to status notification, meeting privacy and testing standards.
3. **Audience:** small trial cohort representing key usage patterns.
4. **Primary metric:** share of users accurately interpreting status without explanation.
5. **Guardrail metrics:** false confirmations, exposed data, user flow drop-offs.
6. **Additional signal:** volume of inquiry calls and actual questions asked.
7. **Next decision:** if most understand cleanly in trial with zero severe defects, consider widening rollout; otherwise refine wording/flow before building extra reports.

Key takeaway: **delivering 8 points that validate a core hypothesis** can matter far more than **delivering 25 points nobody uses**, depending on context. Evaluation should rest on value, quality, and evidence reliability—not points by themselves.

## 11. How Scrum, Kanban, and XP Support Measurement and Forecasting

### 11.1. Scrum: Forecasts Serve the Sprint Goal, Not Vice Versa

In Scrum, Developers select work and plan toward the **Sprint Goal** using their understanding, capacity, and helpful data. They may reference past velocity, yet **Scrum does not require velocity** or demand rising point totals every Sprint.

- **Sprint Planning:** review goal, refined backlog, real capacity; velocity is just one signal.
- **Daily Scrum:** inspect progress toward the Sprint Goal, adapt the plan, remove impediments rather than "counting missing points."
- **Sprint Review:** inspect the Increment, gather user feedback, adapt the Product Backlog.
- **Sprint Retrospective:** review collaboration, quality, flow data, and test fixing one bottleneck.

Never select unrelated stories merely to hit a point target if they **do not contribute to the Sprint Goal**. Nor should Sprint Review become a show proving "pretty velocity" instead of inspecting working software.

### 11.2. Kanban: Focusing on Workflow and Predictability

Kanban stresses **visualization, explicit policies, WIP, flow metrics**, and data-driven improvement. Teams can forecast via throughput, cycle time, and historical distributions instead of story points.

Picture a board:

~~~text
Ready → Doing (WIP 3) → Review (WIP 2) → Testing → Done
                               ↑
                        Aging items waiting
~~~

If items pile up waiting in review, starting more work will not finish them faster. The team can prioritize unblocking reviews and tightening WIP, then observe **cycle time, throughput, defects, and value delivery** over subsequent weeks.

### 11.3. XP: Fast Technical Feedback and Sustainable Quality

**Test-driven development (TDD)**, **pair programming**, **continuous integration**, and **refactoring** cut change risk and catch bugs early. These practices help teams ship smaller, steadier, more trustworthy Increments—though they should not be judged solely by rising point counts.

A Sprint spent adding automated tests for duplicate-registration prevention may show lower velocity. If incidents and recovery time subsequently drop, long-term value delivery improves. Track and verify before concluding.

## 12. Presenting Forecasts to the Product Owner and Stakeholders

A useful forecast helps decision-makers **understand options, assumptions, and risks**, not merely receive a rigid date.

### 12.1. Minimum Contents of a Forecast

| Element | Example presentation |
| --- | --- |
| **Scope** | 54 refined points under current team and conventions |
| **Data source** | Last six Sprints of this team, velocity 11–22 points |
| **Central marks** | Average ~17.7; median 18.5 points/Sprint |
| **Scenarios** | Roughly 3–4 Sprints under normal conditions, up to 5 if disruptions repeat |
| **Assumptions** | No major scope additions, stable DoD and team composition |
| **Key risks** | Unverified payment-integration dependency |
| **Adjustable levers** | Prioritize core slices, trim low-priority features, de-risk unknowns first |
| **Update checkpoint** | After each Sprint and whenever scope/capacity shifts significantly |

Avoid claiming "90% confidence" without a valid calculation method. When calendar dates are requested, account separately for holidays, dependent events, acceptance windows, and release procedures; never simply multiply Sprint count and treat it as a guaranteed customer date.

### 12.2. Response Template When Asked to "Increase Velocity by 30%"

A collaborative response:

> "Velocity measures story points meeting our Definition of Done under team conventions—not directly productivity or user value. If the goal is shipping critical features sooner, we can inspect where items wait, cut WIP, split stories more cleanly, and improve testing. Let's track delivery lead time, quality, and user outcomes alongside velocity to evaluate improvements. We should not inflate estimate points just to hit a number."

When targeting a key release window, compare **minimum valuable scope**, dependencies, and capacity scenarios rather than promising "add people and points rise immediately."

### 12.3. Burn-Up Charts and Scope Changes

When scope shifts, show both **completed work** and **current total scope** (e.g., via a burn-up chart) instead of just saying "the team is slow." Scope growth pushes completion out even when velocity stays steady. Also note when points become non-comparable due to changed estimation conventions.

Charts merely support conversation; they never replace inspecting Increment quality and usage outcomes.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Comparing velocity across two teams | Scales, work types, and contexts differ | Compare outcomes against each team's goals; never use points as a cross-team standard |
| Treating velocity as an individual KPI | Incentivizes point hoarding, hurts teamwork | Track team completion capability, collaborative behaviors, and product outcomes |
| Counting points for stories missing DoD | Misstates true Increment status | Count only items genuinely meeting DoD |
| Rescaling estimates to hit targets | Charts inflate artificially; forecasts lose grounding | Keep conventions stable; flag explicitly when conventions shift |
| Treating velocity as business value | High completion may miss real user needs | Combine outcomes, user feedback, and quality |
| Using a few-Sprint average as a guaranteed date | Ignores variance and emergent scope | Share scope, scenarios, assumptions, and review dates |
| Dropping outlier Sprints without cause | Hides genuine operational risk | Analyze special conditions; keep unfavorable scenarios visible |
| Counting tiny tasks to prove productivity | Throughput rises from splitting style, not user benefit | Keep item-type rules consistent and measure outcomes |
| Speeding up coding while skipping review/testing | Defects climb, rework lengthens cycle times | Protect DoD, automate checks, improve workflow |
| Ignoring unscheduled/support work | Capacity forecasts turn overly optimistic; team burns out | Make support, incidents, and plan impact visible |
| Running complex statistics on poor data | Creates an illusion of precision | Fix data quality, classify work, explain limitations |
| Failing to update forecasts when backlog shifts | Breeds false expectations and erodes trust | Revisit each learning cycle; communicate shifts transparently |

## 14. Practice Exercise: Responsible Forecasting and Value Assessment

### 14.1. Context

A booking app team runs two-week Sprints, using story points under stable conventions for six Sprints.

**Hypothetical** historical data:

| Sprint | Points meeting DoD | Incomplete points at Sprint end | Notes |
| --- | ---: | ---: | --- |
| S1 | 14 | 5 | Normal |
| S2 | 18 | 8 | Normal |
| S3 | 12 | 13 | Heavy review waiting |
| S4 | 20 | 5 | Finished small items |
| S5 | 16 | 8 | Normal |
| S6 | 8 | 13 | Handled a major incident |

The team is reviewing **48 points** of refined scope. The Product Owner asks when a trial version can ship, while a manager demands **"set next Sprint's target to 25 points."**

### 14.2. Task A – Compute Metrics Properly (10 minutes)

1. Calculate each Sprint's velocity and the six-Sprint **average**.
2. Calculate the **median** of the six observations.
3. Explain why incomplete points are excluded from completion totals.
4. Name two changes that would make past data less suitable for next Sprint.

**Check hints:** total DoD points = 14 + 18 + 12 + 20 + 16 + 8 = **88 points**, average **88/6 ≈ 14.7 points/Sprint**. Sorted: 8, 12, 14, 16, 18, 20; median **(14 + 16)/2 = 15 points/Sprint**. Unfinished points missing DoD are not complete Increments.

### 14.3. Task B – Scenario-Based Forecasting (15 minutes)

Assuming **48 points** remain under the same scale with no major emergent scope:

1. Use the typical **12–20** velocity range to compute Sprints needed.
2. Add an unfavorable scenario if S6-like disruptions recur.
3. Phrase the forecast to the Product Owner including scope, assumptions, risks, and update timing.
4. Explain why promising "48/14.7 = exactly 3.27 Sprints" is wrong.
5. Propose splitting features to deliver a **valuable slice** earlier than finishing all 48 points.

**Calculation hints:** at **20 points**, ceil(48/20) = **3 Sprints**; at **12 points**, ceil(48/12) = **4 Sprints**; at **8 points**, ceil(48/8) = **6 Sprints**. These are simple scenarios, not verified probabilities.

### 14.4. Task C – Distinguish Performance and Value (15 minutes)

Across two hypothetical trial phases of the product:

| Signal | Phase A | Phase B |
| --- | ---: | ---: |
| Velocity | 20 points | 12 points |
| Trial users completing booking | 12/20 | 17/20 |
| Users needing support contact after booking | 8/20 | 3/20 |
| Critical defects logged in trial | 2 | 0 |

Answer:

- Was the team "less productive" in Phase B merely because velocity was lower?
- Compute completion rate and support-contact rate in each phase.
- Which metrics signal **outcome**, which signal **quality**, and which measure completed work?
- Is there enough evidence to credit one new feature for the entire gain? Why or why not?
- What user questions and data are needed to validate the value hypothesis?

**Calculation hints:** completion rate A = **60%**, B = **85%**; support-contact rate A = **40%**, B = **15%**. The gap looks positive yet needs sample checks, cohort selection, risk review, and non-software changes checked before claiming causality.

### 14.5. Task D – Responding to Stakeholders (10 minutes)

Write a brief message explaining why setting a KPI of "25 points every Sprint" is counterproductive, and propose:
- User goals to prioritize.
- Actions to boost sustainable delivery capability.
- Two workflow metrics and one quality guardrail metric.
- When improvement impact will be re-evaluated.

A strong reply **does not reject measurement**; it shifts the conversation from optimizing points to completing useful work, protecting quality, and getting early feedback.

### 14.6. Self-Assessment Rubric

| Criterion | Needs work | Proficient | Strong |
| --- | --- | --- | --- |
| **Velocity definition** | Sums all committed or unfinished points | Counts only DoD points | Explains consistency rules and convention changes |
| **Concept distinction** | Equates points, productivity, and value | Separates velocity, throughput, outcome | Evaluates quality, capacity, impact, and limits together |
| **Forecasting** | Promises one certain number | Uses scenarios, scope, and assumptions | Explains variance, outliers, and update triggers |
| **Decision-making** | Chases higher point counts | Picks work by value and risk | Uses user tests and data to reorder priorities |
| **Collaboration** | Compares individual/team points | Uses metrics for team improvement | Avoids vanity optimization and stays transparent with stakeholders |

## 15. Practical Team Templates

### 15.1. Sprint Data Review Sheet

~~~text
Sprint length:
Point definition and conventions:
Applied Definition of Done:
Stories meeting DoD and their points:
Stories missing DoD (points excluded):
Sprint velocity:
Emergent work / incidents / leave:
Evidenced bottlenecks:
Outcomes users received:
Quality issues:
What the team needs to learn or adjust:
~~~

### 15.2. Scenario-Based Forecast Sheet

~~~text
Delivery goal:
Target user group and desired benefit:
Refined item scope:
Forecast unit: story points / item count / other
Historical data and time window:
Calculation method and assumptions:
Favorable scenario:
Typical scenario:
Unfavorable scenario:
Major dependencies and uncertainties:
Data limitations:
Early deliverable value slice:
Owner communicating priorities:
Forecast update trigger:
~~~

### 15.3. Post-Delivery Value Validation Sheet

~~~text
User story / value hypothesis:
Who uses it:
Delivered software capability (output):
Desired result (outcome):
Primary metric, denominator, and observation window:
Quality guardrail metrics:
Qualitative feedback:
What was observed:
What remains inconclusive:
Decision: keep / expand / revise / test further / stop
Needed backlog adjustments:
Owner and review checkpoint:
~~~

Templates help only when serving **a real decision**. Never turn documentation into overhead that slows delivery or forces every team onto one identical point scale.

## 16. Pre-Forecast Velocity Checklist

- [ ] Distinguished **completion velocity** from **productivity**, **output**, and **value**.
- [ ] Velocity counts points only for items genuinely meeting the Definition of Done.
- [ ] Estimation style and Sprint length are consistent enough for same-team comparison.
- [ ] Story points are never used for individual ranking or direct cross-team comparison.
- [ ] Inspected capacity shifts, leave, support, and incidents in historical cycles.
- [ ] Checked oversized items, bottlenecks, WIP, and carryover rate.
- [ ] Forecast states clear scope, uses appropriate history, and lists assumptions.
- [ ] Includes at least one unfavorable scenario; no guaranteed date from a single average.
- [ ] Agreed forecast review plan when backlog or reality shifts.
- [ ] Can ship a valuable slice before completing the entire large scope.
- [ ] Product metrics connect back to user story benefit hypotheses.
- [ ] Quality is tracked to avoid trading trust for point counts.
- [ ] Team combines qualitative feedback, usage data, and workflow metrics.
- [ ] When metrics jump or drop unexpectedly, the team asks about causes before judging people.
- [ ] Product Owner and stakeholders understand forecasts are adaptive decision tools, not absolute guarantees.

**Core message:** *Velocity helps a team understand its completion pace for estimated work; it does not directly measure human skill or customer value received.* Agile forecasting works when backed by fitting data, honest uncertainty, and real-world updates. Sustainable success comes from **shipping useful software, measuring user outcomes, protecting quality, and continually improving delivery capability**—not forcing point charts upward at all costs.

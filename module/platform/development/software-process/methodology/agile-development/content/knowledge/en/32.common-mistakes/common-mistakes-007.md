# Pressuring Velocity to Increase Continuously or Comparing Story Points Across Teams

## 1. What Can a Velocity Leaderboard Do to an Agile Team?

An online learning platform company has two teams:

- **Learning Journey Team** builds learner experience, often handling UI, interaction, and product experiment user stories.
- **Enrollment Platform Team** maintains registration services, authorization, and data consistency, routinely handling tough bugs, incidents, and infrastructure dependencies.

At quarter end, leadership reviews a progress table:

| Team | Story Points Completed in Latest Sprint |
|---|---:|
| Learning Journey | 46 |
| Enrollment Platform | 24 |

A hasty conclusion emerges:

> “The Platform team delivers roughly half the productivity of Learning Journey. Next quarter every team must raise velocity by at least 20%.”

Following this mandate, teams may start inflating story estimates, splitting tickets into easy-to-close pieces, cutting testing investment, or dodging uncertain items. **Reported story points can climb even while users gain no added value and quality drops.**

The core mistake is treating **velocity** as an infinitely growing KPI or a universal output unit across teams. In many teams, velocity aids **local forecasting**; it is not a direct measure of productivity, quality, business value, or human dedication.

This lesson belongs to the **Common Mistakes** chapter in **AGILE_DEVELOPMENT**: practicing Agile through early feedback, valuable Increments, user stories, backlogs, Scrum, Kanban, XP, and workflow measurement. The goal is not eliminating estimation; the goal is **asking only the questions a metric can genuinely answer**.

### Learning Outcomes

After this lesson, learners can:

1. Explain **story points**, **velocity**, and the conditions under which they support forecasting.
2. Recognize why **demanding continuous velocity growth** and **comparing points across teams** are unfounded decisions.
3. Analyze behaviors triggered when a metric becomes a reward/punishment target: point inflation, artificial ticket splitting, diluting Definition of Done, skipping quality, and hiding urgent work.
4. Distinguish **activity, output, process outcome, product outcome, and impact**.
5. Combine **local velocity, throughput, cycle time, work item age, WIP, quality, and user feedback** to forecast and improve.
6. Interpret numeric examples, sample limits, and forecast ranges without turning estimates into false precision commitments.
7. Propose an evidence-grounded conversation when managers want higher points or team rankings.
8. Design an improvement experiment with **baseline, hypothesis, owner, guardrails, and Check milestone**.

## 2. What Do Story Points Actually Represent?

A **story point** is a **relative estimation unit chosen by one team**. It typically helps a team express the relative size or difficulty of a Product Backlog Item (PBI) given current understanding.

A team may factor in:

- Expected volume of work.
- Technical or business complexity.
- Unexplored uncertainty and risk.
- Integration across systems and verification difficulty.

**No universal formula** forces every team to weight these factors identically. Some teams use modified Fibonacci sequences like 1, 2, 3, 5, 8, 13; others use T-shirt sizes S/M/L or skip points altogether.

### 2.1. Relative Estimate, Not Physical Measurement

For example, Team A considers routine validation **3 points** and a cross-service consistency change **8 points**.

That means:

> “In our team’s current understanding and way of working, the second item looks larger or more uncertain than the first.”

It **does not** prove the 8-point item takes exactly 8/3 times as many hours, generates 8/3 times more revenue, or needs 8/3 times as many people.

Story point numbers are **team-conventional estimates**, not internationally calibrated physical units.

### 2.2. One Story Point Does Not Equal One Hour or One Day

If a company decrees “one point equals four hours,” it has switched to fixed time conversion. That quickly destroys **relative estimation** and causes point shifts or pace changes to look like labor-effort changes.

Teams can use **time estimates** explicitly when appropriate, naming them accurately instead of pretending they are mandatory story points.

### 2.3. Story Points Are Not Mandatory in Scrum

Scrum specifies Product Backlog, Sprint Planning, Sprint Goal, Increment, and transparency for inspect-and-adapt. **The Scrum Guide does not require story points, Planning Poker, or velocity.**

Developers choose how to plan and size Sprint work. Some teams find points helpful; others prefer item counts, size classes, or cycle-time data.

**Not using story points does not make a team un-Agile; using story points does not prove a team is Agile.**

## 3. What Is Velocity and How Is It Calculated?

In common usage, a **team’s velocity in a Sprint** is the **sum of story points for PBIs completed under the applicable Definition of Done in that Sprint**.

Example:

| PBI | Initial Estimate | End-of-Sprint Result | Points Counted in Illustrative Velocity |
|---|---:|---|---:|
| Reopen most recent lesson | 5 | Met DoD | 5 |
| Update progress status | 8 | Met DoD | 8 |
| Send study reminder | 3 | Met DoD | 3 |
| Integrate recommendation engine | 13 | Did not meet DoD | 0 |
| **Total** | **29** | **Three Done PBIs** | **16** |

~~~text
Illustrative Sprint Velocity = 5 + 8 + 3 = 16 points.

13 points of the PBI failing Definition of Done
are not partially added just for "80% coded."
~~~

Point counting depends on a team’s **transparent, consistent convention**. Estimates may adjust as understanding evolves per team policy, yet history should not be rewritten arbitrarily to polish charts.

### 3.1. Sprint Backlog and Increment Are Different Concepts

Sprint Backlog is the plan for the Sprint Goal, whereas an **Increment** must be usable and meet the Definition of Done. Marking technical tasks done is insufficient for a PBI to reach Done.

If an item lacks security tests, remains unintegrated, or fails acceptance criteria, marking “Done” to bank points **breaks transparency**.

### 3.2. Velocity Is Not an Absolute Point Quota

Teams can examine past Sprints to judge capacity for upcoming work. Yet Scrum’s priority is the **Sprint Goal** and a useful Increment, not closing an exact point sum at all costs.

When a PBI uncovers surprises, urgent needs, or quality issues, inspect and adapt plans under Scrum rules rather than sacrificing DoD to protect a number.

## 4. Which Questions Is Velocity Actually Useful For?

An appropriate question:

> “Given **this team’s** recent estimation conventions and working conditions, what range of PBI volume fits next Sprint and how uncertain is it?”

Conditional uses:

1. Helping Developers discuss capacity during Sprint Planning.
2. Roughly forecasting how many Sprints are needed to clear a portion of the Product Backlog **under current estimates**.
3. Flagging sharp shifts to **investigate causes**: incidents, absences, oversized PBIs, higher risk, DoD updates.
4. Supporting forecast conversations with the Product Owner and stakeholders alongside assumptions and variance.

Questions velocity **cannot** answer on its own:

- Are users happier?
- Which team works harder?
- Who is the best programmer?
- Should high-point teams receive bonuses?
- Did quality or safety improve?
- Did the company earn more revenue?
- Will the project finish on the exact Friday four Sprints from now?

### 4.1. Velocity Is Historical Data, Not a Law of the Future

A steady velocity streak can inform forecasts, yet next Sprint may differ due to:

- Leave, new hires, or skill shifts.
- Production incidents or urgent security obligations.
- Product Backlog holding more uncertain items.
- Cross-team dependencies or blocked test environments.
- Investing in CI, tests, architecture, or knowledge sharing.
- Changes to estimation habits, PBI slicing, or Definition of Done.

**Good forecasts state which assumptions hold or changed**, never repeating a mechanical average.

### 4.2. Lower Velocity Is Not Necessarily Bad

Suppose in one Sprint, a team:

- Fixes a concurrency bug causing duplicate enrollments.
- Adds authorization checks on sensitive flows.
- Stabilizes flaky CI pipelines.

The team may finish fewer PBI points than usual while **cutting risk and protecting real user value**. Always inspect outcomes and context before judging.

## 5. Why Demanding Infinite Velocity Growth Is Systemically Flawed

An organization declaring “velocity must rise 10% every Sprint” implicitly assumes **point generation scales infinitely**, whereas people, environments, time, dependencies, and quality are bounded.

### 5.1. Compounding 10% Growth Per Sprint Does Not Stop

If starting velocity is **30 points** and the target grows **10% each Sprint**, after 10 Sprints:

~~~text
Target after 10 Sprints = 30 × (1.10)^10
                        ≈ 77.8 points.

Target after 20 Sprints = 30 × (1.10)^20
                        ≈ 201.8 points.
~~~

This is **pure math of the mandate**, not real software engineering pace. Over 20 Sprints, the quota demands roughly **6.73 times** the baseline despite unchanged headcount, workdays, and system constraints.

Organizations can seek capability gains over a phase, yet **perpetual percentage point growth** is unsustainable.

### 5.2. Capacity Limits and Bottlenecks

A software delivery system also depends on:

- Problem clarification and business decision speed.
- Integration and review capacity.
- Test environments and CI reliability.
- Architecture, data, security, and release processes.
- User and operational feedback sources.

If the bottleneck sits at waiting for an authorization specialist, ordering Developers to raise points **does not remove that queue**.

### 5.3. Adding Pressure Does Not Create Hours

A Sprint has a fixed timebox. To “increase points” without real capacity growth, teams get pushed toward:

- Overtime.
- Assigning higher points to PBIs.
- Skipping tests or reviews.
- Calling unintegrated code Done.
- Keeping risky work off measured backlogs.
- Splitting tickets so summed points look larger.

**Tactics that inflate numbers without raising value signal metric misuse**, not higher capability.

## 6. What Incentives Does “40 Points Today, 50 Next Sprint” Create?

Turning a metric into an **evaluation or reward/punishment target** alters people’s behavior. This risk is often captured by **Goodhart’s law**: when a measure becomes a target, it ceases to be a reliable measure.

### 6.1. Point Inflation

Before the KPI:

| PBI | Team-Convention Estimate |
|---|---:|
| Adjust progress display | 3 |
| Add validation | 5 |
| Handle network error case | 8 |
| **Total** | **16** |

After velocity-linked bonuses, comparable items get estimated as **5, 8, 13** points, totaling **26**.

~~~text
Reported point increase = (26 - 16) / 16 × 100%
                        = 62.5%

Yet with identical scope, quality, and time,
zero evidence shows value-delivery capacity grew 62.5%.
~~~

Points rose simply because **the scale stretched**. Comparing new velocity to old without noting the scale change is invalid.

### 6.2. Splitting Tickets to Inflate Point Sums

An **8-point** user story can validly split into two independent value slices for faster validation. Under velocity pressure, a team might split it into:

- “Create DTO” — 3 points.
- “Create service” — 5 points.
- “Create controller” — 5 points.
- “Write tests” — 3 points.

Total becomes **16 points**, yet likely zero **independently usable value parts** exist. If only the full integrated flow lets users complete their task, splitting by technical task merely pads reports.

**Splitting is good when cutting risk and speeding feedback; splitting to multiply points adds zero value.**

### 6.3. Pushing Quality Past Done

Teams keeping Definition of Done on paper may under point pressure treat “code complete” as Done and shove testing to next Sprint. Velocity spikes short-term while defects and unfinished work **simply relocate**.

Reporting higher points while un-DoD PBIs, post-release bugs, and rework climb **cannot pass as sustainable progress**.

### 6.4. Dodging Hard, Unrewarded Work

Developers may avoid:

- Hard-to-reproduce defects.
- Risk-reducing refactoring.
- Test infrastructure.
- Mentoring new teammates.
- Clarifying cross-team dependencies.
- Urgent incident response.

These carry high **system value** yet convert poorly into Sprint Done points. Flawed incentives starve them.

### 6.5. Hiding Waiting and Reporting Illusionary Progress

If leaders only want rising velocity charts, people hesitate to log blocked time, downgrade bug severity, or leave stalled items off stats.

The organization loses not only metric accuracy, but **evidence-based inspection and adaptation**, the core of Agile.

## 7. Why Not Compare Story Points Across Teams?

Story points have **no shared calibration**. Two teams both using 1–2–3–5–8–13 assign different scores to identical effort due to distinct histories, mental models, and reference items.

| Dimension | Team A | Team B | Why Direct Comparison Fails |
|---|---|---|---|
| 5-point reference item | Multi-state UI form | API contract change with minor migration | Anchors differ completely. |
| Team size | 7 Developers | 4 Developers | Capacity differs. |
| Work type | Product features | Platform and incidents | Uncertainty and duties differ. |
| Definition of Done | UI, tests, accessibility | Data, security, recovery | Verification scope fits risk. |
| Dependencies | Mostly single-system | Multiple services & partners | Wait times and parallelism differ. |
| Unplanned work | Low | Frequent on-call incidents | Unplanned load consumes capacity. |
| Scale | Own history | Own history | One point has no shared exchange rate. |

### 7.1. Identical Points Still Do Not Prove Equal Work

Suppose both teams complete **30 points**. Team A may ship three UX slices while Team B secures data against a rare but severe concurrency race.

The number 30 proves **neither equal difficulty, hours, value, nor quality**.

### 7.2. “Points Per Person” Does Not Fix Cross-Team Comparisons

Example:

~~~text
Team A: 64 points / 8 people = 8 points/person/Sprint
Team B: 36 points / 4 people = 9 points/person/Sprint
~~~

**There is zero basis to say Team B is 12.5% more productive** from 9 vs. 8. Points lack shared units, ignoring roles, leave, incidents, DoD, and work types.

Even inside one team, **points/person** encourages individualizing tickets and weakens collaboration.

### 7.3. Does “One Company-Wide Point Anchor” Fix It?

Organizations can standardize definitions, work-item classes, and DoD for coordination. Yet trying to enforce a **universal point table** still fails to turn points into performance metrics:

- Architectures, data, products, and risks differ.
- Difficulty shifts as codebases and needs evolve.
- Equal effort yields unequal outcomes.
- Estimates remain tied to each team’s knowledge and experience.

Multi-team coordination needs **shared product goals, visible dependencies, integrated Increments, and work-type flow metrics**, not a point exchange rate ranking staff.

## 8. When Can Teams Be Compared Responsibly?

Do not conclude **all comparison** is banned. Separate **ranking leaderboards** from **learning across comparable conditions**.

Multiple teams on one product can inspect:

- Items blocked at the same approval step.
- Severe defect rates across product areas.
- Rework from late API contract changes.
- Causes behind long cycle-time tails.
- Adherence to a shared Definition of Done where applicable.
- User impact across a shared product journey.

### 8.1. Conditional Comparison

When inspecting cycle times of two teams, clarify:

1. Are **start and Done** definitions equivalent?
2. Are work items sliced similarly?
3. Do work types, risks, and dependencies differ substantially?
4. Are windows and sample sizes adequate for trends?
5. Do both teams pursue similar outcomes or distinct mandates?
6. Is evidence meant to **find bottlenecks and share practices**, or reward/punish?

Even with shared time units, **contextual differences** require explanation.

### 8.2. Share Practices, Do Not Crown Winners

Suppose Team A has strong automated API contract tests and few late integration bugs. Team B can learn contract-testing and CI patterns. Never turn that into “B must match A’s velocity” when B faces different risks.

**Learn from effective practices rather than ranking non-equivalent numbers.**

## 9. Velocity Is Not Productivity, Output, or Value

A common flawed chain of reasoning:

> More story points → more work done → more value created → better business results.

Every arrow demands proof. One team can burn high points on unused features while another fixes a small bug restoring progress for thousands of learners.

### 9.1. Distinguishing Measurement Layers

| Layer | Question | Examples |
|---|---|---|
| **Activity** | How was time spent? | Coding hours, refinement, testing, meetings. |
| **Output** | What capability was built? | Increments, Done PBIs, deployed releases. |
| **Process outcome** | Did completion and learning improve? | Cycle time, blocked time, CI reliability, rework. |
| **Product outcome** | Did user behavior or experience improve? | Learners find old lessons faster, fewer wrong confirmations. |
| **Impact** | What long-term benefit resulted? | Sustained learner progress and quality retention. |

Story points of Done PBIs estimate **backlog volume cleared under local conventions**, never outcomes directly.

### 9.2. A Low-Point PBI Can Hold Huge Value

Suppose users suffer **double seat deduction** when retrying cancellations after timeouts. A relatively small idempotency fix prevents data corruption across many cases.

If estimated at **3 points**, there is no reason to value it below an unused **13-point** reporting feature. **Value and effort size are separate dimensions.**

### 9.3. A High-Point PBI Might Not Be Worth Building

A **40-point** AI course recommender sounds exciting technically, yet if learners lack need or progress-saving still breaks, the Product Owner rightly prioritizes simpler pain points.

**Maximizing completed points can clash with maximizing product value.**

## 10. Optimizing Points Can Lengthen Real Time-to-Value

Suppose a team aiming for 50 points starts eight PBIs simultaneously. Each waits for review, test data, or business answers. Many sit “80% done” without reaching Done.

An alternative is lowering WIP, finishing two value slices together, gathering user feedback, then pulling more work.

### 10.1. Two Ways to View Progress

| Reporting Style | What Looks Good | Hidden Risk |
|---|---|---|
| “Coded 70% of 8 PBIs” | Lots of motion. | Zero usable Increment; integration and testing pile up late. |
| “Finished 2 DoD slices, 1 in trial” | Fewer visible tickets. | Users receive software and give feedback sooner. |

If KPI pressure pushes percentage-complete reports, beware: **70% written code never equals 70% delivered value**.

### 10.2. Little’s Law Is a Reasoning Aid, Not Magic

In a **fairly stable** flow system meeting proper assumptions, Little’s Law relates **average items in system, average completion rate, and average time in system**:

~~~text
Average WIP ≈ Average throughput rate × Average cycle time

Thus, at equal throughput rate:
  Higher WIP typically pairs with higher cycle time
  within a stable system and identical measurement boundaries.
~~~

This is **not** a guarantee that “cutting WIP in half cuts every PBI’s cycle time in half.” WIP, time, and throughput must share boundaries, units, and sufficient stability; shifting risk, bottlenecks, and work types change results.

## 11. Never Turn One Number Into a Staff Ranking Table

Grading **individuals** by points they “closed” sparks unhealthy competition and harms teamwork:

- Helpers debugging teammates’ bugs get zero credit if tickets sit under another name.
- Thorough reviewers prevent defects without “earning points” directly.
- Engineers mentoring juniors or clearing cross-team dependencies appear low-output.
- Incident responders finish fewer planned points while protecting users.
- Ticket grabbing replaces solving shared bottlenecks.

### 11.1. Accountability Does Not Mean Measuring Everyone With One Metric

Organizations still evaluate work quality and grow staff capability. Base that on **multi-source evidence fit to role, context, quality, collaboration, and impact**, with fair policies and privacy protection.

Velocity was never built to rank individual engineers; personalizing it ruins its **team forecasting** purpose.

### 11.2. A Key Reminder

Avoid asking:

> “Who is dragging down our velocity?”

Ask instead:

> “Where is work waiting? Which dependencies or decisions block finishing value slices? How do we protect quality and help clear them together?”

**Questions driving systemic improvement beat questions hunting someone to blame.**

## 12. When Velocity Drops, What Should Be Investigated First?

A lower-velocity Sprint does not prove weaker performance; a higher Sprint does not prove improvement. Inspect **measurement consistency, context, and outcomes**.

### 12.1. Checking Measurement Consistency

- Did the team keep identical story-point conventions and PBI types?
- Did Definition of Done change?
- Are incomplete tasks or “almost done” items counted?
- Are multi-Sprint carryover items counted once or double-counted?
- Are dropped, split, or rescoped PBIs logged consistently?
- Did tools, automated reports, or custom fields change?
- Were items re-estimated upward to make current numbers prettier?

If scales or logging shifted, **never treat two numbers as an apples-to-apples series**.

### 12.2. Checking Capacity and Work Variability

| Factor | Illustrative Situation | How to Read |
|---|---|---|
| **Leave / holidays** | Two Developers take several days off. | Sprint capacity drops; do not alter PBI point sizes. |
| **Production incident** | Urgent data bug needs immediate fix. | Capacity shifts to urgent risk, reducing planned points. |
| **Onboarding** | New engineer needs mentoring. | Investment in future capability, not waste. |
| **Dependencies** | Waiting on external APIs or approvers. | Lower velocity reflects systemic queues. |
| **Architecture & CI** | Red pipelines or flaky tests. | Integration wait grows; requires technical investment. |
| **Backlog change** | PO disproves hypothesis and drops remaining features. | Fewer points can reflect wise value decisions. |
| **Paying technical debt** | Tough data verification/refactoring. | Inspect risk and changeability, not just Done tickets. |
| **PBI slicing** | Team starts cutting smaller value slices. | Per-item points shift; avoid mechanical comparisons. |

### 12.3. Never Overreact to One Data Point

A single Sprint’s velocity swings when one or two PBIs miss Done. Read moderate variation across **multiple Sprints and context**, avoiding instant quota hikes after one low Sprint.

Sound mindset:

> “What changed in the system, and did it affect our ability to ship usable Increments?”

Not:

> “Who made the chart dip?”

## 13. Forecasting With Velocity: Use Ranges and Real Capacity

When one team holds relatively stable estimation history, velocity can support **local** forecasts—provided variance and working conditions stay explicit.

### 13.1. Illustrative Series

Suppose one team records five recent Sprints:

| Sprint | Velocity (Done points) | Hypothetical Context |
|---|---:|---|
| S1 | 21 | Normal. |
| S2 | 27 | Few dependencies. |
| S3 | 24 | One complex PBI. |
| S4 | 20 | Production incident. |
| S5 | 28 | Many small PBIs finished. |
| **Total** | **120** | **Same team estimation scale.** |

~~~text
Mean velocity   = (21 + 27 + 24 + 20 + 28) / 5
                = 120 / 5 = 24 points/Sprint

Median velocity = 24 points/Sprint

Observed range  = 20–28 points/Sprint
~~~

Nothing guarantees next Sprint hits **exactly** 24 points. Even with identical team members, work types, capacity, and dependencies vary.

### 13.2. Rough Backlog Forecast

If a group of PBIs totals **73 points** under the same convention:

~~~text
Rough estimate from historical mean = 73 / 24
                                    ≈ 3.04 Sprints
~~~

That **is not a promise to finish in exactly 3.04 Sprints**. Assuming similar capacity and Sprints where PBIs fit cleanly, the team might discuss **roughly 3–4 Sprints** as an initial orientation—updating for dependencies, incidents, unsplit large items, and uncertainty.

Even “3–4” is **an illustration from limited history**, not a proven statistical confidence interval. An unexplored database migration could blow up the forecast quickly.

### 13.3. Update Forecasts When Backlog Changes

The Product Backlog evolves. If user feedback proves a feature unneeded, the Product Owner removes or replaces it. Updated forecasts must cover **what remains worth doing**, never pretending dropped points equal “delivered output.”

### 13.4. Set Sprint Goals by Value, Not Point Averages

In Sprint Planning, Developers weigh capacity, past experience, Definition of Done, and plans toward the **Sprint Goal**. Velocity is merely a supporting input; the **Sprint Goal** should never read “finish 24 points.”

Sample Sprint Goal:

> “Learners can resume their most recent lesson across devices without corrupting progress.”

If an authorization bug surfaces inside this flow, fixing and verifying it matters far more than grabbing a random 3-point PBI to hit a point quota.

## 14. Sprint Capacity Is More Than People Times Days

To explain lower velocity simply, look at real **capacity**, without turning capacity into a story-point exchange rate.

### 14.1. Calculating Available Time for Dialogue

Suppose four Developers each plan 10 days in a Sprint. One takes 4 days off; two spend 3 person-days combined supporting an incident:

~~~text
Initial nominal capacity = 4 × 10 = 40 person-days
Minus leave              = 4 person-days
Minus incident support   = 3 person-days
Rough remaining capacity = 33 person-days
~~~

This clarifies **available time**, never guaranteeing 33 days convert cleanly into fixed points. Reviews, alignment, learning, environment fixes, and uncertainty still apply.

### 14.2. “Each Person Must Deliver X Points” Fails Quickly

If a four-person team averages 24 points, never deduce:

> “Each person owes 6 points; hire one more and next Sprint hits 30.”

Software involves dependencies, skills, and coordination overhead. New hires require onboarding; headcount never scales throughput or value linearly.

### 14.3. Do Not Use Capacity to Demand 100% Loading

Capacity planning helps **prevent overcommitment beyond real conditions**, not pack every minute with tickets. Systems need slack for uncertainty, learning, testing, improvement, and recovery.

**A sustainable team is not one whose staff-utilization chart reads 100% continuously.**

## 15. When Points Are Unreliable, Forecast With Throughput

**Throughput** counts completed work items per period under explicit definitions—requiring zero story points.

For example, across five Sprints a team finishes:

| Sprint | PBIs Meeting DoD |
|---|---:|
| S1 | 4 |
| S2 | 6 |
| S3 | 5 |
| S4 | 7 |
| S5 | 3 |
| **Total** | **25** |

~~~text
Mean throughput = 25 / 5 = 5 PBIs/Sprint

If backlog holds 17 comparable PBIs:
  Rough mean forecast = 17 / 5 = 3.4 Sprints.
~~~

**3.4 Sprints is no commitment.** If item sizes vary, splitting habits shift, dependencies grow, or new items enter, revise the forecast.

### 15.1. Throughput Can Be Gamed Too

A KPI saying “close 20 PBIs per Sprint” pushes teams to:

- Split PBIs into valueless micro-tasks.
- Cherry-pick easy items first.
- Dodge complex work.
- Close work short of DoD.

Thus **swapping velocity for a throughput KPI fails to solve the root error**. Care about purpose, definitions, risks, and outcomes.

### 15.2. When Does Throughput Fit Better Than Story Points?

Helpful when:

- Teams slice PBIs into fairly uniform, small value slices.
- Historical completions are logged stably across cycles.
- Teams want to reduce estimation-meeting overhead.
- Teams manage continuous Kanban flows instead of Sprints.

If item types diverge sharply, **segment by work type or pair with cycle time** so averages don’t mask variance.

## 16. Cycle Time, Work Item Age, and WIP Expose What Velocity Hides

Velocity sums **Done points in a Sprint** under team conventions. It does not directly reveal **how long items waited** or which items are stuck.

### 16.1. Flow Metrics

| Metric | Practical Definition | Question It Answers |
|---|---|---|
| **WIP** | Work items started but not yet Done within boundaries | Is too much work open simultaneously? |
| **Cycle time** | Elapsed time from agreed start to Done | How long does an item take through the system? |
| **Work item age** | Elapsed time from start to now for un-Done items | Which item risks delay and needs help? |
| **Throughput** | Work items reaching Done per period | How many items finish? |
| **Blocked time** | Time spent in defined blocked states | Where do we wait on people, data, or environments? |
| **SLE** | Expected completion time grounded in data and policy | How do we state probabilistic expectations? |

These metrics reinforce each other; no single metric replaces the rest.

### 16.2. Problem Hidden Behind Steady Velocity

Suppose a team hits **30 points/Sprint** steadily for three Sprints. Leadership assumes all is well. Yet:

- WIP climbs from **6 to 13** items.
- Multiple open PBIs show **work item age** exceeding norms.
- Review wait times climb.
- Context switches multiply.

Flat velocity can mask **swelling queues**. Inspect Increment completion and bottlenecks rather than admiring one level line.

### 16.3. Never Hide Blocked Items in “Waiting” Columns to Polish Numbers

If blocked PBIs get shuffled into a column excluded from WIP or cycle time, dashboards improve artificially. Define **consistent start, finish, and wait-counting rules**, keeping blockers clearly visible.

### 16.4. Never Punish Hard Work With Cycle Time

A cross-system data change rightly takes longer than a UI copy tweak. To improve, segment by work type and risk, inspect longest tails and systemic causes, and **never brand anyone handling long items as inefficient**.

## 17. Forecast by Distribution, Not a Single Average Date Promise

Teams can use historical throughput or cycle-time distributions to simulate delivery scenarios. **The goal is making uncertainty transparent**, never cloaking weak data in fake scientific precision.

### 17.1. Responsible Forecast Phrasing

Instead of:

> “73 points left, average 24; guaranteed done in 3 Sprints.”

Try:

> “Based on this team’s historical velocity around 20–28 points/Sprint and assuming remaining backlog aligns with that scale, 73 points could take roughly 3–4 Sprints under similar conditions. We’ll update every Sprint; unassessed dependencies and urgent surprises aren’t fully priced in.”

This is a **conditional description**, not a formally verified statistical interval.

### 17.2. When to Use Monte Carlo?

With reliable flow/throughput history and relatively stable slicing, teams can run **Monte Carlo simulations** to generate a **conditional outcome distribution under stated assumptions**.

Always clarify:

- Does historical data represent upcoming work?
- Did team, policies, backlog, DoD, or release cadence change?
- Are items sliced consistently?
- Are observations numerous enough and free of cherry-picking?
- How would unmodeled incidents or dependencies shift scenarios?

A simulator outputting “85% probability” **does not make the forecast trustworthy** if inputs or assumptions fail.

### 17.3. Never Disguise Probability as a Hidden Commitment

Reporting “~85% chance within the quarter” while contracts treat it as a hard deadline changes the metric’s meaning. Hard obligations must be **agreed explicitly with authority, scope, risk, and change clauses**, never hidden behind a forecast.

## 18. SLE and Kanban Data: Probabilistic Expectations, Not Guarantees

In a relatively stable workflow, teams can state a **Service Level Expectation (SLE)** for a specific work-item class.

Illustrative example:

> “Across 40 recent Standard items completed, 34 had cycle time of 10 working days or less.”

~~~text
34 / 40 × 100% = 85%
~~~

This is an **observed historical rate**, proving neither that the next item definitely finishes in 10 days nor serving as a **contractual SLA**.

When urgent loads, item types, or policies shift, update distributions and expectations.

### 18.1. SLE Prompts Early Action

When an un-Done item nears or passes expectation age, ask:

- Which decision is it waiting on?
- Which cross-team dependency or test is blocking it?
- Can teammates help finish it before pulling new work?
- Should stakeholders receive an updated timeline risk notice?

That proves far more practical than demanding **Sprint-end velocity increase**, because teams can intervene on stalled items right away.

### 18.2. Never Raise SLE Thresholds to Hide Queues

If cycle time worsens, do not silently loosen the SLE and claim everything still “meets target.” Expectations can update after reviewing data and context, yet **log the revision alongside improvement actions**.

## 19. Protect Quality and Correctness While Measuring Capability

If a team boosts throughput/velocity by skipping tests, the organization pays in **more defects, rising rework, and higher ops cost**. Pair metrics with **guardrails**.

### 19.1. Sample Guardrails

| Improvement Goal | Potential Primary Metric | Guardrails to Watch |
|---|---|---|
| Cut review waiting | Time to first substantive review feedback | Post-merge defects, reviewer load, unchecked security zones |
| Integrate earlier | Time from commit to integration checks | Flaky tests, data bugs, CI stability |
| Lower WIP | Cycle time, work item age, blocked time | No delaying urgent incidents; no defect rise; no overtime |
| Slice PBIs smaller | Time to usable Increment and feedback | DoD compliance, integration defects, real slice value |
| Speed incident recovery | Time to detect/mitigate/recover | Data correctness, incident protocol, on-call load |
| Improve accessibility | Journey completion rate with assistive tech | No regression for other user groups |

### 19.2. Low Bug Counts Can Simply Mean Undetected Bugs

If KPIs reward “few bugs,” people stop filing bugs. Inspect **verification rigor and reporting honesty**, never treating fewer bug tickets as automatic quality proof.

Likewise, near-zero failed deployments can mean teams **stopped shipping meaningful changes**, not superior release capability.

### 19.3. Never Trade Away Definition of Done

Definition of Done sets the shared product quality standard. A PBI short of it **must never be called Done to collect points**.

When dates, scope, and quality clash, the Agile response is **transparency and adjusting plans within authority**, never hiding unfinished work.

## 20. Measure User Outcomes to Avoid Shipping Unneeded Features Fast

Suppose a product goal helps learners resume study without losing progress. Teams can track:

- **Share of eligible learners returning to meaningful learning within seven days**, across cohorts with adequate observation time.
- **Time required to locate their most recent lesson** in real flows.
- **Success rate of valid enroll/cancel tasks** across target cases.
- **Wrong confirmation or progress-loss defects**, investigated by impact.
- **Usability and accessibility feedback**.

These sit much closer to **user value** than story points, yet still require strict numerators, denominators, sources, and windows.

### 20.1. Outcome Example Instead of Points

Hypothetical measurement:

| Cohort | Eligible Learners | Meaningful Learning Within 7 Days | Rate |
|---|---:|---:|---:|
| Before trial | 1,000 | 240 | 24% |
| After trial | 1,000 | 320 | 32% |

~~~text
Absolute change = 32% - 24% = 8 percentage points
Relative change = (32 - 24) / 24 × 100% ≈ 33.3%
~~~

These are **illustrative figures**. They **do not prove the new feature caused the full gain** if cohorts differed in content, seasonality, devices, or notifications. Controlled experiments or deeper analysis may be needed.

### 20.2. Outcomes Can Be Gamed Too

A target to “increase Resume button clicks” might make a team enlarge the button without helping learners study. Rewarding “high retention” alone could over-serve easy segments while neglecting struggling learners.

Never **swap velocity for an unguarded outcome KPI**. Keep multiple lenses and ground decisions in real user benefit.

## 21. A Balanced Scorecard for a Product Team

No single scorecard fits every team. Design a concise set around the **Product Goal and specific risks**.

| Question | Sample Metric | Companion Signals to Read |
|---|---|---|
| Are users gaining value? | Key learning-task completion rate | Defects, accessibility, cohorts, qualitative feedback |
| Is delivery safe? | Increment quality, post-deploy bugs, recovery | Risk coverage and defect detection methods |
| Is flow improving? | Cycle time, throughput, work item age, blocked time | WIP, item types, dependencies, slicing shifts |
| Are we learning early? | Time from hypothesis to usable feedback | Experiment quality and changed decisions |
| Is pace sustainable? | Overtime, review wait times, focus capacity | Privacy protection and fair collection |
| Are resources controlled? | Range forecasts, actuals, risks | Never equate lowest spend or 100% spend with value |

Velocity, if used, appears **solely as that team’s internal forecasting aid**, never a ranking column.

### 21.1. Every Metric Must Inform Action

Before adding any metric, ask:

1. Which decision does it support?
2. Who holds authority to act on it?
3. Is data trustworthy, and how might it be misread?
4. If it rises or falls, what will the team do differently?
5. What guardrails prevent one-dimensional optimization?

A dashboard of 40 unused metrics creates **high collection cost for minimal value**.

## 22. Scrum: Product Goal and Sprint Goal Are Not “Grab as Many Points as Possible”

In Scrum, the **Product Goal** sets longer-term value direction, while the **Sprint Goal** defines the Sprint’s objective. Developers plan execution, inspect-and-adapt, and deliver Increments meeting Definition of Done.

### 22.1. Sprint Goal Matters More Than Point Totals

Illustrative Sprint Goal:

> “Learners can cancel eligible sessions and update seat availability accurately even under retried requests.”

Suppose the team hits the Sprint Goal with a DoD-compliant Increment totaling **18 points**, compared to **26 points** on unrelated work last Sprint. Nobody can call this Sprint less successful from point differences alone.

Fixing a high-risk data bug can raise **value and reliability even when velocity dips**.

### 22.2. Keep Roles Clear

- **Product Owner** owns maximizing product value and effective Product Backlog management.
- **Developers** own the Sprint Backlog, quality, and DoD-compliant Increments.
- **Scrum Master** supports Scrum Team effectiveness and helps the organization practice Scrum properly.
- **Stakeholders and governance roles** provide goals, constraints, and feedback without substituting velocity for product accountability.

If leadership demands +20% velocity, the Scrum Master should not merely recite point math. Help stakeholders see **whether the true aim is value, usable delivery capability, or forecast reliability**, then select matching evidence.

### 22.3. Daily Scrum Is Not a Point-Counting Session

Daily Scrum lets Developers inspect progress toward the Sprint Goal and adapt plans. Asking daily “how many points did you burn today?” blinds teams to blockers and finishing critical slices.

### 22.4. Sprint Review Is Not a Velocity Celebration

Sprint Review helps the Scrum Team and stakeholders inspect Sprint outcomes and adapt future direction. Present **Increments, user feedback, product data, risks, and Product Backlog options**—not just point charts.

## 23. Kanban and XP: Focus on Flow, Quality, and Technical Feedback

### 23.1. Kanban Requires Zero Velocity

Kanban helps **visualize work, manage WIP and flow, clarify policies, run feedback loops, and collaborate on improvement**. Teams can forecast via throughput, cycle time, and SLE without assigning a single story point.

For volatile incident support, forcing point estimates and Sprint velocity targets distorts risk response.

### 23.2. XP Enables Safe Adaptation

Practices like **TDD, pair programming, refactoring, continuous integration, and automated testing** can:

- Shorten technical feedback loops.
- Reduce integration bugs and rework.
- Spread knowledge across members.
- Support frequent backlog pivots without eroding quality.

Investing in them may **reduce Done PBI count during learning**, while building long-term change capability. Measure actual results and upkeep costs instead of demanding instant Sprint-one point jumps.

### 23.3. Higher Deploy Frequency Alone Does Not Prove Value

Better CI can raise deployment counts while still requiring checks on **post-release bugs, recovery, and user outcomes**. This reinforces why signals must be **read together** rather than chasing a new single speed KPI.

## 24. Multiple Teams on One Product: Align by Shared Goals, Never Add Points Arbitrarily

When multiple Scrum Teams build one product, what counts is an **integrated Increment and shared Product Goal**, not summing each team’s points.

### 24.1. The “Program-Level Velocity” Trap

Suppose:

~~~text
Team A uses its own scale: 50 points/Sprint.
Team B uses its own scale: 30 points/Sprint.

50 + 30 = 80 (arithmetically).
Yet "80 product-level points/Sprint" lacks any verified
unified estimation unit.
~~~

The addition works arithmetically yet carries **zero measurement validity**. It proves neither faster delivery nor reliable forecasts when dependencies span A and B.

### 24.2. What Matters to Deliver Cross-Team Value Slices

| Question | Useful Evidence |
|---|---|
| Which product goal takes priority? | Product Goal, outcomes, Product Backlog choices |
| Which value slice spans teams? | User story/feature outcome and dependency map |
| Are component contracts stable? | API contracts, business examples, integration tests |
| Does a usable Increment exist? | Integration evidence and applicable Definition of Done |
| Where are items blocked? | Work item age, blocked time, dependency flow and owners |
| Did users receive value? | Observed cohort usage and real feedback |
| What forecasts next delivery? | Flow history of comparable slices, dependencies, uncertainty |

Multiple Scrum Teams on **one product** share one Product Goal, Product Backlog, and unified Definition of Done per Scrum. That **still does not merge their distinct story-point scales into a common productivity unit**.

### 24.3. Aggregate Forecasts Around Integrated Slices

A cross-team forecast watches:

- Value slices with clarified acceptance criteria and dependencies.
- Actual integration state, not siloed task completions.
- Queue times across review, security, legal, or partners.
- Release readiness and verification reliability.
- Product impact observed post-exposure.

Aggregate around **shared bottlenecks**, never fictional productivity summed from points.

## 25. Velocity Edge Cases Requiring Explicit Policies

Some distortions come not from cheating, but from **unaligned recording rules**.

| Case | Policy to Align On | What to Avoid |
|---|---|---|
| PBI misses DoD at Sprint end | Count 0 points toward ending Sprint’s Done velocity. | Crediting 70% based on “almost done.” |
| PBI carries into next Sprint | Reflect true state, finish and count once upon meeting DoD. | Double-counting one item across two Sprints. |
| PBI splits into smaller slices | Split by value and Done criteria; clarify new estimates and log history. | Splitting solely to inflate point totals. |
| PBI canceled as disproven | Log decision and learning; do not count canceled points as delivered output. | Counting “13 points saved” as completed velocity. |
| New need arrives mid-Sprint | Developers adapt Sprint Backlog with PO per Scrum rules and Sprint Goal. | Adding scope then blaming point gaps. |
| Unplanned incident | Keep impact and real effort transparent; apply consistent convention if estimated. | Hiding incidents because they lack velocity points. |
| Necessary technical task | Track work and risk as PBI or plan item per team convention. | Assigning points just to “get credit,” corrupting data. |
| Team recalibrates scale | Record date, rationale, new anchors, and break in historical comparability. | Plotting seamless trend lines across scale shifts. |
| Done Increment unreleased | Separate DoD, Increment, and release actions per policy. | Claiming unobserved features as proven outcomes. |
| Raising DoD standards | Expect verification effort and capacity shifts; annotate history. | Punishing teams when velocity dips while quality rises. |

### 25.1. “Re-Estimating Upon Completion” Clouds History

If a team estimated 8 points then rewrote it to 13 after finishing “to match effort,” new data reflects **hindsight** rather than initial forecasting accuracy.

Align on **estimation’s purpose**. For forecasting, knowing estimates at decision time helps locate where surprises happen. Adjustments need not be banned, just **avoid altering history without context**.

### 25.2. Work Without Story Points Is Not Valueless

Incident response, mentoring, security hardening, or infra upkeep may carry zero story points. Never assume **unpointed work means zero contribution**.

### 25.3. “Fake Done” Is Far Worse Than Low Velocity

When managers enforce velocity quotas, teams feel pushed to waive DoD rules. Result: **unreliable forecasts, hidden defects, and harmed users**. Clear Done discipline beats pretty charts every time.

## 26. Case Study: Two Teams Ordered to Raise Velocity by 25%

**All companies, numbers, team names, events, and results in this case study are hypothetical for learning.** They represent no real organization.

### 26.1. Product Context

An online learning platform aims to boost learner course retention and reliable workshop booking.

- **Learning Experience Team (A):** UI, lesson navigation, accessibility.
- **Platform Services Team (B):** Enrollment API, authorization, data integrity, incident response.

Both teams use story points yet chose separate reference PBIs and scales with zero cross-team calibration.

### 26.2. Leadership Inspects First Four Sprints

| Sprint | Team A Velocity | Team B Velocity |
|---|---:|---:|
| S1 | 21 | 34 |
| S2 | 24 | 31 |
| S3 | 23 | 35 |
| S4 | 22 | 32 |
| **Total** | **90** | **132** |
| **Mean** | **22.5** | **33.0** |

Leadership concludes:

> “B moves faster than A since 33 beats 22.5. Both teams must raise velocity by at least 25% over the next four Sprints.”

Two errors:

1. **33 and 22.5 lack comparable scales.**
2. **Raising points** became the goal without clarifying which outcome, quality, or predictability problem needed solving.

### 26.3. What Happens After the Quota?

Next four Sprints:

| Sprint | Reported Velocity A | Reported Velocity B |
|---|---:|---:|
| S5 | 28 | 37 |
| S6 | 29 | 39 |
| S7 | 31 | 42 |
| S8 | 33 | 43 |
| **Total** | **121** | **161** |
| **Mean** | **30.25** | **40.25** |

~~~text
Team A:
  22.5 to 30.25 points/Sprint.
  Increase = (30.25 - 22.5) / 22.5 × 100%
           ≈ 34.4%.

Team B:
  33 to 40.25 points/Sprint.
  Increase = (40.25 - 33) / 33 × 100%
           ≈ 22.0%.
~~~

By points, A “beat target” and B “missed.” Deeper inspection reveals:

- Comparable items in A received higher point estimates than before.
- B spent capacity handling duplicate-enrollment network incidents.
- Many PBIs split along technical tasks to multiply closable tickets.
- Several integration changes finished only via joint work, fitting poorly into single-team points.

These are **signals to investigate**, not proof of malicious gaming.

### 26.4. Data Needed Alongside Points

Hypothetical Team A metrics:

| Team A Signal (Hypothetical) | Prior 4 Sprints | Next 4 Sprints |
|---|---:|---:|
| Mean velocity | 22.5 | 30.25 |
| PBIs meeting DoD in window | 22 | 24 |
| Median cycle time (working days) | 9 | 12 |
| PBIs with late-caught integration bugs | 3/22 | 8/24 |
| Learners active meaningfully after 7 days | 27% | 27% |
| Overtime via limited survey | Not tracked consistently | Reported higher, needs better tracking |

Signals suggest:

- **Reported points jumped**, while DoD PBIs barely budged.
- **Cycle time worsened** in the sample.
- **Late integration bug rate climbed**, assuming consistent counting.
- **Zero outcome gain** on 7-day learning return.

Defect-rate math:

~~~text
Before: 3 / 22 × 100% ≈ 13.6%
After:  8 / 24 × 100% ≈ 33.3%
Change ≈ +19.7 percentage points.
~~~

**Two short samples cannot prove velocity quotas caused every shift**; item types, counting rules, complexity, and external events may differ. Yet **zero basis exists to call the +points KPI successful** when vital guardrails point the opposite way.

### 26.5. A Conversation Shifts the Question

The transformation sponsor asks:

> “Do we want faster point output, or do we want learners completing key tasks sooner and more safely?”

The Product Owner replies:

> “We need learners finding their lessons and enrolling/canceling workshops without corrupted states.”

Developers add:

> “Review wait times and flaky integration tests pile items up at Sprint end.”

The tester warns:

> “If bonuses keep tracking points, we feel pushed to defer testing until next Sprint.”

Conclusion: replace “+25% velocity” with a **flow and quality improvement experiment** anchored by the Product Goal.

### 26.6. New Experiment Design

The team aligns on:

1. **Stop using velocity to rank teams**; keep same-team history only if helpful for forecasting.
2. **Hold Definition of Done firm**, add missing risk tests, clarify Done boundaries.
3. **Lower WIP and limit oversized PRs**, expose review queues.
4. **Clarify API contracts and acceptance criteria** across teams before integrating.
5. **Prioritize integrated value slices** helping learners resume and enroll cleanly.
6. **Monitor cycle time, blocked time, integration bugs, data errors, and product outcomes**.
7. **Forbid overtime or security shortcuts** to hit numbers.

### 26.7. Review Milestones and Ownership

| Element | Definition |
|---|---|
| **Improvement owner** | One coordinator agreed by the team—never a scapegoat if the hypothesis fails |
| **Executors** | Developers, testers, Product Owner, and dependency owners |
| **KPI-change authority** | Appraisal/bonus governance owners and program sponsor |
| **Outputs** | Clear review/WIP policies, contract test evidence, unrelaxed DoD |
| **Primary process outcome** | Shorter cycle time and blocked time on comparable value slices |
| **Product outcome** | Share of learners resuming study or completing enroll/cancel tasks cleanly |
| **Guardrails** | Critical bugs, overtime, accessibility, security, review load |
| **Check milestone** | After sufficient items and outcome maturation time |

### 26.8. Hypothetical Post-Adjustment Results

Suppose a subsequent window observes:

- Median cycle time drops from **12 to 8.5 working days** on similar PBIs.
- Late-caught integration bug rate drops from **8/24 to 4/25**.
- Seven-day learner return hints up from **27% to 30%**, though cohorts differ and causality stays unproven.
- Team A velocity hovers around **23–27 points/Sprint**, below S8’s peak because estimates returned to clean conventions.
- Security controls and DoD hold fully within checked scope.

~~~text
Late integration bug rate:
  8/24 ≈ 33.3%
  4/25 = 16.0%
  Difference ≈ -17.3 percentage points.

Learner outcome:
  30% - 27% = +3 percentage points.
~~~

Numbers **illustrate multi-dimensional evaluation**, proving no single practice caused all change. Notice especially: **velocity below peak never means failure** when value flow and quality strengthen.

### 26.9. Takeaways

- Never reward or punish teams or individuals using points.
- Keep relative scales solely for that team’s own forecasting if useful.
- Ask about **value, quality, risk, and flow** before demanding speed.
- Treat QA and Developer pushback as design input for guardrails.
- Evaluate experiments with explicit inference limits and adjustment rights.

## 27. What Should an Organization Do If Velocity Is Already a KPI?

Replacing reward/punishment metrics is **changing incentives and governance**, never solved by a gentle reminder in Retrospective.

### 27.1. Expose Current Metric Usage Openly

Ask:

- Is velocity used for forecasting or performance grading?
- Does it drive bonuses, ratings, tasking, or headcount allocation?
- Did data creators know that beforehand?
- Have teams stretched scales or hidden work under point pressure?
- Who holds authority to change KPI policy?

### 27.2. Stop Misuse Before Changing Dashboards

Where points drive pay or ratings, **HR and governance authorities** must fix policy fairly and transparently. Adding cycle time beside velocity while still punishing low velocity **leaves bad incentives intact**.

### 27.3. Separate Forecasting from Performance Appraisal

Keep distinct tracks:

| Need | Suitable Approach |
|---|---|
| **Forecasting & delivery risk** | Same team’s flow/velocity history over time, assumptions, uncertainty ranges |
| **Work quality & people growth** | Role-appropriate evidence: results, teamwork, quality, working conditions; fair, transparent process |
| **Product governance** | Product Goal, user outcomes, cost, risk, Product Backlog choices |
| **System improvement** | Blockers, WIP, cycle time, regressions, verified improvement actions |

### 27.4. Rebuild Trust

If teams learned to **pad points for self-defense**, do not publish raw numbers immediately as “the new truth.” Instead:

- Remove metric distortion incentives.
- Explain explicitly how new data will and will not be used.
- Let teams re-align measurement conventions together.
- Mark clear boundaries between old and new series.
- Judge effectiveness by real working software and feedback.

**Restoring transparency requires consistent leadership behavior**, not a single metrics workshop.

## 28. When Asked “How Do We Raise Velocity?”, Probe the Real Goal

Requests like “raise velocity 20%” often mask diverse real goals:

| Possible True Intent | Better Question | Action to Trial |
|---|---|---|
| Ship features to users sooner | How long from idea to usable Increment? | Lower WIP, slice smaller, clear blockers |
| Make forecasts more reliable | Do misses come from samples, dependencies, or sizing? | Use flow distributions and uncertainty bounds |
| Cut waste/cost | What cost comes from waiting, bugs, or rework? | Strengthen CI, tests, early decisions |
| Deliver more value | Which product outcomes still lag? | Prioritize value hypotheses, gather early feedback |
| Raise quality | Which bugs escape verification? | DoD, TDD/contract tests, risk-based reviews |
| Ensure accountability | Which decision rights or facts lack transparency? | Clarify owners, governance, review milestones |
| Support struggling teams | Which queues, skill gaps, or dependencies slow them? | Observe, coach, allocate fitting resources |

### 28.1. Avoid Purely Dismissive Responses

Saying “velocity is meaningless, stop asking” makes leaders feel governance needs are ignored.

Better response:

> “Velocity helps a team forecast internally, though it cannot compare teams. If our aim is shipping value sooner, let’s inspect cycle time, WIP, quality, and user outcomes together, then trial targeted improvements.”

This **respects the real need** while replacing a flawed metric.

### 28.2. Never Promise Every Chart Moves Up Together

Lowering WIP may shrink cycle time before throughput moves. Adding tests may slow initial builds while cutting long-term defects. Improving accessibility may not immediately move aggregate 7-day retention.

**Weigh trade-offs against goals and guardrails**, never promising every line rises at once.

## 29. Dialogue Script When Leadership Wants to Rank Scrum Teams

### Illustrative Situation

**Manager:** “Team A hits 50 points, Team B hits 28. I want Team B to learn how A boosts productivity.”

**Scrum Master:** “We want to strengthen B’s value delivery and predictability, right? Because A and B use different story-point scales and work types, 50 and 28 cannot rank them.”

**Manager:** “Still, I need to know whether to add headcount to B.”

**Scrum Master:** “Fair question. Let’s inspect B’s backlog and dependencies: work item age, cycle time, review/test waits, unplanned incidents, and product outcomes. If the bottleneck is test environments, adding Developers won’t help.”

**Product Owner:** “I’m prioritizing a progress-corruption bug; it carries few points yet huge user impact.”

**Manager:** “Then what measures improvement?”

**Scrum Master:** “Let’s test a hypothesis: fixing test environments and capping review WIP cuts time to usable Increments. We’ll track cycle time alongside regressions, overtime, and learner experience—keeping velocity solely for B’s own Sprint Planning.”

**Manager:** “When can we decide?”

**Scrum Master:** “After a window covering enough items and guardrails. Let’s set a Check date and stop conditions now rather than relying on reported points.”

**Takeaway:** Honor resource-allocation accountability while **shifting comparison from arbitrary points to workflow, risks, and outcomes**.

## 30. Designing an Improvement Experiment Instead of a Point Quota

An improvement action card should specify enough to **trial, measure, keep, or stop**.

~~~yaml
improvement_id: "FLOW-VELOCITY-01"
problem: "PBIs wait long in review and integration while Done points act as KPI"
value_goal: "Deliver reliable value slices to learners sooner"
hypothesis: >
  Lowering review WIP, clarifying next actors, and adding early integration
  checks can shrink cycle time without raising defects or overtime.
scope: "One user-story stream on one team for a bounded trial window"
owner: "Coordinator agreed by the team"
executors:
  - "Developers"
  - "Testing perspective"
  - "Review/CI dependency resolvers"
decision_maker: "Authority able to adjust process/KPIs and resources"
baseline: "Cycle time, blocked time, post-integration defects, review load"
primary_metric: "Median cycle time of comparable PBIs"
supporting_metrics:
  - "Work item age and review wait time"
  - "Throughput by work type"
  - "Time to actionable user feedback"
guardrails:
  - "Never waive Definition of Done"
  - "No rise in severe data/permission bugs"
  - "No sustained overtime increase"
  - "Never use velocity to rank teams or individuals"
trial_window: "Pre-agreed item count and duration"
check: "Inspect results, context, side effects, and decide"
decision_options: "Keep / Adjust / Gather more data / Stop"
~~~

This template is **purely illustrative**, neither mandatory Scrum/Kanban configuration nor learning-platform metadata.

### 30.1. Owners Are Not Scapegoats When Hypotheses Fail

An owner ensures **the experiment runs and results are reviewed honestly**. A disproven hypothesis yields valuable learning—never turn trials into blame hunts.

### 30.2. Start Very Small

Example two-week trial on one PR class:

- PRs entering review include goal summary, tests, and designated reviewer.
- Cap oversized PRs waiting at once.
- Reserve focused review blocks inside working hours.
- Track time to substantive feedback and post-review defects.

If waiting drops without quality harm, consider keeping it; if reviewers overload or high risks slip, adjust policy.

### 30.3. Log Measurement Definition Changes

If a team redefines “review ready” or cycle-time Finish, record a version boundary. Never compare two eras as identical when **measurement boundaries shifted**.

## 31. Decision Flowchart: When Velocity Drops or Leaders Demand More Points

~~~mermaid
flowchart TD
    A["Velocity shifts or point increase demanded"] --> B{"What decision is actually needed?"}
    B -->|Sprint planning| C["Use same-team history, capacity, and Sprint Goal"]
    B -->|Delivery forecast| D["Inspect flow distribution, backlog scope, dependencies"]
    B -->|Improve value| E["Clarify Product Goal, outcomes, and guardrails"]
    B -->|Rank teams/people| F["Stop inferring from points; clarify governance intent"]
    C --> G["Audit DoD changes, scales, and capacity"]
    D --> G
    E --> H["Pick bottleneck and testable hypothesis"]
    F --> H
    G --> H
    H --> I["Test small change; measure flow and quality"]
    I --> J{"Evidence clear and guardrails safe?"}
    J -->|Yes| K["Keep conditionally and monitor outcomes"]
    J -->|Unclear| L["Investigate / gather more data"]
    J -->|No| M["Adjust or stop experiment"]
    L --> H
    M --> H
~~~

This diagram does not imply every velocity dip launches a formal improvement project. If leave or a major incident explains the dip, **note context and adjust plans**. Launch experiments only for meaningful recurring issues with sound verification.

## 32. Exercise 1 — Calculating Velocity Properly With Un-Done PBIs

A Scrum Team selects PBIs for a Sprint:

| PBI | Estimated Points | End-of-Sprint Status |
|---|---:|---|
| Restore most recent lesson | 5 | Done per DoD |
| Notify on lost connection | 3 | Done per DoD |
| Sync progress across devices | 8 | Done per DoD |
| Recommend next lesson | 13 | Integration tests unfinished |
| Fix display bug on old browsers | 2 | Coded, missing mandatory checks |

**Question:** What is the Sprint’s illustrative velocity?

**Answer:**

~~~text
Velocity = 5 + 3 + 8 = 16 points.

13 points short of DoD => 0 Done points this Sprint.
2 points short of DoD  => 0 Done points this Sprint.
~~~

Never credit 50% or 90% for un-Done PBIs. If carried into next Sprint, track state and count **upon meeting DoD**, never double-counting across Sprints.

### 32.1. Extension Question

If the 13-point PBI splits into two independent value slices re-estimated at 5 and 8 points, and only the 5-point slice meets DoD, what must be recorded?

**Hint:** Clarify **which usable slice shipped**, what remains open on the other, and before/after estimation rules. Split for value, feedback, and risk—not to “bank 5 partial points” short of Done.

## 33. Exercise 2 — Why Two Teams Cannot Be Ranked by Points

Suppose:

- Team A has six Developers; mean velocity 42 points/Sprint.
- Team B has three Developers; mean velocity 27 points/Sprint.
- A builds learner UI; B handles payments and authorization.
- Both estimate relatively against their own reference PBIs.
- B carries heavy incident on-call and mandatory data audits.

**Q1:** Is A more productive because 42 exceeds 27?

**Answer:** Unwarranted. Points lack common units; work types, capacity, dependencies, and risk-based DoDs differ.

**Q2:** Does dividing by Developers solve comparison?

~~~text
Team A: 42 / 6 = 7 points/person/Sprint
Team B: 27 / 3 = 9 points/person/Sprint
~~~

**Answer:** Still no. The two ratios **lack equivalent units** and ignore teamwork, reviews, testing, ops, and value. Never claim B outperforms A by ~28.6%.

**Q3:** What is needed to decide how to support Team B?

**Hint:** Inspect B’s value goals, review/partner waits, work item age, quality risks, incident load, non-deferrable duties, and real constraints. The bottleneck may be test-environment access, **not Developer headcount**.

## 34. Exercise 3 — Distinguishing Real Gains from Point Inflation

A team previously estimated three comparable PBIs under old rules:

| PBI | Before KPI | After Point-Linked Bonus |
|---|---:|---:|
| Progress adjustment form | 3 | 5 |
| Add validation | 5 | 8 |
| Handle network error | 8 | 13 |
| **Total** | **16** | **26** |

**Question:** Can the organization report “team productivity rose 62.5%”?

**Answer:** No. Point totals rose **62.5%** arithmetically, yet work content stayed identical; scales stretched. Inspect time-to-Done, quality, integrated outputs, and outcomes.

**Extension:** If a team genuinely improves CI and ships more value slices in equal time, can it say velocity rose?

**Answer:** You can note **that same team’s historical velocity rose** under unchanged definitions and comparable scope—treating it as one signal to verify alongside other metrics. Never equate point growth 1:1 with product value growth.

## 35. Exercise 4 — Data-Based Forecasting vs. Single-Point Targets

A team’s five-Sprint velocities: **21, 27, 24, 20, 28 points**.

**Q1:** Mean and median?

~~~text
Mean   = (21 + 27 + 24 + 20 + 28) / 5 = 24
Median = 24
Min    = 20
Max    = 28
~~~

**Q2:** Product Backlog holds 73 points on the same scale. Can you promise completion in 3 Sprints?

**Hint:** Insufficient basis for certainty. Mean division gives **73/24 ≈ 3.04 Sprints**, yet items, DoD constraints, incidents, and conditions vary. Frame roughly **3–4 Sprints under similar conditions** updated each Sprint—not a verified statistical interval.

**Q3:** What if multiple people take leave next Sprint?

**Hint:** Adjust capacity and plan; never pressure point inflation to defend an outdated forecast.

**Q4:** What if user feedback changes the backlog?

**Hint:** Re-forecast **remaining valuable scope**, never counting dropped items as completed points.

## 36. Exercise 5 — Designing a Scorecard Against One-Dimensional Optimization

**Scenario:** An executive wants to “speed up feature delivery” on the learning platform, yet progress-loss bugs recently surged.

Propose three measurement layers:

| Layer | Suggested Metrics |
|---|---|
| **Flow outcome** | Cycle time from start to Done, blocked time, and work item age of comparable PBIs. |
| **Product outcome** | Share of learners completing valid meaningful activities; time to relocate studied lessons. |
| **Quality/human guardrails** | Progress-loss bugs, permission leaks, DoD verification pass rates, and overtime hours. |

**Follow-up:** If cycle time falls from 12 to 8 working days while progress-loss bugs climb, can transformation be declared successful?

**Hint:** No. Investigate quality, pause/adjust harmful trials, and uphold mandatory standards. **Speed helps only when delivered value is right and safe.**

### 36.1. Outcome Metrics Never Replace Listening

If learner return rates climb, still check:

- Who benefits, and which groups struggle?
- Did marketing pushes or content edits confound results?
- Do unmeasured accessibility or privacy gaps exist?
- Do gains hold over an adequate window?

One outcome metric **never exempts teams from understanding users**.

## 37. Anti-Patterns and Fixes Table

| Anti-Pattern | Symptom | Appropriate Fix |
|---|---|---|
| **Velocity must grow 10–20% per Sprint.** | Exponential quotas ignoring capacity limits. | Use local velocity to forecast; identify bottlenecks and outcomes to improve. |
| **Higher-point team is better.** | Ranking A vs. B on raw points. | Never compare separate scales; inspect value, flow, and risk in context. |
| **Points/person equals productivity.** | Dividing velocity by headcount for bonuses. | Keep points collective; evaluate role-fit contribution and teamwork. |
| **Story points equal hours/person.** | Enforcing 1 point = 4 hours company-wide. | Separate relative sizing from capacity/time. |
| **Scrum mandates Planning Poker.** | Calling point-free teams “non-Scrum.” | Scrum Guide requires neither story points nor velocity. |
| **Sprint Goal is closing N points.** | Grabbing easy tickets to fill quotas. | Anchor Sprint Goals on value and usable Increments. |
| **Higher points prove higher outcome.** | Reporting ROI from story points. | Measure user behavior, quality, and costs properly. |
| **Summing points across teams.** | “Program velocity = 80” across distinct scales. | Forecast integrated slices and dependencies via flow data. |
| **Re-estimating at Sprint end for higher scores.** | Rewriting history after effort is known. | Preserve original history; document estimate shifts transparently. |
| **Crediting points for near-Done items.** | “80% coded, log 80% points.” | Count only PBIs meeting DoD per policy. |
| **Splitting technical tasks to boost points.** | DTO, controller, tests turned into “stories.” | Split by value slices and verifiable behavior. |
| **Keeping high WIP so everyone stays busy.** | Long review queues, scarce usable Increments. | Limit WIP, help finish, clear blockers. |
| **Deferring tests to next Sprint.** | Velocity climbs while DoD drops. | Uphold Definition of Done and integration quality. |
| **Hiding incidents to protect KPIs.** | Urgent work goes unrecorded. | Make unplanned work visible and prioritize by risk. |
| **Skipping CI/refactoring for low points.** | Technical debt and integration defects pile up. | Track changeability, bugs, and long-term impact. |
| **Turning throughput into a new quota.** | Splitting tickets ultra-thin to close more. | Read throughput as flow data alongside DoD and work types. |
| **Using cycle time to punish individuals.** | People avoid difficult items. | Analyze system, risk, distribution, and blockers. |
| **One low Sprint proves a weak team.** | Judging from a single period. | Inspect context, variance, DoD, and outcomes. |
| **Hiding estimation scale shifts.** | Chart jumps after raising PBI points. | Annotate dates, rationale, and comparison boundaries. |
| **Treating forecasts as guarantees.** | 73/24 = “definitely 3 Sprints.” | Communicate conditional ranges and refresh with new facts. |
| **Treating SLE as binding SLA.** | Percentile expectations forced as contracts. | Separate flow expectations from agreed obligations. |
| **Judging all teams by one rigid scorecard.** | Ignoring product type, risk, and mission. | Tailor metrics to Product Goal, outcomes, and context. |
| **Reporting only green numbers.** | Pretty dashboards hiding bugs/rework. | Report guardrails, uncertainty, and mixed results. |
| **Pushing points with overtime.** | Burnout, defects, rising on-call load. | Protect sustainable pace, check capacity and dependencies. |
| **Training story points instead of fixing bonus KPIs.** | Bad incentives survive. | Fix metric governance at the right management level. |

## 38. Checklist for Scrum Teams Before Using Velocity

### Purpose and Scope

- [ ] Does the team use velocity strictly for **local forecasting**, never ranking?
- [ ] Are sizing rules and reference PBIs understood across the team?
- [ ] Does the team know Scrum **does not require** story points or velocity?
- [ ] Does data support the Sprint Goal and Product Goal rather than replacing them?
- [ ] Is it explicit who sees the data and what decisions it informs?

### Recording Accuracy

- [ ] Do only PBIs meeting the Definition of Done count as Done per policy?
- [ ] Are unfinished or carryover items prevented from partial credit or double-counting?
- [ ] Are changes to DoD, sizing scales, or slicing logged clearly?
- [ ] Are priority-canceled PBIs separated from delivered PBIs?
- [ ] Are incidents, security, mentoring, and quality work kept visible?

### Forecasting

- [ ] Are multiple Sprints inspected rather than one outlier Sprint?
- [ ] Are leave, unplanned work, dependencies, and environments accounted for?
- [ ] Are forecasts communicated as **conditional scenarios**, not false hard dates?
- [ ] When backlog shifts, are forecasts updated rather than defending old numbers?
- [ ] If historical data is weak, are throughput/cycle time or more data considered?

### Guardrails and Consequences

- [ ] Is velocity kept completely separate from bonuses, penalties, or team/individual rankings?
- [ ] Are DoD dilution and overtime avoided when chasing points?
- [ ] Are regressions, security, accessibility, and operational stability tracked?
- [ ] Are WIP, blocked time, work item age, and cycle time checked where helpful?
- [ ] Are improvements tied to user outcomes rather than output alone?
- [ ] Can the team report bad results and uncertainty without retaliation?

## 39. Checklist for Managers and Product Owners Reading Agile Reports

### When Two Teams Show Different Points

- [ ] Avoid concluding higher points mean more value or productivity?
- [ ] Check whether both teams share goals, work types, and risk-based DoDs?
- [ ] Inspect queues, dependencies, and real capacity before shifting staffing?
- [ ] Prioritize sharing effective practices rather than ranking teams?
- [ ] Inspect product goals and integrated cross-team Increments?

### When Velocity Drops

- [ ] Ask about context, capacity changes, and data reliability?
- [ ] Distinguish a single unusual Sprint from a sustained trend?
- [ ] Account for critical unpointed work?
- [ ] Protect honest challenge and root-cause inquiry?
- [ ] Refrain from pressuring point inflation or extra starts just to prop charts?

### When Wanting Better Delivery

- [ ] Frame goals around **value, quality, feedback speed, or predictability**?
- [ ] Identify real constraints like contracts and safety?
- [ ] Run small experiments with baseline, owner, metrics, guardrails, and Check date?
- [ ] Assign authorized owners to clear cross-team or governance blockers?
- [ ] Stay willing to **adjust or stop** trials unsupported by data?
- [ ] Audit whether HR KPIs or budgeting policies inadvertently reward point inflation?

This checklist is not a mandatory audit template. Use metrics to **make sound decisions and maintain transparency**, not add reporting bureaucracy.

## 40. Frequently Asked Questions

### 40.1. Should We Abolish Story Points Completely?

**No universal rule demands dropping or keeping them.** If relative sizing aids uncertainty discussions and useful forecasts at low overhead, keep it. If it fuels rituals, punitive KPIs, or throughput/cycle time already suffices, try an alternative.

### 40.2. Can Rising Velocity Ever Be a Good Sign?

**Yes**, when measurement stays consistent and real capability/flow improves—yet inspect quality, WIP, risk, and outcomes to avoid false conclusions. Higher points alone **are never the final goal**.

### 40.3. Does Flat Velocity Mean the Team Is Not Improving?

**No.** A team may raise quality, cut bugs, or drive stronger user outcomes at identical point totals—or tackle higher-uncertainty PBIs. Always inspect the system and value goals.

### 40.4. Can Story Points Price a Project?

Organizations can use historical data to **support capacity-cost forecasts** under fitting conditions. Yet no universal “one point = X dollars” rate exists across teams; separate local estimation scales, actual costs, contracts, risks, and uncertainty.

### 40.5. What If the Product Owner Wants More PBIs in One Sprint?

Review the Sprint Goal, real capacity, Definition of Done, and value together. **Slice smaller, clarify rules, and clear blockers**—never pressure skipped tests or point inflation to fake extra capacity.

### 40.6. If Two Teams Estimate One Backlog, Can Points Be Compared?

Joint sizing helps **align and share understanding**, yet identical point names do not prove identical scales or conditions. Direct productivity comparisons remain unfounded; inspect work types, dependencies, quality bars, and outcomes.

### 40.7. Why Not Use Cycle Time Alone Instead of Velocity?

Cycle time measures **how long items cross the system**, revealing neither user value, quality, nor work difficulty directly—and can also be gamed by shrinking tickets. Pick a **small balanced signal set fit to goals**, not one silver-bullet KPI.

### 40.8. Should Urgent Unpointed PBIs Be Tracked?

**Yes—work and capacity impact must stay visible.** Use distinct work-item/incident types and inspect impact on Sprint Goal, flow, and quality. Never invent fake points just to put urgent fixes on scoreboards.

### 40.9. Should Teams Be Rewarded for Early Delivery?

Reward policies must be designed responsibly within governance and real authority. Tying bonuses to **a single speed metric** incentivizes cutting quality, hiding bugs, or burnout. Weigh outcomes, teamwork, safety, fairness, and factors inside team control—never derive pay solely from velocity.

### 40.10. How Do We Tell Stakeholders a Forecast Is Uncertain?

Explain **assumptions, ranges or scenarios, risk drivers, update cadence, and options if scope shifts**. Surfacing uncertainty is responsible leadership—it equips decision-makers to adjust priorities and funding early.

## 41. Conclusion

**Demanding continuous velocity growth or comparing story points across teams** fails because it turns a **local estimation convention** into a universal productivity and value gauge it was never built to be. Consequences include point inflation, artificial ticket splitting, rising Work In Progress, deferred quality, eroded teamwork, and loss of honest progress visibility.

Velocity can help **one team forecast internally in stable conditions**, never serving as a per-Sprint point promise or staff ranking table. Delivery and improvement questions require **throughput, cycle time, work item age, blocked time, quality, operability, and user outcomes**, interpreted carefully with clear limits and guardrails.

Within **AGILE_DEVELOPMENT**, user stories and Product Backlogs select valuable work; Scrum aligns around Sprint Goals and Increments meeting Definition of Done; Kanban makes workflow transparent; XP drives early technical feedback and safe change. When metrics serve **learning, forecasting, and decisions rather than point rewards or punishments**, teams strengthen real value delivery without chasing meaningless point races across teams.

# Forecasting from Throughput and Completion Time Data

## 1. Why Does Agile Need Flow-Based Forecasting?

An e-learning platform team has 18 items in its Product Backlog that stakeholders hope to complete before enrollment opens. A natural question arises:

> "Given our current delivery capability, when can the team finish these 18 items? If only three weeks remain, what scope is feasible?"

The team could estimate every item individually, yet still faces uncertainty: late business questions, integration bugs, testing, user-requested tweaks, and urgent incidents. Instead of only summing estimates, teams can observe **how many items actually finish per time period** and **how long each item takes to move through the workflow**.

In the **AGILE_DEVELOPMENT** module, this is an empirical approach to adaptive planning: combining the Product Backlog, incremental delivery, early feedback, and workflow improvement. Data does not eliminate uncertainty, yet enables transparent, updatable, grounded forecasts.

This lesson addresses two distinct questions:

1. **"How much work can finish before a given date?"** — typically forecast via **throughput**.
2. **"How long does one item take to finish once started?"** — typically analyzed via **cycle time distributions** and **work item age**.

The two questions are related, yet **not identical**. A team might finish five items per week while a single item still takes three weeks to pass through queues. Never use average completion pace to assert a specific story will finish on a particular day.

## 2. How Do Estimation, Forecasting, and Commitment Differ?

| Concept | Core question | Example | Note |
| --- | --- | --- | --- |
| **Estimation** | How much effort, complexity, or time might an item take? | Team judges an integration carries higher risk than fixing a UI label | Holds uncertainty; not a firm promise |
| **Forecasting** | Given current data and assumptions, what is *likely* to happen? | Forecasting a timeframe to complete 18 items | Must record scope, conditions, and confidence level |
| **Target** | What does the organization want to achieve, and by when? | Ready for enrollment season | Target may differ from forecast outcome |
| **Commitment** | What do responsible parties agree to uphold? | In Scrum, the Sprint Goal is the Sprint Backlog commitment | Never pretend a forecast is certain merely under deadline pressure |

An important business date may be immovable; when so, discuss **scope, priority order, risk mitigation, and mandatory quality**, rather than doctoring forecast numbers to match the desired date.

**Forecasting is a decision-making tool**, not fortune-telling. A helpful answer looks like:

> "For 18 items similar in size to history, if completion pace and incoming work stay near recent levels, the central estimate is around four weeks; to discuss probabilities of finishing before specific dates, we need simulation or historical distributions. Forecasts will update weekly."

Claiming "18 items will definitely finish in four weeks" is unsupported by dividing by an average alone.

## 3. Workflow Metrics You Must Understand Correctly

### 3.1. Four Foundational Metrics

| Metric | Meaning | Unit and interpretation |
| --- | --- | --- |
| **Throughput** | Number of items **completed** per unit of time | Example: 5 items/week |
| **Cycle time** | Elapsed time from **start of active work** to defined **completion** | Example: 6 working days/item |
| **Work Item Age** | Elapsed time from start milestone to present for **unfinished items** | Example: an active item has been in progress for 9 days |
| **Work in Progress (WIP)** | Number of started, unfinished items inside workflow boundaries | Example: 7 items currently in the flow |

Teams may also track **lead time** from request intake to fulfillment or delivery. Lead time's start point usually precedes cycle time's, though organizations pick different boundaries. Always **publish exact measurement definitions**, rather than assuming the two metrics are identical or separated by a fixed offset.

### 3.2. Define "Started" and "Completed" Before Measuring

Example user story workflow:

~~~mermaid
flowchart LR
    A["Backlog: not started"] --> B["In progress"]
    B --> C["Review and testing"]
    C --> D["Meets Definition of Done"]
    D --> E["Release when appropriate"]
    C -->|"Needs fixes"| B
~~~

If the team marks **started** when a story enters "In progress" and **completed** upon meeting the Definition of Done (DoD), cycle time must be measured consistently between those exact boundaries. Another team might measure from customer request to production release; that answers a different question.

In Scrum, an Increment must satisfy the **Definition of Done**. Do not count a story as finished when merely "code complete" without proper testing or integration. A Done Increment does not have to be publicly released immediately; if someone wants to forecast **when users can actually use it**, include post-Done release or approval steps.

Data rules to align on:

- Count each item **once** at completion; never re-count if reopened.
- Weekly throughput uses weeks with comparable length and working days.
- "Blocked" states remain inside cycle time once started and not yet Done; never silently exclude waiting time.
- Unfinished items have no complete cycle time; monitor **work item age** so aging work is not forgotten.
- Group distinct work types (features, bugs, spikes, maintenance) when completion behaviors differ.
- If large stories are split or Done rules shift, historical series may no longer compare directly.

### 3.3. Count Items, Not Lines of Code

Throughput typically counts **completed items**. Crucially, items are not uniform in size: a full checkout story differs vastly from a typo fix.

Thus, throughput forecasts are more reliable when:

1. Items are split fairly consistently into **valuable slices**.
2. Counting units and "Done" policies stay stable.
3. Upcoming work-type mix mirrors history, or is segmented/adjusted.
4. The team does not inflate counts via artificial micro-splitting to "beautify throughput."

Counting lots of technical tasks does not prove users received more value. Metrics serve to **forecast and improve the delivery system**, not rank individual developers.

## 4. Building a Historical Throughput Dataset

Suppose a team completes weekly items as follows. This is **hypothetical practice data**, all measured under one Done definition.

| Week | Items completed | Context notes |
| --- | ---: | --- |
| 1 | 4 | Normal pace |
| 2 | 5 | Normal pace |
| 3 | 3 | Integration incident occurred |
| 4 | 6 | Several small items finished |
| 5 | 5 | Normal pace |
| 6 | 4 | Operational support consumed time |
| 7 | 5 | Normal pace |
| 8 | 4 | Normal pace |
| **8-week total** | **36** | **Average 4.5 items/week** |

Average throughput:

\[
\overline{T}=\frac{4+5+3+6+5+4+5+4}{8}
=\frac{36}{8}=4.5\ \text{items/week}
\]

The number 4.5 **does not claim the team finishes half an item every week**; it is a multi-week mean. In reality, each week finishes a whole integer count.

Observed values range from **3 to 6 items/week**. These are not guaranteed future bounds. Next week, a major incident, staffing shift, or unusually heavy item could push results outside historical range.

### 4.1. Why Use a Distribution Instead of Just an Average?

Two teams can both average 5 items/week while behaving very differently:

- Team A: 5, 5, 5, 5, 5, 5.
- Team B: 1, 9, 2, 8, 1, 9.

Identical averages, yet single-week predictability differs sharply. Team B has high variance requiring investigation: batching, uneven sizing, end-of-cycle releases, dependencies, or recording habits.

A simple weekly run chart and throughput frequency table reveal patterns:

| Weekly throughput | Weeks observed in example |
| --- | ---: |
| 3 | 1 |
| 4 | 3 |
| 5 | 3 |
| 6 | 1 |

When forecasting by week, keep low-output weeks. **Dropping incident weeks as "atypical"** creates falsely optimistic forecasts, unless separate operating modes are explicitly modeled.

## 5. Forecasting When a Set of Items Will Finish

### 5.1. Simple Central Calculation

Suppose **18 items** are refined, and the team plans to finish all of them. Assuming future average throughput matches 4.5 items/week:

\[
\text{Approximate central duration}
=\frac{\text{Items to complete}}{\text{Average throughput}}
=\frac{18}{4.5}=4\ \text{weeks}
\]

This division helps **gauge schedule scale**, provided these conditions are noted:

- The 18 items do not grow or shrink, or additions/removals trigger forecast updates.
- Done rules, splitting style, staffing, and operational load stay relatively stable.
- Measured throughput already reflects normal testing, integration, bug fixes, and support.
- No severe new dependency blocks many items simultaneously.
- Variance is acknowledged; four weeks is not a 100% guarantee.

**Important:** \(\text{item count}/\text{average throughput}\) is merely a **ratio of two numbers**—not necessarily equal to simulated mean completion time once variance and weekly rounding apply. Never slap "P50" or "85% sure" onto this ratio.

### 5.2. Comparing Scenarios from Observed Throughput

For the same 18 items:

| Assumed throughput | Duration via division | Interpretation |
| --- | ---: | --- |
| 6 items/week | 3 weeks | Pace matching the best observed week |
| 4.5 items/week | 4 weeks | Pace matching the historical average |
| 3 items/week | 6 weeks | Pace matching the lowest observed week |

The range **3–6 weeks** is purely **illustrative scenarios**, not a statistical confidence interval. Future weeks could run slower than 3/week or faster than 6; the backlog could expand, altering remaining counts.

If stakeholders ask "Can we ship in three weeks?", data shows that requires sustaining **6 items/week across all three weeks**—hitting the sample's best week three times in a row. That is far riskier than the average, not something you answer "yes" to just because one week hit 6.

### 5.3. Forecasting from a Fixed Deadline

Flip the question: if only **4 weeks** remain, roughly how many items can finish?

\[
\text{Approximate central output}
=4\ \text{weeks}\times4.5\ \text{items/week}
=18\ \text{items}
\]

This informs **scope discussions**. If the backlog holds 26 items yet the deadline is four weeks away, do not assume all 26 will finish. Identify the top 18 priority items under central assumptions, clarify risks, and prepare fallback plans. Still, **18 is not a guaranteed commitment**.

In Agile, prioritize **value and usable slices**, not items picked just to hit a count. A critical security fix or core checkout capability may take precedence even if it reduces total item count.

## 6. Probabilistic Forecasting via Monte Carlo Simulation

To answer "**What is the percentage likelihood of finishing before date X?**", dividing by an average and slapping on a percentage is methodologically invalid. A common valid approach uses **Monte Carlo simulation on historical data**.

Core idea: treat each historical week's throughput as a plausible future sample; randomly sample repeatedly, accumulate until reaching the target item count, and examine the resulting distribution of weeks needed.

### 6.1. Simulation Steps for 18 Items

**Illustrative inputs:**

~~~text
Historical weekly throughput: [4, 5, 3, 6, 5, 4, 5, 4]
Remaining items: 18
Recommended simulation runs: 10,000
Time unit: weeks
~~~

**Simulation pseudocode:**

~~~text
history = [4, 5, 3, 6, 5, 4, 5, 4]
remaining_items = 18
results = []

repeat 10_000 times:
    completed = 0
    weeks = 0
    while completed < remaining_items:
        sample = random_choice_with_replacement(history)
        completed = completed + sample
        weeks = weeks + 1
    results.append(weeks)

sort(results)
report(percentile(results, 50))
report(percentile(results, 85))
report(percentile(results, 95))
~~~

This is **pseudocode explaining the concept**, not an executed program or real simulation run. Each simulated week draws from historical observations **with replacement**, meaning the same value can occur across multiple weeks.

**Reading output once a simulation has run:**

- **P50 weeks:** Roughly half the simulated scenarios finish no later than this milestone.
- **P85 weeks:** Roughly 85% of simulated scenarios finish no later than this milestone, under the chosen model.
- **P95 weeks:** More conservative mark, usually trading for a longer timeline.

Never interpret "P85" as a **guarantee that real-world probability is exactly 85%**. Simulations rest on assumptions of data representativeness, weekly independence, stable backlog, capacity, and system continuity.

### 6.2. Why Not Assign Probabilities from Small Samples?

Eight weeks of data is great for learning the mechanics, yet insufficient to capture every rare event reliably. Peak seasons, holidays, major maintenance, or rare outages may never have appeared in those eight weeks.

Even 10,000 runs **do not manufacture 10,000 independent observed weeks**: they merely recombine the existing eight. More runs stabilize model arithmetic, **not unrepresentative historical samples**.

Include in reports:

- Historical window used and selection rationale.
- Definition of "Done" and throughput units.
- Remaining items, active WIP, and expected scope churn.
- Capacity, WIP policy, or process changes making history less comparable.
- P50/P85/P95 figures **only after running an actual simulation**, never fabricated or treated as guarantees.

### 6.3. Distinguish Two Simulation Questions

| Question | Fixed input | Simulation output |
| --- | --- | --- |
| **When will it finish?** | Items to complete, historical throughput distribution | Distribution of weeks required |
| **How many will finish?** | Weeks remaining, historical throughput distribution | Distribution of items completable within deadline |

Never swap "P85 weeks to finish 18 items" directly for "P85 items completable in four weeks." The two problems model **different output variables** and must be simulated and interpreted properly.

## 7. Cycle Time: Forecasting Single-Item Completion Duration

Throughput answers about a **batch of items**. For an item already underway, stakeholders may ask: "How long does a story like this usually take to clear the flow?"

Use the **cycle time distribution** of completed items sharing the same start/end definitions and work type where possible.

### 7.1. Cycle Time Data Example

Suppose 12 completed items of the same type have cycle times in **working days**, sorted ascending:

~~~text
2, 3, 4, 4, 5, 5, 6, 6, 7, 8, 9, 14
~~~

| Descriptive statistic | Value | Meaning |
| --- | --- | --- |
| Item count | 12 | Small sample, illustrative only |
| Minimum | 2 days | Fastest item in sample |
| Median | 5.5 days | Average of 6th and 7th values among 12 observations |
| Mean | \(73/12\approx6.08\) days | Pulled upward by the 14-day outlier |
| **Nearest-rank** P85 | 9 days | Observation at rank \(\lceil0.85\times12\rceil=11\) |
| **Nearest-rank** P95 | 14 days | Observation at rank \(\lceil0.95\times12\rceil=12\) |

**Note on percentiles:** Multiple percentile estimation formulas exist, so different statistical tools may produce slightly different figures than **nearest-rank** on small samples. When reporting a number or setting a Service Level Expectation, state the calculation method and dataset window.

Among these 12 observations, **11 items finished within 9 days**, while one took 14 days. Saying "historical P85 is 9 days in this sample" describes history under the chosen method; **it does not guarantee the next item finishes within 9 days with exact 85% probability**.

### 7.2. Why Looking Only at the Average Misleads

If a team reports "average cycle time is 6 days," listeners may assume most stories finish right on day six. Yet the sample includes a 14-day item; the distribution is skewed.

Medians, higher percentiles, and distribution charts clarify variance. **Higher percentiles are not rigid deadlines to force onto every item.** They support risk identification and expectation setting.

When selecting data, check:

- Which items share similar type, size, and completion conditions?
- Is sample size sufficient for stable percentile estimates?
- Have team, process, environment, or measurement shifts occurred?
- Are long-blocked items still unfinished and therefore absent from completed cycle times?
- Are times measured in working days or calendar days, with consistent start points?

## 8. Service Level Expectation and Work Item Age

In flow management, teams can establish a **Service Level Expectation (SLE)**: a data-informed expectation of how long an item takes to traverse the workflow, usually expressed as **a duration and expected probability/proportion**.

Example:

> "For small feature items measured from development start to Done, we currently use an expectation of roughly **85% completing within 9 working days**, based on available history. This sample is still small and will be updated."

This is an **example SLE statement**, not a mandatory quota for every team. With just 12 items like above, explicitly note low precision and never treat it as a contractual warranty.

### 8.1. Work Item Age Spots Late Risks Early

**Cycle time** is finalized only once an item reaches Done. **Work item age** measures elapsed time from start to *now* for active items.

Suppose three items are currently in progress:

| Item | Current age | Compared to sample P85 = 9 days | Appropriate action |
| --- | ---: | --- | --- |
| A — Edit course details | 2 days | Young relative to sample | Monitor normally, ensure unblocked |
| B — Save favorites | 8 days | Approaching historical mark | Check review queue, dependencies, completion path |
| C — Enrollment integration | 11 days | Exceeded historical mark | Swarm to unblock, communicate impact, adjust priority |

**Do not calculate "C definitely has 14 − 11 = 3 days left"** just because the longest past cycle time was 14. Items surviving past earlier milestones require **age-conditioned remaining-time analysis** alongside real item status.

A plain update like "Story C is at 11 days and not yet Done, waiting on integration environment" beats an unfounded promise of an exact finish date.

### 8.2. Avoid Survivorship Bias on Done Work Only

Measuring only items that finished this week can make metrics look great while all difficult items stay stuck in progress. That is **selection/survivorship bias**.

To evaluate delivery capability, inspect simultaneously:

1. Cycle time distribution of completed items.
2. Work item age of unfinished items.
3. WIP levels and where items are blocked.
4. Throughput over time to track system completion output.

Optimizing one metric in isolation does not prove system improvement. Picking only tiny items lowers cycle time while high-value backlog items sit untouched.

## 9. Relationship Among WIP, Throughput, and Cycle Time

In a flow system that is **sufficiently stable and meets required assumptions**, **Little's Law** expresses the relationship among average WIP, average completion rate, and average system residence time:

\[
\text{Average WIP}
=\text{Average Throughput}\times\text{Average Cycle Time}
\]

An example *independent of the data above*: a system averaging **6 items** in progress with average throughput of **3 items/week**—when boundaries and stability hold—yields an approximate average cycle time of:

\[
\frac{6\ \text{items}}{3\ \text{items/week}}
=2\ \text{weeks}
\]

This is a **long-run average relationship**, not a rule that every item takes two weeks or a reliable formula in highly volatile systems.

Conditions to check: identical boundaries, consistent time units, sufficient stability, arrivals not causing unbounded WIP growth, and no continual item re-counting or shifting rules.

**Lowering WIP can reduce waiting and cycle time**, especially when teams juggle too many open items. Yet halving WIP does not automatically double every item's speed: capacity and throughput can also shift if queues starve, external dependencies block work, or skill constraints bind.

### Do Not Optimize WIP by Hiding Work

Moving cards from "In progress" back to "Not started" merely to shrink WIP counts while work is actively underway destroys metric integrity. Flow policies and measurement boundaries must mirror real work.

## 10. Shifts That Invalidate Old Forecasts

Historical data is evidence, not a physical law. When operating conditions shift, update assumptions or segment comparable datasets.

| Change | Possible impact | How to handle |
| --- | --- | --- |
| Headcount or skill changes | Throughput and queues may shift | Use fresh data and check skill dependencies |
| Splitting stories much smaller | Item counts rise without proportional value gain | Standardize item units or group by type |
| Definition of Done changes | Done counts lose comparability | Record change date; avoid direct unannotated comparison |
| Sudden spike in production incidents | Backlog capacity drops, WIP stalls | Classify incidents, update forecasts and priority policies |
| Upcoming work has heavy complex integrations | Cycle time may exceed simple-feature history | Forecast separately by work type or risk model |
| Test automation and CI stabilize | Flow may improve, yet needs observation time | Track post-improvement samples instead of clinging to old history |
| Holidays, peak seasons, market events | Arrivals or available capacity shift | Forecast using real calendars rather than treating all weeks identically |
| Backlog grows continually | "Finish entire backlog" date slips endlessly | Separate agreed target scope from new incoming requests |

### 10.1. "When Will the Backlog Be Empty?" Can Be the Wrong Question

A Product Backlog evolves with learning. Items get added, removed, or reordered from user feedback. If five new items arrive weekly while average throughput is four, **the backlog tends to grow**; forecasting "when the entire backlog ends" becomes meaningless.

A better question:

> "When can we complete **the group of items needed for the enrollment release**, under agreed quality standards and scope boundaries?"

When scope shifts, recalculate remaining work; log assumptions so stakeholders never argue over two different backlogs.

### 10.2. Separate Flows for Truly Different Item Types

Aggregate throughput may mix tiny bug fixes, support requests, large features, and spikes. If the next release consists purely of complex integrations, dividing by overall average item throughput is overly optimistic.

Options include:

- Classify by **work type and comparable Done rules**.
- Review story sizes and split items into fairly consistent, small value slices.
- Simulate separately per class or adjust capacity assumptions—without slicing groups so thin that sample sizes collapse.
- Communicate wider uncertainty if comparable data is lacking.

Segmentation is not for hiding "bad" weeks or hard items; it models **genuine, evidence-backed structural differences**.

## 11. Using Data to Update Forecasts on an Agile Cadence

A lightweight cycle usable weekly or upon major backlog changes:

~~~mermaid
flowchart TD
    A["Define scope and forecast question"]
    B["Gather Done, throughput, cycle time, WIP, age data"]
    C["Check data quality and comparability"]
    D["Calculate scenarios or simulate distributions"]
    E["Share assumptions, milestones, and uncertainty"]
    F["Discuss priorities, scope, risks, and capacity"]
    G["Deliver increments, gather feedback, and update"]
    A --> B --> C --> D --> E --> F --> G --> B
~~~

### Step 1 — Define the Question to Answer

Do not start with "export a pretty chart." Clarify:

- Forecasting **when N items finish** or **how many items finish by date X**?
- Measuring to **Done**, **release**, or **users actively benefiting**?
- Does the recipient need a central mark or a range matching decision risk tolerance?
- Is scope a continuously changing backlog or a clearly bounded target set?

### Step 2 — Collect Data and Check Boundaries

Pull start/completion dates, item types, WIP, work item age, and weekly throughput; check for mislogged statuses, workflow changes, merged/split tasks, and holidays.

Without trustworthy data, **do not claim a delivery probability**. Use expert judgment as initial assumptions while establishing proper measurement to replace guesses with real data.

### Step 3 — Build Forecasts with Fitting Assumptions

- Fixed item set: check **average throughput**, scenarios, and simulation.
- Single-item duration: inspect **cycle time distributions**, percentiles, and work item age.
- High-WIP systems: resolve bottlenecks before trusting raw completion rates.
- Sudden shifts: run varying capacity scenarios or explicitly flag missing current data.

### Step 4 — Discuss Decisions Based on the Forecast

If the deadline is three weeks yet 18 items demand matching the best historical week every single week, the team can:

1. Prioritize slices delivering essential user value.
2. Split items deliverable independently.
3. Lower WIP and clear review/testing queues to raise completion capability.
4. Resolve dependencies or integration risks as early as possible.
5. Negotiate scope, deadlines, or resources with authorized decision-makers.
6. Uphold **Definition of Done** and mandatory safety standards; never fake throughput by redefining "Done."

Do not assume "adding people raises throughput proportionally," as onboarding, skill bottlenecks, and coordination overhead slow gains.

### Step 5 — Update and Check Variance

Each cadence, inspect:

- Actual completed items versus forecast distribution.
- Product discoveries or new requests altering scope.
- Which items are aging in flow and why they are blocked.
- Capacity or quality shifts making old data less relevant.
- Whether forecasts systematically lean optimistic or pessimistic, and why.

When forecasts miss, improve **the model and work system**—do not doctor past data or blame individuals for normal weekly variance.

## 12. Presenting Forecasts So Stakeholders Can Decide

A good forecast report can be very short while carrying full context:

| Component | Illustrative example |
| --- | --- |
| **Question** | When will the 18 core course-enrollment flow items finish? |
| **Done milestone** | Items meet DoD, excluding post-Done release procedures if any |
| **Data** | Last 8 weeks: 4, 5, 3, 6, 5, 4, 5, 4 completed items/week |
| **Central metric** | Average 4.5/week; 18/4.5 gives 4 weeks |
| **Variance** | Sample weeks ranged from 3 to 6 items |
| **Limitations** | Small sample, assumes comparable scope/splitting; excludes major emergent changes |
| **Required decision** | Prioritize must-have slices for enrollment launch; de-risk integrations early |
| **Updates** | Revisit weekly as fresh throughput and WIP arrive |

If a simulation was run, add **actual P50/P85/P95 milestones** and sampling details. If not, present scenarios or central arithmetic and **state clearly that no quantified probability is yet established**.

### Phrasing to Avoid vs. Phrasing to Use

| Avoid saying | Say instead |
| --- | --- |
| "At average speed, it will definitely finish in four weeks." | "Four weeks is our central calculation from current data; variance and assumptions need tracking." |
| "85% of stories finish in nine days, so this story has three days left." | "Historical P85 is nine days; this aging story needs individual status and risk inspection." |
| "Last week only three items finished, so the team is underperforming." | "An integration incident occurred; check blocked work, quality, and variance before judging." |
| "Raising velocity means we can commit earlier." | "Inspect actual throughput, Done quality, work types, and capacity to forecast." |
| "Throughput rose, so product value definitely rose." | "Verify user feedback and outcomes; item count alone does not measure value." |

## 13. Applying Forecasting with Scrum, Kanban, and XP

### 13.1. Scrum: Forecasting Supports Goals Without Replacing the Sprint Goal

In Scrum, the Product Owner is accountable for product value and Product Backlog ordering. Developers select PBIs during Sprint Planning through discussion with the Product Owner based on capacity, work understanding, and Definition of Done. The Scrum Team collaborates on the Sprint Goal.

Throughput and cycle time help discuss what is **likely completable**, yet Scrum **does not mandate** story points, velocity, or a single forecasting technique. The **Sprint Goal is the commitment**, whereas selected items and plans adapt as new insights emerge.

Sprint Review offers a chance to inspect outcomes and adapt the Product Backlog; Sprint Retrospective lets the team examine bottlenecks, DoD, and forecast reliability.

**Note:** When throughput is measured weekly on two-week Sprints, align conversion and sampling rules. Never mix "items/Sprint" with "items/week" in one calculation.

### 13.2. Kanban: Workflow Forecasting and Service Level Expectations

Kanban stresses **WIP, throughput, work item age, and cycle time**, paired with explicit flow policies. This data supports:

- Forecasting when a batch of items may finish.
- Setting cycle time expectations per work type.
- Spotting aging items and queues needing unblocking.
- Adjusting WIP limits, pull policies, and priority rules when urgent work arrives.

A clear SLE states **time unit, probability/expectation, and start/end milestones**. It guides stakeholder conversations without defaulting to a contractual guarantee.

### 13.3. XP: Data Must Reflect Quality Value Delivery

XP emphasizes automated testing, continuous integration, refactoring, fast feedback, and small releases. These cut queues, integration defects, and delivery time for valuable slices.

Forecasting must never reward skipping tests to inflate throughput. Count only items **truly meeting completion standards**, usable by customers, and open to feedback.

| Approach | Helpful data | Decisions supported |
| --- | --- | --- |
| **Scrum** | Throughput, cycle time, capacity, Done item count, impediments | Discussing scope and risk toward Sprint Goal / Product Goal |
| **Kanban** | Throughput, WIP, work item age, cycle time, SLE | Flow forecasting, tuning WIP, and service policies |
| **XP** | Completion flow, integration defects, CI feedback time, small release cycles | Improving engineering practices for safe incremental delivery |

Each approach has its own focus; **never turn one throughput formula into a rigid mandate across every framework**.

## 14. Common Forecasting Mistakes

**1. Treating an average as a guaranteed completion date.** Dividing items by average throughput yields neither probability nor confidence levels.

**2. Confusing throughput with velocity.** Throughput counts Done items over time; velocity sums estimated units completed per Sprint. They are not equivalent, and velocity is not mandatory in Scrum.

**3. Counting "code complete" as Done.** Stories missing DoD create falsely optimistic numbers and hide testing/integration queues.

**4. Continuously shrinking item size while comparing raw counts.** Throughput can climb solely from splitting tasks smaller without proving faster value delivery.

**5. Dropping incident weeks to beautify data.** Rough weeks may reflect real operational risk. Segregate data only with clear assumptions and rationale.

**6. Dividing a growing backlog as if it were fixed.** When items keep arriving, full-backlog forecasts must update or narrow to a defined target scope.

**7. Using Done cycle time while ignoring work item age.** Slow items stuck in progress vanish from completed stats, making everything look fast.

**8. Slapping arbitrary probabilities onto scenario ranges.** "3–6 weeks" from min/max historical throughput is **not** an 85% or 95% confidence interval.

**9. Running many simulations and assuming certainty.** High iteration counts cannot rescue unrepresentative inputs or broken assumptions.

**10. Using cycle time P85 to claim an active story has a few days left.** Aging items need status inspection, blockers analysis, and conditional remaining-time reasoning.

**11. Optimizing metrics instead of the product.** Teams can close more tickets while neglecting quality, security, or user needs.

**12. Hiding uncertainty to please forecast recipients.** Transparent confidence levels and adaptive options yield better decisions than an unfounded "certain" date.

## 15. Case Exercise: Forecasting for Enrollment Launch

An e-learning team has **18 core items** under consideration for enrollment launch. They have eight weeks of Done data:

~~~text
Week:       1  2  3  4  5  6  7  8
Completed:  4  5  3  6  5  4  5  4
~~~

A separate sample of **12 completed items of the same type** has working-day cycle times:

~~~text
2, 3, 4, 4, 5, 5, 6, 6, 7, 8, 9, 14
~~~

Additionally, one integration story has spent **11 working days since starting**, still waiting on review and environment checks. Stakeholders want all 18 items delivered in **three weeks**.

### Questions

1. Compute total throughput and average throughput over the eight weeks.
2. At the average pace, how many weeks does simple division suggest for 18 items?
3. To finish in three weeks, what average weekly throughput is needed? Is this concerning based on data?
4. Using **nearest-rank** percentiles, find the median, P85, and P95 of the 12 cycle times.
5. Can we assert the 11-day-old story will definitely finish in three more days? Why or why not?
6. To state a probability of finishing 18 items before four weeks, what more must the team do?
7. If stakeholders cannot move the enrollment launch date, what options should the team discuss without lowering DoD?

### Solution Hints

**Question 1:** Total \(4+5+3+6+5+4+5+4=36\) items. Average \(36/8=4.5\) items/week.

**Question 2:** \(18/4.5=4\) weeks is a **central division mark**, not a guaranteed deadline.

**Question 3:** \(18/3=6\) items/week. A rate of 6 appeared in only **one of eight weeks**; sustaining it for three straight weeks is noticeably riskier than typical performance—insufficient basis to promise completion.

**Question 4:** Data is sorted ascending. Median is the average of positions 6 and 7: \((5+6)/2=5.5\) working days. Under **nearest-rank**, P85 sits at rank \(\lceil0.85\times12\rceil=11\), equal to **9 days**; P95 sits at rank \(\lceil0.95\times12\rceil=12\), equal to **14 days**.

**Question 5:** No. An item open 11 days without Done must be examined via **work item age**, review wait reasons, integration risks, and actual status. Subtracting 11 from 14 merely subtracts from the sample maximum—**not a remaining-time forecast**.

**Question 6:** The team can run a **how many** simulation for four weeks by repeatedly sampling historical weekly throughput, summing completed items per trial, and computing the share reaching **at least 18 items**. State assumptions: representative sample, stable Done criteria, fixed item count, comparable weeks. Without running the simulation, never publish probabilities.

**Question 7:** Clarify which items are **truly essential** for learners to register successfully; prioritize value slices, split large items into usable pieces, clear review/integration queues, limit WIP, and discuss staffing or phased rollout. Any commitment changes require authorized agreement; **never drop testing or lower the Definition of Done** to hit an artificial milestone.

### Extension Exercise: Asking the Right Risk Questions

Suppose next week the team finishes only two items due to a security incident. Rewrite the forecast report covering: **remaining items, what data changed, which assumptions broke, scope options, and the next update checkpoint**. Never cling to the old average and keep promising "done in exactly four weeks."

## 16. Pre-Publication Forecast Checklist

Before sending a forecast milestone to the Product Owner or stakeholders, ask:

1. **Is the question clear?** When will N items finish, or how many finish before date X?
2. **Is the milestone clear?** Measuring Done, release, or user-received value?
3. **Are boundaries aligned?** Start point, end point, item types, and time units defined?
4. **Is data reliable?** Any logging errors, workflow shifts, merged/split items, or omitted outlier weeks?
5. **Is scope stable or controlled?** Will items be added, or must the forecast isolate a target subset?
6. **Is variance accounted for?** Beyond averages, did we inspect distributions, item age, WIP, and queues?
7. **Are scenarios and probabilities separated?** Did an actual simulation run before publishing P50/P85/P95?
8. **Are assumptions reasonable?** Work types, capacity, DoD, and operational load comparable to history?
9. **Are adaptation options ready?** If the forecast shifts, how will the team adjust scope, priority, or bottlenecks?
10. **Is the outcome valuable?** Is the focus delivering quality software and user outcomes rather than merely counting items?

**Remember:** **Throughput** helps forecast volume completed over time; **cycle time** describes completion duration distributions; **work item age** flags risks in unfinished work; **WIP** and flow policies explain why items wait. Trustworthy forecasts need clearly bounded data, candid uncertainty, and empirical updates. Agile does not demand perfect prediction—it helps teams **make better decisions when the future is uncertain**.

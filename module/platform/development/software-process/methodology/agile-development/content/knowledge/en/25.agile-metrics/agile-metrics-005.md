# Measuring Cycle Time, WIP, and Throughput

An online learning platform development team completed 12 user stories in the past Sprint. The Product Owner sees Done items rising and thinks the team is faster. Yet Developers notice many items waiting for code review, integration testing, and decisions on learning-progress data. PBIs started early in the Sprint are often still unfinished by Sprint Review; new work keeps getting pulled while old work stays stuck.

**"How much did the team get done?"** is only half the question. To improve the flow of value creation, you must also know:

- **How long does a started item take to finish?** — *Cycle time*.
- **At a given moment, how many items are in progress and unfinished?** — *Work in Progress (WIP)*.
- **In a given period, how many items actually finished?** — *Throughput*.

These three metrics help teams observe workflow instead of relying on feelings of "very busy" or "closing lots of tickets." However, **no single metric proves the product creates value, meets the Definition of Done, or satisfies users**. Measurements are trustworthy only when the team sets consistent measurement boundaries, verifies data quality, and discusses context before deciding.

This lesson belongs to the **Agile Metrics** chapter of the **AGILE_DEVELOPMENT** module: understanding Agile values and principles, practicing user stories, backlog, Scrum, Kanban, XP, and measuring workflow to adapt through early feedback, incremental product delivery, and continuous improvement.

## 1. Learning Objectives

After this lesson, you can:

- Accurately define **cycle time, WIP, and throughput**, including units, start/finish points, and system scope.
- Distinguish **cycle time, lead time, work item age, blocked time, touch time**, and **flow efficiency**.
- Compute item cycle time, period throughput, and point-in-time WIP from sample data.
- Analyze **medians, distributions, percentiles, and Service Level Expectation (SLE)** instead of reporting only averages.
- Explain the relationship among WIP, throughput, and cycle time via **Little’s Law**, noting conditions and limitations.
- Read **cumulative flow diagrams (CFD)**, cycle time scatterplots, and throughput trends to ask questions about bottlenecks.
- Use **work item age** to spot in-progress work at risk of getting stuck before it reaches Done.
- Produce a **conditional forecast** from historical throughput, distinguishing forecasts from commitments and deadlines.
- Design measurements suited to Scrum or Kanban while preserving Increment quality per Definition of Done.
- Avoid perverse optimizations such as **artificial ticket splitting, lowering Done standards, hiding work to keep WIP pretty**, or ranking individuals by ticket counts.
- Propose a workflow-improvement experiment and specify evaluation signals afterward.

## 2. What Questions Does Workflow Measurement Answer?

### 2.1. A Workflow Is Not a List of Every Busy Activity

An item might pass through states like:

```text
Backlog -> Ready -> In Progress -> Review -> Verification -> Done
                       _____________ WIP ___________/
```

This diagram is only an **example workflow**; there is no fixed set of columns mandated for every team. Items transition across states according to published policies. What matters is that from when work **starts being processed** until it **actually finishes**, it includes active work, waiting for review, waiting for testing, or being blocked.

Teams want to know:

1. **Completion capability:** at what pace do items cross the Done boundary?
2. **Requester waiting time:** how long does an item take once started?
3. **Concurrent open work:** how many items consume attention and capacity?
4. **Stability:** how much does completion time vary across items?
5. **Predictability:** based on current data, what can be said about remaining items?
6. **Improvement:** where is the system waiting, and what is worth trying to reduce waiting?

### 2.2. Three Metrics Answer Three Different Questions

| Metric | Question | Example unit | Subject measured |
| --- | --- | --- | --- |
| **Cycle time** | "How long did a started item take to finish?" | Hours or calendar days per item | **Completed** items |
| **WIP** | "Right now, how many items have started yet are unfinished?" | Items at a point in time | **Open items in the flow** |
| **Throughput** | "How many items finished in this period?" | Items/day, items/week | Count crossing the **Done** boundary |

For example, a team has **WIP = 8 items**, finishes **5 items/week**, and has a median cycle time of **9 days**. All three numbers can coexist. From that alone you cannot infer "each Developer completes 1.6 tickets" or "users will receive five big features every week."

### 2.3. What These Three Metrics Do Not Tell You

They do not directly answer:

- Do users get the right problem solved?
- Are quality and security met?
- Are items similar in size/difficulty?
- How much work was canceled, paused, or shifted state?
- Does a production bug severely impact users?
- Is the team neglecting operational work to boost feature throughput?
- Is the Product Goal progressing?

Therefore, **flow measurement must be paired with quality signals and outcomes**, never used as a substitute for product feedback.

## 3. Define the Measurement System Before Collecting Numbers

### 3.1. "Start" and "Finish" Must Have Rules

In one team, "start" might be moving a PBI to `In Progress`, a Developer picking it up, or logging initial work. For cycle time, choose **a boundary reflecting that work has genuinely been pulled into the system** and apply it consistently.

Similarly, "finish" should not be merely "coding complete" if the item still needs review, testing, and integration. For example:

> **Start:** when a PBI is pulled from `Ready` to `In Progress` per team policy.
> **Finish:** when the PBI meets **Definition of Done**, is integrated, and is marked `Done`.

This boundary measures **workflow time from development start to Done**. If you want to measure from customer request or to user release, that is a different measure and needs a distinct name.

### 3.2. Calendar Hours or Calendar Days?

Options include:

- **Continuous calendar hours:** suits systems with many small items.
- **Calendar days:** easy for comparing multi-day development items.
- **Working days:** sometimes useful, yet requires explicit holidays, weekends, timezones, and off-hours policies.

Do not measure cycle time in working days and compare directly against throughput in calendar days without explaining the difference. In this lesson, primary examples use **relative calendar days** for consistent math.

### 3.3. Defining a "Work Item"

Teams must state what is counted:

- PBIs meeting DoD.
- Bug-fix tickets.
- Support items.
- Deployment changes.
- Batches of work per team service.

**One ticket is not automatically one unit of value or effort equivalent to another ticket.** If a team starts splitting PBIs into many tiny tickets, throughput can rise while delivered value stays flat.

### 3.4. Segmenting by Work Type When Needed

A team might track:

| Work type | Example | Reason to segment |
| --- | --- | --- |
| **Feature** | "Resume lesson" slice | Evaluate flow creating new capability |
| **Bug** | Progress-save defect | See quality's impact on capacity |
| **Risk/security** | Patch access-control check | Prevent urgent work from being hidden |
| **Technical debt** | Refactor access-permission policy | Track investment in keeping code changeable |
| **Operations** | Fix CI pipeline, support migration | See how real team capacity is spent |

Categorization helps **explain differences**, not build multiple scoreboards forcing every type to share identical speed.

## 4. Cycle Time: Elapsed Time of an Item

### 4.1. Definition and Formula

If an item starts at time `S` and finishes at `F` in the same timezone/unit:

```text
Item cycle time = F - S

Example:
  start: start of day D3
  finish: start of day D8
  cycle time = 8 - 3 = 5 calendar days
```

This is a **point-in-time** convention: finishing right at the start of D8 does not add all of D8. If a tool counts inclusively across both start and end dates, displayed numbers can differ by one unit. Do not compare reports using two different conventions without normalizing.

### 4.2. What Waiting Intervals Are Inside Cycle Time?

An illustrative PBI:

| Phase within chosen boundary | Duration |
| --- | ---: |
| Developer performs main work | 1 day |
| Waiting for available reviewer | 3 days |
| Review and addressing comments | 0.5 days |
| Waiting for integration environment | 1 day |
| Testing and integration complete | 0.5 days |
| **Total cycle time** | **6 days** |

Illustrative "hands-on" time totals **2 days**, while waiting time is **4 days**. This example shows **cycle time is not Developer effort**. Measuring only coding time misses most of the time users wait.

### 4.3. Distinguishing Cycle Time and Lead Time

These two terms are often used differently across Kanban, Lean, and tools. A common convention:

- **Lead time:** from request arrival or service commitment until completion.
- **Cycle time:** from when work **actually starts** until completion.

For example, a request sits in the backlog 10 days before being pulled into In Progress; then it takes 6 days to reach Done.

```text
Day 0         Day 10           Day 16
  |-------------|----------------|
  Request       Start            Done

Lead time (from request): 16 days
Cycle time (from start): 6 days
Time before start: 10 days
```

If a team uses different terms, state **which pair of milestones is measured**, rather than arguing over labels.

### 4.4. Cycle Time Differs from Elapsed Time, Touch Time, and Effort

| Term | Refers to | Example |
| --- | --- | --- |
| **Elapsed time** | Actual time between two points | 6 calendar days |
| **Cycle time** | Elapsed time between published Start and Done points | 6 calendar days from In Progress to Done |
| **Touch time / active time** | Intervals with actual hands-on creation or verification | About 2 actual working days |
| **Blocked/waiting time** | Intervals in flow unable to progress | 4 days waiting on review/environment |
| **Effort** | Work expended, additive across people | 3 people × 2 hours = 6 person-hours |
| **Lead time** | Time requester waits per chosen milestone | 16 days from when request was logged |

An item worked on by two Developers for one day may consume **2 person-days of effort**, yet cycle time remains roughly **one day**, not two. These quantities answer different questions.

## 5. Reading Cycle Time Distributions: Do Not Use Averages Alone

### 5.1. Why Averages Can Hide Problems

Suppose five items took **2, 3, 3, 4, and 18 days**.

- **Mean:** (2 + 3 + 3 + 4 + 18) / 5 = **6 days**.
- **Median:** **3 days**.
- **Longest value:** **18 days**.

Saying only "average 6 days" hides that most items finish fast while one item got badly stuck. An 18-day case could be:

- An external dependency issue.
- A much larger item.
- Changing requirements.
- Waiting on data or security decisions.
- A multi-layer bug investigation.

**Distributions and long-tail cases** usually provide better improvement signals than a lone average.

### 5.2. What Is a Percentile?

A percentile indicates **what share of completed items had a cycle time at or below a threshold** in the examined sample. For example, "85% of items reached Done within 10 days" is a historical description when data and boundaries are consistent.

On small samples, tool percentile formulas differ (interpolation vs. nearest-rank). State the **method**, and do not interpret a 10-item sample as an ironclad law for the future.

### 5.3. Service Level Expectation (SLE)

In Kanban guidance, an **SLE** is an expectation for how long an item takes from Start to Finish, often stated as:

> "We expect **85%** of items of this type to finish in **10 calendar days or less**, based on historical observations and current conditions."

An SLE is a **probabilistic expectation**, not a promise that every item will definitely finish within 10 days. Use SLE to:

- Discuss expectations with requesters.
- Spot items aging abnormally.
- Find stuck cases needing support.
- Review work policies and system capacity.

Without suitable historical data, teams can begin with a **provisional estimate noting assumptions** and refine once evidence arrives.

### 5.4. Watch Out for Unfinished Items

A report pulling cycle time only for Done items **does not fully see very old open work**. If a team finishes many small items while leaving several large ones stuck for weeks, the Done average can look better while WIP ages.

Hence, inspect **work item age of open items** alongside **cycle time distribution of completed items**.

## 6. WIP: Items Currently Being Worked On

### 6.1. Point-in-Time Definition

**Work in Progress (WIP)** is the number of items **started yet not finished** at an observation timestamp, per the team's published workflow boundary.

```text
WIP at time t =
  count of items with Start <= t
  and without Finish <= t
```

Equivalent phrasing for timestamped data:

```text
WIP(t) = items satisfying Start <= t < Finish,
         plus items with Start <= t and no Finish yet.
```

Both expressions agree only when states have no undefined exceptions such as canceled items or transfers out of the system. Teams need clear policies for those cases.

### 6.2. Blocked Is Still WIP

An item that started yet waits for a decision, review, or external system usually remains WIP because it:

- Has not yet produced a Done Increment.
- Still demands attention and coordination.
- Can trigger context switching.
- Increases requester waiting time.

**Never move a blocked item back to Backlog just to shrink dashboard WIP** when the team still remains committed to delivering it. If work is genuinely **canceled or returned to unstarted**, log that event transparently rather than erasing history arbitrarily.

### 6.3. WIP vs. WIP Limit

- **Actual WIP:** how many items are currently open inside the measured zone.
- **WIP limit:** a policy capping how many items may stay open in one state or the entire system.

For example, `In Progress` has a WIP limit = 3 yet holds four items. That is a prompt to talk: is there an urgent incident, unclear policy, hidden items, or is the team opening too much work?

**A WIP limit is not a punitive quota.** Its purpose is encouraging the team to **finish old work, focus help on bottlenecks, and cut context switching**. Exceptions should be made explicit and reviewed, especially for urgent incidents.

### 6.4. Why High WIP Often Accompanies Long Waits

When a team opens too much work at once:

- Each item competes for Developer, reviewer, and environment time.
- People helping finish item A get pulled to B and C.
- Review and testing queues build up.
- Open decisions keep many contexts in mind.
- Integration piles into large batches.

You cannot say **every** high-WIP system comes from "laziness in finishing"; WIP can spike from slow external services or sudden demand. Still, WIP is an **early signal to ask where flow is congested**.

### 6.5. Where to Limit WIP

Limits can apply:

- Per column like `In Progress` or `Review`.
- Across the entire zone from Start to Done.
- By specific work type or capacity group.
- Under an expedite service policy for urgent work.

Local limits must fit the **entire flow**. Cutting WIP in In Progress by dumping dozens of items into Review does not actually lower total WIP. Inspect both **WIP by state and whole-system WIP**.

## 7. Throughput: Items Actually Completed

### 7.1. Period Definition

**Throughput** is the **number of items crossing the Finish/Done boundary** within a defined time interval.

```text
Throughput in [A, B) =
  count of items with Finish >= A and Finish < B

Example:
  week 1: 6 items Done
  week 2: 8 items Done
  week 3: 5 items Done
```

When reporting by day/week, specify **timezone and period boundaries**. Items finishing right on a boundary require a consistent rule so nothing is double-counted or dropped.

### 7.2. Do Not Substitute Effort or Story Points for Item Throughput

Suppose a team finishes:

- Two 3-point PBIs.
- One 8-point PBI.
- One 13-point PBI.

Then **PBI throughput** is **4 items**, while **total story points** under that estimation scheme is **27 points**. They have different units and purposes.

Story points are often used to discuss relative size in some Scrum teams. They are not an objective measure of value or effort and cannot be compared directly across teams. **Item throughput** does not erase size differences either; if used for forecasting, the team must understand slicing practices and historical variance.

### 7.3. Throughput Fluctuates

Eight-week history example:

| Week | Items Done |
| --- | ---: |
| 1 | 6 |
| 2 | 8 |
| 3 | 7 |
| 4 | 9 |
| 5 | 5 |
| 6 | 8 |
| 7 | 7 |
| 8 | 6 |
| **Total** | **56** |

**Average:** 56 / 8 = **7 items/week**. Yet one week had only **5**, another **9**. Treating "7" as a rigid commitment ignores variability.

More helpful information: under this context and slicing style, recent history runs around **5–9 items/week**, averaging 7. Do not turn a small observed range into a **statistical confidence interval** without proper analysis and data.

### 7.4. Do Not Reward Artificial Ticket Splitting

If one PBI that should be a single valuable slice gets split into ten "rename variable" tickets, throughput can jump from 1 to 10 while users receive no extra value. Therefore:

- Anchor Finish to genuine Done criteria.
- Keep item-slicing policies consistent.
- Categorize work types when needed.
- Inspect quality and outcomes.
- Never use throughput as an **individual quota**.

## 8. A Complete Dataset to Compute All Three Metrics

We use **10 hypothetical items** from a team building learning features. Days D1, D2, ... denote **relative calendar-day starts**. For example, D1 → D3 means **2 days**, not adding an extra day for D3.

### 8.1. Start and Finish Event Table

| Item | Start | Finish | Cycle time (calendar days) | Work type |
| --- | --- | --- | ---: | --- |
| A | D1 | D3 | 2 | Progress slice |
| B | D1 | D5 | 4 | API testing |
| C | D2 | D6 | 4 | Bug fix |
| D | D3 | D8 | 5 | UI slice |
| E | D5 | D9 | 4 | Bug fix |
| F | D6 | D11 | 5 | Technical improvement |
| G | D8 | D12 | 4 | Data slice |
| H | D10 | D14 | 4 | UI slice |
| I | D11 | D17 | 6 | API integration |
| J | D13 | D18 | 5 | Security slice |

In this example, **all items have finished** at a point after D18. Numbers are designed to teach calculation; they are not real team or product statistics.

### 8.2. Computing Cycle Time

Set of durations:

```text
A=2, B=4, C=4, D=5, E=4,
F=5, G=4, H=4, I=6, J=5

Sum = 2 + 4 + 4 + 5 + 4 + 5 + 4 + 4 + 6 + 5
    = 43 item-days

Mean = 43 / 10 = 4.3 days/item

Sorted:
2, 4, 4, 4, 4, 4, 5, 5, 5, 6

Median = (5th value + 6th value) / 2
       = (4 + 4) / 2 = 4 days
```

Note: the median is **4 days** for this set, not 4.5 days. If data changes, recalculate rather than guessing.

### 8.3. Computing WIP at the Start of D12

Rule for an item being WIP at time `t`:

> Started at or before `t` and not yet finished at that time.

At the **start of D12**:

- **H:** Start D10, Finish D14 → **open**.
- **I:** Start D11, Finish D17 → **open**.
- **G:** Finish D12 → **finished right at the start of D12**, no longer WIP.
- **J:** Start D13 → **not yet started**.

Items A–F are already Done.

Thus:

```text
WIP at start of D12 = 2 items (H and I)

Work item age of H = D12 - D10 = 2 days
Work item age of I = D12 - D11 = 1 day
```

WIP is a **snapshot at one moment**, not "items that touched the week." To get average WIP, sample WIP at defined intervals or compute from exact time spent inside the flow.

### 8.4. Computing Throughput Over Three Relative Weeks

Define three non-overlapping periods:

- **Week 1:** Finish at D1 up to before D8.
- **Week 2:** Finish at D8 up to before D15.
- **Week 3:** Finish at D15 up to before D22.

| Period | Items finished in period | Throughput |
| --- | --- | ---: |
| D1 ≤ Finish < D8 | A (D3), B (D5), C (D6) | **3** |
| D8 ≤ Finish < D15 | D (D8), E (D9), F (D11), G (D12), H (D14) | **5** |
| D15 ≤ Finish < D22 | I (D17), J (D18) | **2** |
| **Three periods** | **10 items** | **10** |

Illustrative average: 10/3 ≈ **3.33 items/week** across three periods. Because the last period had only two items in the example and the system stopped at D18, do not treat 3.33 as proven steady capability.

### 8.5. SLE from This Historical Sample

By the **nearest-rank** method over 10 completed durations, the 85th percentile position is:

```text
ceil(0.85 × 10) = ceil(8.5) = position 9
Value at position 9 in sorted list = 5 days
```

In this sample, **9/10 items = 90%** had cycle time **≤ 5 days**. A **provisional** SLE could be stated such as "expect at least 85% of items of this type to finish in roughly 5 calendar days or less," yet **10 items is a very small sample** and several work types are mixed. Before using it for external decisions, gather more homogeneous data and check stability.

### 8.6. What Must Not Be Inferred

From those 10 items, **do not** conclude:

- Every future item is guaranteed Done in 6 days.
- Each Developer produces 3.33 items/week.
- All work types share the same size.
- The team is building the highest-value things.
- No very old items exist because the average is only 4.3 days.
- A low-item week happened due to "lack of effort."
- A 4.3-day cycle time proves a release happens in exactly 4.3 days.

A dataset is only helpful when the question **matches its definitions and representativeness**.

## 9. Work Item Age: Spotting Long Waits Before Done

### 9.1. Why Measure Unfinished Work?

**Cycle time only becomes final after an item passes Finish**. When a PBI sits in Review on day 12 unfinished, it does not appear in the completed-item cycle time distribution, even though it might be the biggest risk.

**Work item age** is the elapsed time from Start of an **unfinished** item to the present moment.

```text
Work item age(t) = t - Start
applies to items started yet not finished at t
```

If an item starts at the start of D4 and is still unfinished at the start of D10, its age is **6 days**. This is **not** the item's final cycle time, because it is not yet complete.

### 9.2. Combining Age with SLE

Suppose a team has a provisional SLE "85% of items of this type reach Done in ≤ 8 days." An item aged **7 days** warrants early inspection: what is it waiting on, can anyone help, are there important exceptions?

An item aged **9 days** does not mean the assignee "did poorly" or "100% failed." It is a signal of **an item that exceeded expectations**, needing root-cause investigation and forecast communication.

### 9.3. Aging WIP Technique

A brief board discussion might ask:

1. Which item is **oldest**?
2. Which item is near or past SLE?
3. Whom, which system, decision, or verification is it waiting on?
4. Can someone else help **finish the old item** before pulling new work?
5. Is the item too big, needing a smaller slice that can safely reach Done?
6. Should requesters be informed of uncertainty or revised expectations?

**Never use work item age to pressure people into rushing past DoD.** If a real blocker exists, prioritize removing the systemic cause.

## 10. Relationship Among WIP, Throughput, and Cycle Time

### 10.1. Little’s Law in Practice

A stable workflow system under suitable conditions can be described by **Little’s Law**:

```text
Average WIP = Average throughput rate × Average cycle time

Equivalently:
Average cycle time = Average WIP / Average throughput rate
```

Use **consistent units**. If throughput is items/week, cycle time must be in weeks; multiplying yields items.

Illustrative example of **a hypothetical stable system**:

```text
Average WIP = 6 items
Average throughput = 3 items/week

Corresponding average cycle time:
6 items / (3 items/week) = 2 weeks
```

This does not mean "every item reaches Done in exactly two weeks." It is a **relationship of long-run averages** under applicability conditions, not a commitment formula for individual PBIs.

### 10.2. Key Conditions and Assumptions

When applying Little’s Law to Agile flows, pay close attention to:

- **Consistent system boundaries:** WIP, Start/Finish, and throughput cover the same set of items.
- **Relative stability within the window:** not endlessly accumulating WIP while throughput fails to keep pace.
- **Conservation of work:** items entering, exiting, canceled, or routed away are accounted for clearly.
- **Sufficiently useful observation window:** avoid taking one unusual day as a long-run average.
- **Homogeneous work or appropriate segmentation:** wide variance in size and policies can make relationships unpredictable.
- **Unmanipulated data:** data integrity is a basic prerequisite.

Mathematically, Little’s Law is a very general relationship for stable flow systems when properly defined; **practical application to forecasting** still requires checking representativeness, variability, and measurement boundaries.

### 10.3. Cutting WIP Can Reduce Waiting, Yet It Is No Magic Trick

If throughput holds relatively steady while average WIP falls, Little’s Law suggests average cycle time may drop. However:

- Cutting WIP by withholding help or ignoring blocked work can reduce throughput.
- If a real bottleneck is left untouched, lowering WIP in another column may not improve overall flow.
- If work types change, before–after comparisons lose comparability.
- Dropping tests makes cycle time prettier while users suffer more bugs.

Hence, **limit WIP intentionally, observe the system, and protect quality**.

### 10.4. Do Not Use Little’s Law to Estimate Every Story

Suppose a team has average WIP 6, throughput 3/week, and average cycle time 2 weeks. A complex new PBI with partner dependencies and migrations **is not guaranteed** to take two weeks.

Average relationships support **discussing system capability**, not replacing risk assessment for specific items.

## 11. Reading Workflow Charts

### 11.1. Cumulative Flow Diagram (CFD)

A **CFD** typically plots cumulative items over time, stacked by workflow state. It helps observe:

- WIP via the **vertical distance between the started line and finished line** under the same boundary.
- Completion pace via the slope of the Done line.
- Which period accumulates queues when a state band widens.
- Whether flow stabilizes after changing WIP limits or policies.

Conceptual diagram example:

```text
Cumulative items
^
|                           Started  /------
|                      ____/         /
|                 ____/    WIP      /
|            ____/                 /
|       ____/  Done          _____/
|  ____/                 ___/
|_/_____________________/________________> Time

Distance between Started and Done reflects WIP backlog
under the measurement boundary in use.
```

In real CFDs, charts typically display **stacked state bands**. The ASCII sketch only suggests trend inspection, not replacing a quantified CFD.

### 11.2. Questions to Ask About a CFD

- **Review band widening:** are there enough reviewers, tests, or decision authority?
- **Started line rising faster than Done:** is the team opening more work than it can finish?
- **Two lines roughly parallel:** is WIP staying steadier?
- **Flat Done line for a stretch:** blockers, incidents, oversized items, or missing Done updates?
- **Verification band unusually thick:** is integration testing or the test environment congested?
- **Done line jumping in one big step:** did the team batch items to the last day of the Sprint, or update tools late?

Never conclude from the shape alone; **read the board, inspect concrete items, and talk with the people doing the work**.

### 11.3. Cycle Time Scatterplot

A scatterplot can plot:

- Horizontal axis: Finish timestamp.
- Vertical axis: cycle time of Done items.
- Each dot: one completed item.

Dots sitting very high show extended duration; downward-shifting dots may suggest improvement. Still, check whether the team **changed how items are split or work types**.

### 11.4. Weekly Throughput Chart

A bar chart of weekly Done items shows variability and trends. Avoid forcing a straight target line. When a week is unusually low, check:

- Fewer working days?
- Unexpected incidents?
- Larger items or more dependencies?
- Blocked environment or review?
- Changed Definition of Done?
- Done items updated late in the tool?

**Charts do not replace conversations about causes and improvements.**

## 12. Common Pattern Signals When the Three Metrics Move

| Observation | Hypothesis to check | Possible experiment |
| --- | --- | --- |
| **WIP rises, throughput roughly flat** | Team opens more work while bottleneck stays unchanged | Pull fewer new items, focus on finishing, locate queues |
| **Cycle time rises, throughput drops** | Review, environment, or dependencies congested; or larger items | Inspect oldest items, slice smaller, fix bottleneck |
| **Throughput rises, regression bugs rise** | Possibly splitting tickets too small or lowering quality | Audit DoD, tests, outcomes, and work mix |
| **One-week throughput drop, steady WIP** | Possibly normal variance or longer items | Compare multiple periods, distribution, and work types |
| **Done cycle time drops while aging WIP rises** | Small items finish first, large ones stay stuck | Track age, address old items and blockers |
| **Low WIP, low throughput** | Insufficient capacity, lack of Ready input, or blockers | Inspect wait points; do not blindly inflate WIP |
| **High WIP in Review** | Single reviewer, big PRs, unclear review rules | Pairing, smaller PRs, auto-formatting, cross-train reviewers |
| **Low WIP, steady cycle time, users unhappy** | Fast system building the wrong value | Discover needs, review Product Goal and validation |
| **High throughput at Sprint end, very low earlier** | Work/verification batched, late status updates | Split PBIs smaller, integrate regularly, check DoD continuously |

This table offers **investigation prompts**, not causal proof from three numbers. One symptom can stem from multiple mechanisms.

## 13. Improving Flow via WIP Limits and Focus on Finishing

### 13.1. "Stop Starting, Start Finishing"

A practical Kanban principle is **prioritizing finishing active work** instead of continually opening new items while queues remain full.

Example:

- Review column has four PRs with only one reviewer.
- Two Developers in In Progress finish coding and plan to pull two new PBIs.
- Instead, the team checks whether they can pair on reviews, add tests, and clear blockers to bring existing PBIs to Done.

Developers cannot always review highly specialized areas directly, yet they can still help **reduce preparation work, reproduce bugs, split PRs, write verifications, or share knowledge**.

### 13.2. Limiting WIP Does Not Remove Urgent Handling

A policy can specify:

> "The entire flow from In Progress to Done has a normal limit of 5 items. For an urgent security incident, one expedite item may be opened by shared decision; we record its impact on open work and review afterward."

The aim is **transparent exceptions**. Never allow an unlimited expedite lane to starve normal items forever.

### 13.3. Slicing PBIs by End-to-End Value

A PBI like "comprehensive personalized learning system" can drag due to many dependencies. Slice by real vertical value:

1. Learner resumes latest lesson on same device, respecting permissions.
2. Learner sees basic course progress.
3. Learner syncs progress across two devices.
4. Learner receives toggleable next-study suggestions.

Each chosen slice must **meet the Definition of Done** and deliver usable behavior. Do not split into "API Done," "UI Done," and "DB Done" and count three tickets toward product throughput before any end-to-end capability works.

### 13.4. Purposeful Swarming

When an item near Done gets blocked, two or three members can focus to help:

- One person reproduces the failure.
- One person adds an integration test.
- One person checks the API contract.
- The team verifies the change satisfies DoD.

**Swarming does not mean crowding everyone onto one task when they cannot help.** Focus on the specific bottleneck and needed skills.

## 14. Forecasting with Historical Throughput

### 14.1. Distinguishing Forecast and Commitment

- **Estimate:** rough assessment of size or effort, carrying uncertainty.
- **Forecast:** future projection based on data, models, and assumptions.
- **Goal/target:** result the team aims to achieve.
- **Deadline:** date constraint to heed, often external.
- **Commitment:** contextual pledge toward a goal or obligation; not every forecast is certain.

A forecast like "21 remaining items will finish in three weeks" is credible only if conditions and variance are disclosed. **Never turn an average into an unchangeable contract.**

### 14.2. Rough Forecast Example from Eight Weeks

Using the throughput series: **6, 8, 7, 9, 5, 8, 7, 6** items/week.

- Sum: 56.
- Mean: 7 items/week.
- Assumed remaining items: 21.
- Rough linear estimate: 21 / 7 = **3 weeks**.

Yet if next week finishes only 5 items, three weeks might yield 15; even at 9 items/week, reaching 21 takes at least three weeks. Under higher risk, stating **"roughly three to five weeks assuming similar throughput conditions"** is more honest than a fixed delivery date, though this range **is not a statistically computed confidence interval**.

### 14.3. Why Item-Count Forecasting Has Limits

- Items vary in size.
- Undiscovered work may lurk in the backlog.
- Requirements can shift.
- Urgent work can consume remaining capacity.
- Old WIP items may be unusually large or aged.
- Staffing, environments, or DoD may change.
- Done recording may be inconsistent.

Forecasting helps clarify **scope, conditions, and uncertainty**, not hide them.

### 14.4. Throughput Monte Carlo: When Data Suffices

A common flow-forecasting method is **Monte Carlo simulation**:

1. Select historical throughput matching work types and recent conditions.
2. Sample period throughput rates to generate many future scenarios.
3. In each scenario, accumulate Done items until remaining scope is met.
4. Record the number of periods required.
5. Inspect the outcome distribution: e.g., 50%, 85%, or 95% marks depending on risk conversations.

Simulation **does not guarantee an accurate forecast**. If historical data is unrepresentative, workflows change, WIP is aging, or demand keeps arriving, running thousands of trials merely produces **precise-looking numbers built on flawed assumptions**.

### 14.5. Forecasting Delivery Dates Differs from Item Completion

If DoD ends before release, Done PBI throughput does not automatically answer "when will all users get the feature?" Consider:

- Conditional release verification.
- Deployment and release cadence.
- Feature flags or cohort rollouts.
- Data migrations, compliance, and support readiness.
- Actual time for users to reach the feature.

**Flow forecasts and release plans must connect, not be equated.**

## 15. Cycle Time, WIP, and Throughput in Scrum

### 15.1. Scrum Does Not Mandate These Three Metrics as Rules

*The Scrum Guide 2020* defines the Scrum Team, events, artifacts, and commitments. It does not require a specific cycle time/WIP/throughput dashboard. However, Scrum teams **can use flow signals to support inspection and adaptation**, especially when wanting to cut unfinished work.

### 15.2. Sprint Planning: Weighing Capacity and Variability

When selecting PBIs for a Sprint, Developers can inspect:

- In recent Sprints, how many PBIs met DoD?
- Do any in-progress items have concerning ages?
- Are there recurring review/test bottlenecks?
- Is there mandatory security, operational, or technical upgrade work?
- Should fewer PBIs be opened concurrently to boost completion odds?

**The Sprint Goal matters more than stuffing capacity with tickets.** Do not use historical throughput to force a Done story quota when conditions change.

### 15.3. Daily Scrum: Focusing on Flow and Sprint Goal

A Daily Scrum conversation might ask:

- Which item is closest to finishing and needs help reaching DoD?
- Which item is oldest relative to SLE/expectations?
- What blockers threaten the Sprint Goal?
- Should we pause pulling new work to clear a bottleneck?
- How do Developers need to adapt the Sprint Backlog plan?

Flow measures can **elevate discussion quality**, yet never replace Developers' self-management.

### 15.4. Sprint Review: Connecting to Value

The Product Owner and stakeholders inspect:

- Which Increments met DoD?
- Did changes address user needs?
- What changed in the product environment?
- Does new feedback call for Product Backlog adjustments?
- What risks remain to address?

High throughput does not prove Product Goal progress. A Sprint completing fewer PBIs while solving a critical safety issue can create more value than closing many minor tasks.

### 15.5. Sprint Retrospective: Experimenting to Improve Flow

Suppose a Retrospective finds:

- Most WIP sits in Review.
- Items exceeding SLE all wait on one reviewer.
- PBIs are sliced too large.
- CI occasionally spends hours rerunning flaky tests.

The team chooses an experiment such as **early pair reviews and smaller PRs**, then watches effects on **age, cycle time, throughput, and regression defects** over a few Sprints. Do not judge effectiveness merely because one week closed many tickets.

## 16. In Kanban: Three Metrics Tied to an Explicit System

### 16.1. Four Flow Metrics in the Kanban Guide

*The Kanban Guide* describes a **minimum set of flow metrics**:

1. **WIP:** number of work items started yet unfinished.
2. **Throughput:** number of work items finished per unit of time.
3. **Work Item Age:** elapsed time of an item currently in WIP.
4. **Cycle Time:** time a finished item took from Start to Finish.

This lesson focuses on the **three titled metrics** and uses **work item age** to cover the view of unfinished work.

### 16.2. Definition of Workflow (DoW) Keeps Measurements Consistent

In Kanban, a **Definition of Workflow** clarifies points such as:

- Which work items belong to the flow?
- When is an item considered **Started**?
- When is an item considered **Finished**?
- States and how they connect.
- How WIP is controlled.
- Policies governing how work moves through the flow.
- System SLE, when suitable data/assumptions exist.

When Start/Finish boundaries are vague, every chart of cycle time, age, and throughput risks misinterpretation.

### 16.3. Flow Does Not Mean "Always Smooth"

Real systems experience urgent work, external dependencies, holidays, and complex items. Kanban does not demand flow **never be interrupted**; it encourages making **states and policies transparent**, observing effects, and improving with data.

### 16.4. Combining Kanban with Scrum

A Scrum Team can use a Kanban board and flow metrics **within a Sprint** without dropping the Sprint Goal, Sprint Review, or Definition of Done. Likewise, a Kanban team without Sprints can establish regular product reviews and improvement cadences.

Do not turn "Scrum or Kanban?" into a mechanical choice. **Identify the coordination problem you need to solve.**

## 17. XP and Technical Practices Impacting Flow Metrics

### 17.1. Automated Tests and CI Can Cut Waiting Time

XP practices such as TDD/test-first, Continuous Integration, refactoring, and pair programming help:

- Catch bugs close to coding time.
- Limit long-lived branches and merge conflicts.
- Keep code easy to modify so work does not wait on a lone specialist.
- Make PRs smaller and easier to review.
- Increase odds of meeting Definition of Done within the development cycle.

The effect can be **shorter cycle times and steadier throughput**, though only when practices are applied well and real bottlenecks are addressed.

### 17.2. Fast CI Without Verification Is Not Improvement

If a team disables API integration tests to shrink a pipeline from 30 minutes to 5 minutes, and permission defects subsequently escape to production, **faster feedback does not mean a better value flow**.

When evaluating, inspect:

- Are mandatory checks still running?
- Were flaky tests genuinely fixed?
- Did regression bugs or incidents rise?
- Does the Increment still meet DoD?
- Are users protected?

### 17.3. Collective Code Ownership Reduces Person Dependencies

If every PBI must wait for one module's original author, WIP climbs while items wait on that specialist. Pairing, shared guidance, and coding standards enable more people to safely modify and review critical code.

This does not mean "anyone edits anything arbitrarily"; security, payments, or sensitive data modules still need **appropriate reviews and access controls**.

### 17.4. Technical Debt Can Show Up in Flow

Code areas with duplicated business rules, missing tests, high coupling, or tough migrations can cause touching PBIs to **take many more days**. Cycle time and blocked time can be signals, yet **do not prove technical debt is the sole cause**. Inspect hotspots, tests, incident history, and item context.

## 18. End-to-End Scenario: Improving the "Resume Lesson" Flow

### 18.1. Hypothetical Context

An online learning platform team wants to cut the time learners spend finding paused lessons. The Product Owner prioritized a first slice including:

- Showing the Resume button.
- Fetching accurate progress per account.
- Checking course access permissions.
- Handling cases where the entire course is finished.
- Verifying behavior on target devices.

The Scrum team runs two-week Sprints. Over the last three Sprints, several PBIs took longer than expected due to **waiting on review and the test environment**. Developers typically opened new work whenever their current item awaited review.

This is an **illustrative scenario**, not real statistics.

### 18.2. First Step: Align Measurement Boundaries

The team agrees:

> **Start:** when a PBI is pulled into `In Progress`.
> **Finish:** when the corresponding Increment meets Definition of Done and the ticket is marked `Done`.

They track:

- Total WIP from In Progress to Done.
- WIP per state.
- Work item age of open items.
- Cycle time in calendar days for Done items.
- Weekly throughput.
- Regression bugs, permission incidents, and PBIs missing DoD.

### 18.3. Initial Observations

One illustrative week:

| Signal | Observation |
| --- | --- |
| Peak WIP during week | 11 items |
| WIP in Review at week end | 5 items |
| Weekly throughput | 4 items Done |
| Median cycle time of Done items in period | 9 calendar days |
| One open item | Age 16 days |
| New permission defect found | 1 defect requiring fix |
| User feedback | Some learners still open wrong lesson |

One cannot conclude "Review is the sole cause" from the table alone, yet **five items in Review** and an item aged **16 days** are sensible investigation leads.

### 18.4. Finding the Mechanisms Causing Waiting

Inspecting individual PBIs:

- Many PRs bundle UI edits, API changes, and whole-file formatting.
- A single person reviews the authorization module.
- CI has tests relying on real wall-clock time, causing flakiness.
- Developers discuss acceptance criteria with the PO only after coding.
- The "multi-device sync" item is too large for an immediate slice.

These causes create **queues, rework, and quality risks**, rather than merely reflecting "low coder productivity."

### 18.5. One-Sprint Experiment

The team selects three well-scoped changes:

1. **System-wide WIP limit:** pilot a cap matching current capacity, with published exceptions for urgent incidents.
2. **Prioritize finishing open PBIs:** Developers coordinate reviews, write integration tests, and clear blockers before pulling more.
3. **Smaller PRs and PBIs:** each slice carries usable behavior, CI/DoD stays intact; the authorization expert pairs to transfer knowledge.

Access-control test standards must not be weakened to improve cycle time numbers.

### 18.6. Signals After the Experiment

Suppose over the next three Sprints, illustrative data shows:

| Signal | Before | After trial |
| --- | ---: | ---: |
| Peak WIP (items) | 11 | 7 |
| Average weekly throughput | 4 | 5 |
| Median cycle time (calendar days) | 9 | 6 |
| Items with age past SLE | 4 | 2 |
| Regression defects logged in period | 1 | 1 |

At first glance, signals suggest **steadier workflow**, yet not all gains can be credited to the WIP limit because pairing, smaller PRs, PBI mix shifts, and few observation periods occurred concurrently.

The team should ask:

- Did item counting and Done boundaries stay identical?
- Were PBIs before and after similar in type and relative size?
- Were there holidays, incidents, or staffing changes?
- Was the authorization issue truly resolved, not merely dormant?
- Are learners actually resuming the right lesson faster?

### 18.7. Do Not Trade Value for Prettier Charts

If a Developer suggests moving hard PBIs to "Blocked outside WIP" so the dashboard drops from 11 to 6, the team must ask whether they genuinely **canceled or withdrew commitment**. If the item is still active, hiding it destroys vital visibility.

Likewise, splitting one user story into five tickets without usable behavior yields higher throughput without proving value. **Good metrics are tools to surface problems and test improvements, not targets to manipulate.**

### 18.8. Connecting Flow to the Product Goal

Even as cycle time drops, the Product Owner must still verify:

- Do learners find the right lesson faster?
- If a learner switches accounts, can they ever see another user's data?
- When access expires, does the system deny properly?
- Do users trust their progress status?
- Are upcoming PBIs still prioritized around real learning needs?

**Efficient workflow enables value; it does not replace defining and verifying value.**

## 19. Designing Event Data for Trustworthy Dashboards

### 19.1. Which Milestones Should Be Stored?

Depending on the work-tracking tool, minimally store:

| Data field | Purpose |
| --- | --- |
| `item_id` | Uniquely identifies item, avoids double counting |
| `work_item_type` | Enables segmentation by work type when needed |
| `started_at` | Entry timestamp per Definition of Workflow |
| `finished_at` | Completion timestamp per Done criteria |
| `state_changes` | Transition history to inspect waiting/blocked time |
| `cancelled_at` or withdrawal reason | Separates canceled items from Done |
| `team/service` | Ensures consistent measurement scope |
| `policy_version` or change note | Tracks when workflow/DoD definitions changed |

Add risk views, dependency tags, and quality data as appropriate, while **never collecting unnecessary personal data**. Flow metrics serve system improvement, not minute-by-minute individual surveillance.

### 19.2. Example Pseudocode for Computing Metrics

```text
cycleTime(item):
    require item.finishedAt exists
    return item.finishedAt - item.startedAt

wip(atTime):
    return count(items where
      item.startedAt <= atTime
      and (item.finishedAt is null
           or item.finishedAt > atTime)
      and item is inside defined workflow)

throughput(fromInclusive, toExclusive):
    return count(items where
      item.finishedAt >= fromInclusive
      and item.finishedAt < toExclusive
      and item meets Done policy)

workItemAge(item, atTime):
    require item.startedAt <= atTime
    require item not finished at atTime
    return atTime - item.startedAt
```

This is **conceptual pseudocode**, not production implementation. Cancellations, reopenings, team transfers, and state edits require explicit rules before producing trustworthy outputs.

### 19.3. Example SQL for Daily Throughput

Suppose table `work_items` stores `finished_at` as a UTC timestamp and records items reaching Done:

```sql
SELECT
    CAST(finished_at AS DATE) AS finish_date,
    COUNT(*) AS finished_items
FROM work_items
WHERE finished_at >= :from_inclusive
  AND finished_at < :to_exclusive
  AND status = 'DONE'
GROUP BY CAST(finished_at AS DATE)
ORDER BY finish_date;
```

This snippet is an **illustrative syntax example**; parameter binding, type casting, timezones, history storage, and Done-then-reopened items vary by DBMS and data model. Querying only final status can **miss items that reached Done and were later reopened** unless transition event history is stored. Thus, accurately counting completions in a period may require a well-defined state-transition event table.

### 19.4. Common Data Pitfalls

- Items crossing Done multiple times cause **double counting**.
- Items marked Done then reopened lose **track of original completion**.
- Renaming statuses mid-Sprint shifts boundaries.
- Items dragged back to Backlog to hide WIP.
- Teams sharing one `Done` column with different quality bars.
- Work starting before ticket creation, giving falsely low cycle time.
- Mixed timezones across dates/times.
- Cloned or split items missing linked history.
- Post-period data edits without audit history.

**A pretty dashboard built on wrong boundaries can do more harm than having no dashboard.**

## 20. Building a Minimal Yet Actionable Dashboard

### 20.1. Suggested Structure

A team dashboard might include:

1. **Current WIP** and WIP by workflow state.
2. **Oldest open items list**, age, and blockers.
3. **Cycle time distribution** of recent Done items, showing median, percentiles, and SLE.
4. **Weekly throughput** over an appropriate span.
5. **CFD or queue views** if analyzing bottlenecks.
6. **Mandatory quality signals** like regression bugs, CI flakiness, and DoD compliance.
7. **Product context** such as outcomes, item types, policy edits, and incidents.

No need to cram 20 KPIs onto one screen just because the tool allows it. Every metric should tie to a **specific decision question**.

### 20.2. Quick-Reading Reference Table

| Team question | Where to look | Possible action |
| --- | --- | --- |
| "What has been open too long right now?" | Work item age and blocked notes | Clear blockers, help finish, communicate risk |
| "Is the team starting more than it finishes?" | WIP and Started/Done lines on CFD | Cap pulling new work, address bottleneck |
| "Are completion times stable?" | Cycle time distribution, SLE | Inspect long-tail items, check policies |
| "How does weekly completion vary?" | Weekly throughput | Conditional forecasting, adjust scope |
| "Is higher speed hurting quality?" | DoD, regression bugs, API checks | Halt perverse optimization, strengthen guardrails |
| "Are users getting value faster?" | Outcomes and release/feedback times | Adjust product, backlog, and release cadence |

### 20.3. Setting Baselines and Review Milestones

When changing a WIP limit, record:

- **Pre-trial:** how metrics are calculated and over what duration?
- **Hypothesis:** what mechanism will reduce waiting?
- **Experiment:** which policy changes, in what scope?
- **Guardrails:** which conditions must never be traded away?
- **Review milestone:** after how many Sprints/weeks, once sufficient data exists?
- **Decision:** keep, adjust, expand, or stop the experiment?

Never alter the definition of "Done" mid-way and claim cycle time improved 30%.

## 21. Common Mistakes When Measuring Cycle Time, WIP, and Throughput

| Anti-pattern | Why dangerous | Better practice |
| --- | --- | --- |
| "Cycle time only counts hours a Developer is typing code." | Drops queue waiting users endure. | Choose clear Start/Finish including Review/Verification. |
| "Entering Backlog counts as Start." | Mixes prioritization wait with active execution. | Separate lead time and cycle time with distinct milestones. |
| "Every item is equal size, so counting suffices." | PBIs vary in type and complexity. | Categorize, inspect distributions, and keep slicing policies. |
| "WIP only counts items actively being coded." | Excludes blockers from visibility. | Count started unfinished work, including blocked. |
| "Move waiting items back to Backlog for pretty WIP." | Hides wait time and accountability. | Expose blocked state and handle genuine cancellations. |
| "Lowering WIP to 1 is always fastest." | Can idle people and drop throughput in some systems. | Pick limits per capacity, dependencies, and experimentation. |
| "WIP limit is an individual disciplinary quota." | Encourages hiding work and blaming. | Treat as a team-wide workflow policy. |
| "Higher throughput means higher value." | Counting tickets does not measure outcomes. | Pair with Product Goal, DoD, and user feedback. |
| "Split one PBI into 10 tiny tasks to hit KPI." | Item count shifts while value may stay flat. | Maintain consistent measurement units and value slices. |
| "Low average cycle time means nothing is stuck." | Done averages omit unfinished work. | Check WIP age alongside Done cycle time distribution. |
| "85% in 10 days means every item finishes in 10 days." | SLE is probabilistic, not an absolute guarantee. | Communicate risk and conditional forecasts. |
| "Little’s Law promises deadlines for every PBI." | Average relationships do not forecast individual cases. | Check stability, boundaries, and variance. |
| "Compare two teams' cycle times on a leaderboard." | Workflows, work types, DoDs, and risks differ. | Use data for internal improvement; avoid naive comparisons. |
| "When throughput is low, start lots more work." | Drives up WIP and cycle time. | Inspect bottlenecks, finish old work, limit WIP. |
| "Skip security tests to raise Done counts." | Harms users and compromises Done. | Honor DoD and mandatory risk verification. |
| "More story points in a Sprint means higher productivity." | Story points are relative conventions that drift. | Observe flow, quality, and value rather than points alone. |
| "7 items/week forecast means exactly 21 items in 3 weeks." | Throughput fluctuates and backlogs change. | Use ranges and assumptions, updating with new data. |
| "Every slowdown is Developers being slow." | Bottlenecks may sit in review, environments, or decisions. | Diagnose across the entire system. |
| "Dashboards must show as many numbers as possible." | Creates noise and optimizes wrong questions. | Pick signals supporting concrete decisions. |
| "Flow metrics prove users are happy." | Flow measures do not measure value directly. | Combine with outcomes and user feedback. |

## 22. Adoption Checklist for Agile Teams

### 22.1. Before Starting Measurement

- [ ] Clearly defined what counts as a **work item**.
- [ ] Clear, consistent **Start and Finish** boundaries.
- [ ] Clarified whether Finish equals the product's **Definition of Done**.
- [ ] Decided on calendar hours/days vs. working days and timezone.
- [ ] Policies exist for **blocked, canceled, reopened, split**, and transferred items.
- [ ] Known who uses the data and for which decisions.
- [ ] No individual ranking KPIs tied to ticket counts.
- [ ] Plan in place to protect data and avoid unnecessary collection.

### 22.2. When Computing and Reading Numbers

- [ ] Cycle time draws from Done items with valid Start/Finish.
- [ ] WIP includes started items that are blocked.
- [ ] Throughput counts items crossing Finish within consistent periods.
- [ ] Inspect **distributions/median and long-tail items**, not averages alone.
- [ ] Inspect **work item age** of unfinished items.
- [ ] When using SLE, data scope and percentile method are known.
- [ ] When comparing before–after, check changes in slicing, DoD, or team composition.
- [ ] When applying Little’s Law, verify boundaries and stability.
- [ ] Do not infer causality from a chart alone.
- [ ] Combine with quality signals and product value.

### 22.3. When Using Metrics to Improve

- [ ] Identified a **specific bottleneck** backed by evidence.
- [ ] Selected one small experiment such as lowering WIP, review pairing, or improving CI.
- [ ] Assigned follow-up ownership and a review milestone.
- [ ] Never lowered DoD to beautify cycle time or throughput.
- [ ] Urgent incident priority policies published transparently.
- [ ] Metrics foster discussion and learning, never blame.
- [ ] Post-trial decision made to keep, modify, or stop based on evidence.

## 23. Practice Exercises

### Exercise 1 — Computing Three Metrics from Data

Using the 10-item table in Section 8:

1. Compute cycle time for D, F, I, and J.
2. Compute mean and median cycle time.
3. Compute WIP at the **start of D12** and list open items.
4. Compute throughput across D1–D7, D8–D14, and D15–D21.
5. Explain why J is not in WIP at D12 even though it later finished in the dataset.

### Exercise 2 — Distinguishing Cycle Time and Lead Time

A PBI enters Backlog at the start of D1, moves to In Progress at the start of D9, and reaches Done at the start of D15. Compute:

- Lead time from request logging.
- Cycle time from actual start.
- Pre-start waiting time.
- Why might users perceive wait time differently from dashboard cycle time?

### Exercise 3 — Distributions and SLE

A team's cycle times for 10 completed items are: **2, 4, 4, 4, 4, 4, 5, 5, 5, 6** days.

1. Compute mean, median, and maximum.
2. Compute the 85th percentile using **nearest-rank**.
3. How many items in the sample finished in ≤ 5 days?
4. Why can you not claim "every item is guaranteed to finish within five days"?
5. What additional data is needed before publishing an SLE externally?

### Exercise 4 — WIP Limits and Blocked Work

A board's `In Progress` WIP limit = 3. Currently the column holds two items being coded and one blocked waiting on an environment. An available Developer wants to pull a new PBI.

Explain:

- What is the actual WIP in that column?
- Why does blocked still count?
- What actions help the team finish existing work?
- When might an exception apply and what must be made transparent?
- Why should the blocked item not be pushed back to Backlog just to keep WIP looking clean?

### Exercise 5 — Little’s Law and Applicability Conditions

A stable system has average WIP 12 items and average throughput 4 items/week.

1. Compute average cycle time via Little’s Law.
2. If average WIP drops to 8 items with throughput unchanged, what is the corresponding average cycle time?
3. List five conditions or risks when applying this relationship.
4. Why can you not say every new item is guaranteed Done after that many weeks?

### Exercise 6 — Forecasting from Throughput

Eight-week throughput series: **6, 8, 7, 9, 5, 8, 7, 6** items.

1. Compute sum, mean, min, and max.
2. With 21 similar items left, what is the rough linear estimate in weeks?
3. Phrase a conditional forecast without stating a guaranteed deadline.
4. List situations making historical data unrepresentative.
5. Explain when Monte Carlo simulation helps and its limitations.

### Exercise 7 — Spotting Bottlenecks via CFD

A CFD shows the Review band steadily thickening, the Done line nearly flat, and the Started line continuing upward.

- State three hypotheses to check.
- Propose two improvement experiments without lowering quality.
- Specify metrics to watch afterward.
- Explain why the CFD shape alone does not prove root cause.

### Exercise 8 — Scrum and Flow Metrics

In a two-week Sprint, the team has six open PBIs on the final day; two are coding-complete yet have not met DoD. The Product Owner wants to mark them Done to boost throughput.

Answer:

- Which PBIs count toward throughput under the agreed Finish boundary?
- Why is "code complete" not a Done Increment?
- What should Developers do to avoid end-of-Sprint verification pileups?
- How can Daily Scrum and Retrospective use WIP/age?
- How should Sprint Goal and Product Goal be discussed?

### Exercise 9 — Detecting Perverse KPIs

After imposing "each person must finish 10 tickets/week," a team's throughput jumped 60%. Yet regression bugs and support time also increased.

Analyze:

- What counting rules might have changed?
- What data must be checked before concluding?
- Why does this KPI create gaming incentives?
- Propose a balanced signal set covering flow, quality, and outcomes.
- Write a principle for using metrics to learn instead of punish.

### Exercise 10 — Designing a Dashboard

Design a dashboard for an online learning platform team containing:

- Whole-flow and per-state WIP.
- Aging WIP.
- Median/distribution cycle time and SLE.
- Weekly throughput.
- Mandatory quality metrics.
- One learner outcome.

For each metric, document **the question answered, data source, boundaries, review cadence, and potential decisions**.

### Exercise 11 — Two-Sprint Improvement Experiment

A team has WIP = 14, throughput 5 items/week, and several items aged over 20 days. Propose a small experiment on WIP limits or review pairing:

1. Write the improvement hypothesis.
2. Choose how to measure baseline.
3. State policies for blocked items and urgent exceptions.
4. Record DoD and regression-defect guardrails.
5. Define when and on what basis to keep, adjust, or stop the experiment.

### Exercise 12 — Comparing Two Teams with Different Workflows

Team A counts small technical tickets from when a Developer picks them up until merge. Team B counts end-to-end PBIs from In Progress to DoD. Team A reports a 2-day cycle time; Team B reports 8 days.

Explain **why you must not directly rank the two teams' productivity** from these two numbers. Propose how to clarify units, policies, work types, and metric usage goals.

## 24. Self-Check Guide for Selected Answers

This section helps learners verify calculations; **it does not replace explaining context and data limitations**.

### 24.1. Exercise 1

- D: D3 → D8 = **5 days**.
- F: D6 → D11 = **5 days**.
- I: D11 → D17 = **6 days**.
- J: D13 → D18 = **5 days**.
- Mean: **4.3 days**; median: **4 days**.
- WIP at start of D12: **H and I**, i.e., **2 items**.
- Throughput for three periods: **3, 5, 2 items**.
- J had not started at D12, so it was not in WIP at that time.

### 24.2. Exercise 2

- Lead time: D1 → D15 = **14 days**.
- Cycle time: D9 → D15 = **6 days**.
- Pre-Start waiting time: D1 → D9 = **8 days**.

Results follow the problem's **start-of-day milestone** convention without counting both boundary days inclusively.

### 24.3. Exercise 3

- Total time: 43 item-days; mean **4.3 days**.
- Median **4 days**, max **6 days**.
- Nearest-rank P85: position `ceil(8.5) = 9`, value **5 days**.
- **9/10 items** finished in ≤ 5 days.
- Small sample, potentially unrepresentative; threshold does not guarantee every case.

### 24.4. Exercise 5

- WIP = 12, throughput = 4 items/week → corresponding average cycle time **3 weeks**.
- WIP = 8, throughput still 4 items/week → corresponds to **2 weeks**.
- This is a system-level average relationship under appropriate conditions, not a guarantee for individual PBIs.

### 24.5. Exercise 6

- Total: **56 items**, mean **7 items/week**.
- Min: **5**, max: **9** items/week.
- 21/7 = **3 weeks** by rough linear estimate.
- Forecasts remain meaningful only while item slicing, capacity, and flow conditions stay comparable; account for variance and other risks.

## 25. Core Knowledge Summary

**Cycle time** measures how long an item takes from Start to Finish per published boundaries. **WIP** shows how many items have started yet remain unfinished at a moment in time. **Throughput** counts items completed in a consistent period. All three require **consistent work item definitions, timestamps, units, and Done policies**.

These three metrics offer complementary views of the system: cycle time reflects completion duration, WIP reflects active unfinished load, and throughput reflects periodic completion capability. **Work item age** adds visibility into unfinished work; **cycle time distributions and SLE** support discussions of uncertain expectations; **Little’s Law** relates averages in stable systems without promising exact dates for single PBIs.

When applied in Scrum or Kanban, use flow metrics to **surface bottlenecks, limit WIP, prioritize finishing old work, verify Increment delivery capability, and improve collaboration**. XP practices such as testing, CI, and refactoring cut technical waiting, yet cannot fix a product built in the wrong direction.

**Agile measurement is not a contest over who closes the most tickets.** The best decisions combine **flow metrics, Definition of Done, quality, releasability, and user outcomes**, treating numbers as signals to learn, forecast conditionally, and improve continuously.

## References

1. [The Kanban Guide](https://kanbanguides.org/english/) — definitions of Work in Progress, throughput, work item age, cycle time, Definition of Workflow, and Service Level Expectation.
2. [Kanban University — The Official Guide to the Kanban Method](https://kanban.university/kanban-guide/) — practices for managing workflow, WIP, explicit policies, and continuous improvement.
3. Daniel S. Vacanti, *Actionable Agile Metrics for Predictability: An Introduction* (2015) — cycle time, throughput, CFDs, and reading workflow forecasts.
4. Daniel S. Vacanti, *When Will It Be Done? Lean-Agile Forecasting to Answer Your Customers' Most Important Question* (2017) — throughput/cycle time forecasting and uncertainty.
5. John D. C. Little, "A Proof for the Queuing Formula: L = λW", *Operations Research* 9(3), 1961 — foundation of Little’s Law for flow systems.
6. Donald G. Reinertsen, *The Principles of Product Development Flow: Second Generation Lean Product Development* (2009) — batch size management, queues, variability, and product-flow decisions.
7. [The Scrum Guide](https://scrumguides.org/scrum-guide.html), November 2020 edition — Product Backlog, Sprint Goal, Increment, Definition of Done, and empirical inspection/adaptation.
8. [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — early delivery of valuable software, adapting through feedback, and continuous improvement.
9. [Agile Alliance — Kanban](https://agilealliance.org/glossary/kanban/) — overview of visualization, limiting work in progress, and flow management.
10. Kent Beck & Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd edition (2004) — testing, integration, refactoring, and small software releases.
11. [DORA — DevOps Research and Assessment](https://dora.dev/) — research on software delivery performance and system-level views instead of measuring individual activity alone.

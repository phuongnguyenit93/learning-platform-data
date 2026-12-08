# Agile Metrics: Reading Cumulative Flow Diagrams Together with Completion Time Distributions

A workshop-registration software team faces a familiar situation: at week's end, the task board holds many "in progress" cards, yet the Product Owner struggles to tell learners **when the registration-status viewing feature will finish**. The team's report cites only closed cards and story points in the Sprint. One person says the team started more work so progress is good; another says review is bottlenecked; a third glances at a few fast stories and asserts "most work takes only three days."

All three conclusions may lack evidence. To understand workflow, the team needs to see **how items enter, move through, and exit the system**, while checking **how actual completion times of items are distributed**, rather than looking at a single average.

Two complementary tools are:

- **Cumulative Flow Diagram (CFD):** shows cumulative work that entered the system, work sitting in each state, and completed work over time. It helps reveal WIP trends, queues, and whether workflow is stable.
- **Completion time distribution (cycle time distribution):** shows **how long completed items took from started to finished** under an agreed definition, spread, long tails, and forecasting capability.

This lesson belongs to the **AGILE_DEVELOPMENT** module, aiming at early feedback, incremental value delivery, continuous improvement, and using user stories, backlog, Scrum, Kanban, XP, and workflow metrics to coordinate appropriately. The focus is **reading both perspectives together**: CFD reveals the structure and movement of the flow; cycle time distribution shows **how widely waiting times experienced by users or stakeholders can vary**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **CFD**, throughput chart, cycle time scatterplot, histogram, empirical cumulative distribution, and aging WIP.
2. Identify cumulative lines and **state bands** on a CFD; read WIP accurately via **vertical** distance.
3. Analyze line shapes to spot arrivals outpacing departures, congested states, and policy shifts.
4. Construct a small CFD table from state transition history, verifying item totals and boundaries.
5. Compute **cycle time, work item age, WIP, and throughput** from data with explicit started/finished timestamps.
6. Read completion time distributions via **frequency tables, median, percentiles, ECDF, and scatterplots**, without equating one average with every case.
7. Interpret **Service Level Expectation (SLE)** using time threshold, percentage, and data conditions.
8. Explain limitations of inferring cycle time from horizontal distance on a CFD and pitfalls of censored data.
9. Combine CFD, cycle time distribution, and **age of unfinished items** to decide which work to support first.
10. Propose an empirical improvement grounded in a verifiable bottleneck, without using charts to rank individuals.
11. Connect workflow metrics to **product value, quality, Product Goal, Scrum, and Kanban/XP practices**.
12. Practice on a dataset and prepare a presentation for a team/stakeholders.

## 2. Workflow Must Be Defined Before Plotting Charts

### 2.1. The Same Word "Complete" Can Mean Many Milestones

A user story might pass through:

~~~text
Intake --> Ready --> Doing --> Review --> Verify --> Done
                    ^ STARTED                       ^ FINISHED
~~~

In this example's DoW (*Definition of Workflow*):

- **Started:** when an item is pulled from Ready into Doing under the pull policy.
- **Finished:** when an item passes the agreed Done criteria.
- **WIP:** all items started yet unfinished, covering Doing, Review, Verify, and blocked items inside those states.
- **Before started:** Intake and Ready, outside WIP under this boundary.
- **After finished:** Done; completed items are no longer WIP.

In another system, Finished might mean "met Definition of Done, ready to hand off" or "deployed and verified with users." There is no single boundary right for every service. **What is essential is a consistent, published boundary.**

### 2.2. Four Fundamental Flow Metrics

| Metric | Definition per chosen flow | Question answered |
| --- | --- | --- |
| **Work in Progress (WIP)** | Items started yet unfinished at observation time | How many items are currently open? |
| **Throughput** | Items finished in a defined time interval | How many items finished in that interval? |
| **Work item age** | Time from started to present for an **unfinished** item | How long has this open item been around? |
| **Cycle time** | Time from started to finished for a **finished** item | How long did one completed item take? |

Conceptual formulas, in identical time units:

~~~text
cycle_time(item) = finished_at - started_at
work_item_age(item, now) = now - started_at    (while unfinished)
WIP(now) = count of items started and unfinished
throughput(period) = count of items finished in period
~~~

**Blocked does not automatically stop the clock.** If an item waits for review or a test environment after starting, waiting time remains part of cycle time. If a team "resets started" whenever an item gets stuck, metrics stop reflecting real flow traversal time.

### 2.3. Work Items Must Have Consistent Meaning

If a team counts a small user story and a six-month project as two equal "items," cycle time distributions and throughput become hard to interpret. Specify:

- Item type: user story, bug, technical change, support request, or spike.
- Size level: one value slice or an epic spanning many stories?
- Item splitting or merging policies.
- Handling cancellations, duplicates, reopenings, and transfers to another service.
- Timestamps and units: calendar days, hours, or working days.

**Items do not need to be identical**, yet when using distributions to forecast, the dataset must be sufficiently comparable to the item being forecasted, or properly segmented.

### 2.4. Cycle Time Is Not Necessarily Total Customer Wait Time

Suppose a request arrives day 1, enters Ready day 2, enters Doing day 6, and finishes day 10:

- **Cycle time under this DoW:** 10 − 6 = **4 days**.
- **Time from arrival to finished:** 10 − 1 = **9 days**.

Reporting only "average 4 days to finish" when users waited 9 days answers a different question. When sharing results, state **from which milestone to which milestone**, and consider tracking *customer lead time* too if needed.

## 3. What Does a CFD Display?

A **Cumulative Flow Diagram** displays cumulative counts of work items over time across state boundaries. The typical CFD is a **stacked area chart**, where each colored band represents items in a state at the observation time.

### 3.1. Two Axes and How to Read Them

- **X-axis:** time, such as working days or end of each calendar day.
- **Y-axis:** count of work items, typically cumulative up to the time on the X-axis.
- **Bottom boundary:** cumulative finished items, when Done sits at the bottom.
- **Top boundary:** total items started in the flow since period start per model.
- **Middle bands:** items currently in Doing, Review, Verify... depending on band stacking order.

**Band order must be checked in the legend.** One CFD places Done at the bottom while another uses a different order; you cannot say "the blue band is Review" without checking the legend and state definitions.

### 3.2. Boundary Illustration

~~~text
Cumulative items
^
|                /---------------------  Total STARTED
|             __/     Doing
|          __/--------------------------  Done + Verify + Review
|       __/     Review
|     _/-------------------------------  Done + Verify
|   _/       Verify
| _/-----------------------------------  Cumulative DONE
|/
+-------------------------------------> Time

At the same point in time:
WIP = top boundary - Done boundary
Review band = boundary right above Review - boundary below Review
~~~

The sketch is conceptual only, not real data. When building a CFD from tables, band order and each line's values must be defined explicitly.

### 3.3. Three Strongest Questions a CFD Helps Answer

1. **Is total WIP accumulating?** Is the vertical gap between "started" and "done" widening or narrowing?
2. **Where is work piling up?** Is a band like Review or Verify steadily thickening?
3. **Is completion pace keeping up with start pace?** How does the Done line's slope compare with the Started line's slope?

A CFD highlights **patterns and where to investigate**, yet does not explain root causes by itself. A thickening Review band might stem from too few reviewers, shifting complexity, oversized items, integration defects, or delayed status updates.

## 4. Building a CFD From Historical Data: End-to-End Example

To read charts accurately, start with a small dataset reproducible by hand.

### 4.1. Data Conventions

The workshop team tracks eight user stories **A–H** across states:

~~~text
Ready (not started)
   -> Doing (STARTED)
   -> Review
   -> Verify
   -> Done (FINISHED)
~~~

Assumptions:

- All events occur on **day marks 1, 2, 3...**, at the same hour in the same timezone.
- Every item moves sequentially Doing → Review → Verify → Done, with no backward loops in this simple dataset.
- Snapshots are taken **at day-end**, after all events of that day are recorded.
- Data includes only these eight items with **no carry-over items from before the period**.
- Items in Doing, Review, and Verify all count as WIP.
- Numbers are **hypothetical for instruction**, not measurements of a real team.

### 4.2. State Transition Log

| Item | Started / entered Doing | Entered Review | Entered Verify | Finished / entered Done |
| --- | ---: | ---: | ---: | ---: |
| **A** | 1 | 2 | 3 | 3 |
| **B** | 1 | 3 | 4 | 5 |
| **C** | 2 | 4 | 5 | 6 |
| **D** | 3 | 5 | 6 | 7 |
| **E** | 4 | 6 | 8 | 9 |
| **F** | 5 | 7 | 8 | 10 |
| **G** | 6 | 9 | 11 | 12 |
| **H** | 8 | 10 | 12 | 13 |

Example: B started day 1, entered Review day 3, entered Verify day 4, and finished day 5. Thus B's cycle time is **5 − 1 = 4 days**. Review/Verify waiting remains inside that span.

### 4.3. End-of-Day State Counts

| Day | Cumulative Started | Doing | Review | Verify | Cumulative Done | WIP |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2 | 2 | 0 | 0 | 0 | 2 |
| 2 | 3 | 2 | 1 | 0 | 0 | 3 |
| 3 | 4 | 2 | 1 | 0 | 1 | 3 |
| 4 | 5 | 2 | 1 | 1 | 1 | 4 |
| 5 | 6 | 2 | 1 | 1 | 2 | 4 |
| 6 | 7 | 2 | 1 | 1 | 3 | 4 |
| 7 | 7 | 1 | 2 | 0 | 4 | 3 |
| 8 | 8 | 2 | 0 | 2 | 4 | 4 |
| 9 | 8 | 1 | 1 | 1 | 5 | 3 |
| 10 | 8 | 0 | 2 | 0 | 6 | 2 |
| 11 | 8 | 0 | 1 | 1 | 6 | 2 |
| 12 | 8 | 0 | 0 | 1 | 7 | 1 |
| 13 | 8 | 0 | 0 | 0 | 8 | 0 |

Verify each row:

~~~text
Cumulative Started = Doing + Review + Verify + Cumulative Done
WIP = Doing + Review + Verify
WIP = Cumulative Started - Cumulative Done

Example day 7:
7 = 1 + 2 + 0 + 4
WIP = 1 + 2 + 0 = 3 = 7 - 4
~~~

In a system with cancellations, service transfers, reopenings, or pre-period backlog, conservation equations must account for those exits/transitions properly. **Never force messy data into a formula just to make a clean chart.**

### 4.4. From State Counts to Cumulative Boundaries

Place **Done at the bottom**, followed by Verify, Review, Doing. Construct four boundary lines:

~~~text
L0 = Done
L1 = Done + Verify
L2 = Done + Verify + Review
L3 = Done + Verify + Review + Doing = Started

Verify band = L1 - L0
Review band = L2 - L1
Doing band  = L3 - L2
Total WIP   = L3 - L0
~~~

Boundary table for selected days:

| Day | L0: Done | L1: Done + Verify | L2: + Review | L3: Started | L3 − L0 = WIP |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 0 | 0 | 2 | 2 |
| 4 | 1 | 2 | 3 | 5 | 4 |
| 6 | 3 | 4 | 5 | 7 | 4 |
| 7 | 4 | 4 | 6 | 7 | 3 |
| 8 | 4 | 6 | 6 | 8 | 4 |
| 10 | 6 | 6 | 8 | 8 | 2 |
| 11 | 6 | 7 | 8 | 8 | 2 |
| 13 | 8 | 8 | 8 | 8 | 0 |

### 4.5. Boundary Line Chart

The line chart below plots **the boundaries so learners can see cumulative values**. A true CFD **shades the bands between those lines** by state. Drawing order: Done (bottom), Done + Verify, Done + Verify + Review, Started (top).

~~~mermaid
xychart-beta
    title "CFD Boundaries - 8 hypothetical user stories"
    x-axis "Day" [1,2,3,4,5,6,7,8,9,10,11,12,13]
    y-axis "Item count" 0 --> 8
    line [0,0,1,1,2,3,4,4,5,6,6,7,8]
    line [0,0,1,2,3,4,4,6,6,6,7,8,8]
    line [0,1,2,3,4,5,6,6,7,8,8,8,8]
    line [2,3,4,5,6,7,7,8,8,8,8,8,8]
~~~

Note: depending on the renderer, line charts may omit a legend for the four series; **the L0–L3 table above is the authoritative source**. When creating real CFDs in software, display legends and distinguishable colors.

### 4.6. Immediate Observations

- On day **6**, Started = 7, Done = 3, so **WIP = 4**.
- On day **7**, **2 items sit in Review** since L2 − L1 = 6 − 4 = 2; total WIP is 3.
- On day **8**, Verify holds **2 items** since L1 − L0 = 6 − 4 = 2; total WIP is 4.
- On day **10**, Doing = 0 while Review = 2. **Zero items in Doing** does not mean no open work remains.
- On day **11**, Done did not rise over day 10 while WIP remained 2. The team can inspect why **no item finished that day**, though a single flat day does not prove a chronic bottleneck.
- On day **13**, all eight items finished and WIP = 0. This reflects a **finite batch of work**, not proof the team maintains zero WIP permanently.

## 5. Reading CFD Shapes: Thick Bands, Slopes, and Diverging Lines

### 5.1. Vertical Distance Represents Quantity of Work

If Started sits at 30 and Done at 18 at the same timestamp, **WIP = 12** under those two boundaries. If the Review band is 7 units thick, seven items sit in Review at that moment.

Distinguish carefully:

- **Thick WIP band:** many items open concurrently.
- **Steep Done line:** many items finished in the interval.
- **Steep Started line:** many new items started.
- **Widening Started–Done gap:** work starting exceeds work finishing over the observed span.

Never confuse **cumulative line height** with **active item count**. Done rising from 18 to 30 tells you 12 items completed, whereas WIP must be measured as the **vertical gap between two lines at the same timestamp**.

### 5.2. Done Line Slope Relates to Throughput

Example:

~~~text
Done end of week 1 = 24
Done end of week 2 = 35

Week 2 throughput = 35 - 24 = 11 items
~~~

Timeframes and item types must be specified. If next week Done is 39, next week's throughput is 4. Yet **one lower week is insufficient to conclude capability degraded**: inspect work types, holidays, incidents, completion-date logging, and natural variability.

### 5.3. Started Rising Fast, Done Relatively Flat

~~~text
Time t0: Started = 40, Done = 30 --> WIP = 10
Time t1: Started = 58, Done = 35 --> WIP = 23
~~~

In that span, the team **started 18 more items while finishing only 5**, driving WIP from 10 up to 23. Possibilities to investigate:

- Pulling new work too aggressively.
- Items too big or missing info.
- Review/test/release lacking intake capacity.
- External dependencies or incidents.
- Started policy just changed.
- New item types differ sharply from older data.

A candidate experiment might be **limiting new starts**, supporting review, or slicing items smaller. Yet pinpoint the real cause first rather than merely demanding "make Done rise faster."

### 5.4. Started and Done Rising with Similar Slopes

If over multiple intervals both lines rise nearly in parallel with a steady vertical gap, **WIP may be relatively stable**. That is usually easier to manage than unboundedly growing WIP.

However, **stable WIP does not automatically mean short completion times, good quality, or high value**. A system steady at 100 WIP items can still force customers to wait a very long time. Inspect cycle time distribution, throughput, and outcomes too.

### 5.5. A Middle Band Continuously Thickening

Suppose the Review band shows:

| Period end | Items in Review |
| --- | ---: |
| Period 1 | 2 |
| Period 2 | 4 |
| Period 3 | 7 |
| Period 4 | 11 |

Consecutive growth indicates **work inventory at Review** is piling up. The team should check:

- Is review capacity sufficient?
- Are items entering Review small enough, adequately tested, and clearly described?
- Does review depend on one specialist?
- Are defects causing frequent returns to Doing?
- Is most of that time actually **awaiting review**, lumped under a single "Review" column?
- Did arrivals into Review spike due to an unusual push?
- Are cards updated promptly?

A thick band is a **signal**, not an automatic diagnosis that reviewers work slowly.

### 5.6. A Middle Band Shrinking

Review dropping from 11 to 3 could happen because:

- The team cleared the queue.
- Items moved into Verify and onward to Done.
- State policies changed or data was cleaned up.
- Items were canceled or transferred.
- The team slowed down starting new work.

Therefore check **whether Done rose correspondingly**, total Started, transition history, and item handling rules, rather than celebrating merely because one colored band thinned out.

### 5.7. Bottlenecks Visible Without Revealing Causes

A CFD does not directly record:

- Who lacks bandwidth.
- How hard items are.
- Active **work time** vs. wait time inside the same state.
- Whether users receive value.
- Items still sitting in Intake/Ready before started.
- Release bugs, quality, and support costs.

To dig deeper, use **item-level history, blocker reasons, review queue age, cycle time scatterplots, defect data, user feedback**, and team conversations.

## 6. Horizontal Distance on a CFD: Read With Caution

A common CFD interpretation takes the **horizontal distance** between Started and Done at a given cumulative count to estimate how long work takes to traverse the system.

Example: at cumulative level **50**, Started crosses 50 on day 12 and Done crosses 50 on day 19; the horizontal gap is **7 days**.

**Never claim this is the cycle time of a specific item.**

### 6.1. Why Is It Only an Approximation?

Two points at cumulative count 50 mark:

- **The 50th item to start** on day 12.
- **The 50th item to finish** on day 19.

If items **do not finish in the exact order they started**, those two events belong to **two different items**. When items vary widely in size, pass each other, have urgent expedites, or span multiple classes of service, horizontal distance is not an accurate per-item measure.

Started and Done slopes can also shift, making horizontal distance vary across cumulative levels and timeframes. It signals system-level flow traversal time, **not replacing cycle time computed from each item's timestamps**.

### 6.2. When Is Horizontal Distance Helpful?

Horizontal gap offers a **rough sense** of input-to-output conversion when:

- Workflow is relatively steady.
- Item population and boundaries stay constant.
- Few hidden cancellations or transfers occur.
- Out-of-order completion is limited, or its limits are understood.
- The team uses it solely to spot trends, never promising dates for specific items.

To answer "within how many days did 85% of recent stories finish?" or "which open item is taking unusually long?", use **per-item data** and cycle time/age distributions.

### 6.3. Measures Should Come Directly From Item Data

~~~text
One item:
    Start timestamp --> Finish timestamp --> Actual cycle time

One CFD:
    Total started - total finished at t --> WIP at t

A set of items:
    [cycle_time_1, cycle_time_2, ...]
    --> histogram / scatterplot / ECDF / percentile
~~~

That is the difference between **reading aggregate movement** and **reading actual per-item durations**.

## 7. What Is a Completion Time Distribution?

A **cycle time distribution** describes the cycle time values of finished items within a **defined work set and timeframe**. Beyond asking "what is the average?", examine:

- What are the shortest and longest durations?
- Where do most items cluster?
- Is there a long tail from a few items taking very long?
- What share finishes within 3, 5, or 8 days?
- Is an open item at 10 days unusual compared to history?
- Is the data suitable to forecast a new item?

### 7.1. Computing Cycle Times for Eight Stories A–H

Using Section 4's table in **calendar days** at identical hour marks:

| Item | Started | Finished | Cycle time |
| --- | ---: | ---: | ---: |
| **A** | 1 | 3 | **2 days** |
| **B** | 1 | 5 | **4 days** |
| **C** | 2 | 6 | **4 days** |
| **D** | 3 | 7 | **4 days** |
| **E** | 4 | 9 | **5 days** |
| **F** | 5 | 10 | **5 days** |
| **G** | 6 | 12 | **6 days** |
| **H** | 8 | 13 | **5 days** |

Cycle times in finish order:

~~~text
[2, 4, 4, 4, 5, 5, 6, 5]

Sorted ascending:
[2, 4, 4, 4, 5, 5, 5, 6]
~~~

For this illustrative dataset:

- **Min = 2 days**, **max = 6 days**.
- **Mean = (2 + 4 + 4 + 4 + 5 + 5 + 6 + 5) / 8 = 35/8 = 4.375 days**.
- **Conventional median** of eight values is the average of positions 4 and 5: **(4 + 5)/2 = 4.5 days**.

Reporting only "average 4.375 days" may lead stakeholders to expect nearly every story in that exact range. The distribution shows **some took 2 days while others took 6 days**, even in this fairly uniform tiny example.

### 7.2. Histogram — Item Count by Duration Bin

A histogram or frequency table shows **how many items fell in each cycle time interval**:

| Cycle time | Item count | Share of 8 items |
| ---: | ---: | ---: |
| 2 days | 1 | 12.5% |
| 3 days | 0 | 0% |
| 4 days | 3 | 37.5% |
| 5 days | 3 | 37.5% |
| 6 days | 1 | 12.5% |
| **Total** | **8** | **100%** |

~~~text
Items
3 |       ### ###
2 |       ### ###
1 | ###   ### ### ###
0 +---------------------
    2     4   5   6      Cycle time (days)

Each # represents one item; 3 days has 0 items.
~~~

Histograms help reveal **peaks, common ranges, and long tails**. Still, bin width choices can change visual shape; use identical conventions when comparing two periods.

### 7.3. Why Not Look Only at the Mean?

Suppose another hypothetical set has cycle times:

~~~text
[1, 2, 2, 3, 3, 3, 4, 22] days

Mean = 40/8 = 5 days
Median = (3 + 3)/2 = 3 days
Max = 22 days
~~~

One **22-day** item pulls the mean to 5 while most finish in 1–4 days. For stakeholders concerned about delay risk, "average 5 days" hides the **long tail**. Investigate why the 22-day item occurred: blocker, dependency, huge scope, different work type, or data error.

Never **delete outliers just to make numbers look prettier**. If it represents real service work, long duration is evidence to understand. Exclude only under clear data policies, such as corrected timestamp errors or a distinct work type needing separation.

## 8. ECDF and Percentiles: Reading Completion Share Within a Threshold

An **Empirical Cumulative Distribution Function (ECDF)** answers: **Among finished items, what percentage had a cycle time less than or equal to a given threshold?**

### 8.1. Formula

~~~text
F(t) = finished items with cycle_time <= t
       --------------------------------------
       total finished items in the dataset
~~~

Example for the eight stories A–H:

| Threshold t | Finished items with cycle time ≤ t | F(t) |
| ---: | ---: | ---: |
| 2 days | 1/8 | 12.5% |
| 3 days | 1/8 | 12.5% |
| 4 days | 4/8 | 50% |
| 5 days | 7/8 | 87.5% |
| 6 days | 8/8 | 100% |

Reading the table:

- **50%** of sample items finished in **4 days or less**.
- **87.5%** of sample items finished in **5 days or less**.
- **100%** of sample items finished in **6 days or less**.

**This describes the history of exactly these eight items**, not guaranteeing 100% of future items finish in 6 days.

### 8.2. An Illustrative Percentile Calculation

There are multiple sample-percentile conventions, so **state the method**. Using **nearest-rank**:

~~~text
Sort N values ascending.
Position of percentile p = ceil(p * N)
(where p is expressed in 0..1).

N = 8; p = 0.85
Position = ceil(0.85 * 8) = ceil(6.8) = 7
7th value in [2,4,4,4,5,5,5,6] = 5 days
~~~

Thus **nearest-rank 85th percentile = 5 days** in this example. Other tools may use **interpolation**, yielding slightly different values. When publishing percentiles for forecasting, state method, units, and dataset.

Note that **sample median** typically averages the two middle values when N is even (here 4.5 days); that differs from nearest-rank p50, which picks an observed value. Do not confuse the two conventions.

### 8.3. Interpreting Rates Properly

Good statement:

> "Among the eight finished stories of the same type in this illustrative data, **7/8 stories (87.5%)** completed within **5 calendar days or less** from Started under the stated DoW."

Poor statement:

> "Every story is guaranteed to finish in 5 days because p85 is 5."

**A percentile is not a hard deadline for individual items.** The smaller the sample or the greater the variability in size, work type, or phase, the more limited the forecast certainty.

## 9. Service Level Expectation (SLE) and Conditional Forecasting

A **Service Level Expectation (SLE)** in Kanban is **an expectation for how long a work item takes from started to finished**, usually stated as **a time threshold paired with a percentage**.

Example:

> "Based on historical data for similar user stories, approximately **85%** of items finished in **5 calendar days or less** from Started."

This statement fits when the dataset is adequate. With **eight illustrative items** here, the team **should not claim a reliable forecasting model** merely because a percentile can be computed. Use it provisionally as a data-reading exercise while continuing to collect history.

### 9.1. Elements That Must Be Disclosed

| Element | What to specify | Example |
| --- | --- | --- |
| **Service** | Which workflow is measured? | Workshop feature development user stories |
| **Started** | Which start event? | Pulled from Ready into Doing |
| **Finished** | Which completion event? | Meets agreed Done criteria |
| **Item type** | Story, bug, incident, request... | User stories of comparable slice size |
| **Percentage** | What share? | 85% |
| **Threshold** | Within how much time? | 5 calendar days |
| **Data source** | Historical window and sample size | Recent weeks, data verified |
| **Limitations** | Cases that may differ | Urgent bugs, oversized items, DoW changes, holidays |

### 9.2. SLE Is Not an SLA or Deadline

- **SLE:** probabilistic expectation used for discussion and forecasting, not automatically a contractual obligation.
- **SLA (Service Level Agreement):** formal service agreement that may include explicit commitments, terms, and consequences.
- **Deadline:** mandatory target date for an item; may require special action.

A story taking 7 days when the SLE is "85% in 5 days" **is not automatically a contract breach**. It is an item outside the majority historical expectation, warranting inspection of causes and impact.

### 9.3. Do Not Infer "p85 = 5" From Non-Comparable Data

If last week the team handled tiny UI tweaks while next week brings complex data migrations or risky production bugs, **historical distributions may not apply**.

Segment by:

- Item type.
- Class of service when genuinely distinct.
- Defined item scale or work traits.
- Dependencies and quality boundaries.
- Periods with differing work policies.

Be careful not to slice data so finely that each bucket holds only a few items and percentiles lose reliability.

### 9.4. SLE Helps Manage Open Items

If the reference SLE is 85% in 5 days, an open item with **work item age = 6 days** should be checked:

- What state is it in?
- Are there blockers or dependencies?
- Does it need help with review, testing, or business clarification?
- Did scope change so it no longer resembles history?
- Should stakeholders be updated on uncertainty and mitigation?

High **item age is not proof someone worked poorly**. An SLE is a signal prompting the team to **focus on finishing and collaborate**.

## 10. Cycle Time Scatterplot: Seeing When Completion Times Vary Over Time

A **scatterplot** plots each finished item as a dot:

- **X-axis:** date or timestamp finished (or started, if clearly labeled).
- **Y-axis:** cycle time of that item.
- **Each dot:** one work item.

For our eight stories:

| Finished day | Item | Cycle time |
| ---: | --- | ---: |
| 3 | A | 2 |
| 5 | B | 4 |
| 6 | C | 4 |
| 7 | D | 4 |
| 9 | E | 5 |
| 10 | F | 5 |
| 12 | G | 6 |
| 13 | H | 5 |

Illustrative plot:

~~~text
Cycle time (days)
6 |                         G
5 |                   E  F        H
4 |       B  C  D
3 |
2 | A
1 |
  +-----------------------------------> Finished (day)
    3   5  6  7   9 10   12 13
~~~

### 10.1. What to Observe

- **Spread:** do dots cluster around 4–5 days or scatter widely?
- **Trend:** do items finishing later take longer than earlier ones?
- **Outliers:** are there unusually long items needing investigation?
- **Missing points:** are unfinished items absent from the scatterplot?
- **Policies:** did Started/Finished or DoD change during the period?
- **Work types:** do high dots belong to a complex bug type?

This eight-item sample shows later-finishing items having slightly longer cycle times, yet because **sample size is tiny and the system was a single finite batch**, you cannot declare a general conclusion that the team is "slowing down."

### 10.2. Scatterplots and Histograms Answer Different Questions

| Tool | Shows well | Does not directly answer |
| --- | --- | --- |
| **Histogram** | How many items per cycle time bin? | Which dates those items finished? |
| **ECDF** | What percentage finished within threshold t? | What caused delays? |
| **Scatterplot** | How cycle time varies across finish dates? | Total WIP and queues per stage? |
| **CFD** | How WIP and cumulative states evolved? | Exact per-item cycle time percentiles? |
| **Aging WIP** | Which open items are aging and where? | Final cycle time of unfinished items? |

**Combine tools instead of hunting for one chart to do everything.**

## 11. Work Item Age: The Piece Easily Hidden by Completed-Item Distributions

Cycle time appears **only after an item finishes**. If several items sit blocked for a long time, they may **be missing** from the current period's cycle time distribution.

That creates a blind spot when a team looks only at finished items and says "everything is moving fast."

### 11.1. Example of Open Items on Day 11

From table A–H, at day 11 end:

- **G:** started day 6, not finished until day 12. Age at the same hour on day 11 is **11 − 6 = 5 days**.
- **H:** started day 8, not finished until day 13. Age at the same hour on day 11 is **11 − 8 = 3 days**.

On day 11, **WIP = 2**. These two items **cannot be included in the cycle time distribution of items finished by day 11**, yet must be observed via work item age.

Using future knowledge on day 11 to say "G has cycle time 6 days" would use information that has not yet occurred when making decisions. On day 11, we know only **G age = 5** and final outcome remains uncertain.

### 11.2. Aging WIP Helps Prioritize Unblocking

An aging WIP table might display:

| Open item | State | Started | Current age | Questions to ask |
| --- | --- | --- | --- | --- |
| G | Verify | Day 6 | 5 days | Environment dependency or test failure? |
| H | Review | Day 8 | 3 days | Waiting for reviewer or under active review? |

Recommended steps:

1. Inspect items older than historical norms for **similar work types**.
2. Ask about blockers and steps to complete.
3. Prioritize moving old items through the flow before pulling new work.
4. Update stakeholder forecasts when appropriate.
5. Avoid using item age to blame an individual member.

### 11.3. Bias When Viewing Only Completed Items

Suppose this month has:

- 10 small items finished in 1–3 days.
- 5 large items started yet sitting open for 20 days.

Taking only the **10 finished items** can produce a report with "very low p85," leading stakeholders to assume the whole flow runs smoothly while **5 very old items sit outside the distribution**. This is **incomplete-end-time bias**, sometimes called *right-censoring* in time-to-event analysis.

For Agile management, the minimum safeguard is **reading cycle time of completed items side by side with current WIP age**. Statistical survival-analysis methods require dedicated data design, assumptions, and expertise; do not apply them blindly from a raw ticket export.

### 11.4. Do Not Treat Work Item Age as Final Cycle Time

If an unfinished item has age 12 days, its final cycle time will be **at least 12 days if it remains in the same flow**, yet we **do not yet know its finish date**. Never enter 12 as a completed cycle time in a histogram or ECDF.

Conversely, never delete stuck items from WIP just to make charts look cleaner.

## 12. Understanding Little's Law Without Turning It Into a Quota Formula

An important relationship in stable workflow systems is **Little's Law**:

~~~text
Average WIP ≈ Average Throughput rate × Average Cycle time

Or:
Average Cycle time ≈ Average WIP / Average Throughput rate
~~~

This relationship helps under **appropriate system conditions and observation spans**: consistent boundaries, arrivals/departures not accumulating unbounded inventory, consistent units, and sufficiently representative data.

### 12.1. Dedicated Example for a Relatively Stable System

Suppose a service operated relatively steadily over a long enough window:

- Average throughput: **5 items/week**.
- Average cycle time: **2 weeks**.

When Little's Law conditions hold, **expected average WIP is roughly 5 × 2 = 10 items**.

That **is not a rule forcing the team to keep WIP = 10**. If WIP climbs to 20 while throughput stays around 5 items/week with no major context shift, cycle time risks lengthening; investigate the buildup.

### 12.2. Why Not Apply It Mechanically to Set A–H?

Set A–H is a **finite batch that starts and drains to zero**, not a steady ongoing system:

- Started rises early.
- Intake stops late.
- WIP returns to 0.

Never divide a single day-6 WIP snapshot by the 13-day throughput to claim an "exact cycle time by Little's Law." Understand time patterns and stability assumptions.

### 12.3. Lowering WIP Does Not Create Value Unless Root Causes Change

Lowering WIP can aid focus and cut waiting. Yet:

- Setting limits too low can leave capacity idle when dependencies are completely independent.
- You cannot shrink cycle time by relabeling Started/Finished to look pretty.
- A low-WIP system with poor quality still suffers rework.
- If users wait very long in Intake/Ready, short internal cycle time fails to fix total lead time.

Use Little's Law as **a lens for asking questions**, not a KPI demanding individuals "finish twice as fast."

## 13. Reading CFD and Distributions Together: A Diagnostic Matrix

The two tools supply different information. Combining them prevents misdiagnosis.

| CFD observation | Cycle time distribution | What may be happening | Check further |
| --- | --- | --- | --- |
| **WIP steadily widening** | Longer tail | Starting too much, growing queues, or blockers | Aging WIP, Review/Verify, item types, and dependencies |
| **WIP steady** | Persistent long tail | Steady aggregate volume yet several items wait long | Priority rules, sizes, off-board work |
| **Review band thickening** | Many slow completions | Review may be a bottleneck | Wait time vs. review time, tests, and reviewers |
| **Steeper Done, shrinking WIP** | Shorter distribution | Possibly finishing faster | Did quality, item mix, DoW, or Product Goal shift? |
| **Done rising** | Distribution flat or worse | Possibly just more items / extra effort | WIP, incidents, correctness, and item types |
| **Little change in lines** | Few new points | Flow stalled or simply low demand | Arrivals, request sources, open items |
| **Low WIP** | A few very old items | Stuck backlog items may not show on histogram | Work item age, blocker reasons, unfinished data |
| **Band suddenly thins** | Distribution shifts abruptly | Policy change, bulk close, or ticket moves | Status history, timestamps, and cancellations |

### 13.1. A 15-Minute Chart Review Flow

1. **Scope:** Which service? Which item types, Started/Finished boundaries, and period?
2. **CFD:** Are Started and Done diverging? Which band thickened? When did it start?
3. **Throughput:** Do periodic finished counts vary sharply?
4. **Cycle time:** What do histogram/ECDF show for completion share within threshold and tail?
5. **Aging WIP:** Which step holds high-age unfinished items?
6. **Context:** Production bugs, holidays, DoD shifts, big releases, or missing data?
7. **Action:** One small improvement trial with owner, measurement rules, and review point.
8. **Value:** Did workflow improvement help users get accurate, reliable features?

### 13.2. Frame Problems as Questions Instead of Quotas

Instead of: "Review is thick, everyone must review faster."

Ask: "Over three weeks, the Review band grew from 3 to 10 items and p85 cycle time of comparable stories also rose. Which items are waiting, why, and is our current WIP policy letting Developers keep pulling new work while Review is full?"

The second framing **cites evidence, keeps hypotheses open, and leads to action**.

## 14. Data Quality: Accurate Charts Begin With Reliable Events

A pretty CFD built on flawed data can drive worse decisions than having no chart.

### 14.1. Key Data Fields

For an item history table, minimally keep:

- Stable **`item_id`**.
- **`item_type`** and service/flow.
- **`started_at`** per DoW boundary.
- **`finished_at`** if finished.
- **`status transitions`** (entry/exit timestamps).
- **`outcome`** such as completed, canceled, duplicate, rejected per policy.
- **`blocked intervals`** or reasons when needed for investigation.
- **`version` of DoW/DoD** when policies change.
- **Timestamps and timezones**.

Data can come from work-tracking tools, though tool status edits **do not guarantee real actions occurred at that exact moment**.

### 14.2. Consistency Checks

~~~text
For finished items:
    started_at must exist and not be after finished_at.

At a snapshot of a simple flow:
    Started cumulative = WIP + Finished cumulative
    (absent cancellations/reopenings/transfers and with baseline = 0).

At each snapshot:
    WIP = sum of started unfinished states.

Within a measurement set:
    item_id must not be double-counted as two completions
    without a valid policy for new item creation.

For time:
    consistent timezone, consistent calendar/working day conversion.
~~~

In complex systems, conservation equations must track **exogenous entries/exits separately**, never forcing canceled items into "completed."

### 14.3. Typical Data Problems

| Situation | How charts get distorted | Mitigation |
| --- | --- | --- |
| Moving cards to Done Friday evening though finished Tuesday | Throughput bunches on Friday, cycle time looks artificially long | Log events timely, standardize timestamp rules |
| Moving blocked items from Review back to Ready before Started | WIP and item age look falsely low | Keep Started mark, flag blocked per policy |
| Resetting Started when an item returns to Doing | Artificially short cycle time | Retain history or create new item under explicit rule |
| Counting "Closed – Duplicate" as development Done | Throughput rises with zero value | Separate outcome categories |
| Deleting Done items from the system | Cumulative Done line drops wrongly | Use immutable completion history or accurate snapshots |
| Many items started before measurement period | Top/bottom lines lack baseline | Carry initial backlog or align window cleanly |
| Changing DoD from "merged" to "deployed" | Cycle time shifts even if true speed didn't | Mark version/break, avoid direct comparison |
| Merging/splitting tickets mid-flow | Item counts and sizes change | Lineage policy, item types, and counting rules |
| Using working days for some items, calendar days for others | Distribution mixes units | Standardize and document calculation |
| Missing dependency states | Doing band hides waiting time | Add blocked/queue signals when useful |
| Bulk importing legacy records | Started jumps artificially | Separate real event time from tool import time |

### 14.4. Reopenings Complicate CFDs

When a Done item reopens:

- A CFD built from **current state** can show Done dipping in a later snapshot, clashing with "cumulative completions."
- A CFD built from **immutable completion events** can count an item as finished while it is being reworked.
- Counting each reopen as a new completion artificially inflates throughput.

Teams need a policy: reopening before genuine DoD means **not yet complete**, new post-release bugs can be **separate linked work items**, and data corrections must retain history. **No single CFD formula works across every reopen policy without defining outcomes first.**

### 14.5. Protecting Data When Building Dashboards

To read workflow, public dashboards rarely need:

- Individual names paired with private incident details.
- Ticket bodies containing customer data.
- Learner emails/phone numbers.
- Sensitive fields in logs or subject tags.

Prefer team-level charts, item IDs, and minimal metadata needed for operations. Evaluating individual performance solely by cycle time is **easily distorted** by item difficulty, dependencies, and helping teammates.

## 15. Distinguishing Cumulative Flow Models Under Incomplete Data Sources

### 15.1. Snapshots and Event Logs Differ

**End-of-day snapshot:** records each item's state at day's close. It can build daily CFDs, yet misses multiple transitions within the same day.

**Event log:** records exact timestamps entering each state. It can reconstruct snapshots, cycle times, and deeper analyses if complete and timestamps are trustworthy.

For instance, an item enters Doing in the morning, Review at noon, and Done in the afternoon. A day-end snapshot sees only **Done**. Computing sub-day cycle time or Review duration requires **event logs or direct timestamps**, which snapshots cannot reconstruct.

### 15.2. Defining Observation Timing

For daily CFDs:

- Pick a **consistent timezone**.
- Fix snapshot time, e.g., 23:59 or agreed workday end.
- Retain weekends when using **calendar days**, or explain how non-working days are omitted.
- Clearly demarcate events before/after snapshot cutoff.

Do not mix "calendar end-of-day snapshots" with cycle times in "working days only" without clarifying to readers that two time bases are compared.

### 15.3. Building a Sample Dataset Without Expensive Tools

1. Export item list and transition history for **one clear flow**.
2. Standardize Started/Finished and item types.
3. Generate observation date marks.
4. At each mark, count items in each started-yet-unfinished state.
5. Compute cumulative Done and cumulative Started per policy.
6. Compute L0–L3 boundaries and plot stacked areas.
7. For each finished item, compute cycle time from two real timestamps.
8. Plot histogram, ECDF, or scatterplot.
9. For unfinished items, compute work item age at the same timestamp.
10. Spot-check several items manually to confirm events match reality.

Do not build a custom analytics platform before the team understands **which questions it needs to answer**.

## 16. Connecting Flow Metrics with Scrum, Kanban, XP, and User Value

### 16.1. Kanban: Improving How Work Moves Through the System

Kanban emphasizes:

- Defining workflow, started, and finished.
- Visualizing work and states.
- Controlling **WIP**.
- Managing aging items.
- Observing **throughput, cycle time, and work item age**.
- Using data to test policy improvements and raise predictability.

CFDs show **cumulative flow**; cycle time distributions help set conditional expectations. No rule requires every Kanban team to share identical columns or time thresholds.

### 16.2. Scrum: Flow Metrics Complement, Never Replace Scrum

In Scrum:

- **Product Goal** guides product value.
- **Product Backlog** is ordered and managed effectively by the Product Owner.
- **Sprint Goal** focuses Developers on the Sprint's objective.
- **Definition of Done** ensures Increments meet agreed quality.
- **Sprint Review** inspects results and learns from stakeholders.
- **Sprint Retrospective** inspects ways of working to find improvements.

A CFD can expose stories piling in Review late in a Sprint; cycle time distributions reveal how widely completion times vary. Yet **Scrum does not require a CFD or a specific p85 threshold**.

If Finished = meeting DoD, every item in the distribution must satisfy that same bar. Never lower DoD to steepen the Done line on the final day of a Sprint.

### 16.3. Velocity Differs from Throughput and Cycle Time

| Metric | Common unit | Appropriate purpose | Must not directly infer |
| --- | --- | --- | --- |
| **Velocity** | Story points finished/Sprint, if using points | Internal historical planning reference | Individual productivity, user value, absolute hours |
| **Throughput** | Items finished/period | View completion capability of a flow | Value per item or quality without additional measures |
| **Cycle time** | Hours/days/weeks from Started to Finished | Time an item traverses flow | Total lead time from request if Started follows arrival |
| **WIP** | Open items | Inventory level and focus capacity | How busy each individual is |
| **Outcome metric** | Goal completion rate, business defects, feedback... | Did users receive value? | Definite causality without proper study design |

If a team closes 20 tiny stories instead of 5 big ones, throughput rises without proving higher capability or value. Understand the item set, size, quality, and goals.

### 16.4. XP and Quality Shape Distributions

XP practices like **TDD, CI, pair programming, refactoring, and small releases** reduce late-discovered bugs, cut rework, and help items flow smoothly.

However:

- When adding tests or raising DoD, cycle time may rise temporarily.
- Green tests alone do not guarantee users receive value.
- Cutting cycle time by skipping tests can trigger post-release incidents.
- Item difficulty, incidents, and dependencies also drive distribution variance.

To judge engineering improvements, view **flow + quality + outcomes**, not just one percentile.

### 16.5. Do Not Optimize Charts Instead of Users

The workshop team's real problem is learners **being able to register properly and understand status**. Faster workflow only pays off if:

- Software enforces capacity rules.
- No data leaks occur.
- Severe defects drop.
- Users receive useful Increments sooner and more often.
- Delivery capability stays sustainable across cycles.

**A "pretty" CFD cannot compensate for confirming the wrong seat.**

## 17. Practice Scenario: The Workshop Team Diagnoses Slow Delivery

### 17.1. Problem

For six weeks, the Product Owner hears that registration-status updates arrive erratically. Developers say "we still close lots of stories," yet Support sees learners waiting long for display-bug fixes.

The team gathers **hypothetical** data:

| Signal | First three weeks | Next three weeks |
| --- | ---: | ---: |
| Average weekly throughput | 9 items | 9 items |
| Period-end WIP | 10 items | 18 items |
| Items in Review | 3 | 9 |
| p85 cycle time under same method | 7 days | 12 days |
| Severe post-handoff defects | 1 | 2 |
| Open items aged past SLE | 2 | 6 |

Responsible reading:

- Average throughput **did not rise** despite higher WIP.
- Thicker Review band suggests inventory may be piling up there.
- Higher p85 cycle time suggests a longer completion tail.
- Rising aging open items is a warning signal outside the histogram.
- Quality must be examined alongside since post-handoff bugs also rose.

Yet numbers **do not prove Review is the sole cause**. Perhaps the later three weeks tackled larger user stories, a new test suite added checks, or interruptions hit.

### 17.2. Brief Investigation Instead of Blame

The team samples items currently in Review:

- Three items await an authorization specialist reviewer.
- Two items lack integration tests needed for meaningful review.
- Four items received initial review yet await status-rule clarification.

Approach:

1. Separate **awaiting Review** from **Review in progress**.
2. Check whether WIP policy lets Developers pull new work when Review is full.
3. Pair/share knowledge in authorization code.
4. Add risk-based tests for recurring scenarios.
5. Trial a WIP cap and finish-supporting rule.
6. Monitor quality guardrails and user feedback afterward.

The breakdown numbers are **hypothetical for the scenario**, illustrating what data to gather rather than describing a real team.

### 17.3. Timebound Improvement Experiment

Example hypothesis:

> "If over the next two weeks the team caps new starts when Review is full and adds pairing on authorization, items waiting long for review will decrease while DoD and post-handoff bugs do not worsen."

To test:

- **Baseline:** items in Review, work item age, throughput, cycle time distribution of comparable items, post-release bugs.
- **Intervention:** WIP policy and pairing, without skipping tests.
- **Trial span:** long enough to observe multiple finished and open items; two weeks is illustrative.
- **Evaluation:** Review band, WIP, percentiles, open item age, and quality.
- **Confounders:** work-type shifts, leave, incidents, or Done definition edits.
- **Next decision:** keep/adjust/stop trial; record what cannot yet be concluded.

This is a **work-system experiment**, not "setting a quota that everyone must review 20% faster."

### 17.4. How to Report to Stakeholders

A clear message could be:

> "Throughput across both periods is similar, yet open work and Review backlog grew. Cycle time distribution for comparable items shows a longer tail, and several open items have aged. The team is piloting a policy restricting new starts when Review is full while strengthening tests and knowledge sharing. We will watch completed counts, durations, defects, and user feedback together before concluding improvement."

This message avoids promising every story finishes within one threshold prematurely, while showing stakeholders **signals, hypotheses, and concrete actions**.

## 18. Common Interpretation Mistakes

| Mistake | Why wrong | Fix |
| --- | --- | --- |
| Reading Started line height as WIP | That is cumulative starts, not active work | WIP = Started − Finished at same boundary and time |
| Seeing thick Review band and blaming slow reviewers | Band shows inventory, not root cause | Check queues, blockers, sizes, and history |
| Treating horizontal CFD gap as exact per-item cycle time | Nth started may not be Nth finished | Compute per-item from timestamps |
| Reporting only average cycle time | Hides spread and long tail | Add median, histogram/ECDF/percentiles |
| Treating p85 as a hard deadline | Percentiles describe distributions, not individual guarantees | State threshold, share, and data conditions |
| Computing percentiles without stating method | Nearest-rank and interpolation differ | Disclose method, sample size, units |
| Using 8 items to forecast like large datasets | Tiny sample easily skewed by one item | State limits and keep collecting data |
| Inspecting only Done items | Misses very old unfinished items | Read aging WIP in parallel |
| Deleting outliers because they look ugly | Hides real risk | Investigate and separate types only with valid grounds |
| Comparing Ready-to-Done with Doing-to-Done cycle times | Different boundaries create fake gaps | Normalize or split periods |
| Counting canceled/duplicate as delivered value | Inflates throughput | Define outcomes and counting rules |
| Bulk-closing on Friday | Creates fake Done spikes | Log real events and audit data |
| Treating higher throughput as proof of higher value | Size/quality may differ | Tie to Product Goal, outcomes, defects |
| Improving WIP by moving blocked items off-board | Prettier chart while users still wait | Keep in WIP per DoW |
| Calling a bottleneck from one snapshot | Daily fluctuations may mislead | Inspect multiple periods and item history |
| Applying Little's Law to a brand-new finite batch | Fails steady-state conditions | Use when scope and conditions hold |
| Ranking Developers by personal cycle time | Difficulty, dependencies, and support vary | Use system metrics to learn |
| Mixing calendar days and working days | Calculations mix units | Standardize time basis upfront |
| Changing DoD to steepen the Done line | Lowers quality, fakes improvement | Protect guardrails and log policy edits |
| Measuring without a decision question | Busy dashboards drive no improvement | Link signals to hypotheses, actions, and reviews |

## 19. Guided Practice Exercises

### 19.1. Exercise A — Reading WIP From CFD Boundaries (10 min)

A CFD has Done at the bottom and Started at the top. Day-end values:

| Day | Cumulative Started | Cumulative Done |
| ---: | ---: | ---: |
| 1 | 15 | 10 |
| 2 | 20 | 12 |
| 3 | 28 | 14 |
| 4 | 34 | 20 |
| 5 | 39 | 29 |

Tasks:

1. Compute WIP for each day.
2. Which day saw the biggest WIP jump?
3. What is throughput from end of day 3 to end of day 5?
4. Can you conclude items in Review increased?
5. If user stories started before the period, what must be checked in the source data?

**Answers:**

- WIP = **5, 8, 14, 14, 10**.
- Day 2 to day 3 saw a **6-item** jump, the largest increase.
- Throughput from end of day 3 to end of day 5 = **29 − 14 = 15 items**, barring special closures.
- **Cannot isolate Review** from Started and Done alone; state bands/lines are needed.
- Check baseline carry-over, boundaries, outcomes, and start-of-period consistency.

### 19.2. Exercise B — Analyzing a Congested Band (10 min)

A chart shows the Review band rising from 2 to 10 items over three weeks. Throughput did not rise.

State:

1. Three causal hypotheses.
2. Three additional data points to inspect.
3. One small improvement action without lowering quality.
4. What evidence would make you change hypotheses?
5. Why not evaluate a reviewer by the Review band?

**Hint:** under-resourced review, oversized items, unclear tests/requirements; inspect blocker reasons, transition history, review queue age, sizes, specialist dependencies, and DoD. Trial pairing/curbing new starts and observe results.

### 19.3. Exercise C — Building a Frequency Table and ECDF (15 min)

Given eight cycle times in calendar days:

~~~text
[2, 4, 4, 4, 5, 5, 6, 5]
~~~

Tasks:

1. Sort ascending.
2. Compute min, max, mean, median.
3. Compute completion share within **4 days or less**.
4. Compute completion share within **5 days or less**.
5. Compute p85 via nearest-rank.
6. Write a cautious forecast matching the sample.

**Answers:** Sorted **[2,4,4,4,5,5,5,6]**; min 2; max 6; mean **4.375**; median **4.5**; ≤4 days **4/8 = 50%**; ≤5 days **7/8 = 87.5%**; nearest-rank p85 is the 7th value, **5 days**. Data describes only **eight finished items**.

### 19.4. Exercise D — Combining Cycle Time and Work Item Age (15 min)

At day 11 in dataset A–H:

1. Which items are unfinished?
2. What is WIP?
3. What are G and H's ages in days?
4. Can G and H enter the finished-items histogram on day 11?
5. If an item is aged 12 days while historical p85 is 5 days, what should be done?

**Answers:** G and H; **WIP = 2**; G age **5 days** (11 − 6), H age **3 days** (11 − 8). They **lack final cycle times** on day 11. For a 12-day-old item, check blockers, scope, help options, and update forecasts; do not conclude individual fault.

### 19.5. Exercise E — Why Two Charts Might Disagree (15 min)

A dashboard shows WIP plunging from 18 to 6 in one day while throughput rises by only two items.

Propose at least four possibilities:

- Items canceled or moved to another workflow.
- Filters/item types changed.
- Started point was edited.
- Tool bulk-moved unfinished cards.
- Items reopened or merged.
- Data ingestion/logging gaps.
- A real shift in processing.

Explain which event history and policies to check to tell them apart. **Do not jump to "productivity skyrocketed" from one data point.**

### 19.6. Exercise F — Hypothetical Throughput and WIP via Little's Law (10 min)

A system has multi-period data and operates relatively steadily:

- Average throughput **6 items/week**.
- Average cycle time **1.5 weeks**.

1. Under Little's Law applicability, roughly what is average WIP?
2. If one day's snapshot shows WIP 25, can you immediately declare a breach?
3. What happens if throughput stays constant while WIP rises steadily?
4. Why not use the formula to demand each person work faster?

**Answers:** 6 × 1.5 = **9 items average WIP** under steady assumptions. A single snapshot of 25 may reflect variance or scope changes; check trends and data quality. If WIP grows steadily with flat throughput, completion times will lengthen in a corresponding system.

### 19.7. Exercise G — Distinguishing SLE From Commitments (10 min)

A team has adequate historical data and states: **85% of items finish in 8 calendar days or less**.

Answer:

1. What does it say about the remaining 15%?
2. Does a 9-day item age mean an employee breached a contract?
3. If the Product Owner must reliably ship a feature before a workshop date, can SLE alone guarantee it?
4. Must SLE be rebuilt if the team switches Finished from "merged" to "deployed"?

**Hint:** SLE is a probabilistic expectation, not a guarantee for every item. Real deadlines require checking dependencies, scope, risks, capacity, contingencies, and related commitments. Changing Finished **requires updating** data and interpretations.

### 19.8. Exercise H — Designing a Team Dashboard (20 min)

Choose a software service and draft a dashboard containing:

- CFD with band legend and Started/Finished.
- Weekly throughput.
- Cycle time scatterplot.
- Histogram or ECDF with disclosed percentile method.
- Aging WIP of unfinished items.
- Item types, period, time units, and DoW version.
- One quality guardrail and one user outcome.
- One operational question the dashboard must help answer.

Have someone else inspect the dashboard **without prior explanation** and answer:

1. Is WIP widening?
2. Which band needs investigation?
3. Within how long did 85% of sample items finish?
4. Which open items have high age?
5. Is there enough evidence to change the process?
6. What **cannot yet be concluded**?

If readers fail to answer or misread denominators, fix labels, legends, and definitions.

### 19.9. Exercise I — Selecting an Improvement Experiment (15 min)

CFD shows the Review band growing, scatterplot shows several long-duration items, and aging WIP shows three old items waiting on reviewers.

Write:

- Hypothesis and supporting data.
- Small two-week intervention.
- Policy owner and collaboration method.
- Pre/post metrics for WIP, Review wait, cycle time, and bugs.
- Side effects to monitor.
- Review point and criteria to keep/adjust/stop.

Do not use "everyone must boost throughput by 30%" as a default action.

### 19.10. Self-Assessment Rubric

| Criterion | Developing | Proficient | Strong |
| --- | --- | --- | --- |
| **Boundaries and data** | Unclear Started/Finished | Computes measures with consistent points | Handles baselines, cancellations, reopenings, and policy changes |
| **Reading CFDs** | Confuses cumulative lines with WIP | Reads bands, WIP, and slopes accurately | Tracks multi-period shifts, forms grounded hypotheses |
| **Reading distributions** | Looks only at mean | Uses histogram, median, ECDF, percentiles | Understands tails, sample size, bias, and methods |
| **Aging WIP** | Ignores unfinished work | Tracks item age and blockers | Combines SLE and blameless finish-first triage |
| **Forecasting** | Treats p85 as firm deadline | States probability, threshold, dataset | Recognizes when historical data no longer applies |
| **Agile improvement** | Uses metrics to rank people | Picks one intervention and re-measures | Combines flow, quality, Product Goal, and feedback |

## 20. Ready-to-Use Templates

### 20.1. Dashboard Data Definition Template

~~~text
Service / workflow:
Value recipient:
Work item type:
Item size / decomposition level:
Started = event:
Finished = event:
States between Started and Finished:
Does Blocked count in WIP:
How cancellations / duplicates / reopenings are handled:
Snapshot or event log:
Timezone:
Cycle time unit: hours / calendar days / working days:
Date range, filters, and item count:
DoW / DoD version:
Data quality owner and audit date:
~~~

### 20.2. 10-Minute CFD Reading Template

~~~text
Timeframe and subject:
Period-start / period-end Started:
Period-start / period-end Done:
Period-start / period-end WIP:
Throughput in period:
Thickening state band:
Thinning state band:
Notable item ages:
Any policy changes or bulk edits:
Three causal hypotheses:
Extra data to check:
Interim decision and review point:
~~~

### 20.3. Cycle Time Distribution Reading Template

~~~text
Item type and boundaries:
Finished item count in sample:
Min / Max:
Mean:
Median:
Percentile and calculation method:
Completion share <= threshold:
Outliers and known reasons:
Are any open items excluded from distribution:
Current aging WIP:
Time unit:
DoW/DoD changes in period:
Is SLE appropriate yet, and why:
Forecasting limitations:
~~~

### 20.4. Workflow Improvement Proposal Template

~~~text
Problem relative to Product Goal:
CFD signal:
Cycle time / ECDF signal:
Aging WIP signal:
Quality and outcome data:
Hypothesis to test:
Small intervention:
Related WIP / Review / Verify policy:
Trial duration and owner:
Baseline and monitoring thresholds:
Side effects / guardrails:
How to react if intervention worsens metrics:
Post-trial results:
Keep / adjust / stop decision:
~~~

Templates are not mandatory Scrum or Kanban rules. They help only if they guide the team to **see the right problem, make choices, and learn from results**.

## 21. Checklist Before Making Decisions From CFDs and Time Distributions

**Workflow and data accuracy:**

- [ ] Everyone knows which work item types are measured.
- [ ] Started and Finished are clear events, never altered silently.
- [ ] Intermediate states between Started and Finished are logged consistently.
- [ ] Blocked remains in WIP per policy; waiting time is not deleted.
- [ ] Timestamps share identical timezone and units.
- [ ] Cancellations, duplicates, reopenings, and service transfers have explicit rules.
- [ ] Initial carry-over and pre-started items are handled properly.
- [ ] Several items were manually audited against real history.

**Reading CFDs:**

- [ ] Know X-axis, Y-axis, legend, and band stacking order.
- [ ] WIP is read as **vertical** distance between Started and Done.
- [ ] Each state band equals the difference between adjacent lines.
- [ ] Throughput is read from Done growth over an interval.
- [ ] Never infer a single cause solely from a thickening band.
- [ ] Horizontal gaps are read cautiously, not mistaken for per-item cycle time.
- [ ] Unusual rises/drops are checked against data/policy edits.

**Reading cycle time distributions:**

- [ ] Have per-item started/finished data, not just the CFD graphic.
- [ ] Histogram or frequency table exposes any long tail.
- [ ] Median, mean, and percentiles are interpreted appropriately.
- [ ] Percentile method, sample size, item types, and period are disclosed.
- [ ] ECDF accurately answers "what percentage within ≤ t."
- [ ] SLE specifies share, threshold, unit, and applicable conditions.
- [ ] Never promise every item hits the p85/p95 mark.
- [ ] Unfinished items are inspected via **work item age**, never silently ignored.
- [ ] Small sample sizes and work-mix shifts are noted as forecast limits.

**Responsible improvement:**

- [ ] CFD, distribution, and aging WIP signals are read together.
- [ ] Team has a hypothesis, verification plan, and one small intervention.
- [ ] Never use velocity, throughput, or cycle time to score individuals.
- [ ] When DoD or DoW changes, team documents the data break.
- [ ] Guardrails on defects, permissions, quality, and data are not traded for pretty charts.
- [ ] User outcomes and Product Goal are checked alongside flow efficiency.
- [ ] Team has a review milestone to keep, adjust, or stop the improvement.

**Conclusion:** **CFDs and cycle time distributions are two complementary lenses**. A CFD shows **where work accumulates, whether WIP grows, and whether departures keep pace with arrivals**. Histograms, ECDFs, percentiles, and scatterplots show **how long completed items actually took and how widely durations vary**. Aging WIP ensures stuck items are not hidden merely because they lack a cycle time yet. When teams align boundaries, protect data quality, and inspect metrics alongside product value, Agile teams can **forecast more carefully, finish useful work more regularly, and improve on evidence rather than guesswork**.

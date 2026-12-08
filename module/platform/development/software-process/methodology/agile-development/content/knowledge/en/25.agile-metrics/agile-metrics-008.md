# Using Remaining-Work and Completed-Work Charts

## Learning Objectives

After this lesson, you can:

- Explain two common chart types in Agile measurement: **Burndown chart** (remaining work) and **Burnup chart** (completed work relative to total scope).
- Accurately read **time axis, work units, actual line, reference line, and scope changes**; distinguish chart line movement from actual value received by users.
- Build chart data from items **meeting the Definition of Done (DoD)**, avoiding counting unfinished work as complete.
- Compute and explain burndown/burnup for a **ten-day Sprint**, including when the team adds or removes items within the tracked scope.
- Use charts to **ask questions, locate bottlenecks, adapt plans, and communicate risks**, without turning charts into pressure tools on individuals.
- Compare charts at the **Sprint, release, and Product Goal** levels, noting impacts of scope shifts, story-point units, item counts, and remaining effort hours.
- Distinguish Burndown/Burnup from **velocity, throughput, cycle time, work item age, and Cumulative Flow Diagrams (CFD)**; know when another lens is needed.
- Practice on an online learning platform example, construct calculation tables, interpret figures, and propose evidence-based actions.

## 1. Charts Are Not the Goal of Agile

A team building a Java learning platform has a Sprint Goal:

> "Enrolled learners can open the exact first lesson with valid access permissions."

Each day the team updates its work board. The Product Owner wants to know what risks threaten the goal; Developers need to know which items are stuck; stakeholders want to know whether useful product slices have genuinely finished.

Two charts can support that discussion:

- **Burndown chart:** up to this moment, **how much work remains** in the tracked scope?
- **Burnup chart:** up to this moment, **how much work is finished**, and what is the **total work currently treated as scope**?

Yet a pretty chart does not automatically guarantee:

- Learners open the right lesson or private content stays protected.
- Items meet DoD and integrate cleanly.
- The Sprint Goal or Product Goal is meaningful and achieved.
- The next item can ship on a guaranteed date.
- The team works sustainably and learns from feedback.

**The purpose of Agile measurement is improving decisions**, not driving the team to force chart lines into a "textbook shape."

### 1.1. Four Questions Needed Before Any Chart

1. **What scope is measured?** Sprint Backlog, a release slice, a product goal, or a service request set?
2. **What is the unit of measure?** PBI count, story points, *remaining* effort hours, or another explicitly defined unit?
3. **What counts as complete?** Moving to "Code review," "Ready for QA," or genuinely **Done per DoD**?
4. **Who will use the chart to decide what?** Adjusting the Sprint Backlog, spotting bottlenecks, updating forecasts, or discussing scope changes?

Until these four questions align, the same chart can be read into contradictory conclusions.

## 2. Burndown Chart: Viewing Remaining Work

A **Burndown chart** typically features:

- **Horizontal axis (X):** time, such as Sprint days or weeks before a release.
- **Vertical axis (Y):** remaining work in a defined unit.
- **Actual remaining line:** remaining work logged at each milestone.
- **Reference line (ideal/guideline), if used:** steady linear burn based on initial assumptions to highlight variance; **not a promise** or value measure.

For example, initial Sprint scope is **40 estimated points**. If every PBI reaches DoD while **scope stays constant**, remaining work drops from 40 to 0.

### 2.1. Formula When the Unit Is PBI Points

For the same scope set at time `t`:

```text
Remaining(t) = Total scope(t) - Done(t)

Total scope(t): sum of estimated points of PBIs in scope at t
Done(t):        sum of points of in-scope PBIs that met DoD by t
Remaining(t):   sum of points of in-scope PBIs not yet at DoD
```

Conditions to preserve:

- **Same unit** across scope, Done, and remaining.
- Each PBI counts **only once** at Done; never multiply work because one PBI has multiple tasks.
- Never award partial Done points for "70% coded" if the PBI has not met DoD.
- If scope changes, log **date and reason**, never silently erasing history.
- If a Done PBI must reopen because it did not truly meet DoD, data must reflect **consistent status and counting policy**, avoiding hiding defects.

For **remaining effort hours**, calculation can sum updated remaining estimates per task rather than subtracting logged hours from initial plans. That distinction appears later.

### 2.2. What Is the Ideal Reference Line?

With 40 initial points over 10 tracked working days, a uniform guideline might be:

```text
Ideal remaining(day) = 40 × (1 - day / 10)

Day:              0   1   2   3   4   5   6   7   8   9  10
Ideal remaining: 40  36  32  28  24  20  16  12   8   4   0
```

This is merely a **visual guide** assuming fixed scope and steady completion. Because PBIs usually count as Done only once all completion criteria pass, the actual line often **runs flat for days and drops in steps**.

**Never conclude from the actual line sitting above ideal that Developers are "working slowly."** Big PBIs may be nearly Done, blocked on a dependency, or scope may have shifted. Inspect actual items and goals.

## 3. Burnup Chart: Viewing Completed Work and Total Scope

A **Burnup chart** typically features:

- **X-axis:** time.
- **Y-axis:** one consistent work unit.
- **Done line:** cumulative work **completed** at each milestone.
- **Total Scope line:** total work **in tracked scope** at that milestone.

Unlike burndown, burnup reveals **two separate variables**: work the team completes and scope added or removed.

### 3.1. Why Does the Total Scope Line Matter?

Suppose initial scope is 40 points. The team finishes 4 more points today, while the Product Owner and Developers clarify a new requirement adding 8 points to scope appropriately.

- **Done rises 4 points.**
- **Total Scope rises 8 points.**
- **Remaining rises 4 points** compared to yesterday.

On a burndown, you see only a line **going up**, easily misread as moving backward. On a burnup, you see **both events**: the team finished more work *and* scope grew.

### 3.2. Burnup Formulas

```text
Done(t)       = total work meeting DoD by t
Scope(t)      = total work in tracked scope at t
Remaining(t)  = Scope(t) - Done(t)
```

When **Done equals Scope**, all work currently in tracked scope is complete. However, if scope was cut down, the two lines meeting **does not mean** the full original product goal was achieved. Teams must state **what work was removed and its effect on user outcomes**.

### 3.3. Burnup Differs From a Throughput Chart

- **Burnup:** **cumulative** Done since the start of a scope.
- **Throughput:** count of items **finished per time unit**, e.g., 4 PBIs/week.

If week 1 finishes 3 PBIs and week 2 finishes 5 PBIs:

```text
Throughput:  week 1 = 3; week 2 = 5
Burnup Done: end of week 1 = 3; end of week 2 = 8
```

Never treat a short-term burnup slope as a commitment that future speed will stay identical.

## 4. Comparing Burndown and Burnup

| Aspect | **Burndown** — remaining work | **Burnup** — completed work |
| --- | --- | --- |
| **Direct question** | How much in-scope work remains? | How much is Done and what is current total scope? |
| **Lines drawn** | Remaining; optionally ideal. | Cumulative Done and Total Scope. |
| **Normal direction** | Generally trends downward as work reaches Done. | Done generally trends upward as work reaches Done. |
| **Effect of adding scope** | Remaining can rise even though the team finished work. | Total Scope line rises; Done line shows separate progress. |
| **Effect of cutting unfinished scope** | Remaining drops **without completing work**. | Total Scope line drops; Done does not automatically rise. |
| **Strength** | Quick read of remaining work, especially in steady-scope Sprints. | Makes progress distinct from scope changes transparent. |
| **Limitation** | Easy to misread why lines move up/down without a scope log. | Meeting lines can create an illusion of goal attainment after scope cuts or point redefinitions. |
| **When helpful** | Adapting plans, asking why items are not Done. | Discussing Done, scope, and plan changes with stakeholders. |

**Neither chart is universally superior.** Teams can plot both from one dataset or pick whichever serves actual decisions. What matters is **never losing scope history or the Definition of Done**.

## 5. End-to-End Example: A 10-Day Sprint on the Java Learning Platform

Suppose the Scrum Team's Sprint Goal is:

> **"Enrolled learners can open the first lesson with accurate access permissions."**

The initial Sprint Backlog holds PBIs estimated in the team's internal points, totaling **40 points**. This unit is purely illustrative under **internal estimation conventions**, not universally convertible to hours.

### 5.1. Events During the Sprint

- **Day 0:** initial tracked plan locked, total scope 40, zero PBIs at DoD.
- **Day 4:** through clarification with the Product Owner, the team adds **8 points** of related work, bringing total scope to 48; the change is logged and checked to **avoid endangering the Sprint Goal**.
- **Day 7:** the team and Product Owner remove **5 points** of unfinished items from Sprint scope to focus on the goal; total scope becomes 43. Removed items do not become Done and still belong in Product Backlog management.
- **Day 10:** Sprint ends; **41 points** of final scope met DoD, **2 points** remain unfinished.

This is a simulated example. Values deliberately feature **scope changes** so learners distinguish completed work from items removed from the plan.

### 5.2. Source Dataset

| Day | Scope in Sprint | Cumulative Done | Remaining = Scope − Done | Notable event |
| ---: | ---: | ---: | ---: | --- |
| 0 | 40 | 0 | 40 | Initial plan. |
| 1 | 40 | 0 | 40 | PBIs in progress, none at DoD yet. |
| 2 | 40 | 4 | 36 | One PBI completed. |
| 3 | 40 | 8 | 32 | Completed 4 more points. |
| 4 | 48 | 12 | 36 | Completed 4 more; **scope increased by 8**. |
| 5 | 48 | 18 | 30 | Completed 6 more. |
| 6 | 48 | 22 | 26 | Completed 4 more. |
| 7 | 43 | 25 | 18 | Completed 3 more; **removed 5 unfinished points from Sprint**. |
| 8 | 43 | 31 | 12 | Completed 6 more. |
| 9 | 43 | 37 | 6 | Completed 6 more. |
| 10 | 43 | 41 | 2 | Sprint ended; a portion still not at DoD. |

Verify each row via **Scope − Done = Remaining**. Done rises only when a PBI meets DoD; **never credit partial points for written code lacking mandatory tests or integration**.

### 5.3. Burndown Chart From the Dataset

```mermaid
xychart-beta
    title "Burndown - remaining work by day"
    x-axis [0,1,2,3,4,5,6,7,8,9,10]
    y-axis "Points" 0 --> 50
    line [40,40,36,32,36,30,26,18,12,6,2]
```

**How to read:** X-axis is days 0–10; Y-axis is **remaining PBI points**. The upward step on day 4 does not prove poor performance: the team finished 4 points that day while scope rose by 8 points.

If a Markdown viewer does not render `xychart-beta`, **Section 5.2's table remains the authoritative source** to build charts in spreadsheets or backlog tools.

### 5.4. Burnup Chart on the Same Dataset

```mermaid
xychart-beta
    title "Burnup - completed work and total scope"
    x-axis [0,1,2,3,4,5,6,7,8,9,10]
    y-axis "Points" 0 --> 50
    line [0,0,4,8,12,18,22,25,31,37,41]
    line [40,40,40,40,48,48,48,43,43,43,43]
```

In the chart above, the **first line** is cumulative Done `0 → 41`; the **second line** is Total Scope `40 → 48 → 43`. The two lines **do not meet** at Sprint end: 2 points remain unfinished per the active definition.

Do not rely on default renderer colors to read the graph; use **line order plus the data table** to determine meaning.

### 5.5. Two Key Events Explained With Arithmetic

**Day 3 → Day 4:**

```text
Scope:       40 → 48  (+8)
Done:         8 → 12  (+4)
Remaining:   32 → 36  (+4)

Remaining change = +8 scope − 4 Done = +4
```

Even though the team finished 4 more points, burndown **rose 4 points** because scope expanded more strongly. Burnup separates those two movements.

**Day 6 → Day 7:**

```text
Scope:       48 → 43  (−5)
Done:        22 → 25  (+3)
Remaining:   26 → 18  (−8)

Remaining change = −5 scope − 3 Done = −8
```

Burndown dropping 8 points **does not mean 8 points were completed**. Only **3 points reached Done** that day; the extra drop came from **removing 5 unfinished points from scope**.

**Lesson:** when scope shifts, never read burndown slope as a lone measure of throughput or capability.

### 5.6. Responsible End-of-Sprint Conclusion

We can state:

- Initial Sprint scope: **40 points**.
- Net scope adjustment: **+8 − 5 = +3 points**, making final scope **43 points**.
- PBIs meeting DoD within final scope: **41 points**.
- Unfinished: **2 points**; not counted as a completed Increment.
- The ratio `41/43 ≈ 95.3%` describes only **the share of final scope points**, not 95.3% completion of the Product Goal, nor automatic proof the Sprint Goal succeeded.

Evaluating the **Sprint Goal** must rest on a **working Increment and learner behavior**, not a point ratio. If the 2 remaining points belong to core access-control protection, the outcome differs starkly from them being minor clarified polish.

## 6. How the Quantities Connect

```mermaid
flowchart LR
    A["In-scope PBIs"] --> B["Scope at time t"]
    A --> C["Verify DoD"]
    C -->|Passed| D["Cumulative Done at t"]
    C -->|Not yet| E["Not counted Done"]
    B --> F["Remaining = Scope - Done"]
    D --> F
    B --> G["Burnup: Scope line"]
    D --> H["Burnup: Done line"]
    F --> I["Burndown: Remaining line"]
    E --> J["Track WIP, blockers, work item age"]
```

The diagram shows **Burndown and Burnup can come from the same dataset**; when scope shifts, update both views. Meanwhile, an unfinished PBI sitting in WIP **still requires inspection** via the task board and flow signals to take timely action.

## 7. When to Use Item Count, Story Points, or Remaining Effort Hours?

The measurement unit strongly shapes how charts are read.

### 7.1. PBI Count

Example: Sprint has 10 PBIs, 6 Done, 4 remaining.

**Pros:** easy to understand, low overhead, tied directly to Done status.

**Limitations:** a tiny label fix and a multi-system integration PBI both count as **one**, potentially hiding size and uncertainty. When PBIs vary widely in size, raw counts struggle as forecasts.

Works well when the team **slices items relatively small and uniform**, or wants to track **work unit count** without inferring effort.

### 7.2. Story Points

Story points are a **relative estimation scale per internal team convention**, commonly reflecting size/complexity and uncertainty per team agreement.

**Pros:** helps weigh items of differing scale and observe relative completed scope.

**Limitations:**

- Not work hours, and **no universal conversion factor** turns points into days or staff.
- Points across two teams **are not inherently comparable**.
- Redefining scales repeatedly or splitting PBIs to inflate Done points destroys chart meaning.
- Points completed in a Sprint **do not directly measure user value**.
- The Scrum Guide **does not mandate story points, Planning Poker, or velocity**.

If using points, keep **estimation and tracking rules steady enough for over-time comparison**, while disclosing scope or rule changes.

### 7.3. Remaining Effort Hours

Some teams track **updated estimated remaining work time** for tasks:

```text
End-of-day remaining effort =
  sum of updated hours still estimated to finish open tasks
```

For example, a task was initially estimated at 20 hours. After 8 hours of real work, the team discovers external integration is trickier and assesses **25 hours still remain**.

**Remaining effort is 25 hours**, not `20 − 8 = 12 hours`. Estimates **update with new knowledge**; remaining work can rise even after effort was spent.

| Number type | Meaning | Interchangeable? |
| --- | --- | --- |
| **Original estimate: 20 hours** | Forecast before starting. | Does not equal actual hours. |
| **Spent effort: 8 hours** | Hours already expended. | Does not prove 12 hours remain. |
| **Updated remaining: 25 hours** | Fresh estimate of work still needed. | Can rise as risks emerge. |
| **Elapsed time: 3 calendar days** | Time passed on the calendar. | Does not equal work hours or Done share. |

If burndown uses **remaining hours**, the line can climb from *re-estimation* without scope growth. Therefore **log estimate revisions, scope changes, and genuine Done completions separately**.

### 7.4. Match Units to the Question

| Question | Potentially useful unit | Warning |
| --- | --- | --- |
| How many items reached Done? | PBI count, throughput. | Meaningful only if work units and counting rules are clear. |
| Within estimated scope, how much remains? | Story points if team uses consistent practice. | Never use points to compare individuals or teams. |
| How much technical effort remains on tasks? | Updated remaining hours/days. | Not identical to calendar duration or delivery certainty. |
| How much user value shipped? | Usable features/value slices, outcome/goal metrics. | Done PBIs alone do not prove learners met goals. |

**Never mix story points and effort hours on one axis**, nor sum differently defined PBI categories without explicit conversion rules.

## 8. When Does an Item Count as "Completed"?

The easiest way to distort both charts is an **inconsistent Done definition**.

### 8.1. Definition of Done Protects the Meaning of the Done Line

In Scrum, the **Definition of Done** is the commitment tied to the Increment, describing mandatory quality criteria for completed product slices. A PBI failing DoD **does not count as part of a completed Increment**, even if coded or demoed locally.

Example PBI "Learner enrolls in free course" business criteria:

- Eligible learner enrolls successfully.
- Retried requests do not create duplicate enrollments.
- Unauthenticated users cannot enroll illegitimately.
- Capacity and permission rules are verified.

Product DoD might further require:

- Code integrated, relevant tests passing.
- No unresolved mandatory permission/data issues.
- Journey works alongside existing product parts.
- Applicable quality, operational, or documentation criteria completed.

Only once applicable conditions pass are **the PBI's points added to Done**, under one consistent rule.

### 8.2. Task Done Is Not PBI Done

A PBI has tasks "build API," "create DB migration," "build UI," "test permissions," "integrate." Even if four of five tasks finish, the PBI may still be **not Done**.

Teams may use a **remaining task effort** chart to inspect technical completion, yet never turn it into a **Done PBI points burnup** claiming the product is 80% complete.

### 8.3. When Defects Are Found After an Item Was Marked Done

Distinguish two cases:

- **Item never actually met DoD when closed:** update status and metrics transparently per policy rather than hiding unmet criteria.
- **A new defect surfaced after verified completion:** create appropriate bug-fix work and analyze quality/impact. Do not automatically rewrite all past history as though no working software ever finished.

**Keep event history and measurement policies consistent**, documenting any data corrections openly so charts do not become tools for rewriting the past to suit reports.

## 9. Scope Changes: Read Chart Lines Alongside a Decision Log

In Agile environments, backlogs evolve as feedback arrives. Yet **changes must never be hidden**; inside a Sprint, protect the Sprint Goal.

### 9.1. Sprint Backlog Differs From Product Backlog

- **Product Backlog** is the ordered list of work needed to improve the product, managed effectively by the Product Owner.
- **Sprint Backlog** comprises the Sprint Goal, selected PBIs, and Developers' plan to build the Increment, adapted as new learning emerges during the Sprint.
- **During a Sprint**, scope may be clarified and renegotiated with the Product Owner as more is learned, **without endangering the Sprint Goal** or lowering quality.
- The Sprint Goal is a commitment to uphold; **never treat every point shift on a chart as license to change goals arbitrarily**.

These rules explain why the scope line can move, while **each shift needs rationale and goal-impact review**.

### 9.2. Logging Changes With Reasons

A minimal log table:

| Time | Item | Change type | Magnitude | Rationale and impact |
| --- | --- | --- | ---: | --- |
| Day 4 | Verify lesson-open access under new condition | Scope added | +8 points | Edge case found needing Sprint Goal protection; handling agreed. |
| Day 7 | Non-essential secondary UI polish | Removed from Sprint scope | −5 points | Focus on safe lesson-opening capability; unfinished work returns to Product Backlog. |

Looking solely at burndown, day 7 seems like **rapid completion**. The log reveals 5 points left the Sprint rather than extra value shipping.

### 9.3. Never Silently Alter the Baseline

An anti-pattern is **resetting the ideal line** at Sprint end to match final scope so everything looks on-plan. That erases learning and scope trade-offs.

You may overlay a **revised plan line** to aid forecasting from today onward, provided you state:

- This is an **updated plan**, not the original baseline.
- When and why it was updated.
- Which work was added/cut or re-estimated.
- What remains uncertain, especially unfinished PBIs.

The goal is **transparency**, not shielding charts from bends.

## 10. A Burndown Line Can Tell Many Stories

### 10.1. Line Nearly Flat for Days

**Possible causes:**

- Several PBIs in progress, none yet meeting DoD.
- Too much concurrent work started, high WIP.
- Blocked in integration/testing/approval.
- PBIs too large or not sliced by value.
- Board status not updated promptly.

**Questions to ask:**

- Which item has been open longest?
- What blocks it from meeting DoD?
- Can we help finish one slice before pulling more work?
- Are there risks to the Sprint Goal?

Never jump to "nobody is doing anything."

### 10.2. Steep Drop at Sprint End

**Possible causes:**

- Multiple small items passing integration tests together.
- Most testing deferred until Sprint end.
- Done status updated late.
- Scope was cut.
- Batched approval/integration processed only at period close.

**Action:** distinguish **genuine Done** from **scope cuts**; see whether testing/CI can start earlier. A steep drop **is not inherently bad**, yet chronically deferring verification to the last day raises delivery risk.

### 10.3. Sudden Spike Upward

**Possible causes:**

- Scope added.
- Remaining effort re-estimated upward after spotting risk.
- A PBI reopened for failing DoD.
- Tracking data error fixed.

**Action:** check data unit and change log rather than blaming work pace directly.

### 10.4. A "Textbook Smooth" Line With No User Feedback

If the team burns steady points daily yet **delivers no usable learner journey**, the chart is likely tracking **local output** instead of value. Check whether PBIs are proper vertical slices meeting DoD, integrated, and shown to stakeholders.

### 10.5. Line Reaches Zero

Verify:

1. Did all items in current scope **meet DoD**?
2. Were items **cut from scope** making zero easier to reach?
3. By what **outcomes** is the Sprint Goal evaluated?
4. Does system behavior satisfy quality, security, and data requirements?
5. Does new evidence suggest adjusting the Product Backlog next?

**Remaining at zero is a data point**, not automatic product success.

## 11. A Burnup Line Can Tell Many Stories

### 11.1. Done Rising, Scope Stable

The team is finishing items in a relatively steady scope. The gap between lines narrows.

Still ask: are DoD, value, and top-priority items satisfied? Steady Done growth **does not eliminate risk** in the final PBIs.

### 11.2. Done Rising, Scope Rising Faster

The team ships software, yet the gap to the current scope target **does not shrink** or even widens.

Questions:

- Is scope growing due to **valid new evidence** or undisciplined priority churn?
- Are stakeholders aware of forecast impacts?
- Can we slice smaller value, negotiate scope, or test hypotheses differently?
- Should **Product Goal/outcomes** be decoupled from a ballooning wishlist?

### 11.3. Scope Falling, Done Flat

The gap narrows while **no new work finishes**. Scope may have been trimmed sensibly, which is not inherently wrong, yet demands transparency:

- What was removed?
- Why is it no longer needed?
- What is the impact on users and commitments?
- Is this merely "making the chart finish on time"?

### 11.4. Done Rising While Quality Drops

A team can lift Done by relaxing bars, closing untested items, and fixing bugs later. That creates **untrustworthy progress data** when DoD shifts arbitrarily.

Keep **Done policy and quality criteria steady**, watching escaped defects and rework. Burnup helps only when Done points carry real meaning.

## 12. How Sprint-Level and Release-Level Charts Differ

### 12.1. Sprint Burndown/Burnup

- **X-axis:** typically working days inside the Sprint.
- **Scope:** Sprint work selected and adapted toward the Sprint Goal.
- **Primary users:** Developers and Scrum Team inspecting progress and adapting plans.
- **Question:** which items remain to meet the Sprint Goal within the current timebox?
- **Warning:** Sprint success is never measured solely by point percentage; **Sprint Goal and Increment** remain central.

In Scrum, the **Daily Scrum** lets Developers inspect progress toward the Sprint Goal and adapt the Sprint Backlog. Burndown/Burnup **can help**, though **not mandated** by the Scrum Guide.

### 12.2. Burnup for a Release or Large Product Slice

A release may span multiple Sprints. Burnup is often clear because scope can expand or shrink across weeks.

Suppose a release plan begins at 80 points. Later, permission verification and study-resumption capabilities are clarified, shifting scope:

| Milestone | Release scope | Cumulative Done | Remaining | Explanation |
| --- | ---: | ---: | ---: | --- |
| Start | 80 | 0 | 80 | Initial scope. |
| After Sprint 1 | 80 | 16 | 64 | Shipped course-view and initial enrollment slices. |
| After Sprint 2 | 90 | 35 | 55 | Scope +10 as new requirements clarified. |
| After Sprint 3 | 90 | 60 | 30 | Continued integration/progress slices. |
| After Sprint 4 | 100 | 82 | 18 | Scope +10 due to new priority. |
| After Sprint 5 | 100 | 95 | 5 | Unfinished PBIs remain. |

Seeing only **Done: 0 → 95** tells you lots finished. Seeing **Scope: 80 → 100** reveals the plan also grew 20 points. Never take "95 points Done" as proof 95% of **user-desired value** was achieved.

### 12.3. Product Goal Is Not One Fixed Scope Line

**Product Goal** describes a desired future state of the product. A Product Backlog can evolve repeatedly on the way there. Breaking a Product Goal into PBIs organizes work, yet total PBI points **are not a direct measure of achieving the goal**.

Example Product Goal: "Learners can safely self-enroll and start studying."

- Burnup may show many Done PBIs.
- **Outcomes** to watch: valid enrollment success rate, support contacts, permission incidents, actual lesson-opening success.

Thus product-level reports should place work charts **next to value and quality data**, never replacing them.

## 13. Burndown/Burnup and Forecasting: Conditional Use

Charts show **past and present data**; predicting the future requires explicit assumptions.

### 13.1. Why Not Project a Straight Line to Promise a Date?

If the team finished 30 points in 6 days, dividing `30/6 = 5 points/day` and declaring the last 10 points **will definitely finish in 2 days** overreaches.

Consider:

- Remaining items may carry higher dependencies or risk.
- New work may enter or scope may re-clarify.
- Testing and integration may remain even if code looks close.
- Earlier speed relied on small PBIs; internal points **do not convert linearly to time**.
- Holidays, incidents, or staffing availability may shift.

A straight projection helps **prompt questions**, not guarantee probabilities or dates.

### 13.2. Historical Throughput and Flow Data

With suitable historical data, teams can examine:

- **Throughput:** items finished per week/Sprint.
- **Cycle time:** Started-to-Done duration for completed items.
- **Work item age:** elapsed time of in-progress items.
- **WIP:** started unfinished items.
- **Scope change:** expected work churn.

These inform conditional forecasts, such as throughput distributions or **Monte Carlo** simulation when data and assumptions suffice. Yet **one Sprint's burndown does not generate reliable probabilities**.

### 13.3. SLE Differs From a Release Commitment Date

In Kanban, **Service Level Expectation (SLE)** expects how long one item traverses the workflow, expressed via duration and probability from suitable data.

An SLE for **one item** does not equal a guaranteed date for an **entire release** spanning many items, dependencies, and scope shifts. Release forecasting models remaining work count, historical delivery, and uncertainty.

### 13.4. Communicating Responsibly With Stakeholders

Instead of:

> "Burndown has 12 points left; definitely done in two days."

Say:

> "On day 8, current scope is 43 points with 31 Done; 12 points have not yet met DoD. Scope grew 8 and dropped 5 points this Sprint. We are reviewing blocked items, risks, and Sprint Goal impact; chart lines alone do not warrant guaranteeing a finish date."

This is far **more transparent and useful** than an unsupported precision number.

## 14. Distinguishing From Velocity, CFD, and Flow Measures

### 14.1. Velocity

**Velocity** is commonly used internally as story points of Done PBIs in one Sprint to gauge intake capability in comparable contexts.

Do not use velocity to:

- Compare performance between two teams with different scales.
- Impose KPI quotas requiring velocity to climb every Sprint.
- Inflate estimates to make numbers pretty.
- Replace checking quality and outcomes.

**The Scrum Guide does not mandate velocity.**

### 14.2. Cumulative Flow Diagram (CFD)

A **CFD** uses stacked areas/bands to plot work counts across **workflow states** over time, revealing WIP and queues:

- Is "In Development" thickening?
- Is "Awaiting Testing" surging?
- Does time from start to Done appear to stretch?

A burndown can sit **flat** for days without showing whether items await testing, an environment, or analysis. CFDs, workflow boards, and work item age supply **operational context**.

### 14.3. Tool Selection Table by Question

| Question | Chart/measure to view | What must not be inferred |
| --- | --- | --- |
| How much work remains in Sprint? | **Burndown**. | Flat line = people are idle. |
| How much is Done relative to shifting scope? | **Burnup**. | Lines meeting = user goal achieved. |
| Which state is work stuck in? | **CFD, workflow board, WIP/age**. | Reading burndown tells where things block. |
| How many units finish per week? | **Throughput**. | Done PBI count = customer value. |
| How long did one Done PBI take from Start? | **Cycle time**. | Mean cycle time = guarantee for all future PBIs. |
| How many points finished in Sprint? | **Internal velocity if using points**. | Higher-velocity team is always better. |
| Are learners actually benefiting? | **Outcomes, defects, quality, feedback**. | High Done count = product success. |

Multiple lenses combine cleanly, without building **an overloaded dashboard**. Keep signals that sharpen decisions.

## 15. Practical Steps to Build and Update Charts

### Step 1 — Define Scope

Specify:

- Which Sprint, release, or PBI set?
- Start and end timestamps?
- Under what policy are PBIs added/removed?
- Are items removed from a Sprint **preserved in history** and managed in the Product Backlog?

### Step 2 — Choose a Unit

Pick **one consistent unit**, such as PBI count or internal points. If using remaining task effort, align on updating remaining estimates.

Never take initial total points, subtract worked hours, and call that Remaining.

### Step 3 — Define Done

Apply DoD and count points once. Agree on:

- When is a PBI considered Done?
- Who verifies against current quality rules?
- If a Done item later fails DoD, how are status and history corrected?
- How is work in review/testing tracked so visibility isn't lost?

### Step 4 — Log Change Events

A minimal PBI-level dataset might include:

| Field | Meaning |
| --- | --- |
| `item_id` | Stable item ID, preventing double counting. |
| `scope_id` | Sprint or release the item belongs to. |
| `estimate_unit` | `item`, `point`, `hour_remaining`... per policy. |
| `estimate_value` | Item scale in the defined unit. |
| `scope_added_at` / `scope_removed_at` | Timestamps of scope changes, if any. |
| `done_at` | Timestamp meeting DoD per rule. |
| `status` | Current workflow state. |
| `scope_change_reason` | Rationale explaining line movements. |

Do not turn charts into excuses to store unnecessary personal employee data. Measure **workflow and value**, not micromanaging individuals.

### Step 5 — Generate Snapshot Table by Day/Milestone

At each milestone:

1. Sum **Scope** of PBIs currently in scope.
2. Sum **Done** of in-scope PBIs meeting DoD.
3. Compute **Remaining = Scope − Done**.
4. Annotate scope changes or data fixes.
5. Check consistency before plotting.

For remaining-effort systems, snapshots can sum **current remaining estimates** instead of point-based `Scope − Done`; **never mix both models** on one chart.

### Step 6 — Plot and Label Clearly

**Burndown:** X-axis time, Y-axis Remaining; ideal guideline only if useful and meaningful.

**Burnup:** X-axis time, Y-axis cumulative Done and Total Scope; annotate scope-change points.

Title charts with **scope + unit + timeframe**:

> "Sprint 12 — Remaining PBI points — days 0–10".

Avoid vague titles like "Scrum Team Performance."

### Step 7 — Use in Appropriate Conversations

In Daily Scrum, Developers can use charts to:

- Spot unfinished items threatening the Sprint Goal.
- Check WIP levels; help items close to finishing.
- Adapt the Sprint Backlog and coordinate scope with the Product Owner if needed.
- Inspect rising uncertainty from new work or dependencies.

**Daily Scrum is not a burndown status report to management**, and the Scrum Guide does not mandate this chart.

### Step 8 — Review Data and Improve

In Sprint Review and product syncs, inspect both the Increment and feedback. In Sprint Retrospective, teams can examine:

- Why does work frequently finish only at Sprint end?
- Why does scope keep rising?
- Are items sliced small enough?
- Are testing and integration causing queues?
- Is reporting data trustworthy?
- What change should be tested next Sprint?

**Preserve the learning loop**, never tying rewards/penalties to chart shapes.

## 16. Quality, Behavior Shifts, and Chart Limits

### 16.1. No Such Thing as "80% Done" Before DoD

In Scrum, items failing DoD do not belong in a completed Increment. Avoid:

- Crediting half story points once code is written.
- Marking Done while mandatory permission or data tests remain.
- Dropping PBIs just so burndown hits 0 and claiming the goal succeeded.
- Changing point rules mid-period without disclosure.

Teams can track **internal task progress** to support planning without equating it to **delivered value**.

### 16.2. Pretty Charts Do Not Shield Learners From Bugs

For an online learning platform, watch these outcomes and risks alongside charts:

| Category | Example metric/observation | Why needed? |
| --- | --- | --- |
| **Outcome** | Enrolled learners open the first lesson. | Verifies real value, not just Done points. |
| **Quality** | Unauthorized access denied properly; progress data never lost. | Protects learners and trust. |
| **Feedback** | Reports of resume-study failures, time to locate lessons. | Surfaces emerging needs and bugs. |
| **Flow** | Work item age, cycle time, WIP in testing. | Pinpoints bottlenecks burndown hides. |
| **Operations** | Post-release bugs, recovery capability if progress updates fail. | Evaluates quality in live production. |

A Sprint whose burndown hits 0 while shipping broken access permissions **is not Agile success**.

### 16.3. Charts Are Descriptive Tools, Not Causal Proof

If burndown drops more smoothly after capping WIP, the team **may** be finishing work more steadily. Or PBIs got smaller, scope differed, staffing changed, or data updates became timelier.

Evaluating an improvement requires comparing relevant factors and understanding **which change actually caused impact**, rather than pointing at a prettier line and declaring certainty.

## 17. Common Misconceptions and Anti-Patterns

### 17.1. "Burndown Is Mandatory in Scrum"

**False.** Scrum Guide 2020 does not mandate Burndown, Burnup, story points, velocity, or specific tracking tools. They are optional techniques aiding **inspection and adaptation**.

**Action:** pick a chart when it answers a real Scrum Team question.

### 17.2. "The Line Must Drop Evenly Every Day"

**False.** PBIs count Done when quality is satisfied, not per elapsed time. Several flat days can be normal.

**Action:** inspect aging PBIs, blockers, WIP, and DoD instead of pressuring teams to massage numbers.

### 17.3. "Burndown Going Up Means Pace Slowed Down"

**Insufficient evidence.** Scope may have expanded or remaining estimates risen after uncovering risk.

**Action:** check Scope, Done, and change log; use Burnup to separate the two variables.

### 17.4. "A Steep Burndown Drop Means Lots Completed"

**Not always true.** Removing an unfinished PBI from scope drops Remaining while Done stays flat.

**Action:** inspect genuine DoD completions versus dropped scope.

### 17.5. "Story Points Are Work-Days, So Teams Can Be Compared"

**False.** Points are relative scales shaped by team convention and context, with no universal conversion factor.

**Action:** never use points as individual KPIs or cross-team rankings.

### 17.6. "2 Points Left Means Exactly One Hour Left"

**False.** Two points do not equal fixed hours or days. Small PBIs can still snag on integration, permissions, or test queues.

**Action:** inspect item descriptions, risks, and dependencies; never forecast absolute dates from points alone.

### 17.7. "Code Is 90% Complete, So Award 90% of Done Points"

**Wrong when counting PBIs by DoD.** "Lots of effort spent" differs from "meeting Done criteria."

**Action:** keep metrics at the DoD PBI level; use task progress internally if helpful.

### 17.8. "Team With Higher Burnup Is Better"

**Invalid** when points, scope, item sizes, quality, and goals differ.

**Action:** evaluate teams by value creation, quality, and improvement within their context.

### 17.9. "Hitting Zero Means Sprint Goal Achieved"

**Not guaranteed.** Scope may have been cut or finished items may fail to deliver needed target behavior.

**Action:** inspect Increment and Sprint Goal using user evidence.

### 17.10. "Rising Velocity Automatically Means Rising Productivity"

**Not necessarily.** Estimation scales or slicing habits may shift, or teams may cherry-pick easy tasks.

**Action:** examine outcomes, defects, flow, and end-to-end value delivery.

### 17.11. "More Charts Are Always Better"

**Unlikely.** Cluttered dashboards draw focus to aesthetics and waste update time.

**Action:** identify key decisions and keep only signals serving them.

### 17.12. "No Need to Log Scope Changes Since Agile Welcomes Change"

**False.** Adaptation requires **transparency on goals, trade-offs, and impact**. Inside a Sprint, avoid edits endangering the Sprint Goal.

**Action:** log scope changes, decision-makers, and forecast effects.

### 17.13. "Tracking Right on the Ideal Line Means Zero Risk"

**False.** Critical permission or data items may still remain despite tiny remaining points.

**Action:** pair charts with risk lists and PBI criticality.

### 17.14. "Burnup Done Line Must Only Rise or Stay Flat"

Counting Done for a **fixed scope** rarely drops. Yet when **tracked scope changes, non-DoD items reopen, or data errors are corrected**, charts may adjust.

**Action:** publish **measurement rules, scope definitions, and change history**, never secretly tweaking numbers to preserve a shape.

## 18. Practice Exercises

### Exercise A — Computing Burndown From Data

A Sprint has fixed scope **30 points**, with cumulative Done across 6 checkpoints:

```text
Checkpoint:       0   1   2   3   4   5
Cumulative Done:  0   3   9  12  21  26
Scope:           30  30  30  30  30  30
```

Tasks:

1. Compute Remaining at each checkpoint.
2. Plot burndown in a table or tool of choice.
3. Determine how many points still lack DoD at checkpoint 5.
4. Explain why Done 26/30 **does not prove the Sprint Goal is 86.7% achieved**.
5. State two questions the team must ask before forecasting completion the next day.

**Guidance:** Remaining is **30, 27, 21, 18, 9, 4** points. The 26/30 ratio describes Done points over scope, not direct goal outcomes.

### Exercise B — Why Did Burndown Rise Despite Completed Work?

Hypothetical data:

- Day 3: Scope = 24, Done = 10.
- Day 4: Scope = 33, Done = 15.

Answer:

1. What is Remaining on day 3 and day 4?
2. On day 4, how much did Done rise and how much did Scope rise?
3. Why can burndown move upward?
4. How would Burnup show both lines changing?
5. What scope-change details should the accountable person log?

**Guidance:** Remaining day 3 = **14**, day 4 = **18**; Done +**5**, Scope +**9**, Remaining +**4**. Never infer poor productivity solely from an upward segment.

### Exercise C — Separating Completed Work From Scope Cuts

Day 6: Scope = **50**, Done = **28**. Day 7: team finishes **4** more points and removes **6** unfinished points from Sprint.

Compute:

- New Scope.
- New Done.
- Remaining at both points.
- Drop in burndown.
- Share of drop from **Done** vs. **removed scope**.
- What must be communicated if removed PBIs affect the Sprint Goal.

**Guidance:** New Scope **44**, Done **32**, Remaining drops from **22** to **12**, a **10**-point drop; **4** from Done and **6** from removed scope. If the Sprint Goal is affected, this cannot be treated as mere chart tidying.

### Exercise D — Choosing the Right Unit

A team tracks:

- PBI A: 3 story points, coding complete yet lacks integration testing.
- PBI B: 5 story points, met DoD.
- PBI C: task initially estimated 16 hours, 8 hours spent, 14 hours found still needed.
- PBI D: 2 story points, not started.

Explain:

1. Under **Done points**, does A earn 3 points? Why?
2. How many Done points does B contribute?
3. What is C's remaining work in **remaining effort** hours?
4. Can you subtract 8 spent from 16 and claim C has only 8 hours left?
5. Can you sum 3 + 5 + 14 + 2 into one "total scope"?
6. Propose **two separate charts** if the team wants to view PBI points and task remaining hours.

**Guidance:** A is not Done per DoD; B contributes **5 points** Done; C has **14 hours** left per fresh estimate; never mix points and hours.

### Exercise E — Reading a Sprint With a "Pretty" Chart

At Sprint end, burndown hits 0, yet:

- The Product Owner reports valid-permission lesson opening is **still unusable**.
- An authorization PBI was cut from the Sprint on the second-to-last day.
- Several "Done" PBIs actually skipped integration testing.
- QA wait times grew for days straight.

Tasks:

1. Point out **where Done status and DoD need verification**.
2. Explain why hitting 0 does not prove Sprint Goal achievement.
3. How could Burnup with scope have revealed what happened?
4. How should **WIP, work item age, CFD, or integration defects** also be checked?
5. Propose two changes for next Sprint to finish value slices sooner.

### Exercise F — Creating a Release Burnup Report

A release has data:

```text
Week                0    1    2    3    4
Total scope       100  100  115  115  120
Cumulative Done     0   25   45   72   90
```

Tasks:

1. Compute Remaining each week.
2. Identify which weeks scope rose and total increase.
3. Explain why "90 points Done" **does not equal 90% completion of current scope**.
4. Propose how to draw Burnup with **two clearly annotated lines**.
5. Suppose final PBIs have unresolved dependencies; can a finish date be guaranteed solely from the Done line?

**Guidance:** Remaining = **100, 75, 70, 43, 30**; total scope increase **20** points; final Done ratio is **90/120 = 75% of current scope**, still measuring neither outcomes nor guaranteeing a schedule.

### Exercise G — Picking Metrics to Solve a Bottleneck

A Scrum Team's burndown sits flat for four days. The workflow board shows:

- 6 PBIs in development.
- 4 PBIs awaiting testing.
- 1 PBI blocked on environment for 9 days.
- Zero PBIs meeting DoD in four days.

Propose:

1. Three questions Developers should discuss in Daily Scrum.
2. Which WIP/pull policy could be trialed to prioritize finishing work?
3. What work item age and cycle time would add.
4. Which XP technical changes could cut test waiting if causes match.
5. How to evaluate an improvement Sprint without **forcing burndown to drop smoothly**.

### Exercise H — Writing an Honest Progress Update

Using Section 5's dataset, write **5–7 sentences** for stakeholders that:

- States initial and final scope.
- States Done, Remaining, and Done criteria.
- Explains both scope changes.
- Clarifies the Sprint Goal needs verification via the Increment.
- Notes one remaining risk, **never inventing missing data**.
- Proposes the next verification or decision step.

**Sample guidance:**

> "The Sprint began at 40 points and ended at 43 points scope after adding 8 and removing 5 points under documented decisions. 41 points of final scope met DoD, leaving 2 points unfinished. Burndown rose on day 4 because scope grew faster than Done, and dropped sharply on day 7 partly from removing unfinished work. These figures track item progress and do not yet prove the Sprint Goal succeeded. The team will inspect the actual Increment, access-permission conditions, and open PBIs before assessing Sprint outcomes and ordering next work."

### Self-Assessment Checklist

| Question | Sign of proper understanding |
| --- | --- |
| What does Burndown measure? | Remaining work in a scope with clear units. |
| What does Burnup measure? | Cumulative Done and total scope on the same unit axis. |
| How do scope changes affect them? | Burndown can rise/drop without Done; burnup isolates scope. |
| Where does Done come from? | PBIs meeting DoD, never "% coded" as Done. |
| Can you pick units well? | Separates counts, story points, and remaining effort without mixing. |
| Can points evaluate Sprint Goal? | No; needs usable Increment and goal outcomes. |
| Can you read flat lines or sharp drops? | Forms hypotheses and inspects WIP/blockers/scope before concluding. |
| Know when to use CFD/flow metrics? | Uses WIP, age, cycle time to expose states and waiting. |
| Use charts to forecast responsibly? | States assumptions, uncertainty, and limits; avoids hard date promises. |

## 19. Core Takeaways

1. **Burndown charts** show **remaining work** over time; **Burnup charts** show **cumulative Done work** alongside **total scope**.
2. Both charts can derive from **the same dataset** when units stay consistent: `Remaining = Scope − Done`.
3. **Scope increases** can push burndown upward even while work finishes; **scope cuts** can push burndown downward **without completing new work**.
4. In Scrum, count only PBIs **meeting the Definition of Done** as complete; never merge code complete, task complete, and Increment Done.
5. **Story points** are internal relative estimates, not work hours; **remaining effort** updates with fresh knowledge rather than subtracting spent hours from initial estimates.
6. **The ideal line is a reference**, not a pace contract. Flat, stepped, or rising burndowns do not independently diagnose causes, productivity, or quality.
7. **The Scrum Guide does not require burndown, burnup, velocity, or points.** Scrum Teams choose tools that help inspect goal progress and adapt better.
8. Work charts **never replace Sprint Goal, Product Goal, Increment, DoD, or user feedback**; inspect them alongside value and quality data.
9. **CFD, throughput, cycle time, work item age, and WIP** explain bottlenecks and predictability that Burndown/Burnup hide.
10. **Good Agile measurement clarifies reality, fuels learning, and informs plan adaptation**, rather than breeding vanity KPIs or hiding scope shifts.

When looking at a chart line, ask:

> **"Did this number move because items genuinely reached Done, because scope shifted, because estimates updated, or because measurement changed—and how does that affect the value we are trying to deliver to users?"**

## References

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Scrum Team, Sprint Goal, Product Backlog, Sprint Backlog, Increment, and Definition of Done; Scrum does not mandate burndown/points.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — delivering working software, collaboration, welcoming change, and continuous improvement.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — workflow, WIP, throughput, work item age, cycle time, and Service Level Expectation.
- [Scrum.org — Evidence-Based Management](https://www.scrum.org/resources/evidence-based-management-guide) — evidence-driven value measurement and improvement beyond output counting.
- [Agile Alliance — Glossary](https://agilealliance.org/agile101/agile-glossary/) — Agile terminology including common tracking and forecasting techniques; does not replace official Scrum Guide definitions.

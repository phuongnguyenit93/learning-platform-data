# Kanban: Defining Workflow with Clear Start and Finish Points

A software development team has a work board with columns **To do – Doing – Done**. One member moves every newly heard request into Doing, another moves a card only when coding starts, and testers consider Done to mean "checked" even though the fix has not been integrated. At the end of the month, the team wants to know how long a request usually takes to complete, yet no one agrees on **when work actually starts** and **when it counts as finished**. From the exact same data, each person produces a different number.

In **Kanban**, visual cards on a board are useful only when the team shares a **Definition of Workflow (DoW)**: the types of work passing through the system, the start and finish boundaries, the states in between, how work in progress is controlled, transition policies, and completion-time expectations. These agreements enable measuring and improving workflow rather than arguing from intuition.

This lesson belongs to the **AGILE_DEVELOPMENT** module, focusing on adaptive software development through early feedback, incremental delivery, continuous improvement, user stories, backlogs, Scrum, Kanban, XP, and workflow metrics. Its core focus is **defining a workflow with explicit start and finish points**, which makes it possible to use WIP, work item age, cycle time, and throughput consistently for decision-making.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the **Definition of Workflow** and distinguish real workflow from simply drawing a Kanban board.
2. Identify the unit of work (*work item*) and which request types should be tracked within the same system.
3. Set observable, team-usable **started** and **finished** boundaries.
4. Distinguish when a request arrives, is selected/committed, starts execution, meets completion standards, and delivers value.
5. Design intermediate states, transition policies, and rules for handling blocked work and rework.
6. Define, control, and explain **Work in Progress (WIP)** based on the chosen boundaries.
7. Correctly calculate **cycle time, work item age, and throughput**, and interpret a **Service Level Expectation (SLE)**.
8. Draft a DoW for a user story or bug-fixing flow, spot bottlenecks, and adjust agreements using data.

## 2. What Is a Definition of Workflow and Why Is It Needed?

A **Definition of Workflow (DoW)** is the set of agreements describing how **a work item** moves through a Kanban system from start to finish. Depending on the team and service scope, a work item may be a user story, bug, configuration change, support request, or another clearly defined item type.

A useful DoW clarifies at least the following elements:

| Element | Question to Answer | Workshop App Team Example |
| --- | --- | --- |
| **Work items** | Which item types are tracked? What unit is small enough to show progress? | A user story slice or a bug with clear completion criteria |
| **Started / Finished** | Where does an item enter and leave the active flow? | Started when pulled into Doing; Finished when the change meets the Done policy |
| **Workflow states** | What steps is work moving through? | Doing, Code review, Verify |
| **WIP control** | How is started-but-unfinished work limited? | Doing max 3, Review max 2, Verify max 2 |
| **Explicit policies** | What are the rules for selecting, moving, blocking, finishing, and exceptions? | Do not pull more if WIP is full; Verify accepts only reviewed and built changes |
| **SLE** | Based on history, how long does the team expect an item to take from started to finished? | Trial forecast target: 85% of similar items finish in 8 calendar days or less |

The numbers in the example are **hypothetical**. A DoW is not a write-once, immutable document; it is refined and adapted as the team observes the system working.

### 2.1. A Kanban Board and a DoW Are Not the Same

A three-column board can help **visualize** work without adequately **defining** it. If two people disagree on what "Doing" and "Done" mean, time metrics become inconsistent, WIP is hard to control, and bottlenecks cannot be seen accurately.

Conversely, a solid DoW can be represented on a physical board, tracking software, a process diagram, or other collaboration tools. Tools never replace shared agreement on boundaries and policies.

### 2.2. Workflows Are Defined by Service Purpose

For instance, an intake team might treat "Finished" as **triaged and routed to an execution team**. A product engineering team might treat "Finished" as **tested, integrated, and ready for use**; an operations team might require **deployment and verification in production**.

There is no universal finish point for every service. What is mandatory is **stating clearly which service is measured and what value counts as delivered**.

## 3. First Define the Right Work Item

Defining start and finish points makes sense only when the team knows **what one unit of work is**.

### 3.1. Common Units of Work

- **User story:** a verifiable user behavior or slice of value.
- **Bug:** incorrect behavior to be reproduced, fixed, and verified against rules.
- **Technical change:** a platform, testing, or operability improvement with defined scope and completion criteria.
- **Support request:** a customer or internal issue to resolve to a defined outcome.
- **Discovery experiment:** timeboxed research to answer a question or reduce uncertainty, without pretending it is a shipped product feature.

If a team mixes 15-minute requests with three-month programs and calls every one "a ticket," average throughput or cycle time becomes misleading. You can **classify by work item type**, split large items into usable slices, or track separate flows when handling and expectations differ greatly.

### 3.2. An Item Needs Content Boundaries

An example user story:

> As a student registering for a workshop, I want to see whether my request is pending or confirmed, so I do not have to message the organizers after submitting.

This unit of work can include:
- Specific user and benefit.
- Success case and error cases.
- Access-control and status rules.
- Verification criteria and completion standards.
- The person or group responsible for moving it through the workflow.

By contrast, "upgrade the entire registration system" is too large and hard to forecast as a single work item. Before relying on Kanban metrics, choose item sizes suited to the service.

### 3.3. One Problem Can Create Multiple Work Items, Without Double Counting

An initial request might split into **view status**, **confirm seat**, and **notify on status change**. If these parts carry distinct value and completion criteria, they can be tracked as separate items.

However, do not count "registration epic" as one finished item alongside three child stories as three independent items in the same throughput count when the goal is measuring **value-delivery units at the same level**. Define **which work level enters the measurement set**.

## 4. Defining the Start Point: When Does Work Actually Enter Flow?

The **started point** is when a work item is considered started under the DoW. It provides the agreed boundary for calculating **WIP**, **work item age**, and **cycle time**.

Many teams confuse three distinct moments:

1. **Arrival:** a customer submits feedback or an idea emerges.
2. **Selection / commitment:** the team decides to prioritize it and perhaps places it in a ready queue.
3. **Started per DoW:** the work item crosses the defined boundary and begins counting in WIP.

These milestones **may coincide or differ** depending on the system. You cannot look at a "To do" label and claim work has started unless the DoW specifies it.

### 4.1. Example: Defining Started When Pulled into Doing

The workshop team sets the policy:

> **Started = the moment a sufficiently clear PBI is pulled by Developers from Ready into Doing, can genuinely be worked on, and begins counting under the WIP limit.**

Under this convention:
- Items in **Intake** and **Ready** are **not yet started**.
- Items in **Doing**, **Review**, and **Verify** are **started**.
- Items **blocked** after starting **still count as WIP** and continue aging over time.
- Idea intake date is not automatically used as the started date.

This definition works well when the team wants to measure execution time once items are ready to begin. It **does not measure the entire time customers waited** from request submission; for that, record the arrival timestamp and define the corresponding metric.

### 4.2. Another Option: Started at the Commitment Point

An incident-handling team may choose **Started = when the request is accepted into the managed service system**, even if it still waits for assignment. In that case, queues **after the commitment point** are inside WIP because the work item has started.

Both choices can serve valid purposes, yet **their data will differ**. Never compare cycle time from the first option directly against the second and conclude one team is faster.

### 4.3. Questions to Settle When Choosing Started

1. Which **service** is being measured: triage, development, release, or support?
2. Before the boundary, who owns prioritization decisions?
3. Once an item crosses the boundary, does the team genuinely take responsibility for driving it to finished?
4. Which queue states sit **after started**?
5. Do blocking, reassignment, or waiting for confirmation move the item back to "not started"? Usually **you should not erase start history** to make metrics look good.
6. Can the system capture reliable started timestamps?

**A good sign:** every team member can consistently answer "has this item started?" using only published states and policies.

## 5. Defining the Finish Point: When Is an Item Truly Finished?

The **finished point** is when an item exits the flow under an **explicit completion condition**. This boundary sets the end timestamp for cycle time and determines which items count toward throughput.

### 5.1. "Code Complete," "Done," and "Delivered" May Differ

A software change can pass through:

| Milestone | Meaning | Is It Always Finished? |
| --- | --- | --- |
| **Code complete** | Programmer finished writing expected code | No; review, integration, and testing may still be missing |
| **Review complete** | Code has been reviewed per policy | No if testing or other work remains |
| **Meets DoD** | Increment meets the team's shared quality standard | Can be finished if DoW measures up to handoff-ready state |
| **Released / deployed** | Change deployed to a defined environment or user group | Can be finished if DoW measures through release |
| **Verified in use** | Deployment verified working as required within defined scope | Can be finished if the service includes post-release verification |
| **Outcome achieved** | Users actually realize expected benefit | Usually tracked separately over time; do not force every work item to wait for long-term outcomes to count as finished |

For a product team needing to know **when users can use a change**, finished may be "deployed and verified." For a development team creating a DoD-compliant Increment and handing it to a separate release team, finished may be "ready for release." Always **state the scope clearly and avoid calling one milestone by another's name**.

### 5.2. Example of a Verifiable Finished Policy

The workshop team decides to measure **the service of developing and releasing a slice**:

> **Finished = the change meets the Definition of Done, has been deployed to the target user environment, and post-deployment verification under policy is complete.**

The team's DoW must therefore include release and verification states or activities before finished. A story that is only "merged" is **not finished** under this rule.

If another team measures only up to "ready to release," use distinct labels and metrics rather than assuming the two boundaries are equivalent.

### 5.3. What Happens to Cancelled or No-Longer-Needed Items?

A work item may be **cancelled, closed as duplicate, or become irrelevant** before delivering value.

Do not count cancellations as **completed throughput** if the system measures served requests. Distinguish outcomes:
- **Finished successfully:** satisfied completion conditions for that item type.
- **Cancelled / withdrawn:** decided to drop because it lost value, was duplicated, or context changed.
- **Superseded / merged:** replaced by another item and linked.
- **Rejected:** ineligible for intake or outside the service scope.

If the measurement goal is **triage request handling time**, a rejection decision may count as a successful finish of the **triage service**. Therefore specify the exact service and measured item set, rather than treating every "Closed" label as the same completion type.

### 5.4. Rework After Finished

If a product exhibits a new defect after finished, the team can create a linked bug. If an item is returned behind the finished boundary because it never truly met completion policy, record a **reopen** per convention and correct the data appropriately—without erasing history or fabricating throughput.

The team should agree on:
- Was it reopened before or after genuine completion?
- New item or the same item?
- How is history recorded to avoid double counting?
- How is product quality tracked?

## 6. Mapping the Real Workflow from Started to Finished

A DoW needs **the states an item moves through**, with **start and finish points clearly marked**.

### 6.1. Example Software Flow Including Release

~~~mermaid
flowchart LR
    A[Intake] --> B[Ready: clear enough]
    B -->|Started| C[Doing: development]
    C --> D[Review]
    D --> E[Verify: integration, testing]
    E --> F[Release: deploy, verify]
    F -->|Finished| G[Done]
    D -->|Fixes needed| C
    E -->|Defect found| C
~~~

With this flow:

- **Intake and Ready** sit **before started** and are outside WIP for the defined development service.
- **Doing, Review, Verify, Release** sit **after started and before finished**, so all count toward WIP.
- **Done** sits **after finished** and is no longer in WIP.
- Returning to Doing due to a defect does not create a new start; **work item age keeps running**.
- Waiting for review or waiting for release can be distinct **queue states** if data show they are bottlenecks.
- If release lies outside the team's responsibility, adjust the finished point and flow name to match the managed scope.

The diagram does not claim every product must have exactly seven states. **Choose states sufficient to see the flow and make sound decisions**, rather than designing a board with dozens of columns just to mimic every tiny action.

### 6.2. An Illustrative Kanban Board

~~~text
BEFORE STARTED                STARTED / COUNTING IN WIP                     AFTER FINISHED
+---------+---------+     +----------+----------+----------+----------+     +-------+
| Intake  | Ready   | --> | Doing    | Review   | Verify   | Release  | --> | Done  |
|         |         |     | WIP <= 3 | WIP <= 2 | WIP <= 2 | WIP <= 1 |     |       |
+---------+---------+     +----------+----------+----------+----------+     +-------+
                                ^ Start                           Finish ^
~~~

Limits of **3, 2, 2, 1** are trial examples set by the team, not "Kanban rules." If an item is blocked in Review, it **still occupies Review WIP** under this illustrative policy. Blocked visibility should be explicit, such as adding a flag and noting the reason and start date of the wait.

### 6.3. Don't Map Only the Ideal Process

To define a DoW that reflects reality, trace **two or three recently completed items**:
- Whom and what steps did they actually pass through?
- Did they wait on integration, testing, deployment, or external sign-off?
- Which "in progress" steps were actually queues?
- Did recurring rework loops occur?
- Did items bypass the board via chat or jump straight to Done?

Leaving real waits out of the DoW may make metrics look neat while hiding why delivery is slow.

## 7. Transition Policies: Clearer Than Column Names

A DoW needs **explicit policies** so everyone knows when an item qualifies to move to the next state. Policies can be brief, provided they are observable and verifiable.

| Transition | Example Policy | Why Needed |
| --- | --- | --- |
| Intake → Ready | User/problem identified, basic examples exist, priority clear | Avoid pulling vague requests into execution |
| Ready → Doing (**started**) | Doing WIP has space, item is next by policy, implementer ready | Control starts and capture reliable timestamps |
| Doing → Review | Change has code/artifact for review, appropriate tests, and clear notes | Avoid pushing unready work onto reviewers |
| Review → Verify | Review passed, change integrated per policy | Test on a consistent integrated state |
| Verify → Release | Acceptance criteria, DoD, and relevant release checks met | Protect quality before users receive changes |
| Release → Done (**finished**) | Deployment and post-deploy checks succeed within agreed scope | Tie Finished to the defined service |
| Any active state → Blocked | Impediment prevents progress per policy; record reason and owner | Make risks visible instead of hiding them in Doing |
| Review/Verify → Doing | Rework needed; record result and cause, preserve original started date | Avoid treating rework as a new item or resetting cycle time |

This table is a starting suggestion. If a product requires security controls, regulatory rules, or specific performance testing, capture them in the DoD and operating policies; never assume a few example lines suffice for every system.

### 7.1. "Ready" Policies Need Balance

Too loose: every idea—even "make the app better"—enters Ready. Developers start work and then stall waiting for clarification.

Too strict: the team demands lengthy documents and full upfront system design before Ready. Feedback slows down and unvalidated prep work piles up.

A balanced policy may ask for **problem, target user, business examples, and key risks**, while allowing ongoing conversation during execution. "Clear enough" varies by item type: bug fixes may need reproduction steps, while feature stories need user context.

### 7.2. Pull Rules and WIP Conditions

**Pull** means the team takes a new item into a step with available capacity when conditions are right, instead of continuously having work pushed from outside regardless of WIP.

For example, when Review hits its limit of two items, a finished item in Doing **should not be shoved into Review merely to fill space**; instead, collaborate to free review capacity or adjust plans per policy. If Doing already holds three items, do not start a fourth simply because one person is free while older items remain blocked.

Policies must state **who can pull, which states have limits, and how urgent items are handled**. The goal is **finishing useful work before starting more**, not keeping every person "busy" at all times.

## 8. WIP: A Direct Consequence of Started/Finished Boundaries

**Work in Progress (WIP)** is **the number of work items that have started but not finished** under the DoW at a given moment.

Conceptual formula:

~~~text
WIP(t) = count of items with started_at <= t and not yet finished at t
~~~

This illustrative formula assumes all items remain tracked within the service; cancelled or removed items require separate policies to avoid miscounting.

### 8.1. A WIP Counting Example

Board at inspection time:

| Item | State | Started? | Finished? | Counts as WIP? |
| --- | --- | --- | --- | --- |
| WK-01 | Intake | No | No | No |
| WK-02 | Ready | No | No | No |
| WK-03 | Doing | Yes | No | **Yes** |
| WK-04 | Review | Yes | No | **Yes** |
| WK-05 | Verify, blocked | Yes | No | **Yes** |
| WK-06 | Release | Yes | No | **Yes** |
| WK-07 | Done | Yes | Yes | No |
| **Total WIP** | | | | **4** |

**Blocked items are still WIP** because customers have not received the outcome and time is still elapsing. Moving blocked items back to Ready before started just to shrink WIP hides real wait time. Cancellations or long-term holds must follow explicit policies instead of vanishing silently.

### 8.2. WIP Limits Are a Learning Mechanism, Not a Moral Rule

An appropriate WIP limit helps:
- Reduce items opened simultaneously without finishing.
- Encourage helping with review, testing, or unblocking.
- Surface bottlenecks instead of accumulating hidden queues.
- Cut context switching and create opportunities for frequent value delivery.

Setting limits too low without considering capacity, work types, or dependencies can create unhelpful constraints. A DoW must be tested, observed, and tuned with data.

### 8.3. Total WIP and Per-State Limits

If a team sets limits of Doing 3, Review 2, Verify 2, and Release 1, **configured state-capacity sum is 8**, though actual WIP need not always sit at 8. A **workflow-wide WIP limit** can also be added when useful, provided policy clarifies how limits interact.

For instance, to curb starting too much work, the team might trial a total WIP cap of 5 while keeping column limits. Then total 5 becomes the system-wide threshold to watch; four column limits should never be treated as four quotas to fill.

## 9. Flow Metrics Derived from Defined Boundaries

Under Kanban measurement, four flow metrics are commonly tracked: **WIP, throughput, work item age, and cycle time**. These metrics are meaningful only when **started and finished are applied consistently**.

### 9.1. Cycle Time

**Cycle time** is **elapsed time** from started to finished for a **completed** item.

~~~text
Cycle time = finished_at - started_at
~~~

If an item started at 09:00 on Day 3 and finished at 09:00 on Day 7 of the same month, cycle time is **4 calendar days**. If the item waited 2 days for review in between, **those 2 waiting days remain inside cycle time**, because the customer had not yet received the result at the defined finished point.

Specify whether units are **calendar days**, **hours**, or **business days**. Do not mix 4 calendar days with 4 business days; the same item yields different counts under the two conventions.

### 9.2. Work Item Age

**Work item age** is elapsed time from started to **the current observation time** for an **unfinished** item:

~~~text
Work item age(t) = t - started_at, if item is not yet finished
~~~

Age answers: "How long has this active item been in the system?" It differs from cycle time because the item is unfinished, so **its final cycle time is not yet known**.

An item with an age of 9 days when most similar items finish within 5 days needs inspection. That alone does not prove anyone did wrong; it may reflect an external dependency, oversized scope, quality issues, or a different work type.

### 9.3. Throughput

**Throughput** is **the count of work items reaching finished** within a defined time interval.

~~~text
Weekly throughput = count of items finished during that week
~~~

Count the exact defined item set. If a week has three completed stories and two requests closed as duplicates, throughput of the **software delivery service** is normally **3**, not 5. If measuring a **request triage service** where closed-duplicate is a valid outcome of that service, define a separate counter.

### 9.4. Customer Lead Time Can Differ from Chosen Cycle Time

A team may track time from **arrival** to **finished** to understand customer wait time. In many contexts this is called *customer lead time* or *lead time*, provided both endpoints are stated clearly.

If started sits after the Ready queue, then:

~~~text
Time from arrival to finished
  = time before started + cycle time from started to finished
~~~

This holds only when milestones use identical time units and no special rule alters the calculation.

**Important:** Kanban does not impose one universal definition of "lead time" across all organizations. When sharing metrics, specify **from which event to which event** rather than presenting a bare number.

### 9.5. Sample Data Table with Consistent Boundaries

Assume the team uses **day numbers 1, 2, 3...** in calendar time, all timestamps at the same hour of day:

| Item | Arrival | Started | Finished / Observed | Calculation Result |
| --- | --- | --- | --- | --- |
| WK-101 | Day 1 | Day 3 | Finished Day 7 | Cycle time = 4 days; from arrival = 6 days |
| WK-102 | Day 2 | Day 4 | Finished Day 9 | Cycle time = 5 days; from arrival = 7 days |
| WK-103 | Day 4 | Day 5 | **Not finished**, observed Day 12 | Work item age = 7 days; no final cycle time yet |

At **Day 12**, assuming only these three items exist and nothing else is open, **WIP = 1** (WK-103); **throughput across the observation window up to Day 12 = 2** (WK-101 and WK-102). When reporting throughput, state the start of the reporting window so others can reproduce it.

These numbers are **illustrative**. Changing WK-101's started point from Day 3 to Day 1 shifts cycle time from 4 to 6 days even though the user receives the result neither sooner nor later; that is a **measurement boundary change**, not a change in actual performance.

## 10. Service Level Expectation (SLE): Expectations Based on History

An **SLE** is an expectation of **time from started to finished** for a work item under the DoW, typically stated as **a duration and a percentage**.

Example:

> **"Based on available historical data, roughly 85% of stories of this type finish in 8 calendar days or less from started."**

An SLE can be used to:
- Help stakeholders understand completion likelihood **probabilistically**, rather than as a single guaranteed date.
- Identify items whose **work item age** is approaching or exceeding typical levels.
- Support discussions on which work types or bottlenecks need priority attention.
- Check whether WIP policies and workflow steps support more reliable forecasting.

### 10.1. Creating an SLE from Past Data

Suppose a team has **40 finished stories of the same type** with reliable started/finished timestamps, and **34 stories** finished in **8 calendar days or less**.

~~~text
Observed rate = 34 / 40 = 0.85 = 85%
Reference SLE = 85% of stories finish in <= 8 calendar days
~~~

This is an **empirical estimate** from 40 items, not a guarantee that 17 of the next 20 items will finish before the threshold. If work types, data quality, started policy, or capacity change, the expectation must be revisited.

### 10.2. Distinguishing SLE, SLA, and Deadlines

| Term | Role | Misconception to Avoid |
| --- | --- | --- |
| **SLE (Service Level Expectation)** | Forecast expectation of completion time based on workflow data | Not automatically a contractual promise or per-item deadline |
| **SLA (Service Level Agreement)** | Agreed service level between parties, potentially with specific obligations | Do not treat a statistical percentile directly as a legal commitment |
| **Deadline** | A specific time by which an item must be addressed due to goals or constraints | Not every item of the same type has a deadline equal to the SLE |

For example, a security defect requiring same-day resolution under incident procedures needs its own policy even if standard bug SLE is one week. Never cite a routine SLE as an excuse to delay active risk.

### 10.3. Using SLE to Inspect Aging Items

If the SLE is "85% within 8 days" and a story reaches age 10 days, the team should ask:
- In which state is it blocked and since when?
- Is its scope larger than a typical story?
- Does it need help with review, testing, or business clarification?
- Should we revisit ordering or handling with the priority owner?
- What should stakeholders be told about remaining uncertainty?

Do not automatically treat "age 10 > SLE 8" as an individual breaking a commitment. **SLE exists to surface and discuss risk**, not replace quality responsibility.

## 11. Spotting Bottlenecks Through the Board and Flow

Once the DoW defines states, boundaries, and policies, the team can observe **the real workflow** to improve it.

### 11.1. Queues Often Make Up Most of Cycle Time

Suppose a story takes:
- Doing: 1 day.
- Waiting for and doing Review: 3 days.
- Verify: 1 day.
- Waiting for deployment and verification: 3 days.

Total cycle time under the DoW from Doing to finished is **8 calendar days** (assuming sequential, non-overlapping stages). Optimizing 1 day of coding may bring far less gain than addressing the Review or Release queues. **Don't just ask developers how to code faster**; ask where items are waiting.

### 11.2. Distinguish Doing and Waiting When Helpful

A "Review" state might hold:
- An item waiting for someone to pick up the review.
- An item actively being reviewed.
- An item reviewed and waiting for fixes.

If waiting is a recurring issue, the team can split **Waiting for review** and **Review in progress**, or use tags/signals to measure waiting. You do not have to add two columns immediately; add detail only when data help manage flow.

### 11.3. Analyzing Blocked Work

A blocked card should record:
1. Reason and type of impediment.
2. When blocking began.
3. Person or group needed to collaborate.
4. Next action and check-in timestamp.
5. Impact on delivery time and other items.

If blocked is only a red label with no one accountable for unblocking, the board still lacks an operating policy. Being blocked **does not automatically stop the cycle time clock** unless the team defines a separate sub-metric and states its rule explicitly.

### 11.4. Workflow Charts

When data are reliable enough, teams can use:
- **Cumulative Flow Diagram (CFD):** areas/bands between state lines help visualize accumulated work and congestion.
- **Cycle time scatterplot:** each completed item is plotted by completion date and cycle time to inspect spread, trends, and outliers.
- **Ageing WIP chart:** monitors open items whose age is high relative to typical ranges.
- **Throughput chart:** counts finished items per week or suitable interval.

Charts are meaningful only when states reflect reality and measurement rules stay stable. Batch-moving cards to Done every Friday when work finished days earlier distorts chart timing.

## 12. Operating a DoW with Priorities, Risks, and Unplanned Work

A Kanban board must handle urgent requests, unexpected work, mixed item types, and shifting priorities.

### 12.1. Defining Service Rules for Bugs and User Stories

If bugs and user stories differ in flow, timing, and risk, the team can:

- Use the same board with explicit **work item types** and analyze data per type.
- Maintain separate **prioritization policies** for severe bugs or production incidents.
- Agree on Ready/Finished criteria per type without blurring measurement boundaries.
- Split flows when requests genuinely travel through different services.

A severe production bug should not wait indefinitely behind dozens of stories simply because Ready is crowded. Use an appropriate response policy and make WIP or ordering impacts transparent.

### 12.2. Expedite: A Clear Exception, Not a Lane for Every Request

A team may allow an **expedite** class of service for genuinely urgent items. A trial policy:

1. State impact thresholds and who is authorized to declare expedite.
2. Cap concurrent expedite items—for instance, **at most one** for regular work, aside from dedicated incident response processes.
3. Show clearly which step's capacity it consumes and which work gets deferred.
4. Continue protecting quality and mandatory checks.
5. Afterward, review root cause, resolution time, and impact on other items.

A cap of "one expedite" is an **illustrative team rule**, not a universal law. If every request from management gets labeled expedite, standard flow starves and the SLE loses reliability.

### 12.3. Don't Make Unplanned Work Invisible

Fixing CI environments, assisting with incidents, or helping others unblock work can take substantial time. Teams should have a policy to **record emergent work when it significantly affects WIP, delivery capacity, or priorities**.

There is no need to create a ticket for every two-minute question; however, if emergent work delays a story by three days, explain why the data shifted. Never silently alter started or finished timestamps to erase interruptions.

### 12.4. Systems Can Include a Product Feedback Loop

In Agile, incremental delivery helps only if the team checks whether **users receive benefit**. DoW's finished point might be "software delivered per policy," while user results (*outcomes*) are usually observed separately. For instance, after shipping status visibility, the team still checks whether students actually ask organizers fewer questions.

Do not hold every work item open indefinitely until a lagging business metric shifts; **define an appropriate finished point** while maintaining a product-learning loop alongside flow metrics.

## 13. Kanban and Scrum: Flow Boundaries Do Not Depend on Method Name

Kanban requires neither fixed Sprints nor one prescribed set of columns. A team can apply Kanban practices to a continuous workflow or use them to support Scrum.

### 13.1. If the Team Uses Scrum

A Scrum Team has:
- A **Product Backlog** containing ordered Product Backlog items.
- A **Sprint Backlog** consisting of the Sprint Goal, selected PBIs, and an actionable plan.
- An **Increment** meeting the Definition of Done.

To apply a Kanban DoW, the team must specify:
- Does **Started** happen when Developers begin working on a PBI, or as soon as it enters the Sprint Backlog?
- Does **Finished** match "meets DoD," or include subsequent release steps?
- How are active states and WIP controlled?
- How is the Sprint Goal affected when work is blocked?

**Selecting into a Sprint** does not automatically equal started under a DoW unless intentionally defined that way. If using execution start, selected PBIs not yet touched are not in started WIP—though they remain part of the Sprint plan and require appropriate tracking.

### 13.2. If the Team Does Not Use Scrum

Teams can still use Kanban for continuous flow: taking requests, prioritizing, pulling under WIP limits, monitoring completions, and improving policies. Do not invent "fake Sprints" just to count throughput.

Teams can hold **replenishment**, **delivery planning**, **service delivery reviews**, or suitable inspection cadences, without changing the agreed meaning of started/finished. Cadences should serve coordination and learning, not add ceremony.

### 13.3. XP Supports Quality Completion Flow

**Pair programming**, **test-driven development**, **continuous integration**, and **refactoring** can reduce defects, rework, and integration wait times. An item moving faster from Doing to Finished is worthwhile only when quality standards and value remain intact.

Skipping review or testing to cut cycle time alters the **finished definition** or trades away quality rather than truly improving flow.

## 14. End-to-End Case Study: The Workshop Team Redefines Its DoW

### 14.1. Context

A team of four Developers, a Product Owner, and a Scrum facilitator builds a workshop registration system. The backlog includes user stories, bugs, and risk-reduction work. Currently the board has only **To do – Doing – Done**.

Team members interpret it differently:
- Minh treats Doing as starting the moment the Product Owner asks for a feature.
- Thao treats Doing as starting only when the first line of code is written.
- Huy moves cards to Done upon merge.
- Lan considers Done only after testing on the student-facing environment.

When a student asks "how long does it take from requesting a feature to having it live?", the team cannot give a consistent answer.

### 14.2. Identifying the Service and Consumers of Metrics

The team selects the service to improve as **developing and releasing student-facing feature slices**. Consumers of the flow are students needing working functionality, the Product Owner needing reliable forecasts, and Developers needing to see where work stalls.

The team agrees **not to mix short customer-support requests** into the same cycle time analysis as feature slices. Support work is still logged when it consumes substantial capacity.

### 14.3. Defining Started and Finished

The team agrees:

> **Started:** when Developers pull a user story with basic business scenarios from Ready into Doing and record the timestamp; the item begins occupying WIP.
>
> **Finished:** when the story meets the DoD, is deployed to the target user environment, and passes core post-deployment verification per policy.

Under this definition, sitting in Ready for seven days **does not count toward started cycle time**, though it can be measured separately to understand wait time from request arrival.

### 14.4. Full Trial DoW for the Team

| Element | Two-Week Trial Policy |
| --- | --- |
| Work item | A user story with verifiable behavior; bugs tagged separately |
| Before started | Intake → Ready; priorities and business questions clarified |
| Started | Pull item into Doing per pull policy |
| Execution states | Doing → Review → Verify → Release |
| Finished | Post-deployment checks pass; item moves to Done |
| WIP | Doing max 3, Review max 2, Verify max 2, Release max 1 |
| Blocked | Continues counting in WIP; record reason, start time, and helper |
| Rework | Return to appropriate step without resetting started |
| Cancelled | Record decision and link; exclude from completed throughput |
| Preliminary SLE | Trial estimates from pilot measurements; do not publish percentiles until reliable history exists |
| Review | Inspect work item age daily; hold policy improvement review after 2 weeks |

This is an example setup **for learning from data**, not a fixed rule for every Kanban team.

### 14.5. One Item Moving Through the Workflow

User story WK-142:

> As a student who submitted a registration request, I want to view the accurate status of my own registration so I know whether it is pending or confirmed.

Hypothetical flow:

1. **Intake:** Product Owner logs feedback that many students ask about status.
2. **Ready:** team clarifies access permissions, statuses, and edge cases.
3. **Started in Doing:** Developers start a small slice and record the timestamp.
4. **Review:** access-control check is found flawed; item returns to Doing.
5. **Verify:** authorized and unauthorized access cases are tested.
6. **Release:** deployed and verified showing accurate status for target users.
7. **Finished in Done:** item meets all exit conditions; elapsed time from initial Doing to Done counts as cycle time.

**Time spent returning to Doing due to a defect must remain in cycle time.** Ignoring it hides rework cost and risks overlooking a major quality issue.

### 14.6. Observations After Two Weeks

The team notices many items stalling in Review because only one person knows the permission system. They can try:
- Sharing permission-check knowledge and pairing on reviews.
- Adding automated tests for unauthorized-access cases.
- Limiting new starts when Review is full.
- Checking changes in cycle time, WIP, and defects in subsequent periods.

Do not immediately conclude "the team is slow because of review" without inspecting item types and dependencies. New policies must be **verified by results**, not merely by card movement counts.

## 15. Anti-Patterns and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating "added to backlog" as started without declaring it | Cycle time mixes pre-work wait with active execution | Choose started boundary by service and document it clearly |
| Each member uses a different started standard | Non-reproducible data | Use explicit transition policies with observable conditions |
| Treating "code complete" as finished when measuring through release | Reports delivery earlier than reality | Include test, release, and verification in flow or explicitly narrow scope |
| Removing blocked items from WIP | Hides waiting time and occupied capacity | Keep started, display blocked status and unblocking action |
| Resetting started date when returning to Doing | Artificially short cycle time | Keep first started timestamp and record rework loops |
| Counting cancelled/duplicate items as delivered value | Throughput rises while users gain nothing | Separate outcome categories per service |
| Using the same SLE for urgent bugs and standard stories | Forecasts fail to reflect service classes | Classify work types and set appropriate expectations |
| Having WIP limits but breaking them on every new request | High starts, slow completions, poor predictability | Publish pull and expedite policies |
| Too few columns, hiding waits | Bottlenecks stay invisible | Add signals or waiting states when needed |
| Too many columns, micromanaging every step | High update overhead, little decision value | Simplify around meaningful transition points |
| Changing boundaries while comparing old charts identically | Looks like improvement when only measurement changed | Record DoW change date and re-interpret before/after data |
| Trading testing for lower cycle time | Quality drops, causing rework and lost trust | Maintain finished standards; track defects and outcomes |
| Looking only at cycle time of finished items | Misses stuck items, introduces survivorship bias | Inspect work item age of current WIP as well |
| Forcing all work into one item type | Averages and SLE lose meaning | Classify item types or split by service |
| Automating boards without confirming real status | Unreliable data | Audit update habits and timestamp accuracy |
| Treating metric improvement as the final goal | Faster flow but valueless features | Connect to user needs, quality, and product feedback |

## 16. Practice Exercises: Defining a Kanban Flow Yourself

### 16.1. Exercise A – Choosing Boundaries (15 minutes)

A team receives bug-fix requests from support. Actual process:

1. Customer submits bug to support system.
2. Agent confirms basic information.
3. Product Owner orders it in the backlog.
4. Developers pull the item and start investigating.
5. Sometimes they wait for someone else to confirm root cause.
6. Code is reviewed, integrated, and tested.
7. Change is deployed and checked with appropriate users.
8. Team closes the item.

Propose **two different DoWs**:
- **Flow A:** development and deployment service, started at step 4, finished at step 7/8 per policy.
- **Flow B:** intake and triage service, started when request enters step 1, finished upon a clear triage/routing decision at step 3 or an agreed milestone.

Explain why cycle times of the two flows **should not be compared directly** and what each flow's consumers want to know.

### 16.2. Exercise B – Counting WIP and Finding Bottlenecks (15 minutes)

A team has these states, started upon pulling into Doing and finished upon deployment verification:

| State | Work Items |
| --- | --- |
| Intake | A, B |
| Ready | C, D |
| Doing | E, F |
| Review | G, H (H is blocked) |
| Verify | I |
| Release | J |
| Done | K, L |

Tasks:
1. Identify which items are started but not yet finished.
2. Calculate **WIP at observation time**.
3. If Review has a WIP limit of 2, how should the team respond when wanting to move E to Review?
4. Should H be excluded from WIP because it is blocked?
5. If the team has review capability, what action helps **finish started work** rather than pulling more items?

**Hint:** WIP consists of **E, F, G, H, I, J = 6 items**. Review holds G and H, already at its limit of 2. Prioritize unblocking or finishing an item in Review per policy; **H still counts in WIP**.

### 16.3. Exercise C – Calculating Elapsed Time from Standard Milestones (15 minutes)

Assume day numbers are **calendar days** at the same time of day:

| Item | Arrival | Started | Finished / Current |
| --- | ---: | ---: | --- |
| P | 1 | 3 | 8 |
| Q | 2 | 5 | 11 |
| R | 4 | 7 | Not finished, currently Day 13 |

Tasks:
1. Calculate **cycle time** for P and Q.
2. Calculate time from **arrival to finished** for P and Q.
3. Calculate **work item age** of R on Day 13.
4. May R be included in the cycle time distribution of finished items?
5. If the team starts counting started at arrival next month, what must be done when comparing history?

**Hint:** P cycle time **8 − 3 = 5 days**, from arrival **8 − 1 = 7 days**. Q cycle time **11 − 5 = 6 days**, from arrival **11 − 2 = 9 days**. R work item age **13 − 7 = 6 days**. R has no final cycle time yet and must be tracked as open WIP. Shifting started is a **measurement definition change**; document it and avoid comparing directly as a fully consistent series.

### 16.4. Exercise D – Interpreting SLE (15 minutes)

A team has 30 finished items of the same type, of which 24 finished in **6 calendar days or less** from started.

1. Calculate the observed rate.
2. Write an SLE statement specifying units and percentage.
3. An item currently has age 8 days, waiting for review. What should the team do?
4. Does an SLE of 80% in 6 days mean every item running past day 7 "breaches a contract"?
5. What extra data are needed before applying that SLE to urgent bugs?

**Hint:** 24/30 = **80%**. Statement: "Across 30 historical items of the same type, 80% finished from started to finished in 6 calendar days or less." This is a **data-conditioned expectation**, not a legal SLA or promise for every item.

### 16.5. Exercise E – Drafting Your Team's DoW (20 minutes)

Work in small groups. Write a DoW containing:
- Service being measured and consumers of the outcome.
- Work item types and sizing rules.
- Specific **started** point with recordable timestamp.
- Specific **finished** point with quality conditions.
- At least three meaningful states in the flow.
- Transition, pull, and WIP policies.
- Handling rules for blocked work, rework, cancellations, and expedite.
- A proposed SLE if historical data are reliable, or a data-collection plan if insufficient.
- Two flow metrics and one user-value signal.
- Review milestone for the trial DoW.

Ask another group to **read the DoW and classify five hypothetical cards**. If two people disagree on started/finished, clarify the policy.

### 16.6. Self-Assessment Rubric

| Criterion | Needs Work | Competent | Strong |
| --- | --- | --- | --- |
| **Work boundaries** | Unclear work items or mixed types | Clear item types with observable started/finished | Boundaries chosen per service; separate milestones split when needed |
| **Flow policies** | Column names only | Has transition conditions, WIP, and blocked rules | Covers rework, cancellation, expedite, and decision authority |
| **Measurement** | Uses metrics without clear milestones | Correctly computes WIP, age, cycle time, throughput | Uses SLE with conditions and explains variance |
| **Improvement** | Optimizes individual speed | Watches queues, WIP, and prioritizes finishing | Trials changes verifiable via flow, quality, and outcomes |
| **Agile alignment** | Optimizes board only | Connects to delivering valuable slices | Uses product and technical feedback to adapt DoW with evidence |

## 17. Ready-to-Use Templates

### 17.1. One-Page Definition of Workflow

~~~text
Service name / scope:
Outcome consumer:
Work item types:
Criteria for work item to be small and clear enough:
States before started:
STARTED = which event, recorded by whom, when:
States from started to finished:
FINISHED = which event, which quality standard:
States after finished (if any):
WIP limits per column / across flow:
Pull and prioritization policy:
State transition criteria:
How blocked items are flagged and unblocked:
How rework / reopen / cancelled items are recorded:
Expedite or incident-handling policy:
Data to capture: arrival, started, finished, state, blockers:
SLE: percentage, time threshold, unit, item type, data source:
When to review and who participates:
~~~

### 17.2. Slow Item Inspection Sheet

~~~text
Item ID and type:
User / business receiving value:
Arrival:
Started:
Current state:
Current work item age:
Applicable SLE (if any):
Current waiting step and wait start time:
Dependencies / blockers:
Conditions to advance to the next step:
Who can collaborate:
Today's decision:
Review date:
How stakeholders should be updated:
~~~

### 17.3. Metric Quality Checklist Sheet

~~~text
Analysis time period:
Service and work item type:
Definition of Workflow version:
What milestone is Started:
What milestone is Finished:
Time counted in calendar or business days:
How unfinished items are handled:
Are cancelled/duplicate items separated:
Were any items reopened or reclassified:
Did any states or conventions change during the period:
Checked for missing or erroneous timestamps:
What can and cannot be concluded from these metrics:
~~~

## 18. Pre-Use Checklist for Kanban Boards and Metrics

**Service Definition and Boundaries:**

- [ ] The team knows which service is being improved and who receives the outcome.
- [ ] Work items have appropriate types and sizes for tracking.
- [ ] The **started** point is a concrete event understood identically by everyone.
- [ ] The **finished** point has explicit completion and quality conditions.
- [ ] Arrival, commitment, started, meeting DoD, and released are not conflated when they differ.
- [ ] States before started and after finished are separated from WIP.
- [ ] The flow reflects real queues and rework, not just an idealized process.

**Operating the Workflow:**

- [ ] Transition policies are observable and verifiable.
- [ ] Pull coordination and WIP controls exist at necessary steps.
- [ ] Blocked items remain visible and are handled under policy.
- [ ] Rework does not erase started dates or create fake completed throughput.
- [ ] Cancelled, duplicate, rescoped, and reopened items have clear outcomes/tags.
- [ ] Urgent and unplanned work have intake rules instead of silently breaking WIP.
- [ ] Very different work types can be measured separately when needed.

**Measurement and Improvement:**

- [ ] WIP is counted from started until before finished.
- [ ] Cycle time is calculated only after finished; work item age applies to open items.
- [ ] Throughput counts finished items over a consistent window and item set.
- [ ] Calendar days / hours / business days are stated explicitly in time calculations.
- [ ] SLE includes percentage, threshold, item type, and data source; never presented as a guaranteed promise.
- [ ] When started/finished or policies change, changes are logged and history is re-interpreted properly.
- [ ] The team inspects aging items and bottlenecks rather than reporting only finished items.
- [ ] WIP/policy improvements are verified via delivery time, quality, and user value.
- [ ] The Kanban board drives collaboration and decisions rather than individual scoring.

**Conclusion:** A trustworthy Kanban flow starts with the question **"Which work is being tracked, where does it start counting, and where does it truly finish?"** When these boundaries are defined alongside states, WIP, policies, and completion-time expectations, a team can see waiting, measure progress consistently, resolve congestion, and improve continuously. Kanban's value lies not in column counts or cards dragged to Done, but in **moving useful work transparently through the system, forecasting more reliably, and getting early feedback while protecting quality**.

# Visualizing States, Queues, and Blocked Work

In Agile software development, it is easy to confuse **everyone being busy** with **value being delivered steadily**. A team can write plenty of code, open dozens of requests, and report that each person is 80% done, yet users still wait a long time for a small improvement. Often the cause is not typing speed: work is **queuing for testing, waiting on business-rule decisions, waiting for a deployment environment, or blocked by a dependency nobody sees**.

**Kanban** addresses this by **visualizing the workflow and the flow of work items**. Instead of merely listing tasks to do, a useful Kanban board answers:

- Which **state** of the real process is each item in?
- Which work is actively being **processed**, and which is only **waiting in a queue**?
- Which work is **blocked**, since when, by what, and who can help clear it?
- How much unfinished work (**WIP**) exists relative to the team's completion capacity?
- Which bottleneck makes users wait longer than active work time?
- Which item should the team **finish before starting new work**?

This topic belongs to the **Kanban** chapter of the **AGILE_DEVELOPMENT** module: adaptive development through early feedback, incremental delivery, collaboration around user stories/backlogs, Scrum, Kanban, and XP practices, and continuous improvement via workflow metrics.

**Learning Objective:** After this lesson, you can design a board that honestly reflects your workflow, distinguish active states from queues and blocked conditions, define column transition policies, apply WIP limits, read congestion signals, and adjust a Kanban board using evidence.

## 1. Kanban Is Flow Management, Not Just a Three-Column Board

A "To do – Doing – Done" board may be a starting point, yet it falls short when real work passes through multiple waiting stages. For instance, a feature might be coded yet wait four days for review, two days for testing, and three more days for deployment. Lumping all waiting into **Doing** only tells the team "it has been in progress a long time" without showing **what is happening or whom it is waiting on**.

Kanban works when the team actively:

1. **Defines and visualizes the workflow:** Where does work enter, which steps does it traverse, and where does it finish?
2. **Controls WIP:** Do not open more items simultaneously than the team can finish.
3. **Manages the flow:** Watch waiting time, aging work, bottlenecks, and completion paths.
4. **Makes policies explicit:** Everyone understands entry rules, state transitions, and exception handling.
5. **Establishes feedback loops:** Inspect work and data regularly to make decisions.
6. **Improves empirically:** Try small changes, measure impact, and adapt.

These principles do not require one specific tool or fixed diagram. **The board is a model of the real process**, not decoration or merely an executive status report.

### How Does Workflow Differ from a Task List?

| Plain Work List | Flow-Oriented Kanban Board |
| --- | --- |
| "40 tickets to do." | "12 unselected proposals, 3 ready items, 2 in development, and 5 waiting for review." |
| "Story X is assigned to A." | "Story X has been waiting for integration testing since Tuesday; no test capacity yet." |
| "Closed 10 tickets." | "Delivered 10 items; review wait time is rising while post-delivery defects trend downward." |
| "Everyone started new work." | "Pull new work only when the workflow has WIP capacity and waiting items don't need help first." |

**Proper visualization** highlights what needs a decision, not just pretty status labels.

## 2. Start from the Workflow Boundaries

Before creating columns, the team must agree **where a work item starts and finishes**. For example:

> For an e-learning platform team, the managed flow starts when a Product Backlog Item **is selected for execution** and finishes when the change **is delivered under agreed quality and release policies**.

This is **an illustrative convention**. Another team might count from request intake or until user adoption, provided the milestones stay consistent so data are not misread.

### Distinguish Three Work Zones

| Zone | Example | Key Understanding |
| --- | --- | --- |
| **Ideas / uncommitted intake** | User feedback, support tickets, improvement ideas | Not everything here will be built |
| **Prioritized work source** | Product Backlog or triaged, ordered queue | Shows candidate work; priority can change |
| **Execution workflow** | Ready → Development → Review → Testing → Delivered | Shows work genuinely accepted into the system and its flow |

Mixing unreviewed ideas with active work distorts WIP and item-age metrics. The **commitment point** must be clear: it marks when the team accepts an item into the workflow, without automatically guaranteeing a hard delivery date.

### Define the Unit of Work

A team may display **user stories, bugs, operational requests, or technical Product Backlog Items**. What matters is agreeing that:

- Items are independent and small enough to show meaningful progress.
- No multi-month "build the whole product" card hides unfinished slices.
- If a story contains subtasks, distinguish **value-delivering work items** from **internal tasks**; do not count both a story and its subtasks as independent items in the same throughput metric.
- Appropriate completion criteria exist; in Scrum, the Increment must meet the **Definition of Done**.

## 3. Designing Columns: Active Steps and Queues Must Be Meaningful

A reference workflow model:

~~~text
INTAKE (not yet counted in WIP)
    Ideas / feedback -> Prioritized Product Backlog
                                |
                                v
WORKFLOW (accepted for execution)
    Ready -> In Development -> Waiting for Review -> In Review
                                                        |
                                                        v
                   In Testing <- Waiting for Testing <--+
                        |
                        v
               Waiting for Release -> Delivered
~~~

This diagram is an example, **not mandatory columns for every team**. A team doing continuous integration and delivery may not need a "Waiting for Release" queue. An operations service team might have "Triage – Investigate – Waiting on Customer – Fix – Verify – Complete."

### Active Columns Differ from Queue Columns

| State Type | Meaning | Examples |
| --- | --- | --- |
| **Active / Doing** | Work is actively being performed on the item | In Development, In Review, In Testing |
| **Queue / Waiting** | Item is ready for the next step but nobody is working on it yet | Waiting for Review, Waiting for Testing, Waiting for Deployment |
| **Done / Finished** | Item meets the defined workflow exit criteria | Released per team policy, or reached agreed finish milestone |
| **Blocked** | **An impediment halting progress**, which can occur inside another state | In Development but blocked due to missing access |

**Blocked should normally be a signal placed on the card**, not automatically a separate workflow state. A card in "Waiting for Testing" might be blocked because the test environment is down; moving it to a "Blocked" column and erasing "Waiting for Testing" loses track of where the bottleneck sits.

An organization may choose a blocked column if it represents **an actual impediment-resolution activity with its own policy**, while still retaining the prior step's information to measure flow and WIP accurately.

### Too Many Granular Columns Can Hurt Too

A 20-column board for every micro-action is hard to read. If "Code review round 1," "Waiting review reply," "Fixing review comments," and "Re-review" merely reflect iterations within **the same review service**, represent them via sub-states, flags, or checklists rather than adding many columns.

Conversely, if the team repeatedly waits days at a step, **separating a waiting column from an active column** helps expose bottlenecks. Column count must serve **observation and decision-making**, not make the process look elaborate.

## 4. Using a Card to Expose Real Status

A good Kanban card is brief enough to scan quickly while carrying key workflow details:

~~~text
PBI-214  |  Learner resumes at saved progress
Value: Avoid redoing already-completed lessons
State: Waiting for integration testing
Work type: Bug fix / UX improvement
Started: 09/11  |  Entered test queue: 12/11
Work item age: 5 business days (team convention)
BLOCKED: Yes, since 13/11
Reason: Test environment cannot reach progress API
Support contact: Environment team
Next step: Check access permissions at 10:00, 14/11
Exit criteria: Tests pass, integrated, meets DoD
~~~

Dates on the card are **hypothetical illustrative data**, not from a real project. Only when arrival, start, and queue-entry dates are recorded consistently can the team measure **waiting time**, not just total elapsed time.

### What Information Should Be Directly Visible?

| Information | Why Needed | Suggested Display |
| --- | --- | --- |
| **ID and short title** | Identify card, avoid duplicates | Single title line |
| **State** | Know which step the item is in | Column position |
| **Priority / class of service** | Understand next-item selection rules | Tag or swimlane if truly needed |
| **Item age** | Spot aging work early | WIP entry date and day count per convention |
| **Blocked** | Surface impediments | Visible icon/background plus start timestamp |
| **Reason and next action** | Show what must happen next | Brief note on card or link |
| **Supporting person/team** | Know whom to coordinate with | Point of contact, not a blame list |
| **Value / Done criteria** | Keep focus on outcomes | Link to PBI and criteria |

Never put passwords, patient records, payment details, or sensitive learner data on a widely accessible board. Use **reference IDs and links** to protected systems instead.

## 5. Queues Are Not Completed Progress

A common misconception is that "moved out of development" means "nearly done." In reality, an item sitting in a queue may **make zero progress toward delivery** while total elapsed time keeps climbing.

### Testing Queue Example

Suppose a team has:

| State | Items at Observation Time |
| --- | ---: |
| In Development | 2 |
| Waiting for Review | 3 |
| In Review | 1 |
| Waiting for Testing | 5 |
| In Testing | 1 |
| Waiting for Release | 2 |

The team has **14 items in the workflow** if all these columns lie after the WIP start point and before Done. Only **4 items** sit in active processing columns (2 dev + 1 review + 1 testing), while **10 items sit in queues**.

The key insight is not "Developers are slow" or "QA isn't working hard enough," but that **work is piling up at waiting steps**. The team should investigate whether items entering queues actually met entry criteria, whether review/test capacity is split across other projects, whether too much work was started early, and whether waiting items can be finished before starting new ones.

### Watching Queue Age

With five items waiting for testing, a newly arrived item is less worrying than one that has waited eight days and is nearing delivery expectations. Therefore examine:

- **Queue length:** How many cards are waiting?
- **Queue age:** How long has each card waited at this step?
- **Arrival vs. departure:** Are cards entering the queue faster than they are processed?
- **Volatility:** Does the queue swing between huge and empty, or stay persistently backed up?

Counting cards gives only a **point-in-time snapshot**. Tracking trends and age reveals true backlog severity.

## 6. Blocked Work: Surface Cause, Duration, and Action

**Blocked work** is an item unable to progress through the workflow as expected due to a concrete impediment, such as:

- A key business decision is still missing.
- A dependent API is down or access has not been granted.
- The test environment is unavailable.
- Test data or partner information is missing.
- A safety or quality condition must be resolved before proceeding.

Distinguish **blocked** from **normal policy-driven waiting**. A card waiting for review while reviewers finish other cards is a queue; a card unable to be reviewed due to missing repository access is blocked. The boundary must be **explicitly defined** so data do not depend on individual gut feel.

### Four Minimum Pieces of Information for a Blocked Flag

1. **Observable reason:** "Cannot access test environment," rather than "other team is slow."
2. **Since when:** Record the blocked timestamp to track impediment age.
3. **Who can help unblock:** Technical, business, operations contact, or authorized decision-maker.
4. **Next action and review time:** e.g., "contact environment admin; review after afternoon sync."

~~~text
PBI-214  [BLOCKED]
Location: Waiting for integration testing
Since: 13/11, 09:30
Reason: Test environment cannot connect to progress service
Impact: Cannot verify lesson-resume behavior
Contacts: Infrastructure + Developers
Next action: Verify connectivity and permission settings
Review: 14/11, 10:00
~~~

Blocked notes do not need to be long reports. Anyone glancing at the board just needs to know **what help is needed to get the card moving again**.

### Blocked Cards Still Typically Count in WIP

If an item has started and is not Done, it still consumes capacity, waiting time, and attention. **Hiding blocked cards outside WIP** and automatically pulling new items causes the team to open more and more work while old items stall.

A team may adopt an exception policy for long-blocked items, provided it is transparent:

- Does the item still belong to the measured workflow?
- How does the WIP policy handle blocked items?
- Who tracks it and when is replacement decided?
- Does it distort cycle time, throughput, or active-work counts?

**Pragmatic rule:** Do not use the blocked label as a way to "get a free WIP slot." If putting an item on hold, reflect the change under clear policy and preserve history.

## 7. Transition Policies: Fewer Arguments, More Reliable Data

A board with columns but no **explicit policies** leads everyone to interpret "ready," "in progress," "waiting," and "done" differently.

Example policies for a development workflow:

| Transition | Clear Agreed Condition | What to Avoid |
| --- | --- | --- |
| **Backlog → Ready** | Target user/problem defined, basic examples and priority clear | Moving simply because "ticket was just created" |
| **Ready → In Development** | Team has WIP capacity, item picked per priority policy | Each person pulling new work while older work stays blocked |
| **In Development → Waiting for Review** | Change ready for review per team standards; verification context attached | Sending to review when unrunnable or lacking details |
| **Waiting for Review → In Review** | Someone picks up the review; start time recorded | Treating "assigned" as actively reviewing |
| **In Review → Waiting for Testing** | Findings resolved or explicitly decided | Pushing unresolved bugs downstream to make columns look neat |
| **Waiting for Testing → In Testing** | Environment, data, and tester available | Moving columns just because testing was scheduled |
| **In Testing → Waiting for Release** | Necessary checks/quality gates passed | Treating skipped tests as passed tests |
| **Waiting for Release → Delivered** | Workflow finish policy met; finish timestamp recorded | Closing cards before defined criteria are satisfied |

These are **learning sample policies**, not a template for every project. If defects loop back to development, show **backward movement** honestly instead of pretending work always moves forward.

### A State Should Answer Three Questions

- **Who or what activity can perform this step?**
- **What conditions govern entering and leaving this step?**
- **How do we tell a card is actively worked vs. merely waiting?**

If those three questions cannot be answered, the column name may be too vague to manage flow.

## 8. WIP Limits and Pull: Finish Before Starting More

**WIP (work in progress)** is the count of items started but not finished within the defined workflow boundary. **WIP limits** help a team avoid opening too much work, surface congestion, and focus on moving active items to Done.

Example limits set by a team:

| Location | Illustrative WIP Limit |
| --- | ---: |
| In Development | 3 |
| In Review | 2 |
| In Testing | 2 |
| **Entire active stretch from dev through testing** | **6** |

Numbers are **hypothetical trials** and must be calibrated with actual capacity and data. Limiting only active columns without limiting total work including queues lets queues grow unbounded.

### Pull Instead of Push

**Push:** As soon as coding finishes on an item, it is pushed into "Waiting for Testing" while testing is overloaded, and Developers immediately start three more stories.

**Pull:** When capacity opens downstream, the team pulls a ready item under agreed policies. When no capacity remains, the team looks for ways to **finish waiting items** rather than piling more work onto the bottleneck.

~~~mermaid
flowchart LR
    A["Ready"] --> B["Development"]
    B --> C["Review Queue"]
    C --> D["Review"]
    D --> E["Testing Queue"]
    E --> F["Testing"]
    F --> G["Done"]
    H["When downstream has capacity, pull eligible work"] -.-> C
    H -.-> E
~~~

What needs optimizing is **system-wide value flow**, not keeping every individual 100% busy. One Developer helping reproduce a test failure may get a story to Done sooner than starting a fresh story of their own.

### Exceeding a WIP Limit Must Be Visible

A WIP limit is not a punitive tool. If a severe incident forces exceeding a limit, record **the reason, impact, and exception policy**, then review it later. When limits are breached repeatedly without discussion, the WIP limit number becomes mere decoration.

### WIP Limits Do Not Solve Dependencies by Themselves

If all work is blocked awaiting API permissions, lowering WIP alone will not get the system moving. The team must **remove the real root cause**: coordinate with owners, test integrations early, adjust permission policies, or slice work appropriately.

## 9. Visualizing Waiting Time, Work Item Age, and Congestion Trends

The board shows **where work sits**; time metrics show **how long it has been there** and **whether trends are worsening**.

### Four Fundamental Flow Metrics

| Metric | Pragmatic Definition | Question It Answers |
| --- | --- | --- |
| **WIP** | Items started but not finished in the workflow at a point in time | How much work does the team currently have open? |
| **Throughput** | Items completed in a period under agreed rules | How much work is the flow actually finishing? |
| **Work Item Age** | Elapsed time of an active WIP item since the defined start milestone | Is work in progress aging beyond typical levels? |
| **Cycle Time** | Elapsed time from start milestone to completion of a finished item | How long do completed items typically take? |

**Lead time** is also widely used, often measured from request intake to delivery. Always state which milestones apply; if one organization measures lead time from commitment while another measures from customer submission, do not compare them directly.

Blocked duration, per-column waiting time, and active touch time help explain **why cycle time is high**, beyond just knowing total days.

### Example Timing Calculation for One Story

Suppose a story spends **non-overlapping business days** after entering the workflow:

| Activity | Illustrative Duration |
| --- | ---: |
| Active development | 2 days |
| Waiting for review | 3 days |
| Active review | 0.5 days |
| Waiting for testing, including 2 days blocked by environment | 3 days |
| Active testing | 0.5 days |
| Waiting for release | 1 day |
| **Total cycle time** | **10 days** |

Total active touch time here is **3 days** (2 + 0.5 + 0.5); waiting time is **7 days** (3 + 3 + 1). Using a simple **flow efficiency** formula:

\[
\text{Flow efficiency}=\frac{\text{active processing time}}{\text{cycle time}}\times100\%=\frac{3}{10}\times100\%=30\%.
\]

30% does not mean "staff only worked 30% of the time." It means **along this story's journey**, active processing accounted for 30% of elapsed time. Team members could still work on other items while the story queued.

The two blocked days **are already inside the three testing-wait days**; do not add them a second time to total cycle time. When measuring in calendar hours instead of business days, apply the convention consistently. These numbers are illustrative only and do not represent a real project.

### Work Item Age Enables Intervention Before It Is Too Late

Cycle time is known only after work finishes. **Work Item Age** tells how long an **unfinished** item has been in the workflow, making it useful in daily board reviews.

Example:

- Story A: in development, age 1 day.
- Story B: waiting for review, age 7 days.
- Story C: blocked in testing, age 11 days.

Even if WIP is still within limits, Story C requires investigation because it may be **aging beyond most similar items**. Base warning signals on your team's cycle time distribution instead of copying arbitrary industry thresholds.

## 10. Cumulative Flow Diagram: Seeing Where Queues Grow

A **Cumulative Flow Diagram (CFD)** displays cumulative counts of items per state over time. The vertical thickness of a state band shows how many items sit in that state.

### Simple Interpretation

- If the **waiting for testing** band keeps widening, items may be entering the queue faster than they are tested.
- If several WIP bands thicken together, total unfinished work may be climbing.
- If the completed line climbs steadily while WIP stays relatively stable, flow may be healthier and steadier.
- If the completed line flattens while WIP climbs, investigate bottlenecks or blocked work.

A CFD **does not automatically pinpoint root causes**. To understand why queues grow, inspect policies, work types, blocked time, dependencies, and real capacity.

### When Can the Chart Mislead?

If a team:

- Renames or adds columns mid-period without preserving state history;
- Moves blocked cards to a separate column so they "disappear" from their original queue;
- Closes and reopens cards inconsistently;
- Counts subtasks alongside parent stories;

then the chart shifts due to **data recording changes**, not because flow improved or worsened. Therefore **keep policies and measurement stable, or explicitly mark convention changes**.

### Don't Over-Interpret a Single Snapshot

Seeing 5 cards waiting for testing on one day is not enough to prove testing is a long-term bottleneck. Examine **backlog duration, arrival/departure rates, item types, and product phase**. A large integration batch can cause a temporary queue; a multi-week trend merits deeper investigation.

## 11. Visual Signals That Support Decisions Without Noise

A Kanban board can use colors, tags, icons, swimlanes, or borders to highlight details. Yet **too many colors and tags make everything look equally "special."**

Signals should follow clear rules:

| Signal | Purpose | Example Policy |
| --- | --- | --- |
| **BLOCKED** | Identify items unable to progress | Always log reason, start timestamp, and next action |
| **Aging** | Spot items older than usual | Compare against historical distribution or agreed time targets |
| **Class of service** | Distinguish work groups needing different handling | e.g., urgent incidents, standard work, fixed-date items |
| **Swimlane** | Group cards along a useful dimension | By work type or customer, avoiding excessive separate priority lanes |
| **Dependency** | Show items awaiting results elsewhere | Link to dependent item or owner |
| **WIP limit** | Expose where too much work is open | Display current count vs. limit on columns/zones |

### "Expedite" Is Not a Tag Anyone Can Pick

Some workflows have an **expedite** class of service for genuine emergencies. Define entry rules, authorization, usage limits, and how delayed work is made visible. If every ticket carries an **Urgent** tag, the tag stops helping prioritize.

A bug exposing user data may demand response under organizational incident procedures. **Never bypass mandatory safety controls** merely because an item is marked expedite.

### Mind Accessibility

Never rely **solely on red/green colors** to indicate blocked/unblocked, as some people struggle to distinguish colors. Combine color with **the word "BLOCKED," icons, text labels, and clear structure** so the board stays readable across devices.

## 12. Case Study: Clearing a Testing Queue in an Agile Team

**Hypothetical context:** An e-learning platform team aims to help learners resume lessons from saved progress. They use Kanban to manage product improvements and bug fixes.

### 12.1. Board Snapshot Before Changes

| Card | Location | Illustrative Age | Notes |
| --- | --- | ---: | --- |
| PBI-201: Show list of in-progress lessons | In Development | 2 days | UI nearly done |
| PBI-202: Restore progress after reload | Waiting for Review | 6 days | Waiting on API specialist |
| PBI-203: Warn when save fails | Waiting for Review | 5 days | Missing network-error examples |
| PBI-204: Prevent stale data overwriting new progress | Waiting for Testing | 9 days | **Blocked:** test env broken |
| PBI-205: Sync progress across devices | Waiting for Testing | 8 days | Waiting on conflict-resolution rules |
| PBI-206: Filter courses by topic | In Development | 1 day | Just pulled |
| PBI-207: Fix incorrect logout bug | In Testing | 4 days | Some tests still failing |

From the board, the team sees **many older items waiting** while new items are still pulled into development. Simply counting cards isn't enough: they need to investigate why PBI-204/205 are stuck and how to support reviewing PBI-202/203.

### 12.2. Inspecting Causes Instead of Just Changing Labels

The team discusses and discovers:

1. **PBI-202:** No dedicated review time was set aside while the API specialist worked on another project. Need knowledge sharing and early collaborative review.
2. **PBI-203:** Acceptance criteria did not specify what message to show when the API fails to confirm a save. Needs business and testing alignment.
3. **PBI-204:** The test environment cannot reach the progress service. Needs infrastructure contact, reproduction, and connection permissions.
4. **PBI-205:** Conflict-resolution rules are undecided. Need Product Owner and business decision-makers to clarify before testing behavior.

Because causes **differ**, actions differ too. A generic "Blocked" column cannot replace this analysis.

### 12.3. A Small Process Improvement

The team agrees to a two-week trial:

- Once an item waits in review beyond an agreed internal threshold, Developers prioritize finishing it before opening a new story.
- Before moving to waiting for testing, implementers and testers check **key acceptance examples** together.
- Blocked cards stay in their current column with **label, timestamp, reason, contact, and review time**.
- Total active WIP is managed to prevent unbounded queues.
- In each brief sync, the team inspects **the oldest cards and blocked cards** instead of round-robin individual status updates.

### 12.4. Measuring Whether the Trial Works

| Metric | What the Team Observes | Extra Checks Needed |
| --- | --- | --- |
| **Cards waiting for review/testing** | Are queues shrinking? | Were cards shifted to another column to hide backlog? |
| **Age of WIP items** | Are old cards finishing? | Are genuinely important items prioritized? |
| **Blocked duration** | Are impediments cleared sooner? | Did people stop flagging blockers prematurely? |
| **Throughput and cycle time** | Is flow steadier? | Were items sliced differently, skewing comparisons? |
| **Post-delivery defects** | Does better speed maintain quality? | No skipped testing or pressure to close early |
| **Learner feedback** | Is progress save/restore more reliable? | Need sufficient data and observation context |

If the board looks "cleaner" after two weeks yet users still lose progress, the team cannot claim the product improved. **The ultimate goal is delivering value and getting reliable feedback faster**, not merely tidying the board.

## 13. Feedback Cadence: Use the Board to Coordinate, Not Just Update Status

A Kanban board must drive decision-making conversations. A practical operating cadence can include:

### 13.1. Daily Flow Review

A short sync can focus on:

1. **Which item is closest to completion?** Can we help it reach Done?
2. **Which cards are unusually old or blocked?** What are the cause and next action?
3. **Which queue is building up?** Do we need to adjust collaboration or limit pulling new work?
4. **When is there genuine capacity to pull the next item?**
5. **Are any risks threatening value delivery or quality?**

Some teams walk the board **from right to left** to prioritize finishing work. This is a **suggested technique**, not a mandatory rule.

### 13.2. Replenishment: Selecting New Work When Capacity Opens

Teams need a policy for bringing new items from the prioritized source into the workflow. Helpful questions:

- Does the work tie to the product goal or an urgent risk?
- Is enough information available to start safely?
- Is real WIP capacity available?
- Must any item be paused or dropped to accommodate urgent work?

Selection does not require a long meeting every time. Just keep clear **who orders priorities, who selects work, and what conditions permit pulling**.

### 13.3. Reviewing Delivery Outcomes

When an item reaches Done, the team can examine user feedback, defect counts, or newly uncovered constraints. Those insights feed back into the Product Backlog or priority source so the team adapts.

### 13.4. Service-Level and Flow-Risk Review

At a suitable cadence, inspect cycle time distribution, throughput, queues, item age, and recurring blockers. If most cards stall awaiting environment permissions, fixing it may require **authority outside the team**, not just renaming columns.

**Success condition:** Board feedback leads to verifiable changes, not just another status-reporting meeting.

## 14. Kanban and Scrum: Visualization Can Support the Sprint Goal

**Kanban does not require Sprints**, whereas **Scrum** defines specific accountabilities, events, artifacts, and commitments. A Scrum Team can apply Kanban practices to **increase Sprint Backlog transparency and manage flow** without abandoning the Sprint Goal.

For example, during Daily Scrum, Developers inspect the board:

- One item is blocked because the API does not confirm saves yet.
- Two items are waiting for testing, and one item needs to meet DoD to fulfill the Sprint Goal.
- Internal WIP is at its limit.

Developers can **adapt their collaboration plan to finish active slices**, rather than merely reporting what each person did yesterday. The Scrum Master may coach board usage without automatically becoming a task dispatcher.

In Scrum:

- **Product Owner** is accountable for Product Backlog management and ordering.
- **Developers** are accountable for the Sprint Backlog plan and Increment quality.
- **Sprint Goal** is the Sprint Backlog commitment, and **Definition of Done** is the Increment commitment.
- Kanban practices aid flow visibility; **they do not alter accountabilities or turn every Scrum event into a board-reporting session**.

### XP Can Reduce Technical Queues

**Extreme Programming (XP)** practices such as TDD, pair programming, continuous integration, and refactoring can cut defect-detection delays:

- **Pair programming** resolves some review and knowledge-sharing issues directly during coding.
- **Continuous Integration** avoids waiting until Sprint end to discover integration failures.
- **TDD and automated tests** enable frequent checks and fewer rework loops.

These techniques do not eliminate every queue, yet they help teams **reduce waiting caused by technical friction** while maintaining quality.

## 15. When Working Distributed or Across Multiple Teams

In remote teams, a digital board should stay clear enough that someone outside a call still sees which cards need help. Yet **digital tools do not ensure accurate info** if cards are updated only once a week.

### Helpful Conventions

- Update **state at the moment of transition**, rather than trying to recall at week's end.
- When blocked, log **cause and next review time**; don't just slap on a red label.
- Pass sufficient context to the next step's owner so they don't hunt through chat threads.
- Cross-team items use **traceable dependency links**, avoiding conflicting priority lists.
- Stakeholder dashboards should distinguish **active work, queues, blocked, and Done**.
- Restricted-access data stay in secured systems rather than publicly on cards.

### When Multiple Teams Build One Product

One product may have multiple operational boards at different technical levels, yet avoid boards declaring incompatible priority orders. When multiple Scrum Teams work on one product, the Scrum Guide requires sharing **one Product Goal, one Product Backlog, and one Product Owner**.

**"One authoritative priority source" does not mean stuffing every technical detail onto one giant board.** Teams can link their boards to the shared Product Backlog while keeping boundaries and decision rights clear.

## 16. Common Anti-Patterns When Visualizing Kanban

| Anti-Pattern | Consequence | Adjustment |
| --- | --- | --- |
| **Using only To do – Doing – Done despite many wait steps** | Specific bottlenecks stay hidden | Separate meaningful queues and measure wait time |
| **Too many columns for tiny actions** | Hard-to-read board, high update cost | Use columns for decision-relevant states; use checklists or sub-states for micro-steps |
| **Moving all blocked cards into a Blocked column** | Loses track of where work stalled | Flag blocked on the card and keep its original state; set a clear policy if using a separate column |
| **Blocked cards without reason or action** | Nobody knows how to unblock | Record reason, timestamp, contact, and next review |
| **Automatically excluding blocked work from WIP** | Unfinished work balloons while users still wait | Count consistently under WIP boundaries and transparent exception rules |
| **Everyone must always start new work** | Piles work into review and test; cycle time grows | Prioritize finishing work and helping bottlenecks |
| **Every card is urgent** | Impossible to prioritize genuinely | Define classes of service and label permissions |
| **No column transition policies** | Unreliable state data | Publish entry/exit conditions and exception rules |
| **Closing cards when coded before testing** | Artificial throughput, higher post-delivery defects | Align Done with quality and delivery standards |
| **Counting both stories and subtasks in throughput** | Distorts completed work count | Standardize unit of measure and avoid double counting |
| **Watching ticket count, ignoring age** | Old items get forgotten | Watch Work Item Age and oldest cards |
| **Using the board for individual surveillance** | People hide problems or polish status | Use the board to coordinate and improve the work system |
| **Staring at the board without talking to users** | Fast flow with unclear product value | Connect delivery outcomes to feedback and Product Goal |
| **Constantly changing state definitions** | CFD and cycle time lose comparability over time | Log convention change dates and adjust analysis |

## 17. Practice Exercise: Designing and Operating a Kanban Board

### Context

An e-learning platform team receives these requirements:

- Learners see saved progress when reopening a lesson.
- Learners are notified when saving fails due to network loss.
- Admins can filter incomplete lessons.
- Progress API must prevent stale data from overwriting newer progress.
- Support wants fewer tickets asking "how far did I get?"

The team includes Developers, testers, and a shared integration environment dependency; work frequently piles up in review and testing. Data, times, and policies in the exercise are **hypothetical for practice**.

### Task A — Draw Boundaries and Columns

Design a board from when a PBI is selected for execution until delivered under quality policy. One option:

~~~text
Ordered Backlog (not counted in WIP)
                 |
                 v
Ready -> In Dev -> Waiting Review -> Review -> Waiting Test -> Test -> Done
~~~

Explain:

1. Which columns are **queues**, and which are **active processing**?
2. Which milestone starts measuring **cycle time**, and which ends it?
3. Does "Done" mean **meets DoD**, **released**, or **adopted in use**? Why?
4. If a story returns to development after testing, how is it shown?
5. Do unselected backlog items count toward WIP?

**Hint:** No single diagram is mandatory. Clarify **column definitions and boundaries**, avoiding mixing uncommitted backlog items with started work.

### Task B — Flagging Blocked Without Losing State

Card **PBI-308** is in **Waiting for Testing** when the integration environment goes down. Add:

~~~text
ID: PBI-308
Current state: Waiting for Testing
Blocked: Yes
Reason: Integration environment cannot reach progress service
Blocked since: (record actual timestamp)
Support contact: (appropriate team/person)
Next action: (one concrete step)
Review: (specific timestamp)
~~~

**Question:** If the team moves the card to "Blocked" without keeping track of which queue it was in, how will bottleneck analysis suffer? If the card is not Done yet, should it quietly drop out of WIP?

### Task C — Counting WIP and Spotting Queues

Suppose the board shows:

| State | Cards |
| --- | ---: |
| In Development | 3 |
| Waiting for Review | 4 |
| In Review | 1 |
| Waiting for Testing | 5 |
| In Testing | 2 |

1. **Calculate total WIP** if all sit within the execution workflow.
2. How many cards are **actively processed** vs. **queuing**?
3. If one of the five waiting-for-testing cards is blocked, does WIP drop automatically?
4. Should the team start another story while the testing queue is long? State decision criteria.

**Hint:** Total WIP is **15**; **6 active cards** (3 + 1 + 2) and **9 waiting cards** (4 + 5). A blocked card still belongs in WIP under this exercise's boundaries. Inspect capacity and card age before deciding to pull new work.

### Task D — Calculating Waiting Time

A card takes **2 days development, 3 days waiting review, 0.5 days review, 3 days waiting test, 0.5 days testing, and 1 day waiting release**, across non-overlapping business days.

1. Calculate **cycle time** from development start to Done.
2. Calculate **active processing time** and **waiting time**.
3. Calculate flow efficiency as active processing time / cycle time.
4. Suppose 2 days of the testing wait were marked blocked. Should 2 more days be added to cycle time?
5. Propose an improvement to reduce wait time without skipping testing or lowering quality.

**Reference Answer:** Cycle time **10 days**, active processing **3 days**, waiting **7 days**, flow efficiency **30%**. The two blocked days are **part of the three testing-wait days** and must not be added twice.

### Task E — Picking a Two-Week Improvement Experiment

The team sees review and testing queues lengthening. Propose an experiment, such as:

> "Cap new stories started; daily prioritize helping cards near Done and longest-blocked cards; verify testing criteria before moving into queues."

Record:

- **Hypothesis:** Why will this change reduce wait time?
- **Concrete policy:** When may work be pulled, and who coordinates impediments?
- **Signals:** Work Item Age, queue length, cycle time, throughput, post-delivery defects.
- **Review point:** After two weeks with full context data.
- **Stop or adjust criteria:** If quality drops or critical items are neglected, adjust immediately.

### Task F — Discussing an Emergency Case

Suppose the team receives confirmation of a vulnerability that could expose learner data. The workflow is at its WIP limit.

Describe how to:

1. Trigger incident response under security policy and proper authority.
2. Show the urgent item on the board and clarify **which work gets paused**.
3. Maintain quality verification and data protection.
4. Log impacts on cycle time, WIP, and routine work.
5. Afterward, add preventive improvements to the backlog.

Never use "expedite" to bypass safety checks or make other items vanish from metrics.

## 18. Kanban Board Operations Checklist

- [ ] **Workflow boundaries** from start to finish are published.
- [ ] **Unit of work** for WIP/throughput is agreed, avoiding counting both stories and subtasks.
- [ ] States reflect the **real process**, not merely department names or vague "in progress."
- [ ] High-impact queues are **visible separately** from active work.
- [ ] The team distinguishes **normal waiting** from **blocked** under clear policy.
- [ ] Blocked cards include **reason, start time, contact, action, and review time**.
- [ ] Blocked items are never hidden by **removing them from WIP** while unfinished.
- [ ] Transitions have **entry/exit criteria** so state data remain trustworthy.
- [ ] **WIP limits** apply to meaningful zones and breaches are reviewed.
- [ ] The team prioritizes **finishing active items** before pulling unnecessary new work.
- [ ] **Item age and wait time** are tracked, not just card counts.
- [ ] Cycle time, throughput, and other metrics use **consistent boundaries**.
- [ ] Board reviews produce **bottleneck-clearing actions**, not merely individual reports.
- [ ] **Done** aligns with agreed quality and delivery conditions.
- [ ] **User and operational feedback loops** feed backlog and workflow improvements.

## 19. Self-Check Questions

1. Why can a To do – Doing – Done board hide actual waiting times?
2. Which boundaries must a Kanban workflow define before measuring WIP and cycle time?
3. Distinguish an **active** column, a **queue** column, and a **blocked** signal.
4. When should "Waiting for Review" be split from "In Review"? When do too many columns cause harm?
5. Why should a blocked card preserve its original state info?
6. Does an unfinished blocked card normally still count in WIP? Why?
7. What are the four minimum pieces of information on a blocked card?
8. What problems do clear column transition policies prevent?
9. How does pull differ from push, and why can it improve flow?
10. What might high WIP without rising throughput indicate for investigation?
11. How does Work Item Age differ from cycle time, and when is it useful?
12. Why must blocked duration not be added again if it already sits inside wait time?
13. What does a widening waiting-for-testing band on a CFD suggest, and why is it insufficient to prove root cause?
14. What should a team do when a genuinely urgent incident occurs while WIP is at its limit?
15. How can Kanban support Daily Scrum without replacing the Sprint Goal?
16. Why does a clean, low-card board not automatically prove a more valuable product?

**Key Takeaway:** Visualization in Kanban goes beyond dragging cards across columns. A useful board clarifies **what work is actively processed, which queues lengthen delivery, and which impediments block progress**. Keep blocked status transparent, apply meaningful policies and WIP limits, track item age and wait times, and prioritize **finishing and learning from feedback** over continuously starting new work. A Kanban board's value lies in **better decisions about workflow and product**, not in card movements or dashboard colors.

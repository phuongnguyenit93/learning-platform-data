# Controlling Work in Progress with WIP Limits

> **Core Message:** In Kanban, limiting **Work in Progress (WIP)** helps a team stop starting too much work and focus on **finishing what has been started**. A WIP limit is neither a quota to keep everyone 100% busy nor a magic number that boosts productivity overnight. It is a **workflow management policy**: new work is pulled only when real capacity exists, bottlenecks surface visibly, and the team collaborates to shorten time to user value.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **WIP**, **WIP limit**, **backlog**, **throughput**, **cycle time**, **work item age**, and **lead time**.
2. Explain why excessive work in progress increases context switching, waiting time, and late-delivery risk.
3. Set WIP limits for the **entire workflow** or one or more states, and write clear **pull** policies.
4. Handle full columns, blocked work, urgent defects, or specialist collaboration without arbitrarily breaking limits.
5. Use Kanban's four flow metrics to observe effects without turning metrics into individual productivity scores.
6. Understand the intuition behind **Little's Law** and its applicability limits when flow fluctuates.
7. Combine WIP limits with Scrum, XP technical practices, and product feedback to deliver quality software incrementally.
8. Run an experiment to improve a real workflow using small trials, hypotheses, metrics, and review points.

## 2. Opening Story: Everyone Busy, Few Things Truly Done

An e-learning platform team has five Developers. At the start of each week, the team opens several PBIs: account signup, activation emails, progress saving, course search page, image optimization, and a payment bug fix.

Mid-week status:

- **12 PBIs are in progress**, yet only two PBIs are actually finished end to end.
- Code waits long periods for review because reviewers are coding other features.
- Testers receive a huge batch of changes near the end of the week.
- A critical progress-saving bug remains in "In Progress" even though nobody is actively working on it.
- The dashboard shows many tickets assigned, yet the Product Owner struggles to forecast when learners will get integrated software.

The issue is not necessarily lack of developer skill. **The work system may be incentivizing starting new work over finishing old work.**

Whenever someone "becomes free at their step" and gets handed more work, unfinished items multiply. They pile up waiting in different spots: design, review, testing, test environments, or business decisions. Users benefit only when a product slice meets quality standards and becomes usable.

Kanban makes this visible through workflow and WIP limits. When the next column cannot take more items, the question is not "How do we stay looking busy?"—it is:

> **"Where can we help finish open work, clear bottlenecks, or reduce waiting before pulling new work?"**

## 3. Core Concept: What Is WIP?

**Work in Progress (WIP)** is the count of items **started but not finished**, per the start and finish points defined in the team's **Definition of Workflow (DoW)**.

For example, if the team agrees:

- **Start:** when a PBI is pulled from "Ready" into "In Progress."
- **Finish:** when a PBI passes testing, integration, and meets the applicable Definition of Done (DoD).

Then a PBI waiting for review, a PBI blocked by an external API, and a PBI in testing **all count as WIP**, because they have started and are not Done.

### 3.1. Distinguishing Easily Confused Concepts

| Concept | Meaning | Example |
|---|---|---|
| **Backlog** | Work being considered or prepared, not necessarily started | 15 feature ideas awaiting prioritization |
| **WIP** | Items started but not finished within the defined workflow | 2 items in dev, 2 waiting review, 1 in testing |
| **WIP limit** | Policy capping concurrent items allowed within a workflow scope | Maximum 5 active items across the whole workflow |
| **Blocked item** | In-progress item unable to advance due to missing prerequisites | Waiting on partner API; still WIP if already started |
| **Throughput** | Count of items finished over a time interval | 8 PBIs reached Done this week |
| **Cycle time** | Elapsed time from an item's start to completion | PBI took 6 days from In Progress to Done |
| **Work item age** | Elapsed time of an unfinished item since it started | PBI open for 11 days, not yet Done |
| **Lead time** | Waiting time from a defined request/intake milestone to completion | Requester waited 14 days from request arrival |

**Note on lead time:** organizations use different start milestones. When comparing data, state the definition explicitly. Among the four core flow metrics highlighted in **The Kanban Guide**, focus centers on **WIP, throughput, work item age, and cycle time**.

### 3.2. Where Do WIP Limits Apply?

There is no rule requiring "WIP = headcount" or a limit of two on every column.

Teams can set limits on:

- **The whole system:** at most five items started and unfinished.
- **One state:** e.g., the "Review" column allows at most two items.
- **A group of states:** e.g., combined "In Development + Waiting for Review" capped at four.
- **A work type or flow policy:** if genuinely warranted, such as urgent operational work.

What matters is that the policy is **clear, observable, enforced, and adjustable based on data**.

### 3.3. A WIP Limit Is Not a Backlog Limit

If the Product Backlog holds 80 PBIs while the active workflow has WIP limit = 5, that **does not mean the backlog can hold only five items**. It means at most five items sit in the started-to-unfinished range under team rules.

Similarly, items in "Ready" normally do not count as WIP if the team defines the start point after that state. Columns on the board must align with **actual start/finish definitions**, not arbitrary colors or column titles.

## 4. Why Limiting Unfinished Work Improves Flow

### 4.1. Context-Switching Cost

When a Developer juggles a payment bug, an API integration, review feedback, and a new feature, every switch costs time to reload context, restore environments, and re-verify assumptions.

Lowering WIP lets the team finish one slice before opening another. It does not eliminate every interruption, yet it makes **the cost of unfinished work** easier to see.

### 4.2. Waiting Work Creates No Usable Value

Code written but unreviewed and untested does not form a DoD-compliant Increment. It ties up time and attention while risking obsolescence if requirements shift.

WIP limits encourage asking: "Can anyone assist with review/testing to move an item to Done?" instead of automatically starting another PBI.

### 4.3. Exposing Bottlenecks Instead of Hiding Them

If "Testing" stays full while "Development" keeps pulling new work, causes might include:

- PBIs reach testing too late or too large.
- Testers depend on unavailable environments.
- Acceptance criteria are unclear, triggering repeated questions and rework.
- Test automation is inadequate, surfacing regressions late.

A WIP limit does not **fix** these problems automatically; it makes congestion obvious enough for the team to collaborate on solving them.

### 4.4. Shortening Feedback Loops

Users gain value from **finished, usable** features—not active ticket counts. By helping items finish sooner, WIP limits help put Increments into verification earlier, shortening time from idea to feedback.

**Never claim:** cutting WIP in half automatically doubles delivery speed. If limits are set too low while dependencies remain unchanged, throughput can even drop. Policies must be tested and evaluated in context.

## 5. From Visual Board to Pull System

A board with "To do – Doing – Done" **is not enough to manage WIP effectively**. Teams must agree on how work moves and when starting is permitted.

### 5.1. Example Workflow with Limits

~~~text
Product Backlog
      |
      v
Ready (not started, not in WIP)
      |
      | PULL WHEN CAPACITY OPENS
      v
In Development (limit 3) --> Review (limit 2) --> Testing (limit 2)
        \__________________  Total WIP <= 5  __________________/
                                               |
                                               v
                                      Done (meets DoD)
~~~

In this example:

- **Workflow-wide limit = 5:** total items across the three active states do not exceed five.
- **Per-state limits:** "Development" max 3, "Review" max 2, "Testing" max 2.
- **Ready and Done** lie outside WIP per the stated start/finish rules.
- These limits are **illustrative hypotheses**, not standards for every Scrum or Kanban team.

Suppose there are currently **2 in Development + 2 in Review + 1 in Testing = 5 WIP**. Even though "Development" has one column slot open, the overall limit is full. The team **does not pull a new PBI** until an item reaches Done or a valid policy change occurs.

If a Review item moves to Testing, total WIP remains five: that is **moving work in progress**, not creating room to start new work. When a Testing item reaches Done, total WIP drops to four; then pulling an eligible item can be considered.

### 5.2. How Do "Pull" and "Push" Differ?

**Push:** When an individual or step finishes their part, they immediately shove work downstream regardless of receiving capacity. Queues and WIP typically grow.

**Pull:** The downstream step accepts work only when capacity exists within limits and transition policies are met. When no space exists, the team collaborates to finish existing work.

Examples:

| Situation | Uncontrolled Push | Policy-Driven Pull |
|---|---|---|
| Review column is full | Developer pushes more PRs into an unlimited queue | Developer helps clear pending reviews or other active work |
| Tester lacks environment | Stories still get moved to "Testing" | Clarify blocker, coordinate environment prep, stop faking progress |
| A Developer finishes their part | Immediately starts a new story even if system WIP is full | Asks where in the workflow help is needed to finish old work |
| Severe defect has live impact | Cuts in without any record | Triggers emergency policy, clarifies what is paused, conducts post-review |

Pull does not mean "nobody can help outside their specialty." On the contrary, it encourages cross-role collaboration to **finish work**.

### 5.3. Define States Clearly

Each state should specify:

- When an item **may enter** the state.
- What conditions let it **exit** the state.
- Who or which group performs the next step.
- How blocked items are displayed and handled.
- Whether items count toward WIP in that state.

Columns do not have to be "Development, Review, Test." Workflows for operations support, UX research, or hardware development differ. What matters is that **the board reflects real work flow**, not an idealized slide diagram.

## 6. Definition of Workflow and WIP Limits

Per **The Kanban Guide**, a clear **Definition of Workflow (DoW)** is needed to manage and improve flow. At minimum, a DoW describes:

1. **Types of work** to track.
2. **Start and finish points** of the workflow.
3. **States** an item passes through from start to finish.
4. **How WIP is controlled** from start to finish.
5. **Explicit policies** governing movement across states.
6. **Service Level Expectation (SLE):** expected completion time with a probability/likelihood level when grounded in appropriate basis.

These elements support one another. Writing "WIP limit = 5" without agreeing when work starts, finishes, or counts as Done produces unreliable WIP counts.

### 6.1. Concise Definition of Workflow Sample

~~~yaml
workflow: "Develop a product slice"
work_items:
  - "Product Backlog Item clear enough to execute"
started_at: "Pulled from Ready into In Development"
finished_at: "Meets Done under applicable quality policy"
states:
  - "In Development"
  - "Review"
  - "Testing"
control_wip:
  total_active: 5
  development: 3
  review: 2
  testing: 2
explicit_policies:
  - "Pull new PBI only when total WIP has room"
  - "Never skip transition criteria to polish metrics"
  - "Blocked items still count as WIP and require unblocking plan"
  - "Handle urgent items under agreed exception policy"
sle:
  statement: "Use observed cycle time data to agree on expectations"
  note: "Do not lock in an SLE figure before appropriate data exist"
~~~

This is an **illustrative example**, not a mandatory YAML schema in Kanban. Do not create extra config files if brief policies written directly on the board suffice.

### 6.2. A WIP Limit Is More Than a Number in a Column Header

Limits matter when everyone knows **what to do upon hitting the limit**. A clear policy might state:

> "When total WIP reaches five, the team pulls no new PBIs. Prioritize finishing work near Done, clearing blockers, and assisting congested states. Urgent cases must be called out publicly along with what pauses; the team reviews exceptions afterward."

If people routinely exceed limits without logging or adjusting practices, the number is just **dashboard decoration**.

## 7. How to Choose Initial WIP Limits

No single formula fits every team. A pragmatic approach is to **observe existing flow, set a limit low enough to create focus yet workable, and adjust using data**.

### 7.1. Survey Before Setting Numbers

The team should know:

- How many items are currently started and unfinished?
- In which state does work wait longest?
- Are oversized items preventing visible progress for days?
- Are skills bottlenecked on one reviewer, QA, or ops person?
- What constitutes genuine emergencies, and how often do interruptions happen?
- Are Done definitions and historical data consistent?

For example, if five Developers have 12 open items with many awaiting review, dropping straight to WIP = 1 might paralyze flow. The team can trial a total limit lower than today's level yet operational, then monitor **throughput and cycle time** over several cycles.

### 7.2. Designing a Responsible Experiment

| Step | Question | Example |
|---|---|---|
| **Baseline observation** | What are current WIP, wait times, and work types? | 12 open items; long review waits; testing bunched at week's end |
| **Hypothesis** | What will lowering WIP improve? | Less context switching, earlier review, lower work item age |
| **Trial scope** | What limit can be trialed without undue risk? | Trial total WIP = 6 for a period; tune from observation |
| **Write policies** | How do we pull or clear blockers when full? | Don't pull new work; support items near Done |
| **Select metrics** | What proves improvement vs. side effects? | Cycle time, throughput, open item age, post-release bugs |
| **Evaluate** | Did the limit help finish work? | Keep, raise, lower, or revise policy based on evidence |

The number **6** here is purely illustrative. Never copy it as "the Kanban rule for five-person teams."

### 7.3. State Limits vs. System Limits

If each of five columns has a limit of three, system-wide WIP can still stay high. Conversely, a system-wide cap that is too low can leave one step idle while items wait on an external dependency nobody can speed up.

Therefore:

1. Watch the **whole flow**, not just single-column output.
2. Use state limits to expose local bottlenecks.
3. Use system-wide limits to stop unfinished work from creeping upward.
4. Re-examine limits when item types, capacity, or dependencies shift.

### 7.4. Lower WIP by Finishing, Not by Hiding Work

Do not lower WIP by moving blocked tickets into an uncounted "On Hold" column when work has started and remains unfinished. That only prettifies the numbers.

If the team has a **genuine cancellation or stop policy**, state its criteria and impact clearly. Deciding **not to continue** an item differs from **finishing and delivering value**; never lump the two together to inflate throughput.

## 8. Daily Operations Under WIP Limits

### 8.1. Walk the Board Right to Left

In many workflows, checking from near **Done** backward helps focus on finishing:

1. Are items in **Testing/Review** waiting for help or info?
2. Can any **blocked item** be unblocked right now?
3. Is an **aging item** at risk of unusual delay?
4. Do open items need clarification to reach Done?
5. Only then ask **whether new work may be pulled**.

"Walk right to left" is a **useful operational heuristic**, not a rigid rule for every scenario. Incidents causing data loss or urgent obligations may require agreed priority handling.

### 8.2. Example Flow Conversation

~~~text
Status:
  Development: 2 / limit 3
  Review:      2 / limit 2
  Testing:     1 / limit 2
  Total WIP:   5 / limit 5

Assessment:
  Review is full; one PBI has waited two days.
  Testing has space but cannot pull until reviews finish.

Actions:
  - Developers pair up to review the oldest PBI first.
  - Clarify open question on a PR.
  - Do not start a new PBI even though Development is below its column cap.

Condition to pull new work:
  One item reaches Done, bringing total WIP below 5,
  and the candidate item satisfies agreed entry criteria.
~~~

Note: System-wide WIP is **total open items**, not the sum of column limits. Here, two in Dev + two in Review + one in Test = five.

### 8.3. Rules for Blocked Work

A blocked PBI must remain **visible**, not disappear from WIP. For each blocker, the team can note:

| Attribute | Question |
|---|---|
| **Reason** | Waiting on business rules, API, access, environment, or technical bug? |
| **Collaborator / team** | Who can help clear it, and who is following up? |
| **Blocked since** | How long has it waited? |
| **Impact** | What else does it stall, and how does it affect users or Sprint Goal? |
| **Next step** | What action, by whom, and when to re-check? |

If a blocker cannot be resolved immediately, the team may adjust plans or focus on other open items **within limits**. People need not sit idle, yet blockers must not become an excuse for unlimited concurrent work.

### 8.4. Exception Policies for Urgent Work

Critical production bugs, security incidents, or immediate obligations can arise. A sound exception policy should:

- Define criteria for what counts as **genuinely urgent**.
- Clarify who has authority to invoke it per product/operational accountability.
- Specify **which work is paused or swapped**, instead of invisibly adding work.
- Display the urgent item on the board and continue tracking WIP and blockers.
- Review exception frequency; if every day is "urgent," the policy needs fixing.

For instance, a team may reserve **one controlled slot** for incidents or elevate priority as needed. The Kanban Guide does not mandate a fixed number of expedite slots.

### 8.5. Controlling WIP Does Not Mean Maximizing Busy Time

When testing or review is congested, a Developer can:

- Help reproduce and fix bugs from open items.
- Join code reviews or pair with specialists.
- Improve integration tests for active PBIs.
- Clarify a dependency blocking another item's completion.
- Cross-train skills to reduce long-term bottlenecks.

Nobody should be forced to perform work beyond their competence or authorization—especially in security. **The goal is optimizing system completion capability, not keeping every individual 100% utilized at all costs.**

## 9. Measuring the Impact of WIP Limits

### 9.1. Four Foundational Flow Metrics

| Metric | Interpretation | What the Team Can Do |
|---|---|---|
| **WIP** | How many items are started and not Done? | Detect overload, check pull policies |
| **Throughput** | How many items finished in a period? | Observe delivery capacity, support scope forecasting |
| **Work item age** | How old are currently open items? | Prioritize checking items at risk of stalling |
| **Cycle time** | How long did finished items take from start to completion? | Understand workflow duration and variability |

Never use these metrics to judge **product value** or **individual performance**. Closing many tiny tickets does not mean important user problems were solved.

### 9.2. Example WIP and Throughput Calculation

Suppose at day's end a team has:

| State | Items |
|---|---:|
| Ready (not started) | 9 |
| In Development | 2 |
| Review | 2 |
| Testing | 1 |
| Done | 18 |

If the Definition of Workflow sets WIP from **In Development** to **before Done**, then:

\[
\text{WIP} = 2 + 2 + 1 = 5.
\]

Do not add the nine "Ready" items or 18 "Done" items. If **7 new items reached Done** during the week per completion rules, weekly throughput is **7 items/week**.

**Caution:** A single WIP snapshot is not **time-averaged WIP**; one week's throughput can swing sharply. Avoid inferring long-term patterns from one snapshot.

### 9.3. Example Cycle Time and Work Item Age

Suppose three PBIs finished this week with cycle times of **3, 6, and 9 days**. Sample mean:

\[
\overline{CT} = \frac{3 + 6 + 9}{3} = 6\ \text{days}.
\]

If another PBI remains open at **day 11**, its work item age is **11 days**, with no final cycle time because it is **not yet Done**.

A PBI open for 11 days should be checked for blockers or oversized scope, especially if most past PBIs of the same type finished sooner. Still, never assume the assignee made a mistake purely from item age.

### 9.4. Service Level Expectation (SLE)

An **SLE** is an expectation for item completion time **with a stated probability or likelihood**, grounded in data or explicit assumptions.

Suppose out of **20 completed items of the same type**, **17 finished in 8 days or less** from start to Done. The team can describe what was observed:

> "In this sample, 85% of items finished in at most 8 days."

This can inform an SLE, **not serve as a promise that every PBI finishes in eight days**. A 20-item sample is limited; if work types, Definition of Workflow, or time units change, expectations must be revisited.

Nor does an SLE replace checking work item age: a nine-day open item calls for discussing risks and next steps, not just coloring a card red.

### 9.5. Successful WIP Reduction Requires Multiple Signals

When trialing a new limit, look together at:

- **Cycle time and distribution:** are items finishing faster or with less variance?
- **Throughput:** is Done output maintained or improved?
- **Work item age:** are fewer items lingering too long?
- **WIP and limit breaches:** is the policy applied consistently?
- **Post-release defects and DoD:** was quality cut to close work faster?
- **User outcomes:** does faster delivery generate real product value?
- **Collaboration health:** did stress, context switching, or new bottlenecks increase?

You cannot declare a new limit successful simply because the WIP chart dropped if throughput plunged, defects rose, or users still lack valuable Increments.

## 10. Little's Law: Viewing the Relationship Between WIP, Throughput, and Cycle Time

### 10.1. The Idea

In a system meeting suitable stability conditions, **Little's Law** relates average items in the system, average completion rate, and average time in the system:

\[
\overline{WIP} \approx \lambda \times \overline{CT},
\]

where:

- \(\overline{WIP}\) is **time-averaged WIP** of the same workflow.
- \(\lambda\) is **average completion rate**, e.g., items/week, under stable conditions.
- \(\overline{CT}\) is **average cycle time** in weeks for the same work type and start/finish milestones.

Rewritten:

\[
\overline{CT} \approx \frac{\overline{WIP}}{\lambda}.
\]

This describes workflow behavior in a **stable state under matching conditions**, not a formula guaranteeing that cutting WIP automatically boosts throughput.

### 10.2. Intuitive Example

Suppose a relatively stable workflow has:

- An average of **12 items in progress**.
- An average completion rate of **3 items/week**.

When Little's Law conditions hold adequately:

\[
\overline{CT} \approx \frac{12}{3} = 4\ \text{weeks}.
\]

If the team lowers average WIP to **6**, and **assuming actual throughput stays at 3/week**, the corresponding relationship gives:

\[
\overline{CT} \approx \frac{6}{3} = 2\ \text{weeks}.
\]

**The "constant throughput" assumption is critical**, not an automatic outcome of cutting WIP. If limits are so low that the team frequently lacks ready work or integration stalls, throughput may fall and cycle time will not follow the desired scenario.

### 10.3. When Not to Apply It Mechanically

Be cautious if:

- WIP is taken from a single-day snapshot while throughput is a quarterly average.
- Cycle time starts at coding while WIP includes pre-coding queues.
- Arrival of new work surges and the system is unstable.
- PBIs vary wildly in size or slicing rules keep shifting.
- Many items are cancelled or excluded inconsistently.
- The past week saw major incidents, staffing changes, or unprecedented dependencies.

**Little's Law helps ask good questions about flow**, without guaranteeing single-PBI forecasts or replacing awareness of variability, quality, or product priorities.

## 11. End-to-End Scenario: Team Building Lesson-Progress Persistence

### 11.1. Initial Context

An e-learning team wants to improve learners' ability to start their first lesson and resume without losing progress. The Product Owner prioritizes PBIs: registration, opening lessons, saving progress, handling network errors, and learning status reports.

The team has five Developers working with Testers and operations; members can handle multiple work types. Initial workflow states are "Ready → Development → Review → Testing → Done."

Illustrative recent-week data show:

| Observation | Situation |
|---|---|
| Open WIP | Around 12 PBIs at many points |
| Throughput | Typically 3–5 PBIs/week, variable |
| Waiting points | Review and end-of-cycle testing |
| Work item age | Several PBIs open over 14 days |
| Quality | Progress-saving bugs found late |
| Product outcome | Learners report losing progress after switching devices |

**Team hypothesis:** starting too many items at once congests review and testing, slowing delivery of reliable Increments.

### 11.2. Workflow Definition and Trial Policy

The team agrees:

- **Start:** PBI pulled from Ready into Development.
- **Finish:** integrated and meets DoD, moved to Done.
- **Blocked items:** remain in WIP with label, reason, and next step.
- **Trial limits:** total WIP max **6**, plus Review limit = **2**; levels are practice hypotheses.
- **Pull policy:** pull a new PBI only when total WIP has room and the selected item is clear enough.
- **Urgency rule:** data-loss bugs follow actual impact severity; reprioritizations are transparent and reviewed afterward.

The trial's goal is not forcing every member to hold an individual task, but **completing user flows and catching defects earlier**.

### 11.3. Day One of the Trial: Review Is Full

Suppose:

| Column | Items | Limit |
|---|---:|---:|
| Development | 3 | 3 |
| Review | 2 | 2 |
| Testing | 1 | 2 |
| **Total WIP** | **6** | **6** |

A Developer finishes coding the PBI "Save success notification" and wants a new PBI. Yet Review is full.

The team decides to:

1. Not pull a new PBI merely because one person finished coding.
2. Collaborate on reviewing open PRs and resolving open business questions.
3. Once an older PR passes review, pull it into testing when capacity exists.
4. Integration-test and move one DoD-compliant PBI to Done before taking on more work.

This prevents PR queues from growing indefinitely. If an item cannot advance because specialized expertise is missing, log the blocker clearly and contact the right person.

### 11.4. An Urgent Bug Appears

During the trial, the team finds a case where the UI shows "Saved" even when the backend fails to persist progress, causing learners to lose work. This may represent a **severe quality risk** that should not wait simply because WIP is full.

The team can activate its urgent-priority policy:

- Publicly clarify user impact and bug scope.
- Product Owner and Developers coordinate ordering per accountabilities; incident/security owners join when needed.
- Pause or deprioritize a less urgent PBI instead of adding unlimited work.
- Test the fix, monitor impact, and maintain the DoD.
- Afterward, examine why the bug escaped late and whether WIP policies need adjustment.

**A WIP limit is no reason to delay incident response.** Nor should minor requests be tagged urgent just to bypass limits at whim.

### 11.5. Measuring Results After the Trial

Suppose the team trials this for three weeks; the figures below **are illustrative examples**, not guaranteed outcomes:

| Signal | Before Trial | During Trial | Further Explanation Needed |
|---|---:|---:|---|
| Average WIP | ~12 | ~6 | Were calculation rules and work types kept consistent? |
| Average weekly throughput | 4 | 4 | No rise in Done count yet, nor any drop |
| Average cycle time | ~3 weeks | ~1.5 weeks | Fits stable-flow intuition; small sample needs more verification |
| Items open over 14 days | 4 | 1 | Were any items hidden, cancelled, or reclassified? |
| Severe post-deployment defects | Needs tracking | Needs tracking | Cannot assume lower WIP automatically reduces defects |

The numbers **12/4 = 3 weeks** and **6/4 = 1.5 weeks** are chosen to illustrate Little's Law under stable conditions. Over a **three-week trial**, you cannot claim they represent long-term distributions or proven causal effect. Check window selection, scope shifts, pre-existing open items, and confounding factors.

### 11.6. Next Decisions

If work item age and cycle time drop, throughput holds steady, quality does not degrade, and collaboration improves, there is basis to **continue trialing WIP = 6** and gather longer-term data.

If total WIP drops yet throughput also drops sharply due to missing review skills or an exclusive test environment, address the **real bottleneck** rather than just lowering the limit further.

If urgent items repeatedly breach policy, investigate incident root causes and operational capacity allocation. The end goal is **user value and dependable flow**, not preserving the number 6 at all costs.

## 12. WIP Limits Combined with Scrum and XP

### 12.1. Kanban Does Not Require Replacing Scrum

Scrum provides **Product Goal, Sprint Goal, Increment, and inspect-and-adapt loops**. Kanban helps define workflow and control WIP while building the Increment.

A Scrum Team can apply WIP limits to the Sprint Backlog to:

- Avoid taking too much work into progress at once.
- See blockers affecting the Sprint Goal.
- Bring PBIs to Definition of Done earlier.
- Support forecasting using throughput, cycle time, and work item age.
- Discuss improvements during the Sprint Retrospective.

**Note:** The Scrum Guide does not require Scrum Teams to use a Kanban board, WIP limits, or story points. WIP limits are a **complementary practice**, while the Sprint Goal and DoD remain protected.

### 12.2. The Sprint Backlog Is Not Frozen

If WIP limits reveal that open PBIs are oversized or testing is congested, Developers can adjust how they work, replan, and negotiate scope with the Product Owner when needed.

Never invoke a WIP limit to declare: "We hit the limit, so forget the Sprint Goal." The policy exists to improve the chance of achieving the goal with quality, not replace product decisions.

### 12.3. XP Practices That Help Finish Work

**Extreme Programming (XP)** offers technical practices that reduce wait times and rework:

| Pain Point Under High WIP | Supporting Practice | Expected Benefit |
|---|---|---|
| PRs wait long for review | Pair programming, early review on small changes | Catch misunderstandings and bugs early |
| End-of-cycle integration crunch | Continuous Integration | Reduce merge conflicts and late technical feedback |
| Regression testing becomes a bottleneck | Automated testing / TDD when appropriate | Verify repeatable behavior faster |
| PBIs hard to slice due to coupled code | Disciplined refactoring | Lower change cost and enable vertical slices |
| Only one person knows a critical module | Pairing, knowledge sharing | Reduce single-person skill dependency |

Never treat XP techniques as shortcuts around quality to inflate throughput. These practices help **build trustworthy Increments**, ensuring cards moved to Done represent real working software.

## 13. Common Pitfalls When Applying WIP Limits

| Pitfall | Consequence | Correction |
|---|---|---|
| "Each person works only one ticket, so system WIP equals headcount." | Ignores waiting in review/test, blockers, and dependencies | Define workflow and count started-not-Done items |
| "With column limits, total WIP is surely low." | Sum across multiple columns still holds too much unfinished work | Consider system-wide limits too |
| "When my column is full, open work in the prior column." | Queues and context switching grow | Prioritize helping finish open work |
| "Blocked items don't count in WIP." | Hides unfinished work, creates falsely rosy status | Keep blocked in WIP and maintain unblocking policies |
| "To lower WIP, move tickets to On Hold off the board." | Data stop reflecting reality | State explicit cancellation/hold policies and effects |
| "Lower WIP limit is always better." | Skill starvation, idle steps, throughput can drop | Trial limits against real data and constraints |
| "Hitting the limit means everyone sits idle." | Wastes opportunities to collaborate and clear blockers | Swarming, review, testing, clarifying dependencies |
| "Urgent work needs no policy." | Everything gets marked urgent; WIP breaks repeatedly | Define criteria, decision authority, swapped work, and post-review |
| "Completing more tickets equals more value." | Counts output instead of outcomes | Tie PBIs to product goals and user feedback |
| "Lowering WIP guarantees proportional cycle time reduction." | Misapplies Little's Law when throughput or work types change | Note stability assumptions; measure real throughput and variance |
| "Low WIP is an individual productivity KPI." | Encourages hiding work or avoiding collaboration | Use WIP to improve the system and quality |
| "All states must share the same limit." | Ignores workflow characteristics and bottlenecks | Set policies matching real flow |
| "Kanban is just a three-column board." | Lacks pull policies or flow measurement; hard to improve | Define workflow, control WIP, manage and improve flow |
| "To meet a deadline, call coding-done Done." | Fake throughput; defects pushed onto users | Uphold DoD and transition standards |

## 14. WIP Limit Adoption Checklist

### Before Starting

1. **Goal:** which workflow or product-value problem needs improvement?
2. **Scope:** where are the workflow start and finish points?
3. **Work types:** are counted items sufficiently comparable?
4. **States:** does each column have clear entry/exit rules?
5. **Done:** does completion honor the applicable Definition of Done?
6. **Baseline:** do we know current WIP, throughput, cycle time, and congestion points?

### During Operation

7. **Limits:** does the team know total WIP and limited states?
8. **Pull:** when WIP is full, does finishing old work precede pulling new work?
9. **Blocked:** do blocked items stay visible with clear next steps?
10. **Quality:** does the team avoid pushing unready work to the next state?
11. **Exceptions:** do urgent items have clear criteria, ownership, trade-offs, and logs?
12. **Collaboration:** can people help at congested spots without violating permissions/expertise?

### When Evaluating

13. **Flow:** how did average WIP, cycle time distribution, and work item age shift?
14. **Completion capability:** was throughput maintained or improved?
15. **User outcomes:** were Increments delivered sooner and more usefully?
16. **Risks:** did defects, context switching, overload, or new dependencies rise?
17. **Next decision:** keep, adjust limits, change pull policy, or tackle root bottlenecks?

Do not use this checklist as mandatory audit paperwork for every PBI; treat it as questions for **purposeful inspection and adaptation**.

## 15. Practice Exercises

### Exercise 1 — Counting WIP and Pull Decisions

A team has the workflow: **Ready → Dev → Review → Test → Done**. Policy: Dev max 3, Review max 2, Test max 2, **total WIP max 5**. Current counts:

| State | Items |
|---|---:|
| Ready | 8 |
| Dev | 2 |
| Review | 2 |
| Test | 1 |
| Done | 14 |

**Tasks:**

1. Calculate current WIP.
2. May the team start another PBI from Ready? Why or why not?
3. If one PBI moves from Review to Test, is there room to pull new work yet?
4. If one PBI in Test reaches Done, how does WIP change?

**Hint:** WIP = **2 + 2 + 1 = 5**, equal to the total cap. Moving between WIP states does not reduce the total; room opens only when an item finishes or another valid policy executes.

### Exercise 2 — Handling Blocked Work

PBI "Sync learning progress" has been active for 12 days while waiting for a partner test environment. A Developer suggests moving it to an "On Hold" column outside WIP so three new features can be opened.

**Tasks:** explain why that distorts data, propose info to log on the blocker, and suggest two appropriate risk-reduction actions.

**Hint:** If the item is unfinished and stays in the workflow, it remains WIP. Clarify partner contacts, test contracts via verified mocks, reprioritize with the Product Owner, or formally stop work with an explicit rationale.

### Exercise 3 — Little's Law

A hypothetical stable workflow has **average WIP = 10 PBIs** and **average throughput = 2 PBIs/week**.

1. Calculate average cycle time via Little's Law.
2. If average WIP drops to 6 while throughput remains 2/week, what is the corresponding cycle time?
3. Name three reasons this result cannot be treated as a delivery promise for a specific PBI.
4. Explain why lowering WIP might fail to preserve throughput.

**Hint:** 10/2 = **5 weeks**; 6/2 = **3 weeks** if stability and throughput hold. Heterogeneous items, dependencies, capacity shifts, and variability are crucial factors.

### Exercise 4 — Designing WIP Limits Around a Bottleneck

A six-person team sees most work stalling in code review. Observation shows 30 backlog items, **9 open items**, including **5 waiting for review**. A manager proposes "each Developer may start at most three items at once."

**Tasks:** explain why that proposal can increase WIP, propose a trial limit for the whole flow and for Review, plus three evaluation metrics.

**Hint:** Allowing three per person lets total unfinished work surge. Discuss a system-wide limit lower than current levels along with ways to finish reviews; measure cycle time, work item age, and throughput.

### Exercise 5 — Urgent Exception

While WIP is full, the team discovers a payment bug capable of creating duplicate transactions. Meanwhile, business asks to add a new icon "before this afternoon."

**Tasks:** classify both requests by risk, describe how to invoke the urgent policy, identify what may need pausing, and explain how to avoid lowering DoD.

**Hint:** Duplicate-transaction risk normally warrants incident-policy response; an icon request does not become urgent simply because a requester wants a quick turnaround.

### Exercise 6 — Reading Post-Trial Metrics

The team trials lowering total WIP from 10 to 6. After two weeks, throughput drops from 5 to 3 PBIs/week, while average cycle time of a few completed PBIs appears lower.

**Tasks:** is there enough evidence to declare the new policy a success? What must be checked regarding item types, blockers, dependencies, sample size, Definition of Done, and defects?

**Hint:** Not enough. Completed PBIs may be small ones while harder ones remain open; lower throughput may signal overly tight limits or unexpected risks. Inspect cycle time distribution, work item age, and quality together.

### Exercise 7 — Writing a Definition of Workflow for Your Team

Fill in the template:

~~~text
Work types to manage:
Product Goal or workflow problem to improve:
Start point:
Finish point / Done criteria:
States:
Current WIP and longest waiting point:
Total WIP limit and state limits (if any):
Pull rules for new work:
Policy when columns are full:
Blocked item policy:
Urgent work policy:
Throughput / cycle time / work item age to measure:
SLE if sufficient data exist:
Quality signals and user outcomes:
Policy review cadence:
Criteria to keep or change limits:
~~~

**Self-Check:** If a new member joins the team, can they tell **when a PBI may be started, what to do when no room exists, and when work is truly Done** without asking around?

## 16. Summary

Controlling work in progress with WIP limits is how Kanban helps teams **optimize value flow rather than maximize how many items each person holds**.

Key points to remember:

1. **WIP is started-but-unfinished work**, defined by transparent workflow start/finish points.
2. **A WIP limit is a pull policy**, not just a column-header number. Know what to do when full, blocked, or facing urgent work.
3. **Finishing before starting more** cuts context switching and exposes bottlenecks; yet limits must fit context rather than always being as low as possible.
4. **Definition of Workflow** clarifies work types, states, WIP controls, policies, and SLE. Without shared definitions, counts are unreliable.
5. **Four core metrics** — WIP, throughput, work item age, cycle time — support inspection and improvement; they do not directly measure user value or individual productivity.
6. **Little's Law** explains WIP–throughput–cycle-time relationships under stable conditions; lowering WIP does not guarantee constant throughput.
7. **Scrum and XP complement Kanban**: Scrum keeps goals and feedback loops, Kanban manages flow, and XP supports early integration and testing to meet DoD.
8. **Test, measure, and tune** policies against quality and product outcomes. A good WIP limit helps deliver small, trustworthy slices to users sooner.

> **Guiding Question:** "When new work appears, does the team need someone to **start**, or do we need to **finish** what is already open so users get value sooner?"

### References

- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, controlling WIP, pull, SLE, and the four flow metrics.
- [The Scrum Guide](https://scrumguides.org/scrum-guide.html) — Product Goal, Sprint Goal, Sprint Backlog, Increment, Definition of Done, and inspection/adaptation.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html) — early delivery of valuable software, collaboration, adaptation, and sustainable pace.
- [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — continuous integration, testing, refactoring, and technical collaboration for quality software.

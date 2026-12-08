# Kanban and the Goal of Optimizing Value Flow

> **Chapter:** Kanban  
> **Module:** **AGILE_DEVELOPMENT** — understand Agile values and principles to develop software adaptively through early feedback, incremental product delivery, and continuous improvement; practice user stories, backlog, Scrum, Kanban, XP, and workflow measurement to choose an appropriate collaboration approach.

A team can have a very neat Kanban board with three columns **To do – Doing – Done**, yet customers still wait three weeks for a small change. The problem is not that the team lacks a board: five items are waiting for review at the same time, the test environment is repeatedly blocked, many things are started, and very few are finished. Everyone appears busy, while **value has not reached users**.

**Kanban** helps a team see and improve **the flow of work items through a defined workflow**. Instead of maximizing how much work everyone has in progress, the team seeks to **deliver value continuously, predictably, and sustainably**, reducing waiting and surfacing impediments early. A visual board is only one tool; Kanban works when the team jointly defines the workflow, controls work in progress (*WIP*), manages items in the flow, and adjusts the process using evidence.

This article explains concepts from **The Kanban Guide**, connects familiar practices from the **Kanban Method**, and provides software development examples. Numeric values, WIP limits, policies, and meeting cadences used in the examples are illustrative only; they are not mandatory configurations for every team.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain **value flow** and distinguish optimizing workflow from keeping every individual busy.
2. Build a clear **Definition of Workflow**: work items, start/finish points, states, policies, WIP control, and service level expectations.
3. Describe the **pull** mechanism and WIP limits, and handle blocked or urgent items transparently.
4. Calculate and interpret **WIP, throughput, cycle time, and work item age**, distinguishing them from lead time, wait time, and product outcomes.
5. Use visual boards and data to identify bottlenecks, design improvement experiments, and inspect results.
6. Connect Kanban with backlogs, user stories, Scrum, XP, and ways to gather feedback and deliver software incrementally.

## 2. What Does Optimizing Value Flow Actually Mean?

### 2.1. Value Is Formed Only When a Need Is Solved

Consider a request in a scheduling system: "Customers need to reschedule an appointment without calling the call center."

- Users express a need.
- Product people determine rules and priority order.
- Developers implement, review, and test.
- The software is released to target users.
- Users successfully reschedule appointments; the team observes impact and reliability.

A **value stream (the chain of activities that creates and delivers value)** includes both useful steps and the waiting time between steps. Looking only at coding hours, a team might miss a user story that takes two days to code but waits another ten days for approval, review, and release.

In Kanban, **flow** describes how items move through a specific workflow. The team must choose workflow boundaries that reflect what it wants to improve. If "Done" only means "code merged," the team must acknowledge that its metrics measure **flow to merge**, not the time until customers receive value. To optimize time to users, the team must measure all the way from request to actual release or usage.

### 2.2. Four Complementary Perspectives

| Perspective | Question | Practical Signals |
| --- | --- | --- |
| **Effectiveness (value creation)** | Are we working on the right problem and meeting the need? | Task completion rate, feature usage, customer feedback. |
| **Flow efficiency** | How long does work sit waiting compared to being actively worked on? | Time waiting for review, waiting for testing, waiting for access. |
| **Predictability** | Can we reasonably state when an item will finish? | Cycle time distribution, work item age, Service Level Expectation (SLE). |
| **Sustainability / quality** | Are we delivering fast by shifting risk into the future? | Regression defects, incidents, overtime, operational stability. |

**Do not equate "fast flow" with "high value."** A team can close useless tickets very quickly. Conversely, a team that chooses the right problem but leaves work sitting in long queues will deliver value slowly. Kanban must be used alongside needs discovery, product direction, and quality standards.

### 2.3. System Optimization Differs from Individual Busyness Optimization

Suppose a five-person team takes three items per person to prove everyone is always busy. When review is needed, everyone is writing code; as a result, the review queue grows and everything accumulates waiting time. A policy to "help finish work close to Done before pulling new work" can reduce WIP and cycle time, even though some individuals do not always have their own ticket in Doing.

Kanban prioritizes **the flow of items across the whole system** over maximizing local utilization. A full column, a busy individual, or many open cards **is not the end goal**.

## 3. Distinguishing a Kanban Board, a Kanban System, and the Kanban Method

| Concept | Explanation | Common Confusion |
| --- | --- | --- |
| **Kanban board** | A way to display work states, limits, and blockers. | Having a board does not mean flow is managed well. |
| **Kanban system** | A defined workflow where items move through states under policies, WIP is controlled, and metrics support improvement. | It is more than dragging cards from left to right. |
| **Kanban Method** | An evolutionary approach to improving services and managing change gradually based on current reality, value flow, policies, and feedback. | It does not require reorganizing the entire company immediately. |
| **Scrum with Kanban** | A Scrum Team uses visualization, WIP, pull, and flow metrics to improve effectiveness within the Scrum framework. | It does not replace the Sprint Goal, accountabilities, or Scrum events with a board. |

Different Kanban guides may organize practices using slightly different terminology. **The Kanban Guide** emphasizes **defining and visualizing a workflow, actively managing items in a workflow, and improving the workflow**. The Kanban Method is often described through practices such as **visualization, limiting WIP, managing flow, making policies explicit, using feedback loops, and improving collaboratively**. Both formulations aim to make workflow observable and improvable.

## 4. Start by Seeing the Real Workflow

A team's real flow is usually more complex than three columns: requests arrive, get clarified, wait for prioritization, are developed, undergo code review, are tested, wait for a release environment, and finally reach users.

**Example workflow for a scheduling service:**

~~~text
Request -> Clarify -> Ready | In Development -> Review -> Testing -> Delivered
                            ^                                      ^
                      WIP start point                        WIP end point
~~~

In this example, the moment the team **pulls an item into In Development** is the start point for measuring cycle time; **Delivered** is the finish point. States before the start point can be used to measure a broader lead time. This rule must be understood the same way by the whole team.

There is no need to copy the exact diagram into every team. Teams doing production support, new product development, or legal work have different states. If a board only uses "Doing" without showing time spent waiting for review, it is hard to identify bottlenecks.

### 4.1. Definition of Workflow (DoW): More Than Column Names

A **Definition of Workflow** should clarify:

1. **Types of work items** tracked: user stories, defects, infrastructure changes, timeboxed discovery…
2. **Start and finish points** of the workflow: when is an item considered started or finished?
3. **Internal states** and how items transition between states.
4. **How WIP is controlled**, such as limits per column, per group of states, or across the whole workflow.
5. **Explicit policies** for pulling work, finishing, blocked items, prioritization, and exceptions.
6. **Service Level Expectation (SLE)** to express expected completion time; if historical data is insufficient, the team explicitly marks the initial expectation as an assumption to calibrate.

These elements must be **observable and usable**, not buried in a rarely opened document. You can start simple and adjust when the workflow fails to reflect real work.

### 4.2. Example Definition of Workflow for a Small Team

| Element | Illustrative Definition |
| --- | --- |
| **Work items** | A user story slice, bug, or technical change with a defined outcome. |
| **Started** | An item is pulled from Ready into In Development. |
| **Finished** | Behavior meets quality standards and has been delivered under product policy. |
| **States** | In Development → Review → Testing/Deployment → Delivered. |
| **WIP** | Maximum of 3 items in In Development, 2 in Review, 2 in Testing; review system-wide limits when needed. |
| **Pull policy** | Pull only when capacity is available under the WIP limit and the item is clear enough; prioritize finishing the oldest item if at risk. |
| **Blocked** | Show the reason and collaborator; still counts toward WIP while unfinished unless workflow policy explicitly defines and manages it separately. |
| **Completion criteria** | Verified result, relevant tests passing, no security violations, and delivered per the defined Done boundary. |
| **SLE** | For example, an expectation of "85% of items finished in 8 days or less" once historical data is suitable; re-check against data. |

Limits of **3, 2, 2** are not standard Kanban constants. A WIP limit is a **policy to create a signal of overload**; consider skills, item sizing, dependencies, and service type. Do not keep changing the numbers just so the board never shows overload.

### 4.3. Make "Waiting" and "Blocked" Visible

An item might sit in Review for four days because the person authorized to approve is on vacation. If the card stays in "In Development," the team easily assumes coding is slow.

You can use:

- Subcolumns or states such as **Waiting for Review**, **Waiting for Environment**, or **Waiting on Partner** when they are meaningful states.
- A **blocked indicator** with the reason, start date of the block, and unblocking action.
- Clear rules on **who helps when blocked**, when to collaborate with another team, and who decides reprioritization.
- Alerts based on **work item age** to spot work that is dragging on, rather than waiting until it is already overdue to react.

**Do not hide blocked work by moving cards to Done or off the board.** Still-existing work consumes forecasting capacity and undermines reliable delivery. If an item is truly cancelled, record the reason and separate it from completion metrics under consistent measurement rules.

## 5. Pull and WIP Limits: Finish Before Starting More

### 5.1. How Does Push Differ from Pull?

**Push:** Whenever a new request arrives or someone has free time, more work is assigned immediately even if downstream states are full.

**Pull:** A person or team with available capacity and meeting workflow conditions **actively pulls** an appropriately prioritized item from a queue; before pulling, they inspect the state of current work, WIP limits, and policies.

For example, the Review column has a limit of two items. If two items are already there, Developers should not automatically start another feature to "keep busy." They can help review, pair with the person handling an item, reduce dependencies, or clear blockers to move an item to Done.

### 5.2. Why Does High WIP Lengthen Time to Value?

When too many items are started:

- Each item receives less continuous attention.
- Context switching and queues grow.
- Integration defects may surface only after many branches sit open for a long time.
- Stakeholders cannot easily tell which item will finish first.
- A new incident more easily delays all open items at once.

**Limiting WIP** does not make problems vanish on their own. It makes overload **visible**, forcing the team to question priorities, waiting points, and capacity. If WIP is high because a partner is slow to approve, the team must address that dependency rather than just moving cards.

### 5.3. Example of Changing Habits

Before pull:

~~~text
Day 1: Start A, B, C.
Day 2: A waits for review; open D, E.
Day 3: B waits for test; open F.
Day 4: Six items in progress, none actually Done.
~~~

After agreeing on limits and policies:

~~~text
Day 1: Pull A, B.
Day 2: A is ready for review; Developers help complete A's review.
Day 3: A meets standards and finishes; only when capacity opens is C pulled.
Day 4: B is tested; the team addresses blockers before pulling D.
~~~

Do not misread this example as "Kanban only allows working sequentially on one item." Teams can work in parallel within reasonable bounds. The goal is to **keep work in progress at the right level for healthy flow**, not to force unnecessary waiting.

### 5.4. When to Exceed a WIP Limit?

An incident affecting data security may require immediate response. Yet if the team raises the WIP limit every time someone asks for another feature, the limit stops working.

Establish an **exception policy**:

1. Verifiable urgency criteria: impact severity, obligations, and deadlines.
2. Who has authority to trigger it and who coordinates?
3. Which work is paused, and what is the impact on forecasts?
4. When does the exception end and normal flow resume?
5. Will the team review why the urgent work appeared?

Every genuine exception should have a **reason and a review point**. An urgent path may bypass parts of the standard flow, but its capacity cost and impact on other work must remain visible.

## 6. Optimizing Flow Does Not Mean All Work Has Equal Priority

A software system typically involves new features, bugs, technical debt, and discovery. These differ in the consequence of delay, yet they still compete for **the same real capacity**.

### 6.1. Clarify Ordering and Pull Criteria

When space opens to pull new work, the team needs to know:

- Which item creates value and serves the product goal?
- Which item carries high **cost of delay**, a fixed date, or major risk?
- Which item is clear enough, testable, and free of entry blockers?
- Can the item be sliced smaller to get earlier feedback?
- If we choose this item, **what else will wait**?

Kanban does not decide product strategy on its own. The Product Owner or product accountable person still clarifies value and backlog order; the technical team provides sizing, risks, dependencies, and quality inputs.

### 6.2. Classes of Service: When Separate Policies Are Needed

Some teams use **classes of service** to design handling rules:

| Illustrative Class | When Applied | Management Approach |
| --- | --- | --- |
| **Standard** | Most features, regular bugs, and technical improvements. | Pulled according to agreed order and WIP limits. |
| **Expedite** | Severe incident with immediate ongoing impact. | Special priority path with authorization, transparent impact, and end condition. |
| **Fixed date** | API deprecation or obligation required before a specific date. | Manage deadline and risk early rather than marking it urgent at the last minute. |
| **Timeboxed discovery** | Major uncertainty needing clarity before committing to a solution. | Timeboxed item with clear questions, stop criteria, and decision to support. |

These are **optional policy choices**, not four mandatory states or roles in Kanban. If 80% of items become expedite, the team must examine its criteria and root causes of urgency; an always-full expedite lane is no longer fast.

### 6.3. Technical Debt Also Affects Value Flow

For example, every time the booking flow changes, the team must edit the same rule across three services and spend two days on manual testing. Refactoring combined with automated tests can reduce latency and regression defects for many future changes. When framed in terms of **waiting cost, risk, modifiability, and verified outcomes**, the person accountable for prioritization can compare it fairly against a new feature.

Conversely, "rewrite it to make it clean" without stating current or near-term impact has little basis to outrank an urgent customer need.

## 7. Four Core Flow Metrics

Measurement helps the team **make workflow improvement decisions**, not rank coders. These metrics require consistent start/finish points and item slicing before comparisons are made.

| Metric | Practical Definition | Question It Answers |
| --- | --- | --- |
| **WIP — Work in Progress** | Number of items started but not yet at the workflow finish point at observation time. | How much unfinished work is the system holding? |
| **Throughput** | Number of items completed in a time period under the same Done definition. | How many items does the system finish per week/month? |
| **Cycle time** | Actual elapsed time from workflow start to finish of a **completed** item. | How long do items typically take to move through the flow? |
| **Work item age** | Elapsed time from start until **now** for an **unfinished** item. | Which items are aging and at risk of exceeding expectations? |

In a real system, **cycle time and work item age are two sides of the same flow definition**: one is for finished work, the other for work still in progress. You cannot take the average of finished items to claim a blocked item will finish on schedule by itself.

### 7.1. Distinguishing Lead Time from Cycle Time

The term **lead time** can be used differently across organizations. A useful distinction:

- **Request lead time:** From when a customer submits a request until the customer receives the result.
- **Team workflow cycle time:** From when an item is pulled into In Development until it crosses the defined Done point.

Example:

~~~text
Day 1: Customer submits request
Day 4: Request is clear enough, enters Ready
Day 7: Developers pull into In Development   <- cycle time starts
Day 9: Coding complete
Day 13: Review and testing complete
Day 14: Released                              <- cycle time ends
~~~

Under an elapsed-time convention between date milestones, **cycle time is 7 days** (Day 7 to Day 14), while **request lead time is 13 days** (Day 1 to Day 14). If counting inclusive calendar days, the count differs; the team must agree on the calculation method, time zone, and day conventions before publishing numbers.

**Important:** If a team defines Done at "code merge" instead of "release," cycle time changes. You cannot compare two teams using different boundaries and conclude which team performs better.

### 7.2. Work Item Age Is an Early-Action Signal

An item sitting in Review for six days has an age of six days from its start point; if the team's SLE policy normally expects most items to finish within eight days, now is the time to check whether the item is blocked or neglected.

**Questions for a flow review:**

- Which item is oldest and why has it not finished?
- Is it waiting for access, a business decision, or a reviewer?
- Is slicing needed, and would it still preserve the item's value?
- Should we prioritize finishing it, help clear the blocker, or consider stopping work that is no longer valuable?

Work item age increases over time until the item finishes or is handled under an explicit cancellation policy. Never "reset the start date" to make metrics look prettier.

### 7.3. Throughput Does Not Measure Value or Individual Productivity

If one week finishes eight tiny tickets and the next week finishes two complex, high-impact items, **you cannot look only at 8 and 2 to conclude the first week was better**. You must examine item slicing, quality, outcomes, and dependencies. Throughput is especially helpful for forecasting when items of the same type have relatively consistent sizes.

### 7.4. Illustrative Data for One Week

| ID | Started | Finished | Cycle time in elapsed days |
| --- | --- | --- | ---: |
| A — Fix schedule confirmation | Monday last week | Thursday last week | 3 |
| B — Add retry tests | Tuesday last week | Friday last week | 3 |
| C — Update confirmation text | Wednesday last week | Monday this week | 5 |
| D — Fix display bug | Friday last week | Tuesday this week | 4 |

All dates and results in the table **are hypothetical**. If C and D finished this week, **this week's throughput is two items** according to the table. To examine a full cycle time distribution, the team needs more completed items and a consistent item definition.

For item **E still in progress**, there is no final cycle time; the team tracks E's **work item age** to spot delay risk. Do not exclude E from discussion simply because it has not contributed to throughput yet.

## 8. Service Level Expectation (SLE): Forecasting with Uncertainty

An **SLE** is an expectation of **how long an item takes to pass through the workflow**, usually expressed as a **time duration and a percentage**. Example:

> "Based on appropriate historical data, we expect **85% of standard items** to finish in **8 calendar days or less**, from when work starts to the defined Done point."

An SLE differs from a promise that "every item will definitely finish in eight days." When grounded in trustworthy history, an SLE helps the team **communicate confidence levels** and **spot aging items**. Without data yet, a team may start with an assumed SLE for learning, clearly labeling it an **initial assumption** to calibrate as observations accumulate.

### 8.1. Example of Forming an SLE from Data

Suppose 20 relatively similar items recently finished, of which **17 items had a cycle time of 8 days or less**.

The observed proportion is:

\[
\frac{17}{20}\times100\%=85\%
\]

From these data, the team may **trial** an SLE of "85% within 8 days" and review it in subsequent weeks. **A sample of 20 is small** and may not be representative when staffing, work types, or dependencies shift. An observed 85% rate does not prove the true probability is always 85%, nor does it replace formal contractual service-level obligations.

### 8.2. SLE Differs from SLA

| Concept | Meaning |
| --- | --- |
| **SLE — Service Level Expectation** | A forecast expectation for the flow of a work item type under the workflow definition, used for management and communication. |
| **SLA — Service Level Agreement** | An agreed service-level commitment that may carry contractual obligations or consequences if missed. |
| **SLO — Service Level Objective** | A service-level target often used in reliability operations; not automatically a contractual commitment. |

Do not copy an internal SLE into a contract and call it an SLA without redefining definitions, legal impact, work types, exceptions, and measurement rules. Conversely, when a mandatory SLA exists, the team must design the workflow to actively manage breach risk.

### 8.3. Using the SLE to Prioritize Work in Progress

If the SLE expects most standard items to finish within eight days and one item reaches age seven days, the team should ask why. A pragmatic policy is to inspect the **oldest** items before pulling new work—though this does not mean ignoring a critical security incident to protect an SLE number. Prioritization still depends on value, risk, policy, and urgency.

## 9. From Data to Workflow Insight

Flow metrics are valuable when they explain **what is happening in the workflow** and help the team choose actions. A single metric is rarely enough.

### 9.1. Relationship Under Little's Law and Conditions of Use

In a **sufficiently stable** flow system with consistent measurement boundaries and appropriate assumptions, Little's Law relates average work in progress, average completion rate, and average time in the system:

\[
\text{Average WIP} = \text{Average Throughput} \times \text{Average Cycle Time}
\]

Therefore:

\[
\text{Average Cycle Time} \approx
\frac{\text{Average WIP}}{\text{Average Throughput}}
\]

**Illustrative example:** A stable workflow has an average WIP of **8 items** and an average throughput of **4 items/week**. When measurement boundaries and applicability conditions are consistent, average time in the workflow is approximately **2 weeks/item**.

If throughput remains around 4 items/week and average WIP drops to **5 items** under similar conditions, the calculation yields an average time of roughly **1.25 weeks**. This illustrates why reducing concurrent work can improve time to value without necessarily increasing work hours.

**Do not over-interpret:**

- This is a relationship between **long-run averages in a sufficiently stable state**, not a formula promising a completion date for an individual ticket.
- If work keeps piling up, backlog composition shifts sharply, item types change, or items are measured across inconsistent boundaries, simple inferences can fail.
- Reducing WIP by hiding or cancelling work without proper recording **is not flow improvement**.
- To evaluate completion time reliability, inspect the **cycle time distribution**, not only the average.

### 9.2. When WIP Rises Without Throughput Rising

Suppose over four weeks a team observes:

| Week | End-of-week WIP | Weekly Throughput | Team Notes |
| --- | ---: | ---: | --- |
| 1 | 7 | 4 | Review is relatively steady. |
| 2 | 9 | 4 | Three items begin waiting for review. |
| 3 | 11 | 3 | Key reviewer is busy supporting production. |
| 4 | 13 | 4 | Many new items opened; review queue grows. |

These numbers are **hypothetical** but illustrate a warning sign: **work inside the system expands while completed output does not improve**. The team should check waiting time by state, oldest items, review capacity, item slicing, and pull policies.

Do not rush to conclude "Developers need to code faster." If the bottleneck is review or the test environment, speeding up development may only create longer queues.

### 9.3. Cumulative Flow Diagram (CFD) for Seeing Accumulated Flow

A **Cumulative Flow Diagram** plots cumulative counts of items across workflow states over time. By inspecting bands representing WIP, bulges, and line slopes, the team can ask:

- Is WIP growing or stable?
- Is one state accumulating more and more items?
- Did the arrival rate into the system exceed the completion rate during a period?
- Did a pull-policy change reduce queues afterward?

A CFD does not explain root causes by itself; it highlights **patterns worth investigating**. If classification or measurement rules change unrecorded, the chart can create the illusion of a bottleneck when only definitions changed.

### 9.4. Scatterplot and Work Item Aging Chart

- **Cycle time scatterplot:** Each dot is a completed item plotted by completion date and elapsed time from start to finish. Reveals dispersion, outliers, and trends.
- **Work item aging chart:** Shows the age of unfinished items, often grouped by current state. Useful for picking items that need help **today**, instead of waiting for post-mortem analysis after tickets close.
- **Time-in-state chart:** Helps identify whether review, testing, approval wait, or release wait consumes most of the time.

A long cycle time for an item may signal dependencies, oversized scope, or high risk. Do not assume "someone worked slowly" without checking context.

### 9.5. Flow Efficiency and Its Limits

One way to express **flow efficiency** is:

\[
\text{Flow efficiency} =
\frac{\text{Active processing time on the item}}
{\text{Total time the item spends in the flow}}
\times 100\%
\]

If an item needs 12 hours of active work but stays in the workflow for 60 working hours using the same unit, flow efficiency under that model is **20%**. That suggests waiting time deserves attention.

However, separating "active" from "waiting" time is not always straightforward: some activities such as automated testing, intentional waiting for data, or risk controls are necessary. **Flow efficiency is not an individual productivity ratio**. Do not use it to pressure people into logging "busy" hours or skipping vital quality checks.

## 10. Feedback Loops: Managing Flow Is Continuous

A workflow improves only when participants **inspect data, discuss impediments, and adapt policies**. Kanban does not force every team into the same fixed set of meetings, yet an appropriate cadence prevents work from being forgotten.

### 10.1. Types of Cadences a Team Can Design

| Purpose | Useful Questions | Illustrative Cadence |
| --- | --- | --- |
| **Daily flow review** | Which item is oldest? Is review or testing blocked? Can we help finish before pulling new work? | 10–15 minutes each workday if helpful. |
| **Replenishment** | Capacity is opening—which item should be pulled next? Is it clear, valuable, and policy-compliant? | When queues need refilling; periodic or signal-based. |
| **Service delivery review** | Is the SLE still accurate? Which work types frequently exceed expectations and why? | Weekly or periodically with sufficient data. |
| **Delivery / customer review** | What value did users receive, and what risks or feedback require reprioritization? | Aligned with release and product feedback cadence. |
| **Workflow improvement** | Which policy causes waiting? What experiment reduces workflow cost while preserving quality? | When evidence suffices or at periodic improvement reviews. |

Frequencies in the table are **examples**, not mandatory rituals. Every conversation needs a purpose and an outcome. If a meeting merely reads card titles without driving decisions, improve how the board is used.

### 10.2. Walk the Board from Near Done Toward Start

One way to use a Kanban board in a flow review is **walking right to left**:

1. Are any items waiting for testing or release to reach Done?
2. Is Review full? Who can help finish items there?
3. What is blocked, how long has it waited, and who can unblock it?
4. Which items are aging beyond expectations?
5. Only when capacity and policies allow, which new item should be pulled?

No rule **forces** every team to follow this order, yet it counters the reflex to start new work before finishing value already invested in.

### 10.3. Policies Must Be Explicit and Reviewed

Example pull policy:

~~~text
WHEN CAPACITY OPENS IN "IN DEVELOPMENT":
  1. Check items near Done and blocked items needing help.
  2. If we can help finish an item already in progress, prioritize that.
  3. Otherwise, select the highest-priority item in "Ready".
  4. Verify the item has clear acceptance criteria, dependencies, and collaborators.
  5. Pull the item into the workflow and record the start timestamp.
~~~

Example blocked policy:

~~~text
WHEN BLOCKED:
  - Mark as blocked, state the reason and discovery timestamp.
  - Identify who can help or make the next decision.
  - Keep work item age reflecting true elapsed time.
  - Review at the next flow check.
  - Do not open unlimited new work to hide waiting time.
~~~

Policies should be **clear enough for team members to act consistently**, yet simple enough to adjust when data arrive. Do not build a heavy approval bureaucracy just to move a card between columns.

## 11. Workflow Improvement: From Bottleneck to Experiment

An improvement cycle can have six steps:

1. **Observe signals:** rising WIP, long cycle time, aging items, or volatile throughput.
2. **Identify area to inspect:** review, testing, environment, dependencies, or oversized items?
3. **Form a hypothesis:** "If we assist with reviews before pulling new work, review wait time will drop."
4. **Design a small experiment:** specific policy, trial duration, participants, and guardrail metrics.
5. **Execute and measure:** keep pre/post definitions identical, note shifts in work types and capacity.
6. **Review and decide:** keep, tune, or drop the policy; record remaining risks.

~~~mermaid
flowchart LR
    A["Inspect flow: WIP, age, cycle time, throughput"] --> B["Select a bottleneck worth addressing"]
    B --> C["Improvement hypothesis and trial policy"]
    C --> D["Small experiment, protect quality"]
    D --> E["Measure data and feedback"]
    E --> F{"Meaningful improvement?"}
    F -->|Yes| G["Keep and standardize policy"]
    F -->|Unclear or no| H["Adjust / try another approach"]
    G --> A
    H --> A
~~~

### 11.1. Example Experiment to Reduce Review Congestion

**Observation:** Over four weeks, the Review column often held 5–7 items, stretching cycle time for many items while Developers kept starting new stories.

**Hypothesis:** Multitasking and lack of review prioritization increase the queue.

**Illustrative two-week experiment:**

- Limit Review to **two items**, with clear exception rules.
- Before starting new work, Developers check whether any item waiting for review needs help.
- Split oversized user stories into vertical slices with clear acceptance criteria.
- Track WIP, work item age, review wait time, and post-merge defects.

**Guardrail:** Do not skip reviews or approve untested changes just to shorten numbers.

**Evaluation:** If wait time drops without defects rising, there is evidence to continue the policy. If review stays slow because only one person has approval rights, the team must remove that dependency and share capability; changing the limit number alone will not suffice.

### 11.2. Be Careful with Causal Claims

If cycle time drops after two weeks, it could be because:

- The new policy genuinely reduced waiting.
- Later items happened to be smaller than earlier ones.
- There were no production incidents or holidays.
- Difficult items remained in WIP and have not yet appeared in completed cycle time data.

Inspect **work item age of open items**, item types, defects, and qualitative feedback. Never claim an improvement "boosted productivity by 40%" from comparing two non-equivalent averages.

## 12. End-to-End Example: Improving Value Flow for a Scheduling App

Suppose a six-person team maintains a consultation-scheduling app. The team handles user stories, bugs, and infrastructure improvements. They deliver features, yet customers often wait weeks after requests are prioritized. All details and figures below are a **hypothetical learning scenario**.

### 12.1. Initial State

The initial workflow had only:

~~~text
Backlog -> Doing -> Done
~~~

In meetings, Developers said "coding is done," yet many cards stayed in Doing waiting for review, testing, or release. Some cards were moved to Done right after code merge even though customers could not use them yet.

**Main problem:** Inconsistent "Done" boundary, hidden queues, and no reliable data on time to value.

### 12.2. The Team Maps the Real Workflow

After observing real work, the team agreed on:

~~~text
Idea -> Clarify -> Ready
                     |
                     v
            Development [WIP 3]
                     |
                     v
               Review [WIP 2]
                     |
                     v
          Testing / Delivery [WIP 2]
                     |
                     v
                 Delivered
~~~

The team chose the start point when pulling from Ready into Development, and the finish point when delivered under release policy. They also recorded time spent in the backlog to track a **broader lead time** alongside internal cycle time.

The team also defined:

- **Ready:** item has a desired outcome, sufficient acceptance criteria to start, and documented dependencies.
- **Review:** change is ready to inspect under shared criteria, and relevant people have access.
- **Testing / Delivery:** relevant tests pass; release follows safety policies.
- **Blocked:** states reason, helper, and item age.
- **Prioritization:** Product Owner orders product items with the team; severe incidents follow a separate playbook.

The **3–2–2** WIP limits were a starting point for learning, not claimed as an optimal configuration.

### 12.3. First Week: Spotting Bottlenecks

The team observed:

| Signal | Illustrative Observation | Explanation to Check |
| --- | --- | --- |
| Review column often full | Two items in Review, three others waiting to be pulled in. | Review capacity or item sizing may be misaligned. |
| One story started 12 days ago | Waiting for a partner decision on API behavior. | Unclarified dependency existed before pulling. |
| Many bugs interrupting features | People drop work to handle "urgent" requests. | Urgency policy and capacity forecasting are unclear. |
| Customers receive value late | Code merges but waits for deployment windows. | Done boundary must include release, not only code completion. |

**Decision:** The team prioritized clarifying the API dependency, increasing review capacity, and aligning the Done policy—rather than starting more features.

### 12.4. Second Week: Trialing Lower WIP and Pull

Over the next two weeks, the team:

1. Prioritized **finishing items close to Done** during the daily flow review.
2. Reduced work in progress rather than letting each member keep multiple tickets open by default.
3. Clarified state-transition criteria and reviewer response expectations.
4. Used **pair programming** for complex integrations to reduce single-person bottlenecks.
5. Separated severe production defects from routine UI tweak requests.
6. Continued tracking cycle time, throughput, and age of unfinished items.

### 12.5. Evaluation Using Illustrative Data

| Metric | Four Weeks Before Trial | Four Weeks After Trial |
| --- | ---: | ---: |
| Average WIP | 12 items | 7 items |
| Average throughput | 4 items/week | 4 items/week |
| Median cycle time | 13 days | 9 days |
| Share of items exceeding 14-day expectation | 45% | 30% |
| Severe regression defects found post-delivery | 2 | 1 |

These figures are **hypothetical and intended to illustrate how to read data**. They appear to suggest WIP and cycle time improved without throughput dropping, yet the team still must examine item types, waiting times, open items, and measurement consistency. Do not conclude all changes came from WIP limits if pre/post contexts differed.

### 12.6. Connecting Flow to User Outcomes

Suppose the team delivers booking confirmation improvements faster. The next step is more than counting tickets: do users **understand confirmation states**, complete bookings, and file fewer support requests? Did duplicate-booking bugs or privacy risks increase?

An **optimized value stream** turns work into useful outcomes **without degrading quality**. If a team cuts cycle time by skipping concurrency tests, flow metrics look better while sustainable value creation declines.

### 12.7. What Happens When Assumptions Change?

After releasing one slice, users respond that they care more about confirmation status than advanced filters. The Product Owner updates backlog order. The Kanban team pulls the new item when capacity opens, without keeping an old queue merely to "stick to the plan," while still clarifying reasons, cost of delay, and which work is deferred.

This connects directly to Agile: **early feedback → adapt decisions → deliver the next small slice → measure and learn**.

## 13. Kanban, Scrum, and XP: Choosing or Combining

Kanban does not mandate Sprints, a Product Owner role, or a fixed set of events. Scrum defines Sprints, the Scrum Team, events, artifacts, and commitments. **Kanban flow practices can be combined with Scrum**, provided none of Scrum's essential elements are dropped when a team claims to use Scrum.

| Need | Kanban Supports | Scrum Supports | XP Supports |
| --- | --- | --- | --- |
| Need to see where work is blocked | Clear workflow, blocked cards, work item age, WIP. | Transparent Sprint Backlog and Daily Scrum inspecting Sprint Goal progress. | Frequent testing and integration expose technical issues early. |
| Need focus on priority outcomes | Pull, WIP limits, replenishment policies. | Product Goal, Sprint Goal, and ordered Product Backlog. | Small changes, simple design. |
| Need to reduce risk during change | Feedback loops and watching time to Done. | Sprint Review and Retrospective to inspect and adapt. | TDD, CI, refactoring, and pair programming. |
| Frequent unplanned bugs/support | Visualization, expedite policies, fixed-date handling. | Clarifying Sprint Goal impact and scope negotiation. | Automated testing to prevent defect recurrence. |
| Need delivery forecasting | Cycle time, throughput, SLE, and aging. | Planning around Sprint Goals and actual capacity. | Stable delivery capability through technical quality. |

### 13.1. When Is a Continuous Workflow a Good Fit?

A team handling bugs, support, and small improvements with irregular arrival rates may fit **continuous pull** and Kanban feedback loops well. A product team needing Sprint-by-Sprint outcome goals can use Scrum while still using Kanban to reduce WIP and monitor flow.

Do not decide based on slogans like "Kanban is more flexible than Scrum" or "Scrum is more disciplined than Kanban." Examine request types, dependencies, decision authority, uncertainty, result inspectability, and actual problems occurring.

### 13.2. Kanban Does Not Eliminate Planning or a Backlog

A pull workflow still requires **upstream prioritization decisions**, readiness criteria, fixed-date policies, and service-level management. Always pulling the newest item without regard to Product Goal or cost of delay turns a Kanban board into a cover for an unguided backlog.

### 13.3. Technical Feedback Must Be Fast Enough for Flow to Matter

If items regularly stall in Review because CI keeps breaking or code is too rigid to change, board management cannot replace technical investment. XP practices such as **TDD, CI, refactoring, and pair programming** lower the cost of change and raise safe completion capability.

Technical practices and flow management **complement each other**. Kanban reveals system problems; XP provides technical ways to solve part of them; Scrum can provide clear goals and product inspection cadence.

## 14. Common Misconceptions That Undermine Kanban

| Misconception | Consequence | Correct View and Action |
| --- | --- | --- |
| "Having a To do–Doing–Done board means we practice Kanban." | Unclear boundaries, blockers, WIP, and delivery reliability. | Define workflow and policies, manage items, measure, and improve. |
| "Kanban means no planning." | Work is pulled arbitrarily without clear value or ownership. | Clarify priorities, replenishment policies, and service expectations. |
| "More work in progress means higher productivity." | Queues and context switching rise; time to Done lengthens. | Limit WIP, prioritize finishing, and resolve blockers. |
| "WIP limits are targets to punish people." | People hide work or split cards artificially to stay under limits. | Use limits as system improvement signals, not individual judgment. |
| "Remove blocked cards from the board." | WIP, item age, and risks are hidden. | Show blocked items, owners, and updated forecasts transparently. |
| "An item is Done when coding finishes." | Flow reports look good while users receive no value. | Define Done clearly; measure through release/outcomes as needed. |
| "Higher throughput proves higher product value." | Team optimizes small tickets and avoids impactful work. | Combine outcomes, quality, work types, and flow data. |
| "Average cycle time = guaranteed completion date." | Promises ignore variance and carry high risk. | Inspect distributions, SLE, work item age, and uncertainty. |
| "WIP limits are permanent and never change." | Policies fail to adapt when workflow or capacity shifts. | Form hypotheses, trial new limits, and compare evidence. |
| "Every urgent request goes to expedite." | Expedite lane overloads; standard work constantly stalls. | Clarify urgency criteria, decision authority, and consequences. |
| "Cut cycle time by skipping review and testing." | Defects and technical debt grow; customers bear the risk. | Protect quality; eliminate real waiting and waste. |
| "Kanban is only for bug-fixing teams." | Misses flow improvements for features and discovery. | Use for any workflow with clear items and boundaries, per context. |
| "Using Kanban forbids Scrum or XP." | Debates methodology instead of addressing bottlenecks. | Combine complementarily while preserving each approach's accountabilities and intent. |

## 15. Case Exercises

### Scenario A — Review Congested, Yet People Keep Starting New Work

A team has the workflow Development → Review → Testing → Done. Early in the week there are **4 items in Review**, while two coders open **3 more stories**. Review wait times for older items have reached five days.

**Questions:**

1. What signals show the bottleneck is not simply coding speed?
2. What WIP or pull policies could be trialed without lowering quality?
3. During the flow review, what should be asked about the oldest item?
4. What should be measured after two weeks?

**Suggested Approach:** Check the age of items waiting in review, who can review, and column transition rules. Trial a Review WIP limit, prioritize helping finish before pulling new work, split oversized stories, and check whether review depends on a single individual. Measure WIP, waiting times, cycle time distribution, throughput, and regression defects; do not treat one week's change as conclusive causal proof.

### Scenario B — Product Owner Wants to Rush a "Small" Item

The team has three items close to Done. The Product Owner asks to add an advanced filter, saying "it's just one day of coding," though it requires API changes and access-control testing.

**Questions:**

1. What must be known before pulling the item into the workflow?
2. If it would exceed the WIP limit, what options does the team have?
3. How can value and cost of delay be clarified?

**Suggested Approach:** Clarify user outcome, dependencies, scope, and quality standards. If not urgent, keep it in the ordered queue and pull when capacity opens. The team can split a smaller slice or reprioritize other work while openly showing what gets deferred. Do not substitute a "one-day coding" estimate for end-to-end time through review, testing, and release.

### Scenario C — Production Bug Needs Immediate Fix

The scheduling system begins creating duplicate bookings during unstable network conditions, affecting live customers. Every column is at its WIP limit.

**Questions:**

1. Should the team rigidly preserve WIP limits and wait until next week?
2. What should the expedite policy specify?
3. After the incident, how should the workflow be improved?

**Suggested Approach:** Trigger incident response under proper authority to stop user harm, make capacity and interrupted work visible, and do not hide WIP. The policy should define criteria, decision-makers, communication rules, and exit conditions for the exception. Afterward, analyze why the defect escaped, add tests and observability, and review the impact on flow and backlog.

### Scenario D — SLE and Aging Work

A team has an internal SLE of **85% of standard items finished within 8 days**. Today an item has been open for **10 days** and is still unfinished while waiting for a partner reply.

**Questions:**

1. Does this item have a completed cycle time yet? Which metric applies right now?
2. Does the SLE mean the organization has automatically breached a contract?
3. What should the team do next?

**Suggested Approach:** Since the item is unfinished, track **work item age = 10 days**, not a final cycle time. An SLE is a forecast expectation, not automatically a legal SLA. Clarify the blocker, collaborate with the partner, evaluate interim workarounds, and update stakeholders on the forecast. Do not reset the start date to "erase overdue time."

### Scenario E — Flow Metrics Look Good, Yet Customers Remain Unsatisfied

The team cut median cycle time from 12 to 7 days and increased throughput, yet support tickets and booking abandonment rates did not improve.

**Questions:**

1. Why are improved flow metrics insufficient proof that value flow is optimized?
2. What additional evidence about users and quality is needed?
3. How should the Product Owner and technical team collaborate?

**Suggested Approach:** Inspect what types of items were delivered, real user needs, usability feedback, defects, and outcome data. The team may be finishing low-value items quickly. Revisit assumptions, test higher-impact user stories, and keep protecting quality and stability. Kanban clarifies flow, while choosing value requires strong product decisions.

### Quick Calculation Exercise

**Hypothetical data:** A relatively stable workflow has **average WIP = 9 items** and **average throughput = 3 items/week**.

1. Under Little's Law in suitable conditions, roughly how many weeks is average cycle time?
2. If the team lowers average WIP to **6 items** while throughput stays at 3 items/week, what average duration does the model give?
3. Why can you **not** promise every item will finish within that calculated duration?
4. If one open item has been in progress for 20 days, which metric must be inspected and discussed immediately?

**Reference Answers:** (1) \(9/3 = 3\) weeks; (2) \(6/3 = 2\) weeks; (3) this is an average relationship for a stable system, whereas distributions, risks, and work types can vary widely; (4) **work item age** and blocker reasons, alongside the SLE if available.

## 16. Team Workshop: Designing Your First Kanban System

A scheduling-platform team experiences stories dragging on due to review and environment waits. Run a 45–60 minute workshop with business stakeholders, Developers, testers, operations, and priority owners as appropriate.

### Instructions

1. Pick **one clear work service** to optimize, e.g., "application changes from development start to release."
2. Map the actual workflow from recently finished work; distinguish active work from waiting.
3. Agree on **start and finish points**, states, work item types, and column transition policies.
4. Set **hypothetical trial WIP limits**, stating rationale and adjustment conditions rather than copying another team's numbers.
5. Define policies for blocked work, urgent incidents, and backlog replenishment.
6. Select the four core metrics to collect using consistent definitions.
7. Write a preliminary SLE based on data if available; if lacking data, mark it clearly as an **assumption needing calibration**.
8. Pick one two-week improvement experiment, along with outcome and quality guardrails to avoid local optimization.

### Workshop Output Template

| Question | Team Answer |
| --- | --- |
| Whose value/service are we delivering? | ... |
| Where does the workflow start and finish? | ... |
| Which states reflect real work? | ... |
| Which item types move through the workflow? | ... |
| WIP limits and rationale? | ... |
| Pull/replenishment policies? | ... |
| Entry/exit criteria for Review, Testing, and Done? | ... |
| How are blockers flagged, assisted, and reviewed? | ... |
| Criteria to trigger expedite? | ... |
| Definitions of WIP, throughput, cycle time, and work item age? | ... |
| SLE, data source, and confidence level? | ... |
| Improvement experiment and review date? | ... |
| Outcomes and quality standards to protect? | ... |

**Workshop Completion Criteria:** A newcomer can look at the board and see where an item stands, when the next item may be pulled, when work counts as Done, and which item needs help first. Team members understand **why** WIP limits exist and will revisit them using evidence rather than treating the numbers as dogma.

## 17. Checklist for Value-Oriented Kanban Operations

### When Designing the Workflow

- [ ] Identified who receives value and which outcomes matter, beyond just status columns.
- [ ] Defined a clear Definition of Workflow: item types, start/finish points, states, policies, and WIP controls.
- [ ] Aligned the Done boundary with the outcome to optimize; if ending at code merge, time to users is tracked separately.
- [ ] Published explicit policies for Ready, Review, Test/Done, blocked work, and urgent work.
- [ ] Sliced items small enough to finish and gather feedback without sacrificing quality standards.

### When Managing Daily Flow

- [ ] Active WIP is visible without hiding blocked or overdue work.
- [ ] The team prioritizes finishing items close to Done before starting excessive new work.
- [ ] Aging items are inspected and have unblocking plans.
- [ ] New items are pulled according to value priority, capacity, and policy.
- [ ] Expedite is reserved for qualifying cases with clear ownership and visible impact.
- [ ] Incomplete-quality work is never moved to Done just to improve metrics.

### When Measuring and Improving

- [ ] The four core metrics are consistently defined and collected: WIP, throughput, cycle time, work item age.
- [ ] SLE is communicated with scope, history, and confidence limits rather than as a guarantee.
- [ ] The team examines distributions and unfinished work, not only closed-ticket averages.
- [ ] Flow is cross-checked against customer outcomes, defects, and operational stability.
- [ ] Small experiments have review dates, pre/post data, and policy adjustability.
- [ ] Metrics are used to improve the system, never to rank individual productivity.

## 18. Key Takeaways

**Kanban aims to optimize value flow**, not maximize cards on a board or individual busyness. To achieve this, a team must visualize its real workflow, define start–finish boundaries, limit WIP, pull work based on capacity, make policies explicit, and address blockers before they pile up.

**WIP and throughput** reveal how much work sits in the system and the completion rate; **cycle time** shows how long finished items took; **work item age** surfaces risk while work is still active; **SLE** makes delivery expectations transparent. Interpret these metrics alongside context, distributions, and measurement boundaries—never as targets to game.

Most importantly, Kanban must connect to **selecting the right needs and delivering reliable software**. Scrum can provide goal cadence and inspection when appropriate; XP provides technical practices that lower defects and change cost; Kanban helps the entire system see and improve the time from start to value delivery. That forms the foundation for **early feedback, incremental development, and continuous improvement** in Agile.

### Foundational References

- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, controlling WIP, managing work items, and flow metrics.
- [Kanban University](https://kanban.university/) — Kanban Method resources and practices, explicit policies, feedback loops, and service improvement.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Sprint, Product Goal, Definition of Done, and Scrum Team accountabilities when combining Kanban practices.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — Agile values on collaboration, working software, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — frequent delivery, sustainable pace, technical excellence, and regular reflection.
- [DORA](https://dora.dev/) — research on software delivery performance and operational stability.

# Distinguishing a Kanban Board from a Workflow Management System

A software team sets up three columns—**To do – Doing – Done**—writes every task onto cards, drags cards across daily, and calls it "doing Kanban." After a few weeks, the team still starts too much work, cards stall waiting for testing, urgent requests cut in nonstop, and nobody can tell when a request will finish. The board may look tidy, yet how work travels from need to value has not changed.

**A Kanban board is a visualization tool; a Kanban workflow management system is the set of rules, operating practices, and feedback loops enabling work to flow through a defined, measured, and continuously improved process.** The board is a vital piece of the system, yet it does not replace work-in-progress (WIP) limits, pull policies, completion criteria, service level expectations, flow metrics, and improvement decisions.

This lesson belongs to the **Kanban** chapter of the **AGILE_DEVELOPMENT** module. Grasping this distinction helps teams practice true Agile spirit: collaborating around real needs, getting early feedback, delivering software incrementally, and continuously adapting ways of working. These principles can also support teams using **Scrum, user stories, Product Backlogs, and Extreme Programming (XP) practices**, provided each approach's goals and accountabilities remain distinct.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why **a board with cards and columns does not yet form an effective Kanban system**.
2. Distinguish **Kanban board, workflow, Definition of Workflow (DoW), WIP, pull, explicit policies, and Service Level Expectation (SLE)**.
3. Describe and visualize states, queues, start/finish points, and a work item's path.
4. Design WIP limits and pull rules instead of endlessly handing work to busy people.
5. Interpret **WIP, throughput, cycle time, and work item age** to spot bottlenecks and evaluate improvements.
6. Choose feedback loops to manage flow, handle exceptions, and raise delivery quality.
7. Apply a practical roadmap from "just a board" to **a flow-driven operating system**, complete with examples and self-check exercises.

## 2. Two Different Things Commonly Called "Kanban"

The word "Kanban" appears in many settings, easily blurring **the physical/digital board** with **the management approach**.

| Lens | Kanban Board | Kanban Workflow Management System |
| --- | --- | --- |
| **Essence** | A way to **display** work and states | A mechanism to **define, control, measure, and improve** how work creates value |
| **Components** | Columns, cards, tags, swimlanes, blocked flags | Workflow and boundaries, transition policies, WIP controls, SLE, flow data, feedback loops, and decisions |
| **Core question** | "Where is each item?" | "How fast, steadily, safely, and fit-for-purpose does work reach Done?" |
| **When congestion hits** | Sees many cards stacked in Review | Checks item age, wait causes, WIP, helping rules, and trials system changes |
| **When new work arrives** | Creates a card and shoves it straight into Doing | Applies priority/replenishment policy; pulls only when capacity and conditions fit |
| **Evaluating effectiveness** | Card counts or neat board appearance | Real outcomes, completion times, predictability, quality, active WIP |
| **Changing ways of working** | Adds or renames columns | Trials changes to flow policies, capacity, WIP, or dependencies; measures before/after |

A board can support many management styles. Using Trello, Jira, or sticky notes **does not automatically mean practicing full Kanban**. Conversely, a Kanban system needs no complex software: a physical board with clear rules and metrics works well.

### Is There Only One Way to Phrase "Kanban"?

Popular **Kanban Method** texts describe six practices: visualization, limiting WIP, managing flow, making policies explicit, establishing feedback loops, and improving collaboratively empirically. **The Kanban Guide** frames Kanban as three practice groups: **defining and visualizing a workflow, actively managing items in a workflow, and improving the workflow**. The two perspectives complement one another well, though lists from different sources should not be mashed together and presented as one mandatory rulebook.

This lesson uses **Definition of Workflow (DoW)** per The Kanban Guide as its practical backbone while referencing flow-management techniques common in the Kanban Method.

## 3. What Can a Kanban Board Do—and What Can't It Do Alone?

A good visual board lets everyone see the work system at a glance:

~~~text
                         WORK VISUALIZATION BOARD
┌────────────┬──────────────┬──────────────┬─────────────┐
│   Ready    │  Developing  │ Review/Test  │    Done     │
├────────────┼──────────────┼──────────────┼─────────────┤
│ Story C    │ Story A      │ Story B      │ Story X     │
│ Bug D      │ Bug E ⚠      │ Story F      │ Bug Y       │
│ Story G    │ Story H      │              │             │
└────────────┴──────────────┴──────────────┴─────────────┘

⚠ = blocked work; log reason and helper
~~~

From this board, the team sees three items in Developing and two in Review/Test. Yet the board **cannot answer on its own**:

- May Developing pull another item when three are already there?
- What conditions permit moving from Developing to Review/Test?
- How much capacity does Review/Test have; if full, what should Developers do?
- Which work items have waited too long relative to expectations?
- How many days do items take from start to Done, and how can we forecast?
- Does a critical bug take a separate path? Who decides?
- If an item is blocked, does it still count toward WIP?
- Does "Done" mean coded, tested, or deployed to users?

Those questions demand **operating agreements**. A board makes problems visible; changing the system requires policies, ownership, metrics, and verified action.

### A Simple Board Can Still Be a Great Start

Do not wait for a perfect dashboard to start. Sketch a board to **see current work as it truly happens**, then progressively clarify boundaries, policies, and flow. The mistake is not starting with a simple board, but concluding **"we have a board, so our management needs no change."**

## 4. A Kanban System Needs a Definition of Workflow (DoW)

The Kanban Guide defines **Definition of Workflow** as the shared understanding created by members of a Kanban system about how work flows through it. Six core elements matter:

| DoW Component | Question to Clarify | E-Learning Platform Example |
| --- | --- | --- |
| **1. Unit of value / work item** | Which types of work are we tracking? | Learner-facing user stories, production bugs, small operational changes |
| **2. Start and finish points** | When does an item count as started? When finished? | Starts when Developers pull into Doing; finishes when meeting Done and handoff-ready/released per scope |
| **3. Workflow states** | What steps does an item traverse from start to finish? | Developing → Review/Test → Ready to Release → Done |
| **4. WIP controls** | How do we limit or manage started-but-unfinished items? | Cap 3 in Developing and 2 in Review/Test; exceptions follow explicit policy |
| **5. Explicit movement policies** | When are items pulled, transitioned, flagged blocked, or prioritized? | Move to Review only after integration and baseline tests; blocked lists reason |
| **6. Service Level Expectation (SLE)** | For this work type, how long should start-to-finish take, at what probability/expectation? | Based on history: ~85% of standard items finish in 10 business days or less |

**A DoW is far more than a column diagram.** It must give members a shared view so they can **measure, manage, and improve** real workflow.

No rule demands every organization adopt identical column names, a standard WIP limit, or a default SLE. A DoW fits service type, risks, quality standards, and team context, then adapts with evidence.

## 5. Element One: Defining Meaningful Work Items

A card should represent **the unit of work the system actually manages**, not necessarily always a user story. It can be a customer request, severe bug, technical change with standalone outcome, or operational unit.

### Examples of Choosing Units of Value

| Card Type | When Useful | Pitfall |
| --- | --- | --- |
| **Vertical user story** | Tracks behavior like "Learner resumes exact unfinished lesson" start to Done | Splitting one story into API/UI/DB cards and counting them as three user outcomes |
| **Bug fix** | Tracks defect with impact, reproduction steps, and verification criteria | Closing tickets upon code edit without testing recurrence |
| **Infra / ops change** | Tracks environment setup, incident reduction, pipeline fixes with clear outcomes | Never defining when the service/deliverable is genuinely complete |
| **Support request** | Useful for continuous-intake user service systems | Mixing five-minute questions with multi-week changes uncategorized |

When item sizes vary wildly, card-count throughput misleads easily. Splitting two stories into 12 technical sub-tickets boosts card throughput even though time to user value stays flat.

**The unit of value must align with the measurement goal.** When forecasting customer requests, track the unit customers actually receive; for operational improvement, use a distinct item type tied visibly to service outcomes.

### Item Sizing Policies

Teams can agree:

- Oversized items split along **user flows, business rules, or risks**.
- Any item entering Doing has a verifiable outcome and Done criteria.
- Internal technical steps within a story can live as subtasks, separated from service-throughput work items.
- When changing slicing conventions, annotate old vs. new data to avoid invalid comparisons.

## 6. Element Two: Clarifying Start, Finish, and Intermediate States

Suppose a workflow is mapped as:

~~~mermaid
flowchart LR
    A["Ideas / Requests<br/>not started"] --> B["Ready<br/>intake queue"]
    B --> C["Developing<br/>started"]
    C --> D["Review / Test"]
    D --> E["Release / Validate"]
    E --> F["Done<br/>finish point"]
    D -. "Needs fixes" .-> C
    F -. "Real-world feedback<br/>updates backlog" .-> A
~~~

Here, the team can set **start** when pulled from Ready into Developing and **finish** upon passing Release/Validate into Done. Pre-start states are **upstream intake queues**, excluded from measured WIP; work between start and finish belongs to WIP even while waiting.

Another team might define Done as **meets Definition of Done and ready to release**, tracking release separately. That is not inherently wrong. What is mandatory is **defining boundaries consistent with the service and questions asked**, such as:

- Asking "How long do Developers take to build an Increment?" → Done may be product-ready standard.
- Asking "How long does the requester wait for results?" → Include release/handoff waits in service lead time.
- Under Scrum, items missing the **Definition of Done** cannot be called a completed Increment regardless of neat report columns.

### States Must Reflect Real Work

If **Review/Test** actually involves "waiting for review" and "being reviewed," splitting them exposes waiting time. Yet **more columns are not always better**. Add columns only when they help detect, govern, or verify a meaningful policy.

### Is "Blocked" a Column or a Flag?

Two valid designs:

- **Blocked flag on current state:** card stays in Developing/Review with color/icon highlighting the problem, avoiding hiding where congestion sits.
- **Dedicated blocked state/queue:** useful when unblocking follows a truly distinct process, provided it **does not accidentally drop the item from WIP and age tracking**.

Neither option is mandatory everywhere. What matters is that blocked policy logs **reason, timestamp, unblocking action, helper, and WIP counting**.

## 7. Element Three: Controlling WIP, Not Just Counting Cards

**Work in Progress (WIP)** is the count of started-but-unfinished items within defined workflow boundaries. High WIP creates half-done work, context switching, queues, and prolonged delivery risk.

### WIP Limit Illustration

~~~text
Ready (queue)      Developing [WIP ≤ 3]    Review/Test [WIP ≤ 2]    Done
┌─────────────┐    ┌──────────────────┐    ┌──────────────────┐   ┌──────┐
│ Story C     │    │ Story A          │    │ Story B          │   │  X   │
│ Bug D       │    │ Story H          │    │ Story F          │   │  Y   │
│ Story G     │    │ Bug E (blocked)  │    │ [full: 2/2]      │   │      │
└─────────────┘    └──────────────────┘    └──────────────────┘   └──────┘
                      [full: 3/3]
~~~

If Review/Test is full when a Developing item finishes coding, do not quietly push it over and start fresh work to keep "everyone busy." Instead, **swarm to finish reviews**, focus on the oldest item, clear blockers, or adjust intake per agreed policy.

### How Does "Pull" Differ from "Push"?

| **Push** | **Pull** |
| --- | --- |
| Managers or upstream steps hand tasks to busy people as requests arrive | People/steps take work when downstream capacity opens per policy |
| Local priority: every person stays busy | System priority: help active items reach Done |
| Queues and unfinished work balloon | WIP stays controlled so congestion surfaces |
| Owners switch contexts constantly | Cuts unnecessary context switching |

**WIP control need not always be a rigid per-column cap.** Teams can use system-wide caps, state caps, service-class rules, or other clear mechanisms. However, merely saying "do less at once" without observable mechanics rarely shifts behavior.

### What to Do Upon Hitting the Limit?

1. Check which item sits closest to Done, blocked, or aging fastest.
2. Help finish existing items before starting new ones.
3. Coordinate qualified hands onto reviews, testing, or dependencies.
4. For true emergencies, apply the **published exception policy** and record WIP/forecast effects.
5. Revisit limits after an observation window so arbitrary caps don't create needless stalls.

**WIP limits are neither productivity quotas** nor excuses to ignore severe outages. They force the system to make explicit flow choices.

## 8. Element Four: Explicit Transition Policies

A tidy board still descends into chaos if everyone interprets "Ready," "Review," and "Done" differently. Explicit policies make rules **visible, debatable, and revisable**.

### Illustrative Policy Set

| Workflow Point | Entry / Transition Policy | Why Needed |
| --- | --- | --- |
| **Ready** | Clear value recipient, goal, testable acceptance criteria, and known major dependencies | Reduces "start first, realize we don't understand later" |
| **Ready → Developing** | Pull by priority order/service class when WIP has room | Prevents unbounded starts |
| **Developing → Review/Test** | Integrable change, behavior notes, fitting test levels, and ready environment | Stops dumping unready work downstream |
| **Review/Test → Done** | Meets acceptance criteria, DoD/service policy, mandatory checks, and boundary handoff | Ensures Done reflects trustworthy output |
| **When blocked** | Flag reason, helper, wait start timestamp; stays in WIP unless DoW specifies valid alternative | Stops hiding bottlenecks |
| **When defects arise** | Classify severity, decide whether to return to Developing and which regressions run | Prevents closing buggy cards |
| **When urgent work arrives** | Verify urgency criteria, decision owner, and impact on WIP and other items | Stops everything getting tagged "most urgent" |

These rules are **practical examples**. Adapt to legal, security, quality, product, and authority realities. Avoid making "Ready" so heavyweight that teams lose experimental agility amid uncertainty.

### Transparent and Revisable

For policies to work, everyone needs to know:

- **From which point to which point** they apply.
- Who proposes and approves exceptions, e.g., production incidents.
- When priorities conflict, who resolves them and how.
- Which data reveal whether a policy helps or stalls flow.
- When the team inspects and revises policies.

**A good policy is not one that never changes; it is an operating hypothesis tested and improved.**

## 9. Element Five: SLE — Evidence-Based Service Expectations

**Service Level Expectation (SLE)** expresses how long an item takes from start to finish, usually pairing a **duration threshold with probability/confidence** grounded in historical data.

Example:

> "For standard work items starting when pulled into Developing and ending at Done, past data show roughly **85% finished in 10 business days or less**."

This statement holds **for specific data and boundaries**, never guaranteeing every item finishes within 10 days.

### How Does SLE Differ from Deadlines and SLAs?

| Term | Proper Understanding |
| --- | --- |
| **SLE** | Completion-time expectation used to manage flow and feedback, often stated as a percentile/probability |
| **Deadline** | Target date imposed by business needs or specific obligations |
| **SLA (Service Level Agreement)** | Service-level agreement potentially carrying contractual/governance duties and consequences if missed |

An SLE neither turns into a legal SLA automatically nor gives permission to ignore real deadlines. For customer commitments, clarify **obligations, conditions, scope, exceptions, and risk governance**.

### Simple SLE Data Example

Suppose out of **40 relatively comparable completed work items**, **34 items** had cycle times of **10 business days or less**, measured start to Done per DoW.

\[
\frac{34}{40}=0.85=85\%
\]

The team can state: "Sample data show 85% of items finished in 10 business days or less." Yet **a 40-item sample does not guarantee exactly 85% of future items hit that mark**; watch variability, representativeness, work types, and process shifts.

### SLE as a Proactive Signal

If an active item reaches **work item age = 9 days**, nearing a 10-day SLE, inspect wait causes and act immediately rather than waiting until day 11 to call it an issue.

**Never deduce that a 9-day item has "an 85% chance of finishing on day 10."** Start-to-finish cycle time distributions and **age-conditioned remaining-time forecasts** are different questions.

## 10. Four Core Flow Metrics and How to Read Them Right

Per The Kanban Guide, four minimum flow metrics to track are **WIP, throughput, work item age, and cycle time**.

| Metric | What It Measures | Management Question | Common Pitfall |
| --- | --- | --- | --- |
| **WIP** | Started, unfinished items at observation time | How many items consume capacity and wait together? | Dropping blocked items; counting only active coding tasks |
| **Throughput** | Items finished during a time window | How many value units does the system finish? | Equating higher card counts with more value despite altered slicing |
| **Work item age** | Elapsed time an unfinished item spent since start | Which items risk dragging and need early action? | Watching only Done items, ignoring stuck aging work |
| **Cycle time** | Actual start-to-finish duration of a Done item | How does completion-time distribution behave? | Treating one mean as a firm promise for every item |

### Example Workweek Snapshot

Suppose Monday through Friday a Kanban system records:

| Day | End-of-Day WIP | Items Done Today | Oldest Unfinished Item |
| --- | ---: | ---: | --- |
| Monday | 8 | 1 | 7 days |
| Tuesday | 9 | 0 | 8 days |
| Wednesday | 9 | 1 | 9 days |
| Thursday | 8 | 0 | 10 days |
| Friday | 7 | 2 | 11 days |

**Weekly throughput = 1 + 0 + 1 + 0 + 2 = 4 items.** If WIP hovers around 8–9 while the oldest item keeps aging, tough blocked items may be lingering; never declare "everything is fine because we closed four cards this week."

End-of-day WIP is only a **snapshot**, not an exact time-averaged WIP for every model. Cycle time comes from **individual Done items** with timestamps, never directly from end-of-day WIP columns.

### Read Distributions, Not Single Averages

Suppose 12 completed items have cycle times:

~~~text
2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 9, 14 (business days)
~~~

**Median** is the mean of the 6th and 7th values, **5 days**. One item finished at 14 days, showing a tail far longer than the median. Reporting only "median 5 days" understates slow-item risk.

On small samples, high percentiles (like P85) fluctuate and depend on estimation method; when using them for SLEs, **state method, sample count, and limits** without pretending multi-decimal precision.

## 11. Workflows Are Systems with Queues and Bottlenecks

Kanban's biggest shift moves attention from "who looks busy" to **where work loses time**.

~~~mermaid
flowchart LR
    A["Request accepted"] --> B["Ready<br/>queue"]
    B --> C["Developing"]
    C --> D["Waiting Review"]
    D --> E["Review / Test"]
    E --> F["Waiting Deployment"]
    F --> G["Done / value delivered"]
    D -. "WIP piles up" .-> H["Look at the bottleneck,<br/>not just coding speed"]
~~~

If a change takes 2 hours to code yet waits 3 days for review and 4 days for deploy approval, **faster coding** barely shrinks start-to-Done time. Instead, earlier reviews, swarming blockers, or safer deployment pipelines improve flow.

### Completion Speed vs. Staff Utilization

**Maximizing individual busyness** pushes people to open extra work to avoid idle time, lengthening queues for everyone. **Optimizing flow** focuses on finishing and delivering value, accepting that Developers sometimes assist reviews, testing, or unblocking rather than opening new coding tasks.

### Connection to Little's Law

In a stable system with consistent boundaries, units, and measurement conditions, **Little's Law** states an average relationship:

\[
\text{Average WIP} \approx \text{Average Throughput Rate} \times \text{Average Cycle Time}
\]

If average WIP is ~**9 items** and average throughput ~**3 items/week**, a rough calculation yields average cycle time around:

\[
\frac{9\ \text{items}}{3\ \text{items/week}} \approx 3\ \text{weeks}
\]

**Warning:** This relates long-run averages under steady-state assumptions, not a formula guaranteeing any single ticket's duration, nor implying setting WIP = 3 makes every ticket finish in 1 week. If arrival/departure rates swing sharply, WIP rests on unrepresentative snapshots, or boundaries shift, rough approximations mislead.

## 12. Actively Managing Flow: From Observation to Action

A Kanban system comes alive when the team regularly asks **which item should finish next and what prevents it from flowing**.

### A Daily Flow Management Loop

1. **Look near Done first:** Can items in Review/Test or awaiting release finish soon with minor help?
2. **Check aging and blocked items:** Where is work item age rising, and which SLE risks need early action?
3. **Inspect WIP and pull capacity:** Should we start new work or finish current work together?
4. **Clarify priorities and exceptions:** Do urgent items genuinely satisfy emergency criteria?
5. **Update states, policies, and helpers:** Which work moves, and who clears dependencies?
6. **Verify effectiveness:** Do changes show up in cycle time, aging, throughput, and quality?

### Conversation Contrast

**Board-only question:**

> "Why is your card still in Review? You need to move it to Done today."

**Flow-focused question:**

> "Review is full and two items have waited four days. Are entry/exit rules for this column clear? Who can help finish testing before we pull more work? Is there an external dependency needing escalation?"

The second question preserves accountability while focusing on **completing work in the real system** rather than demanding prettier board columns.

## 13. Establishing System Feedback Loops

Kanban goes beyond Daily Stand-ups. An effective system uses fitting cadences to **inspect, decide, and improve**, either event-driven or periodic depending on service type.

| Feedback Loop | Central Question | Illustrative Cadence |
| --- | --- | --- |
| **Daily flow review** | Which items are stuck, aging, or risking expectations? | Daily or whenever board signals trigger |
| **Replenishment** | When capacity opens, which items enter the workflow? | Upon pull triggers or brief scheduled sessions |
| **Service delivery review** | Do delivery times and quality match expectations? | Weekly/monthly based on volume and risk |
| **Risk review** | Which work types, dependencies, or exceptions drive high variance? | On emerging risks or chosen cadence |
| **Operations / strategy review** | Do multi-team flows and capacity align with value goals? | Aligned with product/service decision milestones |
| **System improvement** | Which policy change should we trial, and with what evidence? | Purposeful experiment cycles |

**Meetings and frequencies here are illustrative, not mandatory Scrum-like ceremonies such as Sprint Planning or Daily Scrum.** Teams can coordinate asynchronously whenever decisions remain timely.

### Every Feedback Loop Needs an Outcome

Stop asking only "how many cards sit where?"; close with:

- What decision was just made?
- Did any policy or priority order change?
- Who is unblocking what and how?
- Which metric will verify the change helped?
- When will we re-inspect?

An on-time meeting producing zero adjustments **fails to create a meaningful feedback loop**.

## 14. Handling Urgent Work and Classes of Service

Real systems face critical production outages, hard-deadline requests, and long-term improvements. Forcing everything into one FIFO line fails urgent incidents; tagging everything "urgent" wrecks WIP control.

Some **Kanban Method** implementations use *classes of service*, such as:

| Illustrative Class | Characteristics | Policy to Clarify |
| --- | --- | --- |
| **Standard** | Normal requests ordered by value and priority | Pull by priority when capacity opens |
| **Expedite** | High-consequence outage needing immediate action | Strict criteria, decision owner, exception cap, what pauses |
| **Fixed date** | Genuine hard milestone | Verify deadline, start early, manage waiting risk |
| **Intangible** | Tech-debt/capability improvements with long-term payoff | Allocate capacity intentionally so preventive work isn't starved |

**Classes of service are optional techniques**, not mandatory elements of every Definition of Workflow. If used, define rules clearly to stop arbitrary relabeling.

### Example: Learner Progress-Loss Bug

A production bug risking lost learner progress warrants incident-level priority, even temporarily exceeding routine WIP if safe to do so. Keep the exception **visible**, log impacts on other work, and review afterward. If multiple "expedites" arrive daily from influential requesters, the root issue is priority governance and capacity—unfixable by coloring more cards red.

## 15. End-to-End Scenario: From Three-Column Board to Flow System

Suppose a six-person e-learning team handles user stories, bugs, and deployments, using a **To do – Doing – Done** board for three months.

### 15.1. Initial State

- 20–25 items sit routinely in Doing; many items open at once.
- Developers finish coding yet wait for review or testing.
- Some items jump to Done upon merge despite lacking deployment readiness.
- Stakeholders demand "immediate priority" daily.
- No consistent start/finish timestamps exist, so completion duration is unknown.
- Team reports weekly Done ticket counts while learners still wait weeks for features.

**Assessment:** The team has a visual board yet lacks flow definitions, Done criteria, WIP controls, priority policies, and reliable metrics. Adding column colors won't solve it.

### 15.2. Step 1 — Map Real Workflow

The team traces one recently finished user story and one blocked bug to map the real path:

~~~text
Requested → Ready → Developing → Waiting for Review
          → Reviewing/Testing → Ready for Release → Released
~~~

They define **start = pulled from Ready into Developing**, and **finish = Released** for the production-delivery service. They still honor the Increment's **Definition of Done** without equating "merged" with "released." If needed for internal dev tracking, they can track a separate pre-production interval without redefining the main metric.

### 15.3. Step 2 — Clarify Policies

| Decision | Four-Week Trial Policy |
| --- | --- |
| **Tracked unit** | Vertical stories and bugs with clear completion criteria; subtasks don't inflate throughput |
| **WIP** | Cap total started items to fit team capacity; trial targeted caps at congested steps |
| **Pull** | Pull new items only when capacity exists; help finish review/test items first |
| **Review/Test** | Clear entry criteria; prioritize old items; display blocked reasons and helpers on board |
| **Done** | Only after passing quality standards and Release finish point per DoW |
| **Urgent work** | Explicit production-incident criteria and exception approver |
| **SLE** | Publish cautious initial expectation noting limited history; update as data accumulate |

No "Kanban rule" dictates limits of 3 or 5. Pick initial levels from capacity, current WIP, and completion ability, then measure effects instead of treating numbers as fixed.

### 15.4. Step 3 — Operate and Learn from Data

Week one, the team starts inspecting **work item age**. Two stories waited over 12 days in review; the team prioritizes reviewing and fixing tests rather than opening three new stories.

Week two, most wait time traces to test-environment provisioning. Partnering with ops simplifies provisioning and establishes early blocker flagging.

Week three, user feedback reveals the "Resume learning" story missed an expired-course access rule. The team adds safety criteria and splits non-essential extensions into the backlog. **Cutting time to Done must never sacrifice authorization safety.**

Week four, the team re-examines throughput, cycle time, blocked items, production bugs, and pace stability. If wait times drop while bugs climb, the change isn't truly better. If flow speeds up yet learners still struggle, revisit value prioritization rather than tweaking workflow alone.

### 15.5. Before/After Comparison Across Dimensions

| Dimension | Before — Board Only | After — Defined System |
| --- | --- | --- |
| **States** | Generic To do / Doing / Done | Real steps and queues, explicit start/finish |
| **Pulling work** | Assigned immediately upon arrival | Pull policies, capacity, and WIP limits |
| **Blocked** | Red label sometimes ignored | Reason, helper, item age, unblocking mechanism |
| **Done** | Code merged | Meets quality standard and defined finish milestone |
| **Forecasting** | Ask individuals for a single date | Conditional flow/SLE data acknowledging uncertainty |
| **Feedback** | Status-update meetings | Inspect data, make decisions, verify improvements |
| **Value** | Closed ticket counts | Observe time to outcomes and recipient feedback |

**Note:** This is a practice scenario, not statistical proof that one WIP policy automatically improves every team. Confirming real impact requires pre/post data while checking concurrent changes.

## 16. How Do Scrum, Kanban, and XP Fit Together?

**Scrum** and **Kanban** are not two styles of boards. Scrum is a framework of accountabilities, events, artifacts, and commitments; Kanban focuses on defining, managing, and improving workflow. XP provides technical practices for safe software change.

| Focus | Scrum | Kanban | XP |
| --- | --- | --- | --- |
| **Core question** | What value does this Sprint create, and how do we inspect/adapt? | How does work flow to Done, and where can we improve it? | How do we keep code, tests, and integration easy to change? |
| **Key mechanisms** | Sprint Goal, Sprint Backlog, Increment, Scrum events and accountabilities | Definition of Workflow, WIP, flow metrics, SLE, policies, feedback loops | TDD, pair programming, CI, refactoring, small releases |
| **Cadence** | Timeboxed Sprints of one month or less | Can pull continuously; feedback on fitting cadence or event triggers | Technical feedback through small, frequent changes |
| **Role of board** | Optional view of Sprint Backlog and Developers' plan | Visual projection of DoW, not a replacement for the system | Helpful support, though not XP's core content |

### Can a Scrum Team Use Kanban?

Yes. For instance, inside a two-week Sprint, Developers still pursue the **Sprint Goal**, adapt the **Sprint Backlog** daily, and create a **DoD-compliant Increment**. Simultaneously, they can use a WIP-limited board, track **cycle time, throughput, and work item age**, and refine review policies.

Using Kanban **never removes** the Sprint Goal, Product Owner ordering, or Daily Scrum while using Scrum. Likewise, working with Kanban never forces adding Scrum-named Sprint Planning or Sprint Review.

### How Does XP Stabilize Flow?

When tests fail repeatedly or integration bunches at cycle end, items stall in Review/Test. **TDD, CI, refactoring, pair programming, and small releases** catch technical issues early, curb rework, and move small slices to Done. A Kanban board cannot replace those engineering capabilities.

## 17. Roadmap: Building a Kanban System from an Existing Board

A pragmatic roadmap is **start with current work, clarify flow, measure, and improve step by step**. No company-wide reorganization is needed before trying.

### Phase 1 — See Reality Accurately

1. Pick a specific service or value stream to improve.
2. Trace several real items from intake to delivery.
3. Map existing states and queues, including hidden waits.
4. Clarify value recipients, work item units, and start/finish boundaries.
5. Place active items on the board at their real status; **no fake green statuses**.

**Output:** Initial workflow map and unclear areas to discuss.

### Phase 2 — Make Policies Visible and Actionable

1. Agree on Ready, transition, Done, and blocked criteria.
2. Choose initial WIP control mechanisms.
3. Define pull, prioritization, and emergency handling.
4. Identify collaborators for blockers and dependencies.
5. Pick flow-review and replenishment cadences.

**Output:** A Definition of Workflow understood and usable across the system.

### Phase 3 — Measure Accurately and Manage Actively

1. Capture start/finish timestamps and state transitions as needed.
2. Measure WIP, throughput, cycle time, and work item age with consistent boundaries.
3. Use suitable data to propose a conditional SLE.
4. Watch aging work and bottlenecks **while still actionable**, not at month's end.
5. Log shifts in work types, staffing, policies, and complexity transparently.

**Output:** A system generating decision signals, not just reporting dashboards.

### Phase 4 — Run Improvement Experiments

1. Select an evidence-backed issue, e.g., excessive Review/Test waits.
2. State a hypothesis: "Helping finish reviews before pulling new work will cut wait times."
3. Run a bounded trial over a fitting window.
4. Watch cycle time, work item age, throughput, **and quality**.
5. Evaluate results, keep/tune/drop the policy, and update the DoW.

**Output:** Reality-grounded improvement decisions. A Kanban system is never "done once the board is configured."

## 18. Practice Exercise: From Three-Column Board to Minimum DoW

Suppose a team currently has:

~~~text
To do: 12 cards
Doing: 9 cards
Done: 5 cards
~~~

With zero additional info, this board **is insufficient** to forecast next week's completions.

### Step A — Questions Before Changing Anything

1. Do cards represent user stories, bugs, technical tasks, or a mix?
2. When does an item enter Doing, and what does "Done" mean?
3. Among the nine Doing cards, how many wait for review, data, or people?
4. Who decides when to pull from To do into Doing?
5. Can we pause starting new work to finish the nine active items?
6. Over the last four weeks, how many items genuinely reached Done and how long did they take?
7. Do urgent items require separate policies?

### Step B — Draft the DoW

~~~text
MANAGED SERVICE:
  [Example: delivering product changes to learners]

WORK ITEM:
  [Tracked unit of value]

START:
  [Event starting WIP]

FINISH:
  [Completion event, Done/Release standard]

STATES:
  [Real steps from start to finish]

WIP CONTROL:
  [Limits/policies across steps and overall workflow]

POLICIES:
  [Pull, column entry/exit, blocked, priority, exceptions]

SLE:
  [Duration + expectation level + data source/limits]

FEEDBACK AND IMPROVEMENT:
  [Inspection cadence, decision owners, metrics]
~~~

When lacking reliable SLE data, **explicitly label it an initial hypothesis** with a collection/calibration plan rather than quoting "85% in 5 days" as statistical fact.

### Step C — Pick One Experiment

Example: "For three weeks, cap Developing at an agreed level and prioritize Review/Test help when full. Daily inspect work item age on oldest items. Compare review wait times and escaped production bugs against baseline, noting any work-type shifts."

Success is not merely "fewer cards in Doing"; work must **reach Done at high quality** while improving service speed or reliability.

## 19. Common Anti-Patterns

### 19.1. "Having Jira/Trello Means We Have Kanban"

Tools make updating cards convenient, yet never define pull policies, start/finish points, WIP, or SLE for your team. Inspect real team decisions, not software feature lists.

### 19.2. "More Columns Means More Transparency"

Adding columns does not deliver software. When states lack entry/exit rules or aren't used to steer work, complex boards add overhead without insight.

### 19.3. "One Card per Person in Doing Is Optimal"

Capping one task per person rarely solves waiting in review, integration, or deployment. Manage WIP across the **shared workflow**, not individual busyness.

### 19.4. "Move Blocked Items Out of WIP to Open New Work"

Changing status just to shrink board WIP while work remains unfinished hides queues. Manage blocked items under explicit policies instead of legitimizing more starts.

### 19.5. "Lower WIP Limits Are Always Better"

Limits too low for dependencies and work types cause needless stalls. Limits are **operating hypotheses**; tune using metrics, capacity, and quality rather than chasing magic numbers.

### 19.6. "Using Throughput to Rank Individual Productivity"

Testing, helping teammates, cutting bugs, and clearing blockers carry huge value without creating personal tickets. Card-count rewards encourage artificial slicing and dodging tough items.

### 19.7. "SLE Promises Every Item Finishes Before the Cutoff"

An SLE is a conditional service expectation often grounded in historical distributions. Distinguish probability, work scope, and measurement boundaries from contractual obligations.

### 19.8. "Speeding Up One Column Speeds Up the Whole System"

If Developers finish code faster while Review/Test stays clogged, backlogs simply relocate. Watch **end-to-end flow** and direct capacity toward bottlenecks.

### 19.9. "Kanban Means No Planning or Priorities"

Kanban requires selection policies, capacity decisions, service expectations, and feedback loops. Not mandating two-week Sprints does not mean working aimlessly.

### 19.10. "We Have a Board, So Technical Improvements Aren't Needed"

XP practices, test automation, CI, refactoring, incremental releases, and monitoring directly govern how safely items reach Done. Boards reveal congestion; engineering solves root causes.

### 19.11. "Faster Is Always Better, Even Dropping Quality"

Lowering cycle time by skipping tests, permission checks, or closing early degrades experience and reliability. Measure flow alongside real completion standards and quality.

### 19.12. "Daily Board Stand-Ups Mean We Have Feedback Loops"

If everyone recites status without deciding pulls, unblocking, or policy tweaks, the meeting doesn't manage flow. End with concrete actions and evidence to check.

## 20. Self-Check Exercises

### Exercise A — Board or System?

Classify each statement as **board description only**, **system component**, or **evidence of operating a system**:

1. "The team has four colorful columns and cards for every task."
2. "Moving from Developing to Review requires passing agreed automated tests."
3. "Pull new work only when WIP permits; if Review is full, help clear items there."
4. "Weekly the team inspects cycle time, item age, and bugs, adjusting policies as needed."
5. "Items count as Done at merge while recipients wait for deploy; the team publishes that exact boundary."
6. "The board puts red tags on all urgent items, though nobody knows the urgency criteria."

**Hints:** (1) visual tool; (2) DoW policy; (3) and (4) show active flow management; (5) check service boundaries—transparent yet insufficient if aiming to measure user value delivery; (6) has a tag without a useful priority policy.

### Exercise B — Calculating Throughput and Spotting Risk

Over five workdays, Done counts are **[2, 0, 1, 0, 3]** and end-of-day WIPs are **[7, 8, 9, 9, 8]**.

1. What is weekly throughput?
2. Why can't you compute exact item cycle times from those figures alone?
3. If one item has sat in Doing for 15 days, what will you ask?
4. Can you conclude the team runs optimal WIP? Why or why not?

**Hints:** Throughput = **6 items/week**. Cycle time requires start/finish timestamps for each Done item; end-of-day WIP cannot yield it directly. Check blocked items, work types, and Done conditions before judging WIP effectiveness.

### Exercise C — Building a Blocked Policy

A team has many items blocked because staging environments run out of capacity. Propose:

- When cards get flagged blocked and how reasons are logged?
- How blocked items still count in WIP?
- Who resolves infrastructure dependencies?
- When to escalate if service expectations are threatened?
- How to confirm environment fixes actually lowered wait times?

**Hints:** Policies must drive action, measure work item age/waits, and assign clear helpers—never dump work into a forgotten blocked column.

### Exercise D — Designing an SLE

A team finished 40 items, 34 in 10 business days or less. Write a properly contextualized SLE statement and explain:

1. What does 85% mean in the **historical sample**?
2. Why doesn't it guarantee 85% in the future?
3. If an active item reaches day 9, what action makes sense?
4. When do historical data stop being representative?

**Hints:** Specify work type, start/finish points, sample data, and conditional expectation; never treat finished-item percentiles as exact promises for active work.

### Exercise E — Picking an Intervention Instead of Adding Columns

A team uses To do → Coding → Review/Test → Done. Coding finishes quickly on average, yet 60% of item duration is waiting for Review/Test. The Product Owner wants to hire more Developers.

Propose **two system experiments** runnable in a few weeks and **metric pairs** to evaluate impact, e.g.:

- Developers assist review/testing before pulling new work, comparing wait times and defect rates.
- Automate the congested integration test step, comparing cycle time and pipeline reliability.

Explain why adding coding capacity fails to fix a Review/Test bottleneck.

### Exercise F — Combining with Scrum

A Scrum Team has the Sprint Goal "Learners safely resume exact unfinished lessons," yet holds eight PBIs in Doing, three waiting for testing, and an unfixed authorization bug.

Outline a 15-minute Daily Scrum plan using flow thinking while preserving:

- Sprint Goal, Sprint Backlog, and Developers' self-management.
- Definition of Done and access-control testing.
- Collaboration with the Product Owner if scope negotiation is needed.
- One or two observable WIP/policy adjustments inside the Sprint.

**Hints:** Focus on getting key items to Done, fixing mandatory bugs, curbing new starts; never replace the Sprint Goal with "close the most cards."

## 21. Checklist: Just a Board or Managing a System?

- [ ] Team knows **which service / value recipient** the workflow serves.
- [ ] Cards represent **clearly defined work items**, separating technical subtasks from delivered value.
- [ ] Flow **start and finish** are agreed; metrics share identical boundaries.
- [ ] Board reflects **real states and queues**, without hiding major waiting steps.
- [ ] An explicit **WIP control mechanism** is understood and followed.
- [ ] When a step is full, the team knows **what to help finish** before starting more.
- [ ] Policies for **pull, ordering, transitions, blocked, Done, and exceptions** are explicit.
- [ ] Blocked work stays visible in WIP and age tracking while inside boundaries.
- [ ] **Definition of Workflow** includes an **SLE** with conditions and data limits.
- [ ] Team tracks **WIP, throughput, cycle time, and work item age** consistently.
- [ ] Proactive **responses** trigger when items near or pass the SLE.
- [ ] Metrics are never used for context-free individual ranking.
- [ ] **Feedback loops produce decisions**, not just status recitals.
- [ ] Team can cite **one recent workflow change**, its rationale, and impact evidence.
- [ ] Urgent classification has explicit criteria, approvers, and consequence tracking.
- [ ] Speed improvements never bypass **Definition of Done, testing, security, or quality**.
- [ ] If using Scrum, the team protects **Sprint Goal, Sprint Backlog, Increment**, and Scrum Team accountabilities.
- [ ] Customer learning drives priority/solution improvements rather than merely adding cards.

## 22. Further Reading and Summary

- [The Kanban Guide](https://kanbanguides.org/): strategy for optimizing value flow, Definition of Workflow, WIP, four flow metrics, Service Level Expectation, and the three Kanban management practices.
- [Kanban University](https://kanban.university/): Kanban Method resources, explicit policies, classes of service, feedback loops, and evolutionary change.
- [The Scrum Guide](https://scrumguides.org/): Scrum artifacts, accountabilities, and events; essential when combining Kanban practices inside Sprints.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/): values around collaboration, working software, early feedback, and adaptation.
- Daniel S. Vacanti, *Actionable Agile Metrics for Predictability* (2015): applying cycle time distributions, WIP, and throughput to improve predictability.
- David J. Anderson, *Kanban: Successful Evolutionary Change for Your Technology Business* (2010): evolutionary change and workflow management in knowledge work.

**Key Point:** **A Kanban board answers where work sits; a Kanban system guides how work ought to flow to deliver quality, predictable, continuously improving value.** A true system requires *a defined workflow, controlled WIP, explicit policies, grounded SLEs, flow metrics, and feedback loops driving action*. Boards expose problems; **how teams act on that information to finish work and evolve the system creates real Kanban capability**.

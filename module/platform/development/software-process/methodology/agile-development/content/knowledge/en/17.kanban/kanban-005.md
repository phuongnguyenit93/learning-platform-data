# Pulling Work Based on Available Capacity

An e-learning platform team has 12 requests in progress. The product owner sees Developer A finish coding and immediately assigns A a new request. Meanwhile, five other requests wait for testing, two are blocked in integration, and learners still cannot use the new course enrollment feature. Everyone is busy, yet very little work **actually finishes**.

This is where Kanban's **pull** mindset changes decision-making. Instead of pushing more work into the system whenever someone is free, the team **starts new work when the workflow has appropriate intake capacity**, respecting work-in-progress limits and agreed policies. When a downstream step can accept work, it pulls eligible work from upstream; finishing work at one step opens room for the prior step to continue, up to selecting a new request.

The core point is not "everyone must always have a task." Kanban aims for **smooth, predictable completion of value flow**. Sometimes the best move for a Developer is not opening another ticket, but helping test, resolving a blocker, clarifying requirements, or fixing a defect preventing an item from finishing.

This lesson belongs to the **Kanban** chapter of the **AGILE_DEVELOPMENT** module, aligned with learning Agile through early feedback, incremental software delivery, and continuous improvement. Examples connect user stories, backlogs, Scrum, XP technical practices, and flow metrics to clarify when to pull, when to pause, and how to test the effects of limiting WIP.

## Learning Objectives

After this lesson, you can:

1. Explain the difference between **push** and **pull**, and between "an individual being idle" and "the system having capacity for more work."
2. Design a workflow with start/finish points, states, transition policies, and Work in Progress (WIP) controls.
3. Apply the principle of **pulling from downstream when capacity opens**, without pushing into full steps.
4. Handle tricky cases properly: blocked items, rework, urgent requests, scarce specialist skills, queues, and periods with no eligible items to pull.
5. Use **WIP, work item age, cycle time, throughput**, and **Service Level Expectation (SLE)** to assess flow instead of counting busy people.
6. Connect pull practices to the Product Backlog, acceptance criteria, Definition of Done, Sprint Goal, and engineering capability to deliver valuable products.
7. Run a WIP-limit experiment, collect before–after data, tune pull policies, and avoid vanity metric gaming.

## 1. From "Assigning More Work" to "Pulling Work When Capacity Opens"

### 1.1. How Does a Push System Operate?

In a **push** approach, a coordinator or upstream step moves work to the next person or step according to its own schedule, often without adequately checking **receiving capacity at that moment**.

Example:

1. A Product Owner or manager moves eight items into "In Progress" because all are high priority.
2. Developers finish coding and move all eight items to "Waiting for QA."
3. QA can verify only two items in the same timeframe.
4. Six items wait, feedback arrives late, and several return for rework due to misunderstood requirements.
5. Developers still open new items so "nobody sits idle," driving WIP higher.

When every stage optimizes the number of items **started**, the system accumulates long queues while failing to deliver value to users.

### 1.2. How Does a Pull System Operate?

In a **pull** approach, the receiving stage takes the next item only when:

- **Room exists under the WIP control policy** or equivalent capacity condition.
- The upstream item satisfies **state transition policies**.
- People or a group can genuinely continue working on it—not merely move a card.
- Priority order or class of service permits selecting that item.
- Pulling does not violate quality, security, or mandatory obligations.

A step may have an open slot yet **no eligible item**, or lack the needed skill at that moment; it does not have to pull an item just to fill the column. Team members can assist the bottleneck stalling flow instead of pretending capacity is always 100% utilizable.

### 1.3. Comparison Table

| Question | Push Mindset | Pull Mindset |
|---|---|---|
| When to start a new item? | When planned, someone is free, or work is assigned | When the system has capacity and pull criteria are met |
| What is optimized first? | Individual/stage utilization, count of started items | Completed workflow throughput, responsiveness, and quality |
| When testing is full? | Keep pushing items into its queue, write more code | Prioritize helping finish, unblocking, managing queues and WIP |
| When an item is blocked? | Often open additional work for that person | Clarify and resolve blocker first; if replacing, follow transparent policy |
| When no suitable item can be pulled? | Create or push new work to fill capacity | Accept not pulling; use capacity wisely to improve the system |
| Meaning of progress | Each person finishes their own piece | Items traverse the entire workflow and satisfy completion policy |

**Pull does not mean individuals pick arbitrary work at will.** Priority order, commitment points, classes of service, security policies, and decision rights remain clear. Kanban does not discard priority management; it makes the decision to **accept more work** depend on actual capacity to finish.

## 2. "Available Capacity" Means Workflow Capacity

A major misconception equates capacity with one person's free time. A Developer who just finished coding may lack immediate coding work, yet if everything sits stuck in QA, the system **gains no extra value** from that Developer starting another story.

### 2.1. Distinguishing Three Types of Capacity

| Capacity Type | Question | Example |
|---|---|---|
| **Individual capacity** | What does one person have time and skill to do? | A frontend engineer can build another screen |
| **Stage capacity** | How many items can one workflow step handle under policy? | "In Verification" takes at most two items |
| **System capacity** | Can the whole flow from start to finish take more without unreasonable congestion? | QA is full, deploy is blocked, system-wide WIP hit its cap |

These capacities relate to each other without being identical. **One idle person is not proof that a new item should open.** Conversely, an open WIP slot alone does not guarantee needed skills or data are ready.

### 2.2. Start Less to Finish More

Suppose three Developers work on three different PBIs while QA can verify only one PBI at a time. Developers continuously opening stories lengthens start-to-Done duration. If a Developer helps write integration tests or immediately fixes a defect QA just spotted, a PBI finishes earlier and users receive feedback sooner.

This is not a policy for staff to **sit idle** or abandon expertise. It allocates effort to **where the flow most needs help**, using safe, skill-appropriate activities.

### 2.3. 100% Capacity Utilization Increases Waiting

In systems with variability, keeping any stage permanently at maximum utilization causes queues to spike as soon as unexpected work or a hard item arrives. Some **slack capacity** helps handle defects, assist testing, and absorb genuine emergencies.

There is no single "ideal" utilization rate for every team. Appropriate buffer depends on work type, variability, service obligations, and risk. Watch workflow results instead of targeting 100% hourly busyness for everyone.

## 3. Designing a Definition of Workflow Before Pulling

According to **The Kanban Guide**, a Kanban system needs a **Definition of Workflow (DoW)** describing how work moves through the system. Essential elements include:

1. Types of **work items** flowing through the workflow.
2. **Start point** and **finish point** of the workflow.
3. States a work item traverses from start to finish.
4. How **WIP is controlled** between those two points.
5. **Explicit policies** governing how items transition across states.
6. **Service Level Expectation (SLE)** — expected item completion time expressed as a duration and probability.

Not every system needs a board with the same number of columns or dedicated Kanban software. What matters is shared agreement on **when WIP starts counting, pull conditions, what Done means, and how risk is surfaced**.

### 3.1. Illustrative Workflow for a Software Team

~~~mermaid
flowchart LR
    A["New Requests / Backlog"] --> B["Clarified / Ready"]
    B -->|"Pull when room opens"| C["In Development<br/>WIP ≤ 3"]
    C -->|"Transition policy met"| D["In Verification<br/>WIP ≤ 2"]
    D -->|"Finish criteria met"| E["Done"]
    D -. "Defect feedback / rework" .-> C
~~~

The numbers **3** and **2** are learning examples, **not universal WIP recommendations**. A real workflow might need analysis, deployment, approval steps, or multiple work types. A DoW must describe realistic boundaries rather than copying a sample board.

Example DoW:

| Component | Illustrative Decision |
|---|---|
| Work item | Verifiable user story, bug, operational change needing completion; work type recorded |
| Start point | When a PBI is pulled from Ready into In Development |
| Finish point | When item meets Done policy and applicable quality standards |
| States | Ready → In Development → In Verification → Done |
| WIP control | In Development max 3; In Verification max 2; optional overall limit from data |
| Pull policy | Receiving step has a slot, item satisfies transition criteria, and priority policy permits |
| Blocked policy | Show Blocked flag; still counts in WIP while inside boundaries; prioritize unblocking |
| Illustrative SLE | Once data exist, establish completion-time expectation at an appropriate probability |

### 3.2. Distinguishing a Queue Column from an Active Step

Boards often have "Ready for QA" or "Waiting to Deploy." If an item has **started** yet sits waiting, it still lies inside the system's WIP boundary. Do not move items into an uncounted "Waiting" column merely to make active-work numbers look smaller.

Queues can follow tailored policies, provided conventions stay consistent:

- Is an item in that waiting column already considered **started**?
- Where do cycle time and work item age begin counting?
- Is there a limit on backlog inside the queue?
- Who is accountable for pulling the next item from the queue?
- When is help required to clear blockers?

Without these definitions, two teams both reporting "WIP = 5" may be measuring completely different things.

### 3.3. "Ready" and "Done" Are Concrete Policies, Not Pretty Labels

**Ready** can be an unstarted zone holding work with enough info to consider pulling: target user, value, risks, acceptance criteria. It is not automatically a mandatory Scrum "Definition of Ready."

**Done** must represent genuine completion within the workflow scope. If using Scrum, an Increment is Done only when it meets the **Definition of Done**. If a workflow ends at "coding complete, handed to another team," name that boundary accurately; do not report that users received value if essential verification or deployment steps still sit outside the system.

## 4. Pulling Work from Downstream to Upstream

**Downstream** refers to steps closer to completion, such as verification relative to development. **Upstream** refers to earlier steps. In a pull system, a downstream stage pulls work when it has **capacity to process it**, signaling upstream stages to continue working or select new items.

### 4.1. A Concrete Pull Sequence

Consider the workflow:

~~~text
Ready --> Development (WIP limit 3) --> Verification (WIP limit 2) --> Done
~~~

Initial snapshot:

| State | Items | Count / Limit |
|---|---|---|
| Ready | R1, R2, R3, R4 | Not started, awaiting pull consideration |
| Development | D1, D2, D3 | 3/3 — full |
| Verification | V1, V2 | 2/2 — full |
| Done | Previously completed items | Outside this workflow's WIP |

Suppose **D1** finishes coding and is ready for verification. It cannot move automatically into Verification because that step is at **2/2**. Nor should the Developer open **R1** just because D1's coding finished; D1 has not left Development WIP under current policy.

**Valid sequence of events:**

1. **V1** finishes verification, meets Done criteria, and exits Verification. Verification drops to **1/2**.
2. Verification **pulls eligible D1** from Development. Verification returns to **2/2**.
3. D1 has exited Development. Development drops to **2/3**.
4. Development may **pull R1** if R1 meets criteria, fits priority, and the team has capacity. Development returns to **3/3**.
5. Other items stay in place; the team monitors wait times and assists blocked items.

~~~mermaid
sequenceDiagram
    participant Ready as Ready
    participant Dev as Development (3)
    participant Test as Verification (2)
    participant Done as Done
    Note over Dev,Test: Initially Dev 3/3, Verify 2/2
    Test->>Done: Complete V1 per Done policy
    Note over Test: Verify now 1/2
    Dev->>Test: Verify pulls eligible D1
    Note over Dev: Dev now 2/3
    Ready->>Dev: Dev pulls eligible R1
    Note over Dev,Test: WIP back within limits
~~~

This **illustrates a per-stage pull system**, though not every system needs per-column slots. Some teams set an overall cap or policies by item type. The intent is **governing starts via completion capacity**, not manipulating columns to flatter metrics.

### 4.2. An Empty Slot Is Not an Order to Pull

Suppose Verification has one open slot, yet no item is ready to test—or testers lack access to an environment. Pulling an unready item just to populate the column raises waiting, skips checks, or fakes state changes.

Instead, the team can:

- Help finish work at an earlier step.
- Prepare test data or verification environments.
- Investigate a risk affecting workflow.
- Improve test automation or needed observability.
- Help refine upcoming candidate items.

The choice depends on priority and policy. **You do not need every column full to prove Kanban works.**

### 4.3. Pull Does Not Mean Mechanical Left-to-Right Pulling

When multiple upstream items are ready, the team must know **which item to pull first**. Criteria may include:

- Priority order set by the product/service owner.
- Work type and policy-defined urgency.
- Work item age; older items risk breaching SLE or hitting blockers.
- Dependencies: which item unlocks a stalled flow?
- Skills and environments available to actually execute.
- Mandatory security, data, or contractual obligations.

If the highest-priority item is not ready, policy should say what to do: clarify/unblock it, pick the next eligible item, or seek an authorized decision. **Never unilaterally alter product order or skip key checks** just because an engineer prefers another task.

## 5. Controlling Work in Progress (WIP)

### 5.1. What Is WIP?

**WIP** is the number of work items started but not finished within defined workflow boundaries. If an item has entered the system and sits waiting for testing, it remains WIP until reaching the published finish point.

Suppose a workflow counts from pulling into Development through Done:

\[
\text{WIP}(t)=\#\{\text{items started and not yet Done at time }t\}
\]

With 3 items in Development and 2 in Verification, system WIP is **5**, assuming no other WIP zones were missed. If 4 more items wait for deployment inside the workflow boundaries, WIP must include those 4 items too.

### 5.2. WIP Limits Are Control Mechanisms, Not Decorative Numbers

A **WIP limit** can be set:

- On one state, such as Verification max 2.
- On a group of states, such as Development + Review max 4.
- Across the whole workflow, such as total started-to-done capped at 6 per policy.
- On a work type or special lane, when clear governance warrants it.

**Kanban does not prescribe identical limits per column or a fixed WIP formula.** What the Workflow Definition requires is an explicit, transparent way to control WIP. Limits must serve policy enforcement, not become ends in themselves.

### 5.3. What Limit to Start With?

There is no universal number. Examine:

1. Current active workload and actual completion times.
2. Capacity of frequently congested steps.
3. Size, types, and waiting behavior of work items.
4. Variability from incidents, user support, and external dependencies.
5. Shareable skills and testing/deployment tooling.
6. Non-negotiable quality standards and obligations.

For example, a team with two people routinely handling integration checks might **trial** Verification limit = 2. After a few cycles, if items linger in Verification waiting on environments, fix environment capacity instead of raising the limit to 5 just so the board looks neat.

### 5.4. WIP Limits Are Not Utilization Targets

If Development limit = 3, having 1/3 items there is completely valid. Ask **what helps flow move toward Done**, not how to stay at 3/3 continuously.

Even when WIP sits below the limit, if an item nears its service expectation, helping that item may yield more value than pulling new work.

### 5.5. WIP Exposes Bottlenecks

Suppose verification is often slow; when Development cannot push more items into Verification, the team sees the congestion instead of hiding it in an unlimited queue. Improvement options may include:

- Involving QA or testing skills when clarifying criteria before coding.
- Writing and running integration tests early and often.
- Improving test data and environments.
- Splitting PBIs into smaller, yet sound and verifiable, slices.
- Reducing parallel starts.
- Cross-training skills or changing dependency mechanisms when issues span beyond the team.

**WIP limits do not erase bottlenecks by themselves.** They make capacity mismatches visible, creating an action signal.

## 6. Pull Policies Need to Be Explicit, Not Reliant on Memory

A pull system runs steadily when participants know **what may be pulled, when, by whom, and under what conditions**.

### 6.1. Sample Pull Policy from Ready into Development

Illustrative example:

> **When Development has room under its WIP limit**, the team considers the highest-ranked eligible item in Ready. The item needs clear goal, scope, and key behavioral examples, with critical completion dependencies resolved or covered by a viable plan. The priority owner may adjust order right before pulling. If no eligible item exists, the team prioritizes clearing blockers or valuable improvement work instead of pulling an unready item.

This does not require writing exhaustive specifications for the entire Product Backlog. The policy is **clear enough to prevent blind starts**, while leaving room for ongoing discovery.

### 6.2. Sample Pull Policy into Verification

> Verification pulls an item when capacity exists under its WIP limit and an integrated/deployed build allows checking relevant criteria. Entry criteria may include build status, test data, expected behavior notes, and early automated checks. If criteria are unmet, work has not truly transitioned merely because a card moved.

When sharing a DoD, distinguish **stage-transition conditions** from the **Increment's Done standard**. Verification can still catch defects, yet "entered QA" must never pass as proof of completion.

### 6.3. Sample Completion Policy

> An item moves to Done once applicable completion conditions are verified with suitable evidence. Under Scrum, the Increment must satisfy the Definition of Done. Open defects, skipped checks, or unapproved risks must stay visible honestly; never move cards to Done just to free WIP.

Done policies must match the workflow's **real finish point**. If measuring up to "ready to release" while another department deploys, communicate that clearly. **Board completion alone does not prove users received value.**

### 6.4. Policy for Urgent Requests

Some systems must address security bugs, production outages, or service disruptions immediately. Teams can define a special **class of service** such as *expedite*:

- Clear criteria for true urgency (e.g., severe user-facing incident or mandatory obligation).
- Role authorized to declare/prioritize urgent situations.
- Cap on concurrent urgent items, e.g., **one expedite item at a time** if appropriate.
- How impact on other items is assessed and forecast shifts communicated.
- How to handle emergencies exceeding normal capacity.
- Post-incident review so everything doesn't get labeled "urgent."

Never quietly inflate WIP by slapping expedite onto requests just because "a senior stakeholder asked." Nor keep WIP limits so rigid that a major outage is ignored: exceptions must be **policy-driven, transparent, and accountable**, never arbitrary.

### 6.5. Policy Against Neglecting Hard Work

If a team always picks the easiest items to boost throughput, difficult items may age indefinitely. Pull policies can factor in **work item age**, wait duration, and user impact; when an item nears its SLE, the team investigates, assists, or negotiates re-slicing.

**Never make item age the sole selection criterion.** Urgent obligations, risk severity, or Product Goal shifts can override order. What matters is that decisions are understood and recorded.

## 7. Blocked Items Remain Work in Progress

A common anti-pattern:

> "The ticket is blocked—move it to an uncounted Blocked column and pull another item for the idle person."

If an item has started and has not reached the finish point, it **does not vanish from WIP simply by receiving a Blocked label**. Moving it outside limits to create fake slots masks system waiting.

### 7.1. How to Handle Blocked Items

1. **Flag clearly** on the board without hiding it from view.
2. **Record the specific blocker:** waiting on data, access permissions, business answer, or environment.
3. **Identify who can unblock it** and when a response is expected.
4. **Prioritize flow-restoring actions:** assist checks, follow up with contacts, or re-slice scope when appropriate.
5. **Monitor work item age** and SLE/forecast impact.
6. **Pull replacement work only under explicit policy**, never inventing WIP slots via label swaps.

If an external dependency drags on for weeks beyond team control, surface the risk and make a formal decision to pause, adjust workflow boundaries, or revise plans. Never use "paused" to wipe start history and make cycle time look artificially fast.

### 7.2. When Verification Defects Force Items Backward

An item failing Verification may have to return to Development. If Development is already full, the team needs a **rework policy**:

- Who assists with fixing and re-verifying?
- Should pulling new items pause to fix defects on an item close to Done?
- If the upstream step is full, must work temporarily exceed the WIP limit under an explicit exception?
- Does backward travel time remain inside cycle time and work item age?

Normally, **fix open items before opening many new ones**. Resetting cycle time whenever an item bounces backward hides the true cost of rework.

### 7.3. Helping Capacity Does Not Mean Everyone Can Do Everything

In software engineering, Developers can help write tests or reproduce bugs, yet cannot necessarily replace a compliance specialist or issue legal sign-offs. Distinguish:

- Work shareable with guidance and quality checks.
- Work requiring specialist expertise where the team can still prepare prerequisites early.
- Work only authorized external roles may approve.

Pull encourages cross-functional collaboration; **it does not erase accountability, access controls, or professional standards**.

## 8. Deciding What to Pull: Priority, Work Types, and Commitment Points

**Capacity** answers *whether we can take more*; **priority** answers *if so, which item to take*. The two decisions connect without being identical.

### 8.1. Replenishment and Commitment Points

Many Kanban systems distinguish:

- **Upstream / backlog:** requests are gathered, researched, and clarified; not necessarily committed to start yet.
- **Replenishment:** refilling and selecting requests for the downstream workflow.
- **Commitment point:** the moment the system commits to handling a request under defined policies; this boundary may match or differ from the cycle time start point depending on DoW.
- **Delivery point:** when the service is considered finished under the applicable definition.

In practice, **start and finish points must be published**, not guessed from column headers. Under specific policies, a backlog item may be "committed for consideration" before coding begins; keep those two commitments distinct.

### 8.2. Policy for Choosing Among Competing Items

Suppose one Development slot opens and three items compete:

| Item | Context | Decision Consideration |
|---|---|---|
| A — Fix bug blocking learners from paid courses | High direct user impact, reproducible | Likely high priority; check severity and safety conditions |
| B — Add course filter | Useful but non-urgent, AC clear | Pull if goals/priority allow and A cannot start yet |
| C — New payment integration | High value, yet sandbox unready, dependencies unclear | Prioritize reducing uncertainty/integration readiness; avoid pulling vague full implementation |

Do not pick B merely because it is easy, nor pull vague C merely because it sounds "critical." The value-ordering owner and execution team must align on **feasibility, value, risk, and obligations**.

### 8.3. Service Classes Can Have Different Policies

In some teams, work is grouped into *classes of service* such as:

- **Expedite:** urgent handling under published severity rules.
- **Fixed date:** real external deadline requiring early planning and timely priority.
- **Standard:** regular requests pulled in order under standard policy.
- **Intangible:** work creating long-term value or risk reduction less visible in a single feature.

This is a **helpful practical taxonomy**, not a mandatory checklist from The Kanban Guide. Teams can use simpler or different groupings. What counts is aligning policies with **cost of delay and actual impact**, not who shouts loudest.

## 9. Measuring Flow to Check Whether Pull Works

The Kanban Guide defines four minimum flow metrics: **WIP, throughput, work item age, and cycle time**. They answer different questions and should be read alongside context and quality.

| Metric | Definition | Helpful Question |
|---|---|---|
| **WIP** | Count of started, unfinished items at measurement time | Is the system carrying too much unfinished work? |
| **Throughput** | Count of items finished during a time period | How many completions is the flow producing under a consistent definition? |
| **Work item age** | Time an unfinished item has spent in the workflow since starting | Which items are aging and need immediate intervention? |
| **Cycle time** | Elapsed time a finished item took from start to finish | How long do finished items take, and how variable is the distribution? |

If pre-start work exists, **lead time** from request logging to delivery can exceed cycle time. Always state measurement boundaries; never compare metrics by name alone while ignoring definitions.

### 9.1. Example Cycle Time Data

Suppose six similar items finished with these cycle times:

| Item | Cycle Time (days) |
|---|---:|
| K1 | 3 |
| K2 | 5 |
| K3 | 4 |
| K4 | 6 |
| K5 | 4 |
| K6 | 8 |

Average is:

\[
\overline{CT}=\frac{3+5+4+6+4+8}{6}=5\ \text{days}
\]

**5 days is the mean of this small sample, not a commitment that every item finishes in 5 days.** With only 6 items, conclusions about long-term distributions are very limited. Beyond the mean, inspect individual values, spread, work types, and where waiting occurred.

An item open for 7 days has **work item age = 7 days** within boundaries, yet no **final cycle time** because it has not finished. Tracking cycle time solely on Done items can hide stuck items; hence work item age is vital.

### 9.2. Throughput and Forecasting a Batch of Items

Suppose weekly throughput for a team is:

| Week | Items Done |
|---|---:|
| 1 | 4 |
| 2 | 3 |
| 3 | 5 |
| 4 | 4 |
| 5 | 4 |
| **Total** | **20** |

The average is:

\[
\frac{20\text{ items}}{5\text{ weeks}}=4\text{ items/week}
\]

If 12 roughly comparable items remain, rough division gives **about 3 weeks** at that average throughput. This is only a **conditional illustrative forecast**: item size, capacity, WIP levels, dependencies, and work types can shift. Never use this mean to guarantee a date for an unclarified major integration.

### 9.3. Service Level Expectation (SLE)

An **SLE** forecasts how long an item takes through the workflow, typically expressed as a **duration and probability**. Illustrative example:

> "Based on audited historical data, roughly 85% of items of this type finish within 9 days from starting."

This **is not a universal standard** and does not mean every item completes before day nine. Without historical data, a team can set an initial grounded expectation and calibrate it against real observations while explicitly noting uncertainty.

When an active item reaches day eight and risks passing the SLE, the team should **immediately inspect wait causes and help options**, rather than waiting until it is overdue to say "it's late."

### 9.4. Little's Law and Inference Limits

In queuing theory, **Little's Law** relates average items in a system, average departure rate, and average time in the system, under appropriate stability and boundary conditions:

\[
L=\lambda W
\]

In Kanban, this is loosely interpreted as:

\[
\text{Average WIP}\approx\text{Average Throughput}\times\text{Average Cycle Time}
\]

Hypothetical example: if a stable system has **average WIP = 8 items** and **throughput = 2 items/day**, average time in the system under this relation is:

\[
W\approx\frac{8}{2}=4\ \text{days}
\]

**Never infer:** "Cut WIP from 8 to 4 and every item is guaranteed to finish in 2 days." Changing WIP can alter throughput; the system may be unstable, items non-uniform, arrivals bursty, or backlogs shifting. The formula neither predicts single-item durations nor replaces empirical observation.

The management takeaway is: **WIP relates to flow duration**, so inspect them together instead of maximizing individual busyness.

### 9.5. Never Game Metrics by Changing How You Count

Common distortions to avoid:

- Splitting one item into five fragmented tickets to inflate throughput without giving users new capability.
- Moving blocked items out of WIP to shrink numbers while wait time continues.
- Counting cycle time only from QA start, ignoring days waiting since Development.
- Closing subpar tickets and creating separate fix tickets.
- Silently dropping hard outliers from statistics.
- Ranking Developers by Done ticket counts despite differing dependencies and risks.

Metrics stay trustworthy only when **definitions stay consistent, completion quality stays clear, and numbers reconcile against user value**.

## 10. Pull Thinking in Testing, Code Review, and Deployment

Pull is not merely how cards move on a board. It reduces congestion at technical steps prone to waiting.

### 10.1. Code Review

If Developers open many pull requests simultaneously while nobody reviews them, waiting grows, merge conflicts worsen, and feedback arrives late. Remedies:

- Cap large changes awaiting review based on real capacity.
- Keep changes small, integrate often, and test early.
- When review bottlenecks, allocate dedicated review capacity or purposeful pair programming.
- Define checks required before a PR qualifies for review.
- Measure review wait time; avoid treating "PR opened" as "Done."

Not every team needs a separate "Code Review" column; if one exists, pull policies and WIP must reflect real flow.

### 10.2. Integration Testing

A team with two testers and five Developers continuously finishing code builds queues if all testing bunches at the end. Teams can:

1. Clarify AC and behavioral examples when selecting items.
2. Add appropriate unit/API/integration tests to catch bugs early.
3. Keep test environments and test data usable on demand.
4. Slice vertically to verify individual flows rather than waiting for whole epics.
5. When QA is full, collaborate on bug fixes and testability before opening more items.

**Automation does not eliminate testing expertise.** Exploratory, security, accessibility, and risk-based testing still require proper collaboration.

### 10.3. Deployment and Operations

If Done includes deployed software meeting operational policy, release steps also carry limited capacity: environment schedules, approvals, data migrations, or safety checks.

Kanban makes these constraints **visible**. Teams can improve via CI/CD, standardized checks, feature flags, incremental rollouts, and proper rollback mechanisms depending on risk. Yet **never pull past a mandatory approval gate merely to cut WIP**.

### 10.4. Connection to XP

Technical practices commonly associated with XP—**TDD, continuous integration, refactoring, small releases, and pair programming when helpful**—cut latency from implementation to feedback. They reinforce pull policies:

- Pull stops opening too many unfinished changes.
- Early integration surfaces conflicts while changes are small.
- Reliable tests help items reach Done instead of waiting for long hardening phases.
- Refactoring lowers change costs for future items.

Kanban itself does not mandate XP; teams adopt technical practices based on real quality and delivery needs.

## 11. Kanban with Scrum: Pulling Work While Pursuing the Sprint Goal

Kanban can improve workflow inside a Scrum Team. The two do not conflict:

- **Scrum** provides the Product Goal, Sprint Goal, accountabilities, events, artifacts, and Definition of Done.
- **Kanban** helps define the workflow, control WIP, manage flow, and use empirical data to improve predictability.

### 11.1. During Sprint Planning

Developers select Product Backlog Items fitting capacity, the Sprint Goal, and DoD; the Product Owner clarifies value and order. Teams can leverage throughput, completion times, and remaining WIP to **forecast more realistically**.

A Sprint WIP limit does not mean selecting only as many PBIs as the WIP limit. **Items selected for the Sprint** and **items actively worked concurrently** are separate decisions. A Sprint might plan six PBIs while allowing only two PBIs in Development simultaneously.

### 11.2. During Daily Scrum

Daily Scrum is a 15-minute event for Developers to inspect progress toward the Sprint Goal and adapt the Sprint Backlog. A team using Kanban can scan the board **right to left**:

1. Which item is nearest Done and what impediments remain?
2. Which items are blocked or have high work item age?
3. Which step sits at its WIP limit?
4. Who can help finish instead of starting new work?
5. When capacity opens, which eligible item should be pulled next?

This is an **illustrative conversation flow**, not a mandatory Daily Scrum script. What matters is that Developers leave with an adapted plan toward the Sprint Goal, not merely a list of yesterday's tasks.

### 11.3. During Sprint Review

The Scrum Team and stakeholders inspect the Increment and progress toward the Product Goal. Flow data explain **completion capability** and waits; usage data evaluate **real value**.

For example, throughput rises yet learners still cannot open lesson one due to permission bugs. That flow uptick cannot be called a product success; prioritize fixing quality and checking underlying assumptions.

### 11.4. During Sprint Retrospective

The team may notice Verification overloaded for three Sprints and trial lowering Development WIP or pulling integration tests earlier. Then compare:

- Work item age and cycle time for comparable items.
- Items blocked in Verification.
- Increments genuinely meeting DoD.
- Regression defects and post-release quality.
- Workload sustainability.

If lowering WIP leaves items neglected or creates imbalanced capacity, adjust the policy. **A WIP limit is an improvable operating hypothesis**, not a permanent number.

### 11.5. What Not to Confuse Between the Two Frameworks

| Aspect | In Scrum | In Kanban |
|---|---|---|
| Primary focus | Create value via Increments toward the Product Goal in Sprints | Optimize value flow through a defined workflow |
| Selection timing | Developers select PBIs at Sprint Planning, adapting plans within Sprint | Pull/replenish items per policies and flow capacity |
| WIP limits | Not a mandatory element named specifically in the Scrum Guide | WIP control is a core component of Definition of Workflow |
| Completion | Increment satisfies Definition of Done | Item meets defined finish point and completion policies |
| Measurement | Scrum mandates neither velocity nor specific charts | WIP, throughput, work item age, cycle time are minimum flow metrics |

**Combining Kanban with Scrum does not drop the Sprint Goal or DoD.** When a Scrum Team uses pull, it preserves Scrum's accountabilities and commitments.

## 12. End-to-End Scenario: From "Everyone Busy" to "Consistent Weekly Completions"

> **Hypothetical example for learning.** Work volumes, limits, durations, and outcomes here are illustrative data, not measurements of a real team or mandatory Kanban thresholds.

A six-person team builds enrollment and learner-support features. Incoming requests include:

- Bugs in course access permissions.
- User stories for new registration flows.
- Requests to improve error messages.
- Technical work supporting testing and operations.

Previously, the team handed a new item to any Developer who finished coding. QA got swamped at week's end, bugs surfaced late, and releases missed forecasts.

### 12.1. Mapping Current State and Defining Flow

The team agrees on:

~~~text
Product Backlog -> Ready -> Development -> Verification -> Done
                              WIP 3            WIP 2
~~~

Illustrative policies:

| Element | Team Agreement |
|---|---|
| Start point | When item is pulled from Ready into Development |
| Finish point | When it meets product quality standards and Done policy |
| Development | Max 3 items |
| Verification | Max 2 items |
| Blocked items | Flagged and still counted in WIP until leaving system per policy |
| Pull order | By product priority and service risk; pull only eligible items |
| Urgent work | Separate policy for severe impact, announcing affected work |
| Flow check | Daily inspect items near Done, blockers, and item age; tune policies periodically |

The team does not assume total WIP = 5 fits forever. It is a **trial** level suited to current size and verification capacity, to be evaluated before keeping or adjusting.

### 12.2. A Morning with a Full Board

Start of day:

| Column | Items | Status |
|---|---|---|
| Ready | R1 — enrollment error alerts; R2 — topic filter; R3 — email tuning | Not started |
| Development | D1 — lesson access; D2 — enrollment status; D3 — email integration | 3/3, D3 blocked by environment |
| Verification | V1 — free enrollment; V2 — course-list permissions | 2/2 |

A Developer finishes coding D1 and suggests pulling R1. Under policy, **not yet**: D1 remains in Development and Verification is full.

The team decides:

1. Help finish V1 by quickly fixing a test-data bug.
2. When V1 meets Done, Verification opens one slot.
3. Verification pulls eligible D1.
4. Development opens one slot and pulls R1 if eligible by priority order.
5. D3 stays blocked and remains in WIP; the team assigns someone to resolve the environment issue.

Thus new starts connect directly to **real completion steps**, not merely a coder feeling idle.

### 12.3. Prioritizing Work Near Done

V2 reveals a permission bug: account A can view an item belonging to account B. This is a severe risk. The team must not move V2 to Done to free Verification. Per policy, Developers collaborate to fix it, assess impact, and re-run verification.

This may slow down R2, yet it protects user outcomes and product quality. **Pull never overrides risk evaluation**, nor justifies skipping checks to boost throughput.

### 12.4. Reading Data After Several Weeks

Suppose before the change, comparable items frequently stayed open over 12 days, waiting in Verification. After controlling WIP and improving the environment, the team observes fewer high-age items and steadier Done completions. Even so, check:

- Are compared item types genuinely similar?
- Did started and Done definitions stay unchanged?
- Did staffing, priorities, or incident rates shift at the same time?
- Were all quality checks still executed thoroughly?
- Do learners experience fewer permission errors and smoother enrollment?

You cannot claim **WIP reduction alone caused all improvement** if environments and test automation improved concurrently. A more practical conclusion is that **the bundle of changes showed positive signals**, warranting continued trials and monitoring.

### 12.5. What If Pulling Leaves Someone Without Specialty Tasks?

A frontend Developer may find no ready UI story while flow stalls in API verification. The team can discuss:

- Can they help reproduce UI–API bugs or prepare test data?
- Can they pair with another specialist to learn bounded verification work?
- Are there code reviews, decision records, or flow-related tech debt needing attention?
- Is there valuable skill-fit improvement work that adds no unfinished product WIP?

If no suitable work exists immediately, that is **information about skill distribution and workflow design**. Never fabricate low-value items just to keep utilization charts full.

### 12.6. Reporting to Stakeholders

Instead of:

> "All Developers are busy; 15 features started."

The team can report:

> **Completed:** enrollment and permission flows met Done standards.  
> **In progress:** 5 items inside the system within WIP limits.  
> **Bottlenecks:** email integration environment and access-control verification.  
> **Decision:** prioritize clearing bottlenecks and finishing open work before pulling new items.  
> **Forecast:** based on current throughput/cycle time and assumptions; updated once dependencies clear.  
> **Value to monitor:** learners register and enter first lessons with proper permissions and fewer support tickets.

This helps leaders understand **what creates value, what blocks progress, and where support helps**, rather than counting busy heads.

## 13. Exercise: Designing a Pull System for Your Team

### 13.1. Pick a Small Trial Scope

A team new to Kanban need not overhaul its entire process at once. Pick **one workflow**: user-impacting bug fixes, one type of user story, or operational changes.

Document:

1. Which work item types travel through the flow?
2. When does an item formally start and finish?
3. Which states and waits exist in reality?
4. What is current WIP, and where do items stall?
5. Who decides priorities and urgent items?
6. What criteria let the next step pull an item?
7. Which quality standards and obligations must hold?
8. What data will be gathered over several weeks for review?

### 13.2. A Pull Policy Ready to Apply

~~~text
WORKFLOW NAME:
  [Example: Bugs and user stories for enrollment flow]

STARTED:
  [When item is pulled from Ready to Development]

FINISHED:
  [When item meets Done policy / applicable DoD]

STATES AND WIP:
  Ready:
  Development: limit __
  Verification: limit __
  Done:
  Total WIP (if used): __

PULL CONDITIONS:
  - Receiving step has capacity/slot per policy.
  - Upstream item satisfies transition conditions.
  - Priority and work type fit.
  - No skipping quality/security controls.

WHEN BLOCKED:
  - Flag clearly, keep in WIP per boundaries.
  - Log reason, unblocking owner, review timestamp.
  - Do not automatically pull replacements exceeding limits.

WHEN URGENT:
  - Define when expedite applies.
  - Who can authorize it.
  - How impact on open work is communicated.

MEASUREMENT:
  - WIP, throughput, work item age, cycle time.
  - Relevant quality and user outcomes.

REVIEW POINT:
  [After how many cycles / upon which signals]
~~~

This is a **practice template**, not a mandatory Kanban form. Fill in policies fitting your context rather than copying example limits.

### 13.3. Four-Week Trial Plan

| Week | Actions | Evidence to Observe |
|---|---|---|
| **1 — Make reality visible** | Map workflow, start/finish points, WIP count, wait times, Done quality | Shared view of current state; surface waits or hidden WIP |
| **2 — Control new starts** | Trial WIP limits and downstream pull; flag blocked work properly | Fewer new starts when downstream is full; clearer finishing help |
| **3 — Improve bottleneck** | Pick one high-impact barrier: environment, tests, approvals, item slicing | Evidence in wait time, defects, or completion ability |
| **4 — Review and adapt** | Inspect WIP, age, cycle time, throughput, quality, user feedback | Decide whether to keep/change limits, policies, or workflow boundaries |

Four weeks may not yield enough data for statistically reliable SLE percentiles. Early on, prioritize **consistent measurement and transparent assumptions** before presenting statistics as promises.

## 14. Common Misconceptions

### Misconception 1: "Pull work whenever someone is free"

One free person does not mean the next step or whole system has capacity. Pulling more when QA is full usually just inflates queues.

**Correction:** Inspect WIP, congested steps, and near-finished items before starting new work.

### Misconception 2: "Kanban means having a To Do–Doing–Done board"

Visual boards help yet fall short without policies, WIP controls, start/finish boundaries, and flow metrics.

**Correction:** Publish a Definition of Workflow and practice real pull policies.

### Misconception 3: "Every column must always sit at its WIP limit"

WIP limits are upper bounds or control mechanisms, not fill-quotas. Being below limit can be completely healthy.

**Correction:** Focus on finishing valuable items and clearing bottlenecks; never pull unready work to fill columns.

### Misconception 4: "Blocked items don't count as WIP"

Blocked items have started and are not yet finished within workflow boundaries.

**Correction:** Flag clearly, keep in WIP, and address causes; if changing policy, state measurement impact explicitly.

### Misconception 5: "If testing is full, push items there anyway and open new work"

This dumps work into unbounded queues, raising work item age and delaying feedback.

**Correction:** When downstream cannot accept, help unblock it or wait for a proper pull signal.

### Misconception 6: "Pull means grabbing whichever item I feel like"

Available capacity is necessary, not sufficient for priority. User impact, risk, and obligations still govern selection.

**Correction:** Use replenishment policies and transparent ordering authority.

### Misconception 7: "Lower WIP is always better"

Limits set too low or misaligned with item types can cause interruptions, poor collaboration, or inability to absorb incidents.

**Correction:** Treat limits as hypotheses; tune using throughput, cycle time, quality, and actual capacity.

### Misconception 8: "Every urgent request bypasses the limit"

When anyone can apply an urgent tag, WIP policies collapse and routine work faces constant disruption.

**Correction:** Define expedite and exceptions, authorization, caps, and transparent trade-offs.

### Misconception 9: "Average time is a commitment for every item"

Average cycle time hides variance, open items, and extreme cases.

**Correction:** Inspect distributions, work item age, and probabilistic SLEs; state data limits.

### Misconception 10: "Higher throughput means higher value"

Splitting tickets finer, skipping tests, or closing early can boost throughput without delivering more user value.

**Correction:** Uphold Done definitions and inspect outcomes and post-release defects alongside flow metrics.

### Misconception 11: "Kanban forces dropping Scrum and Sprints"

A Scrum Team can use Kanban practices to improve flow transparency while keeping the Sprint Goal, DoD, and Scrum events.

**Correction:** Pick practices that solve real problems rather than switching frameworks for trends.

### Misconception 12: "Kanban automatically fixes organizational bottlenecks"

WIP limits highlight missing QA environments or slow approvals; they do not automatically supply infrastructure or authority.

**Correction:** Bring data to decision-makers, invest technically, change policies, and track results.

### Misconception 13: "If not pulling new work, staff contribute nothing"

Helping fix defects, test, review, unblock, or improve the system often creates more value than opening more code.

**Correction:** Evaluate system outcomes and collaboration instead of individual busyness metrics.

### Misconception 14: "Moving a card completes the flow"

Cards can move columns while still unintegrated, unverified, or undeployed.

**Correction:** Transition policies must rest on verified behavior and evidence, not board clicks.

### Misconception 15: "With WIP limits, backlog refinement isn't needed"

Pull governs starts, yet pulling oversized, vague, or low-value items still slows the system down.

**Correction:** Pair refinement, slicing, acceptance criteria, and selection policies with WIP control.

## 15. Practice Exercises

### Exercise A — Should We Pull a New Item?

A system has **Development limit = 3**, **Verification limit = 2**. On the board:

- Development: D1, D2, D3 (full); D1 finished coding and awaits verification.
- Verification: V1, V2 (full).
- Ready: R1 is high priority and well-defined.

The Developer on D1 says they are "free" and wants to pull R1.

**Task:** Under the lesson's pull policy, should R1 be pulled right away? Describe a valid sequence of events allowing R1 into Development.

<details>
<summary>Suggested Answer</summary>

Do not pull immediately because Development is 3/3 and Verification is 2/2. First help V1 or V2 reach Done; Verification opens one slot and pulls eligible D1. Development drops to 2/3, at which point R1 can be considered based on priority and capacity. Finishing coding does not mean D1 left the workflow or met DoD.

</details>

### Exercise B — Does Blocked Free Up WIP?

Development limit = 2, holding D1 and D2. D2 is blocked awaiting partner system access. A manager suggests moving D2 to an off-board "Blocked" column, counting Development as 1/2, and pulling R1.

**Task:** What is wrong with this reasoning? Propose three responsible actions.

<details>
<summary>Suggested Answer</summary>

Because D2 has started and is not Done, it still counts as WIP inside workflow boundaries despite a Blocked label. Hiding it off-board artificially lowers metrics and masks wait time. Flag D2, identify who grants access and when they will reply, assist unblocking or adjust scope with authorization. If taking a replacement item, apply an explicit exception policy and disclose WIP and impact; never silently erase history.

</details>

### Exercise C — Explaining Little's Law

A team averages about 10 items in WIP and 2 items/day in throughput over a relatively stable period.

**Task:** Compute average system time using Little's Law. Can we conclude capping WIP at 5 guarantees every item finishes in 2.5 days?

<details>
<summary>Suggested Answer</summary>

Under the average relation L = λW, mean duration is roughly 10/2 = 5 days assuming suitable stability, boundaries, and data. We cannot conclude cutting WIP to 5 guarantees every item in 2.5 days: throughput can change, work varies, and Little's Law does not predict individual items. Trial the policy and observe actual cycle time, throughput, WIP, and quality.

</details>

### Exercise D — SLE and Nearly Overdue Item

An illustrative SLE for an item type is **85% finished in 9 days**. One item sits open on day eight, unfinished while waiting for security testing.

**Task:** Should we declare it definitely late or skip security testing to hit day nine? What should the team do?

<details>
<summary>Suggested Answer</summary>

No. SLE is a probabilistic expectation, not an absolute per-item deadline. Watch work item age, wait reasons, collaboration or early test-prep options, and update forecasts if needed. Never skip applicable security controls to improve metrics. If the dependency sits under organizational authority, escalate to someone empowered to resolve it.

</details>

### Exercise E — Urgent Work Cutting In

The team keeps WIP within limits. A critical incident allows some learners to see unauthorized data. Simultaneously, a senior manager asks to change the homepage color today.

**Task:** Which item may qualify as expedite? What policies prevent every executive request from becoming an emergency?

<details>
<summary>Suggested Answer</summary>

Unauthorized data exposure may qualify as urgent due to security and user impact; respond via incident procedures and authorized roles. Changing homepage color does not become expedite merely because a senior person requested it. Policies need severity criteria, authorization rules, caps on urgent work, rules for pausing/adjusting open work, impact notices, and post-incident reviews.

</details>

### Exercise F — Measuring Properly When Moving from Push to Pull

In four weeks before limiting WIP, a team finished many tiny tickets while users still waited for a working enrollment feature. After limiting WIP, Done ticket count dipped slightly, yet an end-to-end quality enrollment flow shipped for user testing.

**Task:** Can we conclude the pull system performed worse because ticket throughput fell? Name at least four signals to read together.

<details>
<summary>Suggested Answer</summary>

No. Ticket counts vary with slicing, Done definitions, and size. Inspect cycle time of comparable items, WIP and work item age, real DoD-compliant Increments, post-release defects, user enrollment completion rates, and early feedback speed. If item slicing changed, disclose that when comparing throughput.

</details>

### Exercise G — Combining Pull and Scrum

A Scrum Team selects six PBIs in Sprint Planning with a clear Sprint Goal, and also sets Development WIP limit = 2.

**Task:** Is selecting six PBIs contradictory when only two may be in Development at once? What should Daily Scrum inspect?

<details>
<summary>Suggested Answer</summary>

No contradiction. Six PBIs are the Sprint's forecasted selection; limit = 2 governs how many PBIs stay in Development simultaneously. Developers pull more as slots open, guided by the Sprint Goal and policies. Daily Scrum can look right to left from near-Done items, address blocked items, check WIP and work item age, and adapt the Sprint Backlog toward the Sprint Goal—not merely deliver individual status updates.

</details>

### Exercise H — Choosing an Initial WIP Limit

A team has three Developers, one QA specialist, one shared integration environment, and volatile request flow. They ask, "Should every column limit equal headcount?"

**Task:** Propose a process to pick initial limits and verify them after a few weeks. Why is there no universal one-person = one-item formula?

<details>
<summary>Suggested Answer</summary>

First clarify start/finish points, states, open items, blockers, testing capacity, and work types. Trial limits tailored to observed flow and bottlenecks, publish pull policies, and track WIP, item age, cycle time, throughput, and quality. When testing bottlenecks, setting column limits by headcount still builds queues. Moreover, items vary in size/complexity, people share resources, support tasks arise, and slack capacity is needed.

</details>

## 16. Pull System Self-Assessment Checklist

Use these questions against **a real workflow**, not merely a neatly drawn board:

1. Does the team know which work item types belong to the tracked workflow?
2. Are start and finish points clear enough to calculate WIP, cycle time, and work item age?
3. Do board states reflect actual work steps and real waiting periods?
4. Are pull policies for each step understood and applied consistently?
5. Are explicit WIP controls in place rather than an unlimited Doing column?
6. When a step is full, does the team prioritize finishing or unblocking instead of pushing work forward?
7. Does an idle person automatically pull more work regardless of system capacity?
8. Do blocked items stay visible and remain in WIP per published boundaries?
9. Do "Waiting for QA" or "Waiting to Deploy" queues hide unfinished WIP?
10. When a slot opens without ready items, does the team respond honestly instead of faking state moves?
11. Are priority policies and decision authorities explicit?
12. Do urgent items have clear definitions, authorization, and exception management?
13. Does the team proactively watch work item age before items become critical issues?
14. Is the SLE, if used, evidence-backed or explicitly marked as an initial assumption to calibrate?
15. Is throughput counted from Done items under a consistent policy?
16. Are ticket splits or column moves gaming metrics without adding value?
17. Are testing, security, and operational steps reflected in completion criteria?
18. If using Scrum, are the Sprint Goal and Definition of Done still respected?
19. Are cross-functional skills and organizational dependencies factored into WIP limits?
20. After trialing new policies, does the team evaluate data and adjust purposefully?

If many answers lack evidence, start with **one frequent blocker or one high-WIP column**. Clarify one pull policy, trial a sensible limit, inspect results, and expand where genuinely helpful.

## 17. Key Takeaways

- **Pulling work** means starting or advancing work when the receiving stage and system have policy-compliant capacity, rather than pushing work just to keep individuals busy.
- **Individual capacity differs from stage capacity and system capacity.** One idle Developer does not prove QA or the full workflow can absorb more.
- **Definition of Workflow** must clarify work types, start/finish points, states, WIP controls, transition policies, and SLE. Kanban does not require all boards to look alike.
- **WIP limits surface bottlenecks**, rather than acting as fill quotas; adjust them from real evidence. Blocked items remain started-but-unfinished work within measurement boundaries.
- **Priority and capacity are separate decisions:** having space does not mean a suitable item is ready; urgent items are not automatically ready for full implementation.
- **Use the four flow metrics together:** WIP, throughput, work item age, cycle time. SLE and Little's Law aid reasoning without promising guarantees per item.
- **Build testing, integration, security, and quality into the workflow.** Dragging cards neither creates a finished Increment nor delivers user value.
- **Kanban can complement Scrum and XP:** managing flow and WIP while preserving Sprint Goals, DoD, and engineering practices for fast feedback.
- **A healthy system is not the one starting the most work.** Watch genuinely finished software, waiting times, quality, and users achieving their goals.

Before picking up another item, ask: **"Does the receiving step have room and capability to process it? Is the item eligible, properly prioritized, and able to reach Done? Or should we help finish an open item first?"** That is how pulling work based on available capacity reduces congestion, speeds feedback, and delivers value more steadily.

## Guiding References

- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/): Definition of Workflow, WIP control, explicit policies, SLE, and the four minimum flow metrics.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/): valuing working software, customer collaboration, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html): frequent delivery, technical excellence, and sustainable pace.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html): Product Goal, Sprint Goal, Definition of Done, and Scrum Team self-management when combining Kanban.
- [Kanban University — Kanban Method](https://kanban.university/kanban-guide/): further reading on pull practices, service policies, and evolutionary improvement in organizational contexts.
- [Agile Alliance — Glossary](https://agilealliance.org/agile101/agile-glossary/): Agile concepts, flow, and complementary practices.

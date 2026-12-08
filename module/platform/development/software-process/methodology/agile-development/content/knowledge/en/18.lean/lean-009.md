# Optimizing the Whole System and Recognizing the Harm of Local Optimization

> **Chapter:** Lean  
> **Module:** **AGILE_DEVELOPMENT** — applying Agile values and principles to adaptive software development through early feedback, incremental product delivery, and continuous improvement; practicing user stories, backlogs, Scrum, Kanban, XP, and workflow measurement for effective collaboration.

A programming team increases coding speed by 40%, yet customers still wait three weeks for features. Testers have dozens more waiting items, operations deploys only at month-end, and late-caught defects force coders to constantly revisit past work. Each department's report can look prettier, yet **time from need to value does not shrink—in fact it may grow**.

That is a classic symptom of **local optimization**: improving a metric or output for one person, team, or isolated step without examining impact on the entire system. In **Lean** thinking, the better path is **optimize the whole**: clarify what value customers need, track the whole workflow, pinpoint what blocks value delivery, and improve without dumping waste or risk onto the next step.

Lean does not mean "cut every activity that does not directly build features" or "keep everyone 100% busy." Safety testing, critical reviews, learning time, business alignment, and incident buffers can be **essential investments** for a reliable value-delivery system. This lesson offers mental models, data, and practice scenarios to see the difference between **one fast department** and **a product delivering real value well**.

## 1. Learning outcomes

After this lesson, you can:

1. Explain **optimizing the whole** in Lean and why local success does not automatically create product success.
2. Map a **value stream** from user need to receiving and verifying value; distinguish execution time, wait time, work in progress, and rework.
3. Spot anti-patterns: starting more work, pushing work downstream, chasing ticket counts, maximizing utilization, dropping tests for speed, excessive handoffs.
4. Analyze bottlenecks using **WIP, throughput, cycle time, lead time, work item age**, time distributions, and value/quality metrics.
5. Propose bounded improvement experiments with guardrails and ways to measure **whole-system** impact, not just one column.
6. Connect Lean with **Scrum, Kanban, and XP** to create useful, reliable software able to change on feedback.

## 2. What is "the whole system" in software development?

**The system** here is not merely source code or runtime infrastructure. It is the network of people, processes, tools, decisions, dependencies, and feedback loops turning a need into an outcome.

For a consultation booking feature, the system may include:

- Users expressing issues and product people identifying value.
- Product Owner or product owner-equivalent ordering priorities.
- Design, Developers, QA, and operations clarifying, building, verifying, and releasing changes.
- Partner APIs, security policies, test environments, and approval workflows.
- CI/CD tooling, usage telemetry, support systems, and mechanisms to learn from bugs.

Every connected piece can affect **how long customers wait**, **whether features match needs**, **usage quality**, and **future adaptability**. Improving Developers' IDEs alone while ignoring API-access waits may leave the overall customer experience unchanged.

### 2.1. Distinguishing three goal levels

| Goal level | Example | When useful? | Limit if used alone |
| --- | --- | --- | --- |
| **Work at one step (local)** | PRs reviewed per day, unit test runtime. | Diagnosing a specific bottleneck and testing technical fixes. | Can pile work onto downstream steps. |
| **End-to-end value delivery flow** | Time from request acceptance until users can safely use it. | Spotting waits and controlling delivery capability. | Fast delivery does not guarantee **building the right thing**. |
| **Product and system outcomes** | Successful booking rate, data errors, satisfaction, ability to ship changes. | Verifying the product genuinely creates and sustains value. | Needs multi-angle views, has lag, influenced by external factors. |

**Optimizing the whole** requires observing all three levels, especially linking local metrics to **the value stream and outcomes**. This does not mean deleting all step-level metrics; it means **never treating one local metric as the supreme goal**.

### 2.2. Optimizing the whole does not mean optimizing every part at once

A misconception is that "optimizing the whole" means raising output across every team simultaneously. In reality:

- When **testing is the bottleneck**, faster coding may only push more work into the test queue.
- When **customer needs are unclear**, speeding up both coding and testing can just create more unused features.
- When **production incidents eat most capacity**, investing in reliability can deliver more value than adding short-term features.

Teams should find **the leverage point with the greatest impact on whole-system outcomes right now**, rather than spreading improvement budgets evenly across every stage.

### 2.3. System boundaries dictate what teams see

If a workflow measures only **coding start to merge**, backlog wait time, clarification, and release waits vanish from reports. Therefore, before using numbers, ask:

1. **Who** is waiting for value?
2. Does **start** begin at request intake, acceptance, or development start?
3. Is **finish** code merge, meeting Definition of Done, release, or user outcome?
4. Which **quality and operational constraints** sit outside the measured boundary?

A system may track several metrics with different boundaries, provided they are **clearly named and explained** to prevent apples-to-oranges comparisons.

## 3. Lean and the seven Lean Software Development principles

Lean originated from production-system improvement thinking and spread across industries. In software development, a common set of Lean Software Development principles is framed as:

| Principle | Practical question | Connection to Agile |
| --- | --- | --- |
| **Eliminate waste** | What work and waiting fail to help create, protect, or verify value? | Cut unneeded work, small slices. |
| **Build quality in** | How do we stop bugs early instead of mass-fixing at the end? | Definition of Done, TDD, CI, early tests and feedback. |
| **Create knowledge** | Which high-impact assumptions need testing? | Discovery, bounded spikes, Increment reviews, empiricism. |
| **Defer commitment** | Which hard-to-reverse decisions can wait for better info without missing windows? | Adaptive planning, modifiable design. |
| **Deliver fast** | How do we shrink time to feedback while upholding standards? | Incremental delivery, small batches, CI/CD, Kanban flow. |
| **Respect people** | Do workers have conditions, autonomy, and environment to improve? | Collaboration, psychological safety, self-management, sustainable pace. |
| **Optimize the whole** | Does an improvement here help the whole stream and users? | Connect Product Goal, backlog, flow, outcomes, and quality. |

These principles are a **thinking framework**, not seven Scrum events or a mandatory Sprint checklist. This lesson centers on the final principle while connecting the other six: **optimizing one stage's throughput by cutting quality or burning people out undermines whole-system optimization**.

### 3.1. "Defer commitment" differs from deferring responsibility

Never twist "defer commitment" into an excuse to dodge decisions. When unsure if a partner API supports retries, a team can hold two design options within a short timebox and decide once results arrive. Yet if a bug is losing user data, **act immediately within authority**—never wait for extra research in the name of deferral.

Small, reversible decisions can be tested early; hard-to-reverse choices warrant stronger proof. The aim is **keeping useful options open until the right time**, not maximizing undecided items.

### 3.2. Eliminating waste does not mean cutting people

Words like "waste" and "efficiency" get misread as cutting staff or tracking every working minute. In Lean software, focus on **cutting friction and unnecessary work** so people have time for problem solving, learning, and improving.

A QA engineer catching a severe data bug early **creates value**, even without adding a new UI button. Two engineers reviewing a design together **are not automatically double waste**; it can cut bugs and downstream dependencies.

## 4. Mapping the value stream: seeing total time from request to value

### 4.1. Example of a workflow before improvement

Suppose a user story "allow rescheduling a consultation" passes through these steps:

| Step | Active work time | Wait time before/after step | What typically happens? |
| --- | ---: | ---: | --- |
| Clarify requirements | 2 hours | 3 days | Waiting for business-rule owner confirmation. |
| Development & unit tests | 10 hours | 1 day | Waiting for an available Developer. |
| Code review | 2 hours | 4 days | Reviewers busy with many other PRs. |
| Integration testing | 4 hours | 2 days | Environments and test data unready. |
| Deployment / release | 2 hours | 3 days | Waiting for scheduled release window. |

Total active time in the table is **20 hours**; total wait time is **13 days**. Assuming 8-hour workdays and **all waiting time measured in working days**, modeled total time is:

\[
\text{Total time}=20+13\times8=124\text{ working hours}
\]

Direct processing ratio:

\[
\text{Illustrative flow efficiency}=\frac{20}{124}\times100\%
\approx16.1\%
\]

**This is hypothetical data**, illustrating only how mapping works. Real workflows involve parallel tasks, multiple handoffs, calendar vs. working hours, and blurry boundaries between "work" and "wait." Never use this calculation to score individual productivity. What stands out is **waiting time vastly exceeding active hands-on time**.

### 4.2. What if coding alone speeds up?

Suppose a new tool cuts development time from **10 hours to 5 hours**, while all waiting and other stages stay unchanged.

Total time drops from **124 to 119 hours**, or about **4.0%**. Coding 50% faster **does not make the whole flow 50% faster**. If the tool adds bugs or harder reviews, gains may vanish entirely.

Conversely, if the team collaborates to cut **review waiting time from four days to one day**, the model saves **24 wait hours**. Total flow time falls from 124 to ~**100 hours**, nearly **19.4%** with everything else constant.

**Lesson:** Pick improvements based on **time and risk customers actually bear**, not whichever department can easily claim "higher speed."

### 4.3. What does Value Stream Mapping (VSM) involve?

A **value stream mapping** session can follow this sequence:

1. Pick **one concrete item type and outcome** (e.g., small user story from acceptance to release).
2. Select a few recently completed items to **trace real flow**, rather than sketching an idealized paper flow.
3. Mark start/end points and every step/queue; log active time, wait time, handoffs, rework rates.
4. Identify decision owners, dependencies, mandatory safety/security checks.
5. Ask where flow slows most or generates most bugs; separate symptoms from causes.
6. Pick one bounded improvement, re-measure **the entire flow**, plus outcome and quality signals.

~~~mermaid
flowchart LR
    A["User need"] --> B["Clarify / prioritize"]
    B --> C["Wait for capacity"]
    C --> D["Develop + early tests"]
    D --> E["Review queue"]
    E --> F["Integration testing"]
    F --> G["Wait for release"]
    G --> H["Users receive value"]
    H --> I["Feedback and outcome measurement"]
    I -. "Update priorities" .-> B
~~~

Diagrams can include rework loops when bugs surface: Review sends back to dev, testing spots incompatibilities, product feedback alters user stories. **Rework loops** must be recorded, not erased from the map to create a fake "clean flow."

### 4.4. Distinguishing flow efficiency from resource utilization

- **Flow efficiency:** Ratio of time an item is actively worked on vs. total time inside the declared flow boundary.
- **Resource utilization:** Ratio of a resource's capacity (people, systems, servers) currently in use.

A team can have **very high utilization** alongside **low flow efficiency**: everyone busy, tickets queuing everywhere. Forcing utilization to 100% leaves little capacity to absorb variability and builds long queues. Still, no single "ideal" utilization fits every environment; consider work types, variability, deadlines, and spare-capacity costs.

## 5. Seven wastes in Lean software and their system-wide harm

A common Lean software waste classification covers: **partially done work, extra features, relearning, handoffs, delays, task switching, and defects**. Categories prompt questions; they do not replace assessing whether **an activity genuinely serves value or quality**.

| Waste | Manifestation in software | Whole-system harm | What teams can try |
| --- | --- | --- | --- |
| **Partially done work** | Many unmerged branches, stories awaiting test. | Effort locked up; integration risk and time to value rise. | Limit WIP, slice small, prioritize finishing. |
| **Extra features** | Building capabilities lacking value proof or unused. | Raises build, test, ops, and maintenance costs. | Discovery, outcome tracking, drop/defer low-value ideas. |
| **Relearning** | Forgetting decision reasons, repeat bugs, siloed knowledge. | Wastes investigation time and grows dependencies. | Just-enough decision records, tests, sharing, pairing. |
| **Unnecessary handoffs** | Every change crosses multiple queues for unclear sign-offs. | Waiting, lost context, miscommunication bugs. | Cross-functional skills, clear policies, sufficient info transfer. |
| **Delays** | Waiting on environments, permissions, reviewers, or business replies. | Long lead time despite small total work effort. | Surface blockers, shrink batches, safe self-service. |
| **Task switching** | Everyone juggling many tickets, constantly interrupted. | Cuts focus, adds context-recovery time and errors. | Lower WIP, urgent-work policies, protect focus time. |
| **Defects** | Regressions, bad data, missing criteria or tests. | Rework, support load, lost trust, user harm risk. | TDD, CI, early tests, reviews, systemic root-cause fixes. |

### 5.1. Do not turn "waste" into personal judgment

If a Developer gets interrupted ten times by urgent requests, the root cause may lie in **intake management**, not an individual "lacking focus." If reviews stall on one approver, the cause may be **permission policies**, missing knowledge sharing, or necessary constraints.

Lean asks **what system conditions created the waiting/rework** before blaming workers inside the system.

### 5.2. Do not delete quality-protecting steps

Security reviews on sensitive-data products can be necessary. What deserves optimizing is **preparing complete records, automating automatable checks, and shrinking queue waits** while keeping vital controls. Deleting reviews just to boost speed metrics can break the product and trigger far bigger costs.

Likewise, retrospectives, onboarding, and knowledge sharing may not build a feature instantly, yet help the system **prevent repeat bugs, cut dependencies, and sustain long-term capability**.

## 6. Bottlenecks: where local improvements most affect the whole flow

A **bottleneck** is the step or resource currently constraining the system's work throughput under present conditions. This aligns closely with **Theory of Constraints (TOC)**: find the system constraint, organize other work around it, elevate it, and keep checking since constraints shift.

### 6.1. Three-stage throughput example

Suppose a simple flow has three steps with **illustrative capacities**:

| Step | Capacity when supplied enough work |
| --- | ---: |
| Development | 10 items/week |
| Review + Testing | 4 items/week |
| Release | 8 items/week |

In this simple model, the flow cannot sustainably finish faster than **Review + Testing: 4 items/week**, if every item must traverse all three steps with unchanged work types.

If Development jumps from **10 to 15 items/week**, the whole system still delivers roughly **4 items/week** under those conditions. The rest piles up in the Review queue; **department output rose, system output did not**.

### 6.2. Impact of pushing excess work into a bottleneck

Suppose a team **starts 7 items/week** and **finishes only 4 items/week**. If unchanged, net backlog inside the system grows by about:

\[
7-4=3\ \text{items per week}
\]

After four weeks, inventory can swell by **12 items** over baseline in a model without cancellations/detours. With rising WIP, item age and completion-time volatility usually become problems. This is a simple assumption to illustrate dynamics, not a precise forecast for variable real work.

**Do not solve by:** pushing development to pull even more work or urging Reviewers to "work harder" without adjusting the system.

**Can improve by:**

1. Stopping upstream steps from pushing work beyond finishing capacity.
2. Prioritizing helping items inside/waiting at the bottleneck pass with full quality.
3. Splitting items smaller, preparing clear review and test conditions.
4. Safely expanding bottleneck capacity: pairing, automated checks, cross-skilling, or cutting handoffs.
5. Measuring **whole-flow throughput, WIP, cycle time, and bugs** afterward.

### 6.3. Improving a bottleneck shifts the constraint elsewhere

Suppose after test automation and shared reviewing, Review + Testing capacity rises from **4 to 6 items/week**, while Release holds at 8. With matching work supply, theoretical flow throughput can climb toward **6 items/week**. Now check where another constraint emerges—such as integration environments, release, or value discovery.

Investing to push every stage to 15 items/week immediately may be unnecessary. Whole-system thinking helps choose **the next improvement yielding real gain** rather than launching unfocused across-the-board optimization drives.

### 6.4. Do not confuse stable bottlenecks with temporary spikes

One week of a Reviewer on leave causing a queue spike is not necessarily a long-term workflow constraint. Reassigning people purely off one week's numbers can starve development the following week.

To locate real bottlenecks, examine:

- Multi-week trends and breakdowns by item type.
- Per-step WIP, work item age, blocked rates.
- Nominal vs. real capacity factoring leave, defects, and urgent interruptions.
- Dependencies or rules forcing work to wait.
- Effects of trial improvements on **the entire flow**, not just one step's duration.

**Bottlenecks shift over time**; improvements should remain empirical and re-evaluated.

## 7. High utilization, long queues, and multitasking costs

When a step stays 100% booked, even irregular arrivals, a trickier test case, or a brief incident will trigger queues. For variable knowledge work, **sensible capacity slack** helps the system respond and finish work faster.

### 7.1. A capacity-crunch example

Suppose a Reviewer handles roughly five items per week normally:

- If on average only three items/week reach Review, buffer exists to absorb swings.
- If arrivals average near five items/week, a seven-item week or an incident pulls the Reviewer away and builds a lasting backlog.
- If arrivals average above five items/week long-term, backlog swells unless flow structure changes.

This is not a rule that "every resource always needs 70% utilization." What matters is understanding **variability, urgency, transferability, and consequences of waiting**. Buffer time can serve reviews, incident fixes, skill learning, and risk control—not idle waste.

### 7.2. Optimizing busyness can cause paradoxes

A manager sees testers occasionally waiting for work and assigns them extra tasks on another team "to avoid waste." Later, when a key feature finishes coding, testers must finish the other team's tasks first. Product lead time lengthens even as tester utilization improves.

**Better question:** When adding work, what happens to completion time, quality, incident responsiveness, and product value?

### 7.3. Context switching is WIP's hidden cost

If a Developer juggles three items across three system areas:

- Every switch requires reloading old state and mental models.
- Changes linger longer on separate branches, raising merge conflicts.
- Debugging and reviews lose context.
- Feedback from an earlier story arrives after the worker moved elsewhere.

Parallel work is not always bad, yet **unintentional multitasking** slows completion. Lowering WIP, slicing smaller, pulling by capacity, and helping near-Done items are common countermeasures.

## 8. Little's Law: viewing relationships among WIP, throughput, and time

In a sufficiently stable flow system with consistent boundaries, **Little's Law** relates average work in the system, average completion rate, and average time an item spends inside:

\[
\text{Average WIP}
=\text{Average Throughput}\times\text{Average Time in System}
\]

Therefore:

\[
\text{Average Time}
\approx\frac{\text{Average WIP}}{\text{Average Throughput}}
\]

If a workflow holds **average WIP of 12 items** and **average throughput of 4 items/week**, the model gives **average time around 3 weeks/item**. If the team lowers WIP to **8 items** while keeping 4 items/week throughput under similar conditions, the model gives **around 2 weeks/item**.

This explains why **cutting work in progress** can improve time to value even without extra overtime hours.

### 8.1. Conditions and limits of Little's Law

- Quantities must share **system boundaries**: WIP of the exact workflow whose throughput and cycle time are measured.
- Arrival/departure rates and backlog cannot climb or shrink endlessly during analysis.
- Sufficient data and consistent definitions are required; items can vary in size and risk.
- It is an **average** relationship, not a reliable forecast for individual tickets.
- You cannot lower WIP by hiding items from tracking and claiming cycle time improved.

If new backlog constantly swells and incidents drag on, treating this ratio as a commitment formula misleads badly. Forecasting requires inspecting **cycle time distributions, work item age, priorities, capacity, and dependencies**.

### 8.2. Distinguishing two easily confused goals

**Cutting cycle time** targets how long items travel the workflow. **Raising throughput** targets how many items complete. They relate yet differ; sometimes lowering WIP improves cycle time before throughput visibly shifts. The higher goal remains **users receiving value and reliable system operation**.

### 8.3. Four flow metrics to examine together

| Metric | Practical definition | How it aids whole-system optimization |
| --- | --- | --- |
| **WIP** | Items started but not finished. | Reveals work held in flow and overload. |
| **Throughput** | Items completed per unit time. | Shows delivery rate, noting item types and sizes. |
| **Cycle time** | Start-to-finish duration for completed items. | Analyzes flow speed and wait distributions. |
| **Work item age** | Time from start to now for unfinished items. | Spots at-risk stalling items before they become historical stats. |

**Lead time** may count from request intake/logging to delivery, wider than cycle time if the workflow starts when Developers begin work. Publish definitions per team.

## 9. What does a locally helpful yet globally harmful improvement look like?

| Local "success" | Possible negative system impact | Additional checks needed |
| --- | --- | --- |
| Developers create more PRs per day. | Review/test overload, long-lived unmerged branches. | WIP, PR age, lead time to release, bugs. |
| QA runs more test cases by skipping hard result checks. | Severe bugs hit production, rework spikes. | Escaped bugs, recovery cost, task completion. |
| Ops reduces deploys to "cut risk." | Huge batches, slow feedback, hard rollbacks. | Batch size, change failure rate, recovery time. |
| PO starts more stories to please all stakeholders. | WIP spikes, Sprint Goal loses focus. | Outcomes, cycle time, unfinished items. |
| Engineers fix all "debt" via a full rewrite. | Delays valuable features, migration risks spike. | Unlocked value, change cost, rollback ability. |
| Support closes tickets super fast. | Customers reopen same issues or contact repeatedly. | First-contact resolution, reopen rate, UX. |
| Management forces ~100% utilization for all. | Fragile incident handling, growing queues, stress and bugs. | WIP, cycle time variance, incidents, sustainable pace. |

### 9.1. "Closing tickets fast" is not "solving the problem"

Suppose a payment bug is marked Done because a coder merged a patch. Yet regression tests failed, code never shipped, and customers still get double-charged. Closed-ticket counts rise while **value stays zero or negative**. Teams must agree on completion definitions and verify post-release outcomes.

### 9.2. Shifting waste to another group is not eliminating waste

To make Development look "light," a team might demand QA prepare all test data and debug environment errors; QA becomes the bottleneck and total flow time never shrinks. Or to shrink support handle time, an organization forces customers through confusing forms, shifting cost onto customers. **Optimizing the whole must count costs borne outside the team**.

### 9.3. Watch for delayed consequences

Cutting testing might boost throughput for one week, yet two months later create recurring bugs and firefighting costs. To avoid being fooled by short-term numbers, measure:

- Post-release bugs, incidents, and recovery capability.
- User task completion and support-contact rates.
- Effort to modify code areas after the "optimization."
- Delivery speed across subsequent cycles, not just the current one.

**Lean treats quality and future learning ability as part of value**, not side costs deferrable forever.

## 10. Picking whole-system goals before local solutions

An improvement effort can fail upfront if a team merely states "cut review time 30%" without knowing **why to cut it** and **what must not worsen**.

### 10.1. Three-layer goal template

Express goals across three layers:

1. **User/organizational outcome:** What task do customers finish faster and more reliably?
2. **End-to-end flow:** How long to move a useful change from accepted need to live usage?
3. **Guardrails:** Which quality, security, sustainability, cost, or compliance conditions must not degrade?

**Example for a booking system:**

> "Over the next improvement cycles, shorten time from accepting a booking need to live customer use, prioritizing changes that raise valid-booking completion rates without increasing double-bookings, security incidents, or recovery times."

This guides action far better than "backend team must finish more APIs," because it states **what customers get**, **the delivery path**, and **safety limits**.

### 10.2. Decision tree before proposing an improvement

~~~mermaid
flowchart TD
    A["Proposal to speed up one step"] --> B["Which user outcome does this step connect to?"]
    B --> C["Where is the end-to-end flow constrained?"]
    C --> D{"Is this a high-impact bottleneck?"}
    D -->|Unclear| E["Observe WIP, waits, item age, bugs"]
    D -->|Yes| F["Design small experiment"]
    E --> D
    F --> G["Measure full flow + outcomes + guardrails"]
    G --> H{"Real and safe improvement?"}
    H -->|Yes| I["Keep practice, spot next bottleneck"]
    H -->|No / unclear| J["Adjust or stop experiment"]
~~~

Processes must not wait weeks to fix an obvious bug. For safety issues or live user-impacting incidents, **prioritize harm reduction and act within authority**; improvement metrics and analysis run during and after response.

### 10.3. Designing balanced metrics

| Signal type | Example | What does it guard against? |
| --- | --- | --- |
| **Outcome** | Valid booking rate, support call volume, user results. | Shipping unwanted features rapidly. |
| **Flow** | Lead time to user, cycle time, WIP, throughput, wait times. | Optimizing one step while swelling queues elsewhere. |
| **Quality** | Regressions, duplicate transactions, incidents, recovery time. | Moving fast by cutting tests or risk controls. |
| **Learning** | Time from assumption to evidence/decision, rate of usefully disproven hypotheses. | Building full products before checking if users need them. |
| **Sustainability** | Firefighting capacity drain, on-call overload, knowledge-sharing capacity. | Hitting short-term goals via burnout and long-term tech debt. |

No huge dashboard is needed across every table. Pick **a few decision-relevant signals**, with clear definitions, adapting as system bottlenecks shift.

## 11. Goodhart's Law and turning metrics into targets

A classic measurement principle states: **when a measure becomes a supreme target, it ceases to reliably reflect what we wanted to measure**. In software, this appears quickly when ticket counts, story points, PRs, or individual busyness govern rewards.

### 11.1. Unintended reactions

| Maximized metric | Encouraged behavior | Whole-system harm |
| --- | --- | --- |
| **Story points/week** | Inflating estimates or artificially splitting tickets. | Pretty stats while users gain no extra value. |
| **Bugs closed** | Cherry-picking easy bugs, closing unverified, dodging hard ones. | Severe bugs linger and customers re-report them. |
| **PRs merged** | Tiny disconnected PRs or rubber-stamp reviews. | Integration burden, regressions, and release waits climb. |
| **Staff utilization** | Taking extra work so nobody has slack. | WIP and waits rise, responsiveness collapses. |
| **Average cycle time** | Hiding hard items, logging start late, closing Done early. | Bad forecasts; genuinely stuck items ignored. |
| **Deploy count** | Shipping trivial changes or skipping checks. | Lots of noise without outcome or reliability gains. |
| **Features delivered** | Prioritizing features over fixes, discovery, or debt reduction. | Quality and future adaptability erode. |

None of these metrics are inherently useless. They work when used **to learn and inform decisions**, not for one-sided rewards or punishment.

### 11.2. Reducing measurement harm

1. **Define boundaries clearly:** when do items start, finish, change status, get canceled?
2. **Pair counterbalances:** track speed with quality and outcomes; throughput with WIP and item age.
3. **Inspect distributions and outliers:** don't just average finished items; watch aging open items.
4. **Note work-mix shifts:** a month of complex incidents is not comparable to minor UI tweaks.
5. **Never rate individuals via team flow metrics:** metrics describe the system and dependencies.
6. **Encourage honest reporting:** if reported incidents drop because people hide them, that is not improvement.

### 11.3. Distinguishing "coding speed," "learning speed," and "value delivery speed"

A team can:

- **Code fast**, yet learn slowly by never interacting with users.
- **Experiment a lot**, yet never decide or deliver usable solutions.
- **Release often**, yet never know which outcomes improved.

Optimizing the whole means designing so **each small cycle yields either a usable result or evidence improving the next decision**. Timeboxed discovery need not produce a released Increment, yet must yield a decision; Increments must meet quality standards, not merely be test reports.

## 12. End-to-end example: a booking team optimizing the wrong places

Suppose a product team includes a Product Owner, Developers, QA, release leads, and integration specialists. The goal is **customers booking and rescheduling consultations reliably without calling support for basic steps**.

### 12.1. Old management approach: siloed department targets

Initially, the team had these goals:

- Developers must raise coded story counts by 25%.
- QA must maximize test cases run per day.
- Operations must cut production changes to "avoid risk."
- Product Owner must ensure every stakeholder's request enters a Sprint.

Each target sounds sensible in isolation. Combined:

1. Developers open more stories; code stalls waiting for review and test.
2. QA gets flooded late in the cycle, prioritizing high case counts over deep risk analysis.
3. Huge deploy batches make bugs hard to isolate; customers wait long for value.
4. Product Backlog bloats, focus scatters, many features go unused.

**Local result:** Several reports look good.

**Whole-system result:** Time to value stretches, rework rises, user feedback arrives too late.

### 12.2. Team selects one value stream to improve

Instead of "fixing the whole company process," the team picks one stream:

> "Small changes to booking functionality, measured from when an item is prioritized/accepted until customers can use it and the system stays stable."

They inspect completed items and record **illustrative** data:

| Stage | Typical processing time | Typical wait time | Friction |
| --- | ---: | ---: | --- |
| Business clarification | 3 hours | 2 days | Needs multiple parties confirming rules. |
| Development | 12 hours | 1 day | Each Developer juggles multiple items. |
| Review | 2 hours | 4 days | Lack of integration-area review capacity. |
| Integration testing | 5 hours | 3 days | Environment lacks stable test data. |
| Release | 2 hours | 4 days | Bundling changes into one large batch. |

The team does not jump to blaming "QA is slow." They see **chained queues**, especially waiting on Review, environments, and release schedules. They also recognize **needing to validate demand** before adding low-use features.

### 12.3. First change: controlling work intake

The team sets policies:

- Do not pull extra standard user stories once end-to-end WIP hits the trial cap.
- Prioritize helping review or test near-Done items.
- Never inject a new request without naming **what waits instead**.
- Blocked items still show age and cause.
- Severe bugs follow incident policies rather than sitting in standard queues.

This choice **changes whole-stream coordination**, rather than demanding one person "work faster."

### 12.4. Second change: cutting design and testing waste

Developers and QA collaborate:

1. Clarify acceptance criteria at the start of each slice.
2. Write integration tests for concurrent booking contention and timeouts.
3. Use CI to run automated tests early instead of Sprint end.
4. Use pair programming where only one person knows a code area.
5. Stabilize test data/environments to avoid manual setup waits each run.

These steps may make **handling a single PR initially take slightly longer** viewed in isolation, yet cut rework and downstream bugs. Optimizing the whole permits extra effort in one step **when total cost drops and quality rises**.

### 12.5. Third change: delivering small slices for early feedback

Instead of bundling "book, reschedule, email, SMS, filters" into one big release, the team chooses:

- First wave: customers see open slots, book a valid slot, and receive confirmation.
- Next wave: customers see clear status on slow networks with safe retries.
- Following wave: basic self-rescheduling once API validation suffices.
- SMS and advanced filters: prioritized only with fitting value evidence.

For regulated or operationally constrained products, **small releases** still obey policy; never bypass security checks or high-risk schema safeguards.

### 12.6. Evaluating results with a balanced scorecard

Suppose across comparable periods, the team observes **completely hypothetical figures**:

| Signal | Before improvement | After improvement |
| --- | ---: | ---: |
| Average stream WIP | 14 items | 8 items |
| Average throughput | 4 items/week | 5 items/week |
| Median cycle time | 15 days | 9 days |
| Median review wait time | 4 days | 1.5 days |
| Severe post-release regressions | 3 | 1 |
| Rate of customers completing valid bookings | 48% | 55% |

These figures **do not prove causality**. They prompt continued observation of user traits, item sizing, and open counts. Shifts may stem from demand sources, staffing changes, or product traits. Yet **inspecting flow, quality, and outcomes together** beats tracking merged PR counts alone.

### 12.7. Scenario conclusion

The biggest strength of the improvement is not one rising number, but **how the team makes decisions**:

- Measuring from need to value, not just Development steps.
- Investing capacity in **finishing** rather than always **starting**.
- Protecting quality and user experience.
- Clarifying assumptions before funding big features.
- Picking small experiments and reviewing on evidence.

If the bottleneck later shifts from Review to release approvals, the team redirects focus there. **Optimizing the whole is ongoing**, never a one-off project declared finished.

## 13. Optimizing the whole across multi-team and multi-product boundaries

A major risk is optimizing **your own** workflow without viewing **the full service chain**.

### 13.1. Shared platform team and product teams

Suppose three product teams rely on one platform team for permissions and deployments. If each product team speeds up sending requests to platform, the platform queue overloads.

**Local optimization:** Each team measures requests sent to platform and declares "our part is done."

**Whole-system optimization:** Product and platform teams align on shared priorities, safe self-service, interface standards, capacity, and service levels. Investing in automating one repetitive platform task may yield far more than speeding up one standalone feature.

### 13.2. Shifting costs to customers is also local optimization

An app aiming to cut support load forces customers through three complex forms. Call counts drop, yet abandonment and customer completion time rise. Measuring only support cost tricks the organization into thinking it succeeded.

A more whole-system goal:

> "Customers resolve issues with low total effort, accuracy, and safety; the organization sustains reasonable service costs."

This prompts tracking **customer effort, full-resolution rate, complaints, and product impact**, not merely cutting one department's budget.

### 13.3. Optimizing across different time horizons

A choice can yield instant gains and delayed costs:

| Decision | Short-term gain | Long-term risk to inspect |
| --- | --- | --- |
| Skip automated tests to hit demo | Code finishes faster. | Regressions, loss of frequent release capability. |
| Temporary API lacking clear contract | Early prototype. | Integration headaches, breaks when partner changes behavior. |
| Single approver for every change | Short-term consistency. | Bottleneck, zero backup when absent. |
| Full system rewrite to "wipe debt" | Chance at fresh architecture. | Delays value, migration risk, loses embedded business knowledge. |
| Allocate capacity to training and pairing | Some drop in solo coding hours. | Cuts single-person dependencies and raises future change speed. |

Assess **total cost of ownership, quality, and responsiveness across multiple cycles**, not just this week's speed.

## 14. Combining Lean with Scrum, Kanban, and XP

Whole-system thinking pairs naturally with popular Agile practices. Each contributes a piece:

| Optimization need | Scrum supports via | Kanban supports via | XP supports via |
| --- | --- | --- | --- |
| Pick right value and focus | Product Goal, Sprint Goal, ordered Product Backlog, Review. | Value-driven replenishment policies, watching time to Done. | Small slices and early technical feedback. |
| Cut WIP and waits | Transparent Sprint Backlog; Developers adapt plans. | Visualization, pull, WIP limits, blocked handling. | Frequent integration, cutting long branches. |
| Keep quality at speed | Increment and Definition of Done. | State-transition policies, defect and flow metrics. | TDD, CI, refactoring, pair programming. |
| Reduce uncertainty | Refinement, Sprint Review, outcome inspection. | Timeboxed discovery in workflow where fitting. | Technical spikes and small experiments. |
| Learn from the system | Sprint Retrospective and workflow adaptation. | Feedback cadences, flow metrics, workflow tuning. | Code-level and integration feedback. |

### 14.1. Scrum: optimizing around Sprint Goal and Increment

In Scrum, the **Product Owner** is accountable for maximizing product value and effective Product Backlog management; **Developers** own the Sprint plan, quality, and creating the Increment; the **Scrum Master** helps team and organization apply Scrum effectively.

**Common local optimization:** Each Developer maximizes personal story points. Sprint ends with lots of coded yet unintegrated changes and an unmet goal.

**Whole-system view:** Developers collaborate to complete a DoD-compliant Increment focused on the Sprint Goal, inspect feedback in Sprint Review, and fix wait bottlenecks in Retrospective. When a story hits risk, the team clarifies and negotiates scope with the Product Owner without dropping quality.

The Scrum Guide never demands maximizing story counts per Sprint. **A Sprint Goal is not synonymous with completing every selected Product Backlog Item**.

### 14.2. Kanban: viewing the system through workflow and WIP

Kanban clarifies **which steps items pass through**, where blockers sit, how items age, and whether flow holds steady. Useful concepts:

- **Definition of Workflow:** work types, start/finish boundaries, states, explicit policies.
- **WIP limits and pull:** balancing active work against completion capacity.
- **Throughput, cycle time, WIP, work item age:** observing completed and in-flight flow.
- **Service Level Expectation (SLE):** evidence-based expectation of completion time for fitting item types, not a guaranteed promise.
- **Workflow improvement:** small observations and trials checking whether changes actually cut time to value.

A Scrum Team can use Kanban practices **without dropping Scrum accountabilities, events, artifacts, or commitments**. A Kanban team without Sprints can still practice solid Lean if priorities, quality, and feedback loops stay clear.

### 14.3. XP: lowering cost of change and rework

Extreme Programming practices embed technical quality into the flow:

- **Test-driven development (TDD):** clarifies behavior and cuts regressions during change.
- **Continuous integration (CI):** catches conflicts and integration defects early.
- **Refactoring:** improves structure while preserving behavior so pivot costs do not balloon.
- **Pair programming:** shares knowledge, speeds feedback, cuts single-person bottlenecks.
- **Small releases:** shrinks batch sizes for early learning and recovery when operations allow.

If a practice adds one coding hour yet prevents three days of bug fixing and customer risk, that can be a **whole-system win**. Still, verify long-term evidence rather than assuming every added technical step helps.

### 14.4. Agile and Lean do not conflict with risk governance

Healthcare, payment, or sensitive-data systems may mandate approvals, traceability, or deep verification. Optimizing the whole **never eliminates mandatory obligations**, instead streamlining waiting, rework, duplicate docs, and input readiness. Frequent releases still obey real safety and legal duties.

## 15. Choosing which improvement goes first in the backlog

Not every observed issue needs fixing today. Capacity spent improving also carries an **opportunity cost**. Compare benefits against other valuable backlog work: features, bug fixes, debt reduction, and discovery.

### 15.1. Prioritization questions

1. **Outcome impact:** Which customers suffer, which needs run late or wrong?
2. **Scale of wait/risk:** How many items or failure instances are impacted?
3. **Cost of delay:** What does the system lose if not improved this month?
4. **Small-trial feasibility:** Is there a reversible, safe, low-cost trial?
5. **Evidence:** Does the issue recur; is data reliable?
6. **Dependencies:** Where must other teams' policies or decision rights change?
7. **Quality and people:** Does the change add burden, blur ownership, or break sustainable pace?

### 15.2. Illustrative prioritization table

| Proposal | Expected impact | Effort / difficulty | Responsible approach |
| --- | --- | --- | --- |
| Cut review waits via cross-support | High if Review frequently clogs | Small to medium | Test WIP limits and review rules for two weeks. |
| Build self-service test environments | High if most stories block on tests | Medium to large | Pilot one flow first, measure waits and bugs. |
| Rewrite entire legacy module | Unclear; might unlock changes | Large, high risk | Slice incrementally and gather evidence before committing. |
| Build pretty report on PR counts | Unproven operational value | Small | Do not prioritize just because it's easy; check what decision needs it. |
| Spike verifying API contract | Cuts high-impact integration risk | Small, timeboxed | State question, stop criteria, and backlog decision. |

**Never auto-pick the highest "value / effort" score** when safety incidents, hard deadlines, or contractual duties exist. Those bounds require dedicated review and proper authority.

### 15.3. Improvements are usually experiments, not fixed projects

Example:

> "For two weeks, Developers will prioritize helping finish PRs waiting over one day before opening new stories. We will track Review wait time, work item age, whole-workflow throughput, and regressions. If flow improves without raising bugs, continue; if work stalls from missing review permissions, address the permission bottleneck."

This is a useful Lean decision because it holds a **hypothesis, boundaries, whole-system signals, and evaluation criteria**, rather than merely demanding "boost review productivity."

## 16. Common anti-patterns and fixes

| Anti-pattern | Why it is local optimization | Whole-system adjustment |
| --- | --- | --- |
| Each team holds siloed KPIs with no shared outcome. | Step success disconnects from customers. | Align on shared outcomes; monitor cross-team flow and quality. |
| Maximizing busy hours for every member. | Zero capacity to absorb swings; queues grow. | Manage WIP, keep sensible slack, measure time to Done. |
| Opening many stories to raise active work. | In-progress items swell; value stalls. | Pull by capacity, prioritize finishing, slice small. |
| Cutting testing/reviews to "cut waste." | Bug and rework costs shift downstream. | Automate, test early, keep mandatory quality standards. |
| Measuring time to merge and reporting it as time to customer. | Hides release wait time from metrics. | Publish boundaries; measure from request to live use too. |
| Mapping idealized paper value streams. | Hides real waits, blockers, and rework. | Trace actual completed and in-flight items. |
| Speeding up non-bottleneck steps. | Builds inventory ahead of real constraints. | Observe whole stream; improve highest-impact constraint. |
| Labeling every approval step waste. | Drops needed legal/safety controls. | Separate protective value from reducible waiting. |
| Benchmarking velocity across Scrum Teams. | Incompatible point scales game reporting. | Use Product Goals, Increments, flow, and contextual outcomes. |
| Inspecting cycle time of Done work only. | Hides stalled hard items ("survivorship bias"). | Track work item age, blockers, and time distributions. |
| Full rewrite to "clear tech debt." | Delays value and raises risk without proof. | Refactor tested slices; measure cost of change. |
| Blaming individuals at bottlenecks. | Ignores permissions, dependencies, WIP, policies. | Analyze systemic causes together; empower improvements. |
| Marking everything expedite. | Standard flow constantly breaks; forecasts fail. | Clear expedite criteria and decision authority. |
| Cutting department cost by pushing work onto customers. | Pretty internal numbers, poor UX. | Measure total customer effort, resolution, full-service cost. |

## 17. Analysis and decision-making exercises

### Scenario A — Faster coding while customers still wait

A team previously coded eight stories per week. After adopting code-generation tools, they code twelve. QA can test six stories per week, and the release team deploys once monthly.

**Questions:**

1. Why can't you claim value delivery rose 50%?
2. Where might bottlenecks lie? What must be verified?
3. Without expanding QA headcount yet, how can the team adjust pull policies?
4. What risks emerge if "optimizing" by skipping tests?

**Solution guide:** Coding output rose yet total flow may be constrained by testing and release. Inspect WIP, item age, quality, historical QA capacity, and release readiness. Start fewer items, prioritize review/testing, and slice smaller. Fitting test automation helps bottlenecks without dropping risk controls.

### Scenario B — Lowering support cost while customers work harder

Support wants customers to fill out three extra forms before reaching an agent to cut call volume. No data exists on customer abandonment.

**Questions:**

1. How can this be local optimization?
2. Which customer outcomes need measuring?
3. What smaller, lower-risk option could be tested?

**Solution guide:** Fewer calls need not reduce total customer and company costs. Measure full resolution rate, customer task time, repeat calls, and feedback. Test a self-service status page for one common need, checking findability while keeping easy escalation to agents.

### Scenario C — Technical debt or a new feature?

Product wants a rescheduling feature. Developers report availability logic is duplicated across three services, making every change error-prone and requiring two days of manual tests. A stakeholder says "that's internal work, build the feature first."

**Questions:**

1. How to express the value of reducing tech debt so everyone understands?
2. Should all three services be rewritten completely?
3. What slice serves the feature while improving adaptability?

**Solution guide:** Show tangible impacts: rework, regressions, waiting time, customer risk. Pick a slice with tests protecting behavior, consolidate rules tied to rescheduling, and integrate frequently; track bugs, fix time, and cycle time afterward. Never commit to big rewrites purely from feeling code "isn't clean."

### Scenario D — Review KPI improves while bugs climb

A team targets cutting median review time from two days to two hours. They hit the metric by skimming PR titles and skipping integration tests. A month later regressions surge.

**Questions:**

1. Which local metric was misoptimized?
2. Why is quality part of the value stream?
3. How to cut review waits without sacrificing review depth?

**Solution guide:** Review-time target was decoupled from quality and total time to value. Find true wait causes, shrink PR size, supply review context/criteria, use automated tests and pairing where fitting. Track end-to-end lead time, escaped production bugs, and rework cost.

### Scenario E — Scrum team with high velocity missing Sprint Goals

Each Developer picks easy stories to maximize points. Items serving the Sprint Goal stall at integration. Daily Scrum is individual status updates, and Sprint Review mostly counts tickets.

**Questions:**

1. Which signs of local optimization appear?
2. How should Sprint Goal, Increment, and DoD be used?
3. Which Kanban or XP practices could help the Scrum Team improve?

**Solution guide:** Focus on the Sprint Goal, help finish crucial pieces, protect DoD, and adapt Sprint Backlog on learning. Try WIP limits, inspect blockers/age, CI, TDD, pairing, or fast item-based reviews. Measure user value and quality; never use points to rank individuals.

### Scenario F — Increasing bottleneck capacity

A workflow has three mandatory sequential steps: **Develop 9 items/week**, **Test 4 items/week**, **Release 7 items/week**. Assume consistent item types, no rework, ample intake.

**Questions:**

1. What is the maximum theoretical throughput of the whole stream?
2. If Development increases to 15 items/week, how much does the whole stream gain?
3. If Testing capacity rises to 6 items/week, what is the next constraint?
4. Why is this still just a model requiring real-data validation?

**Reference answers:** (1) **4 items/week** due to Testing; (2) **zero gain** while other steps stay unchanged; (3) up to **6 items/week** in the model, Testing still constrains ahead of Release 7 and Develop 9; (4) real work fluctuates in size, defects, leave, queues, and dependencies.

### Conditional Little's Law calculation exercise

A stable enough flow has **average WIP of 10 items** and **average throughput of 5 items/week**.

1. Roughly how long does an item spend in the system on average?
2. If WIP drops to 6 while throughput holds steady, what time does the model give?
3. Can you promise every ticket finishes within that computed average?
4. Should an item unfinished after 15 days be tracked via **cycle time or work item age**?

**Answers:** (1) \(10/5=2\) weeks; (2) \(6/5=1.2\) weeks; (3) no, because it is an average relationship under stable conditions; (4) **work item age**, alongside blocking reasons and variance against SLE if used.

## 18. 60-minute workshop: from value stream to one improvement experiment

Pick a specific value stream, e.g. **"a small user story from acceptance until users can use it."** Invite knowledgeable participants across steps: Product Owner or prioritizer, Developers, testing, operations, and customer support where fitting.

### 18.1. Facilitation guide

| Timebox | Activity | Output |
| --- | --- | --- |
| 0–10 min | Identify value recipient, goal, and stream boundaries. | One sentence stating outcome, start, and finish. |
| 10–25 min | Trace real recent items; sketch steps, queues, waits, rework. | Current-state value stream map. |
| 25–35 min | Inspect WIP, throughput, cycle time, item age, and bugs; spot main constraint. | One hypothesis on key bottleneck or waste. |
| 35–45 min | Generate options, compare whole-flow impact and guardrails. | Options recorded with risks/costs. |
| 45–55 min | Pick one small experiment, owner, timebox, and metrics. | Actionable experiment plan. |
| 55–60 min | Confirm decision rights, comms needed, and review checkpoint. | Decision and how results will drive learning. |

This is an illustrative structure. Teams lacking data can spend extra time measuring **before** changing policies. Do not schedule a 60-minute workshop just to fix a simple blocker solvable directly.

### 18.2. One-page improvement report template

~~~text
Value stream          : From prioritized user story to live customer use.
User goal             : ...
Measurement boundary  : Start ... / Finish ...
Stages/queues         : ...
Reality and evidence  : ...
Wait points/bottleneck: ...
Root-cause hypothesis : ...
Options considered    : ...
Chosen experiment     : ...
Scope / timebox       : ...
Collaborators/owner   : ...
Whole-flow metrics    : Lead time, cycle time, WIP, throughput ...
Guardrails            : Bugs, privacy, incidents, UX ...
User outcomes         : ...
Review checkpoint     : ...
Post-trial decision   : Keep / adjust / stop; accompanying evidence.
~~~

### 18.3. A complete experiment plan example

**Problem:** Over half of stories stretch out waiting for review and tests; the team opens new work whenever blocked.

**Hypothesis:** Lowering WIP and prioritizing finishing help will cut whole-flow cycle time without hurting throughput or quality.

**Two-week trial:** Cap three items in development, two in review (illustrative values); when Review fills, Developers prioritize helping reviews; blockers marked explicitly.

**Metrics:** Average WIP, cycle time distribution, work item age, throughput; plus regressions and useful-item delivery rate toward product goals.

**Review rule:** If flow improves while bugs climb, do not count the trial as success. If flow stays flat due to environment-access waits, shift focus to environment dependencies rather than pressuring Developers.

## 19. Checklist to avoid local optimization

### Before deciding an improvement

- [ ] Stated **what outcome** users or the organization need, not just department metrics.
- [ ] Defined boundaries from intake to **delivered value**, or declared what sits out of scope.
- [ ] Gathered data on processing, waiting, rework, and quality conditions to keep.
- [ ] Inspected open work, blockers, and queues, not solely Done work.
- [ ] Checked **current bottleneck** and how it might shift post-change.
- [ ] If raising one step's capacity, checked whether downstream steps can absorb it.
- [ ] Affected people across related teams had a voice with input.

### During execution

- [ ] Trial has clear scope, timebox, owner, and adjustment mechanism.
- [ ] WIP and pull policies are not routinely broken just to keep everyone busy.
- [ ] Quality, safety, security, and mandatory obligations remain intact.
- [ ] Incident and urgent-work handling exists under proper authority.
- [ ] Space remains for review, testing, learning, and improvement.
- [ ] Costs are not silently shifted onto users or other teams.

### During evaluation

- [ ] Local metrics are cross-checked against **end-to-end flow** and **outcomes**.
- [ ] Signals cover quality, technical debt, and sustainable pace.
- [ ] No single average or closed-ticket count is used to claim causality.
- [ ] Unfinished work is watched via work item age, not hidden from dashboards.
- [ ] Team can articulate what was learned, what remains unknown, and next steps.
- [ ] Policies are kept, adjusted, or dropped on evidence rather than ego or old targets.

## 20. Core takeaways

**Local optimization** occurs when one person, team, or step improves its own metric while making the entire stream slower, buggier, or less valuable. **Optimizing the whole** starts from user outcomes, tracks the whole value stream and quality conditions, and targets improvements with genuine impact.

Three questions to remember:

1. **What are we optimizing, and for whom?** If the answer is merely "ticket count" or "busyness," revisit value goals.
2. **Where is the flow constrained?** Inspect WIP, queues, work item age, cycle time, and rework before ramping capacity at one stage.
3. **Does the improvement make the whole system better?** Check time to value, outcomes, quality, risk, and sustainable capability—not one department's speed.

In Agile development, Scrum gives teams **goals and an inspect–adapt rhythm**, Kanban exposes **workflow and work in progress**, and XP **protects quality and cuts change costs**. Lean thinking ties those practices together to prevent a common paradox: **everyone is extremely busy, yet customers are still waiting**.

### References for further reading

- [Lean Enterprise Institute](https://www.lean.org/) — value thinking, value streams, flow, and whole-system improvement.
- [The Kanban Guide](https://kanbanguides.org/) — workflow definition, WIP, throughput, cycle time, work item age, and flow improvement.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Goal, Sprint Goal, Definition of Done, and inspect–adapt loops.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — valuing working software, collaboration, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — simplicity, technical excellence, frequent delivery, and sustainable pace.
- [DORA](https://dora.dev/) — research on software delivery performance, stability, and engineering-practice impacts.

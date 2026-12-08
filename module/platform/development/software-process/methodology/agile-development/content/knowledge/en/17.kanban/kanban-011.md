# Data-Driven and Experiment-Based Flow Improvement

## Learning Objectives

After this lesson, you can:

1. Explain **workflow / flow** and why Kanban improvement must focus on steady value delivery rather than starting more work.
2. Define and accurately interpret **Work in Progress (WIP), throughput, cycle time, and work item age**; know when to watch lead time, blocked share, and Service Level Expectation (SLE).
3. Use a Kanban board, *Cumulative Flow Diagram (CFD)*, cycle time charts, and historical data to form **bottleneck hypotheses** instead of jumping to conclusions from one figure.
4. Design improvement experiments with **a hypothesis, concrete change, observation window, success metrics, and safety guardrails**.
5. Evaluate experiment results, distinguishing natural noise from plausible effects of the change; decide whether to keep, tune, or drop the trial.
6. Combine Kanban flow management with incremental software delivery, user stories, Scrum, and XP engineering practices when fitting.

## 1. What Is Flow Improvement in Kanban?

In software development, a **workflow** is how items travel from a defined starting point to a meaningful finished state. Each item may pass through clarification, coding, review, testing, deployment, and outcome confirmation. Much elapsed time often sits in **waiting, dependencies, handoffs, and rework**, not merely coding hours.

**Data-driven, experiment-based flow improvement** is a cycle:

1. See how work **actually** moves.
2. Measure consistent signals for speed, active workload, and variability.
3. Hypothesize causes of waiting, congestion, or defects.
4. Trial a small, bounded, testable change.
5. Watch **delivery time, quality, and user value** together.
6. Keep, adjust, or drop the practice based on fresh evidence.

The goal is not making everyone "100% busy" or running maximum parallel tickets. Systems where everyone starts new work while little finishes typically show **high WIP, long waits, and slow feedback**.

### Opening Example

An e-learning platform team gets requests to add **"Continue Learning."** Their board shows:

- Several user stories coded yet awaiting review.
- Testers hit with huge batches late in the week.
- Team keeps pulling fresh features while older ones remain unintegrated.
- Authorization bugs caught right before release.

Telling programmers to code faster leaves review and testing bottlenecks intact. Kanban improvement asks a sharper question:

> "Where is work waiting, why is it waiting, which items are aging, and what policy change can we trial to **finish sooner while upholding quality**?"

In Kanban, teams start from their current system and **improve evolutionarily**—no immediate overhaul of org charts, roles, or tools required.

## 2. Before Measuring, Define the Workflow

Data make sense only when everyone agrees **what counts as work** and **what timestamps mark start and finish**. If one team starts cycle time at coding while another starts at ticket creation, direct comparison fails.

### 2.1. Example Kanban Board

~~~text
Proposals      Ready         In Progress   Review        Testing       Completed
  many         queue         WIP <= 3      WIP <= 2      WIP <= 2       Done
    |            |               |             |             |            |
    v            v               v             v             v            v
 [Story A] --> [A] -----------> [A] --------> [A] --------> [A] --------> [A]
 [Bug B  ] --> [B] -----------> [B] --------> [B] --------> [B] --------> [B]
~~~

This is a **layout illustration**, not a mandatory board or WIP level. One team may add specialist-wait, deployment, or production-validation columns; another uses fewer. What matters is that **states mark where flow must be managed**, not just reporting labels.

### 2.2. Start and Finish Points

Suppose the team agrees:

| Concept | Example Convention | Why Clarity Matters |
| --- | --- | --- |
| **Counted items** | Independently completable user story or bug; subtasks don't count separately | Prevents artificially splitting tickets to inflate throughput. |
| **Commitment / start point** | When pulled from "Ready" into "In Progress" | Anchors cycle time and work item age clocks. |
| **Finish point** | When item meets "Completed" policy, including needed tests/integration | Avoids counting "code complete" as delivered. |
| **Blocked** | Item stalled by missing info, environment, dependency, or defect | Exposes waiting time and causes. |
| **Reopened** | Item marked complete yet returned for missing criteria | Needs consistent logging instead of hiding rework. |

To measure **customer request lead time**, also capture arrival timestamps. That lead time normally includes **pre-start queue waits**, unlike cycle time measured from active start.

### 2.3. Flow Policies Must Be Explicit

Columns alone cannot run Kanban. Teams must agree on:

- Criteria to pull items into "Ready" and "In Progress."
- Who confirms business rules and acceptance criteria.
- Where WIP limits apply and what happens when hit.
- When blocked, what shows on the card and who unblocks.
- When an item qualifies as **Done**, including testing, quality, and integration.
- How urgent work differs from routine work.

Policies should stay **clear, debatable, and purposefully adjustable**, never rigid paperwork. Separate technical spikes or discovery work clearly so they aren't compared directly against shipped user stories.

## 3. Four Core Flow Metrics

Many measures support Kanban; four essential metrics for watching movement are **WIP, throughput, cycle time, and work item age**.

### 3.1. Work in Progress (WIP)

**WIP** is the count of items started but not finished at observation time, within defined workflow boundaries.

Example today:

- In Progress: 3 items.
- Review: 2 items.
- Testing: 2 items.
- Total WIP in scope: **3 + 2 + 2 = 7 items**.

High WIP increases context switching, waiting, handoffs, and feedback latency. Still, **low WIP isn't automatically good** if the team lacks valuable ready work or blockers halt progress.

### 3.2. Throughput

**Throughput** is the count of items crossing the finish point over a time interval.

Example completions over four weeks: **4, 5, 3, 4 items**. Total **16 items**; mean **4 items/week** under team counting rules.

This describes history; it **does not prove** next week will definitely finish four items. Changing story slicing, work mix, or Done definitions can shift throughput without changing real capability.

### 3.3. Cycle Time

**Cycle time** is elapsed duration from an item's **start** to **finish** under agreed milestones.

Example:

> Story "Handle duplicate progress-save requests" enters "In Progress" Monday morning and finishes to standard Friday afternoon. Cycle time is roughly five calendar days if using calendar-day units.

Cycle time includes **internal waiting** inside the chosen workflow: review waits, test waits, environment waits, and rework. It **does not equal total person-days** worked.

### 3.4. Work Item Age

**Work item age** is elapsed time since an **active** item started until **now**. This metric applies solely to **unfinished items**.

If story A started 2 days ago while story B started 11 days ago and still waits for testing, B's age signals investigation. It enables **acting while work is still open**, instead of only running cycle time post-mortems afterward.

### Quick Comparison Table

| Metric | Typical Unit | Question It Answers | Misconception to Avoid |
| --- | --- | --- | --- |
| WIP | Items at a point in time | How much work started yet isn't Done? | Lower WIP is always better in every case. |
| Throughput | Items/week or /month | How many items finished recently? | Ticket count equals customer value. |
| Cycle time | Days or hours per finished item | How long did finished items take from start? | Cycle time equals coding hours. |
| Work item age | Days or hours for open work | Which items are aging and risk abnormal delay? | High age always proves poor individual skill. |

Avoid optimizing any single metric in isolation. **The true goal** is steady value flow, useful predictability, high quality, and satisfied customer needs.

## 4. Sample Data: Reading Metrics Without Jumping to Conclusions

Suppose a team logs six weeks of completions (purely hypothetical learning data):

| Week | Throughput (items) | Approx. Average WIP | Prominent Issue |
| --- | ---: | ---: | --- |
| 1 | 4 | 10 | Long review waits |
| 2 | 3 | 12 | Many newly started items |
| 3 | 5 | 11 | Testing bunched at weekend |
| 4 | 4 | 10 | Waiting on integration environment |
| 5 | 3 | 12 | Two external dependencies |
| 6 | 5 | 11 | Better review support |
| **Total / Mean** | **24 items / 4 items/week** | **11 items** | Needs deeper flow analysis |

Observations:

1. Throughput varies **3–5 items/week**, not constant.
2. WIP sits around **10–12 items** while averaging four completions weekly.
3. Notes show **multiple distinct wait causes**; no proof yet that "lack of testers" is the sole cause.

Teams use these data to ask questions, **never immediately claiming** cutting WIP to 6 will double throughput. Proving causation requires inspecting workflow structure, work types, item ages, and changing context.

### 4.1. Illustrating Little's Law

For a **relatively stable** workflow with consistent boundaries and no sustained backlog accumulation or drain, the average relationship is stated as:

\[
\text{Average WIP} = \text{Average Throughput} \times \text{Average Cycle Time}
\]

Or:

\[
\text{Average Cycle Time} = \frac{\text{Average WIP}}{\text{Average Throughput}}
\]

**Hypothetical example:** If a stable system maintains average WIP of **10 items** and throughput **5 items/week**, average cycle time sits around **10 / 5 = 2 weeks**.

Yet this is an **average relationship when assumptions hold**, not a magic formula predicting single stories. When backlogs swell, counting conventions shift, samples are tiny, or flow is unstable, direct application misleads. Cutting WIP does not guarantee constant throughput; verify empirically.

### 4.2. Management Takeaway

When throughput stays flat while WIP climbs steadily, average completion time **risks lengthening**. A grounded experiment is curbing new starts and helping waiting items finish—while checking causes and quality.

## 5. Inspect Distributions Instead of Averages Alone

Software cycle times are usually **skewed**. Many items finish quickly while a few blocked items drag on. Means therefore mask a "long tail" of risk.

### 5.1. Sample Cycle Time Set

Suppose 12 completed items have cycle times (calendar days):

~~~text
2, 3, 3, 4, 4, 5, 5, 6, 7, 9, 10, 14
~~~

- **Median:** Middle two values are 5 and 5, so median is **5 days**.
- **Min / Max:** **2 days** and **14 days**.
- **85th percentile via nearest-rank:** Ceiling of 0.85 × 12 = 10.2 is rank 11; the 11th value is **10 days**.

Under that percentile rule, **at least 85% of items in this sample finished in 10 days or less**. Still, with only **12 items**, never claim "85% of future work will definitely finish before 10 days." Other tools interpolate percentiles differently; always disclose the method when comparing.

### 5.2. Building a Service Level Expectation (SLE)

A **Service Level Expectation (SLE)** states **how long an item typically takes through the workflow**, usually expressed as **duration and expected probability**, ideally grounded in relevant historical cycle times.

Discussion example:

> "For standard stories in the current workflow, roughly 85% of historical items finished in 10 calendar days or less."

Teams can use that threshold as a prompt to check in when an active story hits days 8–9. Always state **item type, start/finish points, sample size, and change conditions**.

**SLE is not SLA.** An SLA (*Service Level Agreement*) is a service commitment potentially carrying external obligations; an SLE is a forecast expectation guiding flow management. Never promote limited historical statistics as contractual guarantees.

### 5.3. Using Work Item Age to Act Early

Suppose the team uses a reference SLE of **85% in 10 days** with these open items:

| Item | Current Age | State | Actionable Question |
| --- | ---: | --- | --- |
| A – Fix error label | 2 days | In Progress | Any hidden impediments? |
| B – Check learning permissions | 7 days | Review | What info does review still need to finish? |
| C – Handle duplicate requests | 9 days | Testing | Can we swarm and resolve before crossing the reference mark? |
| D – Reporting integration | 12 days | Blocked by partner | How do we escalate dependency, re-slice, or reset expectations? |

SLE marks trigger **inspection and help**, never "over 10 days means an employee violated rules." A 12-day item may face genuine external dependencies; look for **system fixes**, not culprits.

## 6. Reading Kanban Boards and Flow Charts

A good Kanban board shows **current state**; time-series charts show **trends and variance**. No fancy software is required: consistent start/finish dates and simple plots support strong decisions.

### 6.1. Cumulative Flow Diagram (CFD)

A **CFD** plots cumulative item counts across workflow states over time. Reading its colored bands:

- A **widening** band signals growing work waiting or lingering in that state.
- Rising boundary lines over time reflect arrival and completion rates.
- Shifts in slope or band gaps must be read alongside WIP, throughput, and context.

Interpretation example:

> If "Waiting Review" widens over three weeks while "Completed" climbs slowly, the team forms a **hypothesis** that reviews are congested or work is pulled too fast.

A CFD **never identifies root causes on its own**. Maybe reviewers are scarce, PRs huge, criteria unclear, environments broken, or starts excessive. Inspect actual tickets and talk to contributors.

### 6.2. Cycle Time Scatterplot and Percentiles

Plotting each item's cycle time against completion date reveals:

- Clusters of fast items alongside a few long-tail outliers?
- Higher variance after a policy change?
- Differences across work types?
- Batching impacts from testing, releases, or dependencies?

Never pick **the single fastest item** as a benchmark to pressure others. Inspect a sufficiently long distribution and real context.

### 6.3. Throughput Run Chart

Plotting weekly Done items shows delivery rhythm and variance. It aids capacity forecasting, provided you check whether the team recently **sliced tickets smaller**, changed Definition of Done, or mixed in tiny bug fixes.

### 6.4. Active Work Item Age List

A simple table listing open items, days since start, and blocked status helps immediately in Daily Scrum or flow reviews:

~~~text
Open Items          Age         Action Needed
---------------------------------------------------------
C - dup requests    9 days      Assist integration testing
D - API reporting  12 days      Contact partner, review scope
B - permissions     7 days      Pair review to finish
~~~

This is not a "who's slowest" leaderboard; it **prioritizes finishing aging work** rather than debating what to start next.

## 7. Diagnosing Bottlenecks Before Picking Solutions

Flow signals should become **testable hypotheses**:

| Observation | Candidate Hypothesis | Extra Evidence to Gather |
| --- | --- | --- |
| Many aging items in Review | Reviewers overloaded; PRs oversized or unclear | Review wait times; PR sizes; revision counts and causes. |
| Testing bunched at Sprint end | Team delivers in batches; lacks early integration | Code-complete vs. test-start dates; pipeline health. |
| WIP grows while throughput stays flat | Too many starts or awaiting dependencies | Blocked counts, item ages, column distributions. |
| Long cycle times on integration stories | Unstable partner APIs or unclear contracts | Integration bug logs, contract tests, waiting times. |
| Throughput rises alongside production bugs | Done/testing standards relaxed; quality debt growing | DoD, escaped bugs, rework hours, user feedback. |
| Frequent reopens after Done | Unclear completion criteria or narrow testing | Reopen reasons, acceptance criteria, regression coverage. |
| Repeated SLE misses for one work type | Heterogeneous items or dependency tails | Item segmentation, per-type cycle time, blocked duration. |

### Asking Causal Chains

For example, "slow reviews":

1. How many items await review, and for how long?
2. Which PRs are large or cross-cutting, and why?
3. Do reviewers have enough context, tests, and time?
4. Do missing criteria bounce items back repeatedly?
5. If PRs shrink and daily review capacity is reserved, will waits drop?

Avoid turning **5 Whys** into a blame hunt. Causes often span intake policies, team setup, code quality, unclear specs, and environments—usually **multiple interacting factors**.

## 8. Designing Evidence-Based Improvement Experiments

Process changes should be treated as **learning experiments**, never automatically permanent "best practices."

### 8.1. Hypothesis Template

> **If** we [change policy/collaboration] **because** data show [problem], **then** [flow signal] should improve over [observation window], **while** [quality/value] does not degrade. We will **check using** [metrics and comparisons], and then decide to [keep/adjust/drop].

Example:

> "If we cap total stories in development and waiting review, and reserve time to finish the oldest item before pulling new work, then cycle time and open item age should fall over four weeks. We will track cycle time distribution, throughput, blocked rate, and escaped bugs; if quality or urgent responsiveness worsens, we will adjust."

### 8.2. Six Elements of an Experiment

| Element | What to Document | Example |
| --- | --- | --- |
| **Problem & baseline** | What is happening, over which period, measured how? | WIP ~11; long cycle times; growing review queue. |
| **Hypothesis** | Which metric will the change shift and why? | Less concurrency cuts review waits and context switching. |
| **Intervention** | New policy, affected team/items, start date | Pull no new items when "In Progress" is full; help reviews first. |
| **Observation window** | Duration and review point; enough data? | Four weeks illustrative; match actual throughput and cadence. |
| **Guardrails** | What must not worsen | Severe defects, Done standards, urgent incident latency. |
| **Post-trial decision** | Criteria to keep, tune, drop, or investigate further | Inspect distributions, aging work, quality, and team feedback. |

### 8.3. Principles for Trustworthy Experiments

- **Change only one or two focal variables** at a time when feasible; changing everything at once hides causes.
- **Record baseline conditions** beforehand rather than cherry-picking an unusually awful "before" window.
- **Keep measurement rules stable**; if item counting must change, document it clearly to prevent skewed comparisons.
- **Watch side effects:** faster speed paired with rising bugs, neglected emergencies, or chronic overtime signals failure.
- **Don't treat correlation as proven causation** without controls when multiple factors shifted.
- **Stop or adjust early on safety risk** rather than stubbornly finishing a trial while harming users or data integrity.

Improvement experiments needn't be randomized A/B tests. Many process tweaks run at single-team scale—so stay honest about **evidence limits** and validate further before scaling widely.

## 9. Experiment 1: Limiting WIP and Prioritizing Completion

### 9.1. Problem

A team of four developers and one rotating tester keeps 12 stories open simultaneously. Most require the same few people for review and testing; items wait long and context switching is rampant.

### 9.2. Hypothesis

Reducing **started-but-not-Done** items and collaborating to finish them will lower cycle time by cutting queues at constrained steps.

### 9.3. Trial Policy

Suppose the team agrees for three weeks:

1. Cap **In Progress: 3 items** and **Review: 2 items** (illustrative numbers only, not universal standards).
2. When Review hits its cap, **stop pushing more items there**; help review, shrink changes, or clear impediments.
3. Pick **high-age, high-risk** items to finish before pulling more work.
4. Members may **swarm/pair** on an item when that clears bottlenecks better than opening individual tickets.
5. Keep urgent-incident handling and mandatory quality gates distinct so WIP caps never block service recovery.

### 9.4. Monitoring

| Signal | What to Watch |
| --- | --- |
| Average WIP | Did it genuinely drop, or were columns swapped to hide unfinished work? |
| Work item age | Are aging items unblocked and finished earlier? |
| Cycle time distribution | Did median and long tail shrink across a sufficient sample? |
| Throughput | Did it hold or rise sustainably without undue strain? |
| Quality | Did production bugs, reopens, or workarounds rise? |
| Team feedback | Did policies foster collaboration or leave members stuck idle? |

### 9.5. What Not to Conclude

If week-one throughput **dips**, the trial hasn't necessarily failed: the team may be finishing old lingering items instead of closing easy new ones. Conversely, an instant throughput jump doesn't prove WIP reduction was the sole cause. Watch **enough cycles** and inspect backlog state.

**WIP limits are not quotas to "keep columns full."** When full, ask **how to move active work forward**, not "how do we shuffle numbers to pull again?"

## 10. Experiment 2: Cutting Review and Testing Waits

### 10.1. Observation

The board shows items averaging 2 coding days yet waiting 6–8 days for review and testing. Coding speed is likely not the main bottleneck.

### 10.2. Trial Options

| Small Intervention | Hypothesis | Verification |
| --- | --- | --- |
| **Reserve regular review windows** | Items stop waiting until week's end | Measure time from "ready for review" to picked up. |
| **Smaller PRs with clear criteria** | Reviewers grasp faster, fewer revision loops | Track review duration, bounce-backs, integration bugs. |
| **Pair before handoff** | Catch issues early, shrink rework | Watch review defects, cycle time, quality. |
| **Earlier integration tests** | Avoid late-Sprint API surprises | Measure item age in "Testing" and late-bug rates. |
| **Swarm congested column** | Leverage cross-skills to finish | Check wait time, WIP, impact on other work. |

Avoid changing all five at once needlessly. For example, trial **smaller PRs and daily reviews** first; if flaky test environments still stall items, shift focus to **stabilizing CI and environments**.

### 10.3. Desired Output

Useful trials conclude with clear assessment:

> "Did review waits fall? Which data confirm it? Did unexpected defects or costs appear? Which policies stay, and which need changes?"

They **never** end merely at "we held more review meetings."

## 11. Experiment 3: Visualizing and Clearing Blocked Work

Items can linger waiting on business decisions, environments, test data, or vendors. A generic "In Progress" column hides causes, causing bad estimates or unfair personal blame.

### Transparent Blocked Policy

- Flag **blocked** immediately when policy prevents progress.
- Log concise reason, blocked start timestamp, and **who/which group can help**.
- Categorize blocks: business decision, environment outage, vendor dependency, missing tests, or access permissions.
- Bring **high-age**, high-impact blocked items into flow-management syncs.
- Upon unblocking, record outcomes to spot recurring impediments.

### Example

~~~text
Item: Sync progress across devices
State: Blocked in Testing column
Item age: 11 days
Reason: Partner API behavior undefined for duplicate updates
Impact: Cannot verify data integrity
Collaborators: API Developer, Product Owner, QA, partner contact
Action: Contract tests and confirm conflict rules
Review point: Next flow-management sync
~~~

**Cutting "blocked time"** may require clearer specs or technical fixes rather than just WIP limits. Analyze dependency types to pick targeted experiments.

## 12. Urgent Policies and Work Classification

Items differ in urgency and cost of delay. A data-loss bug demands faster response than changing a UI label. Kanban allows **explicit service policies** distinguishing urgent, fixed-date, and standard work.

### Example Service Classes

| Class | Situation | Illustrative Policy |
| --- | --- | --- |
| **Standard** | Regular user stories | Pull by priority order and capacity within WIP limits. |
| **Expedite** | Data loss, severe security incident | Priority handling, transparent disruption of paused work, avoid endless "urgent lanes." |
| **Fixed date** | Compliance cutoff or external launch event | Identify dependencies, evidence, and decision dates early. |
| **Research / risk reduction** | Unclear API spike | Timebox duration and knowledge output; don't mix with shipped Increments. |

Class names are **policy examples**, not mandatory labels for every Kanban team. Clarify who decides "urgent," entry criteria, and how active items are protected.

### Avoiding Expedite Abuse

If 40% of work carries an "urgent" tag, priority rules or capacity planning need overhaul. An expedite lane helps only when **rare, criteria-bound, and owned**; otherwise it becomes routine queue-jumping that ruins predictability.

## 13. Feedback Loops: Choosing an Appropriate Inspection Cadence

Kanban does not mandate Scrum's exact events. Yet data-driven improvement needs **feedback cadences** to inspect and act—daily, weekly, or flow-triggered.

| Feedback Loop | Fitting Question | Typical Decision |
| --- | --- | --- |
| **Brief daily flow check** | Which items are aging or blocked? Are we breaking WIP limits? | Help finish, unblock, pause new starts. |
| **Replenishment** | Which items enter the workflow next? Enough info and capacity? | Move eligible items to "Ready," reorder, or schedule discovery. |
| **Service delivery / flow metrics review** | How are throughput, cycle time, SLE, and bugs trending? | Adjust expectations, policies, and dependencies. |
| **Customer value review** | Does shipped software solve real needs? | Reprioritize Product Backlog or pivot opportunities. |
| **Focused improvement meeting** | Did the recent experiment improve the system? | Keep, tune, or drop trial and pick the next focus. |

Not every loop needs **its own long meeting**. Embed them into existing rhythms provided decisions, data, and empowered owners stay clear.

### Every Check Must End in Action

Example:

> "Three items sit at 9–12 days old, two awaiting API contract decisions. Today we pull no more API-related stories; we'll meet the decision owner to finalize rules and re-check status tomorrow."

That drives real movement, unlike reading tickets aloud without changing anything.

## 14. From Flow Data to Responsible Forecasting

Kanban supports **historical flow forecasting** without turning forecasts into guarantees.

### 14.1. Preliminary Throughput Forecast

Suppose a team finishes **4, 5, 3, 4, 4, 4 items** over six weeks, averaging **24 / 6 = 4 items/week**. Given **12 comparable remaining items** and stable capacity:

- Average-pace scenario: **12 / 4 = 3 weeks**.
- At **3 items/week**: **4 weeks**.
- At **5 items/week**: **2.4 weeks**.

These are **arithmetic scenarios**, not "85% probability of finishing in three weeks." Reliability hinges on comparable item sizes, stable slicing, Done rules, data quality, and future stability.

### 14.2. When to Use Simulation

With sufficient relevant history, teams can use cycle time percentiles or throughput sampling (e.g., Monte Carlo) for **conditional probabilistic forecasts**. Disclose transparently:

1. Are historical observations representative of upcoming work?
2. Do remaining items match in size and type?
3. Did WIP, staffing, Done policies, or dependencies change?
4. Are there aging items or rare risks uncaptured by the model?
5. How are completion milestones and probabilities defined?

A fancy simulation fed bad data can be **less reliable than a simple conditional range**.

### 14.3. Never Equate Lead Time with Cycle Time

A partner asking "Once I submit a request, how long until I get the feature?" likely needs **lead time from request logging**, including prioritization waits—while the team tracks cycle time only from pulling into "In Progress." Omitting pre-start waits yields overly rosy partner forecasts.

Always state **start point, finish point, work type, and forecast assumptions**.

## 15. Complete Scenario: E-Learning Platform Flow Improvement

### 15.1. Context

A team owns learning flows, bug fixes, and platform improvements, using the board:

> Ready → In Progress → Review → Testing → Completed

Users report delays, especially when progress APIs are involved. Over four baseline weeks under a stable Done definition:

| Week | Throughput | Average WIP | Notes |
| --- | ---: | ---: | --- |
| 1 | 5 | 11 | Multiple reviews arrived together |
| 2 | 4 | 10 | Integration testing waits |
| 3 | 6 | 12 | Duplicate-request bugs |
| 4 | 5 | 11 | Two items depended on API team |
| **Total / Mean** | **20 / 5 items/week** | **11 items** | Baseline data for questioning |

Brief team interviews reveal **people regularly started new stories while old ones waited in review/testing**. Still, that is a causal hypothesis, not yet proven fact.

### 15.2. Defining the Improvement Goal

Instead of "close lots of tickets," the team targets:

> "Cut start-to-delivery time for small learning-flow changes, prioritizing steady completion without raising permission or progress-loss bugs."

Guardrails include:

- Never skip key tests or weaken Scrum's Definition of Done.
- Never allow cross-account data access.
- Never delay data-loss incident fixes for WIP limits.
- Track production defects and rework.

### 15.3. First Experiment

The team trials **WIP limits on In Progress and Review**, paired with a rule: "when Review is full, assist reviews and testing before pulling new work."

They run four trial weeks keeping item types and milestones consistent, logging item ages and blocked reasons throughout.

### 15.4. Hypothetical Results

| Signal | Four Weeks Before | Trial Four Weeks | Cautious Interpretation |
| --- | --- | --- | --- |
| Throughput | 20 items | 24 items | Rose from 5 to 6/week in a short sample. |
| Average WIP | 11 items | 8 items | Concurrent work dropped. |
| Median cycle time | 10 days | 7 days | Inspect distributions and open item ages too. |
| Long-blocked items | 5 | 3 | Verify item types and block reasons. |
| Severe escaped bugs | 1 | 1 | No rise seen, yet sample too small to prove safer. |

**All figures are hypothetical.** Results look promising, yet **do not prove** lower WIP alone caused shorter cycle times:

- The next month may have held smaller stories.
- A vendor fixed a recurring API bug.
- Staffing freed up or emergencies dropped.
- Unfinished prior-period items may still sit aging.

Inspect individual items, cycle time distributions, blocked durations, quality, and keep tracking over more cycles.

### 15.5. Post-Trial Decision

A responsible conclusion:

> "Four-week data suggest WIP limits and routine review help steadied completion. We will extend the policy for another cycle, add explicit blocked-cause logging, and segment API-integration items to examine long cycle times. DoD and urgent-incident rules remain unchanged."

**An experiment outputs a grounded decision**, not just a pretty stats slide.

### 15.6. Next Improvement Iteration

Once WIP stabilizes, most SLE-exceeding items trace to **unclear API contracts**. Next, the team can trial:

1. Aligning rules and examples across product, devs, and testers before starting integrations.
2. Writing early contract tests with the API team.
3. Pulling integration stories only when baseline dependencies are clear—unless framed as a discovery spike.
4. Watching wait times and rework rates on those stories.

Thus improvement stays **evolutionary**: each change exposes the next constraint, without assuming WIP limits alone cure everything.

## 16. Linking Flow Improvement to Value and Quality

Never turn flow metrics into **ends in themselves**. A team can inflate throughput by slicing one story into ten tiny tickets or cut cycle time by closing tickets at merge—metrics rise while users gain nothing.

### Distinguishing Output, Flow, Quality, and Outcome

| Metric Group | Examples | Limitation |
| --- | --- | --- |
| **Output** | Feature counts, ticket counts, releases | Does not prove user benefit. |
| **Flow** | WIP, throughput, cycle time, work item age | Describes delivery capability and bottlenecks, not value itself. |
| **Quality** | Escaped bugs, repeat defects, tests, data integrity | Requires clear severity and scope definitions. |
| **Outcome** | Rate learners resume exact lessons, time to find lessons, real feedback | Takes time to observe and isolate confounders. |

Cutting cycle time on "Continue Learning" helps gather feedback sooner, yet if learners still cannot find the button or lose progress, product goals remain unmet.

### Mandatory Guardrails

- **Never sacrifice quality for nicer numbers:** Work reaches Done only after meeting quality policies.
- **Never hide blocked items:** Moving cards elsewhere to shrink WIP corrupts data.
- **Never punish individuals for work item age:** Age reflects system dynamics and dependencies.
- **Never mandate overtime to prop up throughput:** Unsustainable, breeds bugs and burnout.
- **Never neglect urgent incidents:** Maintain auditable exception and incident policies.

Good improvements help **teams forecast and deliver value sustainably**, not merely polish dashboards.

## 17. Combining Kanban, Scrum, and XP Practices

Kanban and Scrum need not exclude each other. Scrum sets a framework of accountabilities, events, artifacts, and commitments; Kanban brings a **workflow lens** supporting Scrum Teams when useful. XP boosts safe delivery via fast technical feedback.

| Approach | Contribution to Data-Driven Improvement | Example Practice |
| --- | --- | --- |
| **Kanban** | Explicit workflow, pull rules, WIP, item age, cycle time, throughput, evolutionary improvement | Cap active work; prioritize unblocking aging items. |
| **Scrum** | Sprint Goal creates focus; Daily Scrum inspects progress; Sprint Review and Retrospective drive adaptation | In Sprint, watch flow board for items threatening the Sprint Goal. |
| **XP** | CI, TDD, refactoring, pair programming, test automation cut change costs and late bug feedback | Trial CI/contract tests to cut testing waits and integration bugs. |

### Using Flow Data in Scrum

A Scrum Team can watch work item age in Daily Scrum to see which items help or threaten the Sprint Goal. In Sprint Retrospective, inspect cycle time and wait times to choose one improvement experiment. In Sprint Review, inspect the real Increment with feedback to decide product adaptations.

Kanban **adds no mandatory roles, events, or artifacts** onto Scrum, nor any universal WIP cap. Flow tools must serve **value and transparency**, never bloat systems with ceremony.

### When Is Kanban the Primary Organization Method?

Teams handling product support, operational defects, or continuous requests can use Kanban without fixed Sprints—while keeping customer goals, clear policies, quality controls, and improvement loops. Not every Agile context needs Scrum.

## 18. Common Mistakes When "Improving by the Numbers"

| Mistake | Why Dangerous | Fix |
| --- | --- | --- |
| **Measuring whatever is handy over what matters** | Ticket counts miss bottlenecks and value | Start from decisions needed, then pick fitting metrics. |
| **Skipping start/finish definitions** | Periods or teams become incomparable | Document workflow boundaries and time units. |
| **Watching only averages** | Masks long tails and abnormal delays | Inspect distributions, medians/percentiles, and work item age. |
| **Treating SLE as a firm SLA** | Overpromises to customers | State expectations, data basis, and limits; formalize SLAs separately. |
| **Treating CFDs as causal proof** | Thick review bands needn't mean too few reviewers | Check tickets, wait times, and contributor feedback. |
| **Shrinking WIP by relabeling states** | Pretty numbers hide intact problems | Tie WIP to real states and explicit policies. |
| **Starting as much work as possible** | Raises switching, wait times, and integration bugs | Prioritize finishing; help blocked work and cap WIP. |
| **Running too many trials at once** | Obscures which change moved metrics | Pick focused hypotheses; log concurrent shifts. |
| **Declaring victory after one good week** | Natural noise or item mix misleads | Track across cycles, distributions, and context. |
| **Boosting throughput via fake ticket splits** | Counts climb while value stays flat | Keep consistent item boundaries and check outcomes. |
| **Ignoring bugs and quality debt** | Faster on paper, heavier rework later | Protect DoD, tests, and quality guardrails. |
| **Ranking individuals/teams by metrics** | Drives gaming, hides defects, kills teamwork | Use metrics to improve systems and conversation, never blame. |
| **Creating urgent overrides for everything** | Constant interruptions wreck predictability | Enforce clear expedite rules and track frequency. |
| **Never turning data into decisions** | Dashboards multiply while process stalls | Close every review with concrete actions and re-check dates. |

## 19. Practice Exercises

### Exercise 1 — Calculating and Reading the Four Core Metrics

A team has:

- 3 items in "In Progress," 2 in "Review," 1 in "Testing."
- Over the last four weeks, completed 4, 6, 3, and 5 items.
- Story A started 8 days ago and still awaits review.
- Story B finished 5 days after starting.

**Task:** Compute WIP, average throughput, A's work item age, and B's cycle time. Explain why **A's age cannot serve as its final cycle time**.

**Hint:** WIP = **6 items**; mean throughput = **18 / 4 = 4.5 items/week**; A has age **8 days** and keeps climbing while unfinished; B has cycle time **5 days**. All depend on consistent start/finish conventions.

### Exercise 2 — Reading Cycle Time Data

Calendar-day data for 12 finished items:

~~~text
2, 3, 3, 4, 4, 5, 5, 6, 7, 9, 10, 14
~~~

**Task:** Find median, max, and P85 via nearest-rank. Write a conditional reference SLE statement. Explain why you cannot guarantee 85% of future items finish in the same window.

**Hint:** Median **5 days**, max **14 days**, P85 **10 days** via nearest-rank. Small sample; confirm future items and workflow remain comparable.

### Exercise 3 — Forming Bottleneck Hypotheses

Over three weeks a team's WIP doubles from 7 to 14, throughput stays 3–5 items/week, and Review widens on the CFD.

**Task:** Name at least **three distinct hypotheses**. For each, specify **data or observations to collect** before choosing a fix.

**Hint:** Reviewer time shortage; oversized PRs; vague acceptance criteria; flaky test pipelines; team pulling too fast. Never conclude from CFD alone.

### Exercise 4 — Designing a WIP Limit Experiment

A team holds 12 open items with many waiting in review and testing. Someone proposes capping In Progress = 3 and Review = 2.

**Task:** Write hypothesis, trial policy, observation window, primary metrics, two guardrails, and post-trial decision criteria. Specify how urgent production incidents are handled.

**Hint:** Never turn limits into "columns must stay full"; trial **finish before starting more**, watching cycle time, age, and bugs.

### Exercise 5 — Evaluating Before/After Results

Before trial: throughput 20 items/4 weeks, mean WIP 11, median cycle time 10 days. After trial: throughput 24 items/4 weeks, mean WIP 8, median 7 days. Simultaneously, a vendor fixed a frequent API bottleneck.

**Task:** Write a 150–200 word evaluation separating what data show, what remains unproven, concurrent-change impacts, and next steps.

**Hint:** Positive signals yet unproven causation. Inspect distributions, open items, work mix, quality, and multi-cycle data.

### Exercise 6 — Distinguishing SLE and SLA

A team's history shows 85% of standard bug tickets finish in 10 days. A manager wants to tell customers: "We commit every bug finishes within 10 days."

**Task:** Explain the issue, rewrite a responsible statement, and list what an actual SLA requires if formalized.

**Hint:** SLE reflects conditional historical distributions. SLAs require agreed scope, targets, measurement rules, exceptions, duties, and remedies—never turn percentiles into absolute promises.

### Exercise 7 — Combining Scrum, Kanban, and XP

A Scrum Team's Sprint Goal is "Learners resume lessons without losing progress." Mid-Sprint:

- Many stories await review.
- Partner API contract changes.
- Critical authorization bug surfaces.
- PRs regularly merge near Sprint end.

**Task:** Outline a 24-hour action plan and one next-Sprint improvement experiment, showing how to use Sprint Goal, WIP, work item age, contract tests, CI, and Definition of Done.

**Hint:** Tackle safety and product risk first; keep status transparent; stop pulling work while integration is broken. Retrospective picks a verifiable change.

## 20. Pre-Claim Checklist Before Announcing "Improved Flow"

- [ ] Are start points, finish points, and item types defined consistently?
- [ ] Does the board show **real states**, including blocked, review, testing, and done?
- [ ] Does the team track **WIP, throughput, cycle time, and work item age** as needed?
- [ ] Do we inspect **distributions**, long tails, and open work rather than means alone?
- [ ] Does any SLE state duration, expectation level, item type, and data basis?
- [ ] Were CFD or dashboard signals verified against actual tickets and contributor feedback?
- [ ] Are problems framed as **root-cause hypotheses** rather than premature conclusions?
- [ ] Do experiments specify **concrete intervention, window, metrics, and review point**?
- [ ] Do WIP and pull rules genuinely help finish work rather than shuffling board numbers?
- [ ] Do blocked items list causes, helpers, and clear next actions?
- [ ] Do urgent policies exist and curb expedite label abuse?
- [ ] Were **quality, security, data integrity, testing, and DoD** preserved intact?
- [ ] Are **user outcomes** inspected alongside delivery speed?
- [ ] Do pre/post comparisons note shifts in item types, staffing, APIs, or external factors?
- [ ] Are results used to **keep, adjust, or drop** trials rather than just reporting?
- [ ] Are metrics used for system improvement, never individual ranking or blame?

Checklists aid conversation; small teams may watch just a few vital signals instead of measuring everything. Measurement overhead should never exceed the value of the decisions it supports.

## 21. Summary

- **Kanban improves flow via transparency, WIP control, active flow management, explicit policies, and regular feedback.** Effective adoption evolves from reality instead of overhauling everything to match a template board.
- **Four core flow signals:** WIP shows active workload; throughput shows completion pace; cycle time describes how long finished items took; work item age spots aging open work early.
- **Read distributions and measurement conditions:** Medians, percentiles, SLEs, CFDs, and Little's Law carry assumptions; never turn short-term trends into firm promises.
- **Data generate questions; experiments generate knowledge:** Pick one bottleneck, state a hypothesis, trial a small change, check results and guardrails, then decide next steps.
- **Prioritize finishing over starting:** WIP limits, swarming, early reviews, contract tests, and CI fixes reduce waits—keep practices only if real evidence backs them.
- **Never chase metrics at the expense of value:** Higher throughput alone doesn't prove a better product; check quality, user feedback, and real outcomes.
- **Kanban pairs well with Scrum and XP:** Flow data support Sprint Goals and Retrospectives; engineering practices cut defects and improve incremental delivery.

Whenever a Kanban board shows lots of tickets yet little delivered value, ask: **"Where is work waiting, what evidence shows it, what small change can we trial, and how will we verify its impact?"**

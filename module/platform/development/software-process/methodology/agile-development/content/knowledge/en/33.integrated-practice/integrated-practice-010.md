# Reading Workflow Data to Spot Bottlenecks and Build Forecasts

## Learning Objectives

After this lesson, you will be able to:

- Define the **work item unit**, **Started/Finished** boundaries, active/waiting states, and workflow policies before reading metrics.
- Accurately calculate and interpret **Work in Progress (WIP)**, **throughput**, **cycle time**, and **work item age**; understand how data on **completed items** differs from **in-progress items**.
- Analyze a **Cumulative Flow Diagram (CFD)**, queues, wait times, blockers, and inflow/outflow rates to **form bottleneck hypotheses**, rather than concluding causes from a single chart.
- Use empirical percentiles to establish a conditional **Service Level Expectation (SLE)** without turning it into a **guarantee** or individual productivity score.
- Answer two core forecasting questions: **"How many items can likely finish within N weeks?"** and **"Roughly how many weeks will it take to finish N items?"**.
- Evaluate forecast assumptions across **workflow stability, item type/size, prioritization shifts, arrival variability, sample size, holidays, and quality**.
- Distinguish **throughput-based forecasts, cycle-time-based forecasts, and Monte Carlo simulation**, along with their limits.
- Connect flow data to the **Product Goal, Sprint Goal, Definition of Done, Product Backlog**, quality, user feedback, and improvement decisions.
- Work through an online Java learning platform scenario complete with **consistent datasets, calculations, charts, edge scenarios, experiment plans, and practice exercises**.

> **Core takeaway:** Flow data reveals how work moves and supports forecasts under explicit assumptions; it is **not a crystal ball**, never replaces product decisions, and never labels individuals as "the bottleneck."

## 1. Opening Scenario: "Why Is Everything Almost Done Yet Nothing Ships?"

A team building an **online learning platform** is delivering the learner journey:

> "Enrolled learners can open lessons with proper access, save study progress, and resume where they left off."

At Daily Scrum, teammates report backend coding nearly done, UI merged, and some tests drafted. Yet the Product Owner keeps hearing:

- "Each PBI still lacks a bit of testing."
- "This card is waiting on the integration environment."
- "We pulled in a few fresh requests so nobody sits idle."
- "Maybe next week if no urgent work drops in."

The team tracks a board: `To Do → Development → Review → Waiting for Test → Testing → Done`. Meanwhile, PBIs pile up in **Waiting for Test**, nearly finished work ages quietly, and new requests keep getting pulled in.

Stakeholders ask two distinct questions:

1. **Where is the bottleneck?** Is testing understaffed, or are changes arriving too fast, API contracts vague, or environments blocked?
2. **When will it finish?** What forecast holds water, what caveats must be stated, and what changes invalidate it?

Staring at card counts in one column **answers neither question cleanly**. This practice walks **from metric definitions to calculations, hypothesis tests, forecasts, and improvement experiments**.

### 1.1. Analytical Sequence

```mermaid
flowchart TD
    A["Understand Product Goal & item types"] --> B["Define workflow + Start/Finish + DoD"]
    B --> C["Verify data hygiene"]
    C --> D["Read WIP, throughput, age, cycle time, CFD"]
    D --> E["Spot queues, overload, blocker signals"]
    E --> F["Investigate mechanisms against real behavior"]
    F --> G["Forecast with explicit assumptions & uncertainty"]
    G --> H["Pick improvement trial & guardrails"]
    H --> I["Observe outcomes & update forecast"]
    I --> C
```

Follow the sequence strictly: **define first, compute second; observe first, conclude second; state assumptions alongside forecasts; re-measure after every change**.

## 2. Measurement Boundaries: Without a Definition of Workflow, Numbers Lose Meaning

In Kanban, a **Definition of Workflow (DoW)** specifies how items flow through the system, including **Started** and **Finished** boundaries, active/wait states, WIP rules, explicit operating policies, and **Service Level Expectation (SLE)**.

For this exercise, assume the team adopts:

```text
Intake / Backlog
    |
    v
Ready for Pull       ← not yet Started; excluded from workflow WIP
    |
    v
Development          ← Started when real execution begins
    |
    v
Review
    |
    v
Waiting for Test     ← actively inside WIP even while nobody works on it
    |
    v
Testing
    |
    v
Done                 ← Finished when integrated & meeting DoD
```

`Blocked` can be tracked either as a **tag** on cards inside active columns or as **its own column**. In our practice dataset below, we use a **separate column**, where each blocked card counts **once** in WIP and **is not double-counted in its previous column**.

### 2.1. What Counts as One Work Item?

The team selects **comparably sized PBIs / thin value slices** with clear Done criteria, such as:

- "Revoked learners cannot open restricted lessons via stale links."
- "Saving and reloading progress never marks lessons falsely completed."
- "Upon enrollment, learners open the exact first lesson."

Avoid mixing incompatible items inside the same metric series:

- Two-hour coding subtasks.
- Multi-team epics spanning months.
- Live production incidents.
- Small user stories.
- Routine scheduled ops tasks.

Separate **work item classes** and analyze them distinctly when needed. Splitting one PBI into 10 micro-tickets without changing delivered value boosts throughput on paper while accomplishing nothing real.

### 2.2. Start, Finish, and Customer Exposure Are Three Distinct Moments

| Milestone | Example | What It Measures |
| --- | --- | --- |
| **Request Received** | Learner reports broken lesson open. | Customer wait from initial need/feedback. |
| **Started** | Developers pull PBI into Development. | Starts **work item age** and workflow cycle time. |
| **Finished / Done** | Integrated slice meets **Definition of Done**. | Stops cycle time and adds to throughput. |
| **Released / Exposed** | Feature flag enabled for target learners. | Moment users can actually experience the change. |
| **Outcome observed** | Learners reliably open the right first lesson. | Real value validation, beyond delivery status. |

In Scrum, work **missing DoD never counts as a completed Increment**, even if coded or demoed in UI. **Done also does not automatically mean released** when extra deployment gates apply.

### 2.3. Explicit Working Rules for This Practice

- `Ready for Pull` sits outside active WIP.
- `Development`, `Review`, `Waiting for Test`, `Testing`, and `Blocked` all count inside WIP.
- `Done` requires full integration and DoD; **never mark Done early to pad numbers**.
- Cycle time and age use **calendar days** in this dataset, while throughput uses **weeks**.
- Never alter `Start` or `Finish` mid-series without flagging a boundary change.
- Canceled or dropped items record **a separate exit event**, never folded into Done.

These are **illustrative teaching definitions**, not universal mandates across all teams or Scrum rules.

## 3. Audit Data Quality Before Calculating Anything

Data flows from boards (Kanban/Jira), Git/PRs, CI runs, test logs, and release notes. Tool statuses frequently drift from **real engineering work**.

### 3.1. Minimal Data Schema

| Field | Example | Caution |
| --- | --- | --- |
| `item_id` | `LMS-081` | Immutable ID unaffected by title edits. |
| `class` | `Feature / Defect / Incident` | Segment dissimilar classes cleanly. |
| `started_at` | Actual work start timestamp. | Never substitute ticket creation date for Started. |
| `finished_at` | Timestamp when DoD was met (if any). | Blank while unfinished. |
| `state` | Waiting for Test. | Current state matching DoW. |
| `entered_state_at` | Entry timestamp into wait queue. | Tracks queue-specific aging. |
| `blocked_reason` | Awaiting valid test accounts. | Verifiable hypothesis, never personal blame. |
| `rework / return` | Returned from Testing to Development. | Captures quality loops. |
| `release` | Unreleased / v1.4. | Keeps Done distinct from live user access. |
| `outcome` | Right-lesson open rate. | Value signal carrying clear cohort & denominator. |

Whenever fields are missing, **flag them missing**. Never backfill `finished_at` with today's report date or treat stale abandoned tickets as Done.

### 3.2. Simple Sanity Checks

1. Every item holds **one active state** per point-in-time snapshot.
2. `finished_at` never precedes `started_at` (fix clock/timezone errors first).
3. `Done` items carry valid Finish timestamps and DoD evidence.
4. In-progress items hold **no** `finished_at` (explain reopens or versioning explicitly if present).
5. Blocked cards retain visible **age** and impact rather than sliding back into backlog.
6. Holidays, weekends, timezones, and time units stay consistent.
7. Any change to slicing granularity, columns, or DoD triggers a **marked series break**.
8. Confirm whether urgent incidents entering outside normal intake share the same workflow metrics.

### 3.3. Guard Against Survivor Bias ("Cherry-Picked History")

Reviewing only 20 recently Done PBIs while ignoring PBIs **stuck open for 40+ days** creates artificial optimism. Done items give historical cycle time, yet **live forecasting and risk spotting demand inspecting unfinished work item age too**.

## 4. Core Teaching Dataset: Eight Weeks of an E-Learning Team

We use **fictional teaching data** to practice math and interpretation. No figure represents industry benchmarks or real company records.

Using Section 2's workflow with comparably sized items, the team observes **eight weeks**, starting Week 1 with **13 items already in WIP**.

| Week | Newly Started | Finished (Done) | Week-Start WIP | Week-End WIP |
| --- | ---: | ---: | ---: | ---: |
| W1 | 5 | 4 | 13 | 14 |
| W2 | 5 | 5 | 14 | 14 |
| W3 | 3 | 3 | 14 | 14 |
| W4 | 5 | 5 | 14 | 14 |
| W5 | 4 | 4 | 14 | 14 |
| W6 | 6 | 6 | 14 | 14 |
| W7 | 4 | 4 | 14 | 14 |
| **W8** | **10** | **4** | **14** | **20** |
| **Total** | **42** | **35** | — | — |

This dataset assumes **zero canceled/withdrawn items**; otherwise WIP conservation subtracts non-Finished exits explicitly.

### 4.1. Verifying WIP via Flow Conservation

```text
WIP_end = WIP_start + Started - Finished
```

Example for W8:

```text
WIP_end(W8) = 14 + 10 - 4 = 20 items
```

Across all eight weeks:

```text
End of W8 WIP = 13 + (42 Started) - (35 Finished)
              = 20 items
```

**Notice:** Weeks W1–W7 held steady at 14 end-of-week WIP, whereas W8 had **10 Started vs. 4 Finished**. Sustained imbalance here **grows unfinished backlogs**.

### 4.2. Why W8 Is Not a "High-Productivity Week"

W8 saw **10 items started** — the highest in eight weeks — yet only **4 Done**. Reporting "the team completed 10 new items" based on intake confuses **busy starts** with **finished delivery**.

Ask instead:

- Why did so many new PBIs start?
- Were there legitimate urgent needs or shifting Product Owner priorities?
- Were nearly-Done cards stuck awaiting verification?
- Did item sizing or work types shift?
- Did aging cards receive finishing help?
- Did all Done cards uphold the **shared DoD**?

A WIP spike is an **investigation trigger**, never instant proof that a person or role failed.

## 5. Inspecting State Snapshots to Locate Queues

During W8, the team captures daily **end-of-working-day snapshots** after updating card statuses.

| W8 Day | Development | Review | Waiting for Test | Testing | Blocked (Separate) | **End-of-Day WIP** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Monday | 4 | 3 | 6 | 2 | 0 | **15** |
| Tuesday | 4 | 3 | 7 | 2 | 1 | **17** |
| Wednesday | 4 | 3 | 8 | 2 | 1 | **18** |
| Thursday | 3 | 3 | 9 | 2 | 1 | **18** |
| Friday | 3 | 4 | 9 | 2 | 2 | **20** |

Row sums match end-of-day WIP cleanly. **Blocked items count strictly in their own column, never twice.**

### 5.1. Daily WIP Movements

| W8 Day | Day-Start WIP | Started | Finished | Day-End WIP |
| --- | ---: | ---: | ---: | ---: |
| Monday | 14 | 2 | 1 | 15 |
| Tuesday | 15 | 2 | 0 | 17 |
| Wednesday | 17 | 2 | 1 | 18 |
| Thursday | 18 | 1 | 1 | 18 |
| Friday | 18 | 3 | 1 | 20 |
| **Total** | — | **10** | **4** | **20** |

Daily movements reconcile **100%** with weekly summary numbers: WIP 14 → 20, Started 10, Finished 4.

### 5.2. Signals Emerging from Snapshots

- `Waiting for Test` grew from **6 to 9**, while `Testing` showed **2** at each snapshot.
- `Blocked` rose from **0 to 2**; examine **what blocks them**, not just headcount.
- Total WIP climbed from **15 to 20** across Mon–Fri snapshots.
- `Development` dropped from 4 to 3, which **does not prove Developers slacked off** — they may have paired on tests, triaged incidents, or polished slices.
- `Testing` holding 2 items at end-of-day **does not mean testers handled only two cards all week** — items likely moved in and out mid-day.

**Sound conclusion:** Clear signs show **a pre-test queue building up**, calling for inflow/outflow and wait-time checks. **Not yet enough evidence to declare "QA is the bottleneck."**

### 5.3. Why Snapshots Alone Fall Short

A swelling queue might stem from:

- Changes arriving **in bursts** after bulk merges.
- Flaky or unavailable staging environments.
- Unclear API contracts or missing acceptance criteria stalling test prep.
- Integration bounces sending cards backward.
- Pull/review batching policies starving steady test flow.
- Items arriving right before snapshot time and clearing quickly next morning.

Inspect **trends, queue durations, arrival/departure flows, blocker details, and live team context**.

## 6. Throughput: How Much Actually Finishes?

Under our DoW, **throughput** measures PBIs/slices reaching Done per time window.

From W1–W8:

```text
Weekly throughput = [4, 5, 3, 5, 4, 6, 4, 4]
Total Done        = 35 items
Weekly mean       = 35 / 8 = 4.375 items/week
Weekly median     = (4 + 4)/2 = 4 items/week
Observed range    = 3 to 6 items/week
```

This is **not a guarantee** that every future week finishes 3–6 items. Future weeks could hit 0 during outages, holidays, or heavy work — or exceed 6 once bottlenecks ease.

### 6.1. A Story-Point-Free Metric

Counting finished items works reliably when **work units share rough sizing**. Splitting cards purely to inflate Done counts corrupts throughput.

Teams can preserve clarity by:

- Grouping **reasonably comparable work classes**.
- Logging any slicing policy changes explicitly.
- Separating incidents, research spikes, and features where appropriate.
- Evaluating **quality and user outcomes** alongside counts.

Never rank Developers by personal throughput or equate `35 Done items` with `35 equal units of customer value`.

### 6.2. Throughput Is a Distribution, Not Just a Mean

The weekly sequence shows natural variability. Forecasting solely from the **mean 4.375** throws away the spread between 3 and 6.

Later in forecasting, we will check:

- Actual rolling **four-week windows**.
- Multiple **throughput sequences**.
- Resampling weekly throughput under explicit assumptions.

Never equate **velocity = throughput**: velocity typically sums internal story-point estimates, whereas throughput here counts real DoD-verified deliveries.

## 7. Cycle Time: How Long Did Finished Items Take?

To look past averages, the team samples **20 recently Done items** under consistent Start/Finish boundaries and comparable work class. Sorted **calendar-day** cycle times:

```text
[8, 10, 12, 13, 14, 15, 16, 17, 18, 18,
 19, 20, 21, 22, 24, 25, 27, 30, 35, 45]
```

### 7.1. Core Summary Statistics

| Measure | Calculation | Result |
| --- | --- | ---: |
| **Sampled Done items** | Count of observations. | **20** |
| **Sum of cycle times** | Sum of all 20 values. | **409 item-days** |
| **Mean** | 409 / 20. | **20.45 calendar days** |
| **Median** | Average of ranks 10 & 11: (18 + 19)/2. | **18.5 calendar days** |
| **Min / Max** | First and last values. | **8 / 45 days** |
| **Nearest-rank p85** | Rank ceil(0.85 × 20) = 17 → 17th value. | **27 days** |
| **Nearest-rank p95** | Rank ceil(0.95 × 20) = 19 → 19th value. | **35 days** |

**Percentile note:** Tools vary in interpolation formulas. This guide uses **nearest-rank** for transparent hand checking; declare your method whenever reporting tool numbers.

### 7.2. What Does p85 = 27 Days Mean?

Across **the 20 sampled Done items**, **17/20 = 85%** finished in **27 calendar days or fewer** under these definitions.

It **never guarantees** a new PBI finishes within 27 days. Relying on it as a forward SLE requires conditions such as:

- Work types and sizes remain **comparable**.
- DoW, Start/Finish bounds, DoD, and environment stability hold **steady**.
- Historical sample avoids dropping very old open items.
- Urgent expedites or severe incidents haven't reshaped capacity.

With only **20 points**, tail percentiles carry **substantial sampling uncertainty**. A couple of slow items can swing p85 markedly. Never state `85% guaranteed accurate for every item`.

### 7.3. Averages Hide Long Tails

That **45-day** outlier might be an item stuck on test environments or partner contracts. Reporting merely "20.45 days on average" masks tail risks.

Investigate:

- Where did the 35- and 45-day cards spend their waiting time?
- Did they bounce from Testing back to Development?
- Were they truly the same class as fast cards?
- Could different vertical slicing get value to learners sooner?
- Did Done criteria stay consistent?

**Percentiles don't diagnose causes** — they prompt sharper questions and safer expectations.

## 8. Work Item Age: Unfinished Work Is Vital Signal

**Work item age** tracks elapsed time from `Started` to **now** for any item not yet Finished. It is **not cycle time**, and must never be ignored simply because `finished_at` is blank.

Snapshot at W8 Friday close:

| Fictional ID | Item | Current State | Age from Started | Time in Current State | Signal |
| --- | --- | --- | ---: | ---: | --- |
| **LMS-081** | Revoke lesson access | Waiting for Test | **33 days** | 8 days | Exceeds historical p85. |
| **LMS-082** | Open first lesson on mobile | Waiting for Test | **26 days** | 10 days | Near p85, long test wait. |
| **LMS-083** | Two-device progress sync | Blocked | **19 days** | 6 days | Environment/data dependency needs resolving. |
| **LMS-084** | Handle duplicate enrollment submits | Review | **11 days** | 2 days | Inspect readiness and assist review. |
| **LMS-085** | Reject unauthorized lesson URLs | Testing | **7 days** | 3 days | Verify permission edge test cases. |

These ages represent **live open items separately**. Never append them into the 20-item Done cycle-time array.

### 8.1. Two Separate Clocks

```text
Work item age         = now - Started            (unfinished)
Time in current state = now - entered_state_at
Cycle time            = Finished - Started       (Done only)
```

LMS-081 carries **33 days total age**, yet spent **8 days** in `Waiting for Test`. Clearly it wasn't blocked purely in Testing for all 33 days; diagnosing delay requires inspecting **its full state transition history**.

### 8.2. Never Subtract Age from p85 to Promise Remaining Days

With historical p85 = 27 days, a 26-day-old open item **is not guaranteed to finish in one day**.

Why?

- p85 describes the **unconditional Done distribution**.
- An item still open at day 26 represents a **conditional survivor distribution** — it has already beaten 26 days unfinished.
- **Conditional remaining time** cannot be computed via `p85 - age`.
- Ultra-aged unfinished cards are absent from Done samples, creating **censoring/survivor bias** if Done cycle times are read alone.

Use Work Item Age as an **early intervention alert**, never a naive subtraction countdown.

### 8.3. Actions When Items Age Out

Teams can respond by:

1. Checking whether the card remains valuable and rightly prioritized.
2. Uncovering **why it hasn't finished**: missing tests, unclear contracts, blockers, high WIP?
3. **Swarming or pairing** to unblock progress sensibly.
4. Halting new starts while WIP stays high and bottlenecks persist.
5. Negotiating **smaller vertical slices** without lowering DoD.
6. Updating stakeholder forecasts transparently instead of hiding item age.

Never turn `age > p85` into blame aimed at the card's assignee.

## 9. Cumulative Flow Diagram: Watching Queues Evolve Over Time

A **Cumulative Flow Diagram (CFD)** plots cumulative item counts across workflow states over time. Across multi-band state charts, **vertical band thickness** indicates WIP per state over time.

To practice the math cleanly without custom charting suites, examine **two cumulative curves**:

- **Cumulative Entered WIP:** initial active items (13) plus cumulative new Starts.
- **Cumulative Finished:** cumulative Done deliveries since week 0.

| Week End | Cumulative New Starts | Cumulative Entered WIP (13 + Starts) | Cumulative Finished | **Gap = WIP** |
| --- | ---: | ---: | ---: | ---: |
| W1 | 5 | 18 | 4 | **14** |
| W2 | 10 | 23 | 9 | **14** |
| W3 | 13 | 26 | 12 | **14** |
| W4 | 18 | 31 | 17 | **14** |
| W5 | 22 | 35 | 21 | **14** |
| W6 | 28 | 41 | 27 | **14** |
| W7 | 32 | 45 | 31 | **14** |
| W8 | 42 | 55 | 35 | **20** |

```mermaid
xychart-beta
    title "Illustrative Cumulative Flow: 13 Initial WIP + Starts vs. Finished"
    x-axis [W1, W2, W3, W4, W5, W6, W7, W8]
    y-axis "Cumulative Items" 0 --> 60
    line [18, 23, 26, 31, 35, 41, 45, 55]
    line [4, 9, 12, 17, 21, 27, 31, 35]
```

**How to read it:** vertical distance between curves **at any week** shows WIP within defined workflow bounds. From W1 to W7 that gap held at 14; at W8 it widened to 20 as arrivals outpaced completions.

### 9.1. CFDs Have Multiple Views

Full CFDs display stacked **per-state bands**; our two-line summary teaches **flow conservation math** rather than replacing full multi-stage queue inspection.

From W8's daily state table (Section 5), teams can render daily stacked bands confirming **`Waiting for Test` widening**. Yet renaming `Testing`, double-counting blocked items, or losing transition history will distort any CFD visually.

### 9.2. Four Questions to Ask of Any CFD

- **Which band is widening?** Is a queue building up?
- **Which band sits flat?** Are items stalled or blocked from being pulled?
- **How does arrival slope compare to departure slope?** Are we starting faster than finishing?
- **Did policies or measurement definitions shift?** Did bands move from real work or board edits?

Never announce "reviewers/testers are slow" just from a fat band. **Verify flow transitions, item ages, blockers, and quality rules.**

## 10. Spotting Bottlenecks: Separating Signals, Hypotheses, and Evidence

A **bottleneck** is any constraint limiting the **entire stream from finishing value faster, steadier, or more safely**. Constraints can shift over time.

### 10.1. Practical Diagnostic Matrix

| Observation | Candidate Hypothesis | Evidence Needed | Trial Intervention |
| --- | --- | --- | --- |
| Waiting for Test jumps 6 → 9. | Arrivals exceed test pull/finish rate. | Queue arrivals/pulls, wait time, true test bandwidth. | Cut batch size, cap pulls, swarm on verification. |
| Testing stays at 2 items daily. | Environment/capacity cap or Testing WIP limit. | Active test duration, completions, environment availability. | Fix test infra bottlenecks, target automation. |
| Blocked climbs 0 → 2. | Contract ambiguity, env access, missing test fixtures. | Blocker logs, blocked duration, resolution authority. | Escalate cleanly, harden contracts & CI fixtures. |
| W8 starts 10 while finishing 4. | Unbounded intake/priority pushes inflate WIP. | Priority change log, item mix, WIP ages. | Enforce pull discipline; finish near-Done items first. |
| Auth card reaches age 33 days. | Late testing or lingering external waits. | Full state timeline and time-in-state log. | Swarm to unblock; inspect permission complexity. |
| Defects surface mainly post-release. | Checks/DoD fail to catch gaps early. | Bug types, detection stage, test coverage. | Shift contract, integration, and security checks left. |

**One observation fits multiple explanations.** Hiring extra testers won't fix anything if incoming builds arrive **lacking clear acceptance criteria or stable test environments**.

### 10.2. Crucial Trap: Optimizing a Non-Constraint

If Developers code twice as fast while PBIs sit 10 days waiting for Test, tools generating even more code simply **pack queues thicker**.

Likewise, if broken test environments block QA, demanding tester overtime **leaves the true constraint untouched**. Fixing **one unreliable contract check or test-data script** often accelerates the whole stream far more than adding headcount locally.

### 10.3. Never "Sweep Cards Into Other Columns" for Prettier Charts

Anti-patterns to avoid:

- Sending blocked cards back to Backlog to **shrink WIP artificially**.
- Calling merged code Done and pushing Testing to next Sprint.
- Inventing an "Almost Done" parking column outside DoW bounds.
- Slicing trivial micro-tickets just to **inflate throughput**.
- Judging tester productivity from `Testing = 2 items` while ignoring broken environments.

**Metrics serve reality when honest — never when gamed for cosmetic reports.**

## 11. Testing the Hypothesis: "Is Waiting for Test the Bottleneck?"

We saw `Waiting for Test` rise from 6 to 9 in W8. To test whether this reflects **downstream pull capacity limits** or a brief arrival burst, measure **queue arrivals and pulls**.

### 11.1. Supplemental Queue Flow Example

Suppose transition logs from **Monday close through Friday close** show:

| Period | Start Waiting for Test | Arrivals Into Queue | Pulled Into Testing | End Waiting for Test |
| --- | ---: | ---: | ---: | ---: |
| Tuesday | 6 | 2 | 1 | 7 |
| Wednesday | 7 | 3 | 2 | 8 |
| Thursday | 8 | 2 | 1 | 9 |
| Friday | 9 | 2 | 2 | 9 |
| **Total Flow** | — | **9** | **6** | — |

```text
Queue_end = Queue_start + Arrivals - Pulls

Friday close Waiting for Test
  = 6 + 9 - 6
  = 9 items
```

Counts match Section 5 snapshots identically. This **supplemental synthetic data** illustrates queue balance. Note `Pulls` out of the queue into Testing **do not mean 6 PBIs reached Done** — Testing may uncover bugs, stall, or bounce items backward.

### 11.2. What Can We Conclude?

**Supported claims:**

- Over four days, **9 items arrived** while only **6 were pulled out**.
- Net queue grew by **+3 items**.
- Continued mismatch threatens **rising age in test wait**, stretching cycle time and variance.
- Inspect **Testing pull rate** and why items stall before/inside Testing.

**Unsupported leaps:**

- "Testers work slower than Developers" purely from numbers.
- "We definitely need two new QA hires."
- "Just raise Testing WIP limits to clear work faster."
- "Skip tests to cut cycle time safely."
- "All 9 queued cards will finish Done next week."

Bridge hypothesis to action by checking real blockers: environment uptime, test data readiness, ordering rules, specialized skills, integration bugs, release freezes, or ambiguous acceptance criteria?

### 11.3. Watch for Shifting Bottlenecks

Suppose the team automates API verification and shrinks `Waiting for Test`. Soon after, `Review` swells because only one senior holds merge permission — the constraint **shifted upstream**.

Evaluate improvements **system-wide**:

- Did total WIP and Work Item Age improve?
- Did DoD-verified throughput and cycle time change?
- Did escaped defects or permission/data issues change?
- Did queues, rework, or unintended side effects pop up elsewhere?
- Do learners receive usable Increments sooner?

**Never locally optimize one column at the expense of whole-system value and quality.**

## 12. Little's Law: Diagnostic Thinking Tool, Not an Automatic Forecasting Machine

**Little's Law** relates long-run average inventory inside a stable system, average departure rate, and average residence time:

```text
L = λ × W

L: average number of items inside system boundaries
λ: average completion / throughput rate leaving system
W: average time an item spends inside boundaries
```

Translated to workflow metrics:

```text
Average WIP ≈ Average Throughput Rate × Average Flow Time
```

### 12.1. Conditional Example

Across W1–W7, **31 items reached Done**:

```text
W1–W7 mean throughput
  = 31 / 7 weeks
  ≈ 4.43 items/week
```

If we **further assume** that:

- The system remained reasonably stationary over W1–W7.
- **Time-averaged WIP** truly hovered near 14 (not merely Friday snapshots matching 14).
- Start/Finish boundaries, item classes, and hygiene remained stable.

Then average flow time approximates:

```text
Average Flow Time ≈ 14 / 4.43
                  ≈ 3.16 weeks
                  ≈ 22.1 calendar days (using 7-day weeks)
```

This yields a **conditional estimate**, not directly measured item cycle time. Section 7's 20-item Done sample averaged 20.45 days — **never cite that closeness as "proving Little's Law"**, because sample periods/items differ and we lacked continuous time-averaged WIP tracking.

### 12.2. Why Not Divide W8 WIP by W8 Throughput Directly?

W8 ended at WIP = 20 with throughput = 4. Dividing:

```text
20 / (4 items/week) = 5 weeks
```

**Never justifies promising "every PBI now takes 5 weeks,"** because:

- 20 is one **end-of-week snapshot**, not a steady time-average.
- WIP **surged sharply mid-week**, violating stability assumptions.
- Single-week throughput fluctuates widely.
- Waiting items carry varying ages and item types.
- Little's Law ties **system-wide averages**, not individual ship dates.

### 12.3. Conditions to Check Before Applying Little's Law

| Condition | Practical Check |
| --- | --- |
| **Consistent bounds** | Do WIP, throughput, and flow time share identical Start/Finish? |
| **Proper time average** | Is WIP sampled continuously rather than cherry-picking one snapshot? |
| **Approximate stability** | Have arrivals and completions balanced over an adequate stretch? |
| **Conserved items** | Are canceled or rerouted cards accounted for cleanly? |
| **Comparable units** | Are units consistent PBIs/slices rather than epics mixed with subtasks? |
| **Data hygiene** | Have workflow states, DoD, and slicing rules stayed uniform? |
| **Proper framing** | Interpreted as averages, never individual SLA deadlines? |

**Little's Law shines when exposing contradictions**: if WIP steadily swells while throughput stays flat, no team should expect cycle times to stay short.

## 13. From Cycle Time Percentiles to Service Level Expectation (SLE)

In Kanban, a **Service Level Expectation (SLE)** states a probabilistic forecast for **how long an item takes to traverse the workflow**, typically anchored in empirical history. It is **not** a legal SLA or rigid guarantee that "every item finishes by day X."

For Section 7's sample, a clear SLE reads:

> **"For comparable PBIs/slices under our current DoW, roughly 85% of historically completed items took 27 calendar days or fewer."**

When projecting forward, qualify explicitly that **20 data points remain volatile** and require recalibration whenever workflow, scope mix, or distributions shift.

### 13.1. Why Small Samples Breed False Confidence

With 20 observations:

- Nearest-rank p85 depends strictly on the **17th item**.
- Just two stalled cards or a shift in work complexity swing percentiles sharply.
- **Ultra-aged open WIP** hasn't hit Done yet and stays invisible in cycle-time history.
- Tightening WIP or upgrading tests makes historical periods **less representative** of tomorrow.

High-stakes dates call for **segmented analysis, dependency tracking, and active checks** — never treating an empirical 85% percentile as legal assurance.

### 13.2. SLE vs. SLA vs. Internal Target

| Concept | Purpose | Example |
| --- | --- | --- |
| **SLE** | Probabilistic workflow duration expectation from data. | Roughly 85% of similar PBIs finished in ≤ 27 days in sample. |
| **SLA** | Formal service agreement carrying explicit obligations/remedies. | Contracted incident response commitment. |
| **Improvement target** | Desired future capability not yet reached. | Aim to lower p85 cycle time without raising defects. |
| **Scope/volume forecast** | Estimate volume or completion window under assumptions. | Using historical throughput, roughly how long for N items? |

Never **relabel an internal wish an SLE** lacking historical grounding, and never **convert an SLE into a binding SLA** without contractual authority and backing controls.

### 13.3. Using Work Item Age as an Early Trigger

Take LMS-081 at age 33 days, exceeding historical p85 = 27 days. During daily flow review, ask:

1. Is this item still high-priority, and why is it stuck?
2. Is an external dependency blocking it?
3. Who can swarm, reprioritize, or unblock it?
4. Does it jeopardize the Sprint Goal or product quality?
5. Must stakeholder forecasts be refreshed?

**Never attach red alerts just to shame assignees.** Aging exposes systemic friction and queue policies, not "slow people."

## 14. Forecast Question 1: "How Much Can Finish in Four Weeks?"

This frames a **fixed-date, variable-scope** problem: hold the time window steady and examine feasible throughput volume rather than locking an oversized shopping list upfront.

### 14.1. Starting Estimate from the Mean

From Section 6's eight-week throughput:

```text
Mean throughput ≈ 4.375 items/week

Simple expected four-week volume:
  ≈ 4 × 4.375
  ≈ 17.5 items
```

**17.5 represents an expected average**, never claiming "we will ship half a ticket" or guaranteeing 17–18 items.

### 14.2. Inspect Observed Rolling Four-Week Windows

Across W1–W8, five consecutive four-week spans exist:

| Window | Weekly Throughputs | Four-Week Total Done |
| --- | --- | ---: |
| **W1–W4** | 4, 5, 3, 5 | **17** |
| **W2–W5** | 5, 3, 5, 4 | **17** |
| **W3–W6** | 3, 5, 4, 6 | **18** |
| **W4–W7** | 5, 4, 6, 4 | **19** |
| **W5–W8** | 4, 6, 4, 4 | **18** |

```mermaid
xychart-beta
    title "Observed Throughput Across Rolling 4-Week Windows"
    x-axis [W1-W4, W2-W5, W3-W6, W4-W7, W5-W8]
    y-axis "Done Items" 0 --> 20
    bar [17, 17, 18, 19, 18]
```

**Sound phrasing:**

> "Across five recent four-week windows under current definitions, the team delivered 17 to 19 items. Use this as a starting anchor for scoping the next four weeks — not a guaranteed floor."

### 14.3. Why Calling 3/5 "60% Certainty" Fails Statistically

Three of five windows finished 18+ items. Yet:

- Windows **overlap heavily** — W4 contributes to four of the five counts.
- Only **eight historical weeks** exist, a tiny dependent dataset.
- W8 already signals **rising WIP and test queues**, suggesting shifting conditions ahead.
- Future throughput stays sensitive to holidays, outages, item sizes, and reprioritization.

Never state "there is an exact 60% probability of finishing ≥18 items in four weeks" from overlapping rolls. It is **descriptive history**, not a calibrated predictive distribution.

### 14.4. Making Scope Choices Around Fixed Dates

Facing a learner launch event in four weeks, teams can:

- Lock in a **minimum viable value slice** hitting the core goal.
- Protect DoD quality and mandatory safety/access checks.
- Rank remaining enhancements cleanly by user value.
- Flag test queues, scope volatility, and integration risks upfront.
- Negotiate **realistic capacity** rather than saying yes to 25 items just to please marketing.

Volume forecasts **never choose highest-value features automatically**. Product Owner and Developers collaborate on ordering and slicing.

## 15. Forecast Question 2: "Roughly How Long to Finish 18 Items?"

This frames a **fixed-scope, variable-date** problem: fix item count and estimate time horizons from empirical flow.

Start cleanly with a **workflow capacity question**:

> **"Roughly how many weeks for the whole workflow to finish the next 18 Done items regardless of specific IDs?"**

Notice how this differs from:

> **"By when will all 18 named PBIs in release R reach Done?"**

If other urgent tasks or non-release items also run through the team, treating total workflow throughput as dedicated solely to Release R breeds **false optimism**. Named releases demand **actual priority order, release capacity share, dependencies, and slowest-item risks**.

### 15.1. Rough Point Estimate from Mean Throughput

```text
Target = next 18 Done items

18 / 4.375 ≈ 4.11 weeks
```

**4.11 weeks is merely a rough ratio**, never a probabilistic range or promise of "Monday morning in Week 5." Deliveries come in discrete integer counts across fluctuating weeks.

### 15.2. Sample Sequences Drawn from Historical Throughput

Assuming future weeks draw from observed `[4,5,3,5,4,6,4,4]` under comparable conditions, trace illustrative scenarios:

| Scenario | Next Weekly Throughputs | When Cumulative Hits ≥18 |
| --- | --- | --- |
| A | 4, 5, 4, 5 | **Week 4** (exact 18). |
| B | 3, 4, 4, 4, 4 | **Week 5** (reaches 19). |
| C | 6, 6, 6 | **Week 3** (reaches 18; rare best-case). |
| D | 3, 4, 5, 5, 4 | **Week 5** (reaches 21). |
| E | 4, 4, 4, 4, 4 | **Week 5** (reaches 20). |
| F | 4, 6, 3, 5 | **Week 4** (reaches 18). |

**These hand-picked trajectories aid intuition — they are neither independent trials nor formal percentiles.** Never deduce probabilities from six hand-picked rows.

### 15.3. Basic Throughput Monte Carlo Mechanics

A straightforward simulation algorithm:

1. Prepare verified **weekly historical throughput array**.
2. Set target **N = 18** additional Done items.
3. In each trial, **randomly sample with replacement** one historical week at a time.
4. Accumulate completions until **cumulative Done ≥ 18**.
5. Record elapsed weeks needed.
6. Repeat thousands of runs, extract percentiles, and **examine assumption limits**.

Pseudocode:

```text
samples = [4, 5, 3, 5, 4, 6, 4, 4]
target = 18
results = []

repeat 10_000 times:
    done = 0
    weeks = 0

    while done < target:
        weekly_done = random_choice_with_replacement(samples)
        done = done + weekly_done
        weeks = weeks + 1

    results.append(weeks)

report distribution and percentiles(results)
```

This **illustrative pseudocode** is not executed directly in this lesson. Real applications must validate sample integrity, manage random seeds, handle zero-throughput weeks or incomparable items, and inspect convergence.

### 15.4. How Clean Models Stay Mathematically Precise Yet Dangerously Wrong

Even if you assume future weeks draw **independently and uniformly** from those exact eight numbers `[4,5,3,5,4,6,4,4]` with zero outside shocks, exact combinatorics under that toy model yield:

- Toy-model probability of **≥18 items within 4 weeks**: roughly **48.5%**.
- Within **5 weeks**: roughly **99.4%**.
- Model **85th percentile duration**: **5 weeks**.

**Those percentages belong strictly to the toy model**, never real-world certainty. In reality:

- W8 already flashed rising WIP and growing test queues.
- Real weeks **correlate**: multi-week outages or blockers depress consecutive weeks together.
- Eight historical weeks omit seasonal holidays and major architecture shifts.
- PBIs vary in size and risk.
- Actual scheduling faces urgent expedites, cancellations, and mixed priorities.

A simulation looks ultra-confident whenever **bad outcomes absent from tiny historical samples are locked out by assumption** — never confuse safe reality with sample blindness. **Arithmetic precision never equals forecast reliability.**

### 15.5. Communicating Forecasts to Support Real Decisions

A responsible statement reads:

> "Assuming item mix and capacity stay comparable to our past eight weeks, completing roughly 18 workflow items spans around four to five weeks. Throughput sampling reflects historical variance under steady-state assumptions, though rising W8 WIP and test queues push real confidence below raw model math. We are actively addressing blockers, protecting top-priority work, tracking updates, and holding off on locking a fixed date until scope and quality gates clear."

**Whenever stakeholders attach heavy consequences to a date**, assess risks, scope stability, staffing, contingency, and defensible scope cuts — never treat Monte Carlo output as an automatic contract.

## 16. Cycle-Time Forecasting per Item: When and How?

### 16.1. Appropriate Use

When estimating a single new item of familiar class lacking unusual blockers:

> "Once a standard PBI Starts, what duration range does the workflow typically take?"

Cycle time history and a **conditional SLE** frame conversations usefully — e.g., **85% of sampled Done items took ≤ 27 days**. Yet 20 samples remain fragile, particularly after W8's queue jump.

### 16.2. When Single-Item SLE Must Not Be Applied Directly

- A card currently **aged 33 days** and blocked: cannot cite 27 days since it already passed that threshold.
- An epic spanning **five sequential PBIs**: never apply one historical PBI duration to a whole epic.
- High-risk data migrations falling outside typical feature classes.
- Unstarted backlog items where stakeholders ask **total lead time from request**: pre-Start intake wait adds separately.
- Multi-PBI dependent releases: **individual percentiles never determine combined release duration**.

### 16.3. Never Add Individual p85s to Forecast Whole Releases

Suppose three linked items each carry an individual 27-day SLE. Saying:

```text
3 × 27 days = 81 days is the combined p85
```

is **mathematically false** absent knowing sequence, parallel capacity, dependencies, and joint distributions. Percentiles of sums or maxima **almost never equal the sum of individual percentiles**.

For multi-item releases, rely on **throughput models paired with dependency mapping** and risk triage rather than multiplying SLEs mechanically.

### 16.4. How Work Item Age Refines Live Forecasts

Age spotlights active schedule risk:

- Open cards older than p85 demand inspection of **causes and finishing paths**.
- Multiple aging cards **clustered ahead of one gate** warn that upcoming throughput will feel that bottleneck.
- As teams clear blockers or standardize contracts, re-baseline samples after new policies stabilize.
- For remaining time on in-progress items, analyze **state transitions and conditional data**, never `SLE - age`.

**Refresh forecasts with emerging evidence — never bully cards into "moving faster to match percentiles."**

## 17. What Shifts Forecasts? Scope, Work Mix, Quality, and Risk

Every forecast quietly assumes **the future resembles the past**. Several realities routinely break that assumption.

### 17.1. Scope Changes

Suppose a release initially needs **18 Done PBIs**. After feedback, the Product Owner adds three critical PBIs and drops two unneeded ones:

```text
Updated scope = 18 + 3 - 2 = 19 PBIs
```

Never report "the team slipped by one PBI" without highlighting **scope inflow**. Nor count **2 dropped PBIs** as 2 completed deliveries.

Track both lines transparently on a **Burnup chart**:

- **Cumulative Done.**
- **Effective Total Scope.**

Document justified scope shifts rather than hiding changes to make progress slopes look steady.

### 17.2. Expedites and Security Incidents

Discovering an auth bug exposing private lessons requires **immediate triage and containment**. Mitigation consumes real capacity; whenever past throughput reflects mostly routine feature work, release forecasts immediately turn **over-optimistic**.

Never waive DoD or security tests under incident pressure. Update forecasts to reflect **true capacity, risks, and shifting priorities**.

### 17.3. Calendars, Holidays, and Working Rhythm

Teams may work 5-day weeks while measuring cycle time in **calendar days**. For calendar projections:

- Account for public holidays, rotations, release freezes, and approval windows.
- Never conflate **1 calendar week = 5 working days = 7 calendar days**.
- Adjust samples if holiday weeks distort normal output.
- Recalibrate whenever team composition or working rules change.

### 17.4. Policy Shifts in WIP or Quality Bars

Tightening WIP and moving tests upstream can **dip throughput temporarily** while aging cards clear, followed by steadier flow later. Strengthening DoD for strict access checks can raise cycle times simply because **Done now requires higher quality**.

Record baseline breaks, equivalences, and side effects before declaring wins or losses.

### 17.5. Forecast Assumption Register

| Assumption | Signal It Still Holds | Re-Forecast Trigger |
| --- | --- | --- |
| Same workflow bounds | Start/Finish and DoD unchanged | Column edits or redefined Done |
| Comparable PBI profile | Similar size and risk distribution | Surge in heavy migrations or incidents |
| Steady capacity | Throughput, blockers, staffing near norms | Key absences or environment freezes |
| Fixed target scope | PO confirms scope unchanged | Added, split, or cut release PBIs |
| No emerging bottlenecks | Stable CFD bands, ages, queues | Waiting for Test or Blocked expands sharply |
| Quality gates intact | Tests, DoD, and defects honest | Emerging data/auth risks demanding pause |
| Representative history | Consistent periods & instrumentation | Logging changes or ultra-short history |

A strong forecast states explicitly: **"Assuming A/B/C hold, expect D; whenever X breaks, we re-forecast."**

## 18. Integrating Flow Forecasts with Scrum and Product Decisions

### 18.1. In Scrum, Forecasts Never Replace the Sprint Goal

Scrum anchors direction and quality through **Product Goal, Sprint Goal, Increment, and Definition of Done**. Throughput forecasts help **Product Owner and Developers** judge feasibility, slice cleanly, and order backlogs.

Keep boundaries sharp:

- **Sprint Goal** commits to cohesive value, never "close exactly 18 tickets."
- **Sprint Backlog** belongs to self-managing Developers, adapting as insights emerge.
- The Product Owner optimizes **Product Backlog** value without jamming raw throughput quotas into Sprints.
- Any PBI missing DoD **never counts as Done** to match a forecast.
- Sprints often carry discovery spikes, risk reduction, or fixes poorly captured by raw item counts.

### 18.2. In Kanban, Forecasts Guide Pull and Policy Design

WIP/age/cycle time/throughput empower teams to:

- Spot **aging work needing help**.
- Throttle new pulls when active work swells.
- Ground **conditional SLEs** once samples qualify.
- Shape **classes of service** and genuine expedite thresholds.
- Continuously tune workflow policies from empirical evidence.

**No universal "optimal WIP limit" exists.** Test and calibrate limits empirically around team structure and work mix rather than chasing pretty curves.

### 18.3. Forecasts Never Answer "What Matters Most?"

Finishing 18 items in 4–5 weeks tells nothing about whether those are the **18 items helping learners enroll and stay engaged**.

The Product Owner and Developers must still decide:

- Which **learner journey** completes end-to-end?
- Which **dependencies** dictate mandatory order?
- Which **thin vertical slice validates assumptions earliest**?
- Which access, data, and quality risks are non-negotiable?
- Which post-release outcomes confirm genuine value?
- If time squeezes, **which slices stay and which defer**?

Only combining **product purpose + flow evidence + quality bars + user feedback** yields sound Agile choices.

## 19. From Bottleneck Detection to Evidence-Backed Improvement Trials

W8 data shows:

- **10 Started** vs. **4 Finished**.
- **Week-end WIP climbed 14 → 20**.
- `Waiting for Test` jumped **6 → 9** mid-week.
- An access card reached **33 days age**, past historical p85 (**27 days**).
- Eight weeks remains **too sparse** for high-confidence fixed delivery promises.

Turn observations into a **testable experiment hypothesis**, rather than knee-jerk commands like "hire QA" or "code faster."

### 19.1. Candidate Hypothesis

> **"If the team limits new PBI starts whenever verification queues swell, clarifies acceptance examples earlier, and swarms on nearly-Done PBIs, then test-wait age and total WIP should decline without hurting authorization or progress quality."**

Components present:

- **Problem:** swelling test queues and active WIP.
- **Intervention:** tighter pull discipline and earlier test collaboration.
- **Expected mechanism:** less queue buildup and faster bug discovery.
- **Signals:** queue age, WIP, throughput/cycle time.
- **Guardrails:** DoD adherence, quality defects, sustainable workload.

### 19.2. Illustrative Plan–Do–Study–Act Loop

| Phase | Decisions & Actions | Required Evidence |
| --- | --- | --- |
| **Plan** | Define queue checks, trial pull rule, and review date. | Baseline WIP 14→20, Waiting Test 6→9, aging cards. |
| **Do** | For two weeks, prioritize finishing, pair on Testing, align contracts/AC early; stop new pulls during overload per rule. | Pull logs, blockers, state durations, CI/test output. |
| **Study** | Compare identical definitions; inspect side effects. | Trends in WIP, age, queue waits, throughput, cycle time, post-release bugs. |
| **Act** | Keep, adjust, drop, or continue based on evidence. | Updated policy & rationale, never merely "we tried it." |

**PDSA/PDCA** is a general improvement cycle applicable across domains — **neither an official Scrum event nor a mandatory element of the Kanban Guide**.

### 19.3. Specific Yet Flexible Trial Rules

Teams might agree to:

1. Inspect **WIP, aging cards, and Waiting for Test queues** daily before pulling new work.
2. Whenever test queues grow and nearly-Done items stall, **swarm or pair** to push them through first.
3. Access and progress PBIs establish **business examples and integration checks early**, never end-of-Sprint.
4. Log **blocker reasons, resolution owners, and check-in dates** whenever environments or data slow verification.
5. Forbid moving PBIs to uncounted side columns to "look like lower WIP."
6. Route severe live incidents through **authorized emergency channels**, logging disruption to regular flow.
7. Protect **shared DoD**, auth/data tests, and rollback readiness — never trade quality for prettier flow.

When setting a **trial WIP cap**, align it to capacity and DoW. With WIP sitting at 20, declaring "WIP limit = 14" accomplishes nothing overnight; teams must **shift pulling and finishing behavior** and watch inventory converge toward the policy.

### 19.4. Signals Checking Whether the Trial Helps

| Category | Signals | Diagnostic Question |
| --- | --- | --- |
| **Adoption / behavior** | New pulls started under heavy queues, swarming events, early test prep. | Did team habits actually shift? |
| **Flow** | Total WIP, Waiting for Test queue, work item age, cycle time, throughput. | Did flow smooth out or merely shift bottlenecks? |
| **Quality** | Permission bugs, progress regressions, late integration breaks, DoD compliance. | Were shortcuts taken to pump Done counts? |
| **Team health** | Interruptions and overtime trends via team feedback. | Did gains rely on unsustainable crunch? |
| **User outcomes** | Share of authorized learners opening right lessons cleanly. | Did learners actually receive reliable value? |

No need to track every metric at once; pick **hypothesis-linked, trustworthy measures driving concrete calls**.

### 19.5. Interpreting Results — Including Surprises

Suppose after two weeks:

- `Waiting for Test` drops 9 → 5.
- Total WIP falls 20 → 16.
- Several aging cards finish Done.
- Two-week throughput holds near historical norms.
- Yet authorization defects caught *during* Testing rose because checks grew more thorough.

Increased *pre-release* catches do **not prove quality worsened**. Separate carefully:

- **Defects caught earlier pre-release** often reflect stronger detection rigor.
- **Severe defects escaping to real users** form the critical quality guardrail.
- Check severity, root types, volumes, sample sizes, and expanded test depth.

Sound conclusion: **promising flow gains**, requiring ongoing stability and quality confirmation before locking policies permanently.

## 20. Real-World Release Forecasting: Layering Dependencies and Value Slices

Section 15's "next 18 items" tracked **workflow volume**. Yet Product Owners really care about:

> **"When can learners complete the end-to-end journey: enroll → open lesson → save progress → resume study?"**

Answering demands **value slicing and dependency mapping**, beyond raw ticket counting.

### 20.1. Illustrative Release Breakdown

| Value Slice | Scope / Groups | Key Dependencies | Done Criteria |
| --- | --- | --- | --- |
| **L1 — Open first lesson** | Enrollment + Access + UI | Valid permissions & error contract. | Authorized learners open right lesson; unauthorized denied. |
| **L2 — Save progress** | Progress + UI | Source of truth & idempotency. | Save/reload retains progress accurately. |
| **L3 — Resume unfinished lesson** | Progress + UI + Access | Resume logic & return-visit checks. | Right lesson, right account, integration-verified. |
| **L4 — Dual-device sync** | Progress + Data + UI | Concurrency & conflict rules. | Valid progress never overwrites backward per policy. |

If **L1 + L2** delivers an early testable slice for a pilot group, value ships far sooner than awaiting all of L4. Conversely, if **L4 prevents critical corruption across prior slices**, never slice away mandatory correctness blindly.

### 20.2. Earliest Dates Hinged on Critical Paths and Integration Risks

Suppose a release spans 18 PBIs, yet:

- 4 PBIs depend on external environments from another group.
- 3 PBIs require strict sequential data migrations.
- 5 PBIs already carry high age without verification.
- One unresolved authorization gap lacks integration tests.

Naive throughput resampling **knows zero about those constraints**. Teams need at least:

1. Explicit **target PBI list** and active scope.
2. **Hard dependencies blocking Increment creation.**
3. **Truly independent DoD-capable slices** (no fake horizontal splits).
4. Reserved bandwidth for **incidents and operational work**.
5. Clear distinctions across **Done, Released, and Outcome**.
6. Explicit **rollout stop triggers** guarding permissions and data.

Where uncertainty runs deep, offer **conditional date ranges or feasible scope ranges** rather than false precision down to day and hour.

### 20.3. When to Ship Incrementally vs. Together

| Choice | When Fit | Benefit | Risks to Manage |
| --- | --- | --- | --- |
| **Single larger release** | External coordination or indivisible dependencies forbid safe splits. | One activation window. | Delayed learning, risky mega-integrations. |
| **Incremental thin slices** | Each slice stays safe and usable standalone. | Early validation, contained blast radius, agile reprioritization. | Version compatibility, schema evolution, flag cleanup. |
| **Canary / progressive rollout** | Cohort segmentation & observability ready. | Tight blast radius, early live signals. | Unrepresentative cohorts; flags don't auto-fix bad data. |
| **Hold release for quality** | Permission, data, or DoD gaps stay open. | Shields learners and trust. | Requires proactive stakeholder notice & remediation plan. |

**Flow metrics clarify timing and capacity; Product Owners and release authorities still govern value and risk.**

## 21. Communicating with Stakeholders: Conditional Forecasts and Honest Data

### 21.1. One-Page Flow & Forecast Brief Template

```text
FLOW & FORECAST BRIEF — [Product Stream Name]

1. Product / Learner Objective
   [Which journey matters, and who benefits?]

2. Measurement Definitions
   Workflow Start/Finish, Done/DoD, work unit, observation window.

3. Observed Period Signals
   WIP: [level & trend]
   Throughput: [weekly series, total, spread]
   Cycle time: [sample size, median/p85, units]
   Work item age: [aging or blocked highlights]
   Queues / CFD: [where inventory concentrates]

4. Bottleneck Hypotheses & Unverified Gaps
   [Inflow/outflow checks, blockers, data caveats]

5. Conditional Forecast
   [How many in N weeks or time for N items,
    assumptions, scope boundaries, uncertainty band]

6. Guardrails
   [DoD, permissions, data safety, escaped bugs, rollback readiness]

7. Active Decisions
   [Top priorities, trial interventions, blocker owners]

8. Review Checkpoint / Re-Forecast Triggers
   [Incidents, scope shifts, sharp WIP/throughput changes]
```

### 21.2. Sample Brief Using the Eight-Week Dataset

> "Across eight illustrative weeks, the team completed 35 PBIs/value slices, averaging 4.375 per week (ranging 3 to 6). Week-end WIP held at 14 through W1–W7 before climbing to 20 in W8 after 10 Starts against 4 Done. `Waiting for Test` grew from 6 to 9 and one authorization item reached age 33 days — triggering review of pull policies, test environments, and verification capacity rather than blaming individuals. Across 20 recent Done items, median cycle time is 18.5 days and nearest-rank p85 is 27 calendar days. Assuming comparable flow conditions, roughly 18 workflow items span an estimated four to five weeks, though rising WIP and test queues require validating blockers first and do not yet guarantee a named release date. We are prioritizing aging items, relieving test queues, preserving DoD and permission safety, and refreshing forecasts as fresh evidence arrives."

One crisp paragraph states **definitions, data, limitations, actions, and review triggers** instead of flashing an unbacked green date.

### 21.3. Answering "Are We Definitely On Time?"

Never answer:

> "100% yes — the simulation says 99.4%."

Section 15's toy model **only simulated stationary assumptions**. Reply transparently:

> "Recent throughput shows scenarios finishing roughly 18 workflow items around four to five weeks, yet we cannot guarantee a fixed date while test queues expand and release dependencies remain unverified. We can protect top-priority value slices, name the conditions that must hold, and refresh our forecast once active bottlenecks ease. Access and data-safety guardrails will never be traded to chase a date."

**Strong forecasts enable smarter early adjustments**, never false confidence beyond actual knowledge.

### 21.4. When Must Forecasts Be Refreshed Proactively?

- The Product Owner adds or drops scope-critical PBIs.
- A severe incident pulls sustained capacity off feature work.
- Test queues or work item ages **break historical operating bounds**.
- DoW, DoD, or item-slicing policies shift.
- Key items stall on external cross-team blockers.
- Telemetry or board data proves corrupted.
- Actual progress diverges noticeably from modeled bands.
- New discoveries allow thinner slicing or better coordination.

No need to regenerate charts hourly if **nothing alters decisions**. Yet once core assumptions break, stop repeating outdated slide dates.

## 22. Common Pitfalls Reading Flow Metrics and Forecasts

### 22.1. "Testing Holds Lots of Cards, So QA Is Slowing Everyone Down"

Insufficient proof. Causes routinely include giant PR batches, broken test environments, vague acceptance criteria, or undisciplined pulls.

**Fix:** inspect inflows/outflows, time in state, blockers, quality loops, and end-to-end flow.

### 22.2. "Waiting Time Shouldn't Count in WIP Because Nobody Is Coding"

False under defined DoW. Started items idling in Review or Test wait still tie up capacity, hide risks, and stretch completion times.

**Fix:** count WIP strictly from Start to Finish boundaries, never "who feels busy."

### 22.3. "Merged Code Equals Done"

Not necessarily. Missing DoD verification or integration tests mean work is not Done.

**Fix:** anchor Finish to authentic quality readiness.

### 22.4. "Cycle Time of Done Cards Tells Us Everything"

Blind to stuck work. Looking solely at finished work misses **50-day open items**.

**Fix:** always inspect Work Item Age and open inventory alongside Done cycle times.

### 22.5. "p85 = 27 Days Means Every Card Finishes Within 27 Days"

False. p85 summarizes historical distribution quantiles, never upper bounds, guarantees, or SLAs.

**Fix:** specify percentage, sample size, timeframe, calculation method, and assumptions.

### 22.6. "Age Is 26 and p85 Is 27, So 1 Day Remains"

Mathematically false because **conditional remaining time** does not equal `p85 - age`.

**Fix:** check current state, blockers, and survivor-appropriate context.

### 22.7. "Mean Throughput 4.375 Means 4 or 5 Finish Every Week"

False. Observed weeks spanned 3 to 6, and future variance can exceed those bounds.

**Fix:** plan around distributions, anomalies, calendars, and sample constraints.

### 22.8. "A Thick CFD Band Proves Understaffing in That Column"

Unproven. Widening bands stem equally from priority surges, batching, pull rules, or blocker miscounting.

**Fix:** trace actual state transitions, queue waits, and root causes first.

### 22.9. "Rising WIP Means Developers Aren't Trying Hard Enough"

Baseless. Intake policies, cross-team priorities, external dependencies, and shifting work types routinely inflate WIP.

**Fix:** examine system policies, authority, and visibility.

### 22.10. "Little's Law Turns One Snapshot Into a Ship Date"

False. It relates **long-run steady-state averages under consistent bounds**, not single-snapshot deadlines.

**Fix:** check stationarity, true time-averages, and scope limits.

### 22.11. "Five Rolling Windows Equal Five Independent Trials"

False. Overlapping weeks correlate across adjacent windows.

**Fix:** avoid quoting overlap counts as firm predictive probabilities.

### 22.12. "Monte Carlo Said 99.4%, So Sign the Contract"

Dangerous whenever sample assumptions fail. Simple resampling ignores **zero-output weeks, prolonged outages, and tougher unseen work**.

**Fix:** expose model assumptions, uncertainty, and invalidation triggers.

### 22.13. "Forecasting Next 18 Workflow Items Equals Finishing 18 Named Release PBIs"

Not necessarily: unrelated or urgent items often finish first, and release PBIs carry distinct dependencies and classes.

**Fix:** model target scope, dedicated bandwidth, and critical dependencies.

### 22.14. "Adding Three Individual p85s Gives Combined Release p85"

Mathematically flawed across joint distributions, parallelism, and dependencies.

**Fix:** use flow/throughput models tuned to release structure and dependencies.

### 22.15. "Split Tickets Tiny to Raise Throughput"

Inflates counts without shipping user value.

**Fix:** slice strictly for **independent deployability/verifiability** preserving consistent unit semantics.

### 22.16. "Keep Pulling Into Development So Nobody Sits Idle"

Inflated WIP breeds context switching, testing bottlenecks, and aged inventory.

**Fix:** prioritize finishing, enforce pull limits, protect flow and quality.

### 22.17. "Shrink Queues by Pushing Cards Back to Backlog"

Beautifies charts while masking real active inventory if work already Started.

**Fix:** separate **genuine product cancellations** from WIP-hiding board tricks.

### 22.18. "Low Cycle Time Outranks Authorization Bugs"

Reckless in high-risk permission/data workflows. Cutting tests to go fast triggers real user harm.

**Fix:** monitor **guardrails, DoD, and outcomes** right alongside flow.

### 22.19. "Set Shorter SLE Targets Even When Reality Misses Them"

Wishful goals aren't empirical SLEs and incentivize distorted timestamps.

**Fix:** separate **aspirational improvement targets** from **historical expectations**.

### 22.20. "Forecast Once at Kickoff and Never Revisit"

Forecasts decay rapidly as scope, workflow, staffing, or risks shift.

**Fix:** refresh whenever **key assumptions** break.

### 22.21. "Throughput Dipped While Paying Tech Debt, So Improvement Failed"

Not automatically. Investing in pipeline reliability, clearing aged work, or strengthening DoD often enables safer delivery afterward.

**Fix:** judge over **adequate windows** alongside quality and real outcomes.

### 22.22. "Flow Data Replaces Product Owner Value Calls"

False. Flow metrics quantify movement — they know nothing about learner needs, Product Goals, or business impact.

**Fix:** let data inform trade-offs while preserving Product Owner value accountability.

## 23. Guided Practice Exercises

### Exercise A — Audit Workflow Boundaries

A team board uses `Backlog`, `Ready`, `Development`, `Review`, `Waiting for Test`, `Testing`, `Done`. PBIs start when pulled into `Development`; `Done` requires integration and DoD.

Tasks:

1. Identify which columns belong in WIP.
2. Does a PBI in `Waiting for Test` count in WIP? Why?
3. When a blocked PBI moves to a separate `Blocked` column, should it still count in its prior column?
4. Should a newly merged PBI missing DoD tests count toward throughput?
5. If Finish shifts from "code merged" to "DoD verified," can pre/post cycle times be compared raw?
6. Is a Done item not yet released to learners a user outcome?

**Hint:** Count WIP strictly Started through prior to Finished; count blocked once inside WIP; anchor Done to DoD; keep release and outcomes distinct.

### Exercise B — Compute Eight-Week WIP

From Section 4: Week 1 starts at WIP = 13, weekly Starts `[5,5,3,5,4,6,4,10]`, Finished `[4,5,3,5,4,6,4,4]`.

Calculate:

1. End-of-week WIP for W1, W2, W7, W8.
2. Cumulative Started and Finished.
3. Why did W8 WIP jump sharply?
4. If **2 PBIs were legitimately canceled** and exited mid-W8, how does conservation adjust? Do cancellations count in throughput?
5. From this table alone, can we claim "testers lack capacity"?

**Guided answer:** End WIP: W1 = 14, W2 = 14, W7 = 14, W8 = 20; Started = 42, Finished = 35. If **hypothetically adding** 2 W8 cancellations (absent from original data), end W8 WIP becomes **18** (`14 + 10 - 4 - 2`); canceled items **never count as Finished**.

### Exercise C — Analyze Daily State Snapshots

Use Section 5's table.

1. Reconcile row totals against daily end-of-day WIP.
2. Which column grew most from Monday to Friday?
3. Does `Testing = 2` each snapshot reveal how many items testers handled all week?
4. List **three distinct hypotheses** explaining why `Waiting for Test` swelled.
5. Which additional transition/blocker fields would help diagnose?
6. Propose one testable action and one quality guardrail.

**Guided answer:** `Waiting for Test` rose 6→9; snapshots omit intraday completions/flows. Inspect ages, arrivals, pulls, blocker logs, and test results.

### Exercise D — Throughput and Spread

Given `[4,5,3,5,4,6,4,4]`:

1. Compute total, mean, median, min, max.
2. What factual conclusion holds for the **eight observed weeks**?
3. Why can't we guarantee "≥3 items every week"?
4. If Week 9 splits every PBI into two tickets with identical delivered value, what happens to raw throughput?
5. Why avoid comparing raw throughput between a bug-patch team and a heavy data-migration team without normalizing work type?

**Guided answer:** Total **35**, mean **4.375**, median **4**, min **3**, max **6**; strictly historical description, never a future guarantee.

### Exercise E — Cycle Time and Percentiles

Using Section 7's 20 values:

```text
[8, 10, 12, 13, 14, 15, 16, 17, 18, 18,
 19, 20, 21, 22, 24, 25, 27, 30, 35, 45]
```

Tasks:

1. Compute sum and mean.
2. Compute median.
3. Compute nearest-rank p85 and p95.
4. Interpret "17/20 Done items took ≤27 days."
5. Why isn't p85 an SLA or hard promise?
6. Why inspect open cards even with 20 Done records in hand?

**Guided answer:** Sum **409**, mean **20.45 days**, median **18.5 days**, p85 **27 days** (rank 17), p95 **35 days** (rank 19). Percentiles depend strictly on formula and sample bounds.

### Exercise F — Work Item Age vs. Remaining Time

LMS-081 sits in `Waiting for Test` at age **33 days**, **8 days** in current state. Historical p85 cycle time is **27 days**.

Answer:

1. Did LMS-081 exceed the reference SLE benchmark?
2. Can we claim it is "six days late under SLA" absent any contract?
3. Does `27 − 33 = −6` calculate remaining duration?
4. Separate delays preceding `Waiting for Test` from current queue delays.
5. Suggest one intervention and one honest forecast update.

**Guided note:** It crossed the historical quantile, yet that is **no automatic SLA breach**; inspect blockers, transition history, and resolution paths.

### Exercise G — Verify Queues via Flow Conservation

From Section 11:

- Monday close holds 6 items in `Waiting for Test`.
- Tue–Fri log 9 arrivals and 6 pulls into Testing.

Tasks:

1. Compute Friday close count.
2. If one extra item bounced backward from Testing into the queue, how does math adjust?
3. Why don't pulls into Testing equal Done throughput?
4. Give two causes besides "slow testers" causing queue pileups.
5. What confirms added test automation didn't merely shift congestion to Review?

**Guided answer:** `6 + 9 - 6 = 9`. If an uncounted bounce returned **beyond the 9 logged arrivals**, Friday ends at **10**. If the 9 logged arrivals **already included re-entries**, do not add twice.

### Exercise H — Read Simplified CFDs

By W7, cumulative `Entered WIP` = 45 and `Finished` = 31. By W8, values stand at 55 and 35.

Tasks:

1. Compute WIP at both points.
2. Compute vertical gap expansion.
3. Why does W8's widening signal cycle-time risk?
4. What proves whether Testing queues specifically caused expansion?
5. How should canceled items exit a CFD without inflating Done?

**Guided answer:** W7 = **14**, W8 = **20**, widening **+6**; corroborate with arrival/pull rates, ages, blockers, and clean exit bands.

### Exercise I — Applying Little's Law Properly

Suppose a **stable** workflow holds **average WIP = 12** and **average throughput = 4 items/week** under uniform boundaries.

1. Estimate average flow time.
2. If average WIP climbs to 20 while throughput remains 4/week **once settled at a new steady state**, how does average flow time shift?
3. Why avoid taking W8 snapshot WIP = 20 and W8 throughput = 4 to promise every card finishes in five weeks?
4. Which assumptions must be checked?
5. Should improvement push everyone busier or shrink queues and tighten pull rules?

**Guided answer:** Steady-state `12/4 = 3 weeks`; at steady WIP 20 and rate 4, `20/4 = 5 weeks`. Never turn steady-state averages into individual commitments.

### Exercise J — Fixed Date: Four-Week Capacity

From the eight-week dataset:

1. Sum every rolling four-week window.
2. Identify historical min/max across those five windows.
3. Why not treat the share of windows ≥18 as a high-confidence probability?
4. If a stakeholder requests 25 PBIs in four weeks, what questions must be raised on **work type, dependencies, quality, and slicing**?
5. Draft a 4–6 sentence conditional forecast rather than a hard date promise.

**Guided answer:** Rolling windows total **17, 17, 18, 19, 18**; historical span 17–19; overlapping windows and sparse weeks forbid tight certainty claims.

### Exercise K — Fixed Scope: Time for Next 18 Items

1. Compute `18 / 4.375` and explain what it signifies.
2. Along `[3,4,4,4,4]`, which week clears target 18?
3. Why reject `[6,6,6]`'s three-week trajectory as a delivery promise?
4. Summarize Monte Carlo throughput simulation steps.
5. Why is a toy model's `99.4% within five weeks` **no real-world guarantee**?
6. If those 18 items belong to a **named release** competing alongside 8 non-release items, what must the model incorporate?

**Guided answer:** `18 / 4.375 ≈ 4.11 weeks` is a rough reference ratio; `[3,4,4,4,4]` hits 19 in **Week 5**; `[6,6,6]` assumes sustained peak output. Model **named release priority and shared capacity contention**.

### Exercise L — Updating Forecasts Under Scope Churn

Product Owner updates:

- Original target: 18 PBIs.
- 3 vital new PBIs added.
- 2 obsolete PBIs dropped.

Tasks:

1. Compute updated total scope.
2. If zero new PBIs finished yet, does dropping 2 PBIs raise throughput?
3. Sketch both **Done** and **Total Scope** lines on a Burnup.
4. Why fail old throughput samples if the 3 new PBIs are heavy data migrations?
5. If a serious permission incident hits mid-stream, what must take precedence over release dates?

**Guided answer:** Updated scope **19**; dropping items never equals Done completions; forecasts must adjust to heavy work classes and security priorities.

### Exercise M — Proposing a Bottleneck Relief Experiment

Starting from W8, outline a PDSA plan covering:

- **Problem & baseline:** WIP, Waiting Test, throughput, ages.
- **Hypothesis:** what trims wait times or bounds excess starts?
- **Small intervention:** pull rules, early test alignment, tooling/contract fixes.
- **Coordinators:** who tracks metrics, who holds unblock authority?
- **Review point:** reasonable trial duration.
- **Flow outcomes:** which WIP/age/cycle time signals to monitor?
- **Guardrails:** DoD, authorization, data safety, sustainable hours.
- **Decision rule:** keep/adjust/stop/investigate criteria grounded in data.

**Hint:** Avoid demanding "QA must test 50% faster" absent evidence pinning delay on testing speed.

### Exercise N — Writing an Honest Forecast Update

Draft 7–10 sentences to the Product Owner and stakeholders covering:

1. Learner value objective.
2. Start/Finish bounds and DoD.
3. Eight-week throughput and spread.
4. WIP 14→20 alongside Waiting Test 6→9.
5. Done sample p85 (20 items) and 33-day aging item.
6. Conditional forecast for "next 18 items" distinct from a named release.
7. Major uncertainty driver.
8. Two quality guardrails.
9. One improvement step and review milestone.

**Success criterion:** Readers clearly grasp **both known facts and uncertainties**, never misled into false certainty.

### Exercise O — Harmonizing Scrum, Kanban, and Engineering Practices

A two-week Scrum team uses a Kanban board, automated API tests, and user stories, yet still fights rising WIP and late authorization bugs.

Answer:

1. Which Scrum artifacts/events inspect **goals, Increments, and value**?
2. How does Kanban expose **flow and bottlenecks**?
3. Which XP/CI/testing practices support safe course correction?
4. Why avoid swapping the entire framework just because charts look messy?
5. Name one hypothesis-testing shift executable **within the current Sprint**.
6. How do we confirm that change serves the **Product Goal** rather than gaming KPIs?

### Self-Assessment Table

| Question | Sign of Solid Understanding |
| --- | --- |
| Why define Start/Finish upfront? | WIP, age, cycle time, and throughput all hinge on identical bounds. |
| Do items in `Waiting for Test` count in WIP? | Yes if Started and not yet Finished under chosen DoW. |
| Distinguish throughput from WIP? | Throughput = completions/period; WIP = active inventory at a point in time. |
| Do we know Cycle Time for open cards? | No; track live Work Item Age without faking `finished_at`. |
| Does a p85 SLE guarantee deadlines? | Never; it expresses empirical expectation, distinct from contractual SLAs. |
| Does a thick CFD band prove root cause? | No; it flags queues needing flow/age/blocker investigation. |
| When does Little's Law fit cleanly? | Consistent bounds, proper time-averages, reasonably stable system. |
| What does Monte Carlo achieve? | Models variability inside stated assumptions — never bulletproofs bad inputs. |
| Does "next 18 items" match "Release R's 18 items"? | No; account for IDs, ordering, dependencies, and competing intake. |
| Should forecasts evolve? | Yes whenever scope, WIP, risks, or DoW shift. |
| What defines genuine improvement? | Real habit shifts, healthier flow/outcomes, preserved quality. |
| Do flow metrics judge people or systems? | Primarily diagnose and improve the delivery system. |

## 24. Core Takeaways

1. **Flow reading starts with definitions**, never charts: clarify work unit, Start, Finish, DoW, wait states, DoD, and item classes.
2. **WIP, throughput, cycle time, and work item age** reinforce one another — no single metric tells the whole story.
3. **Never hide unfinished work**: Work Item Age and time-in-state expose risks masked by Done-only cycle time samples.
4. **CFDs and queues trigger hypotheses**, never instant proof of blame. Inspect arrivals, pulls, blocker logs, rework, and operating rules.
5. In our dataset, W1–W7 WIP held at **14** before W8 jumped to **20** via **10 Started vs. 4 Finished**, with `Waiting for Test` swelling **6 → 9**.
6. Eight-week throughput `[4,5,3,5,4,6,4,4]` averages **4.375/week** — historical variance, never a weekly floor guarantee.
7. The 20-item Done sample shows **mean cycle time 20.45 days**, median **18.5 days**, nearest-rank p85 **27 days** — meaningful solely inside shared definitions.
8. **SLE expresses conditional expectation**, never an SLA, hard promise, or naive `p85 − age` countdown.
9. **Little's Law** links long-term averages under stability conditions; never divide unstable snapshots into promised delivery dates.
10. **Fixed-date** forecasts ask feasible volume in a window; **fixed-scope** forecasts ask duration for a target count — both need clear scope and models.
11. Monte Carlo expresses **uncertainty inside model assumptions**, blind to excluded tail shocks; sleek model percentages never prove real-world certainty.
12. **Next 18 workflow completions ≠ 18 named release PBIs**: account for dependencies, ordering, work types, and competing work.
13. **Refresh forecasts** whenever scope, policies, quality gates, incidents, capacity, queues, or data hygiene shift.
14. **Flow gains must never erode DoD, authorization, data safety, or sustainable pace.** Shrinking queues matters only alongside trustworthy Increments and learner outcomes.
15. Best use of data: **ask sharper questions, clear constraints, test small shifts, and learn** — never point blame or incentivize hidden WIP.

Close every flow review with:

> **"Which items sit oldest or longest waiting, what evidence exposes the delay mechanism, which small policy shift can we safely trial, and which forecasts hold once assumptions are stated openly?"**

## References

- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — Definition of Workflow, WIP, work item age, cycle time, throughput, SLE, and flow management strategies.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Sprint Goal, Product Goal, Product Backlog, Sprint Backlog, Increment, Definition of Done, and empiricism.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — working software, welcoming change, collaboration, and sustainable pace.
- [Kanban University](https://kanban.university/) — Kanban Method principles and data-driven evolutionary change.
- Daniel S. Vacanti, *Actionable Agile Metrics for Predictability: An Introduction* (2015), ActionableAgile — flow metrics, CFDs, aging work, and forecasting foundations.
- Daniel S. Vacanti, *When Will It Be Done? Lean-Agile Forecasting to Answer Your Customers' Most Important Question* (2017), ActionableAgile — throughput/cycle-time forecasting thinking.
- John D. C. Little, "A Proof for the Queuing Formula: L = λW", *Operations Research*, 1961 — Little's Law and stationary queuing assumptions.
- [Scrum.org — Evidence-Based Management Guide](https://www.scrum.org/resources/evidence-based-management-guide) — connecting delivery evidence with user value outcomes and experiments.
- [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration and rapid verification feedback.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/) — expressing verifiable behavioral examples for value slices.

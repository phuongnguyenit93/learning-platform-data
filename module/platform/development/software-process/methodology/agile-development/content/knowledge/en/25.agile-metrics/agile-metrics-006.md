# Tracking Work Item Age, Blocked Time, and Rework

## Learning Objectives

After this lesson, you can:

1. Explain how **work item age**, **blocked time**, and **rework** reflect distinct aspects of an Agile workflow.
2. Precisely define **work unit, start point, finish point, measurement clock, and blocked/rework policies** before collecting data.
3. Compute and interpret open work item age, blocked duration, blocked-time ratio, and rework signals without **double-counting overlapping intervals or distorting denominators**.
4. Identify abnormally aging work, bottlenecks, recurring dependencies, and rework causes using **concrete evidence**, not dashboard guesses alone.
5. Design workflow review sessions, visual boards, and **improvement experiments with guardrails** to move items to Done faster and more safely.
6. Combine these metrics with Scrum, Kanban, XP, product quality, and user feedback while avoiding turning metrics into **productivity scores or individual blame tools**.

## 1. Three Signals That Should Be Read Together

In Agile, a team can stay busy all week while users still receive no new capability. Started items **sit waiting for review**, integration bugs force code to be **fixed and re-tested**, or a request stalls waiting on an unanswered decision. These slow down value delivery even when everyone's coding hours are high.

Three complementary signals:

| Signal | Core question | When useful | Misconception to avoid |
| --- | --- | --- | --- |
| **Work item age** | How long has an **unfinished** item been in the workflow? | Daily, while an item can still be rescued from delay | High age means the assignee is slow |
| **Blocked time** | During that time, how long could the item **not progress** due to defined impediments? | When clearing blockers, coordinating dependencies, and tuning policies | Every wait is automatically marked blocked |
| **Rework** | How much effort or processing loops had to be repeated due to defects, misunderstandings, or unexpected changes? | When locating waste in quality, review, and integration | Every post-feedback change is bad rework |

For example, a "Continue Learning" user story started nine days ago, spent four days blocked waiting on an unfinalized API, and during testing needed its permission check rewritten. **Age** shows the item has lingered; **blocked time** shows part of that span could not move forward; **rework** shows part of prior work had to be redone. Together, they prompt **system-level root questions**, rather than judging solely by Done ticket count.

These metrics **do not replace** WIP, throughput, cycle time, quality, product goals, and user outcomes. They explain **why** certain items drag on or arrive unpredictably.

### Opening Scenario

An online learning platform team has six items in a Sprint. Three are being coded, two await review, and one awaits the test environment. One developer is about to pull a new user story because their code is written.

Looking at flow, the question should be:

> "Which item is oldest? Where is it waiting? Can we help finish review/testing or clear dependencies before starting more? What did the latest revision catch too late?"

These questions steer the team toward **finishing valuable work**, rather than maximizing local busyness.

## 2. Set Measurement Boundaries Before Computing Metrics

Any formula can be mathematically right yet **wrong in business meaning** if teams disagree on start points, end points, or counted items.

### 2.1. What Is a Work Unit?

An item might be:

- **User story/Product Backlog Item:** a valuable behavioral slice with Done criteria.
- **Bug:** an independently verifiable and resolvable defect.
- **Spike/discovery task:** uncertainty-reducing work outputting knowledge, not treated as a usable Increment on its own.
- **Support request/incident:** work with its own priority, response, and completion policies.

Never lump all work types into one statistic and compare teams on "closing more tickets." One story may outweigh ten tiny bugs; splitting one ticket into three pieces can inflate throughput without adding value.

### 2.2. Choosing Start Point and Finish Point

Example workflow:

~~~text
Backlog -> Ready -> In Progress -> Review -> Test/Integration -> Done
                        ^                                      ^
                        |                                      |
               START for cycle time/age             FINISH when Done policy met
~~~

| Concept | Illustrative rule | Risk when unclear |
| --- | --- | --- |
| **Start point** | Item pulled from "Ready" to "In Progress" | Age gets artificially reset when shifting columns or owners |
| **Finish point** | Item meets completion criteria and needed integration | "Code done" counted as Done while tests remain |
| **Clock** | Calendar days with defined time-of-day and timezone | Bad comparisons when one side uses working days and another calendar days |
| **Blocked policy** | Criteria for inability to proceed, blocker start/end times | Blocked counts vary inconsistently across loggers |
| **Rework policy** | Which rework types are counted, units, and reasons | Metric reflects ticketing habits more than real quality |
| **Status history** | Store timestamps of transitions and reopenings | Cannot distinguish new work, waiting, or reprocessing |

### 2.3. Distinguishing Work Item Age from Lead Time

**Work item age** typically runs from when an item **started** in the workflow to now while the item is **not Done**. If a user waited two weeks before the team pulled the item into work, that earlier wait **is not in this age** when the start point is "In Progress."

To answer "From what date of customer request until what date of delivery?", the team may need **lead time** starting at request receipt, distinct from cycle time/age. Always disclose the measurement milestone; never offer a cycle time forecast as a promise for total customer wait time.

## 3. Work Item Age: Spotting Risk While Work Is Still Open

**Work item age** is elapsed time since an item crossed the start point up to the **measurement timestamp**, provided the item is **unfinished**.

\[
\text{Work item age}(t) = t - t_{\text{start}}, \quad \text{for items not yet Done}
\]

For instance, if a story started at **09:00 on 14/11/2026** and inspection is at **09:00 on 23/11/2026**, the story's age is **9 calendar days**. That span may include active work, waiting, blocked periods, review, and rework.

**Item age is not developer work-days.** An item may sit blocked over a full two-day weekend; if using calendar days, those two days remain in age. Working days may be used for specific goals, provided definitions and calendars stay consistent.

### 3.1. Work Item Age Differs from Cycle Time

| Attribute | Work item age | Cycle time |
| --- | --- | --- |
| Subject | Items **still open** after start point | **Completed** items |
| Measurement endpoint | Current inspection time | Done timestamp |
| Does the value keep growing? | Yes, while item stays unfinished | No, fixed once Done |
| Core strength | Spot risk and intervene **before it is too late** | Understand actual delivery distribution, forecast conditionally |
| Should it reset if returned from review to coding? | **No** | No; stops only at genuine Done |

A story started seven days ago and returned from Review to In Progress still has an **age of seven days**, not "just one day" since moving back. Resetting age on column moves hides actual waiting endured by customers.

### 3.2. Age Is an Action Signal, Not a Penalty

A 12-day-old item might stem from:

- Unanswered external dependency.
- Unclarified edge cases in requirements.
- Large PR, slow review, or flaky tests.
- Urgent incident forcing reprioritization.
- Oversized item hard to push through Done.

You cannot conclude "the assignee is low-performing" from age alone. **The right question** is how the team can help the item advance or reduce risk.

## 4. Using Cycle Time Distribution and SLE to Read Age

Judging whether a 10-day age is high requires a **reference benchmark**. A helpful approach is inspecting the cycle time distribution of **comparable completed items**.

### Illustrative Distribution Example

Suppose 12 standard Done stories have cycle times, in calendar days under identical boundaries:

~~~text
2, 3, 4, 4, 5, 6, 6, 7, 8, 9, 12, 15
~~~

- **Median:** The two middle values are 6 and 6, so median is **6 days**.
- **Min–max:** **2–15 days**.
- **P85 by nearest-rank:** Position \(\lceil 0{,}85 \times 12\rceil = 11\), 11th element is **12 days**.

Historical statement:

> "Under the nearest-rank P85 rule, in our sample of 12 completed stories, at least 85% finished in 12 calendar days or less."

**Do not** infer that a story currently aged 10 days has an 85% probability of finishing within two more days. That is a conditional question about **remaining time of an unfinished item**, which cannot be answered directly by the overall percentile of finished items.

### 4.1. Service Level Expectation

A **Service Level Expectation (SLE)** is an expectation of workflow traversal time, often grounded in comparable historical distributions and expressed as **duration + expectation level**.

Reference example:

> "For standard stories through this workflow, we expect roughly 85% of items to finish in at most 12 calendar days."

Disclose source, data window, sample size, start/finish points, percentile rule, and change conditions. This **is not an SLA** and certainly not a firm guarantee for any single item.

### 4.2. An Age-Based Support Priority Table

| Open item | Age | Relative to 12-day reference SLE | What the team should ask |
| --- | ---: | --- | --- |
| A | 9 days | Approaching threshold | Is there a blocker or review we can tackle right away? |
| B | 3 days | Still fresh | Is progress normal for this work type? |
| C | 12 days | Reached threshold | Why is it still unfinished, and who can help? |
| D | 5 days | Far from threshold | Are there high risks despite low age? |

**SLE is a conversation trigger**, not a rule saying "by day 12 close the ticket regardless of quality."

## 5. Aging WIP: Seeing Which Step Items Are Aging In

An **Aging WIP chart** plots unfinished items by **workflow state** and age since the start point. Its aim is spotting:

- Which item has stayed open **longest**.
- Whether high-age items cluster in **Review, Test, Waiting on partner**, or elsewhere.
- Which class of service an item belongs to and whether special risk applies.
- Whether the team keeps opening new work while old items remain stuck.

### Illustrative Aging WIP Table

~~~text
Snapshot: 23/11/2026 09:00 (UTC+07)

Item   Age (days)   State               Signal
--------------------------------------------------------------
C           12      Waiting on partner  Blocked, needs escalation
A            9      Testing             Two overlapping blockers
D            5      Review              Needs reviewer support
B            3      In Progress         Normal monitoring
~~~

Visual charts may shade SLE percentile bands, yet **red coloring must not imply assignee failure**. Age only signals **urgency to inspect**, and a one-day-old security bug may outrank a ten-day-old routine story.

### 5.1. Work Item Age Does Not Pause When Blocked

As long as an item is not Done, the age clock **keeps running**. Blocked time is **a time component to analyze**, not a reason to automatically strip it from age or keep a separate "effective age" replacing the raw figure.

### 5.2. Do Not Guess Status from One Data Dot

An item sitting long in Review might:

- Not be truly review-ready yet moved early.
- Be waiting on a single specialist.
- Have multiple comment rounds.
- Lack tests or an integration environment.
- Have been deprioritized after another incident.

Inspect **transition history, blockers, PRs, tests, and participants**, rather than guessing solely from a dot's chart position.

## 6. What Is a Blocked State?

An item is **blocked** when a **concrete impediment prevents it from progressing through the workflow as intended** and meets the team's blocked-marking policy.

Examples:

- Waiting on an API or business decision without which current work cannot finish.
- Missing required access permissions or a broken test environment.
- Mandatory partner/data dependency with no safe way to proceed.
- Unintegrated technical dependency blocking verification.

### Blocked vs. Waiting?

**Not every waiting period is called blocked**. A PR waiting its turn for review may be a **normal workflow queue**; if team policy marks blocked only once a specific condition is crossed, it is logged as a blocker then.

Teams can distinguish:

| Situation | Reasonable logging approach |
| --- | --- |
| PR sits normally in "Awaiting Review" | Queue state time, not automatically blocked |
| PR needs an authority to clarify risk before proceeding | Blocked by decision/knowledge if policy satisfied |
| Waiting for a normal CI run | Pipeline duration, not necessarily a blocker |
| CI broken for hours due to environment outage, blocking verification | Blocked by environment |
| Team temporarily diverted to an urgent incident | Log clearly as **interruption** or blocked per consistent rule, without hiding real time |

What matters is not forcing identical labels across every team, but **separating wait types and causes** so data points toward the right fix.

### Marking Policy Must Be Transparent

The team should define:

1. **Start condition:** when is an item genuinely unable to progress?
2. **Timestamp:** logged when the impediment is spotted or when impact began? Retroactive timestamps need evidence.
3. **Logger and support:** who can flag it, and who coordinates unblocking?
4. **Cause:** API, product decision, test environment, review, data, access, incident?
5. **End condition:** when is the item able to resume?
6. **Concurrent blockers:** log distinct causes without double-counting overlapping time.

If every item is flagged blocked whenever an engineer steps into a meeting, metrics fill with noise. If blockers are logged only after three days of waiting, vital duration gets lost. Policy should serve **the decisions the team wants to support**.

## 7. Computing Blocked Time Using Time Intervals

**Blocked time** is the total elapsed time across intervals when an item is flagged **unable to progress** per policy, within the chosen measurement boundary.

\[
\text{Blocked time} = \text{Length of the union of valid blocked intervals}
\]

The word **union** is critical when one item has **multiple overlapping blocker causes**.

### 7.1. Example: One Item with Multiple Blockers

Item A started at **09:00 on 14/11/2026**; measurement snapshot is **09:00 on 23/11/2026**, age = **9 days**.

| Blocker | Start | End | Standalone length |
| --- | --- | --- | ---: |
| API rules unfinalized | 16/11 09:00 | 19/11 09:00 | 3 days |
| Missing integration environment | 17/11 09:00 | 20/11 09:00 | 3 days |

The two intervals **overlap from 17/11 to 19/11**. Never add 3 + 3 = 6 days to say the item was blocked for six wall-clock days.

~~~text
Day:          14  15  16  17  18  19  20  21  22  23
Age:          |------------------------------------>| 9 days
API:                  |-----------|                    3 days
Environment:              |-----------|                3 days
Union blocked:        16  |---------------| 20         4 days
~~~

**Wall-clock blocked time** runs from **16/11 09:00 to 20/11 09:00 = 4 days**, i.e., **96 hours**. You may record **6 blocker-days by cause** to see total load across causes (3 + 3), provided it carries a distinct name: it is **not 6 days that the item could not move**.

### 7.2. Non-Overlapping Multiple Blockers

Item C runs from **11/11 09:00 to 23/11 09:00**, age = **12 days**:

- Waiting on API confirmation 12/11 to 15/11: **3 days**.
- Waiting on environment 18/11 to 22/11: **4 days**.

Because intervals do not overlap, blocked time = **3 + 4 = 7 days**.

### 7.3. Unresolved Blockers

If a blocker began 21/11 and remains unresolved at the 23/11 snapshot, count duration **only up to the snapshot**; never assume a future resolution date.

A blocker record can keep **`end_time` empty**, then compute:

\[
\text{effective end} = \min(\text{end if present, snapshot time})
\]

Include only the intersection with **[start point, finish point or snapshot]**, avoiding counting time before work started or after Done.

### 7.4. Consistency Rules

- Use consistent **timezone and timestamp format** in storage; store UTC and display in team timezone if helpful.
- Measure in **wall-clock time** or **working time** per policy, never mixing both.
- Never sum **overlapping** intervals as separate calendar days.
- Never reset blocker history when an item changes assignee or returns to coding.
- Distinguish **duration by cause** from **actual duration the item was blocked**.

## 8. Blocked Metrics Worth Tracking

A lone "total blocked time" number is insufficient for improvement. Combine:

| Metric | Interpretation or formula | Useful decision |
| --- | --- | --- |
| **Blocked duration/item** | Union length of an item's blocked intervals | Which item is severely blocked? |
| **Current blocked age** | For open blockers, time from blocker start to snapshot | Which dependency needs immediate escalation? |
| **Blocker count/item** | Number of blocker events per policy | Is one item repeatedly interrupted? |
| **% items ever blocked** | Items with ≥ 1 blocker / total items in same observation set | Is blocking widespread? |
| **Blocked-time ratio/item** | Blocked duration / age or cycle time of same item | What share of the item's life was spent blocked? |
| **Duration by cause** | Breakdown across API, review, test, decision... | Which blocker source warrants investigation? |
| **Open blocker queue** | Unresolved blockers/items at snapshot | Need coordination or decision authority? |

### 8.1. Blocked-Time Ratio

For item A with age **9 days**, blocked time **4 days**:

\[
\text{Blocked ratio}_A = \frac{4}{9}\times100\% \approx 44.4\%
\]

For item C with age **12 days**, blocked time **7 days**:

\[
\text{Blocked ratio}_C = \frac{7}{12}\times100\% \approx 58.3\%
\]

Time **not marked blocked** does not automatically mean active coding time; it still includes normal queues, review, testing, coordination, and unlogged blockers.

### 8.2. Different Denominators for Different Questions

| Question | Reasonable denominator |
| --- | --- |
| Among open items, how many are **currently blocked**? | Total open items at the same snapshot |
| Among items finished this month, how many were **ever blocked**? | Total items finished that month under identical rules |
| For a Done item, what share of time was blocked? | Cycle time of **that same item** |
| For an open item, how much of its age is blocked? | Age of **that same item** |

Never divide blocked time of **open items** by cycle time of **Done items** and call it a "standard blocked ratio." Observation sets and units do not match.

### 8.3. Aggregation Can Skew Meaning

Suppose item A was blocked 4/9 days and item C blocked 7/12 days. One could compute:

- **Average of item ratios:** \((44.4\% + 58.3\%)/2 \approx 51.4\%\).
- **Ratio of total times:** \((4+7)/(9+12) \approx 52.4\%\).

The two carry **different meanings** and both depend on sample selection. Total-time ratio gives longer items heavier weight. Disclose the formula used; never pick whichever looks prettier.

## 9. Blocker Causes and Action Directions

A cause taxonomy helps when it is **short, clear, and actionable**:

| Cause group | Example | Root questions | Experiment to consider |
| --- | --- | --- | --- |
| **Product/decision** | "Latest lesson" rule undecided | Who holds decision power, and are examples clear? | Refinement, Example Mapping, timeboxed decisions |
| **External dependency** | Partner API contract missing | Can we use contract tests/stubs, decouple, or reorder? | Clarify contracts early, incremental integration |
| **Review/approval** | Waiting for PR or permission approval | Single owner bottleneck or oversized PRs? | Small PRs, pair/swarm, suitable backup reviewers |
| **Test environment/CI** | Flaky pipeline, broken environment | Stability or permission issues fixing environments? | Improve CI, stable test data, contract tests |
| **Technical integration** | Schema/API mismatch | Found too late or missing integration tests? | CI, contract tests, early integration testing |
| **Knowledge gap** | Only one person knows progress module | Can pairing/rotation cut single-person dependency? | Pairing, runbooks, cross-review |
| **Security/compliance** | Waiting mandatory authorization sign-off | Which condition needs clarification and what proof is missing? | Early threat review, explicit boundary specs and tests |
| **Operational interruption** | Production incident takes team capacity | Are reserve capacity and expedite policies clear? | Urgent policy, transparent impact and WIP |

**Causes need evidence**, not just a dropdown selection. If items constantly pick "Other," the taxonomy may lack options or the team avoids candor out of fear of judgment.

## 10. Rework: What Does "Doing Work Over" Mean in Agile?

**Rework** is having to redo, fix, or repeat part of work **already performed earlier** because the result failed criteria, contained defects, stemmed from misunderstanding, or an unexpected shift rendered prior work unusable.

Examples:

- Testing reveals code picks the latest lesson yet **omits course access checks**, forcing logic fixes and re-testing.
- Pull requests bounce repeatedly due to **unaligned API contracts**.
- Data migration must be redone because old conversion rules were misunderstood.
- A bug marked Done reappears because the fix missed the root cause.

### Do Not Label Every Loop as Waste

Agile actively learns through feedback. Changes after users try an Increment **may represent valuable new requirements**, not quality defects in earlier work.

| Situation | Usually suitable classification | Why |
| --- | --- | --- |
| Fixing bug where feature fails confirmed acceptance criteria | **Defect/missing-verification rework** | Initial result failed known requirements |
| Fixing logic because Product Owner just clarified a rule needed earlier | **Misunderstanding/ambiguity rework** if old output had to be discarded | Check source and timing of information |
| Customer uses v1 and requests a new video feature | **New demand** / continuation, not necessarily rework | New features do not retroactively make prior Increment wrong |
| Refactoring preserving behavior to remove duplication | **Intentional technical improvement**, not automatically bad rework | Enables future change; examine context |
| Fixing flaky tests caused by unstable test code itself | Can be **test/CI rework** | Consumes effort and erodes feedback trust |
| Fixing missed existing legal standard | **Compliance-gap rework** | Mandatory constraint already existed |
| Discovering new risk during proactive pre-commitment discovery | **Learning/discovery**, often a desired output | Never penalize surfacing uncertainty early |

Classification policies must help teams **learn causes**, not brand every change in Scrum/Kanban/XP as "inefficient."

## 11. Classifying Rework Causes

To make rework measurement meaningful, group by **actionable cause**:

1. **Unclear requirements/criteria:** stakeholders held differing interpretations, lacked edge-case examples.
2. **Logic/testing defects:** wrong implementation of known behavior or missing risk-critical tests.
3. **Integration/contract errors:** API, schema, versioning, data, and environment differed from assumptions.
4. **Review/design issues:** structural decisions caused confusion or out-of-scope edits needed splitting.
5. **Test automation issues:** flaky tests, unstable environment data.
6. **Valid context changes:** priority, regulatory, or partner shifts after implementation; distinguish from misunderstanding.
7. **Other/unclassified:** insufficient evidence yet; investigate rather than forcing a guess.

### Questions to Ask After a Rework Loop

- What showed the old result **could not be used**?
- Were those criteria known when work started?
- Could any test, review, or example have caught this sooner?
- Did it come from a technical bug, requirement change, or external shift?
- Was the rework cost **code edits**, **re-testing**, **review waiting**, or all three?
- What small process tweak could lower recurrence?

One event can span multiple causes. To summarize shares, define a policy for picking a **primary cause** or allow multi-tags while **never summing percentages as mutually exclusive groups**.

## 12. What Signals Measure Rework?

There is no universal Agile rework metric. Depending on the decision, teams may use:

| Metric | Example definition | Benefit | Limitation |
| --- | --- | --- | --- |
| **Rework occurrence/item** | Items with ≥ 1 bounce-back due to defined cause | Shows which work types tend to need fixes | Ignores scale and repair hours |
| **Rework count/item** | Count of genuine rework loops per policy | Finds items looping repeatedly | Counts small and huge loops equally |
| **Rework effort** | Actual hours spent on rework steps when reliable data exists | Shows capacity cost | Time-tracking is noisy and encourages gaming |
| **Rework effort ratio** | Rework hours / total hours in same scope & period | Tracks share of capacity | Must define denominator; does not auto-explain cause |
| **Reopened rate** | Items marked Done then reopened / Done items in same cohort | Signals defects escaping Done gate | Misses pre-Done loops; sensitive to reopen policy |
| **Review return rate** | PRs/items needing revision after review / reviewed in same period | Inspects prep and feedback quality | Thorough reviewers can raise count while improving quality |
| **Defect escape rate** | Bugs found after a control gate / defined bug set | Sees late-found defects | Depends on observability coverage and bug counting |
| **Time in rework state** | Time item spent in rework loops | Shows flow delay caused by loops | Includes waiting, not purely active hours |

### 12.1. Rework Effort Ratio Example

Suppose a team **has sufficiently consistent hour logs** in a period:

- 60 total hours across selected items.
- Of which 12 hours fixed results failing confirmed criteria.

\[
\text{Rework effort ratio}=\frac{12}{60}\times100\%=20\%
\]

**20%** does not prove incompetence. Examine whether rework stemmed from hard unavoidable bugs, vague requirements, early-caught issues, or external shifts; also check whether hours are underreported.

### 12.2. Reopened Rate Example

In a period with **20 Done items** per policy, **4 items in that cohort were reopened** for failing Done criteria:

\[
\text{Reopened rate}=\frac{4}{20}\times100\%=20\%
\]

This reflects only the chosen definition. If items reopen periods later, specify **Done cohort and follow-up window**. Never count one Done item twice or mix denominators inconsistently.

### 12.3. Never Use Changed Lines of Code as the Sole Rework Metric

Changed lines can reflect **formatting, helpful refactoring, code generation, or renaming**, bearing no direct link to lost hours or impact. In a subtle bug, one line can corrupt massive data; in proactive refactoring, hundreds of edited lines can lower future maintenance cost.

## 13. Tracking an Item's Loops

When measuring rework, workflows should log **backward transitions** and **reasons**, though a permanent "Rework" board column is not always required.

~~~mermaid
flowchart LR
    A["In Progress"] --> B["Review"]
    B --> C["Testing / Integration"]
    C --> D["Done per policy"]
    B -- "Needs fixes" --> E["Rework: reason + evidence"]
    C -- "Tests failed" --> E
    E --> A
    D -- "Found not meeting Done" --> F["Reopened with logged history"]
    F --> A
~~~

### An Important Distinction Rule

- **Review bounce-back before Done:** a **revision loop inside the same item**, not "reopened from Done."
- **Item marked Done, then found failing Done criteria:** can be logged as **reopened**, per policy.
- **Increment satisfied old requirements, followed by new demand:** usually create a **new item**, rather than reopening old tickets just to preserve thread history.

If a board stores only the current column without transition history, rework loops **cannot be reconstructed accurately**. Never guess rework from PR comment counts and report it as hard measurement.

## 14. Designing Event Data for Accurate Measurement

A work-tracking system can store state transitions and blocker/rework events. Minimal data should serve **improvement questions**, avoiding collecting excessive personal info.

### 14.1. State Events

| Field | Meaning |
| --- | --- |
| `item_id` | Stable item ID, unchanged across column moves |
| `event_id` | Event ID to deduplicate retries |
| `event_time` | Event timestamp in UTC or consistent standard |
| `event_type` | `STARTED`, `STATE_CHANGED`, `BLOCKED`, `UNBLOCKED`, `REWORK_STARTED`, `REWORK_ENDED`, `DONE`, `REOPENED`... |
| `from_state` / `to_state` | Prior/next state if applicable |
| `reason_code` | Cause group per policy; empty if inapplicable |
| `workflow_version` | Column/start/finish policy version if workflow evolved |
| `note_ref` | Link to needed evidence/discussion; avoid copying sensitive data |

Event names are **illustrative suggestions only**. Neither Scrum nor Kanban mandates a universal event schema.

### 14.2. Example Blocker Record

~~~json
{
  "item_id": "AGILE-142",
  "blocker_id": "BLK-02",
  "reason_code": "EXTERNAL_API",
  "started_at": "2026-11-16T02:00:00Z",
  "ended_at": "2026-11-19T02:00:00Z",
  "status": "RESOLVED"
}
~~~

In Vietnam (UTC+07), **02:00 UTC equals 09:00 local time** the same day. The example illustrates timestamp handling only, containing no real data.

### 14.3. Handling Overlaps

A conceptual algorithm to compute blocked time:

~~~text
Input:
  work_start, work_end_or_snapshot
  list of blocker intervals [start, end)

1. For each interval:
   - If end is empty: use current snapshot.
   - Clamp start/end to [work_start, work_end_or_snapshot).
   - Discard intervals without positive duration.
2. Sort intervals by ascending start.
3. Merge overlapping or adjacent intervals.
4. Sum durations of merged intervals.

Output:
  actual blocked_duration (no double-counted time)
~~~

**Half-open intervals [start, end)** avoid counting boundary points twice. To analyze **total duration by cause**, generate a separate breakdown; sums by cause can exceed item blocked duration when two causes overlap.

### 14.4. Input Data Validation

- No blocker ending before its start time.
- No DONE before START under the same workflow.
- Stable `item_id` with events deduplicated across retries.
- When reopened from Done, reason and observation window recorded.
- When renaming states, historical mappings remain interpretable.
- When items are canceled/excluded, statistical policies documented.

Do not build minute-by-minute dashboards when the team updates tickets manually at day-end; **match precision to data accuracy**.

## 15. End-to-End Dataset: Reading Age, Blocked, and Rework

Assume a snapshot at **09:00 on 23/11/2026, UTC+07**. The team uses **calendar days**, items start at "In Progress," and finish upon meeting Done policy.

### 15.1. Open Items

| Item | Started (09:00) | Current state | Age | Union blocked time | Pre-Done rework loops |
| --- | --- | --- | ---: | ---: | ---: |
| **A – Resume Learning** | 14/11 | Testing | **9 days** | **4 days** | 1 |
| **B – Fix UI Label** | 20/11 | In Progress | **3 days** | **0 days** | 0 |
| **C – Progress API Integration** | 11/11 | Waiting on partner | **12 days** | **7 days** | 2 |
| **D – Progress Reconciliation** | 18/11 | Review | **5 days** | **1 day** | 0 |

Total open WIP in scope is **4 items**. These items **do not yet have completed cycle times**, because they are not Done.

Blocked ratios:

- A: **4/9 ≈ 44.4%**.
- B: **0/3 = 0%**.
- C: **7/12 ≈ 58.3%**.
- D: **1/5 = 20%**.

**Note:** Even B with a 0% blocked ratio could still sit in normal review wait or hold unflagged risk. 0% merely states **no blocked interval was logged under policy**, not zero waiting.

### 15.2. Completed Items

| Item | Started | Done | Cycle time | Blocked time | Rework |
| --- | --- | --- | ---: | ---: | --- |
| **E – Fix progress bug** | 10/11 09:00 | 17/11 09:00 | **7 days** | **2 days** | 1 pre-Done loop |
| **F – Improve empty state** | 12/11 09:00 | 16/11 09:00 | **4 days** | **0 days** | 0 loops |

Blocked share of cycle time: E **2/7 ≈ 28.6%**, F **0/4 = 0%**. A sample of only two Done items **is insufficient** to establish typical delivery speed or forecast reliably.

### 15.3. Joint Analysis

From the tables:

1. **C** is oldest and most blocked; ask **who holds authority to resolve the API dependency**, its impact, and how to narrow scope.
2. **A** has two overlapping blockers; assess **whether clearing one blocker still leaves the other blocking progress**.
3. **C** had two rework loops; examine causes together: vague API contract or late-caught integration tests?
4. **D** sits in Review; a one-day blocker does not explain five days of age. Normal queue wait or other work may exist.
5. One cannot conclude "WIP 4 is right," "age 12 is failure," or "C is slow due to assignee" from the table alone.

## 16. Reading Relationships Among Age, Blocked, and Rework

These three signals frequently co-occur, yet **have no automatic causal link**.

### Scenario 1 — High Age, High Blocked, Low Rework

Example: a story waits six days for an API contract while code required few edits.

**Hypothesis:** Dependencies and decision bottlenecks are slowing flow.

**What to check:** Blocker timeline, partner responsiveness, bounded contract tests/mocks, and whether other items can finish safely.

### Scenario 2 — High Age, Low Blocked, High Rework

Example: a story bounces repeatedly from Review/Test without being flagged blocked.

**Hypothesis:** Unclear acceptance criteria, missing tests, huge PRs, or integration quality issues.

**What to check:** Rework reasons, bounce loops, technical bugs, Done rules, and unsettled business questions.

### Scenario 3 — High Age, Low Blocked, Low Rework

The item may be too big, implemented in a long batch, or sitting in unflagged queues. Check **size, time per state, and slicing options**.

### Scenario 4 — Low Age, Very High Risk

A data-leak bug discovered today has low age. Still, its severity demands handling **ahead of older routine stories**. Decisions must combine **value, risk, and service policies**.

### Scenario 5 — Blocked Drops While Rework Rises

The team skips clarification and review so items stay "unblocked," then fixes defects after testing or in production. The blocked-time dashboard looks prettier while **quality and total cost of change worsen**. Watch both metrics and guardrails.

## 17. Visualizing the Three Signals

### 17.1. Aging WIP Chart

Horizontal axis is workflow state; vertical axis is age since start point. Each dot is one open item. Reference lines from historical cycle time distributions for **the same item type** can be overlaid.

**Use:** Spot items lingering in Review or Testing, not just recent "In Progress" items.

### 17.2. Blocker Timeline

Displays blocker spans per item, colored or labeled by cause.

~~~text
Item A:  START |-- work --|======= blocked =======|-- test --| SNAPSHOT
                         API --------
                            ENV -----------

Item C:  START |-- block API --|-- work --|-- block ENV --| SNAPSHOT
~~~

When two causes overlap, a timeline shows **clearing one cause is not enough**. Use real timestamps when computing blocked duration; the sketch illustrates the concept only.

### 17.3. Rework Loop / State Transitions

Track sequences like:

> In Progress → Review → In Progress → Review → Test → In Progress → Test → Done.

Record **why backward loops happened**, not just arrow counts. One small fix caught by a timely review can prevent a major production bug, so **more review rounds do not automatically mean worse quality**.

### 17.4. Weekly Trend Charts

Helpful views include:

- Cycle time distribution of **Done** items by completion date.
- WIP and age of **open** items by snapshot.
- Total and distribution of blocked duration by **cause group**.
- Share of items with rework or reopenings by **cohort and consistent policy**.

Do not plot series with **different denominators and units** on one axis to compare directly as the same phenomenon.

## 18. Bringing Metrics Into Daily Scrum or Flow Reviews

A flow-focused meeting should run on **actionable items**, not individual status reports:

1. Which items have **high age or exceed expectations**?
2. Which items are **currently blocked**, why, and who needs to coordinate?
3. How many items in Review/Test need help to **finish**?
4. Do recent rework loops indicate **misunderstood quality or requirement criteria**?
5. Are there risks to the **Sprint Goal, Product Goal, or customer service**?
6. What is the clearest action before the next check-in?

### Example Brief Conversation

> **Developer:** "Item C is at 12 days, seven of them blocked. The partner hasn't confirmed the progress-write rule for late requests."
>
> **Product Owner / Product lead:** "I'll sync with the partner lead to lock the business example today. If there's no answer, let's check which slice can ship independently."
>
> **Tester:** "Both earlier rework loops came from duplicate requests. I suggest writing a contract test for that case once the rule is locked."
>
> **Another Developer:** "I'll help verify the contract and review open PRs instead of pulling a new story."

The meeting yields **decisions, collaborators, and a follow-up point**. That delivers far more value than reciting "what I did yesterday, what I'll do today" without changing flow.

### Do Not Force Daily Scrum on Non-Scrum Teams

In Scrum, the **Daily Scrum is a 15-minute event for Developers** to inspect progress toward the Sprint Goal and adapt the Sprint Backlog. Age/blocked/rework data can assist this event without turning it into a KPI readout meeting.

Flow-first Kanban teams can hold daily coordination syncs as needed without calling them Daily Scrums if not practicing full Scrum.

## 19. Diagnosing System Causes Instead of Assigning Blame

### 19.1. Asking Verifiable "Why" Questions

Example:

> "Why did the item bounce back three times?"

Do not stop at "developer coded it wrong." Ask further:

- Did acceptance criteria include authorization examples?
- Were integration tests run for account-switching sessions?
- Did the reviewer have sufficient context and capacity?
- Was the PR so huge that bugs were caught only at the end?
- Did the partner API have an adequate contract?
- Should Definition of Done or verification policies change?

**5 Whys** can uncover causal chains, though there is rarely one lone "root cause." Many Agile problems arise from **multiple interacting factors**.

### 19.2. From Signals to Experiments Table

| Observation | Hypothesis | Small experiment | Evidence to watch |
| --- | --- | --- | --- |
| Aging and blocked in review | Reviewer overloaded or oversized PRs | Pair/swarm review, sensibly smaller PRs | Age in Review, blocked duration, escaped bugs |
| Repeatedly blocked by partner API | Contracts clarified too late | Examples before pulling work, contract tests | API blocker count, integration rework, cycle time |
| High authorization rework | Negative cases tested too late | Example Mapping + early auth tests | Review/test bugs, production escapes |
| Rising reopenings after Done | DoD or integration checks insufficient | Audit DoD, integrate often, independent review | Reopened by cohort and quality |
| High age without blocked flags | Item too big or hidden queues | Slice smaller, expose wait states | Age distribution, throughput, time per state |
| Blocked drops while bugs rise | Team skipping safety checks for speed | Restore guardrails, diagnose cause | Severe bugs, rework, outcomes |

**Improvement is a testable hypothesis**, not defaulting to "hire more people" or "hold more meetings."

## 20. Experiment 1: Prioritize Finishing and Reduce WIP

### 20.1. Context

The team has many parallel stories, congested review and testing. Item age is high, yet developers keep pulling new work as soon as coding finishes.

### 20.2. Hypothesis

> "If we curb new starts and help finish aging items in Review/Test first, we can lower cycle time and open item age without increasing rework or production bugs."

### 20.3. Trial Policy

- Make start/finish points and WIP transparent.
- Trial WIP limits on "In Progress"/"Review" grounded in real capacity, not copied from another team.
- When a column hits its cap, prioritize review, testing, unblocking, or splitting to finish.
- For aging items, specify risks and concrete actions before pulling more.
- Keep urgent-incident mechanisms and mandatory quality; never drop DoD.

### 20.4. Measuring Results

- **Work item age:** did long-lingering items get resolved?
- **Cycle time:** did the distribution of newly Done items shift after sufficient periods?
- **Blocked:** did wait counts and duration in Review/Test drop?
- **Rework:** did rushing reviews trigger extra revision loops?
- **Guardrails:** production bugs, overtime, test quality, and urgent-service responsiveness.

**One week of lower throughput is not automatically failure** if the team is clearing old backlog items. Conversely, a throughput spike from closing tiny bugs does not prove the WIP policy caused it.

## 21. Experiment 2: Cutting Blockers and Rework from API Contracts

### 21.1. Context

Many progress-integration items wait for a partner team to confirm contracts. Once coding starts, rules on "which request wins" turn out unclear, forcing repeated rewrites.

### 21.2. How to Experiment

1. During refinement, Product Owner/decision-maker joins developer and tester to clarify concrete business examples.
2. Define **scenarios for idempotency, late requests, access permissions, and API errors**.
3. Write **contract tests** and one integration example before broad implementation.
4. Pull user stories into "In Progress" when **ready to start** per policy; if discovery is needed, create a timeboxed spike with explicit output.
5. Pair on uncertain parts, integrate early via CI, and honor DoD.

### 21.3. Data to Inspect

| Signal | What to learn |
| --- | --- |
| API-type blockers | Did count and wait time drop for this work type? |
| Contract rework | Fewer revision loops from post-code contract changes/misunderstandings? |
| Integration item age | Do items advance toward Done more steadily? |
| Integration tests / CI | Are defects caught sooner with less flakiness? |
| User quality | Any progress corruption or permission leaks? |
| Partner responsiveness | Are contracts and decision rights clearer? |

### 21.4. A Responsible Conclusion

If blocked duration falls while rework remains high, contracts may be answered faster yet **business criteria and tests remain under-specified**. Investigate the new finding rather than declaring the trial "100% successful."

## 22. End-to-End Case Study: Improving the "Continue Learning" Flow

### 22.1. Context

A Scrum Team builds a learning platform with a **Product Goal** to help learners reliably continue studying on common devices. The Sprint Goal aims toward:

> "Signed-in learners open the exact latest permitted lesson, with clear error and progress-saving states."

The team starts seeing many stories piling up in Review/Test with very little software integrated to meet Done.

### 22.2. First Four Weeks Data (Hypothetical)

| Week | Done throughput | Average WIP | Items ever blocked | Rework signals |
| --- | ---: | ---: | ---: | --- |
| 1 | 4 | 10 | 3 | Two API revision rounds |
| 2 | 3 | 12 | 4 | One PR bounced for missing auth check |
| 3 | 5 | 11 | 3 | Flaky integration tests |
| 4 | 4 | 11 | 4 | Two items revised after review |
| **Total/average** | **16 Done / 4 per week** | **11** | Periods cannot simply sum into unique items | Needs policy-based classification |

From these numbers alone, there is no basis to conclude Scrum is broken or the team needs another developer. Inspect open item ages, concrete blockers, rework types, and item differences.

### 22.3. Deep Dive on a Snapshot

On 23/11, API integration item C is **12 days old**, blocked **7 days**, with **two pre-Done rework loops**. The team discovers:

- The rule for "late updates from offline devices" lacked confirmed examples.
- Contract tests between the app and partner API missed conflict scenarios.
- The lone reviewer for this module was pulled onto a production incident.

These are **three linked hypotheses**, not proof of a single cause. The team talks with stakeholders and audits actual events.

### 22.4. Trial Decision

Over the next four weeks:

1. Split API integration stories into independently verifiable slices.
2. Lock business/contract examples before pulling heavy dependencies into "In Progress."
3. Pair the API-savvy developer with testing/auth specialists to share knowledge.
4. Cap WIP in Review and finish aging items before starting new ones.
5. Log blockers by cause and store rework events with timestamps.
6. Preserve DoD, permission tests, and safe data-handling policies.

### 22.5. Hypothetical Results

| Metric | Prior four weeks | Trial four weeks | Interpretation |
| --- | ---: | ---: | --- |
| Throughput | 16 items | 19 items | Upward signal; check item types |
| Average WIP | 11 | 8 | Concurrent work dropped |
| Median cycle time | 10 days | 8 days | Distribution may have shifted; inspect long tail |
| Median blocked duration of blocked items | 4 days | 2 days | Check item count and blocker logging policy |
| Items with rework / Done items | 8/16 = 50% | 6/19 ≈ 31.6% | Short sample; definitions must match |
| Severe defects escaping to production | 1 | 1 | Insufficient data to claim risk dropped |

All figures are **hypothetical**. You cannot conclude WIP limits or pairing **definitely** caused cycle time and rework to fall, since the partner might also have stabilized their API or small-bug share might have risen.

### 22.6. Post-Trial Assessment

A measured conclusion:

> "Four-week data shows positive flow signals: WIP and median cycle time fell, and logged blockers resolved faster. However, we must inspect open item ages, rework counting rules, and severe data defects before scaling the policy. Next cycle will focus specifically on contract tests and backup reviewer capacity."

The team preserves its **right to learn from evidence**, without feeling forced to declare it found the "optimal process."

## 23. Combining with Scrum, Kanban, and XP

### 23.1. Scrum: Focus on Sprint Goal and Increment

In Scrum:

- **Sprint Planning** helps the Scrum Team clarify the Sprint Goal and select work completable to DoD.
- **Daily Scrum** helps Developers inspect progress toward the Sprint Goal; age, blocked, and rework clarify risks and help adapt the Sprint Backlog.
- **Sprint Review** inspects the actual Increment, feedback, and product direction, not merely Done story count.
- **Sprint Retrospective** inspects how rework loops and blockers can be cut via quality, collaboration, or engineering improvements.

A Product Backlog Item not meeting the **Definition of Done** is not part of a completed Increment. Never move untested or defective items to Done just to shrink age.

### 23.2. Kanban: Managing Flow, Not Just Moving Columns

Kanban supports:

- **Explicit workflow**, start/finish points, and work policies.
- **Controlling WIP**, pulling work to capacity rather than starting everything.
- **Managing flow** via age, cycle time, throughput, blocked, and suitable signals.
- **Feedback loops** to inspect impediments and decide changes.
- **Evolutionary improvement** through validated experiments.

Kanban does not require Sprints or fixed WIP numbers. Scrum Teams can also use Kanban practices without dropping formal Scrum elements.

### 23.3. XP: Cutting Rework Through Fast Technical Feedback

Useful XP practices:

| Practice | Issues it can reduce | Evidence to watch |
| --- | --- | --- |
| **TDD / automated tests** | Late-found logic bugs, large rework loops | Review/test bugs, test quality, logic rework |
| **Continuous Integration** | Prolonged integration errors and pipeline blockers | Pipeline time, integration bugs, cycle time |
| **Pair programming** | Knowledge silos in complex code, single-person wait | Review/handoff capacity, waiting time, quality |
| **Refactoring** | Rigid design, duplicated rules causing multi-place edits | Rework and regression bugs, future change cost |
| **Simple Design / YAGNI** | Unneeded layers creating heavy review/testing | Slice size, lead time, user results |
| **Small releases** | Bugs found only in huge batch integrations | Early feedback, integration defects, rollback ease |

**No technique eliminates all rework automatically.** Some rework is useful feedback; the goal is reducing loops that **could have been caught earlier**, while making safe change easier.

## 24. Forecasting and SLE: Never "Edit" Age to Beautify Data

If a team uses cycle time distributions to forecast, data is helpful only when definitions hold steady and items reach genuine Done.

### Tricks That Corrupt Forecasts

- Moving an item from "In Progress" back to "Ready" whenever blocked to **reset start date**.
- Closing an item and opening a new ticket for the same issue so age looks young.
- Marking "Done" upon code merge before tests/DoD pass.
- Splitting an old item into tiny tickets **without keeping links and history**.
- Excluding very old items as "unrepresentative," while treating the remaining sample as the whole flow.

Such maneuvers alter the observation set and create **falsely optimistic cycle times and SLEs**.

### When Scope Genuinely Changes

In software development, splitting a large story into smaller slices can be **right and helpful**. When doing so:

1. Document what was cut, what was kept, and why.
2. Link back to the parent item, elapsed time already spent, and dependencies.
3. Define pre/post-split statistics rules upfront rather than picking whichever gives nicer numbers.
4. Never treat a new ticket as proof the customer **had not already waited**.
5. Ship each slice only upon meeting Done criteria, never cutting scope by dropping needed security or data integrity.

### On Forecasting Remaining Time

When an item is already 10 days old and historical SLE is P85 in 12 days, **never conclude "definitely two days left."** Conditional remaining-time forecasts for unfinished work require proper methods for **open/censored items**, work types, and uncertainty—never copying completed-item percentiles verbatim.

## 25. Guardrails, Measurement Ethics, and Side Effects

Flow metrics are easily gamed if used to **compare individuals, enforce rewards/penalties, or polish KPIs**.

### Guardrails to Preserve

- **Definition of Done/quality policies** must never drop to shorten age or cycle time.
- **Data, permission, security, and safety defects** take priority by risk, not merely day counts.
- **Never force overtime** to shrink blocked/rework this week only to trigger bugs and burnout later.
- **Never hide blockers** by relabeling or skipping cause logs.
- **Never use rework rate to shame people for asking questions or adding tests:** early detection and fixes protect users.
- **Never put sensitive content in blocker notes** or defect logs unnecessarily.
- **Never publish leaderboards of "who has the oldest item"**; focus on system collaboration and unblocking.

### Other Numbers to Watch Alongside

| Complementary signal | Why needed? |
| --- | --- |
| **Throughput and WIP** | Shows whether the system finishes work steadily |
| **Done cycle time** | Compare against open item age and view delivery distribution |
| **Severe bugs escaping to production** | Detects getting "faster" by skipping tests |
| **Incidents, recovery time, data integrity** | Shows real-world quality consequences |
| **User feedback and outcomes** | Confirms delivered Increments solve real needs |
| **Sustainable work pace** | Prevents pretty numbers bought via overtime |

Teams only need to measure what **genuinely aids decisions**. A dashboard packed with metrics nobody acts on can cost more than it returns.

## 26. Common Mistakes

| Mistake | Why problematic | Fix |
| --- | --- | --- |
| **Calling age of an open item cycle time** | Cycle time is defined only at completion | Call open items **work item age** |
| **Resetting age on column or owner changes** | Hides real waiting time | Keep start timestamp stable, log history |
| **Using Done P85 as remaining-time probability** | Confuses overall vs. conditional distribution | Use SLE as an action cue; forecast remaining time properly |
| **Adding overlapping blockers** | Inflates blocked time beyond real elapsed time | Merge intervals before summing |
| **Calling every wait state blocked** | Blurs normal queues and true impediments | Define blocked policy and state durations |
| **Measuring only resolved blockers** | Ignores longest-running open blockers | Track open blockers up to snapshot |
| **Omitting timestamps/timezones** | Wrong durations, especially across teams | Standardize timestamps and units |
| **Blocked = 0 means zero waiting** | May be unlogged blockers or normal queues | Inspect per-state times and history |
| **Treating all feedback edits as bad rework** | Punishes learning and product evolution | Classify bugs/misunderstanding vs. new demand/refactoring |
| **Counting only reopenings from Done** | Misses pre-completion revision loops | Track rework loops and causes separately |
| **Using PR comment count as rework** | Comments can be questions, nits, or learning | Identify evidenced rework events |
| **Summing cause tags as mutually exclusive** | One loop can have multiple causes | Pick a primary cause or report non-exclusive tags |
| **Reporting rework rate without denominator** | Unclear if by hours, items, or loops | State formula, observation set, and period |
| **Comparing groups with different item types** | Gaps may reflect size or risk differences | Categorize properly and explain context |
| **Looking only at averages** | Long-tail items stay hidden | Inspect distributions, oldest item age, percentiles |
| **Lowering DoD to cut cycle time** | Pretty numbers with poor quality | Protect DoD and guardrails |
| **Blaming oldest item on one person** | Misreads system nature, encourages hiding issues | Ask about dependencies, collaboration, and help options |
| **Changing multiple things and claiming causality** | Cannot tell which variable caused impact | Log concurrent changes, observe multiple periods |
| **Collecting metrics without changing ways of working** | Dashboard creates zero value | Pick hypotheses, actions, owners, and review points |

## 27. Practice Exercises

### Exercise 1 — Distinguishing Work Item Age and Cycle Time

On 23/11/2026 at 09:00, story A started on 14/11/2026 at 09:00 and is not yet Done. Story B started 10/11/2026 and reached Done 17/11/2026 at the same hour.

**Task:** Compute A's age and B's cycle time. Explain why A's "final cycle time" cannot be computed yet.

**Suggested answer:** A **age 9 days**, B **cycle time 7 days**. A is still open, so final duration is undetermined.

### Exercise 2 — Two Overlapping Blockers

An item has two blockers:

- B1: 16/11 09:00 to 19/11 09:00.
- B2: 17/11 09:00 to 20/11 09:00.

**Task:** Compute total duration by cause and actual item blocked time. Why do the two numbers differ?

**Suggested answer:** Each blocker is **3 days**, total cause duration is **6 blocker-days**, yet actual merged interval is **4 days** due to overlap.

### Exercise 3 — Computing Blocked Ratio

Item A age 9 days, blocked 4 days; item C age 12 days, blocked 7 days.

**Task:** Compute each item's ratio, average of ratios, and ratio of total times. Explain their differing meanings.

**Hint:** A **44.4%**, C **58.3%**; average ratio ~**51.4%**, total-time ratio ~**52.4%**. Do not claim the remaining share was all "coding time."

### Exercise 4 — Writing a Blocked Policy

A team has PRs waiting a day for review, CI environments breaking for hours, partners slow on API answers, and production incidents interrupting Sprints.

**Task:** Write a short blocked policy covering:

- Start and end criteria.
- Logging timing and support roles.
- Suitable cause categories.
- Distinguishing blocked, normal queues, and urgent interruptions.
- Minimum data needed for verification.

### Exercise 5 — Classifying Rework

Given six cases:

1. Fixing a bug violating confirmed acceptance criteria.
2. Adding a new feature after users tried the earlier Increment.
3. Tests failing due to misunderstood API contract.
4. Proactive refactoring reducing duplication without changing behavior.
5. Reopening a Done ticket because it still reads the wrong account.
6. Running a focused spike to learn new tech, then discarding the prototype.

**Task:** Classify as defect rework, new development, refactoring, and discovery; note which cases may depend on measurement policy.

**Hint:** Do not lump every change or discovery into bad rework.

### Exercise 6 — Computing Effort Ratio and Reopened Rate

A team logs 60 effort hours within a consistent scope, of which 12 hours fixed bugs against clear requirements. In that period, 20 items reached Done, and four items in that exact cohort reopened for failing Done criteria.

**Task:** Compute both rates and list three limitations when using them to compare teams.

**Suggested answer:** Rework effort ratio **20%**, reopened rate **20%**. Consider time-logging practices, observation windows, Done/reopen policies, and item types.

### Exercise 7 — Reading an Aging WIP Table

Snapshot shows:

| Item | Age | Blocked | Rework | State |
| --- | ---: | ---: | ---: | --- |
| A | 9 days | 4 days | 1 | Test |
| B | 3 days | 0 days | 0 | In Progress |
| C | 12 days | 7 days | 2 | Waiting API |
| D | 5 days | 1 day | 0 | Review |

**Task:** Propose an order for **investigation/support**, not simply completion order; note missing data needed to decide, especially risk and Sprint Goal.

**Hint:** C clearly signals dependency unblocking; A needs checking its two blockers; a fresh critical bug could still outrank both.

### Exercise 8 — Analyzing Rework Causes

A PR bounced three times:

- Round 1 missed authorization cases.
- Round 2 failed on request retries.
- Round 3 integration tests failed due to API schema mismatch.

**Task:** Map possible cause chains, propose three practices among **Example Mapping, contract tests, TDD/CI, or pairing**, explain each practice's effect, and state how to measure afterward.

### Exercise 9 — Designing a WIP Experiment

The team has many stories in Review/Test, aging items, yet few people helping review.

**Task:** Write hypothesis, four-week WIP-reduction and finish-focused policy, age/blocked/rework metrics to watch, quality guardrails, and stop criteria.

**Hint:** Never speed up ticket closure by skipping tests. Do not immediately judge week-one lower throughput as failure.

### Exercise 10 — Protecting Measurement from Gaming

A manager demands: "Any item over 10 days must be closed and recreated as a new ticket to keep dashboards clean; subtract all blocked time from age."

**Task:** Explain the harm to cycle time, SLE, transparency, and users. Propose presenting **raw age, blocked duration, current status, and risk** together.

### Exercise 11 — Insufficient Data

You only have current status columns and ticket creation dates; there are no START timestamps, blocker timestamps, or reopen history.

**Task:** State which metrics can and **cannot** be computed reliably. Propose minimum events to add without fabricating start times.

### Exercise 12 — Synthesizing Data into a Decision

In a four-week trial, WIP fell from 11 to 8; median cycle time fell from 10 to 8 days; median blocked time of blocked items fell from 4 to 2 days; share of items with rework fell from 8/16 to 6/19. Over the same period, the partner also fixed their API.

**Task:** Write a 150–200 word assessment covering **observations**, **what cannot yet be concluded**, **confounding sources**, **quality to protect**, and **next experiment**.

**Hint:** Do not credit all gains to one change; inspect unfinished items, sample size, logging policies, and severe defects.

## 28. Checklist for Responsible Use of the Three Signals

- [ ] Defined **counted items, start point, finish point, and time unit**?
- [ ] Work item age applied only to **unfinished** items, not mislabeled cycle time?
- [ ] Start time preserved when items switch columns, get blocked, or return to coding?
- [ ] Reference cycle time data drawn from **comparable work types and workflows**?
- [ ] SLE includes calculation method, sample size, timeframe, and interpretation limits?
- [ ] Avoided using P85 to assert "how many days remain" with certainty for aging items?
- [ ] Blocked policy separates concrete impediments from normal queues?
- [ ] Open blockers have coordinators, causes, and follow-up actions?
- [ ] **Overlapping** blocked intervals merged when computing actual blocked time?
- [ ] Cause-based duration distinguished from actual time an item sat blocked?
- [ ] Clocks, timezones, calendar/working days, and snapshot times consistent?
- [ ] Blocked ratios include clear **numerator, denominator, and observation set**?
- [ ] Pre-Done rework loops recorded, not only reopened-ticket counts?
- [ ] Defect/misunderstanding rework distinguished from refactoring/improvements or new demand?
- [ ] Rework measurements specify whether using loop counts, effort hours, or item shares?
- [ ] **Cause** evidence verified rather than relying solely on board tags?
- [ ] Open aging items inspected alongside fast-finishing items?
- [ ] Age, blocked, and rework read together with WIP, throughput, cycle time, and quality?
- [ ] Prioritization decisions weigh Product Goal, Sprint Goal, impact, and urgency?
- [ ] Small experiment chosen with hypothesis, observation window, and guardrails?
- [ ] Never lowered Definition of Done, skipped tests, or reset tickets to pretty up metrics?
- [ ] Never used metrics to rank, punish, or surveil individuals?
- [ ] Actions, collaborators, and review timing follow dashboard inspection?
- [ ] Before/after comparisons account for workflow, work-type, staffing, and dependency shifts?

Checklists are tools for **dialogue and workflow improvement**, not identical mandatory bureaucracy across every organization. Teams should start with signals solving real impediments and avoid measurement overhead that serves no decision.

## 29. Summary

- **Work item age** measures elapsed time of **open work**, from start point to snapshot. It surfaces risks early to help finish items before they become prolonged cycle times.
- **Blocked time** measures actual time an item cannot progress per **blocked policy**. With concurrent blockers, **merge intervals**; never double-count.
- **Rework** tracks necessary revision/reprocessing loops, though **not every feedback-driven change is bad**. Separate defects, misunderstandings, valid requirement changes, refactoring, and learning.
- **Measurement definitions matter more than pretty charts:** start/finish points, item types, timestamps, denominators, reopen rules, and blocker policies must stay consistent.
- **Read the three signals alongside quality:** high age may reflect queues; lower blocked time helps little if rework and production bugs rise; higher throughput does not prove higher user value.
- **SLE and historical distributions inform conversations**, never promising exact remaining days for an aging item.
- **Scrum, Kanban, and XP complement each other**: Scrum provides goals and empiricism; Kanban makes flow explicit and manages WIP; XP accelerates technical feedback to cut integration bugs and avoidable rework.
- **The goal of Agile measurement is helping teams learn and act:** clear dependencies, clarify requirements, test early, slice sensibly, protect DoD, and deliver steady value instead of blaming individuals.

When a user story stays open long and requires repeated fixes, ask: **"How long has it aged, when was it genuinely blocked, why did rework occur, and how can we improve our work system so subsequent items finish sooner and more safely?"**

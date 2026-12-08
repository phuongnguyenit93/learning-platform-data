# Checking Data Quality and Comparability Conditions Before Drawing Conclusions

An online learning platform team announces: **"After adopting Kanban, throughput jumped 50% and cycle time fell 30%; the new process is definitely better."** On the chart, weekly Done cards rose from 24 to 36 and the completion-time line dropped sharply. Leadership prepares to roll the same practice out across all teams.

Yet upon inspecting how the data was produced, the team uncovers:

- Earlier, **Done** meant integrated, tested, and meeting the Definition of Done (DoD); later, some cards counted Done right at code complete.
- One user story used to be a single card, whereas now it is routinely split into separate **UI, API, test, and config** cards, each counted toward throughput.
- Cycle time reports pulled only Done cards; several tough blocked cards kept aging in WIP yet stayed absent from the sample.
- Start dates on some cards logged when Developers clicked "In Progress," while others logged only after analysis.
- The later period held fewer partner-integration features and more minor content edits; the work mix was no longer comparable.

The figures 24, 36, or 30% may have been **computed accurately from the database**, yet **the conclusion about improved delivery capability no longer holds**. The flaw does not necessarily lie in arithmetic; it lies in **data quality, measurement definitions, and comparability conditions**.

In Agile, measurement helps teams **inspect reality, decide, and improve continuously**, not assemble a pretty scoreboard. Thus, before any claim of "faster," "better," "higher productivity," or "happier customers," check **whether the data faithfully represents what we want to know**, **whether the two subjects are truly comparable**, and **what alternative explanations exist for the gap**.

This lesson belongs to the **Agile Metrics** chapter of the **AGILE_DEVELOPMENT** module, connecting Agile values and principles, early feedback, incremental software delivery, user stories, backlog, Scrum, Kanban, XP, and workflow measurement to support sound collaboration. This topic goes deep into **reading metrics accurately before acting**—not stopping at knowing KPI names or formulas.

> **Core principle:** Accurate arithmetic never guarantees an accurate conclusion. **Data must be reliable, definitions must be consistent, comparison groups must be sufficiently alike, and certainty bounds must be explicit** before deciding.

## Learning Objectives

After this lesson, you can:

1. Distinguish **data quality**, **measurement validity**, **comparability**, and **causal inference**.
2. Audit Agile data across dimensions of **completeness, accuracy, consistency, timeliness, uniqueness, validity, lineage, and representativeness**.
3. Create a **metric contract**: metric name, subject, start–end boundaries, unit, window, exclusions, sources, and review conditions.
4. Spot common errors with **throughput, WIP, cycle time, work item age, lead time, and SLE**, plus quality or outcome rates.
5. Detect when before–after comparisons are warped by **Definition of Done changes, ticket splitting, work-mix shifts, load shifts, tooling changes, or timing**.
6. Explain **selection bias, survivorship bias, Simpson's paradox, seasonality, sample size, and confounding** using product-development examples.
7. Run minimal data checks, trace raw sources, segment sensibly, disclose uncertainty, and avoid treating short-term noise as firm causal proof.
8. Apply a decision workflow of **question → data → audit → comparison → interpretation → action → re-verification**, guarded by quality and user protections.

## 1. Three Distinct Questions Often Collapsed Into One

A dashboard shows cycle time trending downward. At least **three separate questions** require distinct answers:

1. **Is the data trustworthy?** Are timestamps and statuses complete, accurate, and deduplicated?
2. **Does the metric measure the intended phenomenon?** Does "cycle time" start/end at identical workflow boundaries across periods? Does Done hold the same meaning?
3. **Can the gap be credited to the process change?** Did work types, staffing, load, dependencies, or seasonality shift concurrently?

### 1.1. Four Layers of a Data-Backed Conclusion

| Layer | Question | Example issue |
|---|---|---|
| **Source data** | Are records accurate, complete, valid, and traceable? | One card has two Done events; `started` timestamp missing |
| **Metric definition** | Do calculation rules fit the measurement goal? | Cycle time starts at Ready on Team A yet at Development on Team B |
| **Comparison design** | Are groups/periods truly comparable? | Earlier period had complex incidents; later period had doc tickets |
| **Decision inference** | What does the difference mean, at what certainty? | CI and test environments improved alongside Kanban |

One flawed layer ruins conclusions even when the others are spotless. For example, computing average cycle time accurately from an event table whose rows omit half the started cards. **Source data quality must come before pretty charts.**

### 1.2. "Measuring Accurately" Differs From "Measuring What Helps"

Suppose a tool logs **every time a Developer hits Save** with 100% precision. That data may be accurate, yet fails to answer **whether learners received useful software**.

Similarly:

- **Story points** are one team's local relative estimate when used, not a universal productivity unit.
- **Commit counts** do not tell whether software integrated safely or created value.
- **Test pass rates** do not tell how much user risk was verified.
- **Done tickets** do not automatically mean DoD-compliant Increments or released capabilities.
- **Task duration** alone does not tell whether the task was worth doing.

First identify **the decision needing support**. Only then pick measures and verify conditions giving them meaning.

### 1.3. A Brief Example of Overclaiming

**Observation:** throughput rose after introducing WIP limits.

**Measured conclusion:** "Across the observed weeks under the published calculation, weekly completed work items rose. Check item types, DoD, open items, and concurrent changes before attributing causes."

**Overclaimed conclusion:** "Kanban proved every Developer became 50% more effective."

The second statement invents **causality**, **individual attribution**, and **productivity magnitude** unsupported by raw throughput counts.

## 2. Data Quality Dimensions Critical to Agile Metrics

Agile data flows from backlog trackers, pull requests, CI/CD, test tools, monitoring, product analytics, and support systems. Each source carries quirks and blind spots. Teams must **verify quality before aggregating**.

### 2.1. Data Quality Audit Table

| Quality dimension | Meaning | Example error | Detection and handling |
|---|---|---|---|
| **Completeness** | In-scope items/events contain required fields | `started_at` missing on 20% of items | Count missing share by type/period; trace event logs or state limits |
| **Accuracy** | Values reflect real events | User misclicked Done then reverted | Inspect transition history; cross-check builds/releases and state rules |
| **Validity** | Conforms to allowed structure and rules | `finished_at` earlier than `started_at` without explanation | Enforce format, chronological order, valid state domain |
| **Consistency** | Data agrees across sources and periods | Dashboard says Done while CI shows unintegrated | Cross-check DoD, workflow data, and release/build logs |
| **Uniqueness** | Avoids unintentional double counting | One Done webhook arrived twice | Immutable IDs, deduplicate by event ID and logic |
| **Timeliness** | Data refreshes close enough to usage time | Cards closed yesterday missing from warehouse | Track ingestion lag; state data cutoff timestamp |
| **Lineage** | Know where data came from and how it transformed | Unclear which column tool uses for cycle time | Document sources, query versions, exclusions, and metric contract |
| **Representativeness** | Sample covers the actual target population | Only easy Done items sampled; blocked omitted | Define population; audit coverage by group and status |
| **Semantic stability** | Same metric name means the same thing over time | "Done" meant release-ready before, code-complete after | Version workflow/DoD; mark series break points |

**Completeness** does not mean every field on every ticket: a support question needs no story points. What matters is whether fields **required for the chosen metric** go missing systematically.

### 2.2. Distinguishing Missing Data From Zero

Suppose an item lacks `blocked_duration`:

- Maybe it was never blocked: **0 hours** if logging is reliable and policy confirms.
- Maybe the tool fails to capture block events: **unknown**.
- Maybe the item has not started yet: blocked duration is **not applicable**.

Filling every blank with 0 can **artificially depress average blocked time**. Separate `0`, `NULL`, and **out of population**.

### 2.3. Human-Generated Data Carries Work Context

A ticket might be:

- Created months ago yet pulled into active work today.
- Relabeled from "bug" to "feature."
- Split into three sub-tickets; parent closed with no new Increment.
- Moved Done then Reopened.
- Waiting on a partner while still showing "In Progress."
- Closed as won't-do rather than delivering new capability.

Treating all of these alike as "valuable completed work" or "development cycle time" warps the numbers.

### 2.4. Data Quality Can Differ Across Teams

Suppose the maintenance team logs full state history on every bug, while a feature team logs start dates on only half its PBIs. Merging both teams and comparing averages can accidentally **reward the team with poorer logging**.

Before comparing, check **completeness and entry habits per group**. Sometimes the best first action is **fixing data capture** rather than publishing leaderboards.

## 3. Metric Contract: Define Measurements Before Viewing Results

A **metric contract** is a pragmatic agreement ensuring everyone understands what question a measurement answers, how data is sourced and transformed, where its limits sit, and when to revise it. It is **not a mandatory Scrum, Kanban, or XP artifact**; it prevents arguments born of vague definitions.

### 3.1. Sample Metric Contract Template

~~~text
METRIC NAME:
  [Example: Cycle time of Done PBIs]

QUESTION / DECISION:
  [Which risk / goal is supported?]

OBSERVATION UNIT:
  [PBI, bug, incident, request, user cohort...]

POPULATION:
  [Which teams, workflows, item types count]

START:
  [Start event + workflow boundary]

END:
  [Done event + quality conditions]

TIME AND UNITS:
  [UTC, display timezone, calendar/working days, hours]

WINDOW:
  [Which week/cycle/cohort, data cutoff timing]

NUMERATOR / DENOMINATOR:
  [If a ratio; state explicitly even when obvious]

EXCLUSIONS:
  [Canceled, duplicate, test data, outliers... and rationale]

DUPLICATES / REOPEN / MISSING:
  [Deduplication policy, reopenings, null handling]

DATA SOURCES / LINEAGE:
  [Issue history, CI, product analytics, query version]

COMPARISON SEGMENTS:
  [Work type, size band, service, channel, audience]

LIMITATIONS AND ASSUMPTIONS:
  [What the metric does not reveal]

GUARDRAILS:
  [DoD, safety, quality, integrity, workload]

OWNER / REVIEW MILESTONE:
  [Who maintains definition; when to bump version]
~~~

You do not need 20 fields on every minor note; yet for metrics guiding **org changes, priorities, or date forecasts**, definitional clarity pays off heavily.

### 3.2. Sample Contract: Throughput

**Question:** In one week, how many **work items genuinely reached the agreed completion point**?

**Example rules:**

- Subject: PBIs and bugs in the same development workflow, reported separately by type.
- Done point: when matching workflow/DoD criteria pass; `Code Complete` does not count as Done.
- One stable-ID item counts once upon crossing Done per policy; if reopened, log separately and adjust under published rules.
- Canceled or duplicate items do not count as completed capability; track in a separate stream when useful.
- Window: calendar week in agreed timezone; freeze data after defined ingestion lag.
- Never use **PBI-count throughput** to compare individual productivity or teams with different PBI slicing.

A throughput chart works only when these remain steady or differences are disclosed.

### 3.3. Sample Contract: Cycle Time

**Question:** For Done items in this workflow, how long from true start to completion?

**Example rules:**

- Start = enters first WIP stage of workflow.
- End = meets Done under quality policy.
- Measure **elapsed calendar time** timestamp-to-timestamp; waiting, blocked, and verification time inside workflow remain included.
- Compute on items finished within the analysis window, while **inspecting work item age of open items** to prevent survivorship bias.
- Explicit reopen policy: e.g., preserve initial start and final Done when the same item hadn't truly finished; keep history for analysis.
- Report distributions, medians, and suitable percentiles; never average alone.
- If start/end or DoD changes, **do not splice series as though unchanged**.

### 3.4. Sample Contract: First-Lesson Start Rate

**Question:** How many eligible learners successfully start learning after completing enrollment?

A hypothetical definition:

\[
\text{First-lesson rate}
=
\frac{\text{Eligible learners entering first lesson within 24 hours}}
{\text{Eligible learners completing enrollment in cohort}}
\times100\%
\]

Clarify further:

- What defines "eligible"? Free/paid courses, suspended accounts?
- Does a learner enrolling in multiple courses count by **person**, **order**, or **enrollment**?
- 24 hours is an illustrative business choice, **not an Agile standard**.
- If tracking events drop, can behavior be confirmed from another trusted source?
- Have learners enrolled near period end had a full 24 hours to observe?
- Inconvenient groups must not be dropped arbitrarily after peeking at numbers.

### 3.5. Versioning When Definitions Change

Suppose from Sprint 8 a team shifts Done from "code merged" to "Increment meets DoD." The two series no longer measure the same event.

An honest report annotates:

~~~text
CycleTime.v1:
  Start = In Progress
  Done = Code Merged
  Applied until date D1

CycleTime.v2:
  Start = Development started
  Done = Integrated + DoD achieved
  Applied from date D2

COMPARISON:
  Do not auto-compute % improvement across D1/D2.
  If needed, recompute history from raw events under one definition,
  or compare strictly within each version.
~~~

If raw history cannot be recomputed, **mark the series break** rather than stitching fake continuity.

## 4. Four Kanban Flow Metrics and Common Distortions

The Kanban Guide lists four minimum flow metrics: **WIP**, **Throughput**, **Work Item Age**, and **Cycle Time**. They complement each other; picking just one ignores the rest of the system.

### 4.1. WIP — Started Yet Unfinished

**Work in Progress (WIP)** is the count of started unfinished items inside workflow boundaries. Example at cutoff:

~~~text
Development: 3
Verification: 2
Blocked (still a started item): 1
Total WIP: 6
~~~

This holds only when **Blocked** is a distinct state outside the two columns above. If blocked items already sit inside Development or Verification, adding them again **double counts**.

**Common distortions:**

- Moving blocked items to another board to "cut" WIP while still unfinished.
- Counting unstarted Ready items inside WIP without clarifying boundaries.
- Counting both parent and subtasks concurrently.
- Snapshotting only Friday evening, missing big mid-week swings.
- Comparing WIP across teams with different workflows and claiming lower WIP wins.

**Check:** start/end definitions, blocked states, unique IDs, snapshot timestamps, and counted objects.

### 4.2. Throughput — Items Finished Per Interval

Example: a week finishes 12 PBIs and 8 bugs:

\[
\text{Total throughput}=12+8=20\ \text{items/week}
\]

Yet if last week counted 30 subtasks and this week counts only PBIs, comparing **30 vs. 20** mixes unequal units. Nor does finished PBI count equal delivered user capabilities, since one PBI may be an unintegrated UI slice or config edit.

**Check:** item types, Done policy, duplicates/reopenings, time windows, work mix, and slicing.

### 4.3. Work Item Age — How Long Unfinished Items Sat in WIP

**Work item age** measures elapsed time from an item's **start** to the **present moment** while still unfinished.

Example: an item started 12 days ago and still awaits integration:

\[
\text{Age} = 12\ \text{calendar days}
\]

It has no final cycle time yet because it is not Done. Reporting only completed items as "average cycle time 4 days" keeps the 12-day item **completely invisible**.

**Check:** snapshot date, open vs. Done status, start boundary, how wait time counts, and whether SLE fits the item type.

### 4.4. Cycle Time — Distribution of Done Items

Suppose 10 fairly comparable items have verified calendar-day cycle times, sorted ascending:

~~~text
2, 3, 3, 4, 5, 5, 7, 8, 13, 21
~~~

Summary stats:

- **Median:** \((5+5)/2=5\) days.
- **Mean:** \(71/10=7{,}1\) days.
- **Illustrative nearest-rank 85th percentile:** position \(\lceil0{,}85\times10\rceil=9\), value **13 days**.
- **Observed range:** 2 to 21 days.

**No single percentile formula governs every tool.** On small samples, interpolation methods produce different results. State **percentile method**, sample size, and context; never promise "85% of all future items will finish within 13 days" solely from a 10-item sample like this.

### 4.5. Reading Cycle Time and Work Item Age Together

Suppose four items Done this week had cycle times **2, 3, 4, 7 days**; median is:

\[
\frac{3+4}{2}=3{,}5\text{ days}
\]

Yet two open items have ages **14 and 18 days**. Without putting them on the table:

> "Completed items this week had a median of 3.5 days, **while two open items sit at 14 and 18 days old**; there is not yet enough basis to conclude the whole workflow got faster."

This illustrates **survivorship bias/censoring**: Done items may skew toward easy work while hard items linger in WIP. Never assign imaginary cycle times to unfinished items; **report age/blocked status and use proper censoring methods** when forecasting deeply.

### 4.6. Service Level Expectation (SLE)

In Kanban, an **SLE** is an expectation of workflow duration combining **duration and probability**. Example:

> "For small items in this workflow, based on sufficiently representative history, we expect roughly **85%** of items to finish within **10 calendar days** after starting."

This is a **policy example**, not a universal rule. An SLE omitting probability or phrasing only "10-day commitment" hides uncertainty. Whenever slicing, work types, or Done change, **revisit the SLE**.

Never use SLE to pressure Developers into lowering DoD or closing items before testing.

### 4.7. Lead Time Is Easily Misaligned Across Definitions

Many teams measure **lead time** from user/customer request arrival until capability delivery. Another team uses "lead time" from commit to production per DevOps. Specify clearly:

~~~text
LeadTime.Product:
  start = request accepted into system
  end   = capability provided per policy

LeadTime.Change:
  start = code change enters pipeline
  end   = change deployed within published scope
~~~

Never lump both under one unlabeled "lead time."

## 5. Auditing Time and State History Before Calculating

Time fields frequently mislead because tools display dates that look obvious yet hide differing timezones, stages, and state habits.

### 5.1. Timezones and Local Time

Example:

~~~text
Started: 2026-05-04 23:00 UTC
Done:    2026-05-05 01:00 UTC
Cycle:   2 hours
~~~

Converted to Vietnam time (UTC+07:00), both events occur at **06:00** and **08:00 on 05/05**, still **2 hours** apart. Counting raw calendar-date strings without timezone conversion can falsely report spanning two days or one day inconsistently.

**Checks:**

- Store or normalize timestamps with explicit timezones.
- Compute durations using **instants** or offset-aware timestamps.
- When bucketing by "day," state the operational timezone.
- Never confuse `2026-05-04` (date-only) with hour-accurate timestamps.
- Watch daylight saving rules for global teams; Vietnam has no DST, though global tools may.

### 5.2. Calendar Days vs. Working Days

An item started Friday 16:00 and Done Monday 10:00 has:

- **Calendar duration:** 66 hours (assuming no DST transition).
- **Working-hours duration:** depends on team schedule, holidays, and work hours—potentially very different.

So "cycle time 3 days" must answer:

- Are weekends and holidays included?
- Is waiting/blocked time included?
- Do shift workers or on-call staff follow different calendars?

In Kanban flow tracking, **elapsed calendar time** keeps waiting visible. If measuring **working time** separately, name and disclose it rather than treating it as equivalent to differently defined cycle times.

### 5.3. Transition History Instead of Current Status Alone

A row showing only `status = Done` hides:

- Which stages the item traversed?
- When did it genuinely start?
- Was it reopened?
- How long was it blocked?
- Which DoD version governed it?

Store/query **event history** or derived tables built consistently from history, especially for cycle time and blocked time. If a tool keeps only final snapshots, disclose which analyses cannot be run reliably.

### 5.4. Reopenings and Double Counting

Suppose:

~~~text
Day 01: Started
Day 03: Done
Day 04: Reopened for missing tests
Day 08: Genuinely Done per DoD
~~~

Counting two Done events as two completed items inflates throughput. Using day 03 as end drops rework time. One policy is **counting an item Done only at its final confirmed completion** in the lifecycle, tracking bounces via a separate rework metric. What matters is **a published, consistent policy**, especially when reopenings arrive after reporting cutoffs.

### 5.5. Canceled, Split, Merged, and Parent-Child Items

During Product Backlog refinement, big items split into slices. When using parent-child links:

- Never count **both parent and all children** in throughput if they represent the same value delivery.
- Never count canceled as "Done" in software-delivery terms if it merely dropped a request.
- When merging items, reconcile sources to prevent double counting.
- When slicing habits change, never compare raw counts without flagging the granularity break.

Notably, **higher throughput from slicing smaller** is not automatically cheating: smaller slices can be genuine progress toward early feedback. Still, conclude **"the system finished more smaller items,"** rather than jumping to **"productivity rose proportionally."**

## 6. Comparability Conditions: Two Numbers Must Describe the Same Phenomenon

In before–after reports, ask not only **"which number is bigger?"** but **"do both numbers measure the exact same thing under sufficiently similar conditions?"**

### 6.1. Twelve Conditions to Verify

| Condition | Question before comparing | Consequence if ignored |
|---|---|---|
| **1. Same measured object** | Both PBIs, bugs, or tasks? | Comparing PBIs against subtasks |
| **2. Same workflow boundaries** | Do Start/Done mean the same thing? | Cycle time drops merely by excluding waits |
| **3. Same DoD/quality** | Same verification criteria for Done? | Done tickets rise while testing gets deferred |
| **4. Same time unit** | Hours, calendar days, or working days? | Wrong verdicts from unit swaps |
| **5. Same window length** | 4 weeks vs. 4 weeks, or Sprint vs. month? | Throughput rises simply from longer window |
| **6. Same data completeness** | Similar missing timestamp/event rates? | Team with missing logs looks "faster" |
| **7. Same work-type mix** | Similar shares of bugs, features, spikes, incidents? | Easier batch later gets praised as improvement |
| **8. Same item slicing** | Did item size/granularity shift? | More small tickets mistaken for higher productivity |
| **9. Same capacity conditions** | Did staffing, skills, environments, tools, or dependencies shift? | Crediting one practice for unrelated gains |
| **10. Same seasonality/load** | Term starts, campaigns, or major outages present? | Comparing peak week to quiet week |
| **11. Same population/cohort** | New vs. old users, web vs. mobile, free vs. paid changed? | Conversion shifted by user mix, not feature |
| **12. Same data maturity** | Late events, still-open items, immature follow-up windows? | Latest period looks artificially worse/better |

Conditions do not have to be **100% identical** to compare. What matters is **knowing differences, analyzing impacts, or bounding conclusions**. If team size doubled from four to eight, total throughput may rise without proving each individual got faster.

### 6.2. Comparing Calendar Weeks With Sprints

Team A runs two-week Sprints; Team B runs continuous Kanban.

- Team A reports **40 items/Sprint**.
- Team B reports **24 items/week**.

Never compare 40 against 24 directly. If two weeks are comparable, Team A averages roughly **20 items/week**. Even then, **item definitions, DoD, work mix, and load** may still differ. Matching units is **necessary, not sufficient**.

### 6.3. Do Not Compare Story Point Velocity Across Teams

Team A reports 50 story points/Sprint; Team B reports 30 points/Sprint. Story points are **relative internal** estimates calibrated to each team's history. **50 > 30 never proves Team A is more productive.**

Even inside one team, changing scales or slicing habits alters velocity without changing user value.

**Use velocity in context:** help one team forecast scope from relatively steady history with stated uncertainty; never use it for individual rewards/penalties or cross-team comparisons.

### 6.4. Ratios Need Consistent Denominators

Suppose two Sprints show:

| | Prior Sprint | Later Sprint |
|---|---:|---:|
| Valid payment attempts | 500 | 1,000 |
| Successful payments | 450 | 850 |
| Success rate | 90% | 85% |

Successful transactions climbed from 450 to 850, yet **success rate dropped** from 90% to 85%. Looking only at raw successes misses the drop.

Conversely, if the later period brought more newcomers, different channels, or harder transactions, the rate drop still does not prove **code got worse**. Segment by conditions.

### 6.5. Immature Cohorts Without Enough Observation Time

A team measures "share of learners entering the first lesson within 24 hours of enrollment." Friday 17:00 cutoff includes someone enrolled at 16:58 in the denominator. They had **2 minutes**, not 24 hours.

Mitigation:

- Include in evaluation cohorts **only records with a full 24-hour window** from eligibility.
- Or apply appropriate time-to-event/censoring methods.
- Disclose **cutoff timestamps and ingestion lags**, avoiding comparing immature cohorts against mature ones.

Exclude immature records under a **predefined, consistent rule**, never after peeking at results.

### 6.6. Comparing Volume by Value Rather Than Ticket Count

Suppose:

~~~text
Before:
  1 user story = UI + API + DB + tests + DoD
  8 stories Done -> 8 verified integrated behaviors

After:
  One behavior split into 4 UI/API/DB/Test tickets
  24 tickets Done -> may cover only 6 behaviors
~~~

Counting only tickets claims throughput tripled from 8 to 24 **across incompatible units**. Meanwhile, if the team truly delivered six smaller slices earning faster feedback, that may still improve **flow and feedback**. Track both **item flow** and **Increments/outcomes** rather than forcing one number to answer everything.

## 7. Simpson's Paradox: When Aggregate Trends Reverse Subgroup Trends

A very common mistake is reading **aggregate rates** while ignoring shifts in **subgroup composition**.

### 7.1. Example: Two Enrollment Request Types

Suppose a team tracks valid completion rates for:

- **Simple requests:** free-course enrollment with few steps.
- **Complex requests:** paid-course checkout via partner and permission checks.

Hypothetical figures:

| Period | Request type | Successes | Total eligible | Rate |
|---|---|---:|---:|---:|
| **Before** | Simple | 90 | 100 | 90% |
| **Before** | Complex | 20 | 100 | 20% |
| **After** | Simple | 19 | 20 | 95% |
| **After** | Complex | 45 | 180 | 25% |

Inside **each subgroup**, rates rose:

- Simple: **90% → 95%**.
- Complex: **20% → 25%**.

Yet overall totals are:

\[
\text{Before}=\frac{90+20}{100+100}=\frac{110}{200}=55\%
\]

\[
\text{After}=\frac{19+45}{20+180}=\frac{64}{200}=32\%
\]

Overall rate **fell from 55% to 32%**, even though both subgroups improved. The reason is the later period held **far more complex requests**—180/200 vs. 100/200.

This illustrates **Simpson's paradox**: aggregate trends can diverge from or reverse subgroup trends when group weights shift.

### 7.2. Which Conclusions Hold?

**Supported by the hypothetical data:**

> "Success rates rose inside each defined subgroup, while the overall rate fell because request mix shifted heavily toward harder requests."

**Unsupported:**

> "Code is definitely better in all cases regardless of users, time, or load."

> "The product definitely degraded because the overall rate dropped."

To infer quality, also inspect:

- Did each subgroup keep the **exact same success bar** across both periods?
- Did the later period see new users, different devices, or different partners?
- The later simple sample is only **20**, making 95% sensitive to a couple of cases.
- Are events missing or duplicated in the complex group?
- Did concurrent incidents or product changes occur?

### 7.3. Illustrative Mix Standardization

To compare under an **illustrative fixed 50% simple / 50% complex mix**, compute:

\[
R_{\text{before, standardized}}=0{,}5\times90\%+0{,}5\times20\%=55\%
\]

\[
R_{\text{after, standardized}}=0{,}5\times95\%+0{,}5\times25\%=60\%
\]

Holding weights 50/50 lifts the rate **55% → 60%**. This is **illustrative standardization to isolate mix shifts**, not a claim about real-world populations. Weights must reflect target populations upfront, never tuned to flatter reports.

### 7.4. Applying Simpson's Insight to Agile Flow Metrics

Conversion is not the only place this hits. For example:

- Cycle time inside **small bugs** and **integration features** both improved.
- Yet integration features surged as a share of work later.
- Overall cycle time can rise due to harder item mix.

Therefore, before judging a Kanban policy or team capability:

1. Segment items by **flow, work type, and comparability**.
2. Read both **aggregate** and **subgroup** views.
3. Show mix shares over time.
4. Use fixed-weight standardization with disclosed assumptions if needed.
5. Avoid slicing into tiny subgroups where samples lose reliability.

## 8. Selection Bias, Survivorship Bias, and Subtle Distortions

### 8.1. Selecting Only Done Items

A team boasts 3-day average cycle time from 15 easy Done items while 5 critical blocked items sit at 20–30 days.

Viewing only Done items introduces **survivorship bias**: hard unfinished items vanish from the table. **Fix:** pair with work item age, WIP/blocked metrics, and open-item distributions; state limits whenever reporting Done-only cycle time.

### 8.2. Sampling Only Users Who Succeeded

A satisfaction survey reaches only learners who entered the first lesson. Learners blocked by payment errors who abandoned drop out of the sample. Scores look high among **survivors who cleared the hurdle**, failing to represent everyone starting enrollment.

**Fix:** state target population, non-respondents, funnel drop-offs, and reach into errored groups.

### 8.3. Tool Changes Shifting "Defect Counts"

After adding monitoring, the team catches more bugs. You cannot automatically claim quality degraded; part reflects **better detection**.

Conversely, disabling checks or making bug filing harder shrinks logged defects without improving quality.

**Fix:** annotate detection changes, track severity and user impact, never game bug KPIs by suppressing signals.

### 8.4. Convenience Samples and Skewed Feedback

Surveying only opt-in beta learners on new devices and fast fiber never generalizes to learners on older phones and weak connections.

**Fix:** separate exploratory feedback from statistical representativeness, state subjects and conditions, and expand sampling when decisions require it.

### 8.5. Late-Arriving Data and Quietly Rewriting History

An analytics pipeline logs an event on day 10 that arrives day 12. Dashboards grouping by ingestion timestamp assign it to the wrong period.

Moreover, reopening a PBI post-cutoff shifts past Done views. Decide:

- Use **event time** or **ingestion time**?
- Is there a **data cutoff** locking reports?
- Allow **restatements** of prior periods or freeze and log adjustments separately?
- When numbers change, who gets notified and which version governs decisions?

No single rule fits all; what matters is **consistency and traceability**.

## 9. Random Noise, Sample Size, and Inference Limits

Teams often watch one Sprint and declare "the new process cut cycle time by 20%." Yet Agile metrics fluctuate with item types, people, environments, queues, load, and chance. Separate **meaningful signals** from normal noise.

### 9.1. Small Samples Are Very Sensitive

Suppose a trial has just **10 pilot users**, of whom 9 finish the task:

\[
\text{Completion}=9/10=90\%
\]

If just **one person** fails, the rate becomes:

\[
8/10=80\%
\]

A **10-percentage-point** swing comes from one single observation. Concluding future users will hit 90% exaggerates certainty. Weigh sample size, sampling method, tracking quality, usage conditions, and effect size.

### 9.2. Multi-Period Trends Beat Single Points

Weekly throughput example:

~~~text
Week:        W1 W2 W3 W4 W5 W6 W7 W8
Throughput:   9 13 11  8 12 10 14  9
~~~

From W4 to W5 is 8 → 12, a 50% one-week jump, yet the longer series fluctuates normally between 8 and 14 items/week. **One jump does not prove sustainable system improvement.**

Teams can use run charts, control charts when conditions hold, compare distributions, and observe enough periods—annotating policy, DoD, tool, or item-mix changes.

### 9.3. Uncertainty Intervals and Percentiles

When reporting completion rates or cycle time quantiles, consider:

- Sample size and observation span.
- Distribution/period-to-period spread.
- Confidence intervals or bootstrap if data assumptions hold.
- Item/cohort segmentation.
- Dependence across observations (e.g., one user retrying multiple times).

**You do not need confidence intervals at every stand-up.** Yet for high-stakes decisions, avoid presenting fragile estimates as exact truth.

### 9.4. Checking Many Metrics Raises Cherry-Picking Risk

Watching 40 dashboard KPIs guarantees some will spike **purely by chance**. Picking the best-looking number afterward to prove a practice worked is **cherry-picking**.

**Mitigation:** pre-specify a few primary metrics and guardrails tied to hypotheses; report unfavorable signals alongside favorable ones.

### 9.5. Seasonality and Unusual Events

Online learning platforms face:

- **Term-start peaks:** surging enrollments and payment edge cases.
- **Marketing campaigns:** influx of new users behaving differently from regulars.
- **Holiday weeks:** team capacity, partners, and response schedules shift.
- **Partner outages:** cycle time, availability, and urgent tickets spike.
- **Major releases/migrations:** work deviates from normal cycles.

When comparing before–after, log these events and match seasons/work types/conditions where possible. Never assume every week represents every other week.

## 10. Correlation, Causality, and Improvement Experiments

A metric shifting **after** adopting a new practice does not prove it shifted **because of** that practice.

### 10.1. Concurrent Changes Frequently Overlooked

Suppose in one month a team:

- Applies WIP limits.
- Upgrades CI to cut build waits.
- Adds a senior Developer.
- Drops a flaky external API dependency.
- Shifts from big integration features to small content edits.

Cycle time falls. **WIP limits may have helped**, yet raw before–after data cannot isolate each factor's share.

**Measured conclusion:** "The team changed multiple factors and observed cycle time drop; inspect work types, WIP, CI latency, and dependencies before crediting any single mechanism."

### 10.2. Three Levels of Conclusion to Use

| Level | Example phrasing | Required evidence |
|---|---|---|
| **Descriptive** | "Median cycle time of Done items dropped from 8 to 6 days under current definitions." | Audited data, accurate calculation |
| **Conditional comparison** | "Comparable PBIs saw lower median cycle time over three post-change periods with no observed quality drop." | Same definition, segmentation, enough periods, guardrails |
| **Causal inference** | "Lowering WIP contributed to shorter cycle time." | Impact-testing design ruling out alternative explanations |

Not every retrospective needs academic-grade causal proof, yet **calibrate claims to certainty** to avoid misguided decisions.

### 10.3. Controlled Trials When Feasible

Where product and safety permit, teams can run:

- **A/B testing** on user experiences with proper assignment and pre-defined metrics.
- **Cohort rollouts** to inspect feedback while limiting blast radius.
- **Policy trials** inside sufficiently independent service flows, using matched comparison groups if available.
- **Interrupted time series** or annotated run charts marking change events.

Stay alert to pitfalls:

- Teams and users may spill over, breaking independence.
- Short windows and tiny samples prove little.
- Never A/B test withholding security fixes from real users just for numbers.
- Swapping metrics after seeing results biases conclusions.
- Trials cannot fix broken source data.

### 10.4. Learning Without Controls Requires Humility

Small teams often cannot run A/B tests or keep control groups. They can still:

1. State a specific **hypothesis** upfront.
2. Pick a few primary signals and guardrails.
3. Log baselines under consistent definitions.
4. Apply changes in a small scope.
5. Observe enough comparable periods.
6. Hunt for alternative explanations.
7. Decide keep/revise/stop while disclosing uncertainty.

This is **evidence-informed learning**, not ironclad proof.

## 11. Never Trade Quality and Outcomes for Pretty Flow Numbers

If the goal is reliable, useful software, a flow gain counts only when **other critical criteria stay healthy**.

### 11.1. Balanced Metric Set

| Group | Candidate signals | Question |
|---|---|---|
| **Flow** | WIP, throughput, work item age, cycle time, SLE | How does work reach Done? |
| **Quality** | DoD compliance, regressions, post-release incidents, security checks | Is Done trustworthy and safe? |
| **User outcome** | First-lesson start rate, task errors, support feedback | Does the product solve real problems? |
| **Sustainability** | CI reliability, bug-fix time, urgent load, team strain | Can the team sustain improvement? |
| **Data evidence** | Missing rate, duplicate rate, data freshness, metric version | Is data trustworthy enough to act? |

Never collapse all five into an arbitrary "Agile score 86/100" without validated models. One severe permission breach **cannot be offset** by high throughput.

### 11.2. Guardrails Are Decisive Boundaries

Suppose a team splits stories smaller to cut cycle time, yet:

- Small stories stop at unintegrated UI—failing DoD.
- Ticket count jumps while learners still fail to open lessons—output without outcome.
- Security checks get trimmed for speed—never call that improvement.
- Canceled work counts as Done—throughput loses meaning.

**Guardrails** span DoD, data integrity, security, test quality, release reliability, user permissions, and sustainable pace.

### 11.3. Distinguish Moving Board Cards From Creating Increments

In Scrum, a Product Backlog Item failing the **Definition of Done** does not enter the Increment. A Kanban board may place Done at different service edges, so linking flow counts to Increments requires checking **whether that edge enforces quality bars**.

Not every internal task is a standalone PBI or Increment; keep units clear:

- **Task completion:** technical/activity step finished.
- **PBI completed:** backlog item met chosen bar—in Scrum, DoD to join Increment.
- **Increment/release:** usable product slice meeting standards and release criteria.
- **Outcome:** users achieve real results in actual usage.

Comparing one team's Done tasks to another's Increments **compares apples to oranges**.

## 12. Data Audit Workflow Before Plotting Charts

Flow metric reports come from SQL, notebooks, spreadsheets, or BI tools. Tooling never replaces **definitional discipline and auditing**.

### 12.1. Minimal Analytical Record for a Work Item

An illustrative analytics table might hold:

| Field | Function |
|---|---|
| `item_id` | Stable identifier preventing double counting |
| `work_type` | Bug, feature/PBI, incident, spike... |
| `workflow_version` | Active state and boundary version |
| `created_at` | Request creation time; not automatically `started` |
| `started_at` | Timestamp item genuinely entered WIP |
| `done_at` | Timestamp meeting workflow Done bar |
| `status_at_cutoff` | Status at data-freeze timestamp |
| `reopened_count` | Count of reopenings per policy |
| `parent_id` | Split/merge lineage to catch double counting |
| `service_id` | Value stream/service in scope |
| `blocked_flag` or blocked events | Blocker/aging state info |
| `data_version` | Source and analytics build version |

When sourced from event logs, derive this table via **deterministic history rules** rather than arbitrary timestamps.

### 12.2. Small Dataset to Spot Errors

Suppose a dashboard pulls these records at an agreed `cutoff`:

| ID | Type | Started | Done | Status | Notes |
|---|---|---|---|---|---|
| F-01 | Feature | Day 01 | Day 04 | Done | Met DoD |
| F-02 | Feature | Day 02 | Day 05 | Done | Met DoD |
| F-03 | Feature | Day 03 | — | Blocked | Still in WIP |
| F-04 | Feature | — | Day 06 | Done | Missing start |
| F-04 | Feature | — | Day 06 | Done | Duplicate row |
| F-05 | Feature | Day 07 | Day 06 | Done | Invalid order |
| B-01 | Bug | Day 04 | Day 05 | Canceled | Not functional Done |

Before computing:

- **F-04** lacks valid cycle time (missing start and duplicated).
- **F-05** needs timestamp/timezone audit; never include negative durations.
- **F-03** belongs in WIP and work item age.
- **B-01** must not inflate functional throughput if canceled.
- **F-01/F-02** count once date boundaries and DoD are confirmed.

**Never delete all "bad" rows blindly and report prettier averages.** Check which work types hold missing timestamps, because if complex items lack starts, remaining averages bias low.

### 12.3. Simple Automated Data Checks

Illustrative SQL against an analytical table `work_item_fact`:

~~~sql
-- 1. Check duplicate IDs in a table expecting one row per item.
SELECT item_id, COUNT(*) AS n
FROM work_item_fact
GROUP BY item_id
HAVING COUNT(*) > 1;

-- 2. Find Done items missing timestamps needed for cycle time.
SELECT item_id, work_type, started_at, done_at
FROM work_item_fact
WHERE status_at_cutoff = 'Done'
  AND (started_at IS NULL OR done_at IS NULL);

-- 3. Find inverted durations.
SELECT item_id, started_at, done_at
FROM work_item_fact
WHERE started_at IS NOT NULL
  AND done_at IS NOT NULL
  AND done_at < started_at;

-- 4. Check missing work_type across workflows.
SELECT workflow_version, work_type, COUNT(*) AS n
FROM work_item_fact
GROUP BY workflow_version, work_type
ORDER BY workflow_version, work_type;
~~~

**Note:** this illustrative SQL teaches data checks; table/column names are hypothetical and not plug-and-play for every tool. If a table holds multiple events per item, query 1 alone doesn't prove error—build a **one-row-per-item-at-cutoff** view or query events with appropriate keys.

### 12.4. Reconciling Disparate Data Sources

Never assume `Done` in an issue tracker equals:

- Pull request merged.
- CI checks passed.
- Increment meets Definition of Done.
- Feature deployed.
- Users hold access.

Different events mark **different milestones**. A reconciliation check might look like:

~~~text
ITEM F-21:
  Ticket: Done 2026-05-07
  Pull Request: Merged 2026-05-06
  CI: Integration test fail 2026-05-07
  DoD evidence: incomplete
  Release: none

CONCLUSION:
  Do not treat ticket Done as a DoD-compliant Increment.
  Check workflow rules and correct/annotate.
~~~

Not every PBI must ship standalone right after DoD; in Scrum, Increments can meet DoD before release. Keep **Done**, **released**, and **outcome** distinct per measurement goal.

### 12.5. Late-Arriving Events vs. Retroactive Corrections

An ETL pipeline may receive last week's events after report cutoff. Teams choose:

- **As-of cutoff figures:** report state known at cutoff, keeping immutable snapshots for auditability.
- **Restated figures:** recompute history once late events arrive, bumping version and explaining deltas.

Either policy works; what is wrong is **silently altering past numbers** to retroactively justify earlier decisions.

### 12.6. Testing the Metric Pipeline Itself

Illustrative pipeline tests:

~~~text
TEST-A:
  Given item Started then Done
  Then throughput = 1, cycle time = Done - Started

TEST-B:
  Given item Started then Blocked and not Done
  Then throughput = 0, WIP includes item, Age keeps climbing

TEST-C:
  Given duplicate Done event with identical event_id
  Then throughput increments only once

TEST-D:
  Given item Done then Reopened for missing DoD
  Then rework and final Done policy apply consistently

TEST-E:
  Given completed_at < started_at
  Then record flagged for audit, no negative duration computed

TEST-F:
  Given workflow_version changed start/end
  Then report separates metric versions, never splices series
~~~

**Measurement pipeline quality** needs testing too. Automated dashboards powered by buggy SQL merely broadcast distorted decisions at high speed.

## 13. End-to-End Scenario: "Throughput Up 50%" in Course Enrollment

> **All figures, item names, and events below are hypothetical for learning**, not actual operational records or benchmarks for Scrum/Kanban teams.

A course-enrollment team runs two-week Scrum Sprints plus Kanban WIP practices. They use TDD/CI for authorization logic aiming for safe enrollment, payment, and first-lesson access.

After an improvement drive, the dashboard displays:

<table>
<tr><th>Reported metric</th><th>4 weeks before</th><th>4 weeks after</th></tr>
<tr><td>Done tickets</td><td>96</td><td>144</td></tr>
<tr><td>Average throughput</td><td>24/week</td><td>36/week</td></tr>
<tr><td>Median cycle time (reported)</td><td>8 days</td><td>5 days</td></tr>
<tr><td>Test count</td><td>800</td><td>1,100</td></tr>
</table>

Leadership reads this as "50% more throughput, 37.5% faster cycle time, plus 300 tests." The team audits the underlying conditions.

### 13.1. Finding 1 — Incompatible Done Definitions

Before change:

~~~text
Done = Integrated + verified + meets DoD.
~~~

After change, several cards ran:

~~~text
Development -> Code Complete (= Done on dashboard)
            -> Waiting Verification -> Actual Done
~~~

Waiting for Verification **vanished from reported cycle time** before items met DoD. Higher Done ticket counts no longer equaled completed Increments.

**Action:** never patch the story by claiming "quality rose later"; align the End boundary first and recompute history from raw events if possible.

### 13.2. Finding 2 — Counting Units Changed

Before improvement, PBIs bundled UI, API, DB, and tests into one item; afterward, subtasks entered throughput individually.

Example inventory reconciliation:

| | Before | After |
|---|---:|---:|
| Done tickets on dashboard | 96 | 144 |
| Confirmed **comparable PBI/bug units** | 64 | 70 |
| Other tickets (subtasks, tasks, other states) | 32 | 74 |
| PBIs actually meeting DoD in period (hypothetical) | 18 | 20 |

**Note:** rows are not parallel mutually exclusive partitions across every tool; the table illustrates **unit reconciliation** to avoid counting sub-tasks as full standalone deliveries. Done PBIs moving **18 → 20** may reflect real gain, yet **never proves 50% higher productivity**.

### 13.3. Finding 3 — Hard Unfinished Items Omitted From Cycle Time

The later period shows:

- Many tiny items Done quickly.
- Three partner-integration items blocked at work item ages **16, 21, and 25 days**.

Median cycle time of Done items dropped while users still waited on core capabilities. Reporting 5 days without age paints **a picture missing the hard tail**.

**Action:** add work item age/blocked views for open items, segmented by risk, size, and product goal.

### 13.4. Finding 4 — Work Mix and Capacity Shifted

Earlier period featured payment-gateway integrations and permission model changes; later period featured UI fixes, notifications, and minor bugs. Easy-to-finish items grew. Simultaneously, CI was upgraded and two new members joined.

**Action:** report by **work type/service/cohort** with sample sizes; log concurrent changes. Do not credit the entire gap to WIP limits.

### 13.5. Finding 5 — Outcomes Are Not Clearly Better

Leadership asks: "With more tickets closed, are learners entering lessons easier?" Product data shows:

| Hypothetical signal | Before | After | Conditions to verify |
|---|---:|---:|---|
| Eligible learners entering first lesson | 88% | 90% | Same cohort, window, and channel definitions? |
| Severe post-release defects confirmed | 2 | 1 | Impact severity, user traffic, and detection? |
| Payment support tickets | 80 | 76 | Transaction volume, ticket tagging, complexity? |
| PENDING status response latency | No SLI yet | Has SLI | Cannot compute % gain without baseline |

Signals can help, yet require **matching denominators and conditions**. Support tickets dipping from 80 to 76 proves little if order volume halved.

### 13.6. A Responsible Post-Audit Report

> **Initial observation:** dashboard ticket throughput rose 24 → 36/week; median cycle time fell 8 → 5 days.
>
> **Data quality audit:** item splitting and Done marks shifted; some tickets logged Done before Verification. Open items sit at ages 16–25 days.
>
> **Reconciled comparison:** PBIs meeting DoD across illustrative periods edged up 18 → 20; insufficient basis to convert into percentage productivity. Work mix and capacity/CI also changed.
>
> **Supported conclusion:** the team reorganized work and several signals improved; we cannot yet claim WIP limits alone drove a 50% delivery gain.
>
> **Next steps:** lock metric contract, strip non-comparable units from throughput, report WIP/age/DoD/outcomes, resolve dependencies, and watch multi-cycle trends.

This report **serves leadership far better than an exciting yet untrustworthy number**, showing what can safely guide decisions and what cannot.

### 13.7. Post-Analysis Improvement Action Table

| Issue | Action | Expected evidence | Guardrail |
|---|---|---|---|
| Inconsistent Done | Align DoD/End boundary and metric version | Zero "Done" tickets before criteria pass | Never lower quality |
| Subtasks mixed in | Tag item type, parent-child; report separately | Compare identical item types | Keep useful sub-task visibility separately |
| Blocked items hidden | Surface WIP and work item age | Aging items addressed sooner | Never exclude blocked from WIP |
| Shifting work mix | Segment bug/feature/integration with sample counts | Reports explain composition | Never pick segments after seeing pretty numbers |
| Weak outcome data | Metric contract for lesson-entry flow | Numerator/denominator, cohorts, lag, source | Never drop errored users unfairly |
| Unclear causality | Log CI, staffing, and workflow edits | Context for gradual assessment | Never overclaim causality |

## 14. An Eight-Step Process From Data to Decision

The steps below form a **pragmatic checklist** for major Agile metric reports, not a mandatory Scrum, Kanban, or XP ceremony.

### Step 1 — State the Decision Before Picking KPIs

Example:

> "Should we keep current WIP limits to cut Verification wait time while preserving DoD-compliant Increments?"

Never start with "make the chart greener."

### Step 2 — Check the Metric Contract and Define Population

Confirm:

- PBIs, bugs, or items from which workflow?
- Where are Start/Done?
- Observation window and timezone?
- Any reopenings/cancellations/subtasks?
- What does the metric inform and what does it hide?

If no metric contract exists, **write a minimal one before comparing**.

### Step 3 — Run Data Quality Checks

Audit:

- Missing, negative, or wrong-timezone timestamps.
- Duplicate IDs/events.
- Invalid statuses or inconsistent Done marks.
- Counts of open, blocked, and late-arriving items.
- Missing-data rates by work type/cohort.
- Sources and query versions.

If missing/wrong data could flip conclusions, **hold strong claims** and state impact.

### Step 4 — Reconcile With Sources and Doers

Sample representative items; trace history, CI/release, DoD, and blocks. Ask the team if tool usage or data-entry habits changed.

**Never substitute personal impressions for data**, yet use them to catch semantic data errors.

### Step 5 — Verify Comparability Conditions

Compare:

- Workflow boundaries, Done bars, and units.
- Window lengths, calendars, and seasonality.
- Work types, sizes, load, and dependencies.
- Staffing, tools, CI/CD, and policies.
- Cohorts, denominators, and data maturity.

Where differences break likeness, **segment, standardize with valid weights, or narrow conclusions**.

### Step 6 — Inspect Distributions, Tails, and Conflicting Signals

Do not stop at means. For flow, report **medians/percentiles (with method), WIP, item age, throughput**; for outcomes, **numerator/denominator, cohorts, reliability**; for quality, **incidents and open risks**.

Make aging items or critical safety flaws visible, never buried under averages.

### Step 7 — State Conclusions Matching Actual Certainty

Template phrasing:

> "Between A and B, for type-X PBIs under metric contract v2, median cycle time of Done items fell from M to N. Both periods shared DoD and start/end marks; however, integration mix and staffing shifted, and K open items exceed SLE. Thus this is a **signal to keep investigating/improving**, not firm proof a single practice caused the drop."

Avoid statistical jargon stuffing; **be candid about what was measured and what remains unknown**.

### Step 8 — Pick One Action and Re-Verification Point

Example:

> "Over three cycles, limit Development WIP to match Verification capacity, preserve DoD, watch blocked item age and completed Increments. Then compare matching work types, quality, and outcomes to keep or adjust."

Metrics earn their keep only by **driving controlled behavior changes and learning**, not filling folders with charts.

## 15. Writing an Auditable Agile Metrics Report

### 15.1. Compact Report Template

~~~text
DECISION QUESTION:
  [Example: Do WIP limits cut blocked waits and lift Done Increments?]

SCOPE / UNIT:
  [Team/service, item type, workflow version]

DEFINITION:
  [Start, Done/DoD, window, timezone, ratios if any]

SOURCES:
  [Issue event history, CI, release, product analytics]

DATA CUT-OFF:
  [Freeze timestamp, late events, restatement rule]

DATA CHECKS:
  Missing:
  Duplicate:
  Invalid timestamps:
  Reopened/canceled:
  Blocked/open age:
  Query/metric version:

COMPARABILITY CONDITIONS:
  [Work mix, item granularity, capacity, seasonality, dependencies]

RESULTS:
  [Tables + distributions + composition + sample counts]

GUARDRAILS:
  [DoD, regressions, security, reliability, outcomes]

SUPPORTED CONCLUSIONS:
  [Descriptive or conditional comparison, certainty level]

CANNOT CONCLUDE:
  [Causality, other groups, future... lacking evidence]

ACTION AND REVIEW POINT:
  [Decision, owner, evaluation event/cycle]
~~~

Not every Daily Scrum needs this template; it fits **retrospectives, operational reviews, system improvements, forecast revisions, or scaling process policies**.

### 15.2. Pre-Share Dashboard Checklist Table

| Check | Example log entry |
|---|---|
| **Metric version** | CycleTime.v2, Done = DoD |
| **Unit** | PBIs/bugs separated, subtasks excluded |
| **Window** | 4 calendar weeks, UTC+07 |
| **Sample size** | N Done items per subgroup |
| **Missing/invalid** | 2 items missing start; verified or excluded with note |
| **Open/blocked** | 5 items in WIP, 2 past age threshold needing look |
| **Reopen/canceled** | Handled per policy, zero double-counted Done |
| **Work mix** | Feature 40%, bug 50%, spike 10%; vs. prior period |
| **Context** | Vendor outage and CI tool change occurred |
| **Guardrails** | DoD unchanged; open security issue not yet scaled |
| **Conclusion** | Describes shift magnitude and limits |

### 15.3. Questions Dashboard Reviewers Should Ask

- If blocked items sit off-board, do numbers still represent the workflow?
- Why choose this window over a longer span?
- Under identical Done criteria across both periods, would the gain survive?
- Looking strictly at integration features, does the trend hold?
- Does any metric reverse direction when segmented by cohort?
- Did user counts or load conditions change?
- Out of total items, how many produced usable Increments?
- If counts rose from catching more bugs, are we punishing better detection?
- Do numbers support the team or pressure ticket manipulation?
- Do decision-makers know what remains unmeasured?

### 15.4. Precision Language Avoiding Misuse

| Avoid saying | Say instead when data fits |
|---|---|
| "Team productivity jumped 50%" | "Done items/week rose 50% under current metric contract; check granularity and DoD" |
| "Cycle time fell, everything is faster" | "Done-item cycle time fell; aging open WIP still needs inspection" |
| "Kanban boosted effectiveness" | "After policy shifts and other changes, flow metrics improved; causes not yet isolated" |
| "99% test pass means 99% quality" | "99% of selected tests passed in specific build/env; other risks unverified" |
| "Enrollment rate improved 10%" | "Rate moved from X to Y under identical numerator/denominator and cohort; check volume and context" |
| "Zero bugs means perfect quality" | "Zero defects logged in this window under current detection channels" |

## 16. Agile Forecasting: History Must Be Comparable Before Projecting the Future

Teams often ask "how many items will we finish in the next four weeks?" or "how long might this item take?" Historical throughput/cycle time can inform **forecasts**, provided you remember **forecasts rely on conditions and historical representativeness**.

### 16.1. Why One Average Is Not a Commitment

Suppose five-week throughput in a relatively steady flow is:

~~~text
3, 5, 4, 4, 6 items/week
~~~

Mean:

\[
\overline{T}=\frac{3+5+4+4+6}{5}=4{,}4\text{ items/week}
\]

With 22 fairly comparable items left and zero new additions:

\[
\frac{22}{4{,}4}=5\text{ weeks}
\]

**Five weeks is a crude average division**, not a 100% promise or probabilistic interval. It ignores:

- Size/complexity differences.
- Blocked items or external dependencies.
- Incidents, leave, and capacity swings.
- New arrivals and priority shifts.
- Changes in DoD, workflow, or slicing.
- Data noise and a tiny five-week sample.

**Check:** for remaining items, do work types and slicing match history? If not, clean division carries zero predictive power.

### 16.2. Probabilistic Forecasts Require Distributions and Assumptions

Teams can run historical throughput simulations (e.g., Monte Carlo) to project **a distribution of finish dates**, not one single date.

Yet simulation cannot repair:

- History mixing inconsistent tasks/parents.
- Shifting WIP limits or Done policies across periods.
- Future backlog full of unsplit epics while history holds tiny bugs.
- A partner sunsetting an API or sharp staffing drops.
- Tiny or cherry-picked historical windows.

Never declare "85% done by date D" without data and model backing that probability. State **historical window, population, sampling method, fixed assumptions, and off-model risks**.

### 16.3. Little's Law Is Conditional, Not Magic

In a stable workflow system meeting conditions, **Little's Law** relates average WIP, throughput rate, and time in system:

\[
L = \lambda W
\]

Where:

- \(L\): average items in system (WIP inside chosen boundary).
- \(\lambda\): average throughput rate in the same system.
- \(W\): average time items spend in the system.

Illustrative steady-system example:

\[
L=12\ \text{items},\quad \lambda=3\ \text{items/day}
\]

\[
W=\frac{12}{3}=4\ \text{days}
\]

Never use this to claim every item takes exactly four days. It relates **long-run averages under fitting assumptions**; reality features spread and wait risks. Furthermore:

- WIP and throughput must share **identical workflow boundaries and comparable item types**.
- Never treat one end-of-day WIP snapshot as a period average without checking bias.
- When backlog/WIP grows unstably, interpret cautiously.
- Never use the equation to force teams to close cards before DoD.

Right math on wrong conditions yields bad forecasts.

### 16.4. Cumulative Flow Diagrams (CFD) and Policy Shifts

**CFDs** visualize item counts across workflow steps over time and expose growing queues. Yet if a team:

- Adds/removes status columns.
- Shifts Ready/Started boundaries.
- Moves blocked items to another workflow.
- Bulk-imports historical items at once.

The chart reshapes from **collection and definition edits**, not workflow gains. Annotate policy shifts on charts and audit raw inputs before inferring.

### 16.5. Responsible Forecasting Habits

A solid forecast answers:

1. **What are we forecasting?** Done items, DoD Increments, or user availability?
2. **Which history was used?** Period, work types, metric version, slicing?
3. **Which conditions must hold?** Capacity, dependencies, WIP, DoD, and scope?
4. **How certain is it?** Ranges or scenarios where grounded?
5. **When does it refresh?** Upon new backlog, data, or environment info?

In Agile, forecasts **support choices and coordination**, never using raw data to pretend everything is guaranteed.

## 17. Twenty Anti-Patterns in Interpreting Agile Metrics

### 17.1. "If It Computes, It Must Be Right"

**Error:** checking only formulas while ignoring missing, duplicate, or shifted-definition data.

**Fix:** audit data quality, lineage, population, and metric contracts before reading outputs.

### 17.2. "Same Metric Name Means Same Definition"

**Error:** comparing cycle time from In Progress → Code Complete against Started → DoD.

**Fix:** publish start/end/DoD, metric versions, and series breaks.

### 17.3. "More Done Tickets Means Higher Productivity"

**Error:** counting subtasks, parents, canceled work, or Code Complete together.

**Fix:** clarify units, deduplicate, track work types and Increments/outcomes; report aligned to goals.

### 17.4. "Drop Blocked Items for Prettier Cycle Time"

**Error:** reporting fast Done items while hiding aging WIP.

**Fix:** display work item age, WIP, and blocked items alongside without swapping populations.

### 17.5. "Missing Timestamp Means Zero Days"

**Error:** converting `NULL` to 0 in averages.

**Fix:** separate missing data, inapplicable cases, and true zero durations; check missingness bias.

### 17.6. "Reopen Counts as Another Done"

**Error:** inflating throughput by closing the same item twice.

**Fix:** trace lifecycles, apply final-Done rules, and track rework separately.

### 17.7. "Board WIP Excludes Blocked Items"

**Error:** shifting blocked items onto hidden boards as if capacity freed up.

**Fix:** started unfinished items stay in workflow WIP; change boundaries only intentionally with versioning.

### 17.8. "Fewer Bugs Means Higher Quality"

**Error:** halting logging or tightening filing bars while claiming improvement.

**Fix:** inspect detection coverage, severity, user impact, and observation windows.

### 17.9. "Team A's Higher Velocity Beats Team B"

**Error:** comparing story points across unrelated scales.

**Fix:** keep velocity for internal team forecasts when helpful; never compare productivity across teams.

### 17.10. "One Good Week Proves the New Process Works"

**Error:** mistaking natural variance for durable improvement.

**Fix:** examine multiple periods, distributions, identical definitions, and anomalies.

### 17.11. "Identical Total Sample Sizes Make Two Periods Comparable"

**Error:** 200 users before/after while simple–complex mix flipped sharply.

**Fix:** check cohorts/work mix and Simpson's paradox risk.

### 17.12. "Rate Rose Because the Product Improved"

**Error:** denominators changed, errored users filtered out, or completion rules loosened.

**Fix:** enforce metric contracts for numerator/denominator, exclusions, and windows.

### 17.13. "CI and Issue-Tracker Data Always Match"

**Error:** equating merged, Done, released, and user outcomes.

**Fix:** define events per source and build reconciliation checks.

### 17.14. "Good Median Means Every Item Is Good"

**Error:** ignoring long tails, outliers, and open items.

**Fix:** report distributions, documented percentiles, age/blocked, and critical-item risks.

### 17.15. "We Ran Little's Law, So Here Is a Guaranteed Date"

**Error:** turning averages and steady-state assumptions into single-date promises.

**Fix:** disclose system conditions, distributions, uncertainty, and refresh schedules.

### 17.16. "Occurred Afterward Means Caused By It"

**Error:** crediting all gains to Kanban/XP/Scrum while CI, capacity, and work mix changed.

**Fix:** log confounders, use valid comparisons/trials, and calibrate causal claims.

### 17.17. "Whichever Metric Looks Prettiest Is Proof"

**Error:** watching dozens of KPIs and spotlighting the biggest gainer.

**Fix:** pre-specify primary metrics and guardrails; report adverse signals too.

### 17.18. "If Numbers Look Bad, Redefine Done"

**Error:** fixing dashboards by moving QA outside the workflow.

**Fix:** uphold transparency and quality; clear real bottlenecks rather than renaming columns.

### 17.19. "Latest Period Data Is Always Complete"

**Error:** declaring conversion dropped because new signups haven't finished their window or events lag.

**Fix:** enforce data cutoffs, maturity windows, late-event handling, and restatement rules.

### 17.20. "Put Every Metric Into Personal KPIs"

**Error:** using throughput, velocity, or bug counts to rank individuals, driving local gaming.

**Fix:** use data for **system improvement and product decisions**, never incentivizing massaged numbers, skipped tests, or dodged hard items.

## 18. Workshop: Critiquing a Dashboard Before Deciding

A 75–90 minute workshop lets the Product Owner, Developers, Scrum Master, data analyst, and testing specialist practice together. This is a **suggested learning activity**, not a mandatory Scrum event.

### 18.1. Context

The team presents:

~~~text
AGILE KPI DASHBOARD
Period A: 20 Done tickets/week, median cycle time 9 days
Period B: 34 Done tickets/week, median cycle time 5 days
Test pass rate: 99%
User completion: 82% -> 86%

CLAIM:
  "Adopting Kanban made the team 70% faster with higher quality."
~~~

The facilitator deals reveal cards sequentially:

- **Card 1:** In Period B, Done shifted from DoD to Code Complete.
- **Card 2:** Several PBIs split into four subtasks, all counted.
- **Card 3:** Six hard items sit blocked over 20 days and are absent from cycle time.
- **Card 4:** Period B ran a user acquisition campaign; free/paid course share shifted.
- **Card 5:** Several failing integration tests were removed from main CI.
- **Card 6:** CI upgrades and a payment-partner swap also happened concurrently.

### 18.2. Workshop Rounds

| Duration | Activity | Output |
|---|---|---|
| **0–10 min** | State leadership's intended decision | One clear measurement question |
| **10–25 min** | Audit metric contract, DoD, units, missing data | List of definition/data flaws |
| **25–40 min** | Segment items, inspect open WIP/age, compare cohorts | Conditional comparison table |
| **40–55 min** | Analyze candidate causes and quality | Alternative explanations / guardrails |
| **55–70 min** | Draft revised report and next decision | Supportable conclusion, uncertainty |
| **70–85 min** | Design trial and re-measurement plan | Hypothesis, owner, check milestone |
| **85–90 min** | Summarize lessons | One concrete data-improvement action |

### 18.3. Roles

**Product Owner:** brings user goals and priority choices; asks whether learners start first lessons better.

**Developers:** clarify start/end edges and Done meaning; explain PBI slicing shifts and CI edits.

**Scrum Master / flow coach:** asks about WIP, blocks, item age, real bottleneck causes, and collaboration.

**Data analyst:** checks denominators, missingness, timestamps, duplicate IDs, work mix, metric versions, and Simpson's risk.

**Testing / operations:** checks quality bars, dropped tests, and user-impacting bugs.

### 18.4. Evaluation Criteria

A strong output:

1. Avoids using ticket throughput to claim personal productivity.
2. Catches the Done shift and separates DoD from Code Complete.
3. Inspects open/blocked items instead of completed ones alone.
4. Reconciles work types and item slicing across both periods.
5. Segments outcomes by appropriate populations/cohorts.
6. Notes possible effects of CI, partner, and other concurrent edits.
7. Protects guardrails on security, quality, and users.
8. Recommends a bounded decision, review milestone, and data-quality fixes.

## 19. Applied Exercises

### Exercise A — Different "Done" Across Two Periods

A team reports:

| | Before | After |
|---|---:|---:|
| Tickets marked Done | 50 | 80 |
| Done definition | Met DoD | Code Complete |
| Items still awaiting Integration/QA | 0 in Done group | 25 in Done group |

**Task:** Can we conclude true throughput rose 60%? Give a better calculation and interpretation.

<details>
<summary>Suggested answer</summary>

You cannot compare 50 and 80 as identical throughput because the Done boundary changed. If 25 of the 80 later tickets missed DoD, **DoD-compliant items** are at most 55 assuming no other conditions fail; verify item-by-item and avoid double counting. If 55 is confirmed complete, 50 → 55 is a 10% gain in verified DoD items—**still not proving 10% higher productivity or value** because granularity, work mix, and capacity may differ. Best is recomputing history under one unified metric contract and disclosing limits.

</details>

### Exercise B — Cycle Time of Done Items vs. Work Item Age

In one week, four comparable Done items had cycle times **2, 3, 4, 7 days**. Two unfinished items have work item ages **14 and 18 days**.

**Task:** Compute the Done median. Can you say "all current work takes a median of 3.5 days"? Write an accurate report.

<details>
<summary>Suggested answer</summary>

The median of Done items is \((3+4)/2=3{,}5\) days. You cannot claim all system items average or median 3.5 days because two open items lack final cycle times and already sit at 14/18 days old. Report: "Median cycle time across the four Done items is 3.5 days; meanwhile two open WIP items are aged 14 and 18 days, requiring blocker and risk review." Inspect throughput, WIP, SLE, and more periods before declaring improvement.

</details>

### Exercise C — Checking Duplicate IDs and Canceled Status

Raw events log:

~~~text
Item A: Started -> Done
Item B: Started -> Done
Item B: Duplicate Done event
Item C: Started -> Canceled
Item D: Started -> Blocked
~~~

**Task:** Under a policy counting genuinely Done items once and excluding canceled, what is throughput? Which items sit in WIP at cutoff given those final states?

<details>
<summary>Suggested answer</summary>

Throughput = **2 items** (A and B). B has two Done events yet is one item; C was canceled so not Done per rule; D is blocked yet still WIP if started and unfinished. If the workflow treats canceled as exited, C leaves WIP under the published boundary, though canceled counts should be tracked separately when helpful. Never count the same work item twice.

</details>

### Exercise D — Missing Data Causing Bias

A team has 40 Done items, 8 missing `started_at`. All 8 missing belong to **partner integrations**, while the 32 complete records are minor bugs.

**Task:** What is the missing rate? Can you drop the 8 items and report average cycle time as representative of the whole team?

<details>
<summary>Suggested answer</summary>

Missing rate is \(8/40\times100\%=20\%\). Do not drop them and generalize to the team: missingness concentrates in typically complex work, leaving the remaining sample biased toward shorter cycle times. Recover start timestamps from event history if possible, report missingness by work type, restrict conclusions strictly to the 32 bugs if needed, and fix logging quality before generalizing.

</details>

### Exercise E — Calendar Days vs. Working Days

An item Started **Friday 16:00** and hit Done **Monday 10:00**, same timezone, zero DST shifts.

**Task:** Compute elapsed calendar time in hours. Why can you not auto-convert to "1.5 working days" without a work calendar?

<details>
<summary>Suggested answer</summary>

Friday 16:00 to Saturday 00:00 is 8 hours, two weekend days are 48 hours, Monday 00:00 to 10:00 is 10 hours; total \(8+48+10=66\) hours = 2.75 24-hour days. "Working days" depend on shift hours, holidays, rotations, and counting rules. For a 09:00–17:00 schedule, holidays or on-call rules change results; never mix calendar time and working time blindly.

</details>

### Exercise F — Aggregate Rate Reversing Subgroup Trends

Suppose:

| | Before success/total | After success/total |
|---|---|---|
| Simple enrollment | 90/100 | 19/20 |
| Complex enrollment | 20/100 | 45/180 |

**Task:** Compute overall before/after rates; what do you conclude when both groups rise yet total falls?

<details>
<summary>Suggested answer</summary>

Simple rose 90% → 95%, complex rose 20% → 25%, yet overall before is \((90+20)/(100+100)=55\%\) and overall after is \((19+45)/(20+180)=32\%\). Mix shifted heavily toward complex requests so overall dropped despite subgroup gains—Simpson's paradox. Report subgroups, composition, and sample counts; neither claim the product definitely worsened solely from totals nor claim everything improved without checking other shifts.

</details>

### Exercise G — Weight Standardization

Using Exercise F's data, suppose the organization evaluates both periods at a standard mix of **50% simple, 50% complex**.

**Task:** Compute standardized before/after rates. Explain why weights must never be chosen after viewing results just to flatter numbers.

<details>
<summary>Suggested answer</summary>

Before \(0{,}5\times90\%+0{,}5\times20\%=55\%\). After \(0{,}5\times95\%+0{,}5\times25\%=60\%\). Under the stated standard weights, rate rose 5 percentage points. Weights must reflect the target population/conditions upfront and be disclosed, never tweaked afterward to craft desired trends. Note the later simple group has only 20 samples and carries uncertainty.

</details>

### Exercise H — Reporting Immature Cohorts

A metric tracks learners opening the first lesson within **24 hours of enrollment**. Today's 17:00 cutoff includes someone enrolled at 16:30 in the denominator as "failed within 24 hours."

**Task:** What error is this and how fix it cleanly?

<details>
<summary>Suggested answer</summary>

This is an **incomplete observation window** error (immature cohort / right censoring). The 16:30 enrollee had only 30 minutes, insufficient to judge 24-hour completion. Include only cohorts past a full 24 hours since start or apply proper time-to-event analysis; publish cutoffs, late events, and consistent exclusions upfront rather than cherry-picking afterward.

</details>

### Exercise I — Forecasting 22 Items From Throughput

Five-week history: **3, 5, 4, 4, 6 items/week**. Backlog holds 22 items.

**Task:** Compute average throughput and rough forecast. List at least four conditions to verify before building a plan on it.

<details>
<summary>Suggested answer</summary>

Mean \((3+5+4+4+6)/5=4{,}4\) items/week; 22/4.4 = **5 weeks** rough average forecast. Verify item types/sizes, granularity, DoD/Done, historical source quality, WIP/blocks, staffing capacity, dependencies, incidents, and whether new items arrive. Never treat five weeks as a promise; inspect distributions and update as evidence emerges.

</details>

### Exercise J — Little's Law and Applicability

A workflow has average WIP **15 items** and average throughput **3 items/day** over a sufficiently steady period.

**Task:** Compute average time implied by Little's Law; explain why it does not prove every item finishes in that exact number of days.

<details>
<summary>Suggested answer</summary>

With \(L=\lambda W\), \(W=L/\lambda=15/3=5\) days. This relates averages under steady-state conditions and consistent boundaries/units. Individual items follow distributions, may wait long, or get blocked. Single WIP snapshots cannot substitute for proper averages; never turn the formula into unconditional delivery dates.

</details>

### Exercise K — Changing Multiple Things Concurrently

After adopting WIP limits, a team also hired staff, upgraded CI, and retired a flaky API integration. Median cycle time fell.

**Task:** Can you claim WIP limits were the sole cause? Draft a measured conclusion and learning plan.

<details>
<summary>Suggested answer</summary>

You cannot credit all gains to WIP limits due to confounders. State: "Median cycle time dropped during a period of multiple concurrent changes; inspect work mix, DoD, WIP, CI, and dependencies to weigh each change's contribution." Lock a metric contract, track multiple periods, segment items, watch guardrails, and trial small comparable policy tweaks without overclaiming causality.

</details>

### Exercise L — Velocity Across Incompatible Scales

Team A finishes **50 story points/Sprint**; Team B finishes **30 story points/Sprint**. Both use Planning Poker calibrated to their own histories.

**Task:** Can we conclude Team A is 67% more productive? Which signals suit improvement decisions better?

<details>
<summary>Suggested answer</summary>

No. Story points lack a shared cross-team unit, so \(50/30\) does not measure cross-team productivity. Inspect product goals, DoD-compliant Increments, risks, quality, outcomes, and flow **inside each system's context**; comparing shared practices still requires aligning workflows, work types, and definitions. Velocity aids a team's internal forecasting while its local scale holds steady.

</details>

### Exercise M — Critiquing a Quality Scorecard

A report lists:

~~~text
Test pass: 99%
Ticket Done: +40%
Cycle time: -25%
Security incident: 1 unresolved data-leak bug
Users cannot access first lesson: still occurring
~~~

A manager wants to average the first three numbers and declare Agile excellence.

**Task:** How do you respond?

<details>
<summary>Suggested answer</summary>

High test pass or throughput cannot offset a critical data risk. Verify and resolve the security incident under proper authority; never treat 99% test pass as 99% quality. Audit metric contracts and Done for ticket/cycle time figures while addressing unmet user outcomes. Report guardrails, risks, and evidence before making release/improvement calls.

</details>

### Exercise N — Writing an Honest Report for Leadership

The organization wants to mandate a new policy across all teams because the pilot team reported rising throughput. You know the pilot team had:

- 4 weeks observed.
- Altered ticket splitting.
- Several open blocked items unfinished.
- Concurrent CI upgrades.
- No reliable outcome data yet.

**Task:** Write a short report covering observations, unknowns, and next steps.

<details>
<summary>Suggested answer</summary>

Reasonable draft:

> "Over four pilot weeks, dashboard ticket throughput rose. However, ticket-splitting habits changed, blocked items remain open, and CI was upgraded concurrently; outcome data is still missing. Thus there is insufficient evidence that the policy boosted real delivery capability, nor grounds for org-wide rollout. Recommend locking metric contract/DoD, monitoring WIP age, quality, and outcomes, comparing matching work types over further cycles, and deciding adjustments or scaling on verified signals."

Reports need not invent missing numbers. Candor about limits is part of decision quality.

</details>

## 20. Self-Assessment Checklist Before Drawing Conclusions From Agile Metrics

Pick **one high-impact conclusion**—e.g., "development cycles got faster," "team can take on more work," "quality improved"—and audit:

### 20.1. Data Quality

1. Are exact **data sources**, refresh timestamps, and query versions known?
2. Are items/events in the population **complete**?
3. Are start/end fields needed for durations missing?
4. Are there inverted timestamps, wrong timezones, or invalid formats?
5. Were Done events duplicated or IDs repeated?
6. Are canceled, duplicate, split, merged, and reopened items separated?
7. Do missing-data rates vary by work type, team, or cohort?
8. Were any `NULL` values silently turned into 0?
9. Do late-arriving events leave the latest period incomplete?
10. Are data cutoffs and restatement policies documented?
11. Were outlier values investigated rather than deleted for prettier charts?
12. Can records be spot-checked against real event history, CI, or releases?

### 20.2. Measurement Definitions

13. Was the supported decision/question stated before picking KPIs?
14. Does the metric contract define observation unit and population?
15. Are Started/Done boundaries explicit and aligned with real workflow?
16. Does Done mean meeting DoD or merely code complete? Stated clearly?
17. Does WIP include started unfinished blocked items?
18. Are cycle time, work item age, throughput, and lead time separated properly?
19. Are ratios explicit on numerator/denominator and exclusions?
20. Are time windows, timezones, and calendar vs. working time disclosed?
21. Do percentiles and stats state calculation methods and sample sizes?
22. Do measures connect to **Increments, quality, or outcomes** beyond task counts?

### 20.3. Comparability Conditions

23. Do both periods share **metric version, Done bar, and item types**?
24. When workflow changed, was history recomputed or a series break marked?
25. Did ticket/story splitting change so item counts lost comparability?
26. Is work mix (bugs, features, incidents, spikes, partner dependencies) alike?
27. Were window length, holidays, peaks, or seasonality factored in?
28. Did staffing, CI, environments, customers, or partners shift concurrently?
29. Are both completed items and open/blocked ages shown to prevent survivorship bias?
30. Do user cohorts share eligibility and full observation windows?
31. Was Simpson's paradox checked via appropriate segmentation?
32. Were standardization weights or exclusions chosen by goal rather than to beautify numbers?
33. Do sample sizes and variance support the strength of the conclusion?
34. Did you avoid comparing story points/velocity across teams as shared productivity?

### 20.4. Interpretation and Action

35. Is the conclusion **descriptive**, **conditional comparison**, or **causal claim**?
36. Have plausible alternative explanations been checked?
37. Are conflicting signals and quality/security guardrails reported?
38. Is one pretty metric masking a major risk?
39. Do forecasts disclose history, item types, and stability assumptions?
40. Are Little's Law or Monte Carlo applied only where conditions hold?
41. Do conclusions state uncertainty and unmeasured gaps?
42. Does the team have a concrete improvement action and re-check milestone?
43. Are people with priority, quality, and organizational authority involved?
44. Is data driving system learning rather than number gaming or individual rankings?

**If many items go unanswered, never write "definitely improved."** Write "initial observations suggest...", note gaps, and fix decisive data first.

## 21. Summary

- **Formula-correct numbers do not guarantee right conclusions.** Verify source data, measurement validity, comparability conditions, and certainty levels.
- **Metric contracts are foundational:** one unit, one Started/Done boundary, one window, one exclusion rule, one source, and one explicit version.
- **Flow metrics must be read together.** Higher throughput does not automatically mean more value; lower Done cycle time does not mean blocked items lost risk. Pair with WIP, work item age, and distributions.
- **Scrum, Kanban, and XP cannot be replaced by dashboards.** DoD and Increments reflect quality, Kanban exposes workflow, XP speeds technical feedback; task/test counts never replace them.
- **Periods must be comparable** across DoD, item slicing, work mix, capacity, time windows, cohorts, and logging rules. When changed, segment, recompute, or disclose limits.
- **Simpson's paradox and selection bias are real threats.** Overall rates can flip when work/user composition shifts; Done-only views hide stuck hard work.
- **Never claim causality from before–after alone.** CI, staffing, seasonality, and dependencies shift concurrently. Match conclusions to evidence strength.
- **Forecasts carry conditions and uncertainty.** Means, percentiles, Little's Law, or simulations never turn the future into firm promises.
- **Quality and outcomes are guardrails.** Never trade safety, DoD, or user task success to inflate Done tickets.
- **Agile metrics earn value when changing decisions and improving systems**, not optimizing charts or ranking individuals.

Before sending a chart titled **"Performance Improved,"** ask:

> **"Is the data complete and sourced accurately? Are both periods counting the exact same thing? Which items or users are missing from the sample? Could anything else explain the difference? What did users and quality actually experience?"**

Answering honestly turns data into a **trustworthy instrument of inspection and adaptation**, true to Agile's spirit: early feedback, incremental value delivery, and continuous improvement.

## Recommended References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/): Agile values on working software, interaction, customer collaboration, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html): frequent delivery, working software as primary progress measure, and continuous improvement.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/): Definition of Workflow, controlling WIP, four flow metrics, and Service Level Expectation.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html): Product Goal, Sprint Goal, Definition of Done, Increment, Scrum events, and transparency–inspection–adaptation.
- [Scrum.org — Evidence-Based Management](https://www.scrum.org/resources/evidence-based-management): empirical view of value, delivery capability, and organizational improvement; select measures contextually.
- [DORA](https://dora.dev/): research and guidance on software delivery performance, changes, and operations; apply each metric's formal definition.
- **Daniel S. Vacanti — _Actionable Agile Metrics for Predictability_**: managing workflow via cycle time, age, throughput, WIP, and data-driven forecasting.
- **Douglas W. Hubbard — _How to Measure Anything_**: thinking about uncertainty, measurement definitions, and decision-making under data.
- **Donald T. Campbell & Julian C. Stanley — _Experimental and Quasi-Experimental Designs for Research_**: threats to causal validity; useful when designing before–after comparisons or trials.
- [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): defining service indicators and quality targets tied to operational outcomes.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/): specification by example, helpful for distinguishing acceptance criteria from executed test evidence.

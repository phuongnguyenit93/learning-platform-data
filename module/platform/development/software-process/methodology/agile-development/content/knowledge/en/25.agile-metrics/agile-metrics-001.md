# Choosing Metrics Based on Questions and Decisions to Support

## 1. Measuring Agile for Better Decisions, Not to Beautify Dashboards

An online learning platform development team receives three pieces of feedback:

- The Product Owner asks: "Are new learners **able to start learning** after enrolling in a course?"
- The Developers ask: "Why do user stories that seem small **linger for so long** before reaching Done?"
- The operations lead asks: "Does the new feature **increase enrollment errors and data loss**?"

If the team only presents a dashboard with velocity, commit count, Done ticket count, and page views, all three critical questions may still go unanswered. Having many numbers on a dashboard **does not equate** to good decision-making capability.

In **Agile**, measurement should help a team:

1. Understand whether users are receiving the desired value.
2. See the flow of work and the causes of delays.
3. Detect quality risks before they have a major impact.
4. Forecast in an evidence-based manner without hiding uncertainty.
5. Test the impact of an improvement and adjust ways of working.

The **Agile Metrics** chapter of the **AGILE_DEVELOPMENT** module focuses on applying Agile values and principles in early feedback, incremental product delivery, and continuous improvement. Practices such as **user stories, backlog, Scrum, Kanban, and XP** only create sustainable value when the team knows how to **observe actual outcomes**, not merely complete planned activities.

**Lesson principle:** *Start with the decision that needs support, turn it into a verifiable question, and only then choose metrics, data, and how to interpret them.*

## 2. Distinguishing Goal, Question, Metric, Evidence, and Decision

Five related concepts cannot be used interchangeably:

| Concept | Role | Online learning platform example |
| --- | --- | --- |
| **Goal** | Valuable result to achieve | New learners start learning more smoothly |
| **Question** | Unknown that blocks a decision | Do enrollees open the first lesson within seven days? |
| **Metric** | Specific definition of a measurement | Percentage of eligible enrollees who open the first lesson within seven days |
| **Signal/evidence** | Observed data and accompanying context | 96/160 learners in a cohort that reached seven full days started learning |
| **Decision** | Action taken after interpreting evidence | Experiment with improving the post-enrollment screen; hold off on investing in a large recommendation feature |

A metric is a **way of summarizing data**, not the whole truth. Two teams with the same enrollment rate but different learner contexts, curricula, campaigns, and data quality may need different decisions.

### 2.1. Metrics Can Be Outcomes or Proxies

- **Outcome metric:** Measures the result users or the product care about, such as the successful learning-start rate.
- **Process/flow metric:** Measures how work is created and completed, such as the cycle time of a Product Backlog Item.
- **Quality metric:** Measures manifestations of quality, such as the rate of failed enrollments or severe post-release defects.
- **Proxy metric:** A substitute signal when what needs to be known cannot yet be observed directly, for example using clicks on "Start learning" as a temporary stand-in to infer actual learning initiation.

**A proxy is not an outcome** merely because it correlates. Someone clicking a button might encounter a lesson-loading error and never actually start learning.

### 2.2. A Single Number Does Not Make a Decision by Itself

If a report says "Median Cycle Time is 6 days" without the team knowing the start point, Done point, work item type, and how days are defined, the information is very hard to use.

If a report says "Median Cycle Time increased from 6 to 8 days," the team still needs to investigate why: were there more complex integration items, missing environments, review bottlenecks, or did the measurement definition change?

**Conclusions should not precede investigation questions.**

## 3. Working Backward from Decisions: Goal → Question → Metric

A useful reasoning approach is **Goal–Question–Metric (GQM)**:

1. Identify the goal and who will make the decision.
2. Write a specific question that can change an action.
3. Choose one or a few sufficiently reliable measurements to answer it.
4. Predefine how the results will be used and what additional conditions need to be checked.

GQM is a **useful thinking method**, not a mandatory event, artifact, or rule in Scrum.

~~~mermaid
flowchart TD
    A["Valuable goal"] --> B["Decision to be made"]
    B --> C["Unanswered question"]
    C --> D["Define metric and data source"]
    D --> E["Collect, verify, analyze with context"]
    E --> F{"Enough evidence to act?"}
    F -->|"Yes"| G["Choose action and state assumptions"]
    F -->|"Not yet"| H["Learn more or refine question/metric"]
    H --> C
    G --> I["Monitor outcome and side effects"]
    I --> A
~~~

### 3.1. Good and Less Good Examples

**Less good approach:**

> "We need to increase velocity by 20% over the next two Sprints because we want the team to be more Agile."

It is unclear what outcome increasing velocity will produce, why 20% is reasonable, and whether inflating story points helps learners receive value.

**Better approach:**

> "We want learners to receive enrollment improvements sooner. Are review and integration testing queues causing small stories to take many days to reach Done? Let's measure Work Item Age, Cycle Time by stage, WIP, and review wait time over four weeks, while monitoring post-release defects. If review is the bottleneck, try reducing WIP and finishing items together before starting many new PBIs."

The second example has a clear **question, measurements, hypothesis, and action direction**. It also sets quality guardrails so the team does not get "faster" by skipping testing.

### 3.2. A Decision-Driven Measurement Planning Table

| Decision under consideration | Question leading to the decision | Initial metrics | Cross-check signals |
| --- | --- | --- | --- |
| Prioritize improving the post-enrollment step or adding course recommendations? | At which step do enrollees drop off before learning? | 7-day first-lesson start rate by cohort | Interviews, lesson-open errors, new-user segments |
| Reduce WIP in development? | Is work aging due to queues? | WIP, Work Item Age, Cycle Time | Blocked states, review queue, throughput |
| Invest in fixing the CI pipeline? | Are slow or unstable tests delaying Done? | Time to CI feedback, flaky rate | PR wait time, integration defects escaping to staging |
| Can the next release be forecasted? | What is actual completion capability and its variability? | Throughput per period, Cycle Time distribution | Scope changes, WIP, dependency risks |
| Should rollout of a new feature be expanded? | Is the feature sufficiently safe and delivering value? | User outcome and error rate by group | Data guardrails, operations, user research |

## 4. Five Checks Before Admitting a Metric to a Dashboard

**Check 1 — Is there a specific decision?** If the metric increases, decreases, or stays flat, who will do something differently? If no action follows, reconsider whether it needs to be measured.

**Check 2 — Does it truly reflect the concept we need to know?** New enrollment counts may measure interest, but do not tell whether enrollees can learn. Do not label click counts as "learning success level."

**Check 3 — Is the definition repeatable?** Unit of measure, numerator/denominator, timestamps, workflow boundaries, item types, and data exclusions must all be known.

**Check 4 — Could perverse optimization behaviors emerge?** If rewarding Done story count, the team may only pick easy work or artificially split tasks. If rewarding low defect counts, people may stop logging defects.

**Check 5 — Are there balancing signals?** Optimizing speed requires monitoring quality; optimizing conversion requires monitoring errors and user permissions; optimizing experiment count requires checking real learning value.

A good metric is not necessarily the easiest one to measure. Conversely, a measurement that is too expensive, unreliable, or cannot lead to action is also unsuitable.

## 5. Choosing Metric Categories by Question Level

| Question category | Example decision | Applicable metrics | Should not infer |
| --- | --- | --- | --- |
| **Product value** | Which experience should we invest in? | Activation, task success, retention as defined | More clicks definitely mean more value |
| **Workflow** | Where is the bottleneck, should we reduce WIP? | WIP, Work Item Age, Cycle Time, Throughput | More Done items definitely create more value |
| **Quality** | Is it reliable enough to expand release? | Post-release defects, incidents, failed request rate | Few reported bugs mean zero bugs |
| **Technical capability** | Are CI/refactoring making changes safer? | CI feedback time, integration time, regression defects | Many commits mean good Developers |
| **Forecasting** | What scope can be completed before a milestone? | Historical throughput, cycle time distribution, remaining items | A single average is a firm commitment |
| **Collaboration health** | Is the pace sustainable and transparent? | Queues, interruptions, team surveys, recurring incidents | One survey score replaces all conversation |

**Do not try to collapse every category into a single "Agile score."** A composite index can hide contradictions that need to be seen, such as high throughput accompanied by rising data errors.

## 6. Writing a Measurement Contract Before Collecting Data

A short **metric definition** or *measurement contract* helps teams compare with the same meaning.

| Field | Required content |
| --- | --- |
| **Metric name** | Name accurately describing the measured behavior |
| **Decision** | Who uses the result, to choose which action |
| **Question** | The unknown the metric helps answer |
| **Formula** | Numerator/denominator, unit, rounding rule |
| **Subject** | Item type, user group, cohort, or environment |
| **Time boundary** | When it starts/ends; calendar days or working days |
| **Data source** | Events, work management system, CI, logs |
| **Exclusions** | Bots, corrupted data, other item types; exclusion rationale |
| **Reliability** | Missing data, duplicates, schema changes, sample size |
| **Review cadence** | Daily, weekly, after a rollout, or by cohort |
| **Guardrails** | Risks that must not worsen while improving the primary metric |
| **Action** | If a signal appears, the next investigation/decision step |

### 6.1. Example Specification for Learning-Start Rate

~~~yaml
# YAML describing the measurement, not an automatic configuration for a specific tool.
metric: first_lesson_activation_7d
question: "Do eligible enrollees start the first lesson within 7 days?"
unit: "percent"
numerator: "Count of eligible learners who started the first lesson within 7 days"
denominator: "Count of eligible enrolled learners in the mature 7-day cohort"
cohort: "First enrollment date in the agreed timezone"
exclusions: "Test accounts, reliably identified bots"
source: "Verified enrollment events and lesson-start events"
cadence: "Weekly, reading only cohorts that matured a full 7 days"
guardrails:
  - "Enrollment error rate"
  - "Lesson-open error rate"
  - "Data access permission incidents"
decision: "Experiment with improving the post-enrollment step if barriers exist"
~~~

In a real system, field names, user identification, and valid events need to be specified more precisely. The specification above **is not a directly deployable data artifact**; it helps everyone align on the measurement before writing queries.

### 6.2. Why Units and Measurement Points Matter

"A 6-day cycle time" differs if one team counts from *In Progress* to *Done* in **working days**, while another counts from PBI creation to release in **calendar days**.

"60% of learners start within seven days" must specify which cohort has **completed seven full days of observation**. Including people who just enrolled this morning artificially depresses the rate because they have not had enough time.

### 6.3. Version the Definition When Boundaries Change

If the team changes the starting column or alters the event confirming a lesson was opened, the time series may **no longer be directly comparable**. Never silently splice old numbers with new numbers as if they used the same definition. Record the change date, reason, and impact on interpretation.

## 7. Four Key Flow Metrics in Kanban

Kanban commonly uses four fundamental metrics to observe the flow of work:

1. **Work in Progress (WIP):** The number of work items started but not yet finished at the point of measurement.
2. **Throughput:** The number of work items actually finished in a given period of time.
3. **Work Item Age:** The elapsed time of an in-progress item since its start point.
4. **Cycle Time:** The time from start to finish of a Done item.

To measure properly, the team must define the **workflow**, start point, finish point, Done policy, and unit of time.

~~~mermaid
flowchart LR
    A["Product Backlog<br/>Not started"] --> B["In Development<br/>WIP"]
    B --> C["Review and Testing<br/>WIP"]
    C --> D["Done<br/>Meets completion criteria"]
    C -->|"Defect found"| B
~~~

*The diagram illustrates a sample workflow only. A Blocked status falls within WIP if the item has started and is not yet Done.*

### 7.1. Work in Progress — WIP

If at the end of the day there are 8 items past the start point and not yet past the Done point, then **WIP at that point in time is 8**. An item waiting for review, waiting for an environment, or blocked is still WIP.

**Decision it can support:** Does the team need to reduce the number of started items and focus on clearing queues instead of pulling new PBIs?

**Should not infer:** Low WIP is always good in every context; if WIP is too low due to lack of input or people unable to work, the system may also have problems. WIP limits need to fit capacity and service policies.

### 7.2. Throughput

If 5 items reach Done this week according to the agreed boundary, **throughput is 5 items/week**.

**Decision it can support:** When planning scope, what is the observed completion capability and how variable is it?

**Should not infer:** 5 items being greater than 4 items definitely means higher productivity or value. Work item type, item size, and quality must be viewed together.

### 7.3. Work Item Age

If an item started 9 working days ago and is currently not Done, its **work item age is 9 working days** according to the team's counting rule. Age continues to increase while the item is Blocked, unless the workflow has a different measurement policy that is clearly defined and published.

**Decision it can support:** Which items are at risk of dragging on, which step are they in, and do they need review support or dependency unblocking?

**Should not infer:** An item aged 9 days is "90% complete" or has only one day left if the SLE is 10 days.

### 7.4. Cycle Time

If an item starts at the chosen start point and reaches Done after 6 working days, its **cycle time is 6 working days** according to the team's counting policy.

**Decision it can support:** Has the distribution of completion times decreased after improvements to WIP, review, or testing?

**Should not infer:** Cycle time of completed items alone reflects all ongoing work; **Work Item Age** must also be checked to avoid overlooking long-running unfinished items.

### 7.5. What Is Lead Time?

**Lead Time** depends on the chosen start point. From a user perspective, a team might measure from when a request is received until the need is met; this interval usually includes waiting time **before development starts**.

Do not automatically equate request lead time with **lead time for changes** in a technical delivery context, as the start point and measurement purpose may differ. Always state explicitly **from where to where**.

## 8. Using Cycle Time Distribution Instead of Just an Average

Someone asking "how long does it take to finish a story?" usually wants to know the level of uncertainty, not just the average value.

### 8.1. Illustrative Dataset

Suppose 20 Done PBIs of a similar type have cycle times measured in **working days**, sorted in ascending order:

~~~text
2, 3, 3, 4, 4, 5, 5, 5, 6, 6,
6, 7, 7, 8, 8, 9, 10, 11, 13, 18
~~~

| Statistic | Value | Interpretation |
| --- | ---: | --- |
| Observation count | 20 | Small sample used for learning the method |
| Median | 6 days | Values at positions 10 and 11 are both 6 |
| P85 by nearest-rank | 10 days | Position \(\lceil0{,}85\times20\rceil=17\) |
| P95 by nearest-rank | 13 days | Position \(\lceil0{,}95\times20\rceil=19\) |
| Longest | 18 days | A long-tail case needing context |

In the sample, **17/20 = 85%** of items finished in **no more than 10 working days**.

The *nearest-rank* percentile here is one specific calculation method; other tools may use interpolation and yield different results on small samples. Real reports should disclose the method, observation count, and item scope.

### 8.2. Service Level Expectation — SLE

An **SLE** can be expressed as:

> "For the defined user story type, from entering In Progress to reaching Done, we expect approximately **85% of items to finish within 10 working days or less**."

The statement must include an **expectation/probability level, time threshold, and measurement boundaries**. When data exists, the SLE can be based on historical distribution; when it does not, the team can state an **initial SLE hypothesis** and verify it, rather than pretending to have measured a probability.

An SLE **is not a contractual SLA**, not an absolute deadline, and not proof that 85% of future items are guaranteed to meet the threshold under all conditions.

### 8.3. Comparing Work Item Age Against SLE

Suppose we currently have:

| Unfinished item | Work Item Age | Status | Implication to investigate |
| --- | ---: | --- | --- |
| A — Fix course label | 2 days | Testing | Still fresh, monitor normally |
| B — Save favorites | 9 days | Awaiting review | Near the 10-day reference mark, prioritize clearing the queue |
| C — Sync enrollment | 12 days | Blocked | Exceeded threshold, check root cause and impact |
| D — Course filter | 4 days | Development | Monitor and coordinate |

**9/10 = 90% of the SLE threshold** does not mean "90% done" and **does not mean a 90% probability of being late**. Nor can item C at 12 days be subtracted as \(10-12=-2\) to infer remaining time.

An SLE describes the distribution of **completed item times**, whereas forecasting remaining time for an item **that has already lingered unfinished** requires observing its actual state and, if quantified, applying appropriate conditional methods. A cycle time dataset containing only Done items easily suffers from bias when difficult items remain in WIP.

## 9. Little's Law and the Question "Does WIP Slow Down Workflow?"

For a consistently measured and sufficiently stable system, **Little's Law** relates the average quantities:

\[
\text{Average WIP}
\approx
\text{Average Throughput}
\times
\text{Average Cycle Time}
\]

An example independent of the previous section's dataset: in a sufficiently stable flow, average WIP is **8 items** and average throughput is **4 items/week**:

\[
\text{Average Cycle Time}
\approx
\frac{8\ \text{items}}{4\ \text{items/week}}
=2\ \text{weeks}
\]

The calculation helps discuss **reducing work in progress and queues** to improve completion capability. However:

- This is a relationship of **averages**, not giving P85 or SLE.
- Halving WIP does not automatically make every item twice as fast.
- If arrival/departure rates, item types, or boundaries change sharply, applicability conditions must be checked.
- Do not use metrics to pressure staff to "stay 100% busy at all times" because that can cause queues to grow.

**Appropriate decision:** Try limiting WIP at a bottleneck stage and observe age, cycle time, throughput, and quality over multiple periods rather than looking at a single week.

## 10. Time and Scope Forecasts Must Reflect Uncertainty

Suppose a backlog has **20 remaining items**, and throughput over the last four weeks is:

~~~text
Week 1: 3 items Done
Week 2: 5 items Done
Week 3: 2 items Done
Week 4: 6 items Done
~~~

Average throughput:

\[
\frac{3+5+2+6}{4}=4\ \text{items/week}
\]

A simple division \(20/4=5\) weeks gives a **rough reference point**, not a guaranteed completion date. It assumes item size/distribution, capacity, WIP, and work type do not change significantly, whereas the four-week data fluctuates between 2 and 6.

### 10.1. Distribution-Based Forecasting

When sufficient suitable historical data exists, the team can use **Monte Carlo simulation** on throughput to estimate a completion timeframe for the backlog:

1. Select a throughput series from comparable periods.
2. Determine the number of remaining items and forecast scope.
3. Simulate many scenarios of items completed per period.
4. Aggregate the distribution of completion weeks.
5. Disclose percentiles, assumptions, and unmodeled factors.

**Never fabricate "80% sure to finish in week N" solely from an average of 4 items/week.** With a four-week sample that is too small and a changing system, even simulation carries high uncertainty. The goal is **transparency into plan risk**, not creating false precision.

### 10.2. What If Backlog Scope Changes?

If the Product Owner continuously adds higher-value PBIs or the team learns an item needs splitting, the figure "20 remaining items" may no longer be representative. **Input scope**, accepted changes, and capacity assumptions must be stated clearly.

For a fixed deadline, a pragmatic question is: **"Given realistic capacity and the quality we must uphold, which valuable slices can likely reach Done before the deadline?"** This can be more useful than demanding commitment to every initial item.

### 10.3. Forecasts Differ from Goals

- **Goal:** Desired result, such as opening enrollment before the intake cohort starts.
- **Forecast:** What current data indicates could happen, with assumptions and uncertainty.
- **Commitment/mandatory constraint:** An obligation the organization or product must address under its authority.

Never alter forecast data just to make a target milestone look safer. If a forecast carries risk, the team needs to **adjust scope, priority order, collaboration, or plan** through responsible decision-making.

## 11. Choosing Metrics for Scrum: Focusing on Sprint Goal and Increment

Scrum defines **accountabilities, events, artifacts, and commitments**, but **does not mandate a single KPI set such as velocity, burndown charts, or story points**.

Three commitments should always remain clear:

| Artifact | Commitment | Question to ask before choosing a metric |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | What signals prove the product is progressing toward the desired outcome? |
| **Sprint Backlog** | **Sprint Goal** | What shows whether the likelihood of achieving the goal is rising or falling during the Sprint? |
| **Increment** | **Definition of Done (DoD)** | How much value genuinely meets quality standards and is usable? |

### 11.1. A Sprint Goal Cannot Be Reduced to Task Percentage

Suppose a Sprint Goal is "Learners can enroll in a free course and see reliable status." The team may have Done 8/10 technical tasks, yet if the API does not prevent duplicate enrollments and the UI reports falsely on save errors, **you cannot infer the Sprint Goal is 80% achieved**.

Useful signals:

- Which value slices have **met DoD**?
- Which essential business conditions remain unmet?
- Are any impediments threatening the ability to fulfill the Sprint Goal?
- How are Developers adapting the Sprint Backlog?
- When tested with users or stakeholders, what understanding does the Increment generate?

### 11.2. When Are Burndown and Burnup Charts Useful?

**Burndown** can show estimated remaining work over time; **burnup** can show completed work and scope changes. Both are **optional** visual tools, not mandatory parts of Scrum.

If the team changes scope or estimates, charts may shift due to **new information**, not necessarily poor performance. Charts should be inspected alongside the Sprint Goal, DoD, and blocked PBIs.

### 11.3. Velocity Is an Internal Planning Metric, Not an Achievement Score

Velocity usually represents the total estimated units of work completed in a Sprint, if the team **voluntarily chooses** to estimate with story points.

For example, Team A completes 22 points and Team B completes 36 points. **You cannot conclude B works more effectively than A** because point sizing, architecture, work types, and DoD can differ substantially.

Velocity should not be used to:

- Rank Developers or Scrum Teams.
- Set bonuses based on point totals.
- Pressure a team to increase by 20% every Sprint.
- Count work that has not met DoD as complete to preserve a "point commitment."

If used, velocity should serve as **historical information for the team's own forecasting**, alongside reviewing risks, quality, scope, and the Sprint Goal. Teams can also forecast using throughput without story points.

## 12. Product Metrics: Measuring Value Across the Learner Journey

A development team can ship more features while users still fail to receive the desired results. Therefore, **product outcome metrics** tied to the Product Goal are needed.

Example journey:

~~~text
Browse catalog -> View details -> Valid enrollment
               -> Open first lesson -> Continue learning -> Complete goal
~~~

### 12.1. Questions Along the Journey

| Question | Potentially suitable metric | What to cross-check |
| --- | --- | --- |
| Do learners find a suitable course? | Task success rate in usability tests | Observed friction, learner segments |
| Do they complete enrollment? | Successful enrollment rate over eligible attempts | API errors, permission errors, bot cases |
| Do they actually start learning? | 7-day activation by cohort | Valid lesson-open events, ingestion lag |
| Do they return to learn? | Retention within a defined window | Differences between short/long programs |
| Do they achieve learning results? | Completion rate of a defined learning objective | Course fit, learning quality assessment |
| Do they encounter difficulties? | Interaction error rate, support tickets, task success level | Direct feedback and accessibility |

There is no universal definition of activation or retention for all products. A short-course platform may consider finishing one lesson as value; a long course may require a multi-week journey. **Definitions must tie to real goals.**

### 12.2. Activation Calculation Example

A cohort has **160 eligible enrolled learners** who have completed seven days of observation. Of those, **96 learners** validly opened the first lesson within seven days:

\[
\text{7-day Activation}
=\frac{96}{160}\times100\%
=60\%
\]

In a subsequent cohort with sufficient observation time, there are **105/150 = 70%**.

Observed difference:

\[
70\%-60\%=10\ \text{percentage points}
\]

However, two cohorts may differ in user acquisition source, curriculum, campaign season, or missing data rate. **You cannot conclude a UI change caused a 10-percentage-point increase** solely from two aggregate rates.

**Reasonable decision:** Investigate segments, traffic sources, technical errors, and run an appropriate experiment before scaling the solution or claiming causal success.

## 13. Conversion Rates Need a Clear Denominator and Eligibility Criteria

"Conversion rose from 30% to 35%" sounds clear but still lacks definitions:

- Does the numerator count **unique learners**, visits, or transactions?
- Is the denominator **users eligible to enroll**, page viewers, or all app opens?
- Is it calculated per **day, session, cohort**, or whole month?
- Are test accounts and bots excluded by transparent rules?
- Are retries or duplicate requests accounted for?

### 13.1. Measurement Example

In one week, **600 eligible learners** view course details; **180 learners** complete enrollment:

\[
\text{Conversion}=\frac{180}{600}\times100\%=30\%
\]

The following week also has 600 eligible learners, of whom 210 enroll:

\[
\frac{210}{600}\times100\%=35\%
\]

The increase is **5 percentage points**, corresponding to a relative increase of:

\[
\frac{35\%-30\%}{30\%}\times100\%
\approx16{,}7\%
\]

"Up 5 percentage points" and "up about 16.7% relatively" **do not mean the same thing**. When reporting, choose a clear expression and do not simply write "up 5%."

### 13.2. Conversion Is Insufficient to Measure Experience Quality

A prominent enrollment button might boost completions while causing learners to pick the wrong course. Guardrails are needed, such as:

- Cancellation or support request rate immediately after enrollment.
- API error rate and false status messages.
- Actual learning-start rate.
- Feedback on course suitability and accessibility.

Optimizing one number while ignoring the rest of the journey can yield a product with a **pretty dashboard but poor value**.

## 14. Measuring Quality: Where Are Defects Found and What Is Their Impact?

A team should not merely count created bugs or executed test cases. Quality metrics should support **decisions about risk and resilience**.

| Question | Useful signal | Limitations |
| --- | --- | --- |
| What errors are users encountering? | Failed request rate, incidents, support feedback | Not every error is reported |
| Are errors severe? | Classification by impact, data, safety, and scope | Total bug count hides severity |
| Which check did the defect escape? | Defects found in staging/production by change type | Needs a defined observation window |
| When releasing changes, what share causes incidents? | Change failure rate per applied definition | Cannot arbitrarily compare different systems |
| Are incidents detected and restored quickly? | Detection and recovery time by incident type | One rare incident can swing the average heavily |
| Are tests trustworthy? | Flaky tests, recurring failures, investigation time | Rerunning until green can mask problems |
| Are permissions and data secure? | Appropriate testing/audits, unauthorized access incidents | Few known incidents do not guarantee absolute security |

### 14.1. An Error-Rate Metric Needs Scope Definition

If a period has **12,000 valid enrollment requests** and **180 failed requests under the measurement rule**:

\[
\text{Failed request rate}
=\frac{180}{12000}\times100\%=1{,}5\%
\]

However, one must distinguish:

- Server technical errors, timeouts, network failures.
- Valid rejections under product rules, e.g., user not signed in.
- Retried requests after a timeout.
- Requests where data may have been saved successfully but the response was lost.

Lumping every non-success response into one "error" bucket can mislead the team about quality. **The measurement definition must fit the question.**

### 14.2. Quality Ties to the Definition of Done

In Scrum, the **Definition of Done** is the commitment of the Increment. Work that does not meet DoD **is not considered a completed Increment**, even if code is merged or some tests have run.

Metrics like "closed ticket count" or "green tests" do not replace verifying **all applicable quality standards**. When deadlines create pressure, negotiate scope rather than unilaterally lowering quality to hit a quantity target.

## 15. Measuring Software Delivery Capability: CI, Feedback, and Operations

With XP and DevOps practices, teams can choose metrics to see whether **the ability to change frequently while remaining safe** is improving.

| Signal | Specific question | Possible follow-up action |
| --- | --- | --- |
| Time from push to CI feedback | Are Developers waiting long to learn about failures? | Reduce queue time, improve test suite |
| Pull request age | How long does code wait for review or integration? | Split PRs smaller, pair review, reduce WIP |
| Time to restore shared build | How long does a red build block integration? | Triage process and early fix/revert |
| Flaky test rate | Are pipeline alerts trustworthy? | Fix tests or environment |
| Deployment frequency | Is the team shipping changes often enough for feedback? | Examine release barriers |
| Lead time for changes | How long from creating a change to deployment? | Improve review, CI/CD, release process |
| Change failure rate | Is speed trading off stability? | Improve risk-based checks |
| Time to restore after failed deployment | Can the team recover quickly and safely? | Observability, rollback, drills |

Delivery metrics are often associated with **DORA** research and practice, though definitions and metric sets can evolve over time. **Do not assume a fixed list is a mandatory Agile rule**; publish the measurement points and system scope in use.

### 15.1. CI Feedback Time Example

Suppose a pipeline has:

| Step | Illustrative time |
| --- | ---: |
| Waiting for runner | 6 minutes |
| Build and unit tests | 4 minutes |
| Required integration tests | 8 minutes |
| **Total if run sequentially** | **18 minutes** |

Cutting build from 4 to 3 minutes only reduces the total to **17 minutes**; cutting runner queue from 6 to 1 minute reduces the total to **13 minutes**, holding other steps constant.

This calculation assumes **sequential execution**. Real pipelines may run steps in parallel, requiring measurement along the critical path. The key point is **measuring total time to useful feedback**, not just optimizing a single command.

### 15.2. Speed and Stability Must Be Read Together

If deployments become more frequent while severe incidents rise, improvement should not be declared from frequency alone. If a pipeline turns green faster because an important contract test was dropped, that may be a **loss of signal quality**, not an increase in capability.

## 16. Leading, Lagging, and Guardrail Metrics

Some metrics appear before the final outcome, while others are only visible afterward. Distinguishing them helps avoid premature conclusions.

- **Leading indicator:** A signal that predicts or influences before an outcome, e.g., the rate of learners opening the first lesson may relate to continuing later.
- **Lagging indicator:** A result observed later, e.g., course completion rate after many weeks.
- **Guardrail metric:** A signal limiting side effects that must be monitored while optimizing the primary goal, e.g., failed enrollment rate or data-permission incidents.

The labels "leading/lagging" depend on the **specific goal**. Opening the first lesson is an outcome if the goal is starting to learn, but can be a leading indicator if the goal is completing the program.

### 16.1. A Balanced Metric Trio

Suppose the team wants to increase activation:

| Role | Metric | Why |
| --- | --- | --- |
| **Primary metric** | 7-day activation after enrollment | Tied to the outcome of learners starting to learn |
| **Diagnostic metrics** | Lesson-open errors, load time, and steps from enrollment to first lesson | Helps understand the underlying mechanism |
| **Guardrails** | Enrollment errors, data inconsistency, support requests, and access-permission incidents | Prevents boosting activation by causing side effects |

Not every metric needs the same upward target. For instance, **error rates should decrease or stay within an acceptable risk threshold**, whereas activated learner counts may be aimed higher.

### 16.2. Early Signals Need Verification

If the team assumes "learners who open the first lesson will have a higher course completion rate," test that assumption by cohort and context. Do not turn a correlation into a causal relationship without an appropriate study design.

## 17. Improvement Experiments: Before-and-After Measurement Is Not Enough for Causality

A team changes the enrollment UI and sees activation rise. It might be due to the UI, or because a campaign brought a more motivated learner group onto the platform.

### 17.1. Distinguishing Three Levels of Conclusion

1. **Descriptive:** "In the observed data, the rate rose from 60% to 70%."
2. **Explanatory hypothesis:** "The new UI may help learners find the start button more easily."
3. **Causal conclusion:** "The UI change caused a specific increase within the study context."

The third level requires an appropriate design, such as an experiment with valid assignment, bias control, or statistical analysis meeting assumptions. **Do not jump from level 1 to level 3** just because a chart looks good.

### 17.2. Two-Version Trial Example

Suppose there are two independent test groups in an illustrative experiment:

| Version | Eligible users | Started first lesson within seven days | Rate |
| --- | ---: | ---: | ---: |
| A — Current | 120 | 72 | 60% |
| B — New UI | 120 | 84 | 70% |

The observed difference is **10 percentage points**. However, this table alone does not show whether group assignment was random, sample size adequate, data had a full seven days, guardrails were affected, or results held across segments.

**Appropriate decision:** Check experiment design quality, user distribution, and secondary results before scaling. If the data is purely observational, frame it as a **signal needing further verification**.

### 17.3. The Trap of Picking Metrics After Seeing Results

If an experiment collects 30 metrics and only publishes the one with the largest gain, the risk of a chance conclusion rises. Before running a trial, specify:

- Question and **primary metric**.
- Eligible population and assignment method.
- Observation window.
- Guardrails and safe stopping conditions.
- Decision criteria.
- How missing data, tracking errors, and multiple comparisons are handled.

Not every small decision needs an A/B test. Usability tests, interviews, prototype trials, or operational observations may fit better depending on the question and risk level.

## 18. Missing Data, Duplicate Events, and Small Samples Can Distort Answers

A dashboard is only worth using when its data and context are sufficiently trustworthy.

### 18.1. Common Data Errors

| Issue | Example | Consequence |
| --- | --- | --- |
| **Lost events** | Learner opens lesson but client fails to send event when offline | Artificially low activation |
| **Duplicate events** | Retry after timeout logs two enrollments | Artificially high conversion/throughput |
| **Clock/timezone mismatch** | Server uses UTC while dashboard counts local days inconsistently | Wrong cohort or cycle time |
| **Items missing Done timestamp** | Ticket technically finished but status not updated | Wrong cycle time and WIP |
| **Measurement point changed** | Changing start point from "In Progress" to "Ready for QA" | Before/after series incomparable |
| **Immature cohort** | Someone enrolled one day ago counted in 7-day activation | Artificially depressed rate |
| **Convenience sampling** | Only surveying frequent active users | Misses struggles of newcomers |
| **Excluding hard items** | Only summarizing fast Done stories, ignoring aging WIP | Overly optimistic cycle time |
| **Unstable DoD** | Marking Done while tests are still missing | Artificially inflated throughput |

### 18.2. Checking Data Sources Before Attaching KPIs

Minimum measurement checks:

1. Sample a few records/events and trace them back to the source.
2. Check duplicates, missing data, timestamps, and identifiers.
3. Reconcile aggregated data with actual workflow or behavior.
4. Inspect items with outlier values rather than discarding them arbitrarily.
5. Document whenever the data pipeline or calculation changes.

**A metric precise to two decimal places is meaningless if the numerator and denominator are wrong.**

### 18.3. Protecting User Data

Product metrics may involve learning history, behavior, accounts, or sensitive information. Teams must collect strictly for stated purposes, restrict access, use aggregation/anonymization where appropriate, and comply with applicable policies and laws.

**You do not need every personal event to make useful decisions.** Do not let the desire to measure become a pretext for excessive surveillance or retaining data beyond authorized scope.

## 19. Goodhart's Law: When Metrics Become Targets Easy to Game

A warning principle often cited as **Goodhart's Law**: when a measurement becomes a rigid target for rewards or penalties, it can lose its ability to reflect what was originally meant to be measured.

### 19.1. Ways Behavior Gets Distorted

| Metric turned into rigid target | Perverse optimization that may occur | Healthier design |
| --- | --- | --- |
| **Velocity must rise every Sprint** | Inflating story points, lowering DoD, avoiding hard work | Use for internal forecasting alongside quality and outcomes |
| **Higher Done item count is always better** | Fake task splitting, dropping hard Blocked items | View throughput with WIP, age, and item type |
| **Reported bug count must drop** | Not logging or relabeling bugs | Encourage early detection, analyze severity |
| **Code coverage must hit an extreme percentage** | Writing superficial tests just to cover lines | Risk-based and behavior-driven testing |
| **More deployments are always better** | Splitting valueless deploys, skipping checks | Read speed alongside stability and outcomes |
| **Conversion must rise at all costs** | Confusing UI or manipulating users | Add guardrails on experience and complaints |
| **Individual utilization near 100%** | No one free to help review; WIP and waiting rise | Optimize value flow and collaboration capability |

### 19.2. Do Not Use Workflow Metrics to Rank Individuals

A PBI's Work Item Age or Cycle Time depends on many steps: design, review, integration, testing, data, environments, and business decisions. Using them to assign individual blame can cause people to **avoid high-risk work or hide blockers**.

In Agile, metrics should drive **system-level investigation and learning**, not turn into a leaderboard among Developers or Scrum Teams.

### 19.3. Do Not Look Only at the Target Point

If the goal is to reduce median cycle time, the team still needs to watch the **tail of the distribution**, unfinished items, and post-release defects. A falling median while critical items sit blocked for 30 days is a signal to investigate.

## 20. A Minimal Dashboard for a Decision

A useful dashboard is usually **smaller** than one containing all collectable data. The team can organize each section around a question and an action.

### 20.1. Example Dashboard for "Learners Start Learning Smoothly"

| Information block | Metrics/signals | Question to answer |
| --- | --- | --- |
| **Primary outcome** | 7-day activation for cohorts with seven full days | Are enrollees starting to learn? |
| **Diagnostic steps** | Valid enrollment rate, lesson-open errors, time from enrollment to lesson open | Where are they getting stuck? |
| **Quality** | Failed request rate, permission incidents, duplicate data | Are we increasing value or risk? |
| **Delivery flow** | WIP, age of related PBIs, throughput, and cycle time | How fast can we test the next improvement? |
| **Qualitative evidence** | Usability test findings and support feedback | Why are learners struggling? |
| **Next decision** | Which experiment will run, owner, review milestone | What action does the data lead to? |

### 20.2. Avoid Colorful Dashboards with Little Meaning

Not every metric needs arbitrary red–yellow–green thresholds. If alert thresholds exist, know whether they are grounded in **risk, service needs, historical distribution, or real constraints**.

For instance, a P85 SLE threshold can help flag aging items. Yet **exceeding SLE does not prove an item violated a contractual SLA** or failed; inspect its status and service policy.

### 20.3. Separate Executive Reporting from Team Investigation Tools

Stakeholders may need two or three outcome and risk metrics to prioritize. Developers may need detailed data on PRs, pipelines, item states, or log queries to address root causes.

**Do not force both purposes onto one screen** if doing so strips context or creates a sense of individual surveillance.

## 21. End-to-End Scenario: Enrollments Rise but Learners Do Not Start

### 21.1. Initial Data

During an improvement cycle, the Product Owner receives a report:

> "Free course enrollments increased. The enrollment flow probably succeeded; we should prioritize the next-course recommendation feature."

However, support surveys show learners are still unsure **whether their enrollment succeeded**, and some do not know how to open the first lesson.

The team wants to decide among three directions:

1. Add personalized course recommendations.
2. Improve confirmation and the path to the first lesson.
3. Fix technical bottlenecks in the enrollment/course-initialization flow.

### 21.2. Write the Right Questions Before Looking at Metrics

| Decision | Question | Data to collect |
| --- | --- | --- |
| Should we improve the post-enrollment step? | Are learners dropping off between enrollment → starting first lesson? | Activation by cohort, lesson-open error logs, usability tests |
| Is there a correctness issue? | Are there duplicate enrollments, false responses, or permission errors? | Error rate, integration tests, incidents, support feedback |
| Can we test a slice in the next Sprint? | Where is related work getting stuck? | WIP, age, cycle time, review queue |
| Is there enough evidence to prioritize personalized recommendations? | Are learners failing to start because of wrong course choice or a confusing flow? | Interviews, task observation, segmentation |

### 21.3. Hypothetical Dataset

| Signal | Before period | After period | What can be said |
| --- | ---: | ---: | --- |
| Conversion from detail view to enrollment | 30% | 35% | Rose 5 percentage points in observed data |
| 7-day activation of mature cohorts | 60% | 61% | Rose only 1 percentage point; check variability |
| Lesson-open error rate on eligible requests | 1.2% | 2.1% | Technical degradation signal needing investigation |
| Median cycle time of related PBIs | 6 days | 8 days | Workflow may be slowing down |
| Work Item Age of key review item | 4 days | 11 days | An item is aging and potentially bottlenecked |

**The entire table is illustrative data**, not real system data. Rates across two periods are insufficient to conclude one change caused the effect; inspect measurement definitions, sample sizes, user traits, and other factors.

### 21.4. Findings from Three Types of Evidence

**Product data:** Conversion rose while activation barely moved. Thus higher enrollments **do not yet prove learners receive more value**.

**Quality data:** Lesson-open errors increased; some learners may be unable to access the first lesson after enrolling.

**Workflow data:** Items fixing the enrollment flow are waiting long in review and testing; pulling a large recommendation feature could drive WIP even higher.

### 21.5. Appropriate Decision

The team can prioritize a small slice:

> "Learners who successfully enroll in a free course see accurate status and a clear link to the first lesson; if an error occurs, false success must not be reported."

At the same time:

- Analyze lesson-open errors and user feedback.
- Review WIP, review queues, and ability to reach Done.
- Set guardrails on enrollment errors and access permissions.
- Re-measure activation on cohorts with **sufficient follow-up time**.
- Keep course recommendations as a Product Backlog option without heavy investment until the problem is clearer.

**Key point:** Metrics help the team choose a lower-risk experiment; they do not automatically dictate the right solution. Decisions also require domain knowledge, user feedback, technical capability, and prioritization authority.

### 21.6. Clarifying Behavior to Verify

~~~gherkin
Feature: Starting to learn after enrolling in a free course

  Scenario: Successful enrollment and first lesson open
    Given a validly signed-in learner
    And course "Intro to Java" is open for enrollment
    When the learner completes enrollment in "Intro to Java"
    Then the system confirms the accurate enrollment status
    And provides a valid link to the first lesson

  Scenario: System has not confirmed enrollment persistence
    Given the enrollment storage service cannot confirm the result
    When the learner requests enrollment in a free course
    Then the system does not report guaranteed enrollment success
    And the learner sees appropriate information to check or retry

  Scenario: Cannot open lesson using another account's permissions
    Given account A is signed in
    And course access belongs to account B
    When A attempts to access a resource only B is permitted to use
    Then the system denies access according to authorization policy
    And does not disclose B's private data
~~~

These are example acceptance criteria, not immediately runnable automated steps. **Passing Gherkin does not automatically equate to meeting Definition of Done**; integration, security, and other quality checks still apply per product standards.

## 22. Metric Review Cadence: Investigate Then Act, Not Just Report

A useful metric needs a **feedback loop and a decision-maker**.

### 22.1. Cadence Matching Question Type

| Question | Reference cadence | What to do after reviewing |
| --- | --- | --- |
| Which items are blocked today? | Daily or per the team's coordination cadence | Unblock, reduce WIP, adjust in-progress work |
| Is deployment quality degrading? | Continuously and upon incidents | Detect, respond, fix, and recover |
| Is review/CI flow improving? | Weekly or every few periods | Compare age, cycle time, quality, then test improvements |
| Is the Sprint Goal still achievable? | During the Sprint, including Developers' Daily Scrum | Adjust Sprint Backlog and discuss scope when needed |
| Is the Product Goal progressing? | Per product learning loop, with enough time for outcomes | Analyze cohorts, feedback, and reprioritize |
| Did the experiment create value? | When data qualifies per experiment design | Decide to keep, modify, stop, or continue testing |

Cadences are **suggestions**. For a severe security incident, you cannot wait for a weekly meeting; for three-month retention, do not evaluate after one day.

### 22.2. What Should a Metric Review Meeting End With?

Discussion template:

1. **Question:** What problem are we investigating?
2. **Evidence:** Which metric, definition, and timeframe?
3. **Context:** What changed in the product, team, and data?
4. **Causal hypotheses:** How can they be tested?
5. **Decision:** What to do, stop, or keep testing?
6. **Guardrails:** What risks need monitoring?
7. **Review point:** When will evidence be ready for the next adjustment?

A dashboard should not spawn extra meetings if the team already has suitable Scrum/Kanban cadences. **The output must be action and learning**, not report slide count.

## 23. Who Decides and Who Owns Measurement Quality?

In Scrum, the Product Owner is accountable for maximizing value and effective Product Backlog management; Developers are accountable for creating a Done Increment; the Scrum Master supports Scrum effectiveness. However, **Scrum does not prescribe a mandatory "metric owner" title**.

| Activity | Suitable collaboration |
| --- | --- |
| Defining product outcomes and value questions | Product Owner collaborating with Developers and stakeholders |
| Defining workflow and workflow data | People doing the work aligning on boundaries |
| Measuring quality and technical capability | Developers, testing, operations, security per expertise |
| Verifying data rights and usage limits | Data, security/legal authorities as needed |
| Checking event/query reliability | Data/analytics owners together with the product team |
| Prioritizing the Product Backlog | Product Owner informed by stakeholders |
| Adjusting Sprint plans toward the Sprint Goal | Developers, collaborating with the Product Owner when scope is affected |
| Making flow policy changes | Relevant team under organizational authority |

**Whoever maintains the dashboard does not automatically hold decision authority over the Product Owner**, and decision-makers should not ask to alter numbers to justify a pre-made choice.

### 23.1. Appropriate Level of Transparency

A short decision log entry might include:

~~~text
Question: Why did 7-day activation not rise even though conversion increased?
Evidence: Mature 7-day cohorts; activation 60% -> 61%;
          lesson-open errors 1.2% -> 2.1% (illustrative sample)
Limitations: Cause not established; need to verify event sources
Hypothesis: Learners are blocked or struggling to find the open-lesson button
Decision: Prioritize investigating post-enrollment flow, fix lesson-open errors
Guardrails: Do not increase enrollment errors or access-permission violations
Review point: After one improvement cycle and sufficiently mature cohorts
~~~

Such a record clarifies **how metrics informed the decision**; it does not turn correlational numbers into causal claims.

## 24. Common Misconceptions in Agile Measurement

**1. "The more KPIs, the better the management."** Many numbers can obscure core questions. Start from decisions.

**2. "A green dashboard means product success."** Process metrics can look good while user outcomes fail to improve.

**3. "Velocity is a mandatory productivity metric in Scrum."** Scrum does not require story points or velocity; use them only if helpful for internal forecasting.

**4. "You can compare velocity between two teams."** Teams size points differently and have different contexts; direct comparison misleads.

**5. "Increasing Done stories definitely creates more value."** Small, easy items can be plentiful without solving the main problem.

**6. "Cycle Time of Done items represents all work."** Unfinished difficult items require checking Work Item Age to avoid bias.

**7. "An item at 90% of SLE is 90% finished."** Work item age and percentage complete are different things.

**8. "P85 SLE is a promise that every item must finish on time."** SLE expresses an expectation over a distribution, not an SLA or absolute deadline.

**9. "Average throughput alone accurately forecasts a launch date."** Variability, item types, scope changes, and uncertainty must be included.

**10. "Little's Law gives P85."** It relates averages under appropriate conditions, not percentiles.

**11. "Higher conversion guarantees higher learning outcomes."** Enrollees might never open a lesson or might pick the wrong course.

**12. "A 5% increase and a 5-percentage-point increase are the same."** They are different expressions and must be stated accurately.

**13. "Today's enrolled cohort already counts toward 7-day activation."** Insufficient observation time artificially depresses the rate.

**14. "Fewer reported bugs mean better quality."** The system might lack monitoring or discourage logging bugs.

**15. "A green pipeline guarantees zero bugs."** It only proves configured checks passed under their conditions.

**16. "100% coverage means every behavior is tested."** Coverage does not prove business correctness, security, or integration.

**17. "Commit counts can rank Developers."** Commits do not directly measure quality, value, or collaboration.

**18. "A small sample showing 85% proves future probability is exactly 85%."** Sample size, variability, and representativeness must be considered.

**19. "A before/after difference proves the change caused the result."** Seasonality, segments, and measurement changes can explain differences.

**20. "If a metric misses target, just adjust the threshold to green."** Threshold changes require rationale and recorded history, not hiding risk.

**21. "To lower WIP, just move tickets to another column."** WIP boundaries and real work must stay consistent; relabeling does not remove queues.

**22. "Done counts as soon as coding finishes."** In Scrum, an Increment must meet DoD regardless of reporting labels.

**23. "When overdue, lower DoD to boost throughput."** That is perverse optimization pushing risk onto users.

**24. "Metrics are only for reporting to management."** Teams use data to self-adjust ways of working and learn at the system level.

**25. "Anyone with high item age is a poor performer."** Item age reflects queues and dependencies, not personal capability scores.

**26. "Collected data can automatically be used for any purpose."** Privacy, purpose, and usage limits must be respected.

**27. "One rising metric is enough to expand a rollout."** Quality, risks, guardrails, and context are needed.

**28. "Change goals every week so metrics stay green."** Continuity of definitions enables learning from trends; changes need justification.

## 25. Calculation and Metric Selection Exercises

A team is improving an online learning platform's enrollment flow. **Hypothetical** data:

### Set A — Workflow

20 cycle times of similar Done stories, in working days:

~~~text
2, 3, 3, 4, 4, 5, 5, 5, 6, 6,
6, 7, 7, 8, 8, 9, 10, 11, 13, 18
~~~

Current WIP is 8 items; three notable items:

| Item | Age | Status |
| --- | ---: | --- |
| A — Enrollment confirmation | 9 days | Awaiting review |
| B — Enrollment sync | 12 days | Blocked by integration environment |
| C — Level badge | 3 days | In testing |

Throughput over the last four weeks: **3, 5, 2, 6 items/week**.

### Set B — Product and Quality

| Metric | Before improvement | After improvement |
| --- | ---: | ---: |
| Eligible users viewing course details | 600 | 600 |
| Users completing enrollment | 180 | 210 |
| 7-day activation for mature cohorts | 96/160 | 105/150 |
| Lesson-open error rate | 1.2% | 2.1% |

### Questions

1. If the Product Owner asks "are learners starting to learn more easily?", which **primary metric** should be chosen? Which metrics are diagnostics and guardrails?
2. What are before and after conversion rates? What is the increase in **percentage points** and **relative** percentage?
3. What are before and after activation rates? Can we conclude the UI change caused the increase?
4. Calculate **P85 and P95** of cycle time using nearest-rank.
5. With a hypothetical SLE of **85% in 10 days**, how should items A and B be read? Can exact remaining time be known?
6. What is the four-week average throughput? With 20 items remaining, what is the rough reference point in weeks? Why is it not a promise?
7. If lesson-open errors rose from 1.2% to 2.1%, what should the team do before declaring the improvement successful?
8. Name **two perverse gaming behaviors** that could arise if leadership pressures the team to "increase Done count and reduce bug count."
9. Choose an improvement for the review/CI queue and state the metrics to evaluate it along with guardrails.
10. Write a three-sentence data-driven decision stating **observed results, limitations, and actions**.

### Suggested Solutions

**Question 1:** **7-day activation** can be the primary outcome metric if the goal is starting to learn. Conversion and lesson-open errors are diagnostic signals; error rate, data safety, and support feedback are guardrails. Verify event quality and cohort maturity.

**Question 2:** Before conversion is \(180/600=30\%\), after is \(210/600=35\%\). Increase is **5 percentage points**; relative increase is \(5/30\times100\%\approx16{,}7\%\). Avoid saying simply "up 5%" to prevent confusion.

**Question 3:** Before \(96/160=60\%\); after \(105/150=70\%\), a **10-percentage-point** difference. These are two observed rates from different cohorts; they do not prove the UI was the cause.

**Question 4:** With \(n=20\), P85 position = \(\lceil0{,}85\times20\rceil=17\), 17th value is **10 days**. P95 position = \(\lceil0{,}95\times20\rceil=19\), 19th value is **13 days**.

**Question 5:** A at 9 days is nearing the reference mark, so prioritize checking the review queue and how to finish it. B at 12 days has exceeded the mark, requiring unblocking the integration environment and communicating risk. **You cannot subtract current age from 10 to infer remaining time**, nor assign P85 as an individual lateness probability for a specific item.

**Question 6:** Average throughput \((3+5+2+6)/4=4\) items/week; 20/4 = **5 weeks** is a rough reference. Data fluctuates widely, backlog may change, and items are not fully homogeneous; forecasting must include uncertainty.

**Question 7:** Check request counts, error definitions, data reliability, and technical causes. Do not expand rollout merely because conversion is higher if quality guardrails deteriorate.

**Question 8:** Splitting items into meaningless tickets or marking Done before meeting DoD; lowering bug counts by not logging them, relabeling them, or skipping defect-finding tests. These are examples of optimizing numbers to the detriment of real goals.

**Question 9:** Try smaller PRs and collaborative review before pulling new PBIs; measure **review wait time**, Work Item Age in the wait column, and Cycle Time to DoD; guardrails are regression bugs or review quality not degrading.

**Question 10 — Sample answer:**

> "Across two mature cohorts, conversion rose from 30% to 35% and activation from 60% to 70%, yet lesson-open errors also rose from 1.2% to 2.1%. These figures do not prove causality from the UI, and event definitions plus cohort differences must be verified. The team will prioritize investigating lesson-open errors, pilot a small-scope post-enrollment path improvement, and re-evaluate activation and guardrails before scaling."

### Extension Exercise

Pick a real team question such as "Why do PBIs keep waiting long for testing?" and write a **Metric Brief** using the template in the next section. After one or two review cycles, answer: did the metric help **change a specific decision** or merely add another report?

## 26. Ready-to-Use Metric Brief Template

~~~text
Measurement name:
  ...

User goal / value:
  ...

Decision to support and accountable owner:
  ...

Specific question:
  ...

Current hypothesis:
  ...

Primary metric, formula, and unit:
  ...

Start/finish points, cohort, or item type:
  ...

Data sources and reliability checks:
  ...

Guardrails and mandatory obligations:
  ...

Review timing/cadence:
  ...

Signals that trigger investigation or plan change:
  ...

What must not be inferred from the metric:
  ...

Trial action, collaborators, and evaluation milestone:
  ...
~~~

### 26.1. Short Example Filled In for Review Queues

> **Goal:** Reduce time to a Done Increment while maintaining quality.  
> **Decision:** Should we limit WIP in development and organize earlier reviews?  
> **Question:** How long do items wait before review; are queues increasing Cycle Time?  
> **Metric:** Item age in Review, review wait time, end-to-end Cycle Time; counted in working days with agreed boundaries.  
> **Guardrails:** Integration defects, regression defects, and DoD must not worsen.  
> **Experiment:** Prioritize finishing long-waiting items together, split PRs smaller, review after a few weeks.  
> **Do not infer:** Someone with a long-waiting PR is a poor performer.

## 27. Checklist for Choosing Metrics by Question and Decision

### Clarify What Needs to Be Known

1. **Goal:** Is there a meaningful product or workflow result?
2. **Decision-maker:** Who will use the result, and within what authority?
3. **Question:** Is the question specific enough to be verifiable?
4. **Action:** If the metric changes, which plan could change?
5. **Right level:** Do we need outcome, flow, quality, technical, or forecasting metrics?
6. **Proxy:** If using a proxy measurement, has the team stated its limitations?

### Define the Measurement

7. **Formula:** Are numerator, denominator, unit, and rounding rule clear?
8. **Workflow:** Are Start/Done and time-counting rules consistent?
9. **Cohort:** Are subjects without sufficient observation time properly separated?
10. **Item type:** Are urgent bugs, standard stories, and research spikes mixed into one distribution?
11. **Data source:** Can raw events or initial states be audited?
12. **Reliability:** Are there missing data, duplicates, clock drift, or schema changes?
13. **Data rights:** Are collection and usage within authorized scope?

### Interpret and Balance

14. **Context:** Are product changes, seasonality, work types, WIP, and risks considered?
15. **Distribution:** Are variability and the tail examined instead of just averages?
16. **Unfinished WIP:** Is Work Item Age reviewed, not only Done items?
17. **Uncertainty:** Are sample size and forecasting limits stated explicitly?
18. **Causality:** Are before/after differences prevented from being mistaken for causal conclusions?
19. **Guardrails:** Are there metrics detecting side effects of optimization?
20. **Goodhart:** If the metric became a rigid quota, how might people game it?
21. **DoD:** Is necessary quality protected rather than traded off for prettier numbers?

### Turn Into Decisions

22. **Experiment:** Can a small, bounded action be chosen to learn?
23. **Owner:** Is someone actively reviewing evidence and coordinating?
24. **Cadence:** Does review frequency match the speed at which signals emerge?
25. **Transparency:** Do conclusions distinguish observations, hypotheses, and decisions?
26. **Comparability:** When a metric definition changes, is history preserved?
27. **Improvement:** After reviewing, did the team actually change a decision or just make a new report?

## 28. Summary: Measure to Learn and Act

No single set of metrics turns every team into an Agile team. Measurement adds value when **the right question is asked first**, data is sufficiently reliable, and results lead to a responsible decision.

| When starting from metrics | When starting from questions and decisions |
| --- | --- |
| "Velocity must go up!" | "What is delaying valuable Increments?" |
| "Increase Done story count!" | "Which WIP reduction or queue clearing helps truly finish work?" |
| "Conversion rose, the product succeeded!" | "Are learners starting and continuing to learn better?" |
| "Green pipeline, must be bug-free!" | "Which risk boundaries have been verified?" |
| "P85 is the required Done date for everything!" | "How does historical distribution inform expectations and identify aging items?" |
| "Better numbers after a change prove causality!" | "What other factors exist, and how can we verify causality?" |
| "Use KPIs to rank workers." | "Which stages, dependencies, and agreements need improvement?" |
| "The report has many charts." | "What did the team decide, test, and learn?" |

**Takeaway:** **Goal → Decision → Question → Metric → Evidence → Action → Learning** is a loop, not a fixed KPI checklist. In **AGILE_DEVELOPMENT**, workflow metrics support Kanban and forecasting; signals around the Sprint Goal, Increment, and DoD keep Scrum focused on value and quality; testing, CI, and operational observability support XP; user outcomes and feedback help the Product Backlog adapt. Measuring **what truly matters, with clear boundaries, guardrails, and stated uncertainty** helps teams deliver Increments more reliably and improve continuously without turning numbers into the final goal.

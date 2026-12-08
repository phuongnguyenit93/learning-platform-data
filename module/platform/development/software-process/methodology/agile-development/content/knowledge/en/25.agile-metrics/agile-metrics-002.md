# Distinguishing Activities, Outputs, Outcomes, and Impacts

## 1. Does Doing a Lot of Work Mean Creating a Lot of Value?

An online learning platform development team reports after one month:

- Held 18 stakeholder discussions.
- Completed 34 tasks and 12 user stories.
- Deployed 9 times to production.
- Released the **"Continue Learning"** feature, showing the most recent lesson and a reopen button.
- Yet the number of learners actually returning to study after an interruption barely changed.

The team worked hard and delivered software. However, the report above **does not prove** they improved study habits or helped learners progress. If the original goal was to help learners sustain their studies, what needs to be checked is not only **how much work was done**, but also **what behavior changed and whether that change created lasting benefits**.

This is the core issue of **Agile measurement**. Because Agile emphasizes early feedback, incremental delivery, and continuous improvement, teams need signals showing whether **work is leading to real value**. Tracking only meetings, story points, or deployment counts easily creates an illusion of progress while missing the product goal.

A useful approach is to distinguish four levels:

1. **Activity:** What actions is the team performing?
2. **Output:** What did the team build and deliver?
3. **Outcome:** What changed for users, customers, or the organization because of the solution?
4. **Impact:** What broader, longer-term benefit or shift do those outcomes contribute to?

The four levels are connected, yet **one does not automatically follow from another**. An activity may fail to produce a useful output; a released feature may fail to change behavior; a short-term outcome may fail to yield the desired long-term impact.

This lesson belongs to the **Agile Metrics** chapter of the **AGILE_DEVELOPMENT** module, connecting Agile values and principles, user stories, backlog, Scrum, Kanban, XP, and workflow metrics. The aim is knowing how to **choose the right measurement questions** rather than optimizing a number detached from product value.

### Learning Outcomes

After this lesson, learners can:

- Classify and clearly explain **activity, output, outcome, and impact** in software development.
- Distinguish activity and workflow metrics from evidence of user value.
- Build a **value hypothesis chain (logic model / theory of change)** from technical work to long-term goals.
- Define outcome measurements using **numerator, denominator, user population, timeframe, data source, and exclusion rules**.
- Use baselines, cohorts, protective metrics (**guardrails**), and experiments to interpret changes responsibly.
- Recognize risks of metric gaming, Goodhart's law, confusing correlation with causation, and vanity dashboard goals.
- Integrate measurement into the Product Backlog, Sprint Review, Kanban, and product feedback loops without turning data into a tool for ranking people.

## 2. Four Measurement Levels: Definitions and Core Questions

| Level | Meaning | Typical questions | Learning platform example |
|---|---|---|---|
| **Activity** | Work and actions performed toward a goal. | What did we do, and how did we use capacity? | Learner interviews, refinement, flow design, coding, testing, deployment. |
| **Output** | Deliverables, capabilities, or artifacts produced from activities. | Specifically what was built or handed to recipients? | Integrated and released "Continue Learning" feature; progress-saving API; new guide. |
| **Outcome** | Meaningful change in behavior, capability, experience, or state of the target audience. | After using the solution, what is actually different? | Share of learners returning to in-progress lessons rises; time to find prior lesson drops. |
| **Impact** | Broader, typically long-term shift tied to strategic or social/business goals. | What sustainable benefit does that change contribute to? | Learners complete learning paths with higher quality, improve skills, and gain sustainable learning access. |

This is a **useful analytical framework**, not the sole taxonomy used by all organizations with identical terminology. Some logic models add an **input (resources)** level, while some call near-term results **short-term outcomes** and distant ones **long-term outcomes/impact**. When using it, teams should **define terms clearly within their context**.

### 2.1. Input Differs from Activity

To complete the causal chain, one can add:

- **Input — resources:** time, budget, people, tools, infrastructure, data.
- **Activity — work performed:** actions using those resources to discover, build, test, and coordinate.

For example, "the team has 5 engineers and a test environment" is an input. "Running integration tests for the continue-learning flow" is an activity. Neither is an output or an outcome for learners.

### 2.2. Output Is Not Guaranteed to Be Used

"Feature released" is important evidence of **capability provided**, but does not mean users know about it, can access it, or use it.

A team might deliver all 10 planned features while only 2 produce the desired behavior. That is not necessarily proof that all other work was useless: discovery or infrastructure items may reduce risk. Still, teams must **distinguish intentional outputs from proven value**.

### 2.3. Outcome Does Not Necessarily Mean Revenue

An outcome can be:

- Learners find desired content more easily.
- Users complete a task in fewer steps with fewer errors.
- Support reduces ticket handling time thanks to accurate data.
- Customers retain usage because the service is more reliable.
- A user group that previously faced barriers can now use the product.
- Operations staff recover from incidents faster and more safely.

The common thread is that **actual state or behavior changes**, not merely that a new artifact appears.

### 2.4. Impact Is Usually Broad and Hard to Attribute to One Feature

"Improving learners' programming competence" is a long-term goal. Study-return rate may contribute, yet many factors matter: content quality, free time, motivation, instructor support, starting skill level, and device conditions.

Therefore, when evaluating impact, teams should say **"contributes to"** rather than assuming **"feature X caused all of impact Y."**

## 3. Causal Chain: Work Is a Hypothesis, Not a Guarantee

A **logic model** connects the levels to represent the hypothesis of why current work might lead to value:

~~~mermaid
flowchart LR
    A["Input: people, time, data"] --> B["Activity: research, build, test"]
    B --> C["Output: delivered capability"]
    C --> D["Outcome: changed behavior/experience"]
    D --> E["Impact: long-term benefit"]
    F["Assumption: users notice and use feature"] -.-> D
    G["External conditions: content, devices, study time"] -.-> E
    D --> H["Feedback, adjust Product Backlog"]
    H --> B
~~~

The arrows represent **hypotheses to test**, not guaranteed cause-and-effect.

For example:

> If we add an easy-to-find "Continue Learning" button (output), learners will spend less effort locating their in-progress lesson and return to study sessions more often (outcome), thereby contributing to higher learning-path completion progress and quality over the long term (impact).

This hypothesis only holds if multiple conditions are simultaneously met:

1. Learners genuinely struggled to find their previous lesson.
2. The new button is seen and understood correctly.
3. Progress is saved accurately and does not route to the wrong lesson.
4. The feature is fast enough, accessible, and secure.
5. Returning to the lesson contributes to continuing study, not just extra clicks.
6. Other factors do not cancel out the benefit, such as poorly matched content.

### 3.1. Failures at Different Arrows Require Different Decisions

| Failure point | Signs | Questions to ask |
|---|---|---|
| **Activity → Output** | Many meetings/PRs yet no usable feature. | Is the bottleneck understanding requirements, WIP, integration, quality, or dependencies? |
| **Output → Outcome** | Released, yet few see/use it and behavior does not change. | Do users actually have that problem? Is the solution discoverable and clear? |
| **Outcome → Impact** | Return visits rise yet learning competence or retention does not improve. | Is the measured outcome truly a lever for the long-term goal? |
| **Measurement → Conclusion** | Dashboard rises yet data is untrustworthy. | Are there instrumentation bugs, denominator shifts, definition changes, seasonality, or selection bias? |

This thinking helps the team **choose the next experiment** instead of reflexively adding more feature tickets.

## 4. How to Identify Which Level a Metric Belongs To

Do not classify solely by a metric's name. Ask about the **subject, phenomenon, and decision** the metric represents.

### 4.1. Four Quick Check Questions

1. **Activity:** "Does this number tell how much work we did or how much effort we spent?"
2. **Output:** "Does this number count concrete things or capabilities created, delivered, or provided?"
3. **Outcome:** "Does this number show someone is able to do something differently than before or receives a direct benefit?"
4. **Impact:** "Does this number reflect a broader, more durable benefit toward strategic or community goals?"

For instance, "number of lessons written" is an output; "learners understanding concepts and applying them correctly" is an outcome; "sustainably improved career capability" can be an impact.

### 4.2. The Same Measurement Can Change Roles by Goal

**Feature usage count** is typically an adoption signal, sometimes treated as a **near-term outcome** if the goal is encouraging users to perform a specific behavior. Yet if the real goal is helping learners finish lessons faster, clicks are merely a **proxy** and might increase because the UI is confusing.

**Support team ticket-handling time** can be an outcome for an internal tooling improvement, yet only an operational metric relative to a broader goal like customer experience.

Thus, when classifying, state the **goal and system boundaries** rather than forcing every metric into an immutable box.

## 5. End-to-End Example: The "Continue Learning" Feature

### 5.1. Product Problem

A learning platform receives feedback that learners often abandon learning paths because after a few days they forget which lesson they were on. The team wants to reduce return friction, though it is not yet certain this is the main cause of drop-off.

**Illustrative Product Goal:**

> Help learners maintain progress along a suitable path by returning to in-progress content easily and reliably.

A hypothesis:

> If the system displays the exact most recent lesson and lets learners resume in one clear action, the rate of learners returning to study within a week after a break will increase.

### 5.2. Four-Level Breakdown Table

| Level | Example | Illustrative unit of measure |
|---|---|---|
| **Input** | Two engineers, one designer, valid progress data, test environment. | Available capacity and resources, not a success score. |
| **Activity** | Interview 12 learners, test prototypes, write API, accessibility test, run CI. | Interview count, research/verification activities. |
| **Output** | "Continue Learning" component meets DoD, enabled for trial group. | Feature readiness, % given access to capability. |
| **Near-term outcome** | Learners locate prior lesson faster, fewer wrong-lesson searches. | Median time to prior lesson, task completion rate. |
| **Product outcome** | More eligible learners genuinely return to learn within 7 days. | Meaningful return-to-study rate by cohort. |
| **Impact** | Learners sustain study, improving path completion/learning quality and long-term value. | Learning-result changes, durable retention, appropriate strategic metrics. |

This example separates **near-term and further outcomes** to clarify that even within the outcome layer there are multiple depths. Impact is usually a long-term destination, not something claimable one week after release.

### 5.3. What Remains Unproven?

Even if the feature appears and click rates are high:

- Clicks may rise because the button is more prominent, while learners still exit immediately.
- Learners may return because of upcoming exams or new notifications, not only the feature.
- Already highly motivated users might be the only ones using the button.
- Session counts rise while meaningful study duration or quiz scores do not.
- Keyboard or older-device users may be unable to access the feature.

**A completed output is an important step, but not sufficient proof of outcome or impact.**

## 6. Writing Outcome-Oriented Goals Instead of Task Lists

Compare two phrasings:

**Approach A — activity/output focused:**

> This month hold 10 interviews, finish 15 stories, and launch the "Continue Learning" button.

**Approach B — outcome focused:**

> Across two eligible learner cohorts, increase the rate of returning to an in-progress lesson within 7 days from the verified baseline to the target level, without increasing progress-recovery errors or accessibility barriers.

Approach B is closer to value, yet must be **quantified from trustworthy data and adjusted to reality**. Do not invent an arbitrarily high target and force the team to "hit it at all costs."

### 6.1. A Good Outcome Needs Three Layers of Information

1. **Who?** Which user group or subject?
2. **What changes?** Which behavior, experience, or state should improve?
3. **Under what conditions?** Timeframe, baseline, target level, and quality constraints.

For example:

> For learners with an in-progress course and valid access permissions, increase the rate of completing at least one meaningful learning activity within seven days after returning, compared to an appropriate baseline cohort, without increasing progress-loss errors.

Here, **meaningful learning activity** must be defined—for instance, completing a content unit or a verified practice exercise. Counting mere page opens may not reflect actual learning.

### 6.2. Separate Solution Hypotheses from the Goal

Goal: *help learners return to meaningful study*.

Solution hypothesis A: "Continue Learning" button.

Solution hypothesis B: optional, well-timed study reminder email.

Solution hypothesis C: fixing progress-recovery bugs.

If data shows B or C solves the problem better than A, the team can change the Product Backlog without losing the **outcome goal**. This is the key difference between **committing to a problem and outcome** versus **rigidly committing to a pre-selected feature**.

## 7. Where Do Common Agile Metrics Sit Across the Levels?

Scrum, Kanban, XP, and DevOps provide many useful measurements for **delivery capability, quality, and reliability**. Most of them **are not automatically user outcomes**.

| Metric | Typically describes | Used to ask | Does not prove |
|---|---|---|---|
| **Meeting/interview count** | Discovery or coordination activity. | What learning activities were conducted? | Understanding the right problem or having impact. |
| **Commit/PR count** | Trace of development activity. | How is code flow and review demand behaving? | Human productivity or quality. |
| **Done PBI/story count** | Work output meeting completion criteria. | How many items finished under policy? | Real value or changed user behavior. |
| **Velocity/story points** | Planning signal inside a team using estimation. | Can the team's relative capacity be forecasted in a stable context? | Cross-team performance comparison or outcomes. |
| **Throughput** | Work items completed in a period. | Is completion flow stable? | Whether those work items created the right value. |
| **Cycle time** | Time from work starting to Done per definition. | Where are bottlenecks or waits? | Long-term product impact. |
| **Work in Progress (WIP)** | Items currently in an unfinished state. | Is the team starting too much work? | Whether users achieved their goal. |
| **Work item age** | Age of an item not yet Done. | Which item is at risk of unusual delay? | That a finished feature will succeed. |
| **Deployment frequency** | Deployment cadence per measurement definition. | How flexible is shipping changes to the target environment? | Whether users use it and get value. |
| **Lead time for changes** | Time from code change to production per common DORA scope. | How is waiting across build/test/deploy? | Total time from need to outcome. |
| **Change failure / recovery** | Change stability and recovery capability. | Are deployments safe and reliable? | Whether the feature creates desired benefits. |
| **Meaningful study-return rate** | Behavioral outcome within measurement scope. | Are learners returning to study more? | That the specific feature alone caused the change. |
| **Sustained learning competence over time** | May reflect impact within a sufficiently credible study scope. | Are learners progressing sustainably? | Cannot claim causality without proper evaluation design. |

### 7.1. Flow Metrics Are Value-Enabling Capabilities

Kanban focuses on **visualizing work, managing WIP, and completion flow**. If cycle time drops, a team can gather feedback faster or fix defects sooner; this is an important capability enabling outcomes. Yet **lower cycle time does not equal higher outcomes**.

For example, a team finishes small stories 30% faster while building changes few people need. Workflow became more efficient by one measure, while **effectiveness of product choices** still needs improvement.

### 7.2. Velocity Is Not a Measure of Value

**Story points** typically describe a local relative estimate within one team; different teams estimate and split PBIs differently.

An increase in velocity from 30 to 45 could stem from:

- The team learning to split stories smaller.
- Changing estimation rules.
- New phase items being less complex.
- Actually removing blockers.
- Lowering quality to mark more items Done.

You cannot conclude "value rose 50%" from that number. **Do not use velocity to rank teams or impose individual productivity quotas.**

### 7.3. Quality and Reliability Are Often Guardrails

Metrics like data error rate, severe incident count, or recovery time can be an **outcome of a reliability improvement program**. In the "Continue Learning" feature, those metrics typically act as **guardrails**: ensuring higher engagement does not come at the expense of safety and quality.

Classification depends on the **specific governance question**, not just the metric's name.

## 8. Separating Leading and Lagging Indicators from the Four Levels

Two pairs of concepts are frequently conflated:

- **Activity–Output–Outcome–Impact:** describes **position in the value-creation chain**.
- **Leading–Lagging indicators:** describes **signals that predict or reflect results**, depending on the relationship and timeframe examined.

They are not two names for the same thing.

| Example | Typical level | Leading or lagging signal for which goal? |
|---|---|---|
| User interview turnaround time | Activity/process. | Can lead discovery completion time, does not yet prove the right need. |
| Share of learners seeing "Continue Learning" button | Output reach / behavioral entry. | Leads button usage likelihood, not necessarily learning. |
| Completion rate of a learning activity after returning | Outcome. | Result of the current experience; can be an early indicator for path completion. |
| Learning path completion rate after several months | Long-term outcome or impact depending on model. | Lagging relative to this week's UI change. |
| Progress-loss error rate | Quality/guardrail. | Reflects errors that occurred; also an early warning for dropout risk. |

A metric should only be called a **leading indicator** when there is a reasonable hypothesis or evidence that it helps predict the desired result. Otherwise, "leading" is just a label creating false certainty.

### 8.1. Early Signals Must Not Replace the Destination

For instance, clicks on "Continue Learning" surge on day one. That is a useful signal that the feature is discoverable. Yet if learners do not subsequently start or finish any lesson, the team must revise its understanding: **clicks are not the end goal**.

## 9. Defining Outcome Metrics Clearly Enough for Two People to Compute the Same Number

A phrase like "increase study-return rate" is not clear enough to design measurement. Specify:

1. **Subject:** Which learners are eligible to be counted?
2. **Events:** What counts as "return," "study," and "complete"?
3. **Denominator:** All enrollees, people with in-progress lessons, people eligible to see the feature, or people who clicked?
4. **Numerator:** Who actually met the result criteria?
5. **Timeframe:** 1 day, 7 days, 28 days, or after a study term?
6. **Cohort:** How is the user group defined by time or attributes?
7. **Exclusions:** Test accounts, bots, learners who already finished the course, lost-tracking cases?
8. **Segments:** Device, course group, assistive-technology experience, proficiency level, or relevant access channel?
9. **Source and reliability:** Are events logged client-side or server-side; can data be lost or duplicated?
10. **Decision:** What action will this result drive?

### 9.1. Example Operational Definition

**Metric name:** 7-day meaningful study-return rate.

**Subject:** Authenticated learners with at least one started but unfinished lesson, valid content access, and belonging to the measured cohort.

**Numerator:** Number of cohort learners completing at least one verified learning activity within 7 days of the defined trigger point.

**Denominator:** Total eligible learners in the cohort at the trigger point; each person counted once.

**Exclusions:** Test accounts, bots, users who lost content access, or cases lacking reliable data per policy.

**Segments to check:** Device, UI version, course type, pause duration, and groups with/without access to the feature.

**Measurement warning:** Events sent solely from the frontend may be lost due to network drops; a "page opened" event does not prove learning took place.

### 9.2. Numerator and Denominator Must Belong to the Same Population

If the numerator counts learners who **clicked** and returned, while the denominator counts **all enrolled learners**, the rate can be misread. If the denominator includes only clickers, it measures **post-click conversion**, not the outcome across the whole eligible group.

You cannot change the denominator between periods and interpret the shift as a real behavioral change.

### 9.3. Timeframes Must Match Behavior

A feature launched yesterday cannot immediately be judged by "90-day course completion rate." Only cohorts with **sufficient observation time** qualify for the 90-day metric.

For newer cohorts that have not completed the window, report them as **immature cohorts** or wait for sufficient data rather than mixing them into the denominator and treating them as failures.

## 10. Numbers Exercise: What Does an 8-Percentage-Point Improvement Mean?

Suppose two relatively comparable cohorts are followed for a full 7 days:

| Illustrative figure | Before cohort | After cohort |
|---|---:|---:|
| Eligible learners | 1,000 | 1,000 |
| Learners returning to meaningful study within 7 days | 240 | 320 |
| Study-return rate | 24% | 32% |

Calculations:

~~~text
Before rate = 240 / 1,000 × 100% = 24%
After rate  = 320 / 1,000 × 100% = 32%

Absolute change = 32% - 24% = 8 percentage points
Relative change = (32% - 24%) / 24% × 100%
               ≈ 33.3%
~~~

Saying "up 8%" is **ambiguous** and potentially inaccurate: increasing by **8 percentage points** differs from increasing by **8 percent relatively**.

### 10.1. These Numbers Do Not Prove Causality

Even though the rate rose from 24% to 32%, you still cannot claim "Continue Learning" **caused** all of that increase. Between two cohorts, differences could exist in:

- Share of new learners versus learners with established study habits.
- Course difficulty, content quality, exam schedules.
- Concurrent communications or study reminders.
- Devices, network connectivity, and seasonality.
- Changes in event logging or criteria for "learning activity."

The signal justifies **further investigation and considering controlled expansion**, while causal inference requires a more suitable evaluation design.

### 10.2. Counting People vs. Counting Events

If one learner opens a lesson 15 times, open **events** jump sharply yet only **one learner** counts toward the return-rate metric. Specify whether the unit is **users, sessions, events, or orders**.

For a goal like "learners helped," counting only events can skew toward heavy users and hide struggling learner groups.

### 10.3. Distinguish Improvement from Target

The 24% baseline is initial data. A 32% target, if chosen, may be a **hypothetical target**. The observed 32% result is **actual**. Do not conflate:

- **Baseline:** Prior state for comparison.
- **Target:** Desired goal or success hypothesis.
- **Actual:** Observed value.
- **Uncertainty:** Uncertainty due to sampling, measurement, and external factors.

Hitting a target still requires checking guardrails and business meaning; missing a target can still generate valuable learning.

## 11. Measuring the Journey Instead of Only a Final Rate

An outcome can be affected at multiple steps. A **funnel** helps identify which stage creates friction.

Example "Continue Learning" journey:

~~~mermaid
flowchart TD
    A["Eligible learners"] --> B["Saw Continue Learning option"]
    B --> C["Activated option"]
    C --> D["Correct-progress lesson opened"]
    D --> E["Completed meaningful learning activity"]
    E --> F["Continued studying in subsequent weeks"]
~~~

### 11.1. Hypothetical Funnel Example

| Step | Unique learners |
|---|---:|
| Eligible in cohort | 1,000 |
| Actually shown the button | 800 |
| Activated the button | 500 |
| Opened correct saved-progress lesson | 470 |
| Completed at least one learning activity in window | 320 |

Calculable rates:

- **Reach rate:** 800 / 1,000 = **80%**.
- **Activation rate given seen:** 500 / 800 = **62.5%**.
- **Correct-lesson open rate given activated:** 470 / 500 = **94%**.
- **Activity completion rate given correct open:** 320 / 470 ≈ **68.1%**.
- **Outcome rate over total eligible cohort:** 320 / 1,000 = **32%**.

**All numbers above are hypothetical.** In a real system, ensure every step uses the same cohort/measurement window and counts each person accurately; otherwise a funnel becomes meaningless.

### 11.2. Funnels Show Where to Learn Next

If only 80% of eligible learners are shown the button, the issue may lie in feature rollout, devices, or display rules. If many see it but few click, it may be labeling or relevance. If clicks are high yet the wrong lesson opens, the issue is **progress-state/integration quality**. If the right lesson opens yet learners leave, examine **content experience and study motivation**, rather than simply making the button bigger.

Do not optimize local step rates at the expense of the end goal. A clickbait label might lift clicks while eroding trust and learning quality.

## 12. Multidimensional Outcomes and Using Guardrails

A near-term outcome close to a goal usually needs to be viewed alongside other metrics to prevent **local optimization**.

| Role | Measurement example | Why needed |
|---|---|---|
| **Primary outcome** | Share of eligible learners genuinely returning to meaningful study within 7 days. | Answers the primary value hypothesis. |
| **Supporting outcome** | Time from sign-in to opening the right in-progress lesson. | Shows whether experience friction decreased. |
| **Adoption signal** | Share of eligible users seeing/using the button. | Checks whether the feature is reached and used. |
| **Quality guardrail** | Restoring wrong position, progress data overwritten or lost. | Do not trade correctness for return rate. |
| **Performance guardrail** | p95 lesson-open latency and error rate. | Do not make learners wait longer. |
| **Accessibility guardrail** | Keyboard/screen-reader flows meeting applicable standards. | Do not raise value for one group by excluding another. |
| **Privacy/security guardrail** | No unauthorized access or data collection beyond permitted purpose. | Product feedback must not cause harm. |
| **Long-term indicator** | Quality path completion rate after weeks/months. | Tests hypothesis of contributing to impact. |

### 12.1. Guardrails Are Not Optional Secondary Metrics

For example, return rate rises from 24% to 32%, yet progress-loss errors also spike, causing learners to finish fewer lessons overall. In that case the team **cannot declare holistic success** solely because the primary outcome rose.

Guardrails help answer: **are we creating benefit within a safe, fair, and trustworthy system?**

### 12.2. Do Not Aim to Increase Every Metric

Some metrics should **decrease** (data errors, wait time), some should **increase** (task completion capability), and some should **stay within bounds** (operational load, notification rate).

For instance, increasing time spent in the app **is not always good**: learners might be spending extra time hunting for content or getting stuck in the UI.

Each metric needs a stated **desired direction of improvement and rationale**.

## 13. Cohorts, Segments, and Observation Windows

A **cohort** is a group defined by a shared condition, commonly the time of joining or reaching a state. When comparing outcomes, cohorts prevent mixing people with different exposure opportunities and observation durations.

### 13.1. Example Cohort Design

- **Cohort A:** eligible learners with an in-progress lesson in the week before feature launch.
- **Cohort B:** similar learners in the week after feature launch.
- **Follow-up window:** 7 days after the eligibility trigger.
- **Exclusion rules:** test accounts, lost content access, or unreliable tracking.
- **Check segments:** device type, course group, learner tenure, interruption length.

Two cohorts are not automatically homogeneous merely because both have 1,000 people. Inspect baseline differences and non-product changes.

### 13.2. "Calendar Time" and "Cohort Age" Differ

If a user only registered yesterday, they have not had 7 days to exhibit the behavior. Counting them as "did not return within 7 days" artificially depresses the rate.

Include only users with a **completed observation window** in finalized reports, or clearly label interim results. For long-term outcomes, waiting for cohort maturity is especially important.

### 13.3. Segment to Spot Groups Left Behind

Overall rates can rise while:

- Users on older devices have a worse experience.
- Keyboard users cannot see or activate the feature.
- One course category saves progress incorrectly.
- New learners do not understand the button label.

Therefore, after reviewing overall figures, teams should analyze **segments tied to hypotheses or risks**, while respecting privacy and avoiding inferences from tiny groups.

### 13.4. An Intuitive Example of Simpson's Paradox

Suppose return rates **within every individual course category** stay nearly flat, yet in the later period there are more learners in a category that naturally has a high return rate. The overall system average can still rise.

That **does not prove** the new feature improved behavior; it may just reflect a shift in user composition. Inspect results within comparable groups and their weights, not just one aggregate number.

## 14. Correlation Is Not Causation

A dashboard shows users who click "Continue Learning" typically complete more lessons. However, learners with high intrinsic motivation **may both click the button more and complete more lessons**, regardless of how effective the button is.

This is **selection bias**. Comparing only "clickers" against "non-clickers" makes it hard to separate the feature's effect from users' pre-existing traits.

### 14.1. Different Levels of Evidence

| Evaluation method | What can be learned? | Limitations |
|---|---|---|
| **Qualitative feedback** | Understand where users struggle and why. | Does not automatically represent all users. |
| **Before–after** | Observe changes before and after a point in time. | Vulnerable to seasonality, campaigns, cohort shifts, and external effects. |
| **Controlled cohort/segment comparison** | Understand differences across more similar groups. | Unobserved confounders may still remain. |
| **Randomized A/B test when appropriate** | Estimate impact of a change under well-controlled test conditions. | Requires valid assignment, sample size, ethical/safety conditions, time, and risk management. |
| **Long-term study/deep evaluation** | Understand the solution's contribution to further impact. | Time-consuming; outcomes depend on many external factors. |

Not every change suits an A/B test. A critical security vulnerability fix or data-loss bug fix **should not be withheld from one user group solely to have a control**, if doing so creates unacceptable risk.

### 14.2. A/B Test Example for "Continue Learning"

Suppose the organization is permitted to test a low-risk UI improvement:

1. Clearly define the eligible population and primary outcome metric upfront.
2. Consistently randomize subjects into two groups, preventing the same account from seeing two versions erratically.
3. Verify baseline balance and data logging.
4. Maintain identical security, quality, and accessibility standards across both versions.
5. Inspect results after a sufficient window; report effect size and uncertainty.
6. Check guardrails, relevant segments, and operational impact.
7. Decide to expand, modify, or stop based on total evidence.

**A result showing a difference does not equal strong enough evidence.** Attend to sample size, variability, measurement reliability, repeated peeking, and practical significance of the difference.

### 14.3. Do Not Conclude from a Single p-Value

When using statistical tests, examine **practical effect size, confidence intervals, design, and data quality**; do not merely apply a p-value threshold and label "win/loss."

A tiny change with a tight estimate may not justify investment; a change with large potential benefit but uncertain data may warrant further testing. **The goal is good product decisions**, not winning an experiment report.

## 15. Measuring Long-Term Impact and Responsibility for Impact

The outcome "learners return to study more often" may lead to the impact "better learning competence," yet that link requires separate scrutiny.

### 15.1. Distinguishing Activity Completion from Genuine Learning

"Completed 10 videos" is a **behavioral/usage progress output**, usable as a proxy for the study process. Yet it does not prove learners can apply the knowledge.

Measurements closer to impact might include:

- Accuracy on practice exercises of comparable difficulty.
- Ability to solve novel problems after a period of time.
- Knowledge retention at a subsequent assessment point.
- Completion of a meaningful learning milestone, not just minutes watched.
- Feedback from learners' real-world application, using appropriate collection methods.

No single metric completely replaces competency assessment. Teams must choose measures matching **product mission and validly collectable evidence**.

### 15.2. Impact Often Faces External Influences

For example, a learner finishes a learning path, yet whether they achieve desired career outcomes also depends on the job market, prior experience, personal circumstances, and many other factors.

If the product is designed to support career readiness, the team can aim to contribute to that outcome, while reporting **evidence-based contribution** distinctly from **causal claims exceeding the data**.

### 15.3. Weighing Unintended Impacts

A design that constantly sends study reminders might raise return rates while causing annoyance, lowering sense of control, or encouraging superficial compliance. A mechanism rewarding only completion counts might push learners to skim rapidly without understanding.

Impact evaluation should ask:

- Are users benefiting in the way they genuinely want?
- Is any group experiencing harm or disadvantage?
- Are outcomes sustainable and aligned with privacy and safety?
- Is metric gaming or unusually high operational cost emerging?

## 16. Metric Design Canvas: Designing Measurements Before Building Dashboards

To avoid having many charts with few decisions, teams can use the following metric design canvas:

| Field | Question to answer |
|---|---|
| **Decision to support** | What will the result help prioritize, continue, fix, or stop? |
| **Value goal** | What change do users/organization expect? |
| **Causal hypothesis** | Why is this output expected to create the outcome? Which assumptions could be wrong? |
| **Metric type** | Activity, output, outcome, impact, or guardrail/supporting trait? |
| **Measurement definition** | What are numerator, denominator, unit, events, and time window? |
| **Data source** | Where is it logged, and is it reliable and privacy-compliant? |
| **Baseline** | What is the initial state under the same definition? |
| **Target or threshold** | What improvement/limit is meaningful, and why? |
| **Segments/cohorts** | Who is in scope, and who might be overlooked? |
| **Guardrails** | What must not worsen as the primary metric improves? |
| **Uncertainty** | Noise, missing tracking, external factors, and design limits? |
| **Review cadence** | When is data mature and who discusses it? |
| **Action if unmet** | What to investigate before adding features or changing goals? |

### 16.1. Compact Canvas Example

~~~text
Goal: learners return to meaningful learning activities more often
Hypothesis: Continue Learning button reduces time to locate prior lesson

Output:
  Feature integrated, meets DoD, enabled for authorized group

Primary outcome:
  Share of eligible learners completing >= 1 learning activity
  within 7 days after the defined trigger point

Supporting measures:
  Button visibility rate, correct-lesson open rate, time to prior lesson

Guardrails:
  Progress-loss errors, p95 lesson open, permissions, keyboard access,
  personal data protection, and user feedback

Baseline:
  Computed on cohorts with a full 7-day window, under a fixed definition

Decision:
  Continue, adjust, or replace solution after evaluating
  sufficiently reliable data; do not equate clicks with learning
~~~

Numeric targets should be grounded in data and real value assessment; the example above does not impose an arbitrary target.

## 17. OKRs: Objectives Should Describe Outcomes, While Work Is Initiatives

**Objectives and Key Results (OKR)** is one way of expressing goals and key results that some organizations use. It is **not a mandatory requirement of Scrum, Kanban, or Agile**.

### 17.1. Distinguishing Objective, Key Result, and Initiative

| Component | Illustrative content |
|---|---|
| **Objective** | Help learners continue their learning paths smoothly and with greater motivation. |
| **Key Result 1** | Increase share of eligible learners returning to meaningful study within 7 days from verified baseline to a reasonable target level. |
| **Key Result 2** | Reduce median time from sign-in to opening the right in-progress lesson within measurement scope. |
| **Quality Key Result/guardrail** | Keep progress-loss errors and core accessibility barriers within acceptable limits. |
| **Initiative** | Journey research, improve progress persistence, design "Continue Learning" button, test with users. |

**"Launch Continue Learning button"** is usually an initiative or output, not a good outcome Key Result when the goal is changing study behavior.

### 17.2. A Goal May Need Both Delivery and Outcome

Teams can still track **output milestones** to manage dependencies and delivery capability. The key is not marking "released on date" and claiming the value goal was achieved if users received no benefit.

During high-risk discovery, **learning goals** are also valuable: verifying whether learners drop out because of trouble finding lessons or mismatched content. State the desired learning evidence, not merely interview count.

## 18. Using Metrics in Scrum, Kanban, and XP

### 18.1. Scrum: Product Goal, Sprint Goal, and Sprint Review

In Scrum:

- **Product Goal** guides the longer-term state the team wants for the product.
- **Sprint Goal** states the single important objective the Sprint aims toward.
- **Product Backlog** holds ordered work to improve the product.
- **Increment** is a usable, integrated step meeting the Definition of Done.
- **Sprint Review** is the opportunity for the Scrum Team and stakeholders to inspect results, learn from evidence, and adapt next steps.

**Example:** A Sprint Goal could be "help learners locate their exact in-progress lesson with less friction within a trial scope." Developers build a Done Increment, the team measures lesson-location time and gathers feedback. If too little time remains to observe a 7-day outcome, the Review can discuss **early signals and the plan for continued observation**, rather than fabricating premature results.

### 18.2. Kanban: Improving Workflow to Learn Sooner

Kanban uses WIP, throughput, cycle time, and work item age to make work completion visible. These metrics help reduce waiting time and increase feedback opportunities.

Yet they must connect to **"What work is being finished and does it create value?"** When WIP drops and cycle time shortens, teams can ship smaller value slices and measure outcomes sooner. If the backlog prioritizes the wrong problem, faster workflow is still insufficient.

### 18.3. XP: Technical Quality Protects Value Hypotheses

XP practices such as TDD, pair programming, continuous integration, refactoring, and small releases reduce defects and raise adaptability. These are usually **outcome-enabling capabilities**.

For example, a reliable progress-recovery test suite lowers the chance the "Continue Learning" button opens the wrong lesson. Still, unit test count alone does not prove learners actually return and progress.

### 18.4. DevOps: From Deployment to Actual Usage

Deployment frequency, lead time for changes, change failure, and recovery time help teams understand how safely they ship changes to production. They complement product metrics and **do not replace observing user behavior and impact**.

**Speed of providing capability** and **amount of value created** are related yet distinct questions.

## 19. Decision-Making When Metrics Tell Conflicting Stories

A useful dashboard must support discussion when signals **do not all rise or fall together**.

| Situation | Observation | Decision to consider |
|---|---|---|
| **High activity, low output** | Many meetings, many in-progress tasks, few Done PBIs. | Inspect WIP, blockers, input quality, dependencies, and integration. |
| **High output, low adoption** | Many features released yet few users find them. | Check need discovery, accessibility, content, and distribution paths. |
| **High adoption, low outcome** | Button clicked often, learners still drop off. | Check post-click experience, lessons, progress accuracy, and core hypothesis. |
| **Outcome up, guardrails worsen** | Return rate rises yet progress-loss errors and complaints increase. | Investigate and fix quality; consider pausing expansion per risk. |
| **Near-term outcome up, impact unclear** | Better return visits, no long-term learning competence data yet. | Continue monitoring for full windows and calibrate evidence claims. |
| **Expected impact absent** | Learners are more active yet learning results do not improve. | Revisit theory of change, proxies, and solution rather than just boosting engagement. |
| **Pretty numbers when tracking changed** | Rate jumps on the exact day event logging tools changed. | Check definition continuity and data integrity before concluding. |

### 19.1. Do Not Immediately Build More Features

An unimproved outcome may result from:

- A wrong hypothesis.
- Output unused or misused.
- Technical bugs, accessibility barriers, or performance issues.
- Broken measurement.
- Insufficient observation time.
- External shifts changing behavior.

Therefore, before adding backlog items, **identify which link in the chain lacks evidence**.

## 20. Goodhart's Law and the Risk of Turning Metrics Into Targets

An idea often summarized as: **when a measure becomes a target to maximize at all costs, it easily loses its ability to accurately reflect what it originally meant to measure**.

In software, these reactions can appear:

- Splitting one story into many tiny stories to raise Done count.
- Creating meaningless commits or deploys to boost activity metrics.
- Picking only easy work to lower average cycle time.
- Sending excessive notifications to inflate return sessions.
- Designing misleading buttons to increase clicks.
- Cutting testing or ignoring bugs to hit target velocity.
- Suppressing incident logs to make change failure rate look better.

### 20.1. Metric Gaming Is Not Always Malicious Individual Behavior

If an organization evaluates a team solely on closed ticket count, a pressured team may optimize its process to satisfy that criterion even if value falls. This is a **problem of incentive system design**, not merely one person's ethics.

### 20.2. Ways to Reduce the Risk

1. Measure **outcomes alongside guardrails**, not just one isolated target.
2. Use **metrics to ask questions**, not to attribute individual competence.
3. Keep measurement definitions clear; audit tracking changes and context.
4. Combine numbers with qualitative observation, user feedback, and product quality.
5. Avoid comparing different teams by story points, velocity, or commit counts.
6. Allow surfacing risks and undesired outcomes without unreasonable punishment.
7. Regularly ask: **"If this metric goes up, are there scenarios where users are actually worse off?"**

## 21. Data Quality and Measurement Privacy

Good decisions cannot come from untrustworthy or irresponsibly collected data.

### 21.1. Event Tracking Needs Specification

Example event:

~~~json
{
  "event_name": "learning_activity_completed",
  "event_version": 1,
  "occurred_at": "2026-11-23T10:00:00Z",
  "activity_type": "practice",
  "course_category": "programming",
  "completion_state": "verified",
  "anonymous_subject_id": "opaque-example-id"
}
~~~

**The data is only a hypothetical example**, not a mandatory structure. In real products, choose minimal fields, valid permissions, identification methods, clock accuracy, and event processing rules per organizational policy.

### 21.2. Common Measurement Errors

| Error | Effect | Mitigation |
|---|---|---|
| Sending events twice on retry. | Artificially inflates usage/completion counts. | Design idempotency keys or appropriate deduplication rules. |
| Logging events only client-side. | Events lost when network fails or page closes. | Use reliable server sources and reconcile where appropriate. |
| Renaming/redefining events without versioning. | Two periods become incomparable. | Manage schemas and announce definition changes. |
| Counting sessions instead of unique users. | Heavy users receive disproportionate weight. | Pick the unit matching the goal. |
| Denominator includes users lacking full observation time. | Artificially depresses outcome rates. | Count only mature cohorts or label interim results clearly. |
| Observing only people who clicked. | Selection bias; misses those unable to access. | Measure across eligible population and complete funnel. |
| Collecting data beyond need. | Privacy and compliance risks. | Minimize fields, restrict access, and limit retention. |

### 21.3. Do Not Collect Sensitive Data Just for a Pretty Dashboard

Product analytics must comply with privacy, access-control, and collection-purpose requirements. Private assignment content, login tokens, or unnecessary personal details should not be written into analytics logs.

When reporting by segment, very small groups can cause **indirect information leakage**; choose appropriate aggregation and viewing permissions.

## 22. A Pragmatic Agile Measurement Operating Loop

Useful measurement must connect to a **cadence of decision and action**.

### Step 1 — Start from a User Problem

Ask "what difficulty are learners facing and why does it matter?", not "what numbers are already on our dashboard?"

### Step 2 — Write a Change Hypothesis

Describe expected output, desired outcome, and the assumed link between them. Note uncertainties.

### Step 3 — Choose a Small Set of Actionable Measurements

One primary outcome, a few supporting measures, and essential guardrails usually serve better than a board of hundreds of metrics nobody knows how to use.

### Step 4 — Verify Measurability Before Release

Confirm events, units, cohorts, baselines, windows, data sources, privacy, and reconciliation. Do not wait until post-release to discover missing baseline data.

### Step 5 — Ship Small Value and Observe

Use an Increment meeting quality standards, enable within authorized scope, and gather suitable qualitative/quantitative feedback.

### Step 6 — Review Results Together as a Team

Place side by side:

- Completed activities and outputs.
- Observed outcomes and uncertainty.
- Guardrails on quality, performance, security, and accessibility.
- Flow bottlenecks and operational cost.
- Evidence supporting or refuting the hypothesis.

### Step 7 — Decide and Document Rationale

Continue, expand, revise, stop, test another hypothesis, or collect more data. Decisions must weigh **user value**, not merely hitting a period's quota.

### Step 8 — Check Results After the Change

Establish an appropriate review cadence to see whether actions genuinely brought improvement. **Feedback only helps when it enables adaptation.**

## 23. Practice Exercise: Classifying and Reading a Dashboard

A team developing "Continue Learning" publishes a hypothetical report:

| Code | Statement |
|---|---|
| A | The team held 8 interviews and 3 prototype walkthroughs. |
| B | The team released the "Continue Learning" feature and finished 14 PBIs. |
| C | 76% of eligible learners saw the new button. |
| D | Share of learners returning to complete at least one learning activity within 7 days rose from 24% to 32%. |
| E | 90-day quality path completion rate lacks enough data for conclusions. |
| F | p95 lesson open dropped, yet a group on older devices experienced more errors. |

### Exercise 1 — Classify Across the Four Levels

**Analysis guidance:**

- **A:** activity.
- **B:** output; Done PBI count is workflow output and does not prove value on its own.
- **C:** output reach / adoption signal, which can serve as a supporting indicator for outcomes.
- **D:** behavioral outcome within the defined scope, though not yet proof of causality.
- **E:** long-term outcome or impact depending on the goal framework; currently lacks a complete observation window.
- **F:** performance/quality guardrails; segment risk exists even though an overall metric improved.

### Exercise 2 — Calculate the Change

**Question:** how much did it change from 24% to 32%?

**Answer:** increased by **8 percentage points**, equivalent to approximately **33.3% relative** over the initial 24%. Avoid saying simply "up 8%" since it lacks the interpretive unit.

### Exercise 3 — Is D Enough to Claim Long-Term Impact?

**Analysis guidance:** not yet. D only measures a 7-day outcome. E is not mature enough to evaluate 90 days; many external factors may influence it. State limitations clearly and continue verifying.

### Exercise 4 — How to Respond to F?

**Analysis guidance:** inspect the scope and severity affecting older-device users, data quality, committed standards, and key risks. If the barrier has significant impact, fix it or adjust expansion plans; do not ignore it because overall p95 improved.

### Exercise 5 — Choosing Next Research

**Question:** if adoption rises yet learning-activity completion does not rise, what should the team do?

**Suggestion:** check progress accuracy, lesson-open latency, post-click experience, unreached user groups, and content suitability. Interviews or targeted experiments may be needed rather than simply making the button more prominent.

### Exercise 6 — Spotting Sample Bias

**Question:** the team counts only users who clicked the button when reporting the "study-return rate." What does that reflect?

**Suggestion:** that is an outcome rate **conditional on having clicked**, not the rate for the full eligible cohort; it also suffers from selection bias. To measure effectiveness for the target group, define an appropriate denominator and include those who did not see or click.

## 24. Checklist Before Using a Metric

### Purpose and Classification

- [ ] Which **decision** does this metric support, and for whom?
- [ ] Is it measuring **activity, output, outcome, or impact**?
- [ ] If the metric increases, are users definitely better off? If not, is it a proxy?
- [ ] Can the **hypothesis chain** from work to value be articulated?
- [ ] Is the goal separated from a single specific solution so pivoting remains possible?

### Data Design

- [ ] Are numerator, denominator, unit, and events clearly defined?
- [ ] Do cohort and time window match the behavior?
- [ ] Is the same measurement definition compared between baseline and result?
- [ ] Are users lacking full observation windows handled properly?
- [ ] Are biases, missing/duplicate events, and data-source checks identified?
- [ ] Are key segments examined without violating privacy?
- [ ] Are percentage points distinguished from relative percentage change?

### Interpretation and Action

- [ ] Are external factors, cohort differences, and selection bias checked?
- [ ] When speaking of causality, does the evaluation design support the claim?
- [ ] Are guardrails for quality, security, accessibility, and operations checked?
- [ ] Is qualitative information available to understand **why** a change appeared?
- [ ] Are limitations and uncertainty stated instead of just declaring win/loss?
- [ ] Does the team take clear action after reviewing data and re-check impact?
- [ ] Is the metric used for **learning**, rather than forcing quality trade-offs or ranking individuals?

## 25. Misconceptions to Avoid

| Misconception | Consequence | Better perspective |
|---|---|---|
| "Doing a lot means creating lots of value." | More tasks and meetings while overlooking users. | Activities must link to outputs, outcomes, and impact. |
| "Story Done = outcome." | Confusing shipped features with changed behavior. | Increments hold potential value; outcomes need real-usage evidence. |
| "Deploying often means product success." | Optimizing delivery without checking need. | Deployment enables learning, does not replace outcomes. |
| "Velocity is engineer productivity." | Misleading comparisons, pressure to game estimates and drop quality. | Use moderately for internal forecasting, not ranking people/teams. |
| "Every click is value." | Encourages click-inducing designs that fail user needs. | Measure meaningful behavior and task impact. |
| "Outcomes must be revenue." | Overlooks experience, accessibility, and reliability value. | Choose results fitting the product mission. |
| "Impact appears right after release." | Premature evaluation, unsupported attribution. | Separate timeframes and evidence standards across levels. |
| "Rate rose 8%" from 24% to 32%. | Confuses percentage and percentage points. | Report 8 percentage points, ~33.3% relative. |
| "Any denominator works if the chart looks good." | Wrong decisions from inconsistent definitions. | Define cohort, events, unit, and window first. |
| "Post-release, before–after comparison proves causality." | Ignores seasonality, sample shifts, and other factors. | Evaluate appropriately, state limits; experiment when valid. |
| "Guardrails are nice to have." | Outcomes rise while quality/safety deteriorate. | Protect non-negotiable constraints. |
| "More metrics are always better." | Many dashboards, no decisions. | Choose few useful measures per question. |
| "Low metrics are individual fault." | Hides system problems and stifles learning. | Analyze working conditions, product, and data. |
| "Early indicators guarantee impact." | Led by proxies rather than checking the destination. | Verify and update links between leading signals and impact. |
| "Optimizing every funnel step optimizes value." | Creates unnecessary clicks and time spent. | Watch primary outcome, guardrails, and long-term goals. |
| "Zero errors in a small sample means safe." | Ignores uncertainty and under-observed groups. | Check sample scope, verification techniques, and risk level. |

## 26. Conclusion

**Activity** shows what the team is doing. **Output** shows what capabilities or artifacts have been built and delivered. **Outcome** shows how the behavior, capability, or experience of users and the organization has changed. **Impact** shows the broader, longer-term shifts to which those outcomes may contribute.

The four levels connect in a **value-creation hypothesis**, not a straight line guaranteeing success. Understanding properly requires combining **flow metrics, Increment quality, adoption, outcomes, and guardrails**, while clarifying cohorts, numerator–denominator, time windows, reliability, and limits of causal inference.

In **AGILE_DEVELOPMENT**, Scrum helps teams inspect Product Goals and Increment results, Kanban improves workflow, and XP and DevOps support quality and delivery capability. Ultimately, **what matters is not how many tickets, story points, commits, or deployments occurred—but what the team learned, what value users received, and whether the product contributes to useful, sustainable impact**.

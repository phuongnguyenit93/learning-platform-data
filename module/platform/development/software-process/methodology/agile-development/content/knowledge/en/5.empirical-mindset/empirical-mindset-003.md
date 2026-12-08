# Empirical Mindset: Inspecting Results and Adapting Based on Evidence

Software development always involves unknowns: do users really need a feature, is the design easy to understand, does a workflow change reduce wait time, and could a technical change introduce new bugs? An **empirical mindset** helps teams make decisions based on what has been observed and verified, while remaining ready to adjust when evidence differs from initial assumptions.

In the **AGILE_DEVELOPMENT** module, the focus is adaptive development through **early feedback**, **incremental product delivery**, and **continuous improvement**. Empirical thinking bridges Agile values with practicing user stories, Product Backlog, Scrum, Kanban, XP, and workflow metrics. These practices are useful when they help teams learn from real outcomes; the sheer number of meetings, closed stories, or releases does not by itself prove the product created value.

This lesson focuses on a specific capability: **inspecting results, evaluating evidence, and adapting next actions**. The goal is not to become a statistician before practicing Agile, but to ask the right questions, gather just enough data, avoid premature conclusions, and turn lessons into verifiable changes.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Explain the relationship between **transparency – inspection – adaptation** in empirical process control.
2. Distinguish **assumptions**, **hypotheses**, **observations**, **evidence**, **provisional conclusions**, and **decisions**.
3. Separate team outputs from user outcomes; select metrics appropriate for the question being answered.
4. Design a small verification loop with a baseline, data collection method, decision criteria, and quality guardrails.
5. Combine quantitative data with qualitative feedback, identifying sample limitations and factors that can skew conclusions.
6. Use inspection results to update the Product Backlog, adjust Scrum/Kanban practices, or improve engineering via XP.
7. Propose a concrete improvement with an owner, review date, and evidence to decide whether to keep, adjust, or stop.

## 2. Foundation: Transparency, Inspection, and Adaptation

In Scrum, **empiricism** asserts that knowledge comes from experience and decisions are based on what is observed. Three supporting pillars are **transparency**, **inspection**, and **adaptation**. These three also form a useful mental framework outside Scrum.

| Pillar | Question to Answer | Software Development Example |
| --- | --- | --- |
| **Transparency** | Does everyone share the same understanding of status and evaluation criteria? | Backlog is clearly ordered; stories have acceptance criteria; everyone agrees when work counts as Done. |
| **Inspection** | What do real observations show is happening? | Trying a signup flow, reviewing raised bugs, observing wait times and user feedback. |
| **Adaptation** | Given new results, what does the team need to change? | Reorder the backlog, split stories smaller, change code review policy, improve user messaging. |

The three steps interlock. **Without transparency**, metrics are easily misinterpreted: one person marks “Done” after coding, another only after testing and deployment. **Without inspection**, the team keeps acting on guesswork. **Without adaptation**, collecting feedback becomes mere ceremony.

~~~mermaid
flowchart LR
    A[Transparency: goals, status, standards] --> B[Inspection: observe results and deviations]
    B --> C[Adaptation: decide on changes]
    C --> D[Execute change in small scope]
    D --> E[Inspect impact of the change]
    E --> A
~~~

This loop runs continuously. Not every inspection leads to change; sometimes evidence confirms keeping the current approach. Nor should teams wait until the end of a Sprint to address an already clear critical issue.

### 2.1. Separating Observed Facts from Interpretations

Suppose the team receives feedback: “The support request form is hard to use.”

- **Observation:** out of 12 test sessions, 5 stopped at the issue-category selection step.
- **Qualitative feedback:** three participants said they did not understand the category names.
- **Hypothesis:** category naming leaves users unsure what to select.
- **Provisional conclusion:** the categorization step shows signs of causing difficulty and merits closer inspection.
- **Decision:** test replacing labels with wording closer to how users describe issues, then observe a new group.

You cannot jump straight from “5 people stopped” to “the cause is definitely button color.” They might have hit a technical bug, found no matching option, or been attempting an unrelated task. Empirical thinking requires **separating what was seen from what is guessed**.

### 2.2. Evidence Is Not Always a Number

Evidence can come from system logs, observing users interact, interviews, reproducible bugs, support tickets, automated tests, or operational metrics. What matters is **whether the source fits the question and was collected reliably**.

Examples:

- To learn **how users understand request statuses**: scenario-based observation and interviews are very useful.
- To learn **the rate of successful request submissions**: measurable in-product events and a clearly defined denominator are needed.
- To learn **whether new code breaks authorization rules**: appropriate tests, reviews, and incident monitoring are needed.
- To learn **how long work waits in testing**: state transition timestamps on the work board are needed.

An in-depth interview can reveal **why** users get stuck, yet cannot by itself tell **what percentage of all users** hit the issue. A dashboard tells **what happened**, yet sometimes cannot explain **why**.

## 3. Inspecting the Right Results: Output, Outcome, and Impact

When reviewing a Sprint or delivery, teams tend to report “how many features were completed.” That is necessary information, but insufficient to know whether customers are better off.

| Observation Layer | Meaning | Internal Support Request System Example |
| --- | --- | --- |
| **Activity** | What the team did | Refinement meetings, coding, reviewing pull requests, running tests. |
| **Output** | What the team produced | Status lookup screen, API, and notification feature. |
| **Outcome** | How user behavior or benefit changed | Employees ping less often asking for status; they know which requests are being processed. |
| **Impact** | Broader value, often emerging over time | Fewer work interruptions; support team operates more stably. |

A released feature is **evidence of output**. To claim an **outcome**, the team must observe related behavior or benefits; to speak of **impact**, multiple observation cycles and external factors may need consideration.

Suppose a team adds a status lookup page. The dashboard showing 1,000 views signals the feature was opened, yet does not prove users found their answer or follow-up pings dropped. A metric closer to value might be **the rate of requests requiring the requester to follow up on status within 7 days**, measured with consistent logging rules.

### 3.1. Every Metric Must Pair with a Decision

Before measuring, ask: **If this metric goes up, down, or stays flat, what will the team decide?** If the answer is “don’t know,” the team may just be measuring for cosmetic reporting.

Helpful question groups:

| Decision Question | Evidence Type | Possible Decisions |
| --- | --- | --- |
| Can users successfully submit requests on their own? | Flow completion rate, interaction errors, usability notes | Revise instructions or restructure input flow. |
| Does viewing status reduce follow-up messages? | Follow-ups per request, before/after segment comparison | Expand pilot, adjust notifications, or stop. |
| Where is work waiting? | WIP, work item age, cycle time, time in each state | Lower WIP, adjust review policies, remove dependencies. |
| Do frequent releases maintain quality? | Tests, incidents, post-release defects | Strengthen verification, improve CI, or adjust release scope. |
| What next piece of work deserves top priority? | User feedback, business impact, risk, cost | Reorder Product Backlog and shift next cycle’s goal. |

There is no fixed “Agile KPI set” fitting every team. A metric is useful only when it reflects a real goal and has a stable definition.

## 4. Turning Assumptions into Testable Hypotheses

### 4.1. How Assumptions and Hypotheses Differ

- **Assumption:** something the team believes without enough evidence, e.g., “employees follow up often because they cannot see request status.”
- **Hypothesis:** a testable statement specifying the planned change and evidence to observe, e.g., “if status and owner are clearly displayed, the rate of requests needing follow-up will decrease.”
- **Test:** a way to create an opportunity to observe the hypothesis, such as piloting the feature for one department before expanding.
- **Evaluation criteria:** conditions helping decide to keep, modify, or stop; ideally defined before viewing results.

A practical writing frame:

> **We believe that** [change] **will help** [user group] **achieve** [desired outcome]. **We will verify this using** [evidence and collection method] **within** [scope, timeframe]. **If** [criteria], **we will** [next decision].

Example:

> We believe showing request status with the latest update timestamp will help request submitters message support less often. We will pilot with one department for two weeks, measuring the rate of requests generating a “where is this at?” follow-up within 7 days of creation, and interview several users. If the rate drops while resolution time and bug counts do not worsen significantly, we will consider expanding the pilot.

Timeframes, reduction thresholds, and expansion criteria must be agreed upon by the team based on baseline data, resources, and real risk. Never pick a threshold just because it makes results look good.

### 4.2. Avoid Unfalsifiable Hypotheses

“Building a modern dashboard will make users like the system” is too vague: what counts as “modern,” what counts as “like,” and how is it measured?

Replace with: “When the list page clearly shows status and next action, the rate of users needing to ask support about request progress will drop in the pilot group.” The new hypothesis can be wrong; **falsifiability is a strength**, because it helps the team learn what needs changing.

### 4.3. Choosing Primary and Guardrail Metrics

When testing an improvement, distinguish:

- **Primary outcome:** measures the result the hypothesis aims to improve.
- **Guardrail:** monitors what must not degrade, such as defects, other groups’ experience, service quality, or resolution time.
- **Diagnostic metrics:** explain why results changed, such as status page opens, time spent in “pending,” or reasons users follow up.

In the example above, the goal “fewer follow-ups” should not be achieved by making it **harder for users to find contact channels**. That might lower logged questions without improving experience. The team must check whether users genuinely **understand status, trust progress**, and still have a support path when needed.

## 5. Designing a Trustworthy Test

Not every decision needs an A/B test or major study. Yet even small tests need design to avoid self-deception.

### 5.1. Step 1 — Define Timing, Audience, and Starting Point

A percentage is meaningless without a clear denominator. For example, “20% of requests required follow-up” needs explanation:

- Is the denominator **requests created** during what period?
- Does one request with multiple follow-ups count as one or many?
- Are system bug reports mixed with status inquiries?
- Which users are in scope: one department, the whole company, new or experienced users?
- Are all requests tracked for a full 7 days, or does it include ones created yesterday?

Before changing anything, collect a **baseline** using the exact same measurement rules. If accurate measurement is not yet possible, note the limitation rather than attaching fake certainty to the data.

### 5.2. Step 2 — Standardize Event Recording

For example, a support system might emit events:

~~~text
request_created
request_status_viewed
request_followup_sent
request_resolved
request_reopened
~~~

Each record needs a timestamp, request ID, and appropriate event type; user or group IDs may be included at permitted collection levels. Teams must avoid logging unnecessary sensitive content and comply with data access permissions.

**Illustrative definition:** “7-day status follow-up rate” = **requests with at least one follow-up due to unclear progress within 7 days of creation / total requests in the observed cohort that have had a full 7 days of tracking**. If duplicate events fire due to logging bugs, counting must deduplicate before entering numerator or denominator.

### 5.3. Step 3 — Choose an Appropriate Comparison Method

| Check Method | When Suitable | Limitations |
| --- | --- | --- |
| **Observed usability testing** | Unclear if a new flow is understandable | Small sample, test setting differs from reality, poor estimate of overall user rates. |
| **Limited rollout (pilot)** | Want to verify value and operations at controlled risk | Pilot group may differ from broader rollout audience. |
| **Before–after comparison** | Baseline data exists and change occurs at a clear point | Seasonality, request mix, staffing, and external events can cause differences. |
| **A/B test or proper comparison group** | Sufficient traffic, clean group assignment, measurable impact | Needs controlled design, enough data, avoidance of cross-contamination, and user protection. |
| **Continuous work-board tracking** | Internal workflow improvements | Requires consistent status rules and tracking long enough to see trends. |

Do not pick an A/B test just because it “sounds scientific.” With low user volume or high risk, supervised trials, technical testing, comparable cohort checks, and qualitative research may fit better.

### 5.4. Step 4 — Pre-Specify Decision Rules

A minimal test agreement can record:

| Field | Example |
| --- | --- |
| Goal | Reduce need for support progress follow-ups |
| Hypothesis | Clear status page helps submitters self-track |
| Audience | One department joining pilot, keeping prior support access |
| Observation scope | New requests over two weeks; full 7-day follow-up per request |
| Primary metric | Rate of requests with at least one progress follow-up |
| Guardrails | Resolution time, request reopen rate, complaints |
| Qualitative evidence | Observing how users explain status, short interviews |
| Expected decision | Controlled expansion / fix and retest / stop |
| Synthesizer | Product Owner or team-agreed owner |

For very small samples, set decision criteria in an **exploratory** manner: signals of useful adoption, absence of significant defects, and understanding main friction points. Do not create an impression of certainty with arbitrary percentage thresholds.

## 6. Full Example: Inspecting Results and Adjusting the Backlog

A team building an internal support system released **request status viewing** to one functional department. Before building, the team believed many repeated pings stemmed from submitters not knowing where their request stood.

### 6.1. Illustrative Observational Data

Suppose the team collects the following data, using identical event definitions and a roughly similar user scope:

| Metric | Before Change | Pilot Period | Initial Interpretation |
| --- | ---: | ---: | --- |
| Eligible observed requests | 120 | 120 | Both periods have equal counts, though request mix similarity is unknown. |
| Requests with status follow-up | 36 | 18 | Rate dropped from 30% to 15%. |
| Median resolution time | 20 hours | 29 hours | Signs of longer resolution wait. |
| Requests reopened after closing | 6 | 9 | Rate rose from 5% to 7.5%. |
| Quick interviews | Users often had to ask staff | Some understood status; some remained unclear on next step | Need to check information clarity and response expectations. |

From the illustrative numbers:

- Before: **36 / 120 = 30%** of requests generated a status follow-up.
- After: **18 / 120 = 15%** of requests generated a status follow-up.
- Observed difference: **15 percentage-point drop**; this is the difference between two rates, not a “15% relative reduction.”
- Reopen rate: **6 / 120 = 5%** before and **9 / 120 = 7.5%** after, a **2.5 percentage-point increase**.
- Median resolution time rose from **20 hours** to **29 hours**; need to inspect distribution, request types, and bottlenecks.

**Note:** all table numbers are **hypothetical data for practicing analysis**, not real study results. Both periods having 120 requests **does not** make them equivalent groups or prove causation.

### 6.2. What the Data Allows Concluding

The team can state:

> Across the two observed periods, the rate of requests with status follow-ups decreased, while median resolution time and reopen rates increased. These signals must be explained before deciding on a broad rollout.

The team **cannot** yet claim:

- “The new feature definitely cut inquiries in half”: the second period may have had simpler requests, shifted messaging channels, or missed logged events.
- “The new feature caused slower resolution”: delays could stem from staffing shortages, unrelated incidents, or harder request types.
- “Users are definitely more satisfied”: fewer follow-ups might mean they found answers, or that they could not find where to ask.

**Next evidence to gather:** classify requests by complexity; compare time in each state; check if support channels changed; observe how users interpret statuses; interview staff about waiting on approvers.

### 6.3. Responsible Adaptive Decisions

A reasonable decision might be:

1. **Keep the pilot limited** while checking quality and additional data; do not treat fewer follow-ups as proof to launch company-wide.
2. **Prioritize clarifying status messages:** for pending items, state who handles next, what the submitter needs to do, and realistic update timing.
3. **Investigate resolution bottlenecks:** check wait times, assignment, closure criteria, and reopen reasons.
4. **Test one small improvement**, e.g., allowing owners to update status on handoff; track the same metric set in the next cycle.
5. **Schedule a follow-up inspection** and owner; decide to expand, adjust further, or stop based on new evidence.

Empirical thinking does not mean “always change the plan.” It helps the team **change with reason**, while knowing when information is still insufficient to decide.

## 7. Combining Quantitative and Qualitative Evidence

### 7.1. Quantitative Data: Seeing Scale and Trends

Quantitative data is helpful when questions involve rates, duration, frequency, distributions, or magnitude of change—such as how many requests reopen, time spent in “awaiting confirmation,” or creation-flow error rates.

When reading numbers, inspect:

- **Numerator, denominator, and units:** 8 bugs in 20 requests differs vastly from 8 bugs in 20,000 requests.
- **Time window:** daily data differs from monthly data, especially when volume fluctuates.
- **Spread / dispersion:** averages can hide a few requests waiting very long; medians and percentiles reveal more.
- **Sensible segmentation:** new vs. returning users, request type, priority, device, or support channel.
- **Data quality:** missing events, duplicates, delayed status updates, timezones, access permissions, and definition changes.
- **External factors:** holidays, training rollouts, staffing changes, outages, concurrent feature launches.

Do not arbitrarily slice data into dozens of groups until a “nice” number appears, then present it as a confirmed conclusion.

### 7.2. Qualitative Data: Understanding Causes and Context

Neutral user interview questions:

- “The last time you needed to check a request’s progress, what did you do?”
- “How do you interpret the status ‘in progress’?”
- “At what step did you need more information to continue?”
- “What did you expect to happen after submitting the request?”
- “Is there any situation where this screen still fails to solve your problem?”

Avoid leading questions like “The new feature is much handier, isn’t it?” Observe what users **do** and ask what they **understood**. Record quotes, scenarios, errors, and stopping points; synthesize into problem patterns to test further rather than turning one comment into a claim about all users.

### 7.3. When Two Sources of Evidence Conflict

Suppose the dashboard shows status page views rising while interviews show users still calling staff. Neither source is necessarily wrong: users may open the page **repeatedly because they cannot find the answer**.

The team should ask a new question: “Is the page viewed often because it is helpful, or because the info is unclear?” Then check repeat visits, observe interactions, and cross-check support questions. Conflicting evidence is usually a chance to dig deeper, not an excuse to discard the source you dislike.

## 8. Inspecting Workflow to Improve Collaboration

Empirical thinking does not apply only to products. Teams also need to inspect **how work flows from start to completion**, because wait times and handoff errors slow customer feedback.

### 8.1. Four Practical Metrics

| Metric | Definition to Standardize | Actionable Takeaways |
| --- | --- | --- |
| **WIP (Work in Progress)** | Items started but not completed within tracked scope | Reduce starting new work; prioritize finishing stuck items. |
| **Work item age** | Age of an active item: elapsed time from start to present | Flag items approaching normal wait limits; unblock early. |
| **Cycle time** | Elapsed time from starting work on an item to completion under consistent rules | Inspect time distribution; locate long wait stages. |
| **Throughput** | Items completed per unit of time | Track actual delivery pace; do not judge from a single week. |

**Lead time** is also useful when measuring from the agreed intake point to fulfillment. Both points must be stated explicitly, as teams may define them differently.

Example Kanban board:

~~~text
Backlog → Ready → In Progress (WIP 3) → Verification (WIP 2) → Done
                                              ↑
                                 Requests waiting for review
~~~

The team observes four items continually waiting in “Verification,” while people keep pulling new items into “In Progress.” An improvement hypothesis could be: “If the team prioritizes reviewing waiting items and pauses starting new work when WIP is full, cycle time will drop without increasing defect rates.”

### 8.2. Cycle Time Calculation Example

Suppose six items completed in a week have cycle times of **2, 3, 4, 5, 8, and 12 days**:

- **Throughput** for the observed week = **6 items/week**.
- **Mean cycle time** = (2 + 3 + 4 + 5 + 8 + 12) / 6 = **34/6 ≈ 5.7 days/item**.
- **Median cycle time** = (4 + 5) / 2 = **4.5 days**.
- The two 8- and 12-day items merit root-cause analysis for wait time, though they do not justify blaming individuals.

These numbers are learning examples. One week is not enough for sustainable trends, and cycle times across wildly different item types and sizes must be interpreted cautiously. **Cycle time scatterplots by completion date**, WIP charts, or percentiles can help assess stability.

### 8.3. Improving via an Operational Experiment

The team agrees to test for two weeks:

1. Enforce visible WIP limits: max three items “In Progress,” two items “Verification.”
2. If “Verification” is full, swarm to review waiting items before starting new work.
3. Track aging of active items, bottleneck causes, and completion cycle times.
4. Also monitor post-release bugs to ensure speeding up flow does not lower quality.
5. At trial end, compare with baseline data using identical definitions and decide to keep, modify, or drop the tested limits.

If throughput dips in week one while clearing unfinished work, do not rush to conclude the policy failed. Look at overall effects on WIP, item age, stability, quality, and value delivery cadence over an adequate observation window.

## 9. Applying in Scrum, Kanban, and XP

### 9.1. Scrum: Inspecting and Adapting at Multiple Cadences

Scrum events create formal opportunities to inspect and adapt, yet they only help when grounded in a transparent state:

| Work Cadence | What Is Inspected | Type of Adaptation |
| --- | --- | --- |
| **Sprint Planning** | Product Goal, backlog order, capacity, and prior learnings | Select Sprint Goal and feasible Sprint plan. |
| **Daily Scrum** | Progress toward Sprint Goal, impeded work | Developers adjust plan for the next day. |
| **Sprint Review** | Increment, market/business changes, stakeholder feedback | Adjust development direction and Product Backlog as needed. |
| **Sprint Retrospective** | Quality, effectiveness, collaboration, process, and tools | Select workflow improvements for the next Sprint. |

A common mistake is turning Sprint Review into a slide-deck status report. To inspect value, present a **genuinely usable Increment**, gather feedback from stakeholders, and discuss what the team should do next.

Conversely, the Retrospective focuses on **how the team works**. For example, “We spend too much time waiting for test environments” should lead to an experiment improving environment provisioning or coordination, followed by measuring its impact.

Scrum does not require waiting until the end-of-Sprint event to act on critical information. When severe bugs or new evidence arise, the team must communicate and adapt appropriately while respecting Sprint Goals and quality.

### 9.2. Kanban: Inspecting Flow and Adjusting Policies

In Kanban-style workflow management, transparency starts with a work board and **explicit policies**: when items can be pulled, column transition criteria, WIP limits, handling urgent items, and what “done” means.

Teams inspect the oldest items, wait times, and cycle time distributions; then test policy changes targeting observed issues. WIP limits are not a fixed formula: they are an adjustable policy when evidence shows flow is overloaded or underutilized.

### 9.3. XP: Inspecting via Fast Technical Feedback

Engineering practices such as **test-driven development (TDD)**, **pair programming**, **continuous integration**, and **refactoring** give teams fast feedback on code correctness and modifiability.

Example:

~~~text
Write test for authorization rule → Test fails as expected
→ Write minimal code to pass test → Run automated tests
→ Improve code structure while preserving behavior → Integrate change
~~~

Automated tests provide evidence about **tested behaviors under test conditions**; they do not prove users like a feature or that all bugs are eliminated. Teams must combine technical feedback with product feedback and operational monitoring.

## 10. Deciding When Evidence Is Imperfect

In practice, data is rarely complete. Demanding absolute certainty prevents timely adaptation; pivoting on every tiny signal makes the team chase noise.

### 10.1. Choosing Actions by Risk and Reversibility

| Situation | Reasonable Action |
| --- | --- |
| Severe bug actively impacting users | Prioritize user protection and system stability; do not wait for more test data before taking necessary action. |
| Clear improvement signal, low risk, reversible | Expand rollout step-by-step and keep observing. |
| Better primary metrics but degrading quality metrics | Investigate cause, fix, or keep pilot restricted before expanding. |
| Conflicting feedback, small sample | Gather targeted additional evidence; consider a small, safe test. |
| No meaningful change after reasonable test scope | Revisit hypothesis, test design, or stop solution to prioritize other work. |

An evidence-based decision does not have to be “yes” or “no.” Often the right call is **narrowing scope**, **retesting with adjustments**, **holding steady to gather more data**, or **stopping investment**.

### 10.2. Separating Correlation from Causation

If request resolution time drops after adding a dashboard, that does not mean the dashboard **caused** the entire improvement. Over the same period, the team might have hired staff, changed infrastructure providers, or received fewer complex requests.

When stating conclusions, calibrate certainty appropriately:

- Grounded: “During the trial period, median resolution time dropped from 24 to 18 hours.”
- Needs further investigation: “Adding the dashboard **may** have contributed to reduced wait time.”
- Unsupported: “The dashboard definitely boosted team productivity by 25%.”

If a test has clean group assignment and sufficient data for evaluation, stronger statements about change impact may be warranted. Even then, study design and conclusion limits must be clearly explained.

### 10.3. Logging Decisions So the Next Cycle Can Inspect Them

A brief **decision log** prevents teams from re-arguing the same points from scratch:

~~~text
Inspection date: [date]
Goal / hypothesis: [what needs verification]
Observed scope: [users, timeframe, data cutoff]
Results: [quantitative + qualitative observations]
Evidence limitations: [missing data, external variables, small sample...]
Decision: [keep / expand / fix / test further / stop]
Rationale: [link to value, quality, and risk]
Next actions: [concrete tasks, owners]
Review date: [milestone]
Conditions to reverse decision: [evidence needed]
~~~

The log does not need to be long. The goal is preserving **the reasoning and conditions that could change it** so the team learns from real decisions.

## 11. Common Pitfalls

| Pitfall | Why Harmful | How to Fix |
| --- | --- | --- |
| Measuring only stories completed, hours worked, or commits | Numbers say nothing directly about user benefit | Tie outputs to user outcomes and quality. |
| Taking one compliment as proof of product fit | Respondent may not represent target users | Observe behavior, interview diverse roles, seek counter-examples. |
| Reporting only favorable metrics | Decisions ignore risks and unintended side effects | Report primary metrics, guardrails, and limits together. |
| Failing to define denominators and baselines | Two periods cannot be reliably compared | Document definitions, sources, time windows, and scope. |
| Changing multiple factors at once | Hard to know which factor drove results | Test small changes; isolate hypotheses when feasible. |
| Assuming data automatically reveals cause | Correlation easily mistaken for causation | Seek corroborating evidence and inspect confounders. |
| Waiting until project end to ask users | Misunderstandings caught far too late | Deliver small Increments and get early, regular feedback. |
| Retrospectives listing problems without follow-up | Team repeats the exact same struggles | Pick one improvement with an owner, metric, and review date. |
| Lowering WIP by marking unfinished items “Done” | Metrics look prettier while transparency breaks | Apply a consistent Definition of Done and verify quality. |
| Trying to prove the initial hypothesis right | Biased interpretation of data | Actively look for disconfirming signs and prepare pivots. |

In particular, never use workflow metrics to blame individuals. A story’s long cycle time may stem from dependencies, test environments, requirement changes, or priority shifts. The empirical question is **where the work system creates friction and what the team can improve**.

## 12. Practice Exercise: Inspecting an Improvement in a Support Team

### 12.1. Context

An internal support team just piloted clearer request status displays. They want to know whether users follow up less on progress without degrading support quality.

**Hypothetical** data from two observation batches using identical counting rules:

| Metric | Batch A (Before) | Batch B (After) |
| --- | ---: | ---: |
| Requests tracked for a full 7 days | 40 | 50 |
| Requests with at least one status follow-up | 12 | 10 |
| Median resolution time | 10 hours | 14 hours |
| Requests reopened after closing | 2 | 5 |
| Users saying “I don’t understand the next step” in interviews | 3 of 8 people | 2 of 8 people |

### 12.2. Tasks

1. Calculate the status follow-up rate for both batches. Express the difference in **percentage points**.
2. Identify at least two quality guardrail metrics showing signals requiring attention.
3. Write **two things known** and **two things that cannot yet be concluded** from the table.
4. List three interview questions to uncover why users continue following up.
5. Propose one small change for the next cycle; specify how to test it and keep/stop conditions.
6. Indicate how results should influence Product Backlog ordering or team operating policies.

### 12.3. Self-Check Hints

- Follow-up rate: **A = 12/40 = 30%**, **B = 10/50 = 20%**. Observed difference is a **10 percentage-point drop**, not a claim that all users are happier.
- Median resolution time rose **10 → 14 hours**; reopen rate rose **2/40 = 5% → 5/50 = 10%**. Both signals need investigation before expanding.
- You can say **within the observed sample**, follow-up rate fell. You cannot claim the new feature directly caused the change or should launch org-wide.
- Next test: clarify “owner – next action – expected update time” on the status page while keeping support contact channels intact; observe a new cohort and re-track follow-ups, resolution time, and reopens.
- If the tweak improves user understanding **and** guardrails do not worsen, expand cautiously. Otherwise revisit the hypothesis or fix resolution bottlenecks first.

When evaluating your answer, what matters most is not picking the exact same solution as someone else, but **clear reasoning from data to decision** and acknowledging evidence limits.

## 13. Template for a 30-Minute Inspect-and-Adapt Session

This is a suggested structure for a short result-inspection session. Teams can fold it into Sprint Review, Retrospective, or flow reviews; no extra meeting is needed if a suitable venue already exists.

| Duration | Activity | Guiding Question |
| --- | --- | --- |
| 5 min | Restate goal and hypothesis | What were we trying to improve? |
| 8 min | Review observed results | What do primary metrics, feedback, and guardrails show? |
| 7 min | Spot gaps and limits | What differed from expectations? What else could explain it? |
| 7 min | Pick one small adjustment | What is most worth trying, who owns it, how to limit risk? |
| 3 min | Lock next cycle’s measurement | When do we re-inspect, and what makes us keep or change course? |

Example end-of-session note:

> **Observation:** progress inquiries dropped, yet resolution time rose. **New hypothesis:** users self-check status more easily, while items stall at assignment. **Change:** test clear owner-assignment rules within the first 48 hours and improve status alerts. **Next check:** track assignment wait time, follow-up rate, and reopen rate; review after two weeks. **Stop condition:** if permission errors, lost requests, or severe quality drops appear, intervene immediately rather than waiting for the deadline.

The change here is only an **improvement hypothesis**, not proof that assignment is truly the root cause. The team should verify wait-time data and staff feedback before expanding the policy.

## 14. Checklist Before and After Every Verification Cycle

**Before starting:**

- [ ] Goal links to user value or safe software delivery capability.
- [ ] Assumptions and hypotheses are stated in a testable way, including the possibility of being wrong.
- [ ] Target users/work items, test scope, and safety conditions are clearly defined.
- [ ] A baseline exists, or the reason for lacking one is documented.
- [ ] Primary metrics, guardrails, counting rules, and data sources are agreed upon.
- [ ] A plan exists to combine quantitative observation and qualitative feedback as needed.
- [ ] Owner for gathering results and review date are clear.

**When inspecting results:**

- [ ] Observed facts are separated from explanations and causal guesses.
- [ ] Denominators, timeframes, context shifts, and data quality are checked.
- [ ] Both expected outcomes and unintended side effects are examined.
- [ ] Disconfirming evidence and inconclusive points are recorded.
- [ ] A concrete decision is made: keep, expand, adjust, test further, or stop.
- [ ] Backlog, ways of working, or engineering practices are updated per the decision.
- [ ] Review date and evaluation criteria for the newly chosen change are recorded.

Empirical thinking shows through an observable chain of actions: **make goals and status transparent → inspect the product or workflow with fitting evidence → interpret within limits → adapt deliberately → re-inspect the impact**. That enables Agile teams to learn continuously from early feedback, deliver valuable slices, and improve collaboration grounded in reality rather than sticking to a plan merely because it was the initial plan.

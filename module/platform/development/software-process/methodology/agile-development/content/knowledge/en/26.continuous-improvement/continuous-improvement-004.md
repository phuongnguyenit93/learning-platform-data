# Choosing High-Impact Problems and Right-Sized Experiment Scopes

> **Chapter:** Continuous Improvement  
> **Module:** **AGILE_DEVELOPMENT** — understand Agile values and principles in adaptive software development through early feedback, incremental delivery, and continuous improvement; practice user stories, backlogs, Scrum, Kanban, XP, and workflow measurement to choose fitting ways of collaborating.

A team building consultation-booking software ends a Sprint Retrospective with 18 ideas: switch work-management tools, cut meetings, migrate the whole system to microservices, add automated tests, lengthen reviews, and restructure the backlog. Every proposal sounds helpful. Yet a month later, users still do not know whether appointments are confirmed, some requests are submitted twice, and features regularly stall in the testing queue.

The issue is not necessarily a lack of ideas. The team may lack **a way to pick important problems based on evidence**, lack **a falsifiable improvement hypothesis**, and lack **an experiment scope small enough to control risk yet large enough to observe impact**.

In Agile, **continuous improvement** does not mean making as many process changes as possible. It is an intentional cycle: see the problem, understand the system, pick what is worth improving, design an experiment, inspect outcomes, and adapt. Each trial should help the team answer a useful question, rather than adding a permanent rule before knowing whether it works.

**Core message:** Pick **problems with clear impact on users, workflow, or quality**, then choose **the smallest experiment able to provide trustworthy evidence safely**. A small experiment never means reckless testing; serious issues involving data, security, or safety must be handled immediately under current responsibilities.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **symptoms, problems, cause hypotheses, and proposed solutions**.
2. Identify high-impact problems through user data, workflow, quality, risk, and team feedback.
3. Set **measurement boundaries**, gather baselines, and distinguish descriptive data from causal evidence.
4. Prioritize problems by combining **impact, frequency, cost of delay, evidence confidence, controllability, and effort**, without chasing false-precision scores.
5. Write a **falsifiable improvement hypothesis** with outcome metrics, guardrails, and stop criteria.
6. Narrow **experiment scope** across work types, stages, participants, duration, and user exposure.
7. Apply the **Plan–Do–Study–Act (PDSA)** cycle, 5 Whys, value-stream analysis, and Scrum/Kanban/XP practices without confusing tools with goals.
8. Read experiment results cautiously, decide whether to **keep, adjust, expand, or stop**, and embed lessons into daily work.

## 2. Distinguishing Four Things Easily Confused

### 2.1. Symptoms Are Not Causes

The team sees: **"User story cycle time is rising."** That is a measurable **symptom**. It does not yet pinpoint where the problem originates. Possible causes include excessive WIP, missing test environments, partner API dependencies, late-Sprint review pileups, or production incidents pulling people out of flow.

Someone else jumps straight to: **"We must hold longer Daily Scrums to coordinate."** That is a **proposed solution**, not an evidence-backed conclusion. If the real bottleneck is test-environment access permissions, lengthening meetings may slow things down even more.

| Component | Question | Example in Booking System |
|---|---|---|
| **Symptom** | What is currently visible? | Many user stories have high work item age and sit in the Test column. |
| **Impactful problem** | Who suffers what consequence, at which boundary? | Booking slices ship slowly; customers keep calling support. |
| **Cause hypothesis** | What might be creating the problem? | Test environments require manual setup, forcing stories to wait days. |
| **Solution / experiment** | What change will test the hypothesis? | Trial self-service test data for one booking flow. |

**What to avoid:** calling "we need microservices" a problem. That is an architectural option needing proven ties to current problems, risks, and cost of change.

### 2.2. A Sufficiently Good Problem Statement

A practical structure:

> **Subject/flow** + **what is happening** + **consequence** + **evidence and measurement scope**.

Example:

> "Over the past four weeks, small changes in the booking flow typically waited longer for integration/testing than development took, delaying responses to customer feedback. Flow boards and item histories show most wait time clusters around test-environment preparation; we need to verify whether this is the main constraint before changing process."

This statement is concrete enough to guide data gathering, yet **does not claim the cause is already proven**.

### 2.3. Problem Boundaries Matter More Than Tool Names

"Boosting Dev productivity" can mask an overloaded QA queue. "Closing lots of tickets" can hide unverified user bugs. Improvement problems should tie to **end-to-end value delivery** and **quality conditions**, not isolated local efficiency.

Ask:

1. Which users or colleagues are waiting or carrying risk?
2. What are the measured start/finish boundaries?
3. How does the desired outcome relate to the Product Goal or operational duties?
4. If this step speeds up, can the downstream step absorb it?

### 2.4. Not Every Problem Needs an Experiment Before Fixing

If the system is creating **double-booked slots** or leaking personal data, that must be **triaged and mitigated immediately per authority**, never delayed to test "whether we should fix it."

Improvement loops still apply after immediate response: find systemic causes, verify preventive controls, and shorten detection/recovery time. **Process experiments must never legitimize leaving severe bugs exposed to real users.**

## 3. Viewing Problems Across Different Evidence Sources

An effective improvement team does not merely ask "what annoys everyone?"; they cross-check **user experience, operational metrics, flow data, and practitioner feedback**.

### 3.1. Five Suggested Sources

| Source | Example | Value | Limitations to Remember |
|---|---|---|---|
| **User feedback** | Customers confuse Pending with Confirmed. | Reveals real needs and experience. | The loudest voice does not automatically represent everyone. |
| **Product outcomes** | Booking completion rate, support call volume. | Ties problems to outcomes. | Can be influenced by many factors. |
| **Flow metrics** | WIP, throughput, cycle time, work item age. | Exposes waiting times and work variation. | Depends on workflow definitions, item size, and work type. |
| **Quality / operations** | Duplicate-creation bugs, incidents, recovery time, rollbacks. | Pinpoints harm and systemic risk. | Rare but severe bugs may not show up in averages. |
| **Team experience** | Reviewers lack rights, test data hard to seed, frequent interruptions. | Suggests friction mechanisms. | Qualitative data needing clarification; not causal proof alone. |

Feedback and metrics **do not have to say the same thing**. Metrics show delay while interviews explain the mechanism; conflict between two sources is an invitation to investigate.

### 3.2. Observing Both Finished and Open Work

If you analyze only Done stories, long-waiting stories stay hidden. Inspect:

- Where **open** items sit and how many days have elapsed since starting.
- Blocked item counts, blocker causes, and wait durations.
- Rework loops: review rejections, failed tests, reopened bugs.
- Cycle time distribution of completed work, not just the mean.
- Whether urgency, size, and work types shifted across periods.

**Work item age** is especially useful for spotting trouble **before** an item closes and enters historical cycle-time reports.

### 3.3. Observing Quality and Resilience Too

Do not prioritize solely by highest occurrence count. **A rare bug corrupting payment data** may matter far more than a frequent cosmetic glitch. Inspect:

- Severity and early detectability.
- Recoverability and irreversible consequences.
- Number of people or tasks affected.
- Safety, security, legal, and contractual obligations.
- Frequency, trend, and recurrence potential.

Mandatory obligations must be handled by proper authority; never use a priority scoring formula to rationalize delaying fixes for unacceptable risks.

## 4. Baseline: Know the Current State Before Promising Improvement

### 4.1. Start with Consistent Definitions

Suppose a team reports **"average cycle time is six days."** Ask:

- When is **started** counted: when the Product Owner selects the story, when a Developer pulls it to In Progress, or at first code?
- When is **finished** counted: code merged, DoD met, deployed, or usable by customers?
- Are "days" calendar days or working days?
- Are blocked time and returned items included?
- Are large features mixed with small bugs, different teams, or urgent items?

Without shared boundaries, before/after comparison easily becomes **comparing two different metrics**.

### 4.2. An Illustrative Baseline Table

Suppose a team examines small user stories in the booking flow over four weeks; numbers below are **hypothetical data for learning**, not live observations:

| Signal | Illustrative Baseline | Follow-Up Question |
|---|---:|---|
| Throughput | 4 stories/week | Are stories comparable in size/type? |
| Average WIP | 12 stories | Where does backlog pile up? |
| Median cycle time | 13 days | What do the distribution and long tail look like? |
| Max open work item age | 22 days | What is blocking this item? |
| Median review wait time | 3 days | Waiting on capacity, permissions, or context? |
| Median test-environment wait time | 4 days | Can test data become self-service? |
| Severe post-release regressions | 2 incidents | Classification, severity, and roots? |

Never maximize throughput and declare every change a success. If cycle time drops while regressions spike, the team may simply have **shifted costs from development onto users**.

### 4.3. Relationship Between WIP, Throughput, and Time

In a **sufficiently stable** flow system, Little's Law states the average relationship:

\[
\text{Average WIP}=\text{Average Throughput}\times\text{Average Time in System}
\]

If average WIP is **12 stories** and average throughput is **4 stories/week**, the model gives an average time near **3 weeks/story**. This is an **average** within consistent boundaries, **not** a promise every story finishes in three weeks.

If a team lowers WIP by moving stories into a column "past the measurement finish yet still waiting release," the metric looks better while **users receive value no sooner**. Measurement boundaries must cover meaningful waiting points, or clearly disclose which metrics stop pre-release.

### 4.4. Picking a Representative Baseline

A single day with a major outage may not reflect normal limits. Yet never delete an outage from data just because "the outlier looks ugly." Record:

- Timeframe and number of observed items.
- Differences in work mix, leave, campaigns, or major releases.
- Missing data or tracking changes.
- Special cases needing separate review.

**A baseline does not have to be perfect** to start a low-risk experiment, yet must be **clear enough to prevent false conclusions** when reviewing results.

## 5. Finding Causes: Observing Mechanisms, Avoiding Personal Blame

### 5.1. Just-Enough Value Stream Mapping

A value stream map reveals **active processing** and **waiting** time from request to value delivery.

~~~mermaid
flowchart LR
    A["Need / prioritized story"] --> B["Clarify"]
    B --> C["Develop and early test"]
    C --> D["Wait review"]
    D --> E["Integration testing"]
    E --> F["Wait release"]
    F --> G["User receives value"]
    G -. "Feedback" .-> A
~~~

If integration testing is the bottleneck, starting more stories in Development usually just inflates queues. **Local optimization** does not guarantee good flow. Before choosing an experiment, ask **which step currently constrains completion** and **what evidence proves it**.

### 5.2. Five Whys Is a Questioning Tool, Not a Cause-Finding Machine

An illustrative **5 Whys** chain:

1. **Why** do stories wait for testing? → Environment isn't ready.
2. **Why** isn't it ready? → Appointment data must be seeded manually.
3. **Why** seeded manually? → No safe, self-service fixtures exist.
4. **Why** are there no fixtures? → Environment improvements never had their impact articulated.
5. **Why** wasn't it articulated? → The team measured only coding time, not end-to-end waiting.

This chain **is a hypothesis to verify**, not proof that "the root cause definitely sits at step 5." One problem can have multiple concurrent causes; the count of questions **need not be exactly five**. Cross-check logs, work data, observations, and trial a small change.

### 5.3. Systemic Cause Analysis

| Blame Framing | Systemic Question |
|---|---|
| "QA slows the team down." | What data/environments/rights is QA waiting on, and does incoming WIP exceed capacity? |
| "Reviewers are irresponsible." | Are review rules clear, are PRs oversized, are backups defined, and how frequent are interruptions? |
| "Developers write too many bugs." | Where are acceptance criteria, early tests, CI, and quality feedback positioned? |
| "The Product Owner keeps changing their mind." | Which assumptions went unverified, did stakeholders see Increments early, and are priorities clear? |

Respecting people does not mean ignoring accountability. It means **evaluating causes and designing working conditions**, never judging character from one data point.

### 5.4. Distinguishing Root Causes from Leverage Points

Teams do not need to fix **every historical root** to make useful improvements. Several causes may create queues; changing WIP policy or adding self-service test data can **sharply cut impact** before every legacy system is rebuilt.

A **leverage point** is a small change able to produce sizable flow or value impact. Even then, protect safety, measure effects, and recognize hypothesis limits.

## 6. Defining Impact Clearly Beyond "Ideas That Sound Good"

### 6.1. Three Impact Layers

| Layer | Question | Signals |
|---|---|---|
| **User / product** | Do customers complete useful tasks with fewer errors or less support? | Completion rate, complaints, usability, Product Goal impact. |
| **Workflow** | Does the team move useful changes from priority to use faster and more predictably? | WIP, cycle time, throughput, blocked time, lead time, work item age. |
| **Quality and sustainability** | Does the team maintain quality standards, reliability, and ongoing capacity to change? | Incidents, regressions, recovery time, urgent work, fatigue. |

A problem worth picking usually has **significant impact in at least one layer** without causing unacceptable harm in the others.

### 6.2. Impact Does Not Equal Occurrence Count

A minor display glitch happening daily can be less serious than a data corruption bug occurring monthly. Conversely, thousands of users misunderstanding a Pending status can accumulate massive wasted time and support load.

To assess, examine:

1. **Severity** if the issue occurs.
2. **Frequency / likelihood** and trend.
3. **Number of users, tasks, or teams** affected.
4. **Detectability and recoverability.**
5. **Cost of delay** if left unaddressed.
6. **Confidence level of existing evidence.**

For safety risks and mandatory obligations, perform triage before applying relative priority scores.

## 7. Prioritizing Problems When Improvement Capacity Is Limited

### 7.1. Questions Before Ranking

Teams often face several issues simultaneously. Rather than voting for the "most popular problem," ask:

1. **What impact has been observed?** Tied to users, Product Goal, flow, or risk.
2. **Scale of impact?** One edge case, one segment, or multiple teams?
3. **Urgency / cost of delay?** Is it causing harm or blocking critical work?
4. **Is evidence credible?** Are data, observations, and limits clear?
5. **Can the team influence it?** Does it own the workflow/test system, or is cross-team action needed?
6. **Can we learn via a small trial?** Is there a low-risk, reversible, measurable option?
7. **Effort and opportunity cost?** If we spend a Sprint improving, which features wait?

These questions guide discussion. **Not every problem needs a complex scorecard**, and severe incidents must never be downranked just because they are hard to test or score low on "ease."

### 7.2. An Illustrative Priority Matrix

Suppose a team has four candidate problems; assessments below are **hypothetical**:

| Candidate Problem | Current Impact | Evidence Confidence | Safe Small-Trial Feasibility | Decision Direction |
|---|---|---|---|---|
| Stories wait days for test environment | High on release flow; backlog slows | Timestamps and multiple cases exist | Fairly high: trial fixtures in one flow | **Prioritize trialing first** unless higher urgency exists. |
| Too many long meetings | Unclear impact on flow | Mostly opinions | High: trial format tweak | Measure real friction; avoid cutting meetings resolving dependencies. |
| Want to migrate everything to microservices | Unproven benefit; major risk | Low: no dependency analysis | Low if migrating whole system | Do not commit; name specific architecture pain and trial splitting one boundary. |
| Retries create duplicate bookings in production | High data impact, harm risk | Bug verified | Never experiment by leaving bug live | **Respond and fix by severity**, verify safely. |

You cannot compare a data incident with a convenience tweak using one simple point sum. Urgent triage and regular improvement need **distinct policies while sharing a view of total capacity and value**.

### 7.3. Impact–Confidence–Effort: Decision Aid, Not Gospel

A simple table can use three axes:

- **Impact:** if the problem shrinks, what outcomes improve and by roughly how much?
- **Confidence:** how strongly does current evidence support that expectation?
- **Effort:** work to test and roll out, including tests, support, and coordination.

Use **High / Medium / Low** instead of fake precision numbers. If using scores, state openly that they are **heuristics to order discussion**, not true ROI estimates or proof of benefit.

A high-potential-impact item with low confidence may deserve a **short discovery/spike first**, rather than permanent rejection. A tiny easy chore should not jump ahead solely due to low effort.

### 7.4. RICE, WSJF, and What Scores Miss

Teams may encounter **RICE** (Reach, Impact, Confidence, Effort) or **WSJF** (Weighted Shortest Job First, often relating cost of delay and job size) in prioritization. They help discussion when **input definitions are consistent**, yet create **false precision** if every number is guesswork.

For instance, "Reach = 10,000" does not mean 10,000 people are proven to benefit. "Impact = 3" has no scientific unit unless scoring rules are explicit. Safety, legal, dependency, and uncertainty factors must still be examined separately when needed.

**Practical rule:** use scores to **surface debated assumptions**, not hide them. When key data is missing, a small experiment reducing uncertainty can beat building fancier scoring spreadsheets.

### 7.5. When Do You Not Need Another Scoring Scale?

If three people all see **a review step waiting four days because only one person can approve**, data repeats over multiple cycles, and a low-risk trial exists (backup reviewer for one PR type), the team can start trialing right away with clear guardrails. Adding another scoring workshop may only add delay.

## 8. Narrowing Experiment Scope: Small Enough to Be Safe, Large Enough to Learn

An **improvement experiment** is a bounded change meant to test a hypothesis. A sensible scope is **the smallest level still able to generate evidence for the decision needed**, not always one person for one day.

### 8.1. Five Dimensions to Bound Scope

| Bounding Dimension | Question | Example |
|---|---|---|
| **Work type** | Which items only? | Small stories in booking flow; exclude security incidents. |
| **Workflow step** | Where does one policy change? | Trial test-data preparation only before integration testing. |
| **Team / participants** | Who collaborates and decides? | One product team and the environment owner. |
| **Timeframe** | Start, review point, timebox? | Two calendar weeks; never extends indefinitely by default. |
| **User / system exposure** | Sandbox, internal, pilot, or production? | Start in test environment; do not touch live data. |

You can also bound **time windows, devices, data volume, access roles, or feature zones** if that improves safety and cleanly tests the issue.

### 8.2. "Small" Is Not Always Measurable

A team trialing a WIP limit for **one hour** and concluding it had no effect chose a window too short for items to move across the workflow. Conversely, changing the entire company's process for six months makes it impossible to tell which improvement worked.

Pick duration and case counts by:

- **Data arrival rate:** in two weeks, do enough comparable items pass through the observed step?
- **Impact lag:** a test-automation change may need several integrations to show payoff.
- **Change risk:** changing a review rule differs from changing financial transactions.
- **Noise/variance:** holidays, outages, staffing changes, or major campaigns skewing data?
- **Reversibility:** if unhelpful, can we revert to the old policy without data errors?

**Never enforce one fixed day count for every experiment.** A timebox works when it prompts the team to **revisit the decision**, never when it forces waiting until expiry despite an incident.

### 8.3. Change One Primary Variable When Possible

If you simultaneously change review tools, WIP limits, estimation, staffing, and release cadence, seeing cycle time shift still leaves you unable to attribute **what caused the outcome**.

In real life, isolating a single variable is not always possible. Even so, you can:

1. Trial **one primary policy** in a narrow scope.
2. Log concurrent changes occurring in the same period.
3. Keep boundaries and measurement rules consistent.
4. When fair and risk-free, compare against a similar stream/team.
5. Report **confidence levels and confounders**, avoiding premature causal claims.

### 8.4. Never Experiment on Real Users Without Safety Protections

For duplicate bookings, never open a beta deliberately letting the bug happen "to get enough sample." Test fixes via:

- Unit tests for rules and state transitions.
- Integration tests with concurrent requests.
- Sandbox environments verifying retry/timeout behavior.
- Data reconciliation post-fix under safe controls.
- Controlled rollout after passing all quality gates.

**Small process experiments** and **uncontrolled trials of high-risk behavior** are completely different concepts. Never trade user welfare for fast data.

## 9. Improvement Hypotheses and Conditions to Refute Them

### 9.1. Turning a Wish into a Hypothesis

**Wish:** "Reviews must be faster."

**Better hypothesis:**

> "Over two weeks, if two qualified people rotate reviewing small PRs in the booking flow and cap queued PRs, review waiting time for this PR type will decrease, while regressions and end-to-end completion time do not worsen."

This hypothesis specifies:

1. **Subject:** small PRs in one flow.
2. **Intervention:** backup reviewer and queue limit policy.
3. **Expected outcome:** lower review wait time.
4. **Counterbalancing metrics:** regressions and end-to-end cycle time.
5. **Scope / timebox:** two weeks, not system-wide.

### 9.2. Experiment Card Template

~~~yaml
improvement_id: "IMP-04"
problem: "Booking stories wait too long for the test environment"
evidence: "Many items of the same type blocked at Integration Test"
assumed_cause: "Test data must be prepared manually"
hypothesis: "Self-service test data reduces waiting time"
intervention: "Trial safe fixtures for one story type"
scope:
  work_item: "Small stories in the booking flow"
  environment: "Test sandbox, no production data"
  team: "One team and environment owner"
  timebox: "Two working weeks, reviewed by item count"
baseline: "Test wait time and cycle time under same boundaries"
primary_signal: "Distribution of wait time before testing starts"
guardrails:
  - "Do not reduce test-suite reliability"
  - "Do not increase bugs from unrepresentative mock data"
  - "No personal data exposed in test environments"
stop_condition: "Any data/security incident or severe fixture error"
review_decision: "Keep, adapt, expand, or stop based on evidence"
~~~

This is an **illustrative template**. Before running, confirm who holds authority over environments, quality standards, and faulty test-data handling. Never provision resources or alter org-level policies without authorization.

### 9.3. Three Signal Categories Needed

| Category | Question | Example |
|---|---|---|
| **Primary outcome** | What must move if the hypothesis holds? | Test-data preparation wait time drops. |
| **System-wide signal** | Are users or overall flow better off? | Cycle time from story started to Done or release. |
| **Guardrails** | What must not degrade? | Data errors, regressions, security, sustainable pace. |

Never maximize a primary metric by pushing costs downstream. If reviews speed up yet PRs lack tests and production breaks more, the trial **failed the system goal**.

### 9.4. Stop and Adjust Criteria Must Be Set Upfront

A low-risk process trial can stop when **too many items stall** or effort rises with no sign of benefit. Trials touching user data need strict stop criteria on **errors, privacy, correctness, and recoverability**.

**Never wait for the timebox to end once evidence of harm appears.** A timebox is a decision frame, not a license to keep risk live until the end date.

## 10. Assessing Safety and Reversibility Before Testing

### 10.1. Grouping by Reversibility

| Trial Type | Example | Reversibility | Watch Out For |
|---|---|---|---|
| **Collaboration tweak** | Backup reviewer for one PR category. | Usually easy to revert. | Keep mandatory reviews; watch load and quality. |
| **Internal tooling tweak** | Self-service test fixtures in sandbox. | Usually fairly easy if isolated. | Mock data must be valid and contain zero real PII. |
| **Dashboard view change** | Show work item age in Blocked column. | Easy UI reversal. | Do not hide problems by altering measurement rules. |
| **User interface change** | Clarify Pending status wording. | Can toggle off, though prior user experiences already happened. | Test usability and prevent misleading copy. |
| **Data / transaction change** | Modify slot reservation logic or migrations. | May not fully reverse. | Transactions, rollback/compensation, consistency checks. |
| **Large-scale org change** | Reorganize teams, overhaul entire process. | High reversal cost. | Trial narrowly with dialogue and clear authority. |

A **feature flag** can turn off a feature, yet cannot unsend emails, erase saved transactions, or undo user decisions already made. Assess **real-world consequences**, not just commit revertibility.

### 10.2. Defining Blast Radius

**Blast radius** is the scope potentially impacted if a change goes wrong. In team improvements, it may mean:

- One work type or the entire backlog?
- One team or dozens of dependent teams?
- One sandbox or all of production?
- Volunteer users or all customers?
- A low-risk utility or critical financial/data flows?

An **appropriate scope** is wide enough to reveal the mechanism being studied without spreading risk beyond control. A trial on one individual rarely shows team-wide WIP effects; an org-wide pilot is too big to learn safely.

### 10.3. Distinguishing Safe-to-Fail from Fail-Safe

A **safe-to-fail probe** is an experiment designed so **if the hypothesis proves wrong, harm stays bounded**; it does not mean the experiment cannot fail.

**Fail-safe design** means the system defaults toward a safe state when errors happen per business rules. For instance, if unsure whether a partner received a booking command, never auto-declare failure and send an unprotected duplicate booking request.

The two complement each other: improvement probes should be safe-to-fail, while systems under test still require fail-safe mechanics and quality verification.

### 10.4. Stopping an Experiment Is Not Failure by the Proposer

If a solution fails to confirm the hypothesis, **the team gains system understanding**. Evaluate instead:

- Were the question clear and measurements appropriate?
- Were users, data, and quality protected?
- Was counter-evidence recorded honestly?
- Did lessons turn into the next decision?

Stopping early because a key guardrail triggered can be **good risk governance**. Conversely, dragging out an ineffective solution to protect someone's ego is an anti-pattern.

## 11. Plan–Do–Study–Act (PDSA) and Kaizen Cadence

**PDSA** is a learning-loop improvement framework: **Plan → Do → Study → Act**. Many sources also call it PDCA (Plan–Do–Check–Act); both emphasize iterative loops, while **Study** specifically stresses **learning from data and predictions**, not merely checking plan compliance.

### 11.1. Plan — A Question Worth Learning

Specify:

1. Problem and baseline.
2. Cause hypothesis and proposed change.
3. Subject, scope/timebox, and decision authority.
4. Testable predictions.
5. Outcome metrics, guardrails, data-capture method.
6. Stop or rollback criteria.

**Do not write a thirty-page spec** for a small workflow trial. One clear page suffices when risk is low, the question is sharp, and everyone agrees.

### 11.2. Do — Test Small and Record What Actually Happened

During execution:

- Log start time, covered items, and exceptions.
- Do not silently expand to every team mid-trial while still calling it a small experiment.
- Note incidents, leave, staffing shifts, or any major variables.
- Track unfinished work, not just Done tickets.
- Stop and respond if safety conditions break.

A process tweak may require everyone to understand **the new policy**. If half the team enforces a WIP limit and half is unaware, results reflect communication gaps rather than WIP mechanics.

### 11.3. Study — Compare Data Against Predictions, Not Wishes

After the trial:

- Which predictions held, failed, or lacked evidence?
- What shifted in **primary metrics**, **end-to-end flow**, and **guardrails**?
- How strong are item counts for drawing observations?
- Were there confounders, different work mixes, or missing data?
- Did uncounted coordination costs arise?
- What do outlier cases teach?

**Never infer causation from weak correlation.** Improvement after a policy change may stem from easier items or staffing changes. Report findings at their honest confidence level, then test further if needed.

### 11.4. Act — Keep, Adapt, Expand, or Stop

| Result | Potentially Suitable Decision |
|---|---|
| Steady improvement signal, guardrails hold | Keep within trial scope; evaluate controlled standardization/expansion. |
| Benefits appear, yet new costs rise | Adjust policy; retest under refined hypothesis. |
| Insufficient data / flawed definition | Fix measurement; run one more cycle if worth investing. |
| No benefit after fair verification | Stop, record lessons, pivot to another option. |
| Severe risk emerged | Halt expansion; mitigate/respond per authority. |

**Act does not automatically mean "scale up."** Stopping an ineffective practice is a productive outcome because it frees capacity for higher-impact problems.

### 11.5. Kaizen: Improvement as a Shared Team Capability

The **Kaizen** spirit encourages everyone to spot waste, run responsible improvements, and learn continuously. It does not mean each person must submit one idea daily.

A team can improve one small policy every few weeks, ensuring results are measured and understood before stacking overlapping changes. **A sustainable improvement pace** beats sheer counts of retrospective action items.

## 12. End-to-End Case: Picking One Bottleneck and Running a Right-Sized Trial

All data in the following scenario is **hypothetical for practice**, not survey results or forecasts for a real team.

### 12.1. Context

A Scrum Team builds a consultation-booking app. Their Product Goal is **customers can book and manage appointments reliably with minimal support calls**. Developers, Product Owner, Scrum Master, and testing/ops specialists collaborate as needed.

In Retrospective, the team notes:

1. Stories often wait several days before integration testing.
2. Some pull requests are huge and slow to review.
3. Meetings drag on and many struggle to focus.
4. Several stakeholders demand migrating to microservices.
5. A duplicate-submission bug was just spotted in test, though not yet seen in production.

If they immediately pick whichever idea is "easiest to agree on," they might waste a whole Sprint tweaking meeting invites while real bottlenecks and data bugs persist.

### 12.2. Triage Risks Before Picking Workflow Improvements

The team separates **the duplicate-submission bug risking data corruption** from the workflow improvement list:

- Check whether production is affected.
- Write reproduction tests, enforce idempotency invariants, and handle by severity.
- Never use real customers to "verify how often the bug happens."
- Once safely controlled, examine technical causes and detection gaps in the proper improvement loop.

**Never mix mandatory incident response with voting on Retrospective ideas.** Only after triage does the team choose a safe workflow experiment.

### 12.3. Gathering a Baseline for One Work-Item Category

The team selects **small user stories in the booking flow passing through integration testing** over the past four weeks:

| Signal | Pre-Improvement (Hypothetical) |
|---|---:|
| Completed eligible stories | 12 |
| Median pre-test wait time | 4 working days |
| Median cycle time from In Progress to Done | 14 working days |
| Stories in this flow blocked by test data | 8/12 |
| Severe regressions recorded | 1 |
| People authorized to prepare environments | 1 |

The team inspects open items and verifies blocker reasons. Recognizing **medians** show only one angle, they check distributions and the longest-waiting items. They clarify "Done" means verified/integrated to standard, **not replacing time-to-user post-release**.

### 12.4. Forming Cause Hypotheses

Observing work and talking with the environment maintainer reveal:

- Many stories wait on one person to seed mock booking data.
- When that person is away, stories stall.
- Old test data sometimes violates new rules, forcing retests.
- Not all stories are hit: tiny bugs only need unit tests.

**Hypothesis:** if the team has **safe, self-service test-data fixtures for the booking flow**, stories needing integration testing will wait less, and end-to-end cycle time may drop **without lowering quality**.

This hypothesis is plausible because it links to an evidenced queue, **not a guaranteed conclusion**. Another bottleneck like reviews may surface once test waits shrink.

### 12.5. Choosing the Experiment Scope

The team does not build a company-wide test-data platform. They choose:

| Dimension | Trial Scope |
|---|---|
| **Work type** | Small booking-flow stories needing integration testing. |
| **Technical scope** | Fixtures seeding Consultant, Slot, and Appointment with valid states. |
| **Environment** | Isolated sandbox/test only; never touches real customer data. |
| **Team** | One product team collaborating with the environment owner. |
| **Timeframe** | Four weeks observation, with early-stop check if risks appear. |
| **Out of scope** | DB migration, replacing CI pipeline, QA reorg, microservices rewrite. |
| **Primary signal** | Pre-test wait-time distribution for eligible items. |
| **Guardrails** | Test reliability, regressions, permissions, sensitive data protection. |

**Why is this scope sound?** It isolates a suspected mechanism close to the bottleneck, measures across multiple items, and carries far less risk than an architectural overhaul. If eligible items are too few after four weeks, the team **will not claim success just because the timebox ended**.

### 12.6. Execution and Recording

During **Do**:

1. Developers and test specialists agree on representative data, permission rules, and reset mechanics.
2. Fixtures are used in one flow, keeping production PII out of test environments.
3. The team logs timestamps for ready-for-test, test-started, and Done.
4. Stories using the old method or hitting exceptions are noted explicitly.
5. If fixtures produce invalid states or raise false positives/negatives, pause expansion to fix them.

The team keeps tracking stories still waiting for testing, not just completed ones. **An improvement that strands hard items in progress** is not a success merely because easy stories closed quickly.

### 12.7. Post-Trial Metrics and Calculations

Suppose after four weeks, under identical boundaries and logged conditions:

| Signal | Before | After Trial |
|---|---:|---:|
| Completed eligible stories | 12 | 13 |
| Median test wait time | 4 days | 1.5 days |
| Median cycle time | 14 days | 10.5 days |
| Completed stories blocked by test data | 8/12 | 3/13 |
| Severe regressions recorded | 1 | 1 |
| Sensitive-data incidents in test environment | 0 | 0 |

Reduction in **median test wait time**:

\[
\frac{4-1{,}5}{4}\times100\% = 62{,}5\%
\]

Reduction in **median cycle time**:

\[
\frac{14-10{,}5}{14}\times100\% =25\%
\]

**Do not infer:** "Fixtures definitely caused a 25% cycle-time drop for all stories." Sample sizes are only 12 and 13 items, potentially differing in complexity, holidays, and staffing; review speed or API dependencies may also have shifted. Equal regression counts of 1 across periods **do not prove** equal reliability given small samples and potentially different severities. Median cycle time also **does not equal the sum of per-step medians**.

### 12.8. Study: Examining Unexpected Results Too

The team sees:

- Test wait time dropped clearly in the observed sample.
- Cycle time also fell, yet some items still waited long in review.
- Some fixtures could not simulate partner API timeout states.
- The environment maintainer faced fewer interruptions, though operational docs were needed.

These new findings do not negate initial gains; they reveal **next improvement directions** and **current scope limits**.

### 12.9. Act: Post-Trial Decision

The team decides:

1. Keep fixtures for the tested story type and add tests protecting data/state validity.
2. Do not immediately expand to every system; assess fit and need per flow.
3. Put partner API timeout risks into discovery / separate integration testing.
4. Watch review waiting times to see whether the bottleneck shifted.
5. Share results and limitations with the Product Owner, stakeholders, and users when appropriate.

**Takeaway:** An experiment is worthwhile because it **produces actionable change and understanding**, not because it hits a pretty percentage.

## 13. Comparing Too-Small, Right-Sized, and Too-Large Scopes

### 13.1. Review Policy Example

| Scope | Risks / Gaps | Assessment |
|---|---|---|
| **One single PR in one morning** | Outcome depends on the individual and PR difficulty, not workflow. | Useful to sanity-check mechanics; **insufficient** for process conclusions. |
| **Small PRs in one flow over several weeks, with standard reviews** | Still variable, yet captures queues and quality. | **Better suited** to learn about review policy. |
| **All PRs across all teams, dropping current review roles immediately** | Scope, ownership, and risk shift together. | Hard to attribute causes and unsafe if mandatory controls vanish. |

### 13.2. Pending Status UI Example

| Scope | What Is Learned | What Remains Unproven |
|---|---|---|
| **Prototype with a few suitable users** | Do they understand the message and know what to do next? | Production reliability, rare edge-case error rates. |
| **Usability session with simulated slow network** | How users react when confirmation is delayed. | Backend duplicate prevention and all user segments. |
| **Safe pilot with monitoring** | Real-world usage and reliability within bounded exposure. | Generalizing to all users or claiming firm causation. |
| **Immediate full release to gather data** | Gets large volume quickly. | Exposes customers to risk before safeguards are ready. |

Testing at one level does not eliminate verification at another. **Prototypes are useful yet never replace integration tests**, while production pilots cannot explain why users double-clicked without qualitative context.

### 13.3. Small Size and Representativeness Are Distinct Criteria

Testing solely with internal Developers catches early crashes yet fails to mirror how first-time customers read the UI. Conversely, inviting many users while a data-corruption bug remains unfixed is reckless.

To keep trials both small and informative:

- Pick **the right user group / work type** tied to the hypothesis.
- Include **important boundary cases**, not just the happy path.
- Clarify what the sample can answer and **what it cannot answer**.
- If estimating rates at scale, design proper metrics and duration.
- For high risks, prioritize technical/safety verification before expanding exposure.

### 13.4. Do Not Expand a Trial When the Problem Has Shifted

If after two weeks the team realizes **test wait time is no longer the constraint** while reviews are backed up, do not keep building extra fixtures merely because an old plan said "automate the entire test environment." Use Study findings to **change the decision**.

That is adaptive planning: keep Product Goals and quality standards steady while letting improvement tactics evolve with new evidence.

## 14. Analyzing Results When Data Is Sparse, Noisy, or Mixed

### 14.1. Never Compare Only One Before–After Number

A review-process trial may coincide with fewer complex features. Cycle time may fall with minimal contribution from the new policy. Conversely, a major outage pulling everyone into firefighting can raise cycle time even during a helpful trial.

Record simultaneously:

- Item counts and work mix.
- Observation window and lag between intervention and effect.
- Shifts in capacity, staffing, holidays, incidents, and tools.
- Distributions, outliers, and work item age.
- System-wide metrics and guardrails.
- Direct practitioners' views without treating opinions as causal proof.

### 14.2. Distinguishing Signal from Cause

**Signal:** after adding backup reviewers, review waiting time dropped.

**Cause hypothesis:** backup reviewers shrank the queue.

**Alternative explanations:** smaller PRs, fewer absences, lower upstream pull rate, or steadier CI.

When all variables cannot be controlled, report honestly:

> "Within the trial scope, wait time decreased relative to baseline; this is a positive signal. We cannot yet separate the backup-reviewer policy's effect from concurrent shifts in PR size and incoming workload."

That is **far more trustworthy** than claiming "proven 50% productivity boost."

### 14.3. Choosing Appropriate Comparison Designs When Needed

Depending on the goal, teams can:

1. Compare **before–after** using consistent metric definitions while logging confounders.
2. Watch **two similar streams** for divergence, cautiously since streams rarely match completely.
3. Trial **controlled alternation** of a low-risk policy when fair and operationally safe.
4. Run controlled experiments with comparison groups when genuinely justified, measurable, and properly safeguarded.

Never force every improvement into an A/B test. **Safety protections and fixes for verified bugs** do not require leaving a control group of users exposed to harm.

### 14.4. "No Difference Observed" Does Not Always Mean "Ineffective"

If only three items finished in two weeks, throughput and cycle time lack the data to detect reliable change. Conversely, with ample cases and zero useful movement, **stop or revise the hypothesis** instead of dragging it on.

Distinguish four outcomes:

- **No benefit observed within an adequate scope.**
- **Insufficient data to evaluate.**
- **Local improvement while guardrails degraded.**
- **Positive signal; check durability and scalability.**

These four findings lead to **four different decisions**.

### 14.5. Median, Mean, and Very Slow Outliers

Suppose cycle times for five stories are **3, 4, 4, 5, and 24 days**:

- **Median:** 4 days.
- **Mean:** \((3+4+4+5+24)/5=8\) days.

Reporting only a 4-day median hides a 24-day tail item causing severe harm. Reporting only an 8-day mean misrepresents typical experience. Inspect **distribution, outliers, work item age, and impact**, rather than arguing over one summary statistic.

## 15. Connecting Improvement with Scrum, Kanban, and XP

### 15.1. Scrum: Retrospective Selects Improvements Without Replacing Product Goal

In Scrum, the **Sprint Retrospective** lets the Scrum Team inspect individuals, interactions, processes, tools, and Definition of Done, then plan ways to lift quality and effectiveness. It is the natural place to raise issues, review evidence, and select experiments.

However:

- The **Sprint Goal** is the Sprint Backlog commitment; never replace it with a sprawling improvement checklist.
- The **Product Owner** is accountable for maximizing product value and effective Product Backlog management.
- **Developers** are accountable for planning Sprint work, upholding quality, and building Increments meeting DoD.
- The **Scrum Master** helps improve Scrum effectiveness, facilitates removing bottlenecks, and coaches improvement.

The Scrum Team can pull impactful improvements into the Sprint Backlog or adapt mid-Sprint when suitable; **no need to wait for the next Sprint Retrospective** to address urgent visible issues. Still honor existing authorities, constraints, and commitments.

### 15.2. From Sprint Review to Improvement Problems

**Sprint Review** lets the Scrum Team and stakeholders inspect Sprint outcomes, Product Goal progress, and environmental changes. Feedback like "customers don't understand Pending" may spark:

- A new product requirement.
- A defect needing resolution.
- A UX hypothesis worth usability testing.
- A process question on how early feedback is gathered.

Never turn every Sprint Review note into "the Scrum Team must move faster." Sometimes the issue is **misunderstanding user needs**, not **lack of speed**.

### 15.3. Kanban: Flow- and WIP-Driven Improvement

Kanban emphasizes **defining and visualizing workflow**, controlling WIP, pull policies, feedback loops, and improving flow. For a WIP-limit trial:

1. Publish workflow start/finish boundaries.
2. Define WIP limits and urgent/expedite policies.
3. Measure WIP, throughput, cycle time, and work item age.
4. Observe blockers and quality as the team prioritizes finishing.
5. Revisit policies based on data and lived work experience.

**WIP limits are not ends in themselves:** if set so low that people stall or critical incidents wait, adjust the policy rather than fudging metrics to match the number.

### 15.4. XP: Improving Safe Changeability

High-impact issues often involve **late technical feedback**: regressions found at Sprint end, massive unreviewable PRs, or changes in one module breaking many others.

Candidate XP practices:

- **TDD:** write tests first for error-prone business rules.
- **Continuous Integration:** integrate more often to surface defects early.
- **Pair programming:** tackle complex work and spread knowledge.
- **Refactoring:** reduce coupling where it genuinely slows changes.
- **Small releases:** learn from shipped software once safety criteria hold.

Trial **one clear technical change** with quality criteria, rather than imposing a ritual checklist and treating compliance as the end goal.

### 15.5. Lean: System-Wide Optimization Without 100% Busyness

If development finishes ten stories/week while testing handles only four, boosting coding capacity merely inflates WIP and wait times. Lean looks for **system-wide constraints** and cuts waste from handoffs, waiting, and rework rather than maximizing isolated utilization.

**Capacity to absorb variation**, learning time, reviews, and reasonable incident response are not automatically waste. Pushing everyone to 100% utilization destroys adaptability in uncertain knowledge work.

## 16. Anti-Patterns That Make Continuous Improvement Ineffective

| Anti-Pattern | Sign | Consequence | Correction |
|---|---|---|---|
| **Picking a solution before understanding the problem** | Retro opens with "we must switch tools." | High effort while real queues stay intact. | Write problem statement and evidence before solutions. |
| **Preferring visible tweaks over vital issues** | Polishing dashboard colors while ignoring rare data corruption. | Improvements miss goals and risks. | Triage severity and evaluate impact across dimensions. |
| **Vote counts replacing impact assessment** | Most-liked idea wins automatically. | Quietly affected parties get ignored. | Combine user info, flow data, quality, and authority. |
| **Opinions with no baseline** | "Review is super slow" with no wait durations. | Impossible to tell if trials helped. | Capture sufficient timestamps, distributions, and blocker reasons. |
| **Analyzing numbers without knowing boundaries** | Team A counts Done at merge; Team B at release. | False comparisons and local optimization. | Set explicit metric contract, start/finish, and work types. |
| **Unfalsifiable proposals** | "This process tweak will definitely boost morale." | No way to evaluate or stop. | Write hypothesis, prediction, and refuting evidence. |
| **Changing everything at once** | Changing CI, org chart, WIP, and backlog in one cycle. | Hard to isolate mechanisms; causes overload. | Trial one primary change; log concurrent shifts. |
| **Experiment too tiny to learn** | Trialing WIP policy one morning on one ticket. | Insufficient flow cases or duration. | Pick sample/scope capable of revealing effects. |
| **Experiment too large and hard to reverse** | Org-wide reorg to test if speed rises. | Huge blast radius, high risk, hard to learn. | Slice by work type/team/timebox; protect users. |
| **No guardrails** | Faster reviews by skipping crucial checks. | Regressions and lost trust. | Track flow alongside quality, safety, and user metrics. |
| **Using users to test severe defects** | Opening beta while knowing duplicate-booking risk exists. | Pushes harm onto customers. | Respond, test in sandbox, ship safely post-fix. |
| **Watching finished tickets only** | Hard work stalls for weeks unseen by cycle time. | Masks WIP and delay risk. | Monitor work item age and blocked items alongside. |
| **Goal is "keep everyone busy"** | Assigning extra tasks while waiting for feedback. | Inflates context switching and queues. | Manage WIP, prioritize finishing, keep sensible slack. |
| **Using improvement for blame** | "Fix QA because QA is weak." | Hides bugs and destroys collaboration. | Analyze system conditions, permissions, and process. |
| **False-precision confidence scores** | Confidence 91.7% guessed by one person. | Disguises uncertainty and invites number fights. | State evidence sources, limits, and realistic confidence. |
| **Assuming metric gains prove causation** | Cycle time falls after a sprint with fewer big stories. | Scaling decisions rest on false conclusions. | Check work mix, distribution, and concurrent variables. |
| **No post-trial decision** | Every action item lingers across multiple retros. | Zero learning; capacity stays locked. | Set review date, owner, and keep/adapt/stop branches. |
| **Standardizing before verifying** | One team trials a week and mandates it org-wide. | Results may worsen in other contexts. | Expand incrementally; respect workflow differences. |
| **Judging retros by action-item volume** | Must finish 10 action items every Sprint. | Produces trivial busywork. | Judge by outcomes, flow, quality, and lessons learned. |
| **Equating failed hypotheses with failed people** | Proposers criticized when trials miss predictions. | Nobody admits counter-evidence. | Value rigorous trial design and honest learning. |

### 16.1. Improvements That "Look Fast" Yet Erode Quality

A team skips reviews on sensitive changes to cut wait times. Week-one reports show more merged PRs. Next month, an authorization leak hits production, triggering emergency response and data repair.

That is **single-step optimization**, not system improvement. If review bottlenecks flow, examine PR size, backup reviewers, review standards, automated checks, and early verification—**never drop mandatory safeguards**.

### 16.2. Changing Process Before Agreeing on Goals

Two teams both say "we want fewer meetings." One suffers overlapping status calls interrupting focus; the other lacks alignment and regularly builds the wrong requirements. A blanket "cut meetings 50%" policy might help the first team while hurting the second.

Choose improvements around **actual workflow pain**, never a one-size-fits-all recipe. Try trimming a low-value status call in Team 1, while adding early business-example alignment in Team 2.

### 16.3. Problem Boards Becoming "Idea Graveyards"

If a team logs dozens of issues without making decisions, later meetings repeat the exact same complaints. An effective tracker captures:

- Problem framed by impact.
- Evidence or uncertainty level.
- Status: investigating, selected for trial, learned, deferred, stopped.
- Collaborators and review date.
- Final decision with rationale.

No new software is required for this; a simple shared page works.

## 17. Practice Scenarios with Guided Answers

### Scenario A — Picking a Problem from Retrospective

A team has three candidates:

- **A:** Test environment routinely waits three days, hitting many stories and logged for six weeks.
- **B:** Several members dislike the backlog tool's UI colors.
- **C:** A timeout bug capable of double-booking was reproduced in integration testing.

**Questions:**

1. Which issue must follow incident/risk triage rather than waiting for a vote?
2. Once risk is controlled, which candidate deserves workflow improvement priority first, and why?
3. Propose a narrow scope and three metrics to trial that candidate.

**Guidance:** **C** needs immediate severity-based triage and fixing since it threatens data invariants. Among workflow improvements, **A** has clearer flow impact and evidence than B. Trial self-service fixtures for one user-story group in sandbox, tracking test wait time, end-to-end cycle time, and test bugs/reliability as guardrails.

### Scenario B — Experiment Too Small

A Scrum Team enforces a two-story development limit for exactly **half a day**, during which only one story moves through testing. They conclude "WIP limits do not improve cycle time."

**Questions:**

1. Is this scope enough to evaluate?
2. What would a better trial look like?
3. How should both finished and unfinished work be observed?

**Guidance:** Too few items and too brief a window to see flow effects. Trial on one work type and team over several weeks or enough items, defining start/finish, WIP, and blocked rules. Track Done throughput/cycle time alongside open work item age; inspect variance and quality.

### Scenario C — Experiment Too Large

A manager wants to replace the backlog tool, team structure, CI pipeline, code-review process, and release cadence company-wide in two months to "accelerate Agile."

**Questions:**

1. Why will it be hard to tell which change worked?
2. What operational and human risks could emerge?
3. How could this be narrowed into a first experiment?

**Guidance:** Changing many variables simultaneously obscures mechanisms and overloads coordination. Pick one measured pain like review wait time, trial backup reviewers for one PR type in one team, keep safety policies intact, and compare flow/quality. Use that evidence before deciding on tool or org changes.

### Scenario D — Dashboard Looks Prettier While Bugs Rise

A team cuts median review time from 3 days to 1 day by removing authorization-change review checks. Afterward, improper-access incidents rise from 0 to 3.

**Questions:**

1. Can this be declared a successful improvement?
2. Which guardrail was missed?
3. Propose a lower-risk alternative experiment.

**Guidance:** No; quality and security suffered. Restore/adjust controls per authority, examine PR sizes, add automated static rules, train backup reviewers, and place authz tests at proper layers. Measure wait time alongside defects and recoverability.

### Scenario E — Calculating Percentage Change

A story type's baseline has **median test wait time of 5 days**. After an experiment under comparable boundaries, the metric is **3 days**.

1. What is the absolute reduction in days?
2. What is the relative percentage reduction?
3. Can you claim the trial change caused the entire improvement?

**Answer:** (1) **2 days**; (2) \((5-3)/5\times100\%=40\%\); (3) **not yet**—inspect sample size, item traits, confounders, distribution, guardrails, and unfinished work.

### Scenario F — Little's Law and Inference Limits

A fairly stable workflow has **average WIP of 15 items** and **average throughput of 5 items/week**. The team wants to cut WIP to 10 while expecting steady throughput.

1. What is current average time in the system per the model?
2. At WIP 10 and unchanged throughput, what does the model yield?
3. Can you promise every item finishes within two weeks?
4. If open items keep growing continuously, what is the risk of applying this formula?

**Answer:** (1) \(15/5=3\) weeks; (2) \(10/5=2\) weeks; (3) no, this is an **average relationship under stability**; (4) the system is unstable—check arrival/departure rates, WIP, time distributions, and measurement boundaries.

### Scenario G — Results Do Not Match Hypothesis

A team trials standardized PR templates for three weeks. Review comments drop, yet end-to-end cycle time stays flat and test wait time rises. The proposer wants to extend for three months because "PR templates look cleaner."

**Questions:**

1. What may have improved locally?
2. Could the bottleneck have shifted?
3. What is a responsible Study/Act decision?

**Guidance:** PR templates may aid review readability, yet end-to-end value is unproven. Inspect WIP, test queues, and quality. Keep genuinely useful template parts, drop costly bureaucracy, and tackle the current bottleneck; never expand merely to defend an original idea.

### Scenario H — Unrepresentative Sample

A team updates the booking screen and trials it with six Developers on new phones over fast Wi-Fi. All finish quickly. After release, customers on older devices and slow networks keep hitting errors.

**Questions:**

1. Is this a scope limit or sampling flaw?
2. How should it be retested?
3. What must still be verified on the backend?

**Guidance:** Both scope and sample missed the conditions customers face. Test tasks with representative devices, throttled networks, and target users; observe status comprehension. Backend must still verify duplicate protection, retries, timeouts, and data authorization before broad rollout.

### Scenario I — High Maintenance Cost Despite Good Primary Metric

A team writes a script generating test data automatically; wait times drop, yet the script needs two Developers fixing it daily whenever schemas change. Occasionally it seeds bad data causing false test failures.

**Questions:**

1. Why can't wait time alone justify scaling up?
2. Which costs should be measured?
3. What could the next PDSA cycle try?

**Guidance:** Track false failures, maintenance hours, bad-data bugs, onboarding cost, and reliability. Trial stable fixture/seed contracts for one module or improve schema-sync mechanics, keeping scope bounded until net system cost is acceptable.

### Scenario J — Everyone Offers Solutions, Nobody States a Problem

In Retrospective, action items are "add Jira plugin," "drop Daily Scrum," "build microservices," and "lengthen refinement." The team disagrees on which pain points they address.

**Questions:**

1. Rewrite at least two items as **impactful problems**.
2. What evidence does each problem need?
3. What small experiment would yield decision-making info?

**Guidance:** Write "stories often wait two days for acceptance-criteria confirmation before Developers proceed," then measure blocked/rework and trial example alignment with the Product Owner before pulling stories. Or "changing booking-status rules forces edits across three modules and breaks tests," then map dependencies and trial isolating policy in one use case with protective tests. Never treat tool names or architecture styles as problems by themselves.

## 18. 60–75 Minute Workshop: Selecting a Problem and Designing an Experiment

### 18.1. Group Prompt

An Agile team builds a booking feature. Over the past month:

- Customers report sometimes not knowing if bookings are confirmed.
- Stories frequently wait for integration testing.
- Some Developers feel Daily Scrum fails to remove blockers.
- A retry bug risking double-booking was just spotted.
- Management suggests migrating to microservices.

Your task is to **choose one high-impact recurring improvement problem after triaging urgent risks**, then design an **experiment that is safe and produces learning**.

### 18.2. Session Structure

| Time | Activity | Output |
|---|---|---|
| 0–10 min | Confirm Product Goal, mandatory risks, and affected users. | Decision boundaries; urgent risks separated. |
| 10–20 min | Sort symptoms, problems, assumed causes, and solutions. | 2–3 impactful problem statements. |
| 20–35 min | Inspect existing evidence, metrics, and gaps; pick one priority problem. | Baseline/data sources, selection rationale. |
| 35–50 min | Design hypothesis and scope across five dimensions. | One experiment card with timebox/guardrails. |
| 50–60 min | Simulate counter-evidence or incidents; set stop criteria. | Protective scenarios and possible decisions. |
| 60–75 min | Peer critique and confirm owner plus review point. | Ready-to-run PDSA plan. |

Compress this frame for smaller problems or expand when deep data analysis is required. **Never let a workshop delay handling an active safety incident.**

### 18.3. Condensed A3 Improvement Template

~~~text
1. CONTEXT / PRODUCT GOAL
   Which user outcome or value is affected?

2. PROBLEM STATEMENT
   Symptoms:
   Problem and consequence:
   Start/finish boundaries:

3. CURRENT CONDITION
   Available evidence:
   Baseline and distribution:
   Open/blocked items:
   Reliability and missing data:

4. CAUSE HYPOTHESIS
   Plausible causes:
   Supporting / counter-evidence:
   What to verify next:

5. PRIORITY RATIONALE
   Impact / severity / cost of delay:
   Confidence / control / effort:
   Competing issues and opportunity cost:

6. EXPERIMENT
   Primary intervention:
   Work type / workflow step / team:
   Environment / exposure level:
   Timebox / owner:

7. MEASURE AND SAFETY
   Primary signal:
   End-to-end signal:
   Guardrails:
   Stop/rollback/incident response:

8. STUDY AND ACT
   Initial prediction:
   Observed results / exceptions:
   What was learned:
   Keep / adapt / expand / stop:
   Decision maker and review date:
~~~

**A3** here denotes concise problem framing and reasoning—no strict paper size or universal corporate template is required. What matters is that **someone else can audit the reasoning and evidence behind the decision**.

### 18.4. Sample Completed Plan

**Chosen problem:** Booking stories wait days for the test environment, delaying updates for customer-reported pain.

**Baseline evidence:** Four weeks of blocked data show frequent waits for test-data setup; several retests stemmed from faulty fixtures.

**Hypothesis:** Self-service fixtures for one flow will cut wait time and cycle time without increasing bugs.

**Scope:** One team, one story type, sandbox, four weeks; zero production data.

**Primary metric:** Wait-time distribution before test preparation.

**System-wide signal:** Cycle time from start to Done and work item age of open work.

**Guardrails:** Test reliability, regressions, permissions, sensitive data.

**Review criteria:** Compare data with prior period, check item counts and work-mix differences; if gains appear and guardrails hold, keep in scope before assessing expansion. If fixtures cause serious bad data, stop and fix.

**Out of scope:** Full architecture overhaul, changing all tools, starting more concurrent stories.

### 18.5. Workshop Evaluation Criteria

A strong plan answers:

1. Does the problem have **clear impact and evidence** rather than just proposing a tool?
2. Are symptoms separated from assumed causes?
3. Is scope narrow enough to protect users yet rich enough to learn?
4. Are there **system-wide** metrics and guardrails, not only local metrics?
5. Are review timing, stop criteria, and ownership explicit?
6. If results refute the hypothesis, what will the team do?
7. Can lessons feed back into real backlog/process changes?

## 19. Checklist for Problem Selection and Experiment Design

### Before Selecting

- [ ] Clearly stated affected users, product, or workflow.
- [ ] Distinguished **symptoms, problems, cause hypotheses, and solutions**.
- [ ] Backed by suitable metrics, observations, or feedback while knowing source limits.
- [ ] Checked open, blocked, and reworked items—not only Done tickets.
- [ ] Baseline specifies start/finish boundaries, units, and timeframe.
- [ ] Assessed severity and safety obligations before ranking workflow ideas.
- [ ] Weighed impact, urgency, confidence, effort, and opportunity cost.
- [ ] When a tool/architecture is proposed, asked **which problem it solves**.

### When Bounding the Experiment

- [ ] Has a **falsifiable hypothesis** predicting primary signals.
- [ ] Picked the right work type and workflow step to learn from.
- [ ] Specified team/collaborators, environment, and timeframe.
- [ ] Scope can generate evidence—not "one ticket for one hour."
- [ ] Avoided changing multiple major variables together when avoidable.
- [ ] Included end-to-end and counterbalancing quality metrics.
- [ ] Set stop criteria, incident authority, and recovery plan.
- [ ] Never tests by letting severe data/security bugs harm real users.
- [ ] Applied data-protection and access controls where needed.

### During Execution and Evaluation

- [ ] Recorded how thoroughly the intervention was actually applied.
- [ ] Monitored unfinished items and exceptions, not only quick closures.
- [ ] Kept metric definitions consistent and logged confounders.
- [ ] Compared results against **initial predictions**, not wishes.
- [ ] Avoided firm causal claims from small samples or uncontrolled before–after data.
- [ ] Rejected local gains when guardrails degraded.
- [ ] Decided **keep, adapt, expand, or stop** with rationale and owner.
- [ ] Reflected lessons into working agreements, backlog, or next trial plans.
- [ ] Logged unsuccessful trials as learning rather than hiding them to save face.

## 20. Core Takeaways

**Continuous improvement does not start from a list of solutions.** It starts from **problems with real impact**, stated clearly enough that a team sees who bears the consequences and where evidence sits. From there, the team forms a cause hypothesis, selects a leverage point, and designs an experiment with fitting scope, metrics, and safety rules.

Five questions worth remembering:

1. **Why improve this right now?** What impact do users, workflow, or quality face?
2. **What do we truly know vs. assume?** Are symptoms and causes kept distinct?
3. **What is the smallest scope that still teaches?** Work type, step, team, timebox, and exposure?
4. **How will we measure results without causing harm?** Baseline, end-to-end signals, and guardrails?
5. **What will we decide afterward?** Keep, adapt, expand, or stop, and who owns it?

**PDSA** structures learning loops; Scrum's **Retrospective and Sprint Review** inspect team effectiveness and product value; **Kanban** exposes WIP, queues, and delays; **XP** enables safe technical trials and refactoring. These approaches reinforce one another when teams **measure the right problem, pick intentional changes, and learn from real working software**.

**Worthwhile improvement is rarely the biggest project or most applauded idea; it is the change that makes the system measurably better with credible evidence, controlled risk, and readiness to keep adapting next loop.**

### Foundational References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — Agile values, especially collaboration, working software, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — frequent delivery, technical excellence, sustainable pace, and regular reflection to adjust.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Sprint Retrospective, Sprint Review, Increment, Definition of Done, and Scrum Team accountabilities.
- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, WIP, cycle time, throughput, work item age, and flow improvement.
- [Lean Enterprise Institute](https://www.lean.org/) — value-stream thinking, problem solving, Kaizen, and learning through improvement.
- [The W. Edwards Deming Institute](https://deming.org/) — systems thinking, PDSA, and learning from variation.
- [DORA](https://dora.dev/) — reference on software delivery capability, stability, and technical improvement.

# Analyzing Root Causes of Delays, Defects, and Recurring Impediments

## 1. Why Does a Team Keep Running Into the Same Problem?

A team developing an online learning platform goes through four consecutive Sprints with the same story:

- In the first half of the Sprint, Developers start many user stories; everyone stays busy.
- In the final days of the Sprint, many pull requests wait for review or the integration test environment.
- Some tests fail intermittently; the team reruns them until they turn green.
- Course enrollment occasionally creates duplicate records when learners click repeatedly.
- The Sprint Retrospective concludes again: "Next time we must test earlier and coordinate better."

The team holds Retrospectives, captures plenty of feedback, and sends thorough reports, yet the problems keep recurring. Why?

Because **seeing a symptom is not the same as understanding the mechanism creating the symptom**. Simply urging everyone to "be more careful," "work faster," or "stop bunching at Sprint end" does not change pull policies, review queues, test data, or how the enrollment flow is designed—the very conditions recreating the problem.

In the **Continuous Improvement** chapter of **AGILE_DEVELOPMENT**, we learn how to **analyze the causes of delays, defects, and recurring impediments** to introduce verifiable systemic changes. The material connects Agile values (early feedback, incremental delivery, adaptation, and improvement) with **user stories, Product Backlog, Scrum, Kanban, XP**, and workflow metrics.

**Central question:** *What in our product design, engineering, workflow, or collaboration causes undesired outcomes to keep happening; what evidence supports that hypothesis; and what small change will test the cause?*

## 2. Distinguishing Symptoms, Events, Causes, and Impacts

A good investigation starts by naming each type of information accurately.

| Concept | Meaning | Example in Learning Platform Team |
|---|---|---|
| **Observed event** | Something that happened with a timestamp and evidence | PR-42 was opened Monday and got its first review on Thursday |
| **Symptom** | Visible sign of a problem | Work reaches Done late and many stories wait for testing |
| **Impact** | Consequence on users, value, quality, or workflow | Missed opportunity to verify enrollment flow before cohort launch |
| **Direct cause** | Closest mechanism producing the event | PR was not reviewed yet so it could not be integrated |
| **Contributing conditions** | Policies, structures, constraints making the issue likelier or worse | Only one person holds review rights, high WIP, reviewer often interrupted |
| **Improvable systemic cause** | Recurring condition we can change to cut likelihood/harm | No review-backup policy when the owner is overloaded |
| **Hypothesis** | Unconfirmed explanation | "The review bottleneck is the main reason cycle time stretches" |
| **Corrective action** | Change to reduce current harm or prevent recurrence | Review together before pulling new work; train backup reviewers |

**A symptom does not necessarily have only one cause.** A PBI may be delayed by waiting on review, missing test data, vendor dependencies, and late scope clarification. Conversely, one cause such as **excessive WIP** can contribute to many symptoms: slow reviews, late testing, more integration bugs, and a sense that "everyone is busy."

### 2.1. An Example of a Sound Problem Description

**Vague and blame-prone:** "QA is slow so we missed the Sprint."

**More specific and verifiable:**

> "Over the past three Sprints, many PBIs finished coding yet waited two to five working days for integration testing. There is only one shared test environment; when two branches alter data concurrently, test suites interfere with each other. This raises cycle time and makes achieving the Sprint Goal unpredictable."

The second description states **context, signs, and mechanisms to investigate** without accusing an individual of "performing poorly."

### 2.2. Delays, Defects, and Impediments Are Not the Same Problem Type

- **Delay:** time to outcome exceeds expectation. May stem from actual processing time, queues, dependencies, or scope changes.
- **Defect:** actual behavior fails defined requirements/quality expectations. Can be caught pre- or post-release.
- **Impediment / blocker:** something stopping or slowing progress, such as missing access rights or an unavailable environment.
- **Incident:** an event significantly affecting service or users, requiring severity-appropriate response.

The three can connect: an unstable integration environment creates an impediment, causing late defect detection, which extends time to Done.

## 3. Systems Thinking: Replacing "Who Caused It?" with "What Conditions Allowed It?"

**Systems thinking** views outcomes as products of interactions among people, processes, policies, tools, architecture, data, and environments.

A reviewer can be deeply conscientious and still become a bottleneck if:

1. Only they hold approval rights for all changes.
2. Many large PRs arrive simultaneously at Sprint end.
3. They also handle production support and get interrupted often.
4. There is no agreement on review timing or backup reviewers.

Under those conditions, slogans like "review faster" do not alter what creates the queue.

### 3.1. Multiple Causal Layers

| Layer | Question | Example |
|---|---|---|
| **Nearest trigger** | What directly led to the failure? | Two requests wrote progress concurrently |
| **Technical mechanism** | Why did the trigger yield wrong results? | State overwrite without version checking |
| **Latent condition** | Why did the faulty mechanism exist? | No concurrency tests at the DB boundary |
| **Organizational condition** | Why wasn't the gap caught early? | Integration testing bunched at Sprint end; shared environment flaky |
| **Detection / mitigation condition** | Why wasn't the incident prevented or caught promptly? | Lacked logs/alerts and suitable response workflow |

Not every investigation needs to walk all five layers. **The goal is understanding actionable factors**, not chasing an infinitely deep answer.

### 3.2. "Root Cause" Is Usually Not a Single Point

The term *root cause* helps emphasize looking past symptoms, yet complex systems usually involve **multiple necessary or contributing conditions**, not one lone cause.

For example, a duplicate-enrollment bug might simultaneously require:

- Two near-concurrent requests.
- Non-atomic check-then-insert logic.
- Missing database constraints.
- Insufficiently representative concurrency tests.
- Unspecified retry behavior.

Fixing one factor may lower risk, yet **never conclude all issues are eliminated** while other failure paths remain.

### 3.3. Relationship Diagrams Reveal Feedback Loops

~~~mermaid
flowchart TD
    A["Many PBIs started at once"] --> B["WIP and PRs awaiting review rise"]
    B --> C["Integration and testing arrive late"]
    C --> D["Defects found near Sprint end"]
    D --> E["Pressure to finish and rush fixes"]
    E --> F["Less capacity to improve pipeline and design"]
    F --> G["Bottlenecks/defects likely to recur"]
    G --> E
    H["Limit WIP, swarm to finish, fix CI"] --> B
~~~

Arrows indicate **causal hypotheses to test**, not proof merely from drawing a diagram. A WIP intervention can affect queues; the team must still measure and watch quality to see if it truly works.

## 4. When to Analyze Deeply vs. Act Immediately?

Not every minor bug needs a long analysis meeting. Conversely, recurring issues or severe impacts should not be closed with a mere "fixed."

| Situation | Action Priority | Appropriate Analysis |
|---|---|---|
| Production incident affecting learner data | Contain impact, respond per policy | Once safe, investigate mechanism, detection, and contributing factors |
| Minor, easily reproducible regression | Fix, verify, integrate | Log cause if recurring; large investigation unnecessary |
| PRs routinely wait several days | Observe flow and lower current delay risk | Analyze queues, WIP, review rights, and policies |
| Recurring flaky CI tests | Restore trustworthy test signal | Isolate code, data, run order, environment, and dependencies |
| Work blocked awaiting external approval | Contact authorized owner, make risk visible | Inspect wait times, request timing, and earlier preparation |
| Single low-impact anomaly | Record and monitor suitably | Do not infer systemic cause from one observation |
| High-risk near miss | Preserve evidence and lower risk | Investigate before a real incident occurs, aligned with safety needs |

### 4.1. Separating Incident Response from Preventive Improvement

For an active impactful incident:

1. **Protect users and data first:** contain impact, disable harmful paths, or apply approved mitigations.
2. **Restore service safely:** fix, roll back, or activate fallback within authority.
3. **Record facts:** timeline, sanitized logs, code revisions, environment state, and outcomes.
4. **Post-incident analysis:** what conditions created the incident and delayed early detection?
5. **Improve and verify:** assign action, follower, and evidence of effectiveness.

**Never wait for full root-cause analysis before stopping ongoing harm.** Yet do not stop at a temporary patch if the risk can recur.

### 4.2. Investigation Investment Must Match Severity

A serious data-authorization flaw may need cross-functional review and legal/security processes. A minor formatting bug may only need a regression test and review improvement. **Severity, recurrence likelihood, and cost of failure** should dictate analysis depth.

## 5. Investigation Workflow: From Facts to Improvement

A practical workflow can follow eight steps:

~~~mermaid
flowchart TD
    A["1. Define problem and impact"] --> B["2. Protect service if risk is active"]
    B --> C["3. Gather timeline and evidence"]
    C --> D["4. Map workflow / failure mechanism"]
    D --> E["5. Form cause hypotheses"]
    E --> F["6. Verify with suitable data and tests"]
    F --> G{"Enough basis to pick intervention?"}
    G -->|"Not yet"| C
    G -->|"Yes"| H["7. Trial intentional improvement action"]
    H --> I["8. Monitor outcomes, guardrails, and adjust"]
    I --> A
~~~

### 5.1. Step 1: Write a Problem Statement

Should include:

- **Subject/scope:** specific PBI type, service, users, or flow.
- **Timeframe:** Sprint, weeks, release window, or incident time.
- **Impact:** how long delayed, what bug, what data risk?
- **Existing evidence:** workflow logs, system logs, tests, tickets, feedback.
- **Unknowns:** avoid pre-writing the cause before investigating.

Example:

> "Over four weeks, 5 of 12 Done PBIs waited three or more working days for review; two open PBIs exceeded 10 days and sit in the Review column. We want to learn whether review policy, concurrent PR arrivals, or PR quality is driving the delay."

These numbers are **hypothetical examples**, not real platform data.

### 5.2. Step 2: Identify Boundaries and Risks

When investigating duplicate enrollments, know which learners may be affected, which transactions must stay intact, who holds data-access rights, and what fixes could cause further harm. **Never manually delete production records** just because duplicates were spotted.

### 5.3. Step 3: Collect Facts Without Tailoring Them to Fit a Hypothesis

Prefer timestamped logs, test reports, code revisions, PBI state histories, decision docs, and interviews with direct participants. When sources conflict, **record the conflict** rather than picking whichever is convenient.

### 5.4. Step 4: Model the Flow or Mechanism

For delays, map the workflow and time spent in each queue. For data defects, trace the request–service–database path and read/write steps. For blockers, trace the dependency chain and decision authorities.

### 5.5. Steps 5–6: Generate and Test Multiple Hypotheses

Each hypothesis must predict **checkable signs**. For example, "reviewer shortage" predicts wait times spike when authorized reviewers are away or PR arrival surges; "oversized PRs" predicts review time scales with size or churn after accounting for complexity.

### 5.6. Steps 7–8: Trial Improvement and Evaluate

An action becomes an "improvement" only when there is a way to see whether it **reduces the problem without large side effects**. Record success criteria, guardrails, collaborators, and the review point.

## 6. Gathering Evidence: Timelines, Workflows, Logs, and Accounts

Causal analysis is not a contest for the most persuasive story. Evidence must be **traceable and interpreted in context**.

### 6.1. Timeline of a Slow-Review Issue

| Illustrative Time | Observed Event | Needs Further Checking |
|---|---|---|
| Mon 09:00 | PR created, basic self-checks pass | Are description and review prerequisites complete? |
| Mon 10:00 | Pipeline green | Which key contracts did the pipeline check? |
| Tue 16:00 | No review; PR still waiting | Was reviewer notified? Is backup allowed? |
| Wed 14:00 | Primary reviewer handles production incident | Is there a backup reviewer plan? |
| Thu 11:00 | First review arrives; discovers unclear API contract | Could this be clarified earlier in refinement? |
| Fri 15:00 | PR updated and merged | Did post-merge checks pass? |

A timeline separates **waiting time** from **processing time**, pointing to milestones where changes can be trialed. It does not by itself prove "the reviewer lacked responsibility."

### 6.2. Four Complementary Evidence Sources

| Source | Where It Is Strong | Limitations to Know |
|---|---|---|
| **Work management system** | States, assignees, blocked markers | Updates may lag or lack precision |
| **Repository / CI** | Revisions, review timing, builds/tests | Misses full business context |
| **Logs / metrics / traces** | System behavior, errors, latency | May miss events, skew clocks, or lack retention |
| **Interviews / witnesses** | Context, decisions, unlogged work | Memory fades; hindsight bias |

Cross-check sources while respecting privacy and authorized access scopes.

### 6.3. Facts, Inferences, and Unknowns

Recording template:

~~~text
Observation:
  PR-42 waited three working days before first review.
  Primary reviewer handled a production incident for two days.

Hypothesis:
  Lack of a backup review plan extended waiting time.

Additional evidence needed:
  Data on similar PRs when primary reviewer is present vs. absent.
  Review permission policies and support on-call schedule.

Must not conclude prematurely:
  "Primary reviewer manages time poorly."
~~~

**Separating facts from hypotheses is the bedrock of blameless investigation.**

## 7. Analyzing Delays via Workflow Instead of Task Percentages

For a PBI, elapsed time from start to Done typically includes **active work, waiting, rework, and handoffs**.

Example of a PBI with a **9-working-day Cycle Time** under team-agreed boundaries, composed of **non-overlapping** intervals:

| Flow Segment | Duration | Nature |
|---|---|---|
| Initial design and coding | 2 days | Active work |
| Waiting for first review | 4 days | Queue |
| Addressing feedback and integration testing | 2 days | Active work / verification |
| Waiting for environment after config error | 1 day | Blocked |
| **Total** | **9 days** | **2 + 4 + 2 + 1** |

Here, **5/9 days** were spent waiting or blocked. The figure **5/9 ≈ 55.6%** does not prove "55.6% of staff capacity was wasted," because item wait time does not equal human idle time; rather, it prompts the team to ask **whether shrinking the review queue or environment wait would get items Done sooner**.

### 7.1. Drawing a Simple Value Stream Map

~~~mermaid
flowchart LR
    A["Start PBI"] --> B["Development: 2 days"]
    B --> C["Wait review: 4 days"]
    C --> D["Fix & test: 2 days"]
    D --> E["Wait environment: 1 day"]
    E --> F["Done: meets completion standard"]
~~~

This diagram shows **one case**, not every PBI. Inspect multiple comparable items and step variability before deciding improvement priorities.

### 7.2. Distinguishing Queues from Actual Processing

If a PR waits three days for review while actual review takes 30 minutes, reading code 10% faster matters far less than **cutting queued PRs and improving reviewer availability**.

Conversely, if review takes three days because a PR touches thousands of complex lines, the fix is not simply "review earlier"; it may require **smaller slices, clear contracts, and stronger tests**.

### 7.3. Avoiding Double-Counting Time

If an item sits in Review while also tagged Blocked on environment, adding "3 days review + 3 days blocked" **double-counts those three days**. Before calculating:

- Specify primary states, secondary tags, and summation rules.
- State whether calendar or working days are used.
- Only sum non-overlapping intervals if reconciling against total Cycle Time.
- Report blocked time **as a separate analytical dimension**, rather than forcing overlaps into a sum.

## 8. Using WIP, Work Item Age, Cycle Time, and Throughput to Ask Questions

In Kanban, four flow metrics illuminate different aspects of a problem:

| Metric | Definition | Causal Questions It Supports |
|---|---|---|
| **WIP** | Items started but not yet Done at measurement time | Are too many concurrent items inflating queues? |
| **Work Item Age** | Elapsed time since start for unfinished items | Which items are aging and stalled at which stage? |
| **Cycle Time** | Elapsed time from start to Done for finished items | Is completion-time distribution shifting? |
| **Throughput** | Items Done in a time period | How many items is the team actually finishing? |

**Metrics only help when measurement boundaries are consistent.** In Scrum, a PBI is Done only when it meets the Definition of Done. Relabeling "code complete" as Done to raise throughput falsifies data rather than improving anything.

### 8.1. An Illustrative Cycle Time Dataset

Suppose 12 comparable user stories reached Done in a period, with Cycle Time in **working days**, sorted ascending:

~~~text
2, 3, 4, 4, 5, 6, 7, 8, 9, 11, 13, 18
~~~

We get:

- **Sum:** \(2+3+4+4+5+6+7+8+9+11+13+18=90\) item-days.
- **Mean:** \(90/12=7{,}5\) working days/item.
- **Median:** \((6+7)/2=6{,}5\) days.
- **Nearest-rank P85:** Position \(\lceil0{,}85\times12\rceil=11\), corresponding to **13 days**.
- **Nearest-rank P95:** Position \(\lceil0{,}95\times12\rceil=12\), corresponding to **18 days**.

The set has a **long tail**: most items finish under 9 days, yet one took 18 days. Reporting only "7.5-day average" hides long-aging items worth investigating.

This is **a small sample for learning the method**, insufficient to prove a stable distribution or enforce exact P85 thresholds for all future work. Statistical libraries may interpolate percentiles differently; disclose the method when comparing results.

### 8.2. Work Item Age Spots Issues Before Done

Currently 9 items are in WIP. A few examples:

| Open Item | Current Age | Current Step | Review Action |
|---|---:|---|---|
| A — Free-course enrollment | 12 days | Blocked on integration environment | Verify dependency and unblocking options |
| B — Save favorite courses | 10 days | Awaiting review | Check queue, backup reviewer |
| C — Edit difficulty label | 3 days | Testing | Monitor normally in context |
| D — Internal report | 7 days | In development | Clarify scope and dependencies |

**Never infer that age 10 days means "90% done"** against an 11-day reference SLE. Work item age measures elapsed time, not remaining code or individual item delay probability.

### 8.3. Service Level Expectation Is Not Absolute Proof

A team can use historical distribution to state a **Service Level Expectation (SLE)** for comparable items, e.g., "expect roughly 85% of stories to finish within 13 working days of starting." With only 12 observations, treat this level **very cautiously and continue verifying**.

SLE differs from a contractual **SLA** and is not a promise every item finishes in 13 days. Items exceeding the mark need status and risk checks, **not subtracting 13 − Age to estimate remaining time**.

### 8.4. Little's Law Helps Form System Hypotheses

In a sufficiently stable, consistently measured system:

\[
\overline{\text{WIP}}\approx
\overline{\text{Throughput}}\times
\overline{\text{Cycle Time}}
\]

Independent example: average WIP of 8 items and average throughput of 4 items/week relate to an average Cycle Time near **2 weeks** under applicable assumptions. The formula **gives neither P85 nor guaranteed deadlines**. It helps ask whether high WIP and queues are slowing flow.

### 8.5. Which Charts Help Investigate?

- **Aging WIP Chart:** Which items have aged long and at which step?
- **Cycle Time Scatterplot:** Does the long tail cluster around certain item types or periods?
- **Cumulative Flow Diagram:** Which stage's queue is widening?
- **Run Chart over time:** After a policy change, did the trend shift?
- **Blocked Time by cause:** Environment, data, review, access, or external?

Charts are **investigative windows**, never proving causation alone. Verify ticket hygiene, work classification, and actual behaviors.

## 9. The 5 Whys Method: Asking "Why?" While Verifying

**5 Whys** is a technique of asking "Why?" repeatedly to move from symptoms to deeper mechanisms. Five is a **rule of thumb**, not a law; three questions may suffice, or multiple branches may be needed. It works when answers rest on facts, yet causes harm if turned into asking "who messed up?".

### 9.1. Example with PRs Waiting for Review

**Problem:** PRs related to course enrollment regularly wait three to four days for first review.

| Iteration | Hypothesis / Answer to Check | Evidence to Verify |
|---|---|---|
| **Why 1?** | PRs sit in the review queue | PR creation and first-review timestamps |
| **Why 2?** | Reviewer with approval rights cannot keep up | Review permissions, on-call schedule, PR arrival rate |
| **Why 3?** | Many PRs arrive together and only one reviewer covers the module | Daily PR distribution, skill matrix |
| **Why 4?** | Team integrates in batches near Sprint end with no backup reviewer | Merge history, permission policy, handoff practices |
| **Why 5?** | Working agreements lack rules on limiting WIP, splitting PRs, and covering reviewer absence | Working agreement, Retrospectives, actual practices |

These answers are **illustrative hypotheses**, never treated as fact before checking data sources.

### 9.2. Shifting Questions from People to Conditions

**Defensive question:** "Why didn't An review faster?"

**More helpful question:** "Under what conditions do PRs wait on An, and how can we lower that dependency and make changes smaller?"

This does not remove professional accountability; it lets the team see **changeable mechanisms** instead of stopping at a character judgment.

### 9.3. When to Stop a Whys Chain?

Stop or switch methods when:

1. You reach **one or more controllable conditions** backed by evidence.
2. Subsequent answers become **data-free speculation**.
3. The chain reaches overly broad clichés like "humans always err" suggesting no action.
4. Causes branch: multiple failure paths must be inspected concurrently.
5. An external constraint must be routed to those with authority.

### 9.4. Do Not Force Only One Linear Chain

If a duplicate-enrollment bug stems from both **non-atomic transactions** and **uncontrolled retries**, one chain will miss half the problem. Create two hypothesis branches and test each, or use the causal map / fishbone below.

## 10. Fishbone / Ishikawa: Expanding Possible Causal Branches

An **Ishikawa (Fishbone)** diagram helps teams categorize conditions potentially contributing to a problem. It is **a structured brainstorming tool**, not proof of the listed causes.

Example: **"Integration testing consistently arrives late in the Sprint."**

| Branch | Factors to Inspect | Suitable Evidence |
|---|---|---|
| **Process / policy** | Tests only open after "coding done," no WIP limits | Actual workflow, ticket history |
| **Tools / automation** | Pipeline too slow, flaky results, runner shortage | CI logs, queue times, test reports |
| **Environment / data** | Shared test data mutated, environment contention | Data-reset history, environment errors |
| **Design / architecture** | Tightly coupled components, unverified API contracts | Contract tests, module dependencies |
| **Information / requirements** | Unclear acceptance criteria, error scenarios missed | Refinement history, business examples |
| **Skills / collaboration** | Few know how to create test data, lack backup reviewers | Skill matrix, dependency logs |
| **Governance / constraints** | Waiting on access rights or external approvals | Approval lead times, policies |

### 10.1. A Text-Based Fishbone Map

~~~text
                        [Tools / CI]
                  few runners, flaky tests
                               \
   [Process] -------------------\ 
   late tests, high WIP          \
                                  > Integration testing arrives late
   [Data / environment] ---------/
   shared test data             /
                               /
                     [Requirements / collaboration]
                     unclear contracts
~~~

After listing possibilities, the team should **select a few high-impact, testable hypotheses**, rather than creating a list of 30 unresourced improvement items.

### 10.2. Fishbone Is Not a List of Human Faults

Never let a "People" branch contain only "carelessness," "lazy reviews," or "lack of discipline." If skill is involved, look for concrete conditions: **lack of mentoring time, missing system docs, concentrated review rights, or on-call schedules lacking backup**.

## 11. Causal Map: Testing Causal Relationship Hypotheses

A **causal map** displays conditions and hypothesized relationships, especially helpful when multiple factors interact.

~~~mermaid
flowchart LR
    A["Oversized PBIs"] --> C["PRs reach review late"]
    B["No WIP limits"] --> D["Long review queues"]
    C --> D
    E["Concentrated review rights"] --> D
    F["Unstable runners/tests"] --> G["Repeated integration and waiting"]
    D --> H["Cycle Time rises"]
    G --> H
    H --> I["Product feedback arrives late"]
    J["Split PBIs together and assist reviews"] --> C
    J --> D
~~~

Each arrow should be phrased as **a testable hypothesis**:

- If PRs arrive late due to oversized PBIs, data should show larger PBIs take longer from PBI start to PR creation.
- If queues stem from concentrated review rights, wait time should spike when the owner is away or concurrent PRs rise.
- If flaky CI causes repeated integration, non-deterministic failures and rerun/investigation time should appear.

**Correlation does not prove causation.** Large PRs often reflect high complexity, so PR size may simply mirror harder work. Compare similar cases, seek corroborating evidence, or run controlled changes when appropriate.

### 11.1. Distinguishing Triggers from Latent Conditions

If a reviewer takes one sick day and the queue balloons, **taking sick leave is not the problem to "fix."** The systemic condition worth addressing is lacking permission distribution or knowledge sharing when the owner is absent.

### 11.2. Avoid Plausible-Sounding Yet Untestable Stories

"CI is red because of poor team culture" is hard to test and act on. Convert it into concrete hypotheses:

- Are flaky tests rerun without logging fix tickets?
- Is there an agreed recovery process when shared builds go red?
- Is time allocated for fixing the test environment?
- How long does a failing PR sit on CI before being addressed?

## 12. Pareto Helps Pick Where to Investigate, Not Auto-Prove Causes

A **Pareto chart** ranks problem categories by a quantity such as **frequency, blocked hours, or impact**. It helps pick a focus area, provided data classification is consistent.

Suppose **30 impediments** were logged in a month, grouped by nearest cause:

| Impediment Category | Count | Share | Cumulative |
|---|---:|---:|---:|
| Flaky CI tests | 12 | 40.0% | 40.0% |
| Waiting for review | 8 | 26.7% | 66.7% |
| Integration environment unavailable | 6 | 20.0% | 86.7% |
| Unclear requirements / acceptance criteria | 4 | 13.3% | 100.0% |
| **Total** | **30** | **100.0%** | — |

If the goal is **reducing interruption frequency**, inspecting flaky CI and reviews may deserve priority since they represent **20/30 ≈ 66.7%** of sample occurrences.

Yet if **one rare security incident** causes severe damage, it still outranks 12 minor flakes. **Frequency is not severity**.

### 12.1. Count, Hours, and Impact Rank Differently

Example:

- 12 flaky test runs, ~5 minutes each to check.
- 2 missing data permissions, each blocking the whole team for two days.

Ranking by **count** puts flaky tests first. Ranking by **blocked hours** or **risk** makes missing permissions far more urgent. Choose the metric matching **the decision at hand**.

### 12.2. Do Not Treat 80/20 as a Rigid Law

Not all datasets obey "20% of causes drive 80% of issues." Pareto is a way to **spot concentration in data**, proving neither a hard law nor a single root cause.

### 12.3. Watch Recording Bias

If Developers only log CI failures because tooling auto-creates tickets, while slow approvals go unlogged, the Pareto table will **bias toward what is easiest to capture**. Audit data coverage before allocating resources from it.

## 13. Analyzing Recurring Defects Differs from Counting Bugs

A team can log "24 bugs this month" without knowing **which types, how severe, where they could be caught earlier, and why the same kind keeps recurring**.

### 13.1. Separating Caught Defects from Escaped Defects

| Signal Type | Question | Caution Needed |
|---|---|---|
| **Defects caught in testing** | Which checks are catching issues? | Catching more bugs early does not prove lower quality |
| **Post-release defects** | Which bugs hit users undetected earlier? | Weak observability can create artificially low counts |
| **Reopened defects** | Which condition did the previous fix miss? | May be similar symptoms from a different mechanism |
| **Regression** | Did new changes break previously working behavior? | Verify version and baseline behavior |
| **Incident / near miss** | Was harm or potential risk severe? | Low count never eliminates high risk |
| **Flaky test** | Is test evidence reliable? | Rerunning until green can mask real bugs |

Group defects by **behavior and mechanism** rather than merely screen names. For instance, "duplicate enrollment," "overwritten progress," and "API false success" may all involve concurrency or uncertain state without sharing the exact same cause.

### 13.2. Three Questions for Recurring Defects

1. **How was the bug able to be created?** E.g., non-atomic read-then-write logic, incompatible API contracts.
2. **Why wasn't it caught before impact?** E.g., happy-path-only tests, missing concurrency/contract tests, sparse logs.
3. **Why did it recur after an earlier fix?** E.g., patched UI only without enforcing data-layer constraints or adding a regression test.

These three questions typically yield **complementary layers of action**: fixing logic, strengthening test nets, and improving detection/recovery.

### 13.3. XP Discipline Helps Prevent Recurrence

- **TDD / automated testing:** codify reproducible examples and guard critical behavior.
- **Continuous Integration:** integrate small changes to spot conflicts close to creation.
- **Refactoring:** clarify responsibilities and cut duplicate logic where fixing one spot forgets another.
- **Pair programming / review:** share understanding of risks and design.
- **Simple design:** avoid needless complexity that makes bug-fixing error-prone.

No single technique guarantees zero bugs. **Place checks at the boundaries carrying risk**—unit tests do not replace database concurrency testing.

## 14. Recurring Impediments: Look at Dependencies Beyond Developers' Control

Many blockers do not originate in code:

- Waiting for environment access rights.
- Waiting for test-data approval.
- Waiting for a vendor to fix an API.
- Waiting for an authorized person to decide business rules.
- Waiting for a partner team to finish an interface/contract change.
- Waiting for a shared integration environment to recover.

### 14.1. Logging Blockers at an Actionable Level

A record should contain:

| Field | Example |
|---|---|
| Item | STORY-18 — Sync learning progress |
| Blocked since | Tuesday, 09:30 |
| Impediment | No integration test environment on the new database version |
| Impact | Cannot verify concurrent updates |
| Collaborators | Developers, environment maintainer |
| Next action | Prepare mock data and configure environment per procedure |
| Review point | When environment can run tests / next sync |
| Fallback | Local spike reduces uncertainty, without claiming integration passed |

**The collaborator is not necessarily who caused the blocker.** Assigning someone ensures follow-through; never turn task assignment into blame.

### 14.2. Address Both Upstream and Downstream of the Blocker

If many stories wait on data permissions at Sprint end, improvement may lie less in "nagging approvers to go faster" and more in:

- Identifying needed data types early.
- Submitting approval requests sooner with complete details.
- Using synthetic data for experiments not requiring real data.
- Logging wait times and conditions causing rejections.
- Adjusting dependencies or PBI order by risk.

When external constraints are mandatory, **never bypass processes** for speed. Change what lies within team control and escalate risks to the right authority.

## 15. Deep Dive Case: Recurring Duplicate Course Enrollment Bug

### 15.1. Problem Statement

In a hypothetical example, three times in four weeks learners enrolling in a free course ended up with **two active enrollment records** for the same account and course. The team previously updated the UI to disable the button after click, yet the bug returned when a client retried after timeout.

Never jump to "users click too fast." Users may repeat actions, networks may resend, or services may retry. **The system must handle predictable reliability conditions**, not treat normal network behavior as user misbehavior.

### 15.2. Illustrative Event Timeline

| Time | What Happened | Evidence Potentially Needed |
|---|---|---|
| 10:00:00 | Learner submits enrollment for Intro to Java | Traceable Request ID, account, and course safely logged |
| 10:00:01 | Backend checks "no Active enrollment exists" | Relevant logs/tracing, running code revision |
| 10:00:02 | Client times out before receiving response | Client and service error logs |
| 10:00:03 | Client retries enrollment request | Same course/account; was there an idempotency key? |
| 10:00:04 | Two near-concurrent handlers both pass existence check | Reproduction test on target DB |
| 10:00:05 | Two Active records created | Verification data; never alter live records ad hoc |
| 10:05:00 | Learner sees inconsistent state and files support request | Feedback and affected scope |

**A timeline is one scenario to verify**, not a claim every duplicate follows this exact sequence. In distributed systems, clocks and log order can drift; examine correlation IDs and transaction records.

### 15.3. Separating Failure Paths

The team can form hypotheses:

| Hypothesis | Verifiable Sign | Must Not Pre-Conclude |
|---|---|---|
| Non-atomic "check then insert" logic | Two concurrent requests both read absent then both insert | "Must be deliberate developer error" |
| Missing DB constraint | Possible to insert two Active rows for same account–course | "Just slap on a unique index and every business rule is solved" |
| Retries lack idempotency rules | One logical request produces multiple effects when resent | "We must forbid learners from clicking twice" |
| UI reports wrong status on timeout | User cannot tell whether save succeeded | "Fixing UI eliminates data risk" |
| Tests cover happy path only | Test suite omits concurrent writes / timeouts | "High coverage means this bug is impossible" |
| No data-anomaly monitoring | Duplicate rows linger long before detection | "No tickets means no problem" |

Hypotheses are **not mutually exclusive**. The system may need layered controls.

### 15.4. Reproducing Tests Before Fixing

A useful test must reproduce the risky scenario in a suitable environment. Example:

~~~gherkin
Feature: Prevent duplicate active enrollments

  Scenario: Submitting two near-concurrent enrollment requests
    Given a validly logged-in learner
    And the course "Intro to Java" allows free enrollment
    And the learner has no active enrollment
    When two enrollment requests for the same course are sent nearly concurrently
    Then the system does not create two duplicate active enrollments
    And each request receives a response conforming to the agreed contract

  Scenario: Retry when response delivery to client is uncertain
    Given an enrollment request has been processed by the server
    And its response did not reach the client
    When the client resends the same operation under retry policy
    Then the system creates no duplicate enrollment side effect
    And the learner has a reliable way to determine final status

  Scenario: Another account's data is not leaked
    Given account A is logged in
    And an enrollment belongs to account B
    When A tries to view or modify B's enrollment
    Then the system denies access per authorization policy
    And leaks none of B's data
~~~

Gherkin steps only describe desired behavior. Execution requires test harness steps, mock data, environment setup, and near-concurrent request generation. **Two strictly sequential requests may fail to test a race condition.**

### 15.5. Combinable Prevention Measures

1. **Business rules:** agree on what "active enrollment" means and whether re-enrolling after cancellation is valid.
2. **Data consistency:** use appropriate transactions or data-layer constraints to protect invariants; verify on the target DB.
3. **Idempotency / retry:** specify how repeated logical operations behave, distinguishing real retries from new business actions.
4. **API contract:** express enrolled, duplicate, timeout, and error states consistently to clients.
5. **Testing:** add concurrency, integration, and regression tests; do not rely solely on mocked unit tests.
6. **Monitoring:** detect anomalous data and failed-request rates with proper access rights.
7. **Process:** fix bugs at the system boundary, rather than merely disabling a UI button and marking the issue solved.

**Never add unique constraints or delete production rows** before understanding historical data, live transactions, cancel/re-enroll rules, and migration/recovery plans. Coordinate with data authorities.

### 15.6. When Is an Action Considered Effective?

"PR merged" is not enough. Evidence needed:

- Concurrency and retry tests matching earlier hypotheses **no longer reproduce the fault** in a representative environment.
- Other valid flows still work and meet **Definition of Done**.
- Any migration or data cleanup followed authorization and passed verification.
- Post-rollout monitoring records zero recurring duplicates from that mechanism over an adequate window.
- Ongoing monitoring stays active because **zero bugs over a few days does not prove zero risk**.

## 16. Separating Containment, Corrective, Preventive, and Detection Improvements

In quality investigations, distinct action types are often lumped under "fixed."

| Action Type | Purpose | Duplicate Enrollment Example |
|---|---|---|
| **Containment / mitigation** | Protect users and halt active harm | Temporarily throttle/guard faulty path per authority; assist affected users |
| **Corrective action** | Fix the mechanism creating bad behavior | Add transactional consistency and proper Active-rule checks |
| **Preventive action** | Lower likelihood of recreating bug class | Concurrent CI tests, review checklist for sensitive writes |
| **Detection / recovery improvement** | Cut defect lifetime and impact if it occurs | Anomaly alerts, request tracing, and recovery runbooks |

No single "root action" fits every incident. A data-authorization bug often needs multiple independent defense layers.

### 16.1. Weak vs. Stronger Actions

**Weak:** "Remind everyone to be more careful when touching enrollment."

**Stronger:** "Add an integration test reproducing two concurrent requests, assert DB uniqueness invariants, and require that check in CI before integrating enrollment changes."

**Still insufficient alone:** tests can miss unforeseen conditions; inspect transaction design, observability, data permissions, and operational policy too.

### 16.2. Turning a Build Green Does Not Equal Fixing the Cause

If CI goes red due to a flaky test, rerunning until green shows the next run passed, yet **never fixes why the test is unstable**. Investigate shared data, timing dependencies, run order, environments, or race conditions.

Conversely, hastily "quarantining" failing tests can hide real risks. If a test must be quarantined per policy to unblock integration, **record the missing verification, assignee, and restoration criteria**, and never declare DoD met while mandatory checks remain skipped.

## 17. Choosing Verifiable Improvement Measures

A solid improvement action specifies:

- **Clear problem:** where is the undesired behavior recurring?
- **Hypothesized mechanism:** why is the action likely to help?
- **Small, safe scope:** can it be trialed before wide rollout?
- **Success evidence:** which metric or observation should change?
- **Guardrails:** which quality, safety, or outcome must not worsen?
- **Collaborators:** who has skills and proper authority?
- **Review point:** when to decide whether to keep, adjust, or drop the trial?

### 17.1. An Action Prioritization Matrix

| Intervention | Problem Targeted | Expected Impact | Cost / Risks to Watch |
|---|---|---|---|
| Cap WIP in development | Growing review queue | Fewer concurrent PRs, steadier completion | Needs pull policy and team cooperation |
| Train backup reviewers with guidance | Single-person dependency | Shorter waits during disruptions | Requires training, proper review permissions |
| Split smaller PRs | Hard reviews, late integration | Faster feedback | Must keep meaningful slices and tests |
| Stabilize CI test data | Flakiness, reruns, waits | More reliable test results | Needs fixture/environment changes |
| Add API contract tests | Semantic mismatches at UI–backend join | Earlier mismatch detection | Does not replace all end-to-end tests |
| Enforce enrollment constraint at DB | Duplicate Active rows | Protects critical invariant | Needs verified migration and rollback plan |

When risk involves **data loss or unauthorized access**, severity may demand immediate action even if the fix is costly. Never prioritize solely by "easiest to implement."

### 17.2. Do Not Pick Too Many Actions at Once

A Retrospective yielding 18 action items is rarely better than **one change with active owners and measured impact**. Simultaneous changes also make it hard to tell what made the difference.

When mandatory risks require multiple controls at once, execute them fully; still distinguish **mandatory safeguards** from **process improvement experiments** for clear evaluation.

## 18. PDSA / PDCA: From Cause Hypothesis to Evidence-Backed Improvement

**Plan–Do–Study–Act (PDSA)** or its close cousin **Plan–Do–Check–Act (PDCA)** is a useful improvement learning cycle, not a mandatory Scrum ritual.

~~~mermaid
flowchart LR
    A["Plan: problem, hypothesis, metrics, guardrails"] --> B["Do: trial bounded change"]
    B --> C["Study: compare data, context, side effects"]
    C --> D{"Are results useful enough?"}
    D -->|"Yes"| E["Act: keep/share, then monitor"]
    D -->|"Not yet"| F["Act: revise hypothesis or trial"]
    E --> A
    F --> A
~~~

### 18.1. Plan — Planning Verification

**Problem:** review becomes a large queue, delaying user-story completion.

**Hypothesis:** if the team caps development WIP and prioritizes reviewing items near Done, review wait time and Cycle Time will drop without increasing escaped defects.

**Experiment:** for two Sprints, trial the policy:

1. Do not pull another PBI if an older item needs review help and the team has capacity to assist.
2. Split changes into small PRs with clear purpose, behavior examples, and tests.
3. Have a backup reviewer when the primary is handling an incident.
4. Log review timestamps, WIP, and blockers using identical before/after definitions.

**Primary metrics:** Cycle Time distribution and review waiting time for comparable PBIs.

**Guardrails:** post-release defects, superficial reviews, DoD, overload, and operational duties must not degrade.

### 18.2. Do — Testing Within a Clear Scope

The team applies the policy to a stream of comparable PBIs, ensuring everyone understands state logging. If an urgent incident hits mid-trial, record the event rather than massaging data to "look as expected."

### 18.3. Study — Reading Results and Limitations

Suppose pre-trial data had the 12 Cycle Times from Section 8:

~~~text
Before:
2, 3, 4, 4, 5, 6, 7, 8, 9, 11, 13, 18
~~~

Post-trial there are 12 other PBIs, assuming identical workflow definitions and similar work types:

~~~text
After:
2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 9, 12
~~~

| Measure | Before | After | Observed Change |
|---|---:|---:|---|
| PBIs Done | 12 | 12 | Unchanged in sample |
| Total item-days | 90 | 66 | Down 24 item-days |
| Mean Cycle Time | 7.5 days | 5.5 days | Down 2 days |
| Median Cycle Time | 6.5 days | 5 days | Down 1.5 days |
| Nearest-rank P85 | 13 days | 9 days | Down 4 days |
| Nearest-rank P95 | 18 days | 12 days | Down 6 days |

**Verifying post-trial calculations:**

\[
2+3+3+4+4+5+5+6+6+7+9+12=66
\]

\[
\text{Post mean}=\frac{66}{12}=5{,}5
\quad;\quad
\text{Post median}=\frac{5+5}{2}=5
\]

Post-trial nearest-rank P85 sits at position \(\lceil0{,}85\times12\rceil=11\), value **9**. P95 sits at position 12, value **12**.

**These are illustrative figures, not live deployment results.** Even though numbers improved, they do not prove the WIP/review policy **caused** the drop: the two periods may differ in PBI difficulty, staffing, operational incidents, or splitting. A sample of 12 is also small for inferring stable future percentiles.

### 18.4. Watch Work Item Age to Catch Hard Work

Using only Done items' Cycle Time can **hide PBIs stuck open for ages**. Post-trial, check whether a 20-day item is still sitting in Review; if so, stats on finished items paint an incomplete picture.

### 18.5. Guardrails Decide Whether to Keep

If Cycle Time drops while post-release data incidents rise, the team **cannot declare a holistic improvement**. Inspect how reviews, testing, and workload shifted.

If quality checks continue passing and fewer items stall across multiple periods, the team has stronger grounds to keep the policy.

### 18.6. Act — Conditional Standardization or Hypothesis Revision

Good results can lead to adding the review working agreement to shared practice, with a follow-up check in a few Sprints. Unfavorable results may point to **test data and runners** as the real bottleneck rather than reviews—pivot the improvement direction accordingly.

**PDSA is a learning loop, not a stamp certifying success.**

## 19. Using Time-Series Data Without Over-Interpreting

Teams often compare one "before" week against one "after" week and claim definite impact. In workflows, natural variation can be large.

### 19.1. Run Charts and Change

A **run chart** plots a metric over time under consistent measurement. Example hypothetical weekly median review wait times:

~~~text
Week:                  1    2    3    4   |  5    6    7    8
Review wait (days):   2.5  3.0  2.0  3.5 | 1.8  1.5  1.2  1.4
                                           ^ new policy trial
~~~

The series suggests a shift after Week 4, though other causes may explain it: fewer incidents, reviewer changes, smaller PBIs. Examine context and gather more periods.

If using a **control chart**, understand how control limits and data properties are established; never draw an arbitrary threshold and call it statistical proof.

### 19.2. What Makes Two Periods Incomparable?

- Before had large PBIs; after split them tiny.
- Before had urgent bugs and migrations; after was mostly copy tweaks.
- Before defined Done at integration testing; after defined it at merge.
- Before measured calendar days; after measured working days.
- Before lacked reviewers; after another team helped.
- Before counted Blocked items in WIP; after moved them to an "On Hold" column outside measurement scope.

Periods need not be identical, yet **changes must be disclosed** before drawing inferences.

### 19.3. What Constitutes Stronger Evidence?

Depending on the issue, evidence strengthens through:

1. **Plausible mechanism and direct verification**, e.g., DB constraints preventing duplicate Active rows.
2. **Multiple observations over time**, not just one week.
3. Consistent item types, metric definitions, and stable data.
4. Quality guardrails remaining intact.
5. Independent checks or properly designed controlled trials when causal certainty is needed.
6. Accounting for outliers and remaining causes.

Not every process improvement allows randomized A/B testing; **acknowledging inference limits** is part of scientific thinking, not an excuse to abandon improvement.

## 20. After an Incident: Blameless Postmortems and Fair Accountability

A **blameless postmortem** seeks to understand the system and the conditions shaping participants' decisions in real context, rather than hunting for someone to scold. Blamelessness helps people share facts early and completely.

### 20.1. Questions Fostering a Learning Environment

- When the incident unfolded, **what information did responders see**?
- Under what conditions and guidance did their decision make sense at the time?
- What alerts existed? Which alerts were missing or noisy?
- Which assumptions went unverified?
- What allowed the discrepancy to persist unnoticed?
- If another qualified person faced the exact same conditions, could the error still happen?
- What practical, sustainable preventive or detection measures exist?

### 20.2. Blameless Does Not Mean Zero Accountability

**Blameless** never means ignoring deliberate harm, gross negligence, or concealing information. Those cases belong in appropriate governance/HR procedures, separate from systemic learning.

For ordinary professional errors, the goal is **improving working conditions, tools, and policies** to cut recurrence likelihood, rather than stopping at "that person must focus harder."

### 20.3. Protecting Sensitive Information

Postmortems can reference request IDs, accounts, data faults, or configs. Apply appropriate access scopes, scrub unnecessary personal identifiers, and keep secrets, passwords, and user data out of broad reports.

### 20.4. Do Not Turn Postmortems into Endless Task Lists

A postmortem may identify many contributing factors, yet should select **a prioritized set of actions with owners, review dates, and verification methods**. Track actions until evidence arrives—do not close them simply because a ticket was created.

## 21. Scrum: Using Retrospectives to Improve Without Waiting Until Sprint End to React

**Sprint Retrospective** is the Scrum event for planning ways to increase quality and effectiveness. The Scrum Team inspects how the Sprint went regarding individuals, interactions, processes, tools, and Definition of Done. Misleading assumptions are identified and traced; the team discusses the most helpful changes to improve effectiveness.

### 21.1. An Improvement Rhythm Fitting Scrum

| Timing | Useful Action | Misconception to Avoid |
|---|---|---|
| **Sprint Planning** | Check integration risks, capacity, and how to meet DoD | Do not estimate coding alone and push testing to the end |
| **During Sprint** | Fix red builds, unblock items, adapt Sprint Backlog | Never wait for Retrospective while users are harmed |
| **Daily Scrum** | Developers inspect Sprint Goal progress and coordinate actions | Do not turn into a status report for management |
| **Sprint Review** | Inspect Increment and stakeholder feedback; adapt Product Backlog | Never present PBIs missing DoD as an Increment |
| **Sprint Retrospective** | Analyze recurring conditions and pick high-impact improvements | Do not stop after writing "collaborate better" |

Scrum **does not mandate 5 Whys, fishbones, a specific postmortem template, or a fixed action-item count**. The Scrum Team picks techniques fitting inspection and adaptation.

### 21.2. Accountabilities to Keep Clear

- **Developers:** build Increments meeting DoD, proactively adapt plans, and address technical impediments within reach.
- **Product Owner:** maximize value and effectively manage the Product Backlog; collaborate on product impact and prioritize needed improvements.
- **Scrum Master:** help the Scrum Team apply Scrum, raise effectiveness, and facilitate impediment removal—not act as "the person hunting down who broke things."
- **Scrum Team:** jointly inspect ways of working and choose improvements to lift quality and effectiveness.
- **Authorized stakeholders:** participate when actions touch legal, data rights, contracts, security, or operational authority.

### 21.3. How Do Technical Improvements Enter the Backlog?

Instead of "refactor because code is ugly," describe:

> "Whenever the enrollment API contract changes, the team spends days re-verifying the UI because contract tests are missing. We want to add contract checks at the UI–API boundary to catch mismatches in CI pre-merge; we will track integration bugs escaping to staging and review wait times."

The Product Owner needs to understand **the impact on value delivery and risk** to order appropriately. Developers retain accountability for technical execution choices.

### 21.4. Sprint Goal and DoD Still Matter During Improvement

Improvement is no license to abandon the Sprint Goal or lower DoD. Mid-Sprint, quality must not drop. When investigation shows scope must change, Developers collaborate with the Product Owner. If a PBI misses DoD, it **does not become a Done Increment** just because it is "almost fixed."

## 22. Kanban: Improving Flow with Clear Policies and Age/WIP Data

Kanban helps teams see **where work sits, how long it waits, and why it is blocked**. It supports workflow causal analysis even when teams practice Scrum or XP.

### 22.1. Visualizing Workflow

An illustrative workflow:

~~~text
Ready -> Development -> Code Review -> Integration Test -> Done
             |                |                |
          WIP limit       WIP limit        WIP limit

Blocked is an explicit policy state/tag when an item
cannot proceed; the item still counts toward WIP if started.
~~~

**Teams are not required to use these exact columns.** Pick steps that have real policies and inspectable queues.

### 22.2. Policy for Aging Items

Teams can agree:

- When an item nears or exceeds the reference **SLE**, inspect its age, current step, and reason.
- Prioritize unblocking and swarming to finish rather than pulling new items.
- Identify who can help with review, testing, data, or decisions.
- Communicate risks to stakeholders rather than promising an item will be Done tomorrow.
- Log causes and lessons if the issue recurs.

**SLE is not a promise every item finishes before the mark.** It is a forecasting/risk-observing tool based on a defined expectation.

### 22.3. A WIP-Reduction Experiment

Suppose Review persistently holds 5–6 waiting items. The team can trial a policy **capping Review at 2 items** matching service capacity, while prioritizing finishing started work before pulling more.

Notes:

1. WIP limits only work when everyone **honors the real policy** rather than moving tags to dodge numbers.
2. If the bottleneck is the **integration environment**, capping Review WIP alone may have little effect.
3. Backup reviewers need codebase understanding and appropriate rights.
4. Measure over time alongside quality guardrails; never declare victory after one day.

### 22.4. Why Flow Metrics Are Not Individual KPIs

Long Cycle Time can come from requirement churn, unready environments, data approvals, or review queues—factors outside one Developer's control. Use data to **tune system-level flow**, never to rank individuals.

## 23. XP: Using Engineering Practices to Remove Conditions Behind Recurring Bugs

**Extreme Programming** helps especially when causes relate to **code quality, testing, integration, and changeability**.

| XP Practice | Problems It Often Addresses | Evidence to Monitor |
|---|---|---|
| **Test-Driven Development** | Business rules not expressed as verifiable examples | Tests reflecting requirements and regression rates |
| **Continuous Integration** | Late merges, broken contracts, long-red shared builds | CI feedback time, mainline health, integration bugs |
| **Refactoring** | Duplicate logic and tight coupling causing fix-one-break-another | Blast radius, test coverage, reviewability |
| **Pair programming** | Single-person knowledge silos, hidden assumptions | Shared understanding, reduced debugging time |
| **Small releases** | Late user feedback | Slices meeting DoD, usage outcomes, and bugs |
| **Simple design** | Overcomplicated structures making pivots costly | Change lead time, unnecessary dependencies |

### 23.1. Testing Is Not Just for a "Green Light"

A duplicate-enrollment bug cannot be fully prevented by unit tests checking single requests. Protect **risk boundaries**:

- Concurrency tests at DB or service level.
- Contract tests between API and client when states change.
- Account authorization tests.
- Retry/timeout tests.
- Migration tests on representative data.

Not every PBI must run every test type. **Select checks by risk and applicable quality standards.**

### 23.2. Refactoring to Make Recurrence Harder

If enrollment rules live separately across UI, API A, API B, and a batch job in four forms, fixing one leaves bugs in the others. Test-backed refactoring clarifies business boundaries and removes duplicated logic.

**Refactoring** means improving structure without intentionally altering defined behavior. Changing the rule for "re-enrolling after cancellation" is also a **behavior change** needing separate acceptance criteria.

### 23.3. A Red Mainline Is a Signal to Act Early

When post-merge builds fail, teams should investigate, prioritize fixing or reverting per policy, and restore shared health before pushing unrelated changes. **Never fix charts by deleting hard tests or weakening DoD.**

## 24. Lean and A3: Problem Solving to Optimize the Whole Value Stream

Lean encourages learning, cutting waits, avoiding rework, and continuous improvement. **A3 problem-solving** organizes problem info on one concise page/presentation, not as a mandatory template.

### 24.1. Condensed A3 for Long Review Delays

| A3 Element | Illustrative Content |
|---|---|
| **Context** | Learning platform needs to ship enrollment improvements in short Sprints |
| **Problem** | Many PBIs wait three to four days for review before integration |
| **Current conditions** | PRs bunch at Sprint end; authorized reviewers are distracted |
| **Goal** | Reduce review wait time without increasing bugs or lowering DoD |
| **Cause analysis** | 5 Whys, timeline, WIP, and review-wait distribution; policy hypothesis |
| **Countermeasures** | Limit WIP, smaller PRs, backup reviewers |
| **Follow-up** | Age, cycle time, throughput, post-release bugs, review states |
| **Learning** | Keep, adjust, or drop countermeasures based on data and feedback |

### 24.2. Avoiding Local Optimization

Cutting review time by **skipping reviews** may look great on metrics while production bugs climb. Likewise, a "high-output" Developer opening many PBIs inflates WIP without getting Increments Done sooner.

Lean targets **whole-value-stream outcomes**, not individual stage speed.

### 24.3. Continuous Improvement Differs from One-Off Reorgs

A team need not wait for an organization-wide reorg to improve. Start with an evidence-backed problem, a small trial, a review point, and adapt. Still, when causes sit in permission policies or cross-team dependencies, **small improvements must partner with decision authorities**, rather than merely telling Developers to "be autonomous."

## 25. Facilitating an Effective Cause-Analysis Session

A short Retrospective or workshop can follow a **suggested 50-minute** structure. This is not a Scrum-mandated duration; adjust for risk, attendees, and evidence volume.

| Segment | Illustrative Duration | Purpose |
|---|---:|---|
| Open and remind of blameless goal | 5 min | Align on learning to improve |
| Review problem, impact, and data | 10 min | Share understanding of what happened |
| Build timeline and hypotheses | 10 min | Separate observations from guesses |
| 5 Whys / fishbone / causal map | 10 min | Identify testable conditions |
| Pick small action and guardrails | 10 min | Reach practical decisions |
| Assign follower and review point | 5 min | Keep action items from being forgotten |

### 25.1. Who Should Attend?

People holding needed perspectives on the issue: Developers, testers, operations, Product Owner, domain experts, data stewards, or external partners when relevant. Do not pack the room just for "management representation"; too many authority figures can inhibit open reporting.

### 25.2. What Should the Facilitator Do?

- Ask attendees to state **events and evidence** before interpreting.
- Ensure multiple perspectives are heard, including those directly handling incidents.
- Reframe "who messed up?" into "what conditions created risk?".
- Pause speculation when data is missing and log a verification task.
- Avoid forcing fake consensus when competing hypotheses exist.
- Select few high-impact actions with clear followers.
- Escalate issues beyond team reach to the proper authority.

### 25.3. Deep Discussions Do Not Need to Wait for Formal Meetings

If the build is red or users hit data corruption, coordinate immediately by priority. Retrospectives anchor periodic learning, yet are **not the sole gate to improvement**.

## 26. Common Mistakes in Investigation and Improvement

**1. Stopping at "person X made a mistake."** Ignores system conditions and discourages reporting bugs.

**2. Assuming every incident has one single root cause.** Systems often involve multiple contributing conditions and defense gaps.

**3. Running 5 Whys without data.** Five speculative answers do not equal truth.

**4. Asking "why?" until the answer is "lack of ownership."** Shift toward verifiable mechanisms and actionable conditions.

**5. Fishbone lists dozens of ideas and calls all of them causes.** They are hypotheses until backed by evidence.

**6. Treating Pareto charts as causal proof.** Category frequency only reflects what was logged most often.

**7. Prioritizing high-frequency minor issues over rare severe risks.** Impact and safety constraints matter deeply.

**8. Double-counting overlapping blocked time inside Cycle Time.** Define measurement boundaries.

**9. Looking only at Done items' Cycle Time.** Work Item Age exposes stalled items still in WIP.

**10. Treating Work Item Age near SLE as percent complete.** Age never measures remaining work.

**11. Using Little's Law to promise a specific item's Done date.** Average relationships yield neither exact deadlines nor percentiles.

**12. Comparing before/after when Done definitions changed.** Results are no longer directly comparable.

**13. Watching only averages and ignoring the long tail.** A few very slow items may hold critical lessons.

**14. Rerunning CI until green and calling flaky tests solved.** Signal reliability remains damaged.

**15. Patching UI against double-clicks without protecting DB invariants.** Bugs return via retries or other clients.

**16. Adding unit tests while skipping integration tests at failure boundaries.** Tests must mirror actual mechanisms.

**17. Finding bad data and deleting production rows ad hoc.** Understand data semantics, authority, and recovery first.

**18. Weakening DoD to boost Done counts.** That alters reporting, not quality.

**19. Creating too many Retrospective action items.** Lacks capacity to follow through and learn effectively.

**20. Closing an action item upon ticket creation or PR merge.** Verify whether the underlying problem actually decreased.

**21. Picking an intervention without guardrails.** Cycle Time can drop by skipping tests while defects climb.

**22. Treating a small sample as causal proof.** Watch variance, work-type mix, and context.

**23. Waiting for Sprint Retrospective to handle active harmful bugs.** Respond and protect users immediately.

**24. Using defect charts to rank Developers.** Metrics get gamed and transparency suffers.

**25. Confusing mandatory approvals with "bureaucracy to skip."** Legal/security gates need proper authority; streamline preparation and coordination instead.

**26. Optimizing only visible steps without checking end-to-end flow.** Faster reviews won't speed Increments if test environments remain jammed.

**27. Failing to record assumptions and decisions.** Next Sprint repeats the same debates and trials.

**28. Treating one bug-free week as zero risk.** Consider test coverage, observation window, and detection capability.

**29. Claiming Scrum mandates 5 Whys, Pareto, or a specific dashboard.** Scrum prescribes none of those; use what fits the purpose.

**30. Equating individual busyness with effective improvement.** Starting too much raises WIP and queues; judge by Done value and outcomes.

## 27. Case Exercise A: Analyzing Review and Testing Queues

A Scrum Team developing an online learning platform records:

- Pre-improvement Cycle Times for 12 comparable user stories:

~~~text
2, 3, 4, 4, 5, 6, 7, 8, 9, 11, 13, 18 (working days)
~~~

- Current WIP is **9 items**, including two items in Review aged **10 days** and **12 days**.
- One PBI took 9 days: **2 days coding + 4 days waiting review + 2 days fixing/testing + 1 day waiting environment**, non-overlapping.
- Last month had 30 impediments: **12 flaky CI, 8 review wait, 6 environment, 4 unclear requirements**.
- Someone proposes "requiring all Developers to work extra hours" to clear delays.

### Questions

1. Write a **blameless** problem statement with scope and evidence.
2. What **symptoms**, **contributing conditions**, and **cause hypotheses** should be distinguished?
3. Compute **mean, median, nearest-rank P85, and nearest-rank P95** Cycle Time for the 12 items.
4. For the 9-day item, what share is **waiting or blocked time**? Why can't this directly be called "% wasted staff capacity"?
5. Which cases become invisible if you measure only Done items' Cycle Time?
6. From the Pareto counts, what percentage do flaky CI and review wait represent? Can you conclude these two have the largest overall impact?
7. Write at least **three 5 Whys questions** and one way to verify each.
8. Propose **a two-Sprint experiment** with primary metric, guardrails, and review point.
9. Why does "working longer hours" fail to solve the issue adequately?
10. If post-improvement metrics improve yet PBI types shifted, how should the team state its conclusion?

### Suggested Solutions

**Q1:**

> "During the observation window, several enrollment PBIs experienced long Cycle Times, including review and environment wait intervals. Currently two open items sit 10–12 days in Review, while CI and review impediments are logged repeatedly. The team needs to verify how WIP, review, test-data, and dependency policies are slowing progress toward DoD."

**Q2:** Symptoms: late Done items, high Age, flaky tests. Possible contributing conditions: WIP 9, concentrated review rights, unstable environment. Hypotheses: high-pull policies and lack of backup reviewers expand queues. Conditions must be **verified**, not concluded solely from description.

**Q3:** Sum 90 item-days; mean **7.5 days**, median **6.5 days**, nearest-rank P85 at position 11 is **13 days**, P95 at position 12 is **18 days**. Results rest on a small sample and the stated percentile method.

**Q4:** 4 days review wait + 1 day environment wait = **5/9 ≈ 55.6%** of that item's Cycle Time. Item wait time **differs** from human idle time; Developers may be working on other tasks while inflating WIP. Never convert it directly into staffing waste cost.

**Q5:** Items still in WIP—possibly aging or Blocked—never appear in Done Cycle Time samples. Check Work Item Age and real statuses.

**Q6:** \(12+8=20\) out of 30, or **66.7% of occurrences**. You cannot conclude largest impact without knowing blocked hours, severity, user impact, or logging bias.

**Q7:** Example:

- Why do PRs wait? → Check creation and review timestamps.
- Why don't reviews start earlier? → Inspect PR volume, reviewer permissions, interruption logs.
- Why do many PRs arrive together? → Inspect WIP, PBI slicing, and PR push timing.
- Why does CI require reruns? → Inspect test data, timing, run order, and environment logs.

Do not stop at "Developers aren't trying hard enough."

**Q8:** Trial WIP limits, smaller PRs, and backup reviewers as needed. Measure review wait time, Cycle Time, and Age; watch **regressions/DoD** as guardrails; review after two Sprints using consistent measurement definitions.

**Q9:** If most delay sits in queues, longer hours may generate even more code awaiting checks without expanding review/test capacity. Sustained overload also raises errors and hurts sustainability.

**Q10:** Present before/after numbers as **limited observations**, noting shifted PBI types make causal attribution difficult. Stratify comparable items, watch open WIP and quality, and keep monitoring or trial within clearer scope.

## 28. Case Exercise B: Duplicate Enrollment "Fixed" Three Times

A team logs three occurrences of the same account and course having two Active enrollments. First they disabled the UI button, second they added an existence check before insert, and third the bug returned when a client retried after timeout.

### Questions

1. Why was fixing the UI insufficient to prove the cause was eliminated?
2. What risk does check-then-insert carry under two concurrent requests?
3. Name three types of evidence needed to verify race conditions and retries.
4. Write a behavior test scenario reproducing the bug.
5. Choose at least one safeguard each at the **data**, **API/contract**, and **testing/CI** layers.
6. If historical data already has duplicates, what risk comes from adding a unique constraint immediately?
7. Distinguish containment, corrective, and preventive actions for this case.
8. If new tests pass and zero bugs appear for one week, can you claim the bug can never recur?
9. How do you run a blameless postmortem while keeping clear accountability?
10. Which metrics/guardrails help monitor risk after the fix?

### Suggested Solutions

**Q1:** Other clients, retries, or network faults can still resend requests. UI is a UX layer and cannot fully protect data consistency.

**Q2:** Two requests can both read "not found" and both insert rows. Without atomic/constraint mechanisms, plain checks fail against race conditions.

**Q3:** Code revisions and DB configs, safe timeline/request IDs, write-operation logs, concurrent tests with mock data, client retry/timeout traces, and post-transaction DB state.

**Q4:** Use the Gherkin scenario from Section 15: two near-concurrent requests for the same course end without duplicate Active rows, returning contract-compliant responses.

**Q5:** Data layer: invariant-enforcing constraints/transactions. API: idempotency/retry rules and uncertain-outcome states. CI: representative integration/concurrency tests on the write path.

**Q6:** Migration may fail or break valid historical records; requires business verification, controlled cleanup, backups/recovery per policy and data authority.

**Q7:** Containment cuts immediate harm; corrective fixes the duplicate-creation path; preventive adds regression tests, reviews, and monitoring to prevent or catch similar bugs early.

**Q8:** No. Passing tests prove covered conditions pass; one quiet week also depends on traffic and observability. Monitor longer per risk.

**Q9:** Focus on timeline and technical/organizational conditions, ask what responders saw when deciding, assign action followers and verification points; handle intentional/severe violations via separate appropriate processes.

**Q10:** Verified duplicate-data rate/frequency, enrollment errors, retry/timeout failures, concurrency test results, incident count, and detection/recovery times. Never rely solely on "fewer reported bugs."

## 29. One-Page Root-Cause Analysis Report Template

This template works for Retrospectives or postmortems. **It is not a mandatory Scrum artifact.**

~~~text
Issue name:
  ...

Scope and timeframe:
  ...

Impact on users, quality, Sprint Goal, or workflow:
  ...

What happened (timeline + evidence sources):
  ...

Observed facts:
  ...

Cause hypotheses and contributing conditions:
  - H1: ...
    Supporting evidence: ...
    Counter-evidence / gaps: ...
  - H2: ...
    Supporting evidence: ...
    Counter-evidence / gaps: ...

Verified causes/mechanisms and conclusion limits:
  ...

Containment/mitigation taken:
  ...

Corrective or preventive actions:
  - Action: ...
  - Collaborators / decision authority: ...
  - Review point: ...
  - Success evidence: ...
  - Quality/safety guardrails: ...

Unresolved items:
  ...

Impact on Product Backlog / Sprint Backlog / DoD:
  ...

Next decision and review conditions:
  ...
~~~

### 29.1. Short Filled Example

> **Problem:** Enrollment PRs often wait three days for review.  
> **Evidence:** PR timestamps across three Sprints; Review queue grows during incidents.  
> **Hypothesis:** PRs arrive bunched at Sprint end and only one reviewer holds module approval rights.  
> **Uncertain:** PR size and acceptance-criteria quality may also play a role.  
> **Trial:** Over two Sprints, cap WIP and use a guided backup reviewer.  
> **Evidence to watch:** Review wait distribution, Cycle Time, Work Item Age, missed review defects.  
> **Decision:** Keep or adjust policy based on outcomes and guardrails.

### 29.2. Good Reports Distinguish "Done" from "Effective"

Two distinct fields matter:

- **Action taken:** "Added contract tests to the pipeline."
- **Observed effectiveness:** "Across comparable runs, tests caught contract mismatches pre-merge; investigation time dropped per data without hurting quality."

Without post-change data, report **"deployed, monitoring"** rather than claiming the problem is permanently gone.

## 30. Root-Cause Analysis and Continuous Improvement Checklist

### Before Investigating

1. **Problem:** described observations and impact without jumping to causes?
2. **Severity:** any user/data danger requiring immediate response?
3. **Scope:** flow, PBI type, service, and timeframe clear?
4. **Evidence:** logs, timeline, tests, workflow data, and context holders available?
5. **Data rights:** collection/analysis within authorized scope?
6. **Recurrence:** evidence of recurring issue or severe near miss?

### During Analysis

7. **Classification:** symptoms, impacts, contributing conditions, and hypotheses separated?
8. **Systems thinking:** policies, data, tools, architecture, and dependencies examined?
9. **Blameless:** questions target conditions and mechanisms rather than character?
10. **Timeline:** event order and conflicting data sources checked?
11. **Flow boundary:** Start, Done, working/calendar days, and blocked time consistent?
12. **WIP:** in-progress items inspected, not just Done stats?
13. **Metrics:** SLE, Cycle Time, Throughput interpreted accurately?
14. **Multiple hypotheses:** avoided forcing one single causal chain?
15. **Verification:** each key hypothesis has confirming or refuting signs?
16. **Impact:** considered severity and blocked duration, not just counts?
17. **Causal limits:** distinguished correlation, interpretation, and verified conclusions?

### When Choosing Actions

18. **Actionable causes:** interventions target real mechanisms rather than saying "be careful"?
19. **Response vs. prevention:** separated immediate mitigation from fixing recurring conditions?
20. **Priority:** weighed safety risk, user value, and opportunity cost?
21. **Small trial:** has scope, timeframe, and stop criteria?
22. **Guardrails:** protects DoD, quality, data rights, and sustainable pace?
23. **Decision rights:** collaborators and authorities clear?
24. **Product Backlog:** improvement work framed by impact and prioritized properly?

### When Evaluating Results

25. **Follow-up:** someone actively inspects post-change data?
26. **Comparability:** work types and measurement rules match before/after?
27. **Sample and variance:** avoided big claims from a few items or one week?
28. **Open work:** Work Item Age and Blocked Time checked alongside Cycle Time?
29. **Quality:** speed improved without creating worse bugs?
30. **Learning:** recorded conditions for keeping, adjusting, or dropping?
31. **Sharing:** needed lessons reached participants or dependent teams?
32. **Continuity:** scheduled reviews so issues do not quietly return?

## 31. Summary: Analyzing Causes to Change the System, Not Just Patch Symptoms

Delays, defects, and recurring impediments are **signals to learn about the working system**. An Agile team does not need a long report for every hiccup, yet must be able to turn key issues into **evidence, hypotheses, interventions, and fresh feedback**.

| Symptom-Based Reaction | Evidence-Based Causal Improvement |
|---|---|
| "Everyone must work faster." | Inspect queues, WIP, dependencies, review rights, and flow to Done |
| "QA needs to test harder." | Inspect requirement clarity, test data, CI, integration, and DoD |
| "Bug happened because users clicked repeatedly." | Inspect retries, idempotency, transactions, and data constraints |
| "Fixed the UI, so it's done." | Verify failure mechanism at API/DB and add recurrence tests |
| "Rerun tests until green." | Investigate flaky tests, environments, and feedback reliability |
| "Done P85 dropped, so we're good." | Inspect Work Item Age of open items and quality guardrails too |
| "Retro wrote many actions, so it worked." | Pick interventions with owners, metrics, and review points |
| "No new incidents means zero risk." | Monitor verification coverage, real load, and operational signals |
| "There is only one root cause." | Consider multiple contributing conditions and defense layers |
| "Measure to rank individuals." | Measure to improve value flow and system-level decisions |

**Remember:** A useful cycle is **Observe problem → Protect users → Gather evidence → Analyze multiple plausible causes → Verify hypotheses → Trial improvement → Monitor impacts and guardrails → Keep learning**. Scrum supplies inspect-and-adapt rhythm and accountabilities; Kanban exposes WIP, work item age, and queues; XP drives technical feedback via tests, CI, and refactoring; Lean cuts waste and focuses on end-to-end value. When teams analyze causes rigorously and without blame, continuous improvement moves from Retrospective slogans to **delivering safe, reliable incremental software that adapts better every loop**.

# Identifying Bottlenecks and Reducing Waiting Time

A development team may have everyone busy, a board packed with cards, and dozens of open pull requests, yet users still wait weeks for a tiny change. The issue is not necessarily slow coding. A story might be implemented in one day, then wait three days for review, two days for a test environment, and four more days for release approval. **Total time to deliver value is often dominated by queue waiting time rather than active processing time.**

**Kanban** helps view work as a **flow from start to completion**. Instead of merely asking "Who is doing what?", the team observes **where work sits, how much remains unfinished, each item's age, where queues accumulate, and what blocks completion**. By making flow transparent, teams can test small improvements, limit work in progress (*WIP*), and cut how long users wait.

This lesson belongs to the **Kanban** chapter of the **AGILE_DEVELOPMENT** module. It connects Agile values—incremental delivery, early feedback, continuous improvement—with user stories, backlogs, Scrum/Kanban coordination, XP technical practices, and flow measurement. Its focus is **pinpointing real bottlenecks, addressing root causes, and verifying wait time genuinely falls while quality holds**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **bottleneck**, **queue**, **blocked item**, and **active processing time**.
2. Visualize process steps on a Kanban board with explicit transition policies.
3. Use **WIP, throughput, cycle time, work item age, lead time**, and blocked-work data to spot poor flow signals.
4. Understand the meaning and limits of a **Cumulative Flow Diagram (CFD)**, cycle time distributions, and wait-time indicators.
5. Explain why **starting more work does not mean finishing more**, especially when a bottleneck is overloaded.
6. Propose improvements via WIP limits, pull systems, smaller slices, review/testing collaboration, and dependency resolution.
7. Protect **quality, security, Definition of Done**, and user value while speeding up flow.
8. Design experiments with before/after data and know when to adjust or drop a trialed change.

## 2. What Is a Bottleneck in Workflow?

A **bottleneck** is a step, capability, or constraint currently limiting the rate at which work passes through the entire system. When work arrives at a step faster than it can handle, **a queue tends to build ahead of that step**.

Example: three Developers finish around eight changes per week, yet only one person can review and approve six changes per week. If arrivals stay steady without coordination, the review queue grows. Even if Developers code faster, **completed deliveries remain capped by review capacity or another downstream constraint**.

### 2.1. Four Easily Confused Concepts

| Concept | Main Signal | Example |
| --- | --- | --- |
| **Bottleneck** | A step or constraint capping total system throughput in current context | Review continuously receives work faster than it can process |
| **Queue** | Work ready for the next step yet waiting to be picked up | Six pull requests sitting awaiting a reviewer |
| **Blocked item** | Item unable to advance due to an unmet prerequisite | Partner has not provided test-environment tokens |
| **Active / touch time** | Time a person or machine actively works on the item | Reviewer reads changes and runs checks for 40 minutes |

A long queue **is a signal**, not automatic proof of understaffing at that step. Arrivals might come in batches, items might be oversized, policies might mandate "review only at day's end," tests might flake constantly, or approvals might be vague. Inspect **behavior over time** and how the step runs.

### 2.2. Bottlenecks Can Shift

After automating tests, the "Waiting for Testing" queue may shrink while "Waiting for Deployment" grows. That does not mean the improvement failed: the bottleneck may simply have moved downstream. Measure **end-to-end lead/cycle time and delivered value**, rather than declaring victory because one column emptied.

**The goal is not keeping everyone maximally busy.** The goal is **finishing important work at high quality and getting it to users sooner**.

## 3. Visualizing the Real Workflow, Not Just a Task List

A Kanban board works when it reflects the steps **that actually exist**, including waiting points and dependencies. Avoid pretty boards that hide most elapsed time inside a generic "In Progress" column.

### 3.1. Example Flow for Workshop Registration Feature

~~~mermaid
flowchart LR
    A["Backlog / Prioritized"] --> B["Ready to Start"]
    B --> C["In Development"]
    C --> D["Waiting for Review"]
    D --> E["In Review"]
    E --> F["Waiting for Testing"]
    F --> G["In Testing"]
    G --> H["Ready to Deploy"]
    H --> I["Completed per Done Policy"]
    E -->|"Needs fixes"| C
    G -->|"Bug found"| C
~~~

Columns can merge or split depending on reality. If a team pairs and tests continuously during coding, splitting every activity into its own column may be unnecessary. Yet when **waiting dominates**, separating "Waiting for Review" from "In Review" exposes the issue instead of blaming "slow reviews" vaguely.

### 3.2. States Need Explicit Policies

| State | Entry Criteria | Exit Criteria | What to Watch |
| --- | --- | --- | --- |
| **Ready** | Item has goal, acceptance criteria, and understood major dependencies | Capacity exists to pull and start | Backlog count and pre-start wait age |
| **In Development** | Team actively begins work within WIP limits | Code and required checks ready for review | Item age, context switching, defects or dependencies |
| **Waiting for Review** | Change meets review-readiness criteria | Reviewer picks up and starts inspecting | Queue length, pull-request age |
| **In Review** | Someone actively inspecting | Approved or changes requested with clear feedback | Active review duration, rework loops |
| **Waiting / In Testing** | Integrated build ready to verify | Passes or fails agreed criteria | Defects, environment queues, retest volume |
| **Completed** | Meets completion/DoD policy for scope | Item status properly closed | Is Increment genuinely ready to create value? |

**Never mark Done just to shrink board WIP.** If standards require integration, testing, permission checks, and operational doc updates, those still apply.

### 3.3. Distinguish "Cards" from "Value Slices"

Splitting one user story into five cards—"build UI," "build API," "add repository," "write tests," "merge"—can show high card throughput without usable software. Prefer vertical slices like **"Learner views workshops with open seats"** or **"Learner registers validly and receives confirmation,"** satisfying quality standards.

Technical sub-cards can still help internal coordination, provided you **know which item type and boundary you are measuring**.

## 4. Measuring Flow to Locate Waiting Points

Kanban metrics complement each other. No single metric diagnoses a bottleneck out of context.

| Metric | Interpretation | Helps Detect | Limitation |
| --- | --- | --- | --- |
| **WIP** | Started, unfinished items within workflow boundaries | Congestion, too much open work, downstream pressure | High WIP alone doesn't show which step queues |
| **Throughput** | Items completed during a time period | Actual completion rate and variability | Mixing dissimilar item sizes distorts counts |
| **Cycle time** | Elapsed time from start to finish under measurement policy | Flow speed of completed items | Does not immediately show how long open items are stuck |
| **Work item age** | Age of active, unfinished item | Flags items at risk of dragging before finishing | Must compare against similar work and policies |
| **Lead time** | Time from request/acceptance milestone to agreed delivery | Overall wait from requester's view | Different start points yield different numbers |
| **Blocked time** | Duration unable to advance due to logged impediments | Environment, access, API, approval dependencies | Misses normal queue waiting if "blocked" marks only incidents |
| **Queue time** | Wait time before someone/some stage picks up the item | Review, testing, deployment queues | Requires board states with clear boundaries |
| **Flow efficiency** | Ratio of active touch time to total flow time under same rules | Highlights large share of waiting | Hard to log touch time consistently; not an absolute KPI |

### 4.1. Align Start and End Points Before Computing

Suppose a story is requested Day 1, enters "In Development" Day 6, and reaches Done Day 13:

- If **lead time** runs Day 1 to Day 13, it includes pre-start queue wait.
- If **cycle time** runs Day 6 to Day 13, it reflects only time inside active workflow.

Never compare two teams or quarters if one defines Done at code merge and the other at full deployment readiness. **Identical metric names do not guarantee identical definitions.**

### 4.2. Separate Waiting Time, Active Time, and Calendar Time

An item may need 2 active days while waiting 7 days in queues. If measuring business days, specify how weekends, holidays, off-hours, and parallel work are handled. If using 24/7 calendar time, both numerator and denominator must follow the same convention.

Do not divide **summed person-hours across contributors** directly by **item calendar days** to claim flow efficiency: units and parallelism mismatch.

## 5. Example: Breaking Down Waiting Time of One User Story

Suppose a team tracks a story "Learner cancels workshop registration." The table below uses **non-overlapping equivalent business days** sequentially for easy illustration; these are not real organizational data.

| Stage | Active Processing Time | Waiting Time |
| --- | ---: | ---: |
| Clarifying already-pulled request | 0.5 days | 0.5 days |
| Development and initial checks | 1.5 days | 0.5 days |
| Code review | 0.25 days | 3 days |
| Integration testing | 0.5 days | 2 days |
| Deployment and verification | 0.25 days | 1 day |
| **Total** | **3 days** | **7 days** |

In this illustrative model:

\[
\text{Cycle time}=3+7=10\ \text{business days}.
\]

\[
\text{Flow efficiency}=\frac{3}{10}\times100\%=30\%.
\]

Thus **70% of elapsed flow time was waiting** under these measurement rules. Asking coders to "code 20% faster" trims only 0.3 days out of 1.5 active coding days, whereas fixing a three-day review wait yields far greater impact.

### 5.1. How Not to Misread 30%

**30% is neither automatically bad nor a universal benchmark.** Some waits exist for quality, safety, evidence, or system syncs. Ask: **Is that wait necessary, proportionate to risk, and reducible without introducing harm?**

For example, security reviews may need a specialist. Cutting wait comes from **engaging specialists early, sharing knowledge, or standardizing review info**, not skipping the review.

### 5.2. Distinguish One Slow Item from a System Bottleneck

One story hitting a rare snag and waiting three days for review does not prove **all stories bottleneck at review**. Check a representative batch:

- How many items wait in review?
- What are typical wait times and distribution tails?
- Did the queue grow over days or weeks?
- How does review throughput compare to arrival rate?
- Are specific change types repeatedly blocked?

**One case is a signal to investigate; trends and root causes justify system-level changes.**

## 6. Five Common Bottleneck Signals

| Observed Signal | Possible Causes | Next Check |
| --- | --- | --- |
| **Cards piling before one step** | Downstream handles work slower than arrival rate | Inspect arrivals/departures, pull policy, item size |
| **Rising work item age** | Blocked items, oversized scope, frequent interruptions | Inspect wait logs, available helpers, WIP, dependencies |
| **Throughput flat despite more starts** | System bottleneck unchanged | Compare start vs. finish rates and where WIP piles |
| **Multiple rework loops after review/test** | Unclear criteria, late checks, poor intake quality | Analyze bug types, review feedback, testing timing |
| **Wide cycle time swings for similar items** | Priority preemption, erratic dependencies, batching | Group by item type; inspect outliers and waits |

Signals often appear together. Long review queues push work item age up; rushing to stay on schedule, the team opens new stories, driving WIP higher. **The right response is usually helping finish old work before starting more.**

## 7. Cumulative Flow Diagram: Watching Queues Form Over Time

A **Cumulative Flow Diagram (CFD)** is a stacked area chart plotting cumulative work items per state over time. Each band represents a state; **band vertical thickness** shows item counts in that state at a point in time, depending on how data are logged.

### 7.1. Example Snapshot of Card Counts by Stage

The illustrative table below shows **item counts sitting in each state at snapshot time**, not a full CFD. It shows why watching multi-day changes matters.

| Day | In Development | Waiting Review | In Review | Waiting Testing | In Testing |
| --- | ---: | ---: | ---: | ---: | ---: |
| Monday | 3 | 2 | 1 | 1 | 1 |
| Tuesday | 3 | 4 | 1 | 1 | 1 |
| Wednesday | 3 | 6 | 1 | 1 | 1 |
| Thursday | 3 | 8 | 1 | 2 | 1 |
| Friday | 3 | 9 | 1 | 2 | 1 |

"Waiting Review" climbed from 2 to 9 while "In Review" hovered around 1. That strongly signals work entered review faster than it exited during this stretch, or policies caused queuing. Check why: single approver, oversized PRs, missing context, or reviewers pulled onto emergencies?

### 7.2. Reading an Actual CFD

On a CFD:

1. **Widening state bands:** work accumulates in that state; possible queue or constraint.
2. **Growing vertical gap between boundaries:** WIP in that segment may be climbing.
3. **Flat or slow-rising output line:** few items completed during that span.
4. **Longer horizontal distance:** may indicate longer traversal time across states, depending on boundary definitions.
5. **Sudden jumps:** check big batches, policy shifts, or bulk tool updates.

A CFD **never names root causes automatically**. A thickening band might stem from a temporary request surge, data-entry errors, varying item sizes, or capacity gaps. Pair it with board walks, work item age, cycle time, and direct conversations.

### 7.3. Don't "Fix" a CFD by Relabeling Columns

Moving every "Waiting Review" card into "In Review" makes queues look thinner without improving real flow. Sound policies use **observable entry/exit criteria**: cards count as in review only when reviewing genuinely starts.

## 8. Little's Law and the Link Between WIP, Throughput, and Cycle Time

A foundational queuing relationship for **stable systems under matching conditions** is **Little's Law**:

\[
\overline{\text{WIP}}
=\overline{\text{Throughput}}\times\overline{\text{Cycle time}}.
\]

If throughput is in **items/week** and cycle time in **weeks/item**, WIP is in **items**.

### Illustrative Example

Suppose a fairly stable workflow averages:

- Average throughput: **5 items/week**.
- Average cycle time: **2 weeks/item**.

Corresponding average WIP:

\[
5\times2=10\ \text{items}.
\]

If the team raises WIP to **15 items** while system throughput **stays near 5 items/week**, the relation suggests average cycle time could rise near:

\[
15/5=3\ \text{weeks/item},
\]

**assuming the system continues satisfying the stability assumptions**. This illustrates the relationship—**never a guarantee that setting a WIP cap instantly creates an exact cycle time**.

### 8.1. Conditions to Remember

- Measure WIP, throughput, and cycle time across **identical system boundaries**.
- Use comparable item types or account for differences.
- Over a long enough window, arrivals and completions cannot diverge endlessly if the system is considered stable.
- Do not apply the formula to a volatile Sprint, a brand-new unstabilized project, or a board with thousands of opened-never-closed tickets.
- Abnormally rising work item age or swelling queues signal stability assumptions may fail.

Little's Law's key takeaway is that **reducing unfinished work can improve completion times when throughput holds**, not that multiplying formulas replaces risk and process management.

## 9. Why Very High Utilization Usually Increases Wait Times

Management intuition often says "if reviewers have 10% free time, assign more work." Yet queues suffer from **variability in processing time and arrival timing**. When a stage runs near full capacity, even one clustered batch or an unexpectedly tricky item rapidly builds queues.

Example:

- Reviewer handles an average of five changes/week.
- Five changes/week also arrive on average, yet one week brings eight and another two.
- When arrivals cluster early in the week, review queues grow; small changes wait long even when the reviewer works nonstop.

Thus targeting **100% constant busyness** conflicts with **short, steady response times**.

### 9.1. Three Ways to Improve Without Just Adding Pressure

1. **Shrink arrival batches:** Keep PRs small, integrate often, pull work matching downstream capacity.
2. **Boost capacity at the true constraint:** Cross-train review skills, automate repetitive checks, prioritize early feedback.
3. **Cut variability and rework:** Clarify acceptance criteria, review early, automate fitting tests, fix bugs promptly.

Nobody needs to sit idle; teams need **appropriate slack to absorb variability**, especially at scarce skills or emergency-prone steps.

## 10. Root-Cause Analysis Instead of Treating Symptoms

Seeing nine PRs awaiting review tempts "add more reviewers." Yet if root causes are huge PRs, vague criteria, or review catching lots of rework bugs, merely adding reviewers may bring little lasting gain.

### 10.1. Illustrative Five Whys Prompt

Example:

| Question | Hypothesis Uncovered |
| --- | --- |
| Why did the story take so long? | Waited nearly four days for code review |
| Why did review wait so long? | Several large PRs had only one qualified approver |
| Why only one reviewer? | Others lacked context on business rules and related checks |
| Why was knowledge siloed? | Changes were built solo and sent for review at Sprint end |
| Why did reviews bunch at Sprint end? | Team started many items concurrently without finishing policies |

This is **not a guaranteed causal chain**. Verify against PR data, process observation, team interviews, and different change types.

### 10.2. Beware Local Optimization

If Development finishes more items while Review still constrains the whole system, queues simply grow larger. If Review speeds up while testing becomes the bottleneck, total cycle time barely budges.

A helpful sequence:

1. See where **whole-system output** is currently constrained.
2. Focus improvements on the step limiting completion.
3. Tune upstream steps so they **stop pushing excess WIP** onto the constraint.
4. Trial adding capacity or shifting policies at the constraint.
5. Re-measure; when the bottleneck shifts, inspect again.

This echoes **Theory of Constraints**, without requiring a full formal methodology to begin. Avoid confusing **maximizing one step's output** with **maximizing end-to-end delivered value**.

## 11. Cutting Wait Times with WIP Limits

A **WIP limit** caps work in progress across part or all of a flow per agreed policy. Its purpose is not mechanically slowing people down; it triggers the team to **finish, assist each other, or clear blockers before opening more work**.

### 11.1. Illustrative Trial WIP Policies

| State | Suggested Trial WIP Limit | Meaning |
| --- | ---: | --- |
| In Development | 3 | Avoid opening unlimited stories before finishing old ones |
| Waiting + In Review | 2 | When full, help complete reviews or remove wait causes |
| Waiting + In Testing | 2 | Pull verification closer to coding; avoid end-of-cycle crunch |
| Total active zone | 6 | Monitor total unfinished work instead of isolated column caps |

**Table numbers are trial starting points**, not Kanban constants. Boards mixing per-column and total limits must avoid conflicting rules; agree on **WIP boundaries**, override handling, and outcome measurement.

### 11.2. What to Do When Limits Are Reached

Suppose "In Development" holds three items at its cap of three, and one Developer finishes coding:

- Do not automatically pull a fourth item if it raises WIP without completion capacity.
- Ask "Which item is closest to Done and how can we help move it there?"
- Help review, write tests, resolve impediments, or share knowledge within appropriate skill/permission bounds.
- If truly unable to help due to skill or access gaps, log the constraint and propose long-term improvements.

**WIP limits are flow policies, not orders forcing unqualified people to approve complex security changes or sit idle uselessly.** When valid exceptions occur, define and log them clearly.

### 11.3. Never Cut WIP by Hiding Work

Moving an item awaiting a vendor back to "Backlog" just to make the board look clean distorts WIP and item-age metrics. Maintain explicit blocked rules and genuine stop/cancel decisions rather than cosmetic status swaps.

## 12. From Push to Pull: Start Only When the System Can Absorb It

In a **push** system, work shoves forward whenever the prior step finishes, regardless of downstream capacity. In a **pull** system, a step accepts work **only when it has capacity and pull policies are met**.

### Example

A team has five PRs "ready for review" while reviewers are occupied with two major changes. If Developers keep opening new PRs so "nobody looks idle," waiting items climb. A pull approach:

1. Avoid opening many new items while the review queue exceeds its limit.
2. Prioritize finishing and verifying near-Done changes.
3. Help reviewers via automated checks, smaller PRs, or knowledge sharing.
4. Pull new items only when capacity exists to carry them through without creating uncontrolled queues.

Pull policies must pair with **value/risk backlog ordering**, not merely picking the tiniest item for quick closes. A severe data bug still outranks a minor UI tweak.

## 13. Targeted Wait-Reduction Actions by Root Cause

| Verified Cause | Actions to Trial | Evidence to Watch |
| --- | --- | --- |
| **Reviews pile up due to huge PRs** | Smaller slices, early review, clear PR descriptions | PR age, review rounds, post-integration defects |
| **Only one qualified reviewer** | Pairing, mentoring, knowledge sharing, shared approval rights | Qualified reviewer count, wait latency, review quality |
| **Testing bunches at Sprint end** | Vertical-slice testing, fitting automation, early Dev/QA pairing | Waiting-for-test WIP, cycle time, post-release bugs |
| **Contended test environments** | On-demand provisioning, repeatable test data, infra fixes | Block counts, wait time, test stability |
| **Vendor / API dependencies** | Early contract clarity, small integration spikes, mocks with real end checks | Blocked time, late-caught integration bugs |
| **Large-batch release approvals** | Automate compliance checks, risk-based approvals, smaller releases | Time from DoD to release, rollback incidents |
| **Insufficient intake info** | Just-enough refinement, acceptance examples, clear decision owners | Clarification bounce-backs, decision wait times |
| **High WIP and constant switching** | Limit WIP, prioritize finishing, cut needless interruptions | Work item age, steady throughput, cycle time |
| **Multi-round rework** | Automated tests, early review, better DoD and intake quality | Rework rate, escaped bugs, retest wait times |
| **Constant urgent interruptions** | Clear service classes, transparent impact on standard work | Interruption counts, standard-work delay |

Never trial ten fixes at once. **Pick one evidence-backed cause, test one or two changes, track results, and iterate** so the team learns what actually improved flow.

## 14. Swarming: Collaborating to Move One Item to Done

**Swarming** means several members focus together on helping a stalled or near-finished item rather than each starting a separate item. It is a coordination option, not a mandatory Kanban rule.

### Example at a Testing Queue

A team has three stories coded but unverified in integration testing. Developers plan to start three more stories; QA cannot keep up alone.

The team can try:

- Developers and QA prepare test data together, write fitting automated tests, and fix bugs promptly.
- Testing specialists review complex scenarios while others assist safe tasks within skill bounds.
- Pause new starts until at least one story meets DoD.
- Once flow stabilizes, examine why testing keeps queuing.

Adding people does not always speed up every task. Some tasks don't parallelize well; extra people can add communication overhead or error risk. **Swarming works best when genuine supporting tasks exist alongside clear quality boundaries.**

## 15. Managing Blocked Work and External Dependencies

Internal workflow bottlenecks and **externally blocked** work typically require different interventions.

### 15.1. Displaying Blocked Items

A blocked card should show just enough context:

~~~text
ITEM: Learner receives workshop confirmation email
STATE: Integrating — blocked
REASON: Vendor has not issued test credentials
BLOCKED SINCE: Tuesday, 10:00
IMPACT: Cannot verify send status or integration errors
COORDINATING OWNER: Integration team rep
NEXT ACTION: Confirm credential timeline; trial stub for testable parts
REVIEW AT: Next vendor sync
~~~

**Never slap on a generic blocked tag without reason and next action.** If blocked long term, clarify whether an independent piece can split out, capacity can shift transparently within WIP, or value warrants stopping/cancelling.

### 15.2. Distinguishing "Waiting" and "Blocked"

- **Waiting:** Item is ready for the next step yet lacks an available person or resource (e.g., PR awaiting reviewer—normal queuing).
- **Blocked:** An impediment halts progress under current policy (e.g., missing credentials, partner decision, broken data).

Policies can include both waiting and blocked time in cycle time to reflect true customer waiting. If an organization reports them separately, **keep measurement consistent and transparent**.

## 16. Priority Policies and Urgent Work Without Breaking Flow

Kanban can use **classes of service** or tailored priority rules for work with different costs of delay. A data-leak bug warrants faster response than a UI color tweak.

### Example Policies

| Work Type | Signal | Agreed Handling |
| --- | --- | --- |
| **True emergency** | High-impact outage, critical security risk | Incident playbook, authorized trigger, concurrency cap when appropriate |
| **Fixed date** | Mandate or change effective on a hard date | Prioritize by deadline, dependencies, and risk; monitor early |
| **Standard flow** | Routine functional improvements | Pull by product priority and intake capacity |
| **Platform improvements** | Cut defects, boost testability or operability | Dedicated priority mechanism so it isn't starved endlessly |

Kanban imposes no mandatory class names. If every request gets labeled "expedite," **the urgent policy stops working**. Track impact, decision authority, and consequences for waiting work.

**Speeding up one urgent item by stalling everything else indefinitely is not system improvement.** Watch effects across all work types and users.

## 17. Batch Size and Vertical Slicing Shape Wait Times

Batching big changes before review, testing, or deployment drives up waits:

- Reviewers must parse many coupled changes at once, triggering multiple revision rounds.
- Integration bugs surface late, obscuring which change caused them.
- Whole-batch approvals force tiny pieces to wait on the slowest part.
- User feedback arrives late, risking prolonged work on low-value paths.

### Slicing Example

Instead of one big PBI **"Build complete workshop management system,"** slice into:

1. View workshops with open seats and eligibility.
2. Register validly for a workshop, enforcing permissions and seat caps.
3. View one's own registrations.
4. Cancel registration per policy and update seat counts accurately.
5. Send reminder notifications once data states are reliable.

Each slice passes required technical and verification steps to stand complete. **Slicing never means dropping security, data consistency, or testing on user-facing slices.**

### Benefits Against Bottlenecks

Smaller items enable earlier reviews, cut batch waits, catch bugs near creation, and make cycle time data cleaner. Still, small items aren't trivial for every task: major schema shifts or external integrations may need tailored planning.

## 18. How Kanban Combines with Scrum and XP

**Kanban** improves how work flows through the system, **Scrum** provides inspect/adapt cadence and product accountabilities, and **XP** supplies engineering practices for safe change.

| Approach | Contribution to Cutting Waits | Example Practice |
| --- | --- | --- |
| **Kanban** | Exposes states, WIP, wait times, and pull policies | Split "Waiting Review" from "In Review," watch work item age, cap WIP |
| **Scrum** | Creates Sprint focus and regular inspect/adapt opportunities | Daily Scrum checks Sprint Goal progress; Retrospective picks improvements |
| **XP** | Improves ability to finish small safe Increments, cutting rework | TDD when fitting, continuous integration, refactoring, pair programming |
| **Product management** | Keeps work ordered by value and risk | Product Owner clarifies what matters, not merely what closes easily |

In Scrum, **Developers self-manage the Sprint Backlog**, the **Product Owner owns Product Backlog ordering**, and the **Scrum Master helps the team use Scrum effectively and clear impediments**. A Scrum Team can use Kanban boards, flow metrics, and WIP limits to boost delivery of DoD-compliant Increments.

### Example Flow-Focused Daily Scrum

Instead of round-robin "What did I code yesterday?", Developers look at the board together and ask:

> "Which story is oldest? Is anything close to DoD stuck waiting for review or testing? How should we coordinate today to advance the Sprint Goal rather than opening new work?"

This is an effective Daily Scrum style, not a rigid script. Its purpose is **inspecting progress toward the Sprint Goal and adapting Developers' plan**.

## 19. End-to-End Case Study: Review Bottleneck on the Workshop Team

A six-person e-learning team must launch workshop registration before the new term. They run a Kanban board where each item is a functional slice with acceptance criteria.

### 19.1. Initial State

Over the past four weeks, the team observes:

- Many items enter development weekly, yet **only around three items/week** reach Done under shared standards.
- The board routinely shows **four to six items waiting for code review**, many with huge PRs.
- One backend specialist is often the sole person informed enough to approve permission and data-consistency changes.
- That reviewer also handles production incidents, leaving PRs waiting one to several days.
- While waiting, Developers start more items, driving WIP up.
- Once review happens, requirement mismatches send items back to Development.

These figures are **hypothetical learning data**, not proof that review alone is the sole cause. Inspect arrival/completion timestamps, item types, bug rates, and real dependencies.

### 19.2. Data-Backed Diagnosis

| Question | How to Check | Expected Insight |
| --- | --- | --- |
| Is the review queue climbing steadily? | Count waiting-review items daily; check CFD | Distinguish sustained buildup from short spikes |
| How long do items wait? | Measure queue time and work item age | Spot items exceeding typical durations |
| Do reviewers have enough capacity? | Inspect PR arrival/departure, touch times, change types | Separate capacity shortfall from complex PRs |
| Why do PRs bounce back? | Categorize review comments by bugs, missing context, requirement shifts | Identify rework drivers |
| How long until users actually get items? | End-to-end cycle/lead time under shared boundaries | Measure total gain, not just review speed |
| Is quality holding? | Release defects, permission tests, overbooking bugs | Avoid speeding up by cutting checks |

### 19.3. Improvement Hypotheses

The team agrees on a two-week trial:

1. Hold fewer items **in development**; prioritize helping older items reach Done.
2. Split large PRs into smaller changes, each with clear context and fitting tests.
3. Co-create a permission and data-consistency review checklist with the backend specialist.
4. Pair program or review early on high-risk flows to spread knowledge.
5. Adopt a policy to **pull reviews same-day when capacity opens**, rather than batching at Sprint end.
6. Log blocked time and reasons when awaiting specialists or interrupted by outages.

These steps are **hypotheses to test**, not guaranteed wins. If PRs get sliced too tiny to verify independently, coordination overhead can rise; inspect real quality and outcomes.

### 19.4. Post-Trial Verification

After two weeks, compare against a suitable baseline:

| Criterion | What to Inspect |
| --- | --- |
| **Review queue** | Did queue length and wait time drop across multiple days? |
| **Work item age** | Are started items still stalling longer than normal? |
| **Cycle time** | Do slices traverse the full flow faster and steadier? |
| **Throughput** | Did Done counts hold or improve without cutting quality? |
| **Rework** | Did review loops, integration bugs, and production bugs shift? |
| **Team capability** | Can more members review relevant changes capably? |
| **User value** | Did learners receive reliable registration/cancellation sooner? |

If review queues shrink while testing waits grow, identify the **new bottleneck** and iterate. If reviews sped up by skipping permission checks, that is not success.

## 20. One-Week Action Plan

Teams can start without replacing their tools.

### Day 1 — Map Flow and Agree on Policies

- With people doing the work, map real steps including **waiting review, waiting testing, waiting deployment**.
- Agree on WIP entry point, Done point, and how blocked status is flagged.
- Pick one item type to track first; avoid mixing wildly different scales.
- Don't rewrite historical data just to make a new board look full.

### Day 2 — Observe Queues and Work Item Age

- Check total WIP and item counts per state.
- Spot oldest items, wait reasons, and dependencies.
- Record completions and stage durations; start logging if history is missing.
- Ask direct contributors what forces them to stop or context-switch.

### Day 3 — Pick One Bottleneck to Verify

- Check multi-day accumulation signals.
- Separate capacity shortfalls from oversized PRs, rework, missing access, or awkward policies.
- Pick one testable hypothesis, e.g., "earlier reviews and smaller PRs will cut wait times."
- State explicitly what **must not be traded away**, such as authorization and data-consistency tests.

### Day 4 — Trial a Small Intervention

- Set trial WIP limits with explicit rationale.
- Assign helpers to finish waiting work within appropriate expertise boundaries.
- Clarify pull policies and exception handling.
- Record impacts on queues and interrupted work to avoid misreading results.

### Day 5 — Evaluate and Decide Next Steps

- Compare against baseline while acknowledging one week is small data.
- Ask what improved, what worsened, and whether the bottleneck moved.
- Keep, tune, or drop the trial; schedule a longer-horizon review.
- Assign clear coordination owners rather than leaving improvements as vague promises.

One week suffices to **surface issues and run initial trials**, rarely enough to confirm lasting causal impact. Monitor across multiple cycles to avoid mistaking random noise for trends.

## 21. Bottleneck Analysis and Improvement Experiment Template

~~~text
WORKFLOW NAME:
VALUE / AFFECTED USERS:
MEASUREMENT BOUNDARIES: Start at ... / Finish at ...
MANDATORY DONE / QUALITY POLICY:

CURRENT DATA:
- Total / per-state WIP:
- Throughput over time period:
- Cycle time and distribution:
- Work item age of active items:
- Queues / blocked time / rework counts:
- Capacity or work-type shifts vs. history:

BOTTLENECK SIGNALS:
ROOT-CAUSE HYPOTHESIS:
VERIFYING EVIDENCE:
RISK IF UNADDRESSED:

IMPROVEMENT EXPERIMENT:
- Action:
- Scope / collaborators:
- WIP / pull policy changes:
- Non-negotiable quality guardrails:
- Start and review dates:

EVALUATION:
- How did queue time / cycle time change?
- How did throughput and work item age change?
- Did defects, rework, or bottleneck shifts occur?
- What is user and stakeholder feedback?
- Decision: Keep / Adjust / Drop / Test further:
~~~

You needn't fill every line for minor issues. For cross-team bottlenecks or release-critical delays, logging **data, decisions, and owners** prevents repeating fixes without knowing what worked.

## 22. Applied Exercise: Finding Bottlenecks and Selecting Interventions

**Context:** An e-learning team records the following item states Friday morning:

| Item | State | Age Since Start | Wait Reason (If Any) |
| --- | --- | ---: | --- |
| A. Workshop registration | Waiting Review | 9 days | Large PR, one qualified reviewer |
| B. View own registrations | Waiting Review | 7 days | Reviewer busy on A |
| C. Self-cancel workshop | In Development | 5 days | Unclear cancellation rules |
| D. Filter workshops | In Development | 3 days | None |
| E. Track registration errors | Waiting Testing | 8 days | Test environment occupied |
| F. Fix wrong seat-count bug | In Review | 6 days | Needs concurrency test check |
| G. Improve signup button | In Development | 2 days | None |
| H. Email notifications | Blocked in Integration | 10 days | Awaiting vendor API confirmation |

Over the last four weeks, weekly Done throughput was **3, 2, 4, 3 items/week**. The team currently holds eight unfinished items and proposes starting four new items so "everyone has work."

### Questions

1. What is the four-week average throughput in items/week?
2. Which **bottleneck or waiting signals** in the table deserve investigation first?
3. Why is the count in "Waiting Review" alone insufficient to prove review capacity is lacking? What extra data are needed?
4. Which items show notable **work item age**? Why shouldn't you look solely at day counts while ignoring work types and policies?
5. Keeping average throughput fixed while raising WIP from 8 to 12 in a hypothetical stable system, what does Little's Law suggest about average cycle time? Which assumptions are easily violated here?
6. Propose **two small experiments** to cut review waits without dropping permission or data-consistency controls.
7. For items E and H, which dependency types must you distinguish and whom do you coordinate with?
8. If the review queue shrinks after the trial yet production bugs rise, how do you evaluate the outcome?
9. In a Scrum Team, who adapts the Sprint plan, who orders the Product Backlog, and how does the Scrum Master help?
10. What data will you gather over the next two weeks to verify whether the bottleneck actually improved?

### Solution Hints

Average throughput:

\[
\frac{3+2+4+3}{4}=3\ \text{items/week}.
\]

With **8 active items**, a purely theoretical Little's Law illustration in steady state gives:

\[
\text{Average cycle time}\approx\frac{8}{3}\approx2.67\ \text{weeks}.
\]

If WIP rises to **12** with throughput still **3 items/week**, the corresponding figure is **4 weeks**. However, this scenario includes blocked items, external dependencies, varied item ages, and unverified stability. **Never quote these figures as reliable forecasts**; they simply illustrate delay risks when opening more work without increasing completion capacity.

Standout signals are A/B queuing for review, E waiting on environment, H waiting on vendor, and C missing business rules. Verify causes rather than lumping everything into "slow review." Two experiments: **split PRs into smaller verifiable slices** and **early review/pairing to spread knowledge**, paired with sensible WIP limits. For E, clarify test-environment ownership; for H, establish vendor coordination and plan testable stubbed checks. Afterward, track waiting times, WIP, throughput, cycle time, and **Increment quality**.

## 23. Common Mistakes

| Mistake | Consequence | Correction |
| --- | --- | --- |
| **Everyone busy = effective system** | WIP, waits, and context switching climb | Focus on finishing valuable work; watch end-to-end throughput |
| **Just add people to the congested column** | Ignores big PRs, queuing policies, or rework | Verify root causes with data and observation |
| **Applying WIP limits mechanically everywhere** | Unqualified people pushed into high-risk checks or forced idle | Keep explicit exception rules and cross-training plans |
| **Deleting blocked labels to make boards look clean** | Loses impediment signals; skews WIP | Keep honest states and clear next actions |
| **Pulling new work because coding finished** | Review/test queues pile up | Pull per system capacity; assist near-Done work |
| **Splitting stories into endless technical tasks** | Card counts jump without delivered value | Use vertical slices and Increment-based Done policies |
| **Measuring only mean cycle time** | Hides ultra-slow tail items and congestion | Inspect distributions, item age, and outliers |
| **Treating a wide CFD band as causal proof** | Fixes wrong problem; may worsen downstream bottlenecks | Combine arrival/departure rates, queues, interviews, and quality data |
| **Skipping review or testing to cut wait time** | Defects and user risk rise | Cut waits via better slicing, fitting automation, and early collaboration |
| **Tagging every request "urgent"** | Standard flow constantly disrupts; hard to forecast | Define criteria, authority, and transparent impacts |
| **Using Little's Law to promise exact Sprint timing** | Misapplies stability and boundary conditions | Use only as an assumption-bound system lens; verify empirically |
| **Optimizing one column instead of the whole system** | Review speeds up while deploy waits grow | Track end-to-end cycle/lead time and quality |
| **Ranking individuals by Done card counts** | Incentivizes fake splits and dodging hard work | Measure for team learning and system coordination |
| **Trialing too many changes at once** | Impossible to tell which change worked | Test small hypotheses, measure before/after, and review |
| **Never updating policies as the product evolves** | Metrics lose relevance; process grows bloated | Revisit workflow, WIP, and measurement with the team |

## 24. Key Takeaways and Self-Check

**Kanban exposes and improves workflow, especially the hidden waits behind busy activity.** Visualize real steps and queues, set clear pull/WIP policies, and combine throughput, cycle time, work item age, and WIP with blocked/queue data to spot signals. Then **verify root causes, trial small interventions, and measure end-to-end results**. Cutting wait time never means dropping reviews, security, testing, or Done standards.

Self-check:

1. How does a bottleneck differ from a queue and a blocked item?
2. Why does "everyone is busy" fail to prove fast value delivery?
3. When should "Waiting Review" split from "In Review," and what insight does splitting bring?
4. How do throughput, cycle time, work item age, and WIP complement one another when spotting bottlenecks?
5. In the 30% flow efficiency example, what was active time vs. wait time? What unit caveats apply?
6. What does a widening state band on a CFD indicate, and what does it not yet prove?
7. What form does Little's Law take, and which assumptions must hold to interpret it properly?
8. Once WIP hits its limit, what can a team do besides starting new items?
9. Why can early review, smaller PRs, and knowledge sharing beat pressuring reviewers to rush?
10. Why can an "expedite" request slow down many routine items, and what policy is needed?
11. How do you verify an improvement cut wait time while maintaining quality?
12. If a bottleneck shifts from review to testing, how should the team assess and respond?

Before opening more work, ask: **"Which item has waited longest, what actually stops it from finishing, and can we help cut waiting time while protecting quality?"** When everyone prioritizes **finishing valuable work** over starting more, teams get faster feedback, more reliable forecasts, and continuous software-flow improvement every learning cycle.

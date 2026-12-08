# Identifying Waste: Waiting, Handoffs, Rework, and Partially Done Work

A software development team reports: "We worked very hard for two weeks, yet only one user story is ready for users." Reviewing their workflow, the team sees developers finished coding days ago, pull requests sit waiting for review, testers wait for environments, a bug from misunderstood requirements forced rework, and dozens of other stories were opened simultaneously without finishing.

These obstacles do not necessarily stem from individuals working slowly. They can be **system-level waste**: time, effort, and resources consumed without delivering commensurate value to users.

In **Lean**, the goal is not keeping everyone constantly busy or cutting every control step. The goal is **creating customer value with smooth workflow, quality built in from the start, and continuous learning capability**. Four forms of waste particularly notable in software development are **waiting, wasteful handoffs, rework, and partially done work**.

This lesson belongs to the **Lean** chapter of the **AGILE_DEVELOPMENT** module. When combining Lean thinking with Agile, Scrum, Kanban, XP, user stories, and flow metrics, teams can deliver software in small increments, detect risks early, and improve continuously instead of maximizing the number of active tasks.

After this lesson, you can:

1. Accurately identify four forms of waste in a software development value stream.
2. Distinguish **value-adding activities**, **necessary activities that do not directly add value**, and **eliminable/reducible waste**.
3. Draw a *Value Stream Map (VSM)* from need to usable software.
4. Measure waiting time, execution time, cycle time, lead time, WIP, work item age, and rework.
5. Propose measures such as vertical slicing, limiting WIP, reducing batch size, early reviews, automation, and improving flow policies.
6. Explain why testing, security, business discussions, or rest should not be eliminated just to "speed up."
7. Run a bounded improvement experiment, collect before/after data, and evaluate results by value, quality, and delivery capability.

## 1. Lean looks at the value stream instead of individual busyness

In software, **value** is a useful outcome for users or beneficiaries: completing a task, reducing errors, saving time, having timely information, protecting data, or fulfilling a necessary obligation.

For example, in an online learning platform, **"learners can reopen a video at the exact position they paused"** is a valuable capability. Writing an API or creating a database table is a **means** to achieve that behavior; by themselves, they do not guarantee learners receive value.

A **value stream** is the sequence of activities needed to turn a need or idea into a usable result. It may include:

- Understanding the problem and defining desired behavior.
- Clarifying requirements, designing, and breaking down work.
- Coding, integrating, reviewing, and testing.
- Deploying, deciding to expose to users, supporting operations.
- Observing results and adapting the product.

Lean requires **observing the entire chain**, not just optimizing speed at one step. A team coding 30% faster while leaving pull requests waiting three extra days may not improve when users receive value.

### Three activity groups to distinguish

| Activity group | Characteristics | Example |
| --- | --- | --- |
| **Directly value-adding** | Helps create a useful capability or outcome for users. | Completing the flow for learners to save and restore video position. |
| **Necessary but not directly value-adding** | Meets quality, legal, safety, coordination, or current system maintenance conditions. | Authorization testing; change approval under mandatory security controls. |
| **Reducible waste** | Consumes time/effort without meaningfully improving outcomes and is not a necessary condition. | Waiting for duplicate approvals, fixing bugs from unclear requirements, many tasks started and left idle. |

An activity can belong to different groups depending on context. **Code review** can be highly valuable when catching design flaws and sharing knowledge, yet a ready PR sitting for days due to lack of an assignment policy is waste.

### Do not equate Lean with "cutting people"

Reducing waste means **improving how work moves through the system**, not demanding staff work nonstop without breaks, dropping learning time, lowering quality standards, or suppressing risk reporting. Maximizing individual utilization to 100% often lengthens queues and weakens incident response.

## 2. Four focal forms of waste

| Waste type | Diagnostic question | Software examples | Signals to inspect |
| --- | --- | --- | --- |
| **Waiting / delays** | Work has enough info to move, yet what keeps it idle? | PR waiting for reviewer, test waiting for environment, release waiting for duplicate sign-off. | Long time in waiting states, rising work item age, many blocked items. |
| **Handoff waste** | Across each specialty boundary, is context lost or re-explained? | BA writes spec and "throws" to Dev; Dev finishes code and hands to QA without shared criteria. | Repeated questions, waiting for confirmation, misunderstood requirements, high ping-pong count. |
| **Rework** | Why must completed work be fixed or redone? | Rewriting logic after discovering unaligned criteria; redoing API integration due to late integration. | Multiple fix rounds, late-discovered bugs, reopened work. |
| **Partially done work / WIP** | How much work started without producing a usable result? | 12 stories in development together, none reaching DoD. | High WIP, long-lived branches, high work item age, constant context switching. |

These four forms **interact with one another**. Opening many items simultaneously creates more handoffs and queues; long waits cause context to fade; lost context causes rework; rework increases WIP and lengthens waiting times.

Lean software literature also lists wastes such as **extra features, relearning, task switching, and defects**. This lesson focuses on the four groups in the title; they can overlap with other waste classifications. The purpose of categorizing is **picking useful countermeasures**, not debating whether a phenomenon carries only one label.

## 3. Waiting waste: when work sits still while people stay busy

**Waiting** is the time a work item does not advance toward completion because it needs information, resources, decisions, environments, checks, or another dependency.

### Common waiting points

- **Waiting for requirement clarification:** "Don't know yet whether abandoning a video auto-saves progress."
- **Waiting for reviewers:** PR is ready, yet authorized reviewers are busy with other work.
- **Waiting for test environments:** integration environment broken, test accounts unprovisioned, sample data missing.
- **Waiting on external parties:** vendor unresponsive on API; operations hasn't confirmed configuration.
- **Waiting for priority decisions:** two parties give conflicting requirements, unclear who decides.
- **Waiting for release:** Increment met DoD yet waits on an approval process of unclear value.

### Why is waiting time easy to miss?

Work boards often only show "In progress" from start to Done, hiding **one hour of work and three days of waiting**. If a developer opens another story while waiting for review, the board creates an even stronger impression everyone is active, even though the earlier item remains unfinished.

### Example

A video progress-saving change takes **5 hours of coding** yet waits **2 working days** for review. When reviewed, an unclear authorization case surfaces, forcing another day waiting for PO confirmation.

Here, cutting 5 hours of coding to 4 **does not solve the main bottleneck**. One should inspect review policies, WIP levels, reviewer availability, and how acceptance criteria are clarified early.

### Countermeasures to reduce waiting

1. **Make blocked status and reasons visible:** who or what condition is blocking, and when to revisit.
2. **Limit WIP:** open less new work when many items already wait for review/verification.
3. **Swarm to bottlenecks:** prioritize finishing in-progress items rather than starting more tasks.
4. **Reduce change size:** smaller PRs are usually easier to review and integrate.
5. **Clarify response policies:** reviewers or dependency owners know expected response times and backups when absent.
6. **Automate repetitive parts reasonably:** testing, environment provisioning, formatting checks, or safe deployment.
7. **Address dependencies early:** test key integrations upfront instead of waiting until Sprint end.

Not all waiting can or should be deleted. For example, **waiting for mandatory regulatory verification** is a real constraint; Lean encourages early preparation, fewer back-and-forth rounds, and clear completion criteria, **not skipping compliance steps**.

## 4. Handoff waste: losing context across steps and teams

A **handoff** is when one party passes information, decisions, or work to another. Handoffs are not automatically waste; some transfers of accountability are necessary. **Handoff waste** arises when the transfer increases waiting, misunderstanding, re-explanation, or loss of continuity.

### A handoff chain prone to problems

Suppose a process is organized as:

> Business analysis → Design → Frontend → Backend → QA → Operations.

Each department finishes a batch and "hands off" to the next. QA may only see requirements once code is finished; operations only learns of schema changes right before release; frontend and backend agree on API contracts late.

The waste does not lie in **the existence of specialties**, but in **gaps where information is lost, waits occur, and rework happens across boundaries**.

### Observable signs

- The same requirement must be re-explained in multiple meetings.
- Assignees do not know **why** an option was chosen or which conditions matter.
- Questions travel through intermediaries even though people could talk directly.
- Stories "move to QA" missing test data, acceptance criteria, or environments.
- A change bounces back and forth between two teams because each defines "Done" differently.
- Handoffs happen at the end of a cycle; integration bugs pile up under high pressure.

### Reducing waste without removing necessary controls

- **Direct conversation among involved people:** PO, Developers, QA, UX, security, or ops participate when clarifying risky behavior.
- **Use concrete examples:** user stories, acceptance criteria, data diagrams, API contracts, and error scenarios.
- **Slice vertically:** a team or cross-specialty group collaborates to finish behavior end to end, avoiding queues like "all backend done before frontend."
- **Define completion standards:** clear Definition of Done (DoD), review rules, and deployment criteria.
- **Attach information to the work:** recipients see decisions, risks, test results, and contact points.
- **Create short feedback paths:** catch misunderstandings early via brief check-ins before building further.

**Example of what not to do:** replacing all security controls with "the team takes responsibility itself" when the system holds sensitive data and the organization mandates specialist approval. A better approach is **bringing specialists in early and designing controls that create less waiting**.

## 5. Rework waste: the cost of discovering mistakes too late

**Rework** is effort spent fixing or redoing work already done because the result fails required conditions or essential information was discovered late.

Examples:

- Rewriting enrollment confirmation logic because the business prohibits duplicate enrollments, which the team never asked about.
- Building UI for all roles and later fixing it due to missing layered authorization.
- Writing two services whose data communication turns out incompatible.
- Redoing a feature after user testing shows the initial hypothesis was wrong.

**Key distinction:** not every change or rewriting of code is waste. **Adapting to real feedback can be a value-creating activity**. The waste to reduce is rework preventable through early feedback, testing, communication, and sufficiently clear design.

### 5.1. Common causes

| Cause | Manifestation | Improvement direction |
| --- | --- | --- |
| **Unclear needs** | Discover after coding that users need different behavior. | Discuss problem first, short user stories, business examples, early tests. |
| **Vague acceptance criteria** | QA logs bugs due to different interpretation from Developers. | Agree on input/output examples, including key error cases. |
| **Late integration** | UI and API are "done" separately but fail together. | CI, interface contracts, vertical-slice integration. |
| **Quality pushed to the end** | Authorization/regression bugs found on release day. | Early testing, automation, DoD, and continuous review. |
| **Too much WIP** | Members switch context, forget assumptions, introduce bugs. | Limit WIP, finish in-progress work first. |
| **Over-engineering** | Building multi-channel capabilities nobody uses yet and discarding them. | Simple solution for current need, validate value hypothesis. |
| **Slow external info** | Partner API contract changes after deep implementation. | Early integration checks, versioning, compatibility plans. |

### 5.2. Preventing defects as early as possible

In Lean, **built-in quality** helps cut late bug fixing. In software, this can use:

- Automated tests around key behaviors.
- Test-driven development (TDD) where appropriate.
- Continuous Integration and compatibility checks.
- Design reviews, pair programming, or quick discussions on uncertain areas.
- Checking access control, data integrity, and error cases before calling Done.
- Demoing small slices with users to confirm the solution fits the need.

This does not mean unlimited investment in every test type. Choose control levels **commensurate with risk and applicable quality standards**.

### 5.3. Is "fixing based on feedback" waste?

Do not automatically treat adjusting after feedback as failure. Two very different situations exist:

- **Preventable:** the team never asked basic access-control rules despite available owners and info; had to rewrite multiple parts.
- **Valuable discovery:** a test version confirms learners want a more prominent "Resume learning" entry than expected; the team adjusts to meet the newly validated need.

Lean encourages **shortening the learning loop** so investment in a wrong hypothesis stays as small as possible, rather than expecting teams to predict everything before starting.

## 6. Partially done work: the invisible inventory of software development

In manufacturing, physical inventory is easy to see. In software, **work started but unfinished** is easily hidden behind code branches, "In Progress" tickets, waiting PRs, unverified designs, and unintegrated changes.

This is a form of **partially done work**, typically tied directly to **WIP (work in progress)**.

### Why can high WIP cause waste?

1. **Capital and effort locked up:** investment is tied up in pieces unable to generate value yet.
2. **More queues:** each stage receives work faster than it can process, increasing work item age.
3. **More context switching:** staff jump between stories, forgetting assumptions and spending ramp-up time.
4. **Higher integration risk:** many concurrent branches/changes coexist, raising conflicts and dependencies.
5. **Delayed feedback:** users cannot use it yet, so the team doesn't know if the build direction is right.
6. **Unstable forecasting:** most work sits "almost done," making it hard to tell when a real Increment will arrive.

### Example: "everyone is busy yet nothing is Done"

A team has six Developers. Each takes three stories at once, totaling **18 in-progress stories**. All stories depend on reviews, testing, or waiting APIs. At week's end, everyone reports high progress, yet only **two stories meet DoD**.

The fix is not necessarily demanding each person code faster. It may require:

- Reducing how many stories start simultaneously.
- Prioritizing finishing near-Done stories with cross-specialty help.
- Splitting big stories into **sufficiently small vertical slices**.
- Clarifying policies when a column hits its WIP limit.
- Bringing dependencies into the team's shared visibility.

### Not all WIP is bad

Any work requires an in-progress stage. **Limiting WIP** aims to balance starting capacity with finishing capacity, not forcing everyone to do strictly one thing at a time. Urgent work may need a separate policy; someone waiting on external conditions can assist another item while keeping blocked status transparent.

## 7. How do the four forms of waste amplify one another?

Consider this chain:

~~~mermaid
flowchart LR
    A["Open too many stories at once"] --> B["High WIP"]
    B --> C["PR / test queues build up"]
    C --> D["Waiting time rises"]
    D --> E["Workers switch to other tasks"]
    E --> F["Lost context, fragmented handoffs"]
    F --> G["Misunderstandings / integration bugs"]
    G --> H["Rework, retesting"]
    H --> B
    D --> I["Users get late feedback"]
    I --> J["Large changes discovered late"]
    J --> H
~~~

This is a **feedback loop that can arise** in organizations, not a law that high WIP guarantees defects. Yet it highlights a key point: **do not treat individual symptoms in isolation if the common cause is how work moves through the system**.

For example, adding reviewers while still opening twice as many stories may only shift the bottleneck to Verify. Speeding up coding while test environments constantly break may just increase changes waiting for integration without adding value.

### A useful Lean question

> "If we improve only one step, will the time from need to outcome actually shrink, or will the queue simply shift to the next step?"

This question leads to observing **the entire value stream**, rather than optimizing one local metric.

## 8. Drawing a Value Stream Map: finding where time goes and why

**Value Stream Mapping (VSM)** depicts the journey a requirement travels through activities, waiting points, and feedback to spot improvement opportunities. In software, a team can start with a simple diagram on a board instead of heavy tooling.

### 8.1. Define start and end points

First, agree on what is measured:

- From when an **idea is logged** until selected for execution?
- From when **Developers start a PBI** until the Increment meets DoD?
- From **Increment Done** until users gain access to the feature?
- From when users receive the capability until the team gets **value feedback**?

Each definition answers a different question. Do not mix measurement intervals and compare them as if identical.

To spot development waste, the next example uses the boundary **from starting work on a story to meeting DoD**, counted in working hours under the same convention.

### 8.2. Illustrative current-state map

~~~mermaid
flowchart LR
    A["Clarify requirements\n1 hr"] --> Q1["WAIT decision\n8 hrs"]
    Q1 --> B["Coding\n7 hrs"]
    B --> Q2["WAIT review\n16 hrs"]
    Q2 --> C["Review\n1.5 hrs"]
    C --> Q3["WAIT test\n8 hrs"]
    Q3 --> D["Testing\n2.5 hrs"]
    D --> E["Rework after defect\n3 hrs"]
    E --> Q4["WAIT retest\n8 hrs"]
    Q4 --> F["Retest\n1 hr"]
    F --> G["Meets DoD"]
~~~

All numbers in the diagram are **hypothetical learning values** for a story with a defect. Total direct active time:

\[
T_{\text{active}}=1+7+1.5+2.5+3+1=16\ \text{hours}
\]

Total waiting time:

\[
T_{\text{wait}}=8+16+8+8=40\ \text{hours}
\]

Total elapsed time from start to Done, under the same working-hours convention:

\[
T_{\text{elapsed}}=16+40=56\ \text{working hours}
\]

**Active-time flow efficiency** in this simple measurement:

\[
\frac{16}{56}\times100\%\approx28.6\%
\]

The number **28.6%** only means **about 28.6% of elapsed time in the illustrative sample was classified as active work**. It is **not** staff productivity, nor does it prove the remaining 71.4% can be completely eliminated. The 3-hour rework step is counted as **active** even though it may be preventable wasted effort.

### 8.3. Why observe reality?

Looking only at start and Done dates, the team sees 56 hours without seeing 40 hours sat in queues. Asking Developers "how many hours did you code?" reveals 7 hours and might lead to concluding coding is fast while ignoring slow delivery.

**A good value map must surface both activities and waiting times**, along with team/role boundaries and necessary working conditions.

### 8.4. Future-state map is not a promise made by erasing wait boxes

Suppose the team proposes:

- Clarifying business examples early to cut decision waits.
- Limiting WIP in Review and using paired reviews for risky changes.
- Preparing an automated test environment.
- Running automated tests with CI to catch bugs before moving to QA.

Draw a **future-state map** and state a **hypothesis** on which times could shrink. After testing, re-measure to verify rather than treating the new numbers on the diagram as achieved results.

## 9. Essential metrics for identifying waste

A team does not need to measure everything. Pick a few metrics that help solve a concrete bottleneck.

| Metric | Practical definition | Helps detect | Watch out for |
| --- | --- | --- | --- |
| **Lead time** | Time from when a request is logged/accepted to completion, per team policy. | Responsiveness to needs from the request perspective. | Must clarify start/end points. |
| **Cycle time** | Time from starting execution to completion. | Where work waits and how long it takes to reach Done. | Do not equate with coding hours. |
| **Throughput** | Number of items completed in a time period. | System completion capacity by work type. | Splitting more small tickets does not add value by itself. |
| **WIP** | Number of items started but not yet Done. | Work-in-progress inventory and queue risk. | Requires consistent start and Done boundaries. |
| **Work item age** | How long an open item has been active since starting. | Work at risk of stalling long. | Large/hard items need context; never punish individuals. |
| **Blocked time** | Time an item cannot progress due to a specific condition. | Waiting on decisions, reviews, environments, dependencies. | Needs clear, honest blocked-marking policy. |
| **Rework effort/rate** | Effort or proportion of items needing fixes due to identified defects/misunderstandings. | Input feedback and integration quality. | Do not label every post-feedback change as a "defect." |
| **Flow efficiency** | Ratio of active work time to total elapsed time within a flow boundary. | Scale of waiting relative to processing time. | Classify active/wait consistently; do not infer personal productivity. |

### 9.1. Look at distributions, not just averages

If 9 stories finish in two days while one story drags on for 30 days, the average may hide typical experience and backlog risk. Teams should examine **medians, percentiles, unusually aging items**, and different work types as needed.

A **service level expectation (SLE)** in Kanban can state a data-based expectation: "Based on historical data for similar work, 85% of items finish within 8 working days." SLE is a signal to monitor and assist aging items, **not an individual deadline**.

### 9.2. Little's Law helps understand WIP at the system level

In a relatively stable system with appropriate conditions:

\[
\overline{WIP}\approx \text{Average Throughput}\times\text{Average Cycle Time}
\]

For example, if there are on average **12 items in progress** and the system finishes **3 items per week**, the estimated average time within that flow boundary is:

\[
\text{Average Cycle Time}\approx\frac{12}{3}=4\ \text{weeks}
\]

This figure only illustrates a **system-level** relationship assuming consistent counting points, stability, and units. It **does not** allow concluding every story takes four weeks or every Developer must finish in that time. If the system is unstable or WIP rises continuously, applying simple division can mislead.

### 9.3. Waiting time and quality must be read together

Cutting cycle time from 10 days to 6 is a good signal **if Definition of Done and quality are not lowered**. If a team shortens time by skipping testing, rising production bugs can slow the overall value stream later.

Pair **flow metrics** with post-release defects, regressions, user feedback, and product outcomes.

## 10. Reading a Kanban board to spot queues

An illustrative flow board:

~~~text
Ready | Develop (WIP <= 3) | Review (WIP <= 2) | Verify (WIP <= 2) | Done
      |                    |                   |                   |
      |  A - in progress   | D - 4 days        | F - env wait      | H
      |  B - in progress   | E - 3 days        | G - testing       | I
      |  C - in progress   |                   |                   |
~~~

The WIP limits and item ages on the board are only **examples**, not universal recommended thresholds.

### Questions the team should ask

- Is Review constantly hitting its WIP limit while Develop still wants to open new stories?
- Are items D/E waiting due to lack of reviewers, oversized PRs, or unclear criteria?
- Does item F waiting for an environment have an owner and expected resolution time?
- Can Developers help with reviews/testing or slice changes smaller to finish first?
- Are there work types (urgent incidents, security, releases) needing distinct priority policies?

### Useful flow policies

1. **Clearly define "Ready," "Develop," "Review," "Verify," and "Done."**
2. **Limit WIP where appropriate**, adjusting based on data and actual capacity.
3. **Blocked policy:** record reason, discovery time, owner/support mechanism; do not hide blocked items.
4. **Pull work based on available capacity:** prioritize finishing near-Done work before opening more.
5. **Inspect work item age:** check items getting too old rather than waiting until overdue.
6. **Improve policies regularly:** a WIP rule is not an immutable number.

A helpful practical saying: **"Stop starting, start finishing."** It is a reminder about priority, not a rigid command ignoring incidents or operational duties.

## 11. Reducing waste by vertical slicing and shrinking batch size

One cause of many handoffs and high WIP is splitting work by **technical layer**:

- Finish all database work.
- Finish all backend work.
- Finish all frontend work.
- Integration test last.

Each layer may be "done" separately while users still cannot complete a task. When put together, changing requirements or integration defects cause major rework.

**Vertical slicing** picks one small end-to-end behavior: UI/action → business rules → data → proper feedback and tests, to the degree needed for that behavior.

### Example: "Resume learning" on an online learning platform

**Oversized story:** "Remember progress across all lesson types on all devices, work offline, suggest next lessons, and report to instructors."

It can be split into slices:

| Slice | End-to-end result users get | What can be verified |
| --- | --- | --- |
| **V1 – One authorized video, online** | Learner reopens video at saved position. | Save/read accurate for account and video, errors reported, proper authorization. |
| **V2 – Entry point to active lesson** | Learner quickly finds in-progress lesson from home page. | Accurate navigation, real data, clear state when no lesson in progress. |
| **V3 – Multiple devices** | Learner switches devices and resumes at appropriate spot. | Sync and conflict scenarios handled per rules. |
| **V4 – Offline if need validated** | Learner can continue under supported offline mode. | Local storage, safe sync, and error feedback upon reconnecting. |

Each slice **must genuinely work end-to-end within its announced scope**, not just build mock APIs or static screens. Database, API, UI, and test tasks live inside the slice; Done means integrated and meeting DoD.

### Why can small slices reduce waste?

- Fewer handoffs before achieving a complete result.
- Smaller PRs/changes, easier to review and test.
- Dependencies surface early in a narrow scope.
- Users can try V1 before the team builds V3/V4.
- When feedback arrives, the part needing revision is smaller than an entire completed large feature.

**Note:** reducing scope does not allow dropping mandatory quality conditions. If the feature saves account progress, **authorization cannot be deferred to a later slice** just to get V1 "Done fast."

## 12. Connecting Lean with Scrum, Kanban, and XP

Lean, Scrum, Kanban, and XP can complement one another. They should not be viewed as interchangeable synonyms or an all-or-nothing mandatory toolkit.

### 12.1. Scrum: usable Increments and inspect/adapt cadence

In Scrum:

- **Product Owner** is accountable for the Product Goal and ordering the Product Backlog by value.
- **Developers** create the Sprint Backlog, adapt their plan daily, and create an Increment meeting the Definition of Done.
- **Scrum Master** supports the Scrum Team's effectiveness, helps get impediments removed, and facilitates collaboration improvements.
- **Sprint Goal** creates a shared objective helping the team decide what to finish first.
- **Sprint Review** inspects results and feedback to adapt the Product Backlog.
- **Sprint Retrospective** helps the team review quality and collaboration and try improvements.

If a Sprint ends with 14 open PBIs yet only one Done Increment, the team needs to examine WIP, slicing, dependencies, and DoD. Increasing logged story points should not be used as a substitute solution.

**A Done Increment can be delivered before the Sprint ends; Sprint Review is not a default release gate.** Reducing release wait time can shorten feedback loops, provided releasing is appropriate and safe.

### 12.2. Kanban: visualizing flow and limiting work in progress

Kanban helps teams:

- Visualize steps and queues.
- Establish explicit policies (including WIP).
- Observe flow metrics and work item age.
- Manage flow based on completion capacity.
- Improve ways of working through experiments.

A Scrum Team can apply Kanban techniques to improve flow within a Sprint; a team using Kanban can maintain product goals and an appropriate review cadence without having to mimic every Scrum event.

### 12.3. XP: reducing rework with early-feedback engineering

**Extreme Programming (XP)** practices help reduce late defect discovery:

- **TDD/automated testing:** specifies expected behavior and reruns upon changes.
- **Continuous Integration:** integrates frequently to catch conflicts early.
- **Refactoring:** keeps design easy to modify when adding new slices.
- **Pair Programming:** increases context sharing, reducing single-person information bottlenecks where appropriate.
- **Simple Design:** avoids building suites of unvalidated capabilities ahead of time.
- **Collective ownership** in suitable contexts: avoids waiting on one single individual for every change, while preserving necessary specialist controls.

Good engineering alone does not remove all waste; if contract approval takes a month, good CI still needs governance collaboration to shrink that wait.

## 13. End-to-end case study: from "Resume learning" idea to real results

An Agile team is building the ability for learners to **reopen a video at the paused position**. The team observes a story from start to meeting DoD:

| Step | Initial state | Waste signs |
| --- | --- | --- |
| Business clarification | Developers started yet still await rule on when to save progress. | Waiting due to late clarification. |
| API design | Backend relies on assumptions not checked with frontend/QA. | Handoff and lost context. |
| Coding | Three other stories open simultaneously; worker switches back and forth. | High WIP, context switching. |
| Review | Large PR sits waiting for a designated specialist. | Waiting and single-person dependency. |
| Testing | Discovered missing case of another account reading progress. | Rework from missing authorization criteria early. |
| Release prep | Increment is Done yet waits for a meeting with no mandatory release control. | Potentially unnecessary waiting. |

### 13.1. Find causes instead of blaming

Ask with an attitude of understanding the system:

- Why weren't progress-saving rules clarified before coding?
- Why does only one reviewer know the changed area?
- Why did QA only see the story once coding was done?
- What caused a Developer to hold three stories at once?
- Could DoD and acceptance criteria have caught missing authorization earlier?
- Why is a release meeting needed? Is it a real obligation or just habit?

Do not assume individuals lack responsibility. The problem may lie in **flow policies, specialty structure, decision-making, and quality controls**.

### 13.2. Designing improved ways of working

The team can try:

1. During refinement, PO and Developers align on story V1 with success/failure examples.
2. Split a slice small enough to finish end-to-end within one work rhythm.
3. Limit WIP in Develop and Review, prioritizing items near Done.
4. Use short reviews or pairing for high-risk access-control areas.
5. Run unit, API, and integration test cases in the pipeline.
6. Maintain full DoD; if new risk surfaces, notify early.
7. Once Increment is Done and release-ready, roll out controlled access without waiting on unnecessary events.
8. Gather learner feedback and update the Product Backlog based on real value.

### 13.3. Example acceptance criteria preventing rework

~~~gherkin
Feature: Resume watching video from saved position

Scenario: Learner has saved progress
  Given the learner is logged in and authorized to view "Lesson A"
  And the system has saved position 05:20 of the learner for "Lesson A"
  When the learner reopens "Lesson A"
  Then the video can resume at the saved position within the agreed tolerance

Scenario: No saved progress yet
  Given the learner is authorized to view "Lesson A"
  And no saved progress exists for the learner and "Lesson A"
  When the learner opens "Lesson A"
  Then the video starts at the beginning of the lesson
  And the UI does not falsely indicate progress was restored

Scenario: Unauthorized to read another person's progress
  Given an account is not permitted to view another learner's progress
  When that account requests the other learner's progress data
  Then the system denies access per policy
  And does not disclose private progress data

Scenario: Unable to save progress
  Given the learner is watching an authorized video
  And the progress-saving action encounters an error
  When the app receives the failure response
  Then it does not display a false save-success message
  And the learner receives appropriate guidance to proceed
~~~

Acceptance criteria describe story scenarios. **Definition of Done** defines the completion quality standard of an Increment; testing and integration cannot be skipped merely because the examples above are written.

### 13.4. Measuring effectiveness after improvement

The team does not just ask "did ticket count rise?" but examines:

- Did review/testing wait time drop?
- Did cycle time to Done shrink under the same DoD policy?
- How did WIP and the age of in-progress items change?
- Did story reopenings or post-release bugs increase?
- Are learners actually resuming videos more easily?
- Which dependencies remain unresolved?

If cycle time drops while data risk rises, the improvement misses the goal. If learners do not use V1, the team should **revisit the value hypothesis** rather than simply building subsequent slices faster.

## 14. Improving a bottleneck: experimenting instead of major reorganization

Lean encourages small, observable improvements. The team can use the **Plan – Do – Check – Act (PDCA)** experimentation cycle:

- **Plan:** define the problem, hypothesis, and metrics.
- **Do:** test the change within a controllable scope.
- **Check:** read results and inspect side effects.
- **Act:** keep, adjust, or drop the experiment; record learnings.

### Example: reducing review wait time

**Problem:** PRs for a certain story type often wait long for review, even though coding time is low.

**Hypothesis:** "If we split PRs smaller and prioritize waiting PRs, time from review request to conclusion will drop without increasing post-release bugs."

**Suggested two-week trial or suitable sample:**

1. Predefine the **PR type** included in the trial.
2. Record time from "ready for review" to "review completed" before and during the trial.
3. When Review hits its WIP limit, the team prioritizes clearing the queue before opening much new work.
4. Split changes into smaller behaviors when safe to integrate.
5. Record escaped bugs, post-review rework, and perceived discussion quality.
6. After the trial, compare distributions and outliers, not just a single average.

**Do not pre-judge:** reviews might become faster while rework iterations increase. If so, investigate causes: PRs lacking context, lower input quality, or trial scope differing too much from prior data.

### Avoid "experiments with no stopping point"

A good experiment has a **review date/condition, accountable owner, hypothesis, and success criteria**. "We'll try to go faster from now on" is insufficient to create verifiable learning.

## 15. Distinguishing real waste from value-protecting activities

Lean is misunderstood when all non-coding time is called "waste."

| Activity | When can it cause waiting/waste? | Why may it still be necessary? |
| --- | --- | --- |
| **Automated and manual testing** | Aimless repetition, broken environments, delaying tests to cycle end. | Protects quality, data, and users; catches defects before release. |
| **Code review** | PRs sitting idle, excessive back-and-forth without clear criteria. | Shares knowledge, catches design flaws, improves maintainability. |
| **Security/compliance controls** | Duplicate approvals, routing files across layers with unclear purpose. | Safety, privacy, and legal obligations must be assured. |
| **Requirement clarification** | Repeated meetings without decisions; info not reaching who needs it. | Reduces misunderstanding and rework, aligns toward real needs. |
| **Refactoring** | Ad-hoc restructuring unrelated to needs or risks. | Keeps design modifiable, cuts long-term bugs/costs. |
| **Training and knowledge sharing** | Programs unaligned with real needs, knowledge unapplied. | Reduces single-person dependency, improves capability and collaboration. |
| **Rest, focus time** | Should never automatically be treated as waste. | Cognitive capacity and health are necessary for sustainable quality. |

The question is not "how do we delete this activity?" but **"which value/quality condition does it serve, and can today's way of doing it be simpler, faster, and more reliable?"**

### Optimize the whole system instead of pressuring individuals

If a system perpetually has a review queue, telling reviewers to "go twice as fast" can let bugs slip through and raise rework. Investigate incoming PR volume, PR size, review distribution policies, backup capacity, and criteria clarity.

Flow metrics are used to improve **the collaboration system**, not create leaderboards of who "waits most" or "fixes the most bugs" without examining work type and context.

## 16. Common mistakes when applying Lean

| Mistake | Why it harms | What to do instead |
| --- | --- | --- |
| **Counting all non-coding time as waste.** | Skips needed testing, design, discussion, and safety. | Classify activities by real value and constraints. |
| **Optimizing one part without checking end-to-end flow.** | Bottleneck shifts; users still get results late. | Use VSM and metrics up to Done/Released. |
| **Opening lots of work so everyone stays busy.** | High WIP, long queues, and context switching. | Limit WIP and prioritize finishing. |
| **Splitting UI, API, and database into independent "Done stories."** | No end-to-end behavior yet; integration piles up late. | Slice vertically with real DoD. |
| **Deleting all handoffs.** | May break independent controls, permissions, or specialty needs. | Cut lost context, automate, and engage early instead of dropping needed steps. |
| **Blaming when rework is discovered.** | Team hides bugs, cuts testing, reduces transparency. | Analyze root causes, fix upstream feedback and engineering. |
| **Treating all user-feedback changes as useless rework.** | Prevents learning and adaptation. | Distinguish valuable discovery from preventable errors due to vague specs or late integration. |
| **Measuring closed tickets instead of value.** | Fragmenting tickets inflates numbers while users still get nothing usable. | Pair flow metrics, DoD, and outcomes. |
| **Cutting cycle time by altering the definition of Done.** | Metrics look better while bugs and operational costs climb. | Keep Done standards consistent; disclose measurement changes. |
| **Enforcing rigid WIP limits ignoring urgent work.** | Backfires during incidents or control obligations. | Define explicit exception policies and assess impact. |
| **Running improvements without reviewing results.** | Unknown whether change helped or created new issues. | Have hypotheses, metrics, and Check/Act timing. |
| **Using flow efficiency as an individual KPI.** | Incentivizes gaming active/wait data and hiding bottlenecks. | Measure at system level; use to inquire and improve. |

## 17. Exercise: finding waste in a Sprint

A Scrum Team is building a **consultation booking app**. The Sprint Goal is: "Users can book a valid slot and receive a clear confirmation without double-booking." The team includes Developers with frontend, backend, testing, and operations expertise.

During the first week:

- Five different stories are started in parallel.
- The "no double-booking" requirement lacks examples for two people confirming simultaneously.
- Frontend develops UI against a mock API; backend designs the API on separate assumptions.
- During integration, field names and error statuses mismatch.
- Two PRs wait three days for review because only one person is permitted to approve.
- The test environment lacks data permissions, waiting two more days.
- While waiting, the team opens two more new stories.
- By week's end, many tasks are marked "90%," yet no booking flow meets DoD.

### Tasks

1. **Classify:** Find at least two examples each for waiting, handoffs, rework, and partially done work. One situation may belong to multiple categories.
2. **Define the goal:** Write a minimal end-to-end behavior that creates value and can be demoed.
3. **Prevent rework:** Write three acceptance criteria, including two people booking the same time slot and an unauthorized user case.
4. **Draw VSM:** Pick one story and list steps, working time / waiting time. State the start point and Done.
5. **Choose improvements:** If allowed to try only two changes next Sprint, what do you choose? Which metrics should reflect the outcome?
6. **Constraints:** Point out steps that must not be skipped even if the team wants to finish fast, and explain why.
7. **Data:** If cycle time drops yet post-release double-booking errors rise, what would you conclude?
8. **Root-cause analysis:** Write three system-oriented "why" questions without blaming individuals.

### Reference solution guide

**Waiting:** PRs waiting for reviewer; test environment waiting for permissions; Developers possibly still waiting on clarification of no-double-booking rules. **Handoffs:** frontend/backend using mismatched assumptions; testing receiving info too late; reliance on a single reviewer. **Rework:** fixing API communication contracts; fixing error statuses; potentially adding concurrency control once rules are discovered late. **Partially done work:** five plus two more stories open together; many "90%" tasks with no Increment meeting DoD.

**Suggested vertical slice:** "An authorized user can view open slots, book one appointment, and receive an accurate confirmation, while the system prevents two bookings in the same slot when disallowed." This is end-to-end behavior, not just a database or frontend task.

**Illustrative acceptance criteria:**

~~~gherkin
Feature: Valid consultation booking

Scenario: Time slot is available
  Given the user is logged in and authorized to book
  And the chosen slot still has capacity at confirmation time
  When the user confirms the booking
  Then the system records exactly one valid booking
  And displays a confirmation consistent with saved data

Scenario: Two competing requests for the same slot
  Given a slot allows only one appointment
  And two authorized users confirm that same slot
  When the system processes near-concurrent requests
  Then only one request succeeds in claiming the slot
  And the other request receives notice that the slot is no longer available

Scenario: Unauthorized user
  Given a user is not authorized to book for the selected resource
  When the user submits a booking request
  Then the system rejects per policy
  And records no unauthorized appointment
~~~

**Two improvement experiments:** (1) early refinement with business examples involving frontend/backend/QA and vertical slicing; (2) reduce WIP and use paired reviews / backup reviewers when Review fills up. Measure review wait time, cycle time, work item age, revisions from misunderstanding, and post-release bugs.

**Must not skip:** correctness testing for concurrency handling, access-permission checks, real integration, and mandatory quality conditions. If scope must shrink, drop advanced filters or UI customizations first, **never compromise appointment integrity**.

**Metric interpretation:** Falling cycle time with rising double-bookings signals the improvement traded away quality. Check whether DoD and testing were lowered; true waste reduction must look at **the whole system**, including user impact.

## 18. Self-check quiz

**Q1.** Two Developers are always busy, yet PRs wait three days for review. What waste could this be?

**Answer:** Waiting and partially done work inventory; possibly handoff waste if review context is lost. Observe the flow rather than inferring from individual busyness.

**Q2.** Should integration testing be skipped to cut cycle time when data-loss risk has not been addressed?

**Answer:** No. Testing is a necessary quality-protecting activity. Reduce test waiting time and automate appropriately; do not drop mandatory controls.

**Q3.** A team has 20 tickets In Progress and zero Done. How to improve?

**Answer:** Examine WIP, bottlenecks, and dependencies; prioritize finishing a valuable slice, limit new work, and collaborate to clear queues. Do not assume everyone must code faster.

**Q4.** Is every handoff between security specialists and Developers waste?

**Answer:** No. Transfers or specialist controls can be necessary; waste lies in waiting, lost context, and unnecessary loops. Engage specialists early and clarify criteria.

**Q5.** Why does 16 active hours out of 56 total hours not mean Developers are only 28.6% productive?

**Answer:** That is the ratio of active time within one item's flow, including queues between stages; it does not measure individual effort or effectiveness. Furthermore, some active work may be rework.

**Q6.** If a story changes after the team tests with users and understands the need better, is that always wasteful rework?

**Answer:** No. Feedback creates valuable learning; distinguish reasonable adaptive changes from preventable mistakes caused by vague requirements or late integration.

**Q7.** What does a Kanban WIP limit do?

**Answer:** Helps manage work in progress, exposes bottlenecks, and encourages finishing before pulling more work; limits should fit context and include exception policies.

**Q8.** Why should Lean success not be measured solely by closed ticket count?

**Answer:** Ticket count can rise via over-splitting or lowering DoD while users receive no value. Inspect flow time, quality, and product outcomes.

**Q9.** What should a useful VSM map show?

**Answer:** Start-to-end boundaries, processing steps, waiting points, involved people/teams, active time and elapsed time, blocking causes, and learning opportunities.

**Q10.** After two weeks trying to cut review time, cycle time did not improve. Can we conclude the experiment was completely useless?

**Answer:** Insufficient basis. Queues may have shifted to Verify, work types changed, sample was small, or the change did not hit the biggest bottleneck. Read the data and adjust the hypothesis.

## 19. Team checklist for identifying waste

Use these questions when looking at the work board or in a Retrospective. Not all need answering at once.

### Waiting

- [ ] Do we know which stories are blocked and why?
- [ ] Do specific review/testing/approval steps regularly build long queues?
- [ ] Are owners or mechanisms for resolving dependencies clear?
- [ ] Does the team prioritize finishing near-Done items before pulling new work?

### Handoffs

- [ ] Do recipients have enough context, behavior examples, and completion criteria?
- [ ] Do frontend, backend, testing, and operations talk early when needed?
- [ ] Are there intermediate handoff steps that only relay messages without adding value?
- [ ] Are mandatory controls designed smoothly so they aren't bypassed?

### Rework

- [ ] Are common bugs detected too late?
- [ ] Do acceptance criteria cover correctness conditions and critical errors?
- [ ] Does the team integrate, run tests, and gather feedback early enough?
- [ ] Are changes from valuable learning distinguished from fixes for preventable mistakes?

### Partially done work

- [ ] Are too many stories In Progress simultaneously?
- [ ] Are there long-lived PRs or unintegrated branches?
- [ ] Are WIP, work item age, and pull policies observed?
- [ ] Does the team regularly demo Increments meeting DoD?

**Success criterion for the checklist:** Not checking every box at all costs, but identifying **one high-impact bottleneck, one improvement experiment, and how to verify results**.

## 20. Key takeaways

- **Lean optimizes the value stream, not individual busyness.** Look from need through usable software behavior and subsequent feedback.
- **Waiting** is work sitting idle due to queues, dependencies, decisions, or environments; reduce it by surfacing blocked work, managing WIP, and addressing bottlenecks.
- **Handoffs cause waste** when context is lost and repeated questioning loops occur; reduce via early collaboration, clear criteria, and end-to-end vertical slices while keeping necessary controls.
- **Rework** often rises when requirements are vague, integration is late, and testing is pushed to the end; reduce via business examples, early feedback, CI, TDD, and DoD.
- **Partially done work** is invisible inventory: many in-progress changes not yet creating value. Limiting WIP and **finishing before starting more** shrink queues.
- **The four wastes can create a self-reinforcing loop.** Fixing one step without seeing the whole system easily shifts bottlenecks elsewhere.
- **Value Stream Mapping** reveals active time, waiting time, and lost-context points. Flow efficiency is a flow metric, not an individual KPI.
- **Cycle time, throughput, WIP, work item age, and blocked time** must be defined consistently and read alongside quality and user feedback.
- **Scrum, Kanban, and XP** can support Lean: goals and Increments, flow/WIP policies, early integration and testing techniques.
- **Small, hypothesis-driven, measured improvements** are more reliable than sweeping process changes based on gut feel.
- **Do not treat quality, security, discussion, or rest as waste by default.** Delivery systems must be safe and sustainable.

When looking at a waiting story, a Lean team does not just ask **"Who slowed down?"** but **"Where is work blocked, why, and how can we get value to users sooner while preserving quality?"** That shift in perspective helps Agile deliver software incrementally, gather early feedback, and improve continuously.

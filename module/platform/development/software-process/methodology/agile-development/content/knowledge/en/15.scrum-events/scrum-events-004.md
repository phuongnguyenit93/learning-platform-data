# Daily Scrum and Developers' Plan Adaptation

## Learning Objectives

After this lesson, you can:

- State accurately the **purpose, participants, and 15-minute timebox** of the Daily Scrum according to the *2020 Scrum Guide*.
- Distinguish **inspecting progress toward the Sprint Goal** from taking turns reporting yesterday's work to a manager.
- Explain why **Developers** create, own, and adapt the **Sprint Backlog** throughout the Sprint rather than waiting for the Scrum Master to assign tasks.
- Use running software, item status, dependencies, impediments, and workflow metrics to decide **the most important next step**.
- Run a concise Daily Scrum that leads to action: coordinating, helping one another, clarifying scope, and taking deep problem-solving offline after the event.
- Apply these principles in an online learning platform team scenario and recognize mistakes such as status meetings, cosmetic board updates, or arbitrarily changing the Sprint Goal.

## 1. Daily Scrum Is Not a Task Roll-Call

A team developing an online learning platform has the Sprint Goal:

> **Learners enrolled in the introductory Java course can open the first lesson with accurate access permissions.**

Every day, the team needs to know whether they are **closer to achieving the goal** and **how they need to adjust collaboration**. That is the central question of the Daily Scrum.

Suppose three people say:

- "Yesterday I wrote the API; today I will keep writing it."
- "Yesterday I built the UI; today I am still building it."
- "Yesterday I tested; today I am continuing testing."

Those statements might be completely true, yet the team still **does not know** whether the UI connects to the API, whether access control works, which bug is blocking the goal, and who will solve it together.

Now shift to outcome-oriented statements:

- "Enrollment works, but learners are not yet granted access to open the first lesson. The Sprint Goal is blocked at that step."
- "The API now returns permission status, yet the UI still uses the old contract. We need to pair on integration before starting the certificate screen."
- "I can help test authorization as soon as integration is ready. That matters more than starting a new story."

The difference is not more polished wording; it is the **decisions the team can make after the conversation**.

According to the *2020 Scrum Guide*, the purpose of the **Daily Scrum** is **to inspect progress toward the Sprint Goal and adapt the Sprint Backlog as necessary, adjusting the upcoming planned work**.

> **Core question:** "Given what we know today, how should Developers coordinate and adapt the plan to maximize the chance of achieving the Sprint Goal at the committed quality?"

## 2. How Does the Scrum Guide Define the Daily Scrum?

| Aspect | Rule in the 2020 Scrum Guide | Practical interpretation |
| --- | --- | --- |
| **Purpose** | Inspect progress toward the **Sprint Goal** and adapt the **Sprint Backlog** as necessary. | Find the next helpful decision for the shared goal. |
| **Duration** | **15-minute** event. | Keep discussion focused; deep investigation happens afterward. |
| **Primary participants** | The Daily Scrum is an event **for the Developers** of the Scrum Team. | Developers inspect, decide how to collaborate, and update their plan. |
| **Cadence** | Held at the same time and place on **every working day of the Sprint** to reduce complexity. | For remote teams, "place" can be a consistent online meeting room. |
| **Structure** | **Developers select the structure and techniques**, as long as it focuses on progress toward the Sprint Goal and produces an actionable plan for the next day. | No requirement to go round-robin by person or use three fixed questions. |
| **Product Owner and Scrum Master** | If actively **working on items in the Sprint Backlog**, they participate as Developers. | Do not by default turn the Daily Scrum into a status report to these two roles. |
| **Other talks during the day** | The Daily Scrum **is not the only time** Developers are allowed to adjust their plan. | Developers can coordinate, analyze, and replan details whenever needed. |

**Two misconceptions to avoid:**

1. The Scrum Guide **does not require** everyone to answer "What did I do yesterday, what will I do today, what is blocking me?". A team may use that format if it genuinely helps inspect the Sprint Goal, not as a mandatory ritual.
2. The Scrum Guide **does not require** the Scrum Master to chair, call names, or assign tasks. Developers own the purpose and conduct of the Daily Scrum. The Scrum Master helps ensure Scrum is understood and applied effectively.

### 2.1. Who Are the Developers?

In Scrum, **Developers** are the people in the Scrum Team committed to creating any aspect of a **usable Increment** each Sprint. Not only coders: testers, UX designers, analysts, data specialists, or operations engineers can be Developers if they contribute to creating the Increment.

A multidisciplinary team shares one common Sprint Goal. The Daily Scrum should not split into separate "frontend report," "backend report," and "QA report" silos if that obscures the end-to-end outcome.

### 2.2. Using the Daily Scrum for Inspection and Adaptation

The Daily Scrum puts Scrum's three empirical pillars into practice:

- **Transparency:** work, risks, dependencies, and goal status are made visible.
- **Inspection:** Developers look at working software, the Sprint Backlog, and actual occurrences rather than relying on a feeling that "things look fine."
- **Adaptation:** update the plan, focus effort on bottlenecks, consult owners, or negotiate scope when needed.

A Daily Scrum falls short if the team sees a problem yet leaves **without a decision, action, or owner** after talking.

## 3. Three Things Developers Should Inspect Together

An effective Daily Scrum usually brings together **the Sprint Goal, the Sprint Backlog, and evidence from the actual product and work**.

### 3.1. Sprint Goal — The Shared Destination

The **Sprint Goal** is the commitment tied to the Sprint Backlog, keeping the Scrum Team focused on a single objective for the Sprint. It provides **direction and flexibility**: the team can negotiate execution details while pulling toward that outcome.

Compare:

| Description | Limitation or strength |
| --- | --- |
| "Complete 10 user stories and 40 story points." | Output-count heavy; fails to clarify why the Sprint creates value. |
| "Learners enrolled in a free course can open the first lesson validly." | A behavioral goal that can be demonstrated and verified. |
| "Finish three backend APIs." | May be necessary work, yet does not guarantee the learner journey works. |

Not every Sprint Goal must move a business metric inside one Sprint. Still, the team needs to know **the success conditions** and what software behavior will prove the goal is advancing.

### 3.2. Sprint Backlog — Developers' Living Plan

According to the Scrum Guide, the **Sprint Backlog** comprises:

1. **Sprint Goal** — why the work is valuable.
2. **Selected Product Backlog Items for the Sprint** — what is being built.
3. **Actionable plan for delivering the Increment** — how it is done.

The Sprint Backlog is a **plan by and for the Developers**. It is updated during the Sprint as the team learns more. Its detail should be enough for Developers to inspect progress in the Daily Scrum; it is not a fixed plan handed down from outside and forbidden to edit.

Example:

```text
Sprint Goal: Enrolled learners can open the first lesson with proper permissions.

Sprint Backlog:
  [In Progress] Grant course access after enrollment
    - Check enrollment status
    - Complete permission-granting API
    - Test wrong-account login scenario
  [In Progress] "Start Learning" UI
    - Integrate API response
  [Ready to Verify] Open first lesson
    - Test enrollment → open-lesson flow
  [Not Started] Improve on-screen guidance text
```

If this morning reveals the API returns a different shape than expected, Developers can **update the integration plan immediately**. There is no reason to keep an outdated task just because it was written in Sprint Planning.

### 3.3. Actual Evidence — Not Just Card Colors

Signals to inspect before or during the Daily Scrum:

- A **working path** in the integration environment, e.g. "enroll → grant access → open lesson."
- Whether relevant automated or manual tests are passing or failing.
- Which items are **blocked**, waiting on someone, or sitting unfinished too long.
- Whether excessive **WIP** is causing the team to open new work without finishing anything.
- Which dependencies threaten the Sprint Goal.
- Whether a business rule change needs clarification from the Product Owner so Developers can proceed.

Boards, charts, and metrics help **make phenomena visible**; they cannot replace stating clearly what is stopping the team from creating a usable Increment.

## 4. The Classic Three Questions: Optional, Not Mandatory

A well-known way to run a Daily Scrum:

1. What did I do yesterday?
2. What do I plan to do today?
3. What impediments are blocking me?

This can be **a conversation starter**, yet it is not a mandatory structure in the 2020 Scrum Guide. When the three questions merely make each person report solo activities, the team needs to change how it frames questions.

| Asking about individual progress | Asking about the Sprint Goal and shared work |
| --- | --- |
| "How many tasks did you close yesterday?" | "Which part of the user flow is running? What is still missing from the goal?" |
| "Who is coding what today?" | "Which slice is closest to Done and who can help finish it?" |
| "Who is behind schedule?" | "Which item is blocked, where is the dependency, and what is the next unblocking step?" |
| "Why isn't the story green yet?" | "Which acceptance criteria or DoD items are still unmet?" |
| "Did everyone log enough hours?" | "What must change in today's plan to raise our odds of meeting the Sprint Goal?" |

Developers can use one, three, or more questions; they can walk the board item by item or trace a user journey. **The criterion** is whether the conversation yields an actionable plan and better coordination.

## 5. A Goal-Oriented 15-Minute Facilitation Option

Below is an **optional template** for a software development team. It is not a mandatory Scrum formula:

| Illustrative window | Focus | Decision / outcome needed |
| --- | --- | --- |
| **0–2 min** | Recall the Sprint Goal and inspect what became usable software since yesterday. | Shared understanding of progress. |
| **2–7 min** | Inspect items closest to Done and items waiting for testing/integration. | Pick what to finish first and who can cross-support. |
| **7–12 min** | Surface impediments, dependencies, and new changes affecting the goal. | Agree on unblocking actions and who coordinates. |
| **12–15 min** | Adapt today's plan, update the Sprint Backlog if needed, schedule follow-up talks. | A concrete plan, not just a status briefing. |

There is no need to spend time polling every member sequentially if they have nothing affecting shared progress. However, create space so anyone spotting a risk can **raise it promptly**, even outside their primary task.

### 5.1. Go Only as Deep as Needed to Decide

Suppose Developers discover a course-access bug that only happens when learners switch accounts. Root-cause investigation may take 45 minutes of reading logs and reproducing. Trying to debug the entire issue inside the Daily Scrum drags the event out and pulls uninvolved teammates into unnecessary details.

A better approach:

- During Daily Scrum: confirm **the bug blocks the Sprint Goal**, its severity, and who will pair on it.
- Right after Daily Scrum: the two or three relevant people inspect logs, test hypotheses, fix code, and run tests.
- Once results are known: **update the Sprint Backlog and share key findings** with the team without waiting for tomorrow's Daily Scrum.

The Daily Scrum **does not forbid** deep technical discussion by Developers; it separates a brief inspection/planning sync from **actual problem-solving work**.

## 6. End-to-End Example: An Online Learning Platform Sprint

### 6.1. Context and Sprint Goal

A Scrum Team building a Java learning platform has:

- A Product Owner accountable for value and Product Backlog ordering.
- A Scrum Master supporting the Scrum Team's effectiveness.
- Developers with backend, frontend, UX, and testing/integration skills.

**Sprint Goal**:

> "Learners enrolled in a free course can open the first lesson with valid access permissions."

Selected Product Backlog Items:

| ID | Item | Role toward Sprint Goal | Example starting status |
| --- | --- | --- | --- |
| **S1** | Record valid enrollment status | Must know whether learner is entitled. | Meets completion criteria. |
| **S2** | Grant and verify lesson access based on enrollment | Protects access and data. | In implementation. |
| **S3** | "Start Learning" button and first-lesson navigation | Lets learners use the flow. | In implementation. |
| **S4** | End-to-end tests from enrollment to first lesson | Proves flow meets quality. | Waiting for integration. |
| **S5** | Polish success notification screen | Helpful, not the primary bottleneck. | Not started. |

**Note:** These statuses are **for the example**. An item only counts as "Done" when it meets the product's Definition of Done, not when someone says "coding is finished."

### 6.2. The Daily Scrum: Catching What Matters More Than Opening a New Task

On Wednesday morning, Developers observe:

- S1 is finished.
- S2 has a bug: an enrolled learner still gets "access denied."
- S3 renders the button, yet fails to call the permission API because the response payload differs from the discussed contract.
- S4 cannot run full-flow tests yet.
- Nobody has started S5.

An ineffective Daily Scrum might end with:

> "Backend fixes S2; frontend continues S3; QA has nothing to test yet; everyone keep going as planned."

That is not factually wrong, yet **changes nothing in how people collaborate on the dependency**. Participants will likely keep working in silos.

A more useful conversation:

**Integration-focused Developer:** "The Sprint Goal depends on opening the lesson with right permissions; right now the API and UI do not connect into a working flow."

**Backend Developer:** "I pinpointed one case where access is denied after enrollment. Need to pair with QA to reproduce in integration."

**Frontend Developer:** "I can pair to confirm the API contract, then update the integration code. No need for me to start S5 yet."

**QA-focused Developer:** "I will prepare data for two accounts — enrolled and unenrolled — and verify permissions as soon as the S2 fix lands."

**Team agrees:** "Today we swarm on finishing S2 and connecting S3–S4. S5 waits; right after this event we have a technical session on the permission bug."

**Result:** the team knows not just "who is doing what," but **the new order and collaboration plan** driven by Sprint Goal risk.

### 6.3. Plan Before and After the Daily Scrum

| Factor | Plan before conversation | Plan after inspection |
| --- | --- | --- |
| Work priority | S2, S3, and possibly start S5 in parallel. | Focus on S2 then integrate S3–S4; S5 waits. |
| Collaboration | Each specialty works alone. | Backend + QA reproduce bug; frontend + backend verify API contract. |
| Verification | Wait until end of week for full-flow tests. | Run thin-slice permission tests immediately on integration. |
| Impediment | "API broken" without clear pairing. | Clear action, owners, and same-day check-in point. |
| Sprint Goal | Feasibility unclear. | Risk identified with a mitigation plan. |

Developers **update the Sprint Backlog** to reflect the new approach. Such a change does not alter the Sprint Goal; it is **adapting the plan to serve the Sprint Goal**.

### 6.4. Behavior to Verify After Integration

Business examples help ensure shared understanding:

```gherkin
Feature: First-lesson access after enrollment

  Scenario: Enrolled learner is allowed to open the lesson
    Given Lan is logged in
    And Lan has a valid enrollment in "Introductory Java"
    When Lan opens the first lesson of that course
    Then the system allows Lan to view the lesson content

  Scenario: Unenrolled learner is denied access
    Given Nam is logged in
    And Nam is not enrolled in "Introductory Java"
    When Nam requests to open a lesson restricted to enrolled learners
    Then the system denies access to the lesson content
    And Nam sees no data restricted to enrolled learners
```

Examples feed into **appropriate tests** and are checked against real access-control rules. They help the team verify **what "right" means**, rather than marking a story Done the moment a button appears in the UI.

## 7. Updating the Sprint Backlog: How to Adapt the Plan

The Sprint Backlog is a Scrum artifact, while its **representation** can be a physical board, digital board, or another tool. What matters is that it stays transparent and reflects Developers' real work.

### 7.1. When Does the Plan Need Adjustment?

One or more situations may require changing the plan:

1. **New technical information:** an API contract differs from expectations or sync handling needs an extra case.
2. **An impediment emerges:** missing environment access, missing test data, or external service dependency.
3. **Work in progress stalls:** the team needs to swarm on finishing an item before pulling new work.
4. **An item's scope clarifies:** implementation approach or task count changes, provided the Sprint Goal is not endangered.
5. **An early result lands:** Developers choose how to continue building Increments toward the Sprint Goal.
6. **A quality defect surfaces:** must be fixed and verified before considering the item Done.

### 7.2. What Can Change?

| Component | Accountability and boundary |
| --- | --- |
| **Execution approach / tasks / technical order** | **Developers** self-organize and adjust; no Scrum Master task assignment needed. |
| **Collaboration and mutual support** | Developers decide on pairing, knowledge sharing, limiting parallel work, and clearing bottlenecks. |
| **Scope details of items in progress** | Clarified and negotiated with the **Product Owner** as understanding grows, provided the Sprint Goal is not endangered. |
| **Product Backlog ordering** | Accountable to the Product Owner, in conversation with the Scrum Team and stakeholders. |
| **Sprint Goal** | Cannot be changed arbitrarily mid-Sprint; no changes that endanger the goal. If the goal becomes obsolete, the **Product Owner** has authority to cancel the Sprint per the Scrum Guide. |
| **Quality standards** | **Quality does not decrease** to preserve progress metrics. An Increment only counts when it meets the DoD. |

These distinctions separate **adapting the plan** from **changing product goals or breaking quality constraints**. Engage the proper accountability whenever a decision goes beyond Developers' self-management boundary.

### 7.3. Keeping the Sprint Backlog Just Clear Enough

There is no need to log every minute of each person's work. Record what helps the team:

- Know **what is working** in the value flow.
- Know **what still misses the DoD**.
- Spot **blocked items and who or what they depend on**.
- See **the next priority sequence** and key plan changes.
- Self-adapt work during the Sprint when new information arrives.

A Sprint Backlog that merely shifts card columns to look tidy without reflecting real software and risks **reduces transparency**.

## 8. When Is Negotiation with the Product Owner Needed?

The Daily Scrum is an event for Developers, yet that does not mean Developers unilaterally make unaligned trade-offs on **product value or business scope**.

**Example:** while building "Start Learning," the team discovers two learner types: free-course learners and paid-course learners. The Sprint Goal only says "enrolled" learners open the first lesson. If access rules for paid courses are ambiguous, consult the Product Owner to confirm intent and scope.

Recommended approach:

1. Developers spot the case affecting the Sprint Goal.
2. Note **the unclear rule and options**: free courses only, paid courses too, or a clearly bounded value slice.
3. Negotiate with the Product Owner for scope that fits the goal and constraints.
4. Update the Sprint Backlog after deciding; keep the DoD for the chosen scope.
5. Verify actual behavior and present transparently at the Sprint Review.

Do not turn the Product Owner into an approver for every technical task. Conversely, do not rewrite billing rules, access permissions, or learning policies without an appropriate business decision.

### 8.1. A Stakeholder Brings a New Request Mid-Sprint

Suppose marketing wants a new certificate page built today. If it does not support the current Sprint Goal, Developers should not drop everything simply because a stakeholder asked them directly.

How to handle:

- Capture the request and rationale, and bring it to the Product Owner.
- Clarify **value, urgency, and opportunity cost**.
- If not urgent, update Product Backlog ordering for future planning.
- If it is a critical incident or mandatory obligation, respond per organizational policy and make Sprint impact transparent.
- If the Sprint Goal has become obsolete, the Product Owner weighs cancellation authority; never treat cancelling a Sprint as the default reaction to every change.

**Adaptation is not obeying every immediate change.** It is making decisions from new information while protecting the goal and quality.

## 9. Handling Impediments After the Daily Scrum

An **impediment** is anything slowing or blocking the Scrum Team from reaching its goal. Not every impediment requires the Scrum Master to "fix it for the team"; Developers can resolve many issues collaboratively themselves.

A brief tracking table:

| Impediment | Impact on Sprint Goal | Next step after Daily Scrum | Who coordinates? |
| --- | --- | --- | --- |
| Permission API returns wrong status. | Enrolled learners cannot open first lesson. | Reproduce and fix in integration environment. | Backend and QA Developers. |
| Staging environment lacks two test accounts. | Cannot verify allowed vs. denied scenarios. | Prepare test data and required permissions. | QA, operations, and data owner. |
| Access rule for paid courses unclear. | Risk of misinterpreting Sprint Goal scope. | Clarify with Product Owner; agree on verifiable slice. | Developers and Product Owner. |
| Integration test pipeline blocked by infra permissions. | Cannot confirm Increment quality. | Ask system admin for help; if prolonged, involve Scrum Master to clear org impediment. | Developers, ops, Scrum Master as needed. |

### 9.1. Who Needs to Do What?

- **Developers** take ownership of collaborating to build Increments, adapting the plan, resolving issues within their reach, and sharing needed information.
- **Scrum Master** is accountable for Scrum Team effectiveness, helping identify and remove impediments, especially organizational constraints hard for the team to solve alone.
- **Product Owner** clarifies value, Product Backlog ordering, and required scope decisions.
- **Outside parties** may assist with policy, access, operations, or expertise, without creating a task-dispatch channel that erodes Developers' self-management.

### 9.2. Do Not Wait Until Tomorrow's Daily Scrum

If a severe bug is found at 14:00, the team coordinates immediately according to priority and risk. Tomorrow morning's Daily Scrum **inspects the result and adapts further**; it is not the sole "gate" allowing Developers to talk or change their plan.

The Scrum Guide highlights that Developers often meet throughout the day for more detailed discussions to adapt or re-plan the rest of the Sprint's work. Coordination frequency should catch issues early without creating needless interruption.

## 10. Using Work Boards and Flow Metrics

A team may add **Kanban** practices to clarify workflow, such as visualizing states, **limiting WIP**, tracking work item age, cycle time, and bottlenecks.

These are **optional complementary techniques**; the Scrum Guide does not require the Daily Scrum to use a Kanban board with specific WIP limits.

### 10.1. Walk the Board by Work Item Instead of by Person

A helpful structure is **"walking the board"** from items closest to completion back toward new items:

```text
Not Started  →  In Progress  →  In Verification  →  Done (meets DoD)
    S5             S2, S3             S4                S1

Questions:
- What does S4 need to finish verification?
- What are S2/S3 waiting on?
- Who can help finish a slice before pulling S5?
```

This keeps priority on **finishing and integrating** rather than starting lots of work.

### 10.2. Using Metrics for Their Intended Purpose

| Signal | What can the Daily Scrum learn? | What not to infer |
| --- | --- | --- |
| **WIP** | Are too many open items scattering focus? | A low number is always good in every scenario. |
| **Work item age** | Which item has stalled too long and needs help? | An aging item means a specific person is lazy or weak. |
| **Cycle time** | Is flow abnormally slow at integration or testing? | Every story must finish in the exact average time. |
| **Throughput** | How many items is the team finishing under a consistent definition? | More Done cards automatically equals high value. |
| **Regressions and incidents** | Is pushing speed hurting quality? | Speed matters more than the DoD. |

Metrics help when they prompt **improvement decisions**. The Daily Scrum is not a long data-analysis meeting; glance at critical signals and schedule a follow-up session if systemic problems emerge.

## 11. Daily Scrum for Remote or Multi-Time-Zone Teams

A remote team still must fulfill the Daily Scrum's purpose: Developers get reliable enough information to **jointly inspect the Sprint Goal and adapt the plan**, rather than simply sending isolated status updates.

### 11.1. Practical Ways to Organize

- Keep a **stable time slot on Sprint working days** and a permanent online room where possible.
- Update items and blocked statuses **before or right at the start**, so the 15 minutes go to decisions rather than reading cards aloud.
- Place the Sprint Goal and near-Done items in a prominent spot.
- Post a short written summary of decisions and pairings afterward, especially when teammates work across time zones.
- If a deep issue surfaces, invite only the relevant people into a follow-up call.

### 11.2. Can It Be Replaced by Async Reports?

An async update channel can **supplement** the Daily Scrum, especially across time zones, yet a thread of individual chat updates should not be labeled a **Daily Scrum under the Scrum Guide** if it omits the 15-minute event for Developers every working day aimed at inspecting and adapting the shared plan.

If an organization decides to run fully asynchronously, it may have another effective Agile practice, yet must **distinguish organizational choices from Scrum requirements**. When practicing Scrum, prioritize designing collaboration to meet the event's intent under the team's real constraints.

## 12. Common Mistakes and How to Fix Them

### Mistake 1 — Daily Scrum Turns into a Status Report to Leadership

**Symptom:** Each person faces the Scrum Master or manager and recites completed tasks; Developers barely speak directly to one another.

**Why it fails:** Developers neither jointly inspect the Sprint Goal nor adapt the Sprint Backlog; the meeting becomes individual oversight.

**Fix:** Let Developers lead; place the Sprint Goal beside the Sprint Backlog; ask what collaboration is needed to complete the value flow.

### Mistake 2 — Three Questions Recited Mechanically

**Symptom:** Everyone repeats "yesterday still on task A, today still on A" without surfacing shared dependencies.

**Fix:** Switch to "which item is closest to Done?", "what blocks the goal?", "what should change in today's plan?". The format is optional; **Scrum's purpose is mandatory**.

### Mistake 3 — Starting New Work While Current Work Is Blocked

**Symptom:** Backend opens three new stories while integration testing stalls on a bug in an older story.

**Fix:** Inspect the value flow, limit work in progress if needed, cross-support, and focus on clearing the blocker. Not everyone must touch the same task, yet **the shared goal matters more than keeping everyone busy**.

### Mistake 4 — Solving Every Deep Technical Issue Inside the 15 Minutes

**Symptom:** One technical bug pulls the entire group into log inspection; the call lasts 45 minutes with no shared plan at the end.

**Fix:** In the Daily Scrum, confirm impact, who takes it, and a check-in time; **detailed investigation happens immediately afterward** with only those needed.

### Mistake 5 — Failing to Update the Sprint Backlog After Deciding

**Symptom:** The team agrees to reorder work, yet the board still shows the old plan, causing someone else to work on the wrong priority.

**Fix:** Update the plan, status, and impediments in the team's shared place. Capture only useful details to maintain transparency.

### Mistake 6 — Keeping Original Tasks Even When New Data Proves Them Wrong

**Symptom:** The team knows the API flow must change for proper permissions, yet still finishes the old design task because they "committed" to it.

**Fix:** Developers are empowered to **adapt the technical plan**. If changes affect business scope, negotiate with the Product Owner; **do not endanger the Sprint Goal or lower quality**.

### Mistake 7 — Using Daily Scrum to Judge Individual Performance

**Symptom:** Counting speaking minutes, "yesterday's tasks," points, or personal hours for KPI grading.

**Fix:** Judge the Daily Scrum by the team's ability to **spot issues, craft actionable plans, finish Increments, and learn**, not by how "diligently people report."

### Mistake 8 — Expecting the Scrum Master to Solve Every Impediment Alone

**Symptom:** Developers spot a solvable bug yet wait passively for the Scrum Master to "assign and unblock it."

**Fix:** Developers resolve or collaborate on impediments within their reach. The Scrum Master supports removing obstacles and team effectiveness, particularly when dependencies sit outside the team's control.

### Mistake 9 — Marking Done Before Tests or Access Control Pass

**Symptom:** Code running on a personal laptop is marked Done while integration or security checks fail.

**Fix:** Uphold the Definition of Done. In Scrum, work **not meeting the DoD is not part of a finished Increment**. Never lower quality to make Sprint metrics look good.

## 13. A Practical Frame for Developers to Self-Adapt the Plan

No complicated template is required. Teams can use this frame before and after each Daily Scrum.

### 13.1. Before the Daily Scrum

- Know the current **Sprint Goal**.
- Check which items truly meet the **DoD**.
- Inspect **near-Done items** and remaining blockers.
- Note **new information** that may alter the plan.
- Prepare **collaboration proposals** instead of solo status updates.

### 13.2. During the Daily Scrum

```text
Sprint Goal: [Shared outcome to achieve this Sprint]

What progress evidence do we have?
- [An Increment, a working flow, a verified criterion]

What is blocking the goal?
- [Item / dependency / risk / unmet quality]

What needs to change in the upcoming plan?
- [Work to finish first, pairing, reducing WIP]

Who do we need clarity or support from?
- [PO / specialist / ops / Scrum Master when appropriate]

After Daily Scrum:
- [People involved, concrete action, check-in point]
```

This is solely an **optional aid** to steer conversation toward decisions, not a mandatory form or a new daily document to file.

### 13.3. After the Daily Scrum

- Relevant Developers **act on agreed next steps** without waiting for the next meeting.
- The Sprint Backlog is **updated if the plan changed**.
- Impediments beyond team authority are **escalated to the right owner**.
- If value or scope needs clarification, the team **talks with the Product Owner**.
- Once new evidence arrives, **share early** rather than holding it for the next Daily Scrum.

## 14. Case Exercises and Suggested Answers

### Exercise A — From Individual Reports to a Shared Plan

Sprint Goal: "Learners enroll in a free course and open the first lesson."

In Daily Scrum, Developers say:

- A: "Yesterday I created the registration table. Today I continue on the API."
- B: "Yesterday I worked on the enrollment page. Today I continue the UI."
- C: "Yesterday I had nothing to test. Probably nothing today either."
- D: "Today I plan to start the course-rating feature."

**Questions:**

1. What information is the team missing to assess progress toward the Sprint Goal?
2. Write **four questions** that shift the conversation toward the shared goal.
3. If course rating does not support the Sprint Goal, what should the team consider before starting it?
4. What **two concrete collaboration actions** should the Daily Scrum produce?

**Hint:** Ask whether the enrollment flow runs end-to-end yet, where API and UI diverge, what testing needs, and who pairs to integrate and verify. Prioritize finishing the flow for the Sprint Goal before opening unnecessary new work. Developers self-adapt the plan; if significant scope changes, discuss with the Product Owner.

### Exercise B — Distinguishing Developer vs. Product Owner Decisions

Mid-Sprint, the team discovers:

1. An API contract needs a field renamed so two components integrate properly.
2. Paid-course rules leave unclear when lesson-view access is granted.
3. A stakeholder wants to prioritize a certificate feature ahead of the active enrollment goal.
4. Authorization tests fail when a learner is not logged in.
5. A Developer needs to pair with QA to reproduce a defect.

For each case, indicate:

- Can Developers **adapt the delivery plan themselves**?
- When must they **negotiate with the Product Owner**?
- What constitutes **mandatory quality** rather than trimmable features?
- Which item should move outside the 15-minute meeting for deep discussion?

**Hint:** (1) and (5) generally fall under Developers' execution plan; (2) requires business clarification with the Product Owner; (3) calls for examining Product Goal, Sprint Goal, and Product Owner ordering; (4) must be fixed/verified per DoD, never skipped to claim Done. Long technical analysis can follow immediately after the Daily Scrum.

### Exercise C — Practicing a 15-Minute Daily Scrum

Form groups of 4–6 people playing Developers, using the Sprint Goal and statuses S1–S5 from Section 6.

1. One person prepares a concise Sprint Backlog.
2. One person introduces a **new impediment**: broken staging environment or ambiguous permission rule.
3. The group has 15 minutes to **inspect the Sprint Goal and create a plan for the next day**.
4. Record changes on the Sprint Backlog; identify post-event deep-dive discussions.
5. An observer evaluates whether dialogue stayed on **Increments and goal** or slipped into personal reports.

**Self-assessment criteria:**

| Criterion | Strong indicator |
| --- | --- |
| Purposeful | Every decision connects to progress toward the Sprint Goal. |
| Transparent | The group states clearly which flows work, what misses DoD, and impediments. |
| Self-managed | Developers decide collaboration and update their own plan. |
| Adaptive | Priorities or execution shift when new information arrives. |
| Timeboxed | Deep analysis moves after the 15 minutes when needed. |
| Quality-protective | Nothing is marked Done with serious bugs or unmet DoD. |
| Actionable | Key issues get concrete next steps, not just mentions. |

### Exercise D — Adapting When the Goal Is Threatened

Three days remain in the Sprint. Two items are finished, yet the permission API still allows unenrolled users to open a lesson. A stakeholder proposes: "Hide that bug for now, demo the UI first, and fix it next Sprint."

Explain:

1. Can this count as an Increment meeting the DoD if access control is a mandatory quality standard?
2. What should Developers do today?
3. How can the Scrum Master help without assigning tasks for the team?
4. What does the Product Owner need to know about the goal and risk?
5. If the Sprint Goal is missed, how should the team be transparent and learn in the Sprint Review and Sprint Retrospective?

**Guidance:** Do not mark an Increment as meeting the DoD when essential access control fails. Developers prioritize fixing, testing, and reviewing risk; the Product Owner aligns on value/scope; the Scrum Master helps remove obstacles. Sprint Review inspects actual results, while Retrospective improves how late defects are caught and prevented.

## 15. Summary

- **The Daily Scrum is a 15-minute event for Developers**, held every working day of the Sprint, focused on **inspecting progress toward the Sprint Goal and adapting the Sprint Backlog**.
- **There is no mandatory rule to answer three questions**, assign by individual, or report to the Scrum Master. Developers choose the structure that serves the event's purpose.
- **The Sprint Backlog is a living plan built by Developers**: containing the Sprint Goal, selected Product Backlog Items, and delivery plan; updated as the team learns.
- **Self-management** means Developers proactively decide who does what, when, and how within their accountability, while coordinating with the Product Owner when changes touch value and scope.
- **The Sprint Goal and Definition of Done cannot be sacrificed** just to keep tasks moving or maintain surface speed.
- Bug analysis, pairing, and impediment removal can happen **right after the Daily Scrum or whenever needed**, without waiting for tomorrow's meeting.
- Kanban boards, WIP, cycle time, traditional three questions, or note templates are **optional complementary practices**; the ultimate test is building usable Increments and adapting to new information.

When the Daily Scrum ends, ask: **"If we hadn't held this event, would today's plan and coordination look any different?"** If the answer is always "no," inspect how the team tracks progress and makes decisions — not just the meeting calendar.

## References

- [The Scrum Guide — 2020 Scrum Guide](https://scrumguides.org/scrum-guide.html) — official source on the Daily Scrum, Developers, Sprint Goal, Sprint Backlog, plan adaptation, and Definition of Done.
- [Scrum Guides](https://scrumguides.org/) — official guides and translations for terminology alignment.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — emphasizing interactions, working software, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — collaboration, frequent communication, technical excellence, and continuous reflection.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — reference on managing WIP and measuring workflow when teams adopt complementary practices.

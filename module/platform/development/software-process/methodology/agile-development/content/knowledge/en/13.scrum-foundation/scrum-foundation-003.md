# Transparency, Inspection, and Adaptation in Scrum

> **Key takeaway:** Scrum is founded on **empiricism**: knowledge comes from experience, and making decisions is based on what is observed. The three pillars of **transparency**, **inspection**, and **adaptation** form a learning cycle so teams can deliver valuable software in uncertain environments. No pillar works fully when separated from the other two.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the three pillars of Scrum and how they relate to empirical thinking, Lean, and Agile values.
2. Distinguish **product/work state transparency** from merely having many dashboards or requiring constant individual status reports.
3. Perform **purposeful inspection**: comparing observed outcomes against the Product Goal, Sprint Goal, Definition of Done, and user feedback.
4. Turn inspection results into **responsible adaptation**: adjusting the plan, Product Backlog, scope, collaboration, or engineering practices.
5. Identify the role of the **three artifacts, three commitments, and Scrum events** in the empirical feedback loop.
6. Analyze a software development scenario from new facts to decision and outcome verification.
7. Apply transparency–inspection–adaptation thinking when combining Scrum with user stories, Kanban, XP practices, and flow metrics.

## 2. Why Does Scrum Need Three Pillars?

Suppose a team is developing an online learning platform. The plan at the start of the Sprint is to improve the registration flow and opening the first lesson. After a few days, the team discovers:

- Some learners do not receive account activation emails promptly.
- On mobile devices, the first-lesson page loads slowly.
- The team has marked many tickets “completed,” yet several features have not passed integration testing.

The team can react in two ways.

**First approach:** keep the plan unchanged, mark more items “Done” to make progress reports look good, and wait until the end of the Sprint to show results. On the work board, the team looks very busy and seems to finish many items, yet actual value for learners may not have increased.

**Second approach:** clearly expose the state of features and defects; jointly inspect the impact on the Sprint Goal; decide to prioritize high-risk issues, adjust the plan, and re-verify with a working Increment.

The second approach demonstrates the cycle:

1. **Transparency:** knowing what is genuinely complete, still defective, or blocked.
2. **Inspection:** comparing reality against goals, quality standards, and learner needs.
3. **Adaptation:** changing the work or way of working based on what was just learned.

Scrum does not promise that requirements will stop changing or that every forecast will be accurate. Scrum provides a **frequent enough cadence of inspection and adaptation** to reduce how long a team keeps heading in the wrong direction.

### 2.1. Empiricism and Lean Thinking

According to the *Scrum Guide*, Scrum is founded on **empiricism** and **Lean thinking**:

- **Empiricism:** knowledge comes from experience; decisions are based on observation. When evidence is lacking, the team states assumptions explicitly and looks for ways to verify them rather than claiming certainty.
- **Lean thinking:** reduces waste and focuses on the essentials. In a product context, this can mean building fewer unneeded features, reducing work in progress, and shortening time to feedback.

The three pillars turn that mindset into daily behavior. A decision is judged not merely by “following the plan,” but by whether **actual outcomes move the product closer to its goal**.

## 3. Relationship Between Transparency, Inspection, and Adaptation

~~~mermaid
flowchart TD
    A["Transparency: see true state and shared standards"] --> B["Inspection: compare against goals, quality, feedback"]
    B --> C["Adaptation: change decisions or execution"]
    C --> D["Increment / outcomes / new signals"]
    D --> A
    E["Scrum Values: Commitment, Focus, Openness, Respect, Courage"] -.-> A
    E -.-> B
    E -.-> C
~~~

| Missing Pillar | What Can Happen |
|---|---|
| **Lack of transparency** | The team inspects inaccurate or incomplete data; decisions go astray and risks stay hidden |
| **Lack of inspection** | Dashboards, backlogs, and demos exist, yet no one compares them with goals or questions outcomes |
| **Lack of adaptation** | Meetings uncover recurring problems, yet nobody changes the plan, policies, or implementation |

**Inspection without adaptation has very little value.** Conversely, constantly changing the plan without evidence is not empirical thinking either. Only when there is reliable status, proper inspection, and appropriate authority to adjust can a team learn from its work.

### 3.1. The Three Pillars Are Not Three One-Time Steps

A team does not “do transparency on Monday, inspection on Wednesday, adaptation on Friday.” The cycle repeats at multiple cadences:

- During a brief conversation when an unclear requirement surfaces.
- When Developers inspect progress toward the Sprint Goal at the Daily Scrum.
- When CI reports a test failure and the team adjusts its integration approach.
- When the Sprint Review reveals users are not getting the expected outcome.
- When the Sprint Retrospective spots a recurring bottleneck needing improvement.

Scrum events create a cadence for inspection and adaptation, but **do not require the team to wait for a formal event** before addressing an emerging issue.

## 4. First Pillar: Transparency

### 4.1. What Is Transparency?

Transparency means **the emergent process and work are sufficiently visible to both those performing the work and those receiving it**. Everyone uses shared definitions to understand status, quality, and risk.

Examples:

- When a Product Backlog Item (PBI) is marked “Done,” it genuinely meets the Definition of Done.
- An item blocked by an external API is marked blocked rather than sitting in “In Progress” with no one knowing why.
- The Sprint Goal is described clearly enough so Developers know what to protect when scope shifts.
- The Product Owner and stakeholders see working product outcomes as well as remaining limitations.

**Transparency does not mean making all data public to everyone.** Personal information, business secrets, or security data must still be handled according to access controls and appropriate policies. The goal is **the right information for the right decision-makers**, not uncontrolled collection and broadcast of data.

### 4.2. Transparency Is Different from “Having Tools”

A Kanban board, issue tracker, or burn-down chart is only useful if it reflects actual status. For example:

| Surface Report | Actual Reality | More Transparent Practice |
|---|---|---|
| “Login feature is done.” | UI exists, but access-control and login error cases are untested | Clearly note what is built, what has not met DoD, and risks |
| “No blockers.” | Team is waiting on a decision from a business owner | Flag the blocker, who is needed, and wait duration |
| “Sprint is 90% done.” | Counting tickets without clarity on progress toward Sprint Goal | Directly inspect progress toward Sprint Goal and actual Increment |
| “Learners are very happy.” | Only a few compliments so far, without checking usage behavior | Separate qualitative feedback from behavioral evidence and sample limits |
| “Bug is fixed.” | Fix sits on a personal branch, not yet integrated or verified | Clearly show code, test, deployment, and verification state |

Transparency requires both **shared definitions** and **honest behavior**. If an organization rewards or penalizes based on ticket Done counts, teams may feel pressured to change statuses early; dashboards then look prettier while trustworthiness drops.

### 4.3. What Do the Three Artifacts and Three Commitments Make Transparent?

Scrum defines three core artifacts, each with a commitment:

| Artifact | Commitment | What Is Made Transparent |
|---|---|---|
| **Product Backlog** | **Product Goal** | Work that may be needed to improve the product and the future state being pursued |
| **Sprint Backlog** | **Sprint Goal** | Why the Sprint is valuable, selected work, and Developers' plan to reach the goal |
| **Increment** | **Definition of Done** | What is actually integrated and meets required quality standards to be considered complete |

The three commitments play different roles, yet all make inspection meaningful:

- **Product Goal:** sets a longer-term direction for the Product Backlog, avoiding prioritizing disconnected requests.
- **Sprint Goal:** creates a coherent objective for the Sprint, supporting scope adjustments as more is learned.
- **Definition of Done:** establishes a shared standard for evaluating an Increment so “Done” does not mean different things to different members.

**Do not confuse:** user stories, story points, epics, or burndown charts can be useful, yet **are not mandatory artifacts or commitments defined by the Scrum Guide**. Teams choose to use them when they serve a practical purpose.

### 4.4. Example of Transparency Using Definition of Done

A user story states:

> “As a new learner, I want to open my first lesson from the welcome screen so that I don't waste time navigating through multiple menus.”

Suppose the UI and API are written, yet interrupted-connection behavior has not been verified. If the Definition of Done requires regression testing and necessary error handling, the story **has not met Done**. It must not be treated as a completed Increment simply because the code branch was merged.

In Scrum, work that does not meet DoD **cannot be considered part of an Increment** and should not be presented as Done work at the Sprint Review. It returns to the Product Backlog for future consideration.

Transparency helps the team detect the need to adapt early: add tests, reduce new work, or split remaining scope.

### 4.5. A Minimal Useful Information Board

An illustrative work board:

~~~text
Sprint Goal:
  New learners can register and open their first lesson reliably.

Met DoD:
  - Account registration and login for primary flows

In Progress:
  - Open first lesson from welcome screen (connection-loss tests remaining)

Blocked:
  - Save first-lesson progress (waiting for integration test environment)

Risk to Sprint Goal:
  - If saving progress slips, prioritize getting the core flow to DoD

Decisions Needed:
  - Should the team defer secondary UI polish to finish integration testing?
~~~

This board is not an official Scrum template; it illustrates showing **goal, status, quality, and needed coordination decisions** in one shared place.

## 5. Second Pillar: Inspection

### 5.1. What Is Inspected and Why?

**Inspection** means frequently checking Scrum artifacts and progress toward agreed goals to detect undesirable variances or issues. Inspection must be **frequent enough and purposeful**, yet not so frequent that it disrupts the work needing completion.

Inspection can focus on four questions:

1. **Value:** does the Increment solve a user problem or enable learning?
2. **Quality:** does what was built meet standards and work properly in critical scenarios?
3. **Workflow:** which items are blocked, waiting too long, or at risk of missing the goal?
4. **Assumptions and plan:** what new facts indicate our direction or collaboration needs to change?

The essence is **comparing observed state against a shared goal or standard**. Scanning endless metrics without knowing what question they answer does not create useful inspection.

### 5.2. Distinguishing Inspection from Individual Surveillance

| Inspection in the Spirit of Scrum | Surveillance That Distorts Purpose |
|---|---|
| “How far has the Increment met DoD and served the Sprint Goal?” | “Who closed the fewest tickets?” |
| “Which bottleneck does the team need to unblock together?” | “Why didn't this person update ticket status enough times yesterday?” |
| “What confusing cases did users encounter?” | “Is the chart green enough to show executives?” |
| “Does feedback require revisiting the Product Backlog?” | “How do we keep performance reports looking good despite bad new data?” |

Scrum values **self-managing** teams accountable for creating valuable Increments. Purposeful inspection should support team decision making, not turn the Daily Scrum or dashboards into micromanagement tools.

### 5.3. Qualitative and Quantitative Signals

No single metric proves Scrum is working well. A team may look at:

| Signal | Question to Answer | Interpretation Limits |
|---|---|---|
| User feedback | Are there confusing points, new needs, or unresolved issues? | Feedback from a few people does not represent all segments |
| Task completion rate | Does the change relate to the expected outcome? | Requires clear sample, timeframe, and confounding factors |
| Post-release critical defects | Is the product introducing quality risks? | Total bug count alone does not show severity or root cause |
| **WIP** | Is the team starting too many things at once? | Low WIP does not automatically guarantee high value |
| **Cycle time / throughput** | Is the workflow clogged or behaving abnormally? | Do not use to judge individual productivity or product value |
| Work item age and blockers | Which items risk dragging on and need coordination? | Must consider item type, dependencies, and causes |
| Progress toward Sprint Goal | Is the Sprint producing an Increment serving the objective? | Counting PBIs does not replace inspecting the goal |

Kanban includes flow metrics such as **WIP, throughput, work item age, and cycle time**. Scrum teams may use them to improve transparency and inspection, though Scrum **does not mandate** using a Kanban board or a specific metric set.

### 5.4. Better Questions Than “Is Everyone Clear?”

During backlog refinement, instead of asking vaguely, inspect using examples:

> “If a learner clicks ‘Start first lesson’ and the network drops, what status should the system display? Is learning progress recorded yet? How will we test to confirm?”

Conversation surfaces differing interpretations early. **Acceptance criteria** can be written as scenarios; tests and the Increment let the team verify whether that shared understanding became correct behavior.

### 5.5. Inspection Is Not a One-Time Judgment

What held true last Sprint may no longer hold when user volume, technical constraints, or product priorities shift. A good Sprint Review is a conversation grounded in the Increment and current context, **not merely a show-and-tell of finished features**.

Similarly, a Sprint Retrospective can inspect why work waits too long for QA and identify adjustments. The team should not blame everything on testers; it should inspect WIP, PBI slicing, testing timing, and whole-system collaboration.

## 6. Third Pillar: Adaptation

### 6.1. What Is Adaptation?

When inspection shows any aspect of a process deviates outside acceptable limits or the resulting product is unacceptable, the team must adjust **the process or the material being produced** to minimize further deviation.

Things that can be adapted:

- **Product Backlog:** reorder, clarify, or drop lower-value solutions.
- **Sprint Backlog:** Developers adjust the plan and negotiate scope with the Product Owner when new information emerges, while protecting the Sprint Goal.
- **Design/solution:** change implementation approach, slice smaller, add tests, or run a spike to reduce risk.
- **Collaboration:** lower WIP, clarify handoff policies, talk to the right people earlier.
- **Release/validation strategy:** test with a smaller cohort, add observability, and prepare rollback options as appropriate.

Adaptation does not mean changing everything for the latest opinion. Every change should answer: **“What evidence prompts us to change? What improvement do we expect? When will we verify it?”**

### 6.2. Important Boundaries for Adaptation Within a Sprint

According to the Scrum Guide:

- No changes are made that would **endanger the Sprint Goal**.
- **Quality does not decrease**.
- The Product Backlog is refined as needed.
- Developers may **renegotiate scope with the Product Owner** as more is learned.
- If the Sprint Goal becomes **obsolete**, the Product Owner has the authority to cancel the Sprint.

Thus, trimming a decorative feature to focus on completing a reliable enrollment flow can be good adaptation if it fits the Sprint Goal. Conversely, skipping mandatory tests to boost Done ticket counts is not reasonable adaptation.

### 6.3. Template for a Testable Adaptation Action

~~~text
Observation:
  PBIs often pile up in testing during the last two days of the Sprint.

Impact:
  Risk of missing DoD and Sprint Goal rises; QA is overloaded.

Hypothesis:
  If the team starts fewer PBIs at once and tests earlier,
  end-of-Sprint backlog congestion will drop.

Trial change:
  Keep WIP at an agreed limit for development flow;
  collaborate to finish open stories before pulling more work.

Signals to watch:
  Work item age, QA wait time, PBIs meeting DoD,
  post-deployment defects, and team feedback.

Review point:
  At the next Sprint Retrospective.

Next decision:
  Keep, adjust, or stop the experiment based on evidence.
~~~

WIP limits and durations are **context-dependent agreements**, not official Scrum limits. A good experiment is small enough for the team to learn early without disrupting goals.

### 6.4. Adaptation Does Not Always Mean Changing Direction

If inspection provides evidence that a choice remains sound, the team may **stay the course** and document the rationale. Deciding “not to change” based on observation differs from not changing because nobody dares question anything.

## 7. Scrum Events Create Opportunities to Inspect and Adapt

Scrum uses the **Sprint** as a container for all other events. Sprint Planning, Daily Scrum, Sprint Review, and Sprint Retrospective create a rhythm for regular, purposeful inspection and adaptation.

| Event | Commonly Inspected | Possible Adaptation | Note |
|---|---|---|---|
| **Sprint Planning** | Product Goal, prioritized PBIs, capacity, expected outcomes | Form Sprint Goal, select PBIs, create plan | Not just filling point targets or taking the entire backlog |
| **Daily Scrum** | Developers' progress toward the Sprint Goal | Adapt Sprint Backlog / daily coordination plan | 15-minute event for Developers, not a management status meeting |
| **Sprint Review** | Increment and contextual changes with stakeholders | Discuss next direction, adapt Product Backlog | Not a mandatory approval gate before releasing |
| **Sprint Retrospective** | Practices, interactions, tools, processes, and quality | Select improvements to raise quality/effectiveness | Not just listing problems and walking away |

### 7.1. Sprint Planning — Clarifying Why the Sprint Is Valuable

Entering Sprint Planning, the Product Owner discusses product objectives and key PBIs; the Scrum Team crafts the Sprint Goal. Developers select work within current capacity and plan execution.

For example, rather than a plan to “complete 12 registration tickets,” the Sprint Goal can be:

> “New learners can register and open their first lesson in one complete, tested flow with measurable failure states.”

This goal helps inspect **Increment value**, rather than just ticket counts.

### 7.2. Daily Scrum — Inspecting Progress, Not Auditing Individuals

Developers inspect progress toward the Sprint Goal and adapt the Sprint Backlog if needed. They may choose whatever Daily Scrum structure works for them. The “yesterday, today, blockers” pattern **is not a mandatory formula in the Scrum Guide**.

Example of a helpful exchange:

> “Registration works fine, but the open-first-lesson link fails when the login session expires. Two of us should reproduce and fix it today; extra UI polish can wait to protect the Sprint Goal.”

The meeting helps the team adapt its actions. If it is only a round of individual status updates and nobody looks at the Sprint Goal, the opportunity to inspect and adapt is being missed.

### 7.3. Sprint Review — Inspecting the Increment and Product Context

The Scrum Team and stakeholders inspect what was accomplished and what changed. This is a **working session to adapt direction**, not just a one-way feature demo.

For example, the Increment lets learners open the first lesson directly; yet during trial observation, many still stall because initial instructions are confusing. The Product Owner may decide to prioritize improving lesson guidance over adding UI animations.

**Note:** An Increment may be delivered to users prior to the Sprint Review; the Sprint Review **is not a release-approval gate**. Work not meeting DoD must not be presented as completed.

### 7.4. Sprint Retrospective — Adapting Ways of Working

The Scrum Team reviews how quality and effectiveness went — including people, interactions, processes, tools, and Definition of Done — and selects useful improvements. If the team sees many stories blocked waiting on business decisions, it might try clarifying examples earlier.

There is no need to produce a list of dozens of actions. One or a few improvements with clear **owners, hypotheses, and outcome checks** are usually more valuable than a ritual of writing down many ideas that nobody applies.

### 7.5. Backlog Refinement Is Not a Formal Scrum Event

**Product Backlog refinement** is the ongoing activity of adding details, splitting, and clarifying PBIs. Teams can hold sessions as needed, though the Scrum Guide **does not prescribe it as a formal event on a fixed schedule**.

In the spirit of the three pillars, refinement is helpful when it clarifies needs, risks, and acceptance criteria so subsequent choices rest on better information.

## 8. Scrum Values Support the Three Pillars

The Scrum Guide names five values: **Commitment, Focus, Openness, Respect, and Courage**.

| Value | Behavior Supporting Empiricism | Opposite to Avoid |
|---|---|---|
| **Commitment** | Taking ownership of shared goals and Increment quality | Treating “commitment” as promising never to change scope despite new data |
| **Focus** | Prioritizing work serving the Sprint Goal; reducing unnecessary parallel work | Pulling in ad-hoc requests that scatter effort |
| **Openness** | Speaking plainly about risks, un-Done work, and unknowns | Hiding bugs to keep progress reports green |
| **Respect** | Listening to evidence from Developers, Testers, PO, and stakeholders | Blaming bottlenecks on individuals and treating dissent as resistance |
| **Courage** | Raising hard issues and proposing evidence-based changes | Keeping an ineffective solution out of reluctance to admit a wrong assumption |

These values are not slogans. If the team fears reporting bugs, **transparency erodes**; when status is unreliable, inspection goes wrong; when people lack empowerment, adaptation struggles to happen.

### Safety in Conversation

A team member should be able to say:

> “This feature hasn't met DoD yet; marking it Done today hides risk. I propose trimming the secondary part so we finish testing the main flow.”

Such a statement reflects product responsibility, not lack of effort. Teams must distinguish **accountability** from **blame**.

## 9. End-to-End Scenario: First-Lesson Flow Falls Short of Expectations

### 9.1. Context and Goals

A Scrum Team developing an online learning platform has:

- **Product Goal:** help new learners start studying and complete their first lesson smoothly.
- **Sprint Goal:** newly registered learners can open the first lesson and save progress in a reliable integrated flow.
- **Main PBIs:** welcome screen, open first lesson, save progress, and display error state on system failure.

Mid-Sprint, the work board shows several PBIs nearly finished. However, a Tester discovers:

1. Learners open a lesson on mobile then switch to desktop, yet progress does not sync.
2. When connection drops, the UI still displays “Saved” even without confirmation from the service.
3. One member moved the save-progress story to Done because code worked in their local environment.

These findings matter because **false status can cause wrong decisions** if the Sprint Review takes place immediately.

### 9.2. Transparency: Recording the True State

The team updates:

| Information | Before Clarification | After Clarification |
|---|---|---|
| Save-progress PBI status | Done | Not yet at DoD; needs testing and bug fixes |
| Risk | Not visible on board | Potential false save confirmation and lost progress |
| Sprint Goal impact | “No impact” | First-lesson flow unreliable; at risk of missing goal |
| Dependencies | Unclear | Needs integration environment and two-device test data |
| Decision needed | None | Should we defer secondary animations to focus on restoring the main flow? |

No one needs to claim more or less credit. What matters is that **everyone sees the true state of the system**.

### 9.3. Inspection: Using Examples and Shared Standards

The Scrum Team clarifies expected behavior:

> “Learners must only see a saved confirmation when the system has verified persistence. If saving fails, the UI must respond appropriately and not silently discard unsaved data.”

Tester, Developer, and Product Owner collaborate on verification cases. Gherkin example:

~~~gherkin
Feature: Reliable first-lesson progress saving

Scenario: Progress saved successfully
  Given a logged-in learner is studying the first lesson
  When the system records progress successfully
  Then the learner sees an appropriate saved status
  And the saved progress can be read back per product rules

Scenario: Connection lost before save confirmation
  Given a learner is in a valid study session
  When the progress-saving service does not confirm success
  Then the UI does not falsely report that progress was saved
  And provides appropriate handling per product policy

Scenario: Progress viewed from another device
  Given a learner has confirmed saved progress
  When the learner logs in from another supported device
  Then the system displays the saved progress per sync rules
  And does not arbitrarily overwrite it with stale data
~~~

These criteria are **illustrative**, not a mandatory specification for every learning system. Sync rules, offline handling, and data protection must be confirmed for the actual product.

The team reviews its Definition of Done to confirm how integration tests, persistence outcomes, and error handling must pass before considering a PBI complete.

### 9.4. Adaptation: Adjusting to Protect the Sprint Goal

Developers discuss with the Product Owner and choose to:

1. Prioritize fixing the false-save behavior and running two-device integration tests.
2. Temporarily defer decorative animations on the welcome screen if non-essential to the Sprint Goal.
3. Create automated test scenarios for connection-loss cases at appropriate levels.
4. Pair up to verify the register → open lesson → save → reopen flow.
5. Move PBIs to Done only when they meet the Definition of Done.

This is not “changing the goal mid-stream.” The team **keeps the Sprint Goal intact** and adapts how it achieves it when new risk surfaces.

### 9.5. Sprint Review and Subsequent Data

At the Sprint Review, the Scrum Team presents the Increment that genuinely meets DoD, clearly states completed scope, and shares pilot-user feedback. The team can observe:

| Signal | Question |
|---|---|
| First-lesson open rate | Are new learners starting more easily? |
| Progress-save success rate | Is saving reliable across supported contexts? |
| Save errors and retry incidents | Is there risk of losing learning effort? |
| First-lesson completion rate | Does the flow improvement connect to the Product Goal? |
| Feedback on cross-device use | Are there unresolved usage needs? |

If lesson opens increase while completion does not improve, **do not claim the Product Goal is met**. The team can investigate content difficulty, progress persistence, or other bottlenecks.

### 9.6. Sprint Retrospective: Inspecting How We Work

The team identifies why so many issues reached the end of the Sprint: progress saving was developed and integration-tested too late. An improvement experiment is to test key behaviors earlier, limit open PBIs, and clear blockers together before picking up new work.

In the next Sprint, the team monitors **work item age**, late-found integration defects, PBIs short of DoD near Sprint end, and testing time cost. If the change is unhelpful, the team adapts further.

### Lesson Learned

**Transparency** exposes risk; **inspection** reveals how risk affects goals and quality; **adaptation** helps the team adjust scope, solution, and collaboration to deliver a trustworthy Increment. Simply logging a bug does not mean the three pillars have been fulfilled.

## 10. Combining Scrum with Kanban and XP Without Conflating Concepts

Scrum is a **framework** with defined accountabilities, artifacts, commitments, and events. Kanban focuses on workflow management; Extreme Programming (XP) provides engineering practices. They can complement each other, but are not three names for the same process.

| Need | Scrum Contribution | How Kanban or XP Can Support |
|---|---|---|
| Keep shared goals clear | Product Goal, Sprint Goal, and Sprint Review | Use flow board to see if work serves goals or is blocked |
| Know work status | Product/Sprint Backlog and Increment with DoD | Visualize WIP, blocked items, work item age |
| Check quality early | DoD, inspecting the Increment | XP: TDD where appropriate, automated testing, CI, refactoring |
| Change implementation safely | Self-managing Scrum Team adapting Sprint Backlog | XP: pair programming, techniques keeping code easy to change |
| Improve flow efficiency | Retrospective and continuous inspection | Kanban: measure cycle time, throughput, and adjust WIP policies |

**Note:** Scrum does not require a specific WIP limit, does not mandate story points, and does not prescribe TDD as a required ceremony. Teams can use them if they increase the effectiveness of the three pillars.

## 11. Distinguishing Output, Outcome, and Learning Capability

A Sprint Review may show that the team completed six features. That is **output**. What users need may be an **outcome**, such as shorter signup time or higher first-lesson completion. Both types of information need to be inspected together.

| Type | Example | How to Use |
|---|---|---|
| **Output** | Three PBIs meeting DoD, one new Increment | Confirms what software the team delivered and to what standard |
| **Outcome** | Share of new users completing lesson one increases | Checks whether the change solves a user need |
| **Quality** | Progress-save errors, load time, post-deploy incidents | Checks whether value creation brings side effects |
| **Workflow** | Cycle time, WIP, blockers | Adjusts execution to deliver and learn sooner |
| **Limits of knowledge** | Small sample, unrepresentative segments, external shifts | Avoids overconfident causal claims and premature scaling |

No single metric replaces the question: **“Did the Increment create something useful for users, and what do we need to learn next?”**

### 11.1. Example of Calculating Completion Rate

Suppose across two illustrative observation periods:

| Period | Eligible New Learners | Completed First Lesson Within 7 Days | Rate |
|---|---:|---:|---:|
| Before change | 200 | 50 | 25% |
| After change | 240 | 72 | 30% |

The rate rose by **5 percentage points**. The team can view this as a positive signal to investigate further, **not conclusive proof** that the UI change alone caused the increase. The difference could relate to user acquisition source, lesson content, measurement timing, or concurrent changes.

When tracking, clearly define “eligible new learners,” “lesson completion,” and the seven-day window. If denominators or tracking events change, document them before comparing.

### 11.2. Avoiding Turning Metrics into Targets in Themselves

If leadership demands “every Sprint must increase velocity,” a team may inflate estimates or choose easy PBIs while the Product Goal stalls. Similarly, a high Done rate can mislead when real status does not reflect DoD.

Use metrics to **ask questions and test hypotheses**, not as the sole evidence for evaluating individuals or pressuring pretty Sprint reports.

## 12. Common Mistakes

| Mistake | Why It Causes Harm | How to Fix |
|---|---|---|
| “Having a dashboard means we have transparency.” | Data can be wrong, stale, or lack shared standards | Confirm Done definition, true status, and risks |
| “Transparency means everyone must send hourly reports.” | Wastes time and turns into micromanagement | Surface info needed for decisions; update on meaningful changes |
| “Daily Scrum is only to report to the Scrum Master.” | Developers fail to inspect and adapt their plan toward the Sprint Goal | Refocus on progress and coordination among Developers |
| “Inspection means finding who made a mistake.” | Members tend to hide bugs and problems | Inspect product, work system, assumptions, and conditions |
| “Sprint Review is a sign-off meeting to get permission to release.” | Misses conversation about the Increment and Product Backlog | Use Review to inspect and adapt; release whenever Increment qualifies |
| “More ideas in Retrospective is always better.” | No actions get executed or verified | Select a few purposeful changes and inspect results next cycle |
| “Once feedback arrives, change everything immediately.” | Team loses focus, reacting to weak signals | Clarify evidence, goal impact, and trade-offs |
| “To finish the Sprint, we can lower Definition of Done.” | Bugs shift to users; Done numbers lose credibility | Adjust scope appropriately and preserve quality |
| “Scrum mandates story points, user stories, and a Kanban board.” | Mixes optional practices with framework requirements | Understand what Scrum actually specifies |
| “The feature works as specified, so it definitely has value.” | Equates output with outcome | Inspect usage results and guardrail signals |
| “Any change during a Sprint violates Scrum.” | Team is afraid to adapt when new info appears | Protect the Sprint Goal; renegotiate scope when needed |
| “Simply holding regular meetings makes us empirical.” | Rituals exist without observation and decisions | Ask questions, use evidence, and close the adaptation loop |

## 13. Practice Designing a Scrum Loop

An empirical loop can start from the question: **“Can new learners open their first lesson and preserve progress reliably?”**

### 13.1. Before the Sprint

- Product Owner clarifies the Product Goal and PBI order by value and risk.
- Developers surface technical dependencies, testing approaches, and slicing options.
- Scrum Team aligns on the applicable Definition of Done; does not hide unverified parts.
- Stakeholders provide usage examples or relevant feedback.

### 13.2. During the Sprint

- Update the Sprint Backlog as the execution plan changes.
- Inspect progress toward the Sprint Goal, not just open ticket counts.
- Test the integrated flow early; explicitly flag blockers and critical bugs.
- Keep delivered pieces compliant with DoD.
- Change collaboration if open work or wait times spike abnormally.

### 13.3. End of Sprint and Beyond

- Sprint Review inspects the Increment and product context with stakeholders.
- Product Backlog is adapted based on what was just learned.
- Sprint Retrospective reviews collaboration and picks useful improvements.
- Team observes user outcomes once sufficient data exists; does not force conclusions on every hypothesis right at Sprint end.

### 13.4. Four Quick Self-Check Questions

1. **Transparency:** are PBI statuses, Increment, goals, and risks trustworthy?
2. **Inspection:** who compared them against user outcomes and DoD?
3. **Adaptation:** what plan or decision change came out of what was learned?
4. **Closing the loop:** when will we verify whether that change worked better?

## 14. Applied Exercises

### Exercise 1 — Identify the Missing Pillar

For each situation, identify the missing or weak pillar and propose one concrete action:

1. The team marks 10 PBIs Done, yet 4 PBIs have not passed integration tests per DoD.
2. Sprint Review gets user feedback that the start-lesson button is hard to see; nobody updates the backlog or next decisions.
3. The team has a clear work board and full metrics, yet never compares them against the Sprint Goal.
4. The team changes priorities daily based on whoever messaged last, without stating evidence or impact.
5. The Retrospective finds too much work blocked awaiting approval, yet the next Sprint keeps the same process.

**Hint:** (1) weak transparency; (2) and (5) missing adaptation; (3) missing purposeful inspection; (4) changes happen without transparency, inspection, or goal alignment.

### Exercise 2 — Reading a Sprint Backlog Board

Suppose the Sprint Goal is “New learners can register and open their first lesson reliably.” Status:

| PBI | Reported Status | Actual Reality |
|---|---|---|
| Account registration | Done | Meets DoD and related tests |
| Open first lesson | Done | Expired login session not yet handled |
| Save progress | In progress | Blocked by integration environment for two days |
| Welcome screen animation | In progress | Not directly needed for Sprint Goal |

**Task:** write a transparent Daily Scrum update; state two inspection questions and one adaptation proposal to protect the Sprint Goal without lowering DoD.

**Hint:** do not treat “Open first lesson” as Done while below standard; surface the blocker and consider deferring the side animation to finish the main flow.

### Exercise 3 — From User Story to Inspection

Write a user story for **resending a verification email**, then write three acceptance criteria covering success, repeated consecutive requests, and email service failure.

**Additional task:** point out what is a technical behavior check and what must be observed post-release to know the signup experience improved.

**Hint:** tests can verify resend feedback and anti-abuse throttling; outcomes can be activation success rate and support ticket volume.

### Exercise 4 — Designing a Retrospective Action

The team has many PBIs piling up in QA during the last two days of the Sprint. Fill out the template:

~~~text
Transparent observation:
What to inspect (metrics/examples):
Root-cause hypothesis:
Small proposed change:
Collaborators:
Primary signal to watch:
Quality guardrail signal:
When to re-inspect:
What result leads us to keep/adjust/stop:
~~~

**Hint:** consider limiting work in progress and testing earlier; measure work item age, QA wait time, and defects, not just closed tickets.

### Exercise 5 — Distinguishing Artifacts and Supporting Tools

From the list below, identify which are **Scrum artifacts**, which are **commitments**, and which are **optional practices/tools**:

**Product Backlog, Product Goal, Sprint Backlog, Sprint Goal, Increment, Definition of Done, user story, story point, burn-down chart, Kanban board, CI.**

**Guiding answer:**

- Artifacts: **Product Backlog, Sprint Backlog, Increment**.
- Corresponding commitments: **Product Goal, Sprint Goal, Definition of Done**.
- The remaining items are expression formats, estimation techniques, visualizations, or engineering practices that can be helpful, yet are not mandatory Scrum artifacts/commitments.

### Exercise 6 — Analyzing Product Data

A new flow raises first-lesson completion from **25% to 30%** across two different observation periods. At the same time, progress-save error rates increase.

1. Identify the outcome signal and the quality signal.
2. Explain why you cannot claim the new flow is the sole cause of the increase.
3. Propose an adaptation decision to consider.
4. State conditions or extra data needed before rolling out to all users.

**Hint:** improving one metric does not justify ignoring progress-loss risk. Analyze user sources, errors, measurement conditions, and consider piloting within limited scope.

## 15. Summary

Scrum turns the Agile mindset of early feedback, incremental software delivery, and continuous improvement into a **purposeful learning loop**:

1. **Transparency:** the real state of work, quality, goals, and risks is shown clearly; “Done” must rely on the Definition of Done.
2. **Inspection:** regularly compare artifacts, the Increment, and observed results against the Product Goal, Sprint Goal, user needs, and quality standards.
3. **Adaptation:** adjust the Product Backlog, in-Sprint plan, solution, or collaboration based on evidence, without endangering the Sprint Goal or lowering quality.
4. **Scrum events** create opportunities to inspect and adapt; their value comes from purpose, not from holding the right number of meetings.
5. **Artifacts and commitments** provide shared standards for meaningful inspection; tools such as user stories, Kanban boards, or CI can support as needed.
6. **Scrum Values** help the team dare to expose problems, inspect collaboratively, and carry out responsible improvements.
7. **User outcomes** are where value is validated, while ticket counts, story points, and meetings are merely supporting signals or vehicles.

> **Guiding question:** “Are we seeing reality accurately, inspecting what matters, and changing how we work based on what we learned — or merely repeating Scrum rituals?”

### References

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — foundations of empiricism and Lean, three pillars, five values, events, artifacts, commitments, and Scrum accountabilities.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html) — collaboration, early feedback, working software, and adapting to change.
- [The Kanban Guide](https://kanbanguides.org/) — viewing workflow, WIP, work item age, throughput, and cycle time to support inspection.
- [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — testing, continuous integration, and engineering practices increasing the ability to pivot safely.

# Relationships Between Accountabilities, Events, Artifacts, and Commitments

## Learning Objectives

After this lesson, you will be able to:

1. Identify the **three accountabilities** in a Scrum Team—Product Owner, Scrum Master, and Developers—and explain how they collaborate instead of working as three isolated departments.
2. Describe the **five Scrum events**—Sprint, Sprint Planning, Daily Scrum, Sprint Review, and Sprint Retrospective—along with what information is inspected and what decisions can be adapted at each event.
3. Accurately match the **three artifacts** to the **three commitments**: Product Backlog – Product Goal, Sprint Backlog – Sprint Goal, Increment – Definition of Done.
4. Explain how accountabilities, events, artifacts, and commitments support **transparency – inspection – adaptation** in an incremental product development cycle.
5. Analyze real Scrum scenarios to determine who needs to act, what information must be transparent, which event aids inspection, and what determines whether an Increment is truly complete.

## 1. Scrum Is a System, Not an Independent Set of Rituals

Scrum is a lightweight framework that helps people, teams, and organizations generate value through adaptive solutions for complex problems. Rather than trying to specify all work upfront, Scrum helps teams pick meaningful goals, create usable **Increments**, inspect outcomes, and adjust direction.

Scrum's elements play complementary roles:

| Element | Question It Helps Answer | Role in Empiricism |
| --- | --- | --- |
| **Accountabilities** | Who is accountable for value, Scrum enactment, and creating quality Increments? | Establishes authority and duty to turn observation into action. |
| **Events** | When does the team jointly plan, inspect reality, and adapt? | Creates regular opportunities to inspect and adapt on a steady cadence. |
| **Artifacts** | Where are product state, work, and outcomes made transparent? | Provides shared information so decisions rest on reality. |
| **Artifact commitments** | What goal or standard guides and enables inspection of each artifact? | Clarifies progress direction, focus, and required quality. |

In Scrum, **transparency of artifacts and commitments** makes inspection events meaningful. People with the right accountabilities can then adapt **priorities, plans, or collaboration** based on what was learned.

### Opening Example

A Scrum Team is building a **“Resume learning”** feature for an online learning platform:

- The Product Owner wants to reduce friction when learners locate their active lesson.
- Developers notice the progress-saving API can return stale data when a user switches devices.
- The Scrum Master notices many issues are reported only at the end of the Sprint, making timely adaptation hard.

If the team merely holds every meeting yet hides bugs, marks every ticket “Done,” and never adjusts the Product Backlog, it is **not yet operating empirically**. Conversely, when clear goals, honest status, shared quality standards, and inspections leading to decisions exist, the components connect into Scrum.

## 2. Overall Map: Three Artifacts Linked to Three Commitments

In Scrum, **each artifact has exactly one commitment attached to it** according to the Scrum Guide:

| Artifact | Corresponding Commitment | Core Question |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | What future state should the product reach, and what work remains to get there? |
| **Sprint Backlog** | **Sprint Goal** | Why is this Sprint valuable, and how do Developers plan to achieve the goal? |
| **Increment** | **Definition of Done (DoD)** | Which part of the product genuinely meets quality standards to be considered complete? |

Relationship diagram:

~~~mermaid
flowchart TD
    PG["Product Goal: product direction"] --> PB["Product Backlog: work needed to improve the product"]
    PB --> PL["Sprint Planning: select goal and approach"]
    PL --> SG["Sprint Goal: shared Sprint objective"]
    PL --> SB["Sprint Backlog: goal + selected items + plan"]
    SG --> SB
    SB --> DEV["Developers build, integrate, and verify product"]
    DEV --> INC["Increment: usable product slice"]
    DOD["Definition of Done: quality standard"] --> INC
    INC --> SR["Sprint Review: inspect outcome and context"]
    SR --> PB
    SB --> DS["Daily Scrum: inspect progress, adapt plan"]
    DS --> SB
    INC --> RET["Sprint Retrospective: improve quality and effectiveness"]
    RET --> DEV
~~~

The diagram depicts **practical relationships**, without implying that only one Increment may be created or that the Product Backlog can only be updated at the Sprint Review. Multiple **Increments** may occur within a Sprint and may be delivered to stakeholders prior to the Sprint Review if conditions are met. The Product Backlog and plans can be refined whenever new information surfaces rather than waiting for an “allowed edit meeting.”

### Three Layers of Direction

- **Product Goal** tells the team the **destination at the product level**.
- **Sprint Goal** tells the team the **most important shared objective in the current Sprint**.
- **Definition of Done** tells the team and stakeholders **when the product genuinely reaches the quality of a completed Increment**.

Without a Product Goal, a team easily closes tickets without advancing product outcomes. Without a Sprint Goal, a team easily chases disconnected requests. Without a DoD, everyone may interpret “done” by different standards.

## 3. Scrum Team and Three Accountabilities

A Scrum Team consists of **one Product Owner, one Scrum Master, and Developers**. It is a **cross-functional**, **self-managing** unit: possessing the skills required to create value each Sprint and deciding internally **who does what, when, and how** within its accountability boundaries.

Scrum Teams have no **sub-teams or internal hierarchies** under Scrum definitions; accountabilities do not turn the Product Owner into a technical manager, the Scrum Master into a meeting secretary, or Developers into order-takers. The Scrum Guide describes the Scrum Team as typically **10 or fewer people**, small enough to stay nimble and large enough to complete meaningful work; this is not a rule that an 11-person team automatically fails to create value.

### 3.1. Product Owner: Maximizing Product Value

**The Product Owner is accountable for maximizing the value of the product** resulting from the work of the Scrum Team. They are also accountable for effective Product Backlog management, including:

1. Developing and explicitly communicating the **Product Goal**.
2. Creating and clearly communicating **Product Backlog Items**.
3. Ordering **Product Backlog Items**.
4. Ensuring the Product Backlog is transparent, visible, and understood.

The Product Owner may **delegate doing the work** of some activities above, yet **cannot transfer accountability**. The Product Owner is **one person**, not a committee. They must talk with customers, users, engineering, and stakeholders, while anyone wanting to change the Product Backlog must respect the Product Owner's prioritization authority.

**Example:** Business stakeholders want a new dashboard, while learners are hitting progress-loss bugs. The Product Owner weighs value, severity, contractual obligations, and cost of delay, then explains Product Backlog ordering; they do not need to write code or decide how the API is fixed.

### 3.2. Developers: Creating Quality Increments

**Developers** are the people in the Scrum Team committed to creating any aspect of a **usable Increment each Sprint**. They are accountable for:

- Creating a **plan for the Sprint**, the Sprint Backlog.
- Instilling quality by **adhering to a Definition of Done**.
- Adapting their plan each day toward the **Sprint Goal**.
- Holding each other accountable as professionals.

“Developers” in Scrum is not limited to coders. Depending on the product, people with testing, design, data, and other Increment-creating capabilities can belong to Developers rather than acting as an independent “handoff” group outside the Scrum Team.

**Example:** When discovering that a sync API fails to preserve data, Developers must make the risk transparent, adapt implementation, and collaborate with the Product Owner if scope needs negotiation. They must not mark a broken flow “Done” merely to hit forecast ticket counts.

### 3.3. Scrum Master: Establishing Scrum and Raising Scrum Team Effectiveness

**The Scrum Master is accountable for establishing Scrum as defined in the Scrum Guide** and for the **Scrum Team's effectiveness**. They serve the Scrum Team and organization by coaching, helping understand Scrum, causing the removal of impediments to effectiveness, and ensuring events are positive, productive, and within timeboxes.

The Scrum Master also helps the Product Owner with goal definition and effective backlog management, and helps the organization understand empirical approaches. This is an **accountability of service and enablement**, not owning the backlog, assigning tickets, or deciding quality on behalf of Developers.

**Example:** When the Daily Scrum turns into individual status reporting for management, the Scrum Master helps the team see the issue: the event must serve **Developers inspecting progress toward the Sprint Goal and adapting their plan**. They support changing the meeting style rather than assigning tasks for the team.

### 3.4. Distinct Accountabilities and Shared Responsibility

| Question | Core Accountability | Collaborating Parties |
| --- | --- | --- |
| Which need should the product solve first? | **Product Owner** accountable for value and Product Backlog order | Users, stakeholders, Developers |
| What approach is feasible and high enough quality to deliver? | **Developers** plan and ensure Increment meets DoD | Product Owner clarifies value; relevant specialists participate |
| Is Scrum being applied mechanically or is the team hitting systemic impediments? | **Scrum Master** helps establish Scrum and improve effectiveness | Whole Scrum Team and organization |
| What outcome does this Sprint aim for? | **Whole Scrum Team** collaborates at Sprint Planning | Product Owner proposes value; Developers forecast work and execution |
| Did Sprint outcomes create value and warrant backlog changes? | **Whole Scrum Team and stakeholders** inspect at Sprint Review | Product Owner accountable for Product Backlog order |
| Has the product truly met shared quality standards? | **Developers** adhere to DoD; Scrum Team maintains quality transparency | Organizational standards and relevant accountable parties |

A Scrum Team holds **shared responsibility** for creating a valuable, usable Increment each Sprint. Distinguishing accountabilities clarifies **who ensures what**, never to pass blame around.

## 4. Five Events Creating a Rhythm of Inspection and Adaptation

Scrum has **five events**: Sprint, Sprint Planning, Daily Scrum, Sprint Review, and Sprint Retrospective. **The Sprint is a container for all other four events**; a new Sprint starts immediately after the conclusion of the previous Sprint.

Events are formal opportunities to **inspect and adapt**, reducing the need for additional unnecessary meetings.

| Event | Purpose | Relevant Participants | Expected Output |
| --- | --- | --- | --- |
| **Sprint** | Create a short, consistent work cadence to generate value | Whole Scrum Team | One or more Increments meeting DoD; learning and moving toward Product Goal |
| **Sprint Planning** | Determine why the Sprint is valuable, what can be Done, and how | Whole Scrum Team | **Sprint Goal and Sprint Backlog** with initial plan |
| **Daily Scrum** | Inspect progress toward Sprint Goal; adapt upcoming plan | **Developers**; PO/SM participate as Developers if working on Sprint Backlog items | Adapted execution plan; surfaced coordination/impediments |
| **Sprint Review** | Inspect Sprint outcome and determine future adaptations | Scrum Team and key stakeholders | Feedback; adapted Product Backlog or product direction |
| **Sprint Retrospective** | Plan ways to increase quality and effectiveness | Scrum Team | Actionable improvements ready to adopt soon |

### Timeboxes in Scrum

| Event | Scrum Guide Limit for a 1-Month Sprint | Note |
| --- | --- | --- |
| Sprint | **One month or less** | Fixed length; shorter Sprints usually have shorter event timeboxes. |
| Sprint Planning | **Maximum 8 hours** | For a 1-month Sprint; shorter Sprints usually need less time. |
| Daily Scrum | **15 minutes** | Held every working day of the Sprint. |
| Sprint Review | **Maximum 4 hours** | For a 1-month Sprint. |
| Sprint Retrospective | **Maximum 3 hours** | For a 1-month Sprint; concludes the Sprint. |

Timeboxes are **maximum limits**, not mandates to consume every minute. A 15-minute Daily Scrum achieves nothing if it merely reads ticket IDs; a 30-minute Sprint Review can be valuable if it genuinely inspects the Increment and drives evidence-based adaptation.

## 5. Sprint: The Timeframe for Value and Learning

A **Sprint** lasts one month or less, at a consistent length to build an empirical rhythm. During the Sprint:

- No changes are made that would **endanger the Sprint Goal**.
- Quality **does not decrease**.
- The Product Backlog is refined as needed.
- Scope may be clarified and renegotiated with the Product Owner as more is learned.

Scrum does not require “freezing all requirements” throughout the Sprint. What must be protected is the **Sprint Goal**, not an immutable task list from day one.

**Only the Product Owner has the authority to cancel a Sprint if the Sprint Goal becomes obsolete.** This is an exceptional event, not a routine way to handle delays or an item turning out harder than expected.

### Example

The Sprint Goal is “Learners can reopen their active lesson accurately.” Mid-Sprint:

- Sales asks for badge animations: can be placed on the Product Backlog for later consideration.
- A Tester finds user B sees user A's progress: must be addressed per risk and quality standards; Developers coordinate with the Product Owner if scope is impacted.
- User data shows the “Resume learning” button is hard to spot: the team can adapt execution to better achieve the Sprint Goal.

The Sprint creates **stable enough focus to finish**, while still allowing disciplined learning and adaptation.

## 6. Sprint Planning: Connecting Product Goal, Product Backlog, and Sprint Goal

Sprint Planning initiates the Sprint by addressing three topics:

1. **Why is this Sprint valuable?** The Product Owner proposes how the product could increase its value; the whole Scrum Team collaborates to define a **Sprint Goal**.
2. **What can be Done this Sprint?** Through discussion with the Product Owner, Developers select items from the Product Backlog. Capacity, past performance, Definition of Done, and understanding of the work support confident forecasting.
3. **How will the chosen work get done?** Developers plan the work necessary to turn selected items into an **Increment meeting the Definition of Done**; work may be decomposed into smaller items and adjusted as more is learned.

The **Sprint Goal, selected Product Backlog Items, and the plan for delivering them** are together referred to as the **Sprint Backlog**.

### Sprint Planning Example

Suppose the Product Goal is:

> “Learners study continuously on their regular devices without losing recorded progress.”

The Product Backlog is ordered with items such as:

| Item | Purpose | State of Understanding |
| --- | --- | --- |
| Fix duplicate progress submissions | Protect progress accuracy | Bug reproduced, criteria clear |
| Display latest authorized lesson | Help learners return quickly | Small scope, API already exists |
| Sync video timestamp across two devices | Reduce friction when switching devices | Data conflict risk remains |
| Lesson completion badges | Boost study motivation | No strong priority evidence yet |

The Scrum Team can agree on a **Sprint Goal**:

> “Learners see and reopen their latest valid lesson without accessing anyone else's progress.”

Developers then pick feasible work matching capacity and DoD, planning API, UI, tests, and bug fixes. Full cross-device video sync stays on the Product Backlog because there is not yet enough certainty to promise delivery.

### Misconceptions to Avoid

- The **Product Owner** does not unilaterally assign a fixed task list to Developers.
- **Developers** do not merely accept a story point quota and commit regardless of quality.
- The **Scrum Master** does not dictate Sprint content to “guarantee velocity.”
- The **Sprint Goal** does not have to be one feature name; it describes a shared outcome clear enough to guide choices.

## 7. Daily Scrum: Developers Adapt the Sprint Backlog, Not Report to Management

The Daily Scrum is a **15-minute event every working day of the Sprint** for the Developers to inspect progress toward the **Sprint Goal** and adapt the **Sprint Backlog** as necessary.

The Scrum Guide does not mandate the pattern “What did I do yesterday? What will I do today? What blockers do I have?”; the team can pick any structure that focuses on the Sprint Goal and produces an actionable plan for the next day of work.

### A Meaningful Daily Scrum

> **Sprint Goal:** Learners reopen their latest valid lesson.
>
> **Reality:** Progress-reading flow works; testing caught a case where access permissions are not filtered properly.
>
> **Impact:** The story cannot yet be considered complete under DoD.
>
> **Adaptation:** Two Developers focus on fixing the permission bug and adding tests; one helps check queries; UI animation tweaks do not need to start yet.
>
> **Follow-up:** Re-run integration tests and verify on a test device today.

This is inspection and adaptation. If lengthy technical discussion is needed, relevant members can meet right **after the Daily Scrum** without keeping the whole team past the timebox.

### Connection to Accountabilities and Artifacts

- **Developers** proactively adapt the plan.
- **Sprint Goal** acts as the criterion for what matters.
- **Sprint Backlog** transparently shows plan changes and status.
- **Scrum Master** helps the team understand purpose and remove impediments to Scrum effectiveness, without turning the Daily Scrum into task delegation.

The Daily Scrum is a formal opportunity, not a rule that members only coordinate **once per day**. Urgent impediments should be discussed immediately.

## 8. Sprint Review: Inspecting the Increment and Adapting the Product Backlog

The Sprint Review takes place near the end of the Sprint to **inspect the outcome of the Sprint and determine future adaptations**. The Scrum Team and stakeholders review **what was accomplished, how the environment changed, and what is most valuable to do next**.

A useful Sprint Review usually includes:

1. Recalling the **Product Goal** and the Sprint Goal pursued.
2. Showing the **actually working Increment** and what meets DoD.
3. Discussing user feedback, market context, risks, and new conditions.
4. Discussing next options; the **Product Backlog may be adjusted** to reflect new insights.

The Sprint Review is **not** merely a slide deck, individual evaluation, or mandatory approval gate before every release. An Increment may be delivered to users **before the Sprint ends** when necessary conditions are satisfied; the Review remains a vital occasion for joint inspection and learning.

### Example of Feedback Driving Change

At the Sprint Review, trial learners report that the “Resume learning” button is easy to spot, yet they wish it opened the exact video timestamp rather than the start of the lesson. The team also sees lesson-reopening data rose, though the sample is still small.

The Product Owner may:

- Keep the Product Goal because continuous learning remains valuable.
- Move “video timestamp” research higher in the Product Backlog.
- Propose a small experimental slice to validate need before investing in full multi-device sync.
- Keep access-control and operational constraints intact.

That is **evidence-based adaptation**, not arbitrary plan changing.

## 9. Sprint Retrospective: Improving How Increments Are Created

The **Sprint Retrospective** concludes the Sprint. Its purpose is to plan ways to increase **quality and effectiveness**: collaboration, processes, tools, skills, Definition of Done, and other factors affecting work.

The Scrum Team can inspect:

- Why do tickets frequently wait in review for days?
- Why do integration bugs appear only right before the Sprint Review?
- Why were acceptance criteria interpreted differently?
- Are organizational barriers preventing the team from self-managing?
- What practices help deliver Increments meeting DoD more consistently?

### Example of a Testable Improvement

**Observation:** In the past Sprint, three stories slipped because error-handling rules were only asked near completion.

**Improvement hypothesis:** A brief conversation among Product Owner, Developer, and Tester before starting high-risk stories will reduce waiting on business decisions.

**Experiment:** For several upcoming stories, the team uses “happy path – edge case – error” examples, records decisions and confirmers, and tracks blocks due to missing rules and rework levels.

**Review point:** Next Sprint Retrospective.

Improvements may be added to the **next Sprint Backlog** if appropriate and feasible. Avoid creating a long action list with no owners or ways to observe effects.

### Distinguishing Review and Retrospective

| Sprint Review | Sprint Retrospective |
| --- | --- |
| Focus: **the product, outcomes, and next direction**. | Focus: **how the Scrum Team works, quality, and effectiveness**. |
| Key stakeholders join the Scrum Team. | An event of the Scrum Team. |
| Inspects Increment, feedback, context, Product Goal, and Product Backlog. | Inspects interactions, processes, tools, Definition of Done, and improvement opportunities. |
| May lead to reordering the Product Backlog. | Leads to workflow changes and improvement plans. |

The two events connect: **product feedback** can reveal needed engineering capability; **engineering improvements** help the next Sprint validate value faster.

## 10. Product Backlog and Product Goal: Seeing Product Direction

The **Product Backlog** is an emergent, ordered list of what is needed to improve the product; it is the **single source of work undertaken by the Scrum Team**. The Product Goal is the commitment for the Product Backlog, describing a **future state of the product** for the Scrum Team to plan against.

The Product Backlog is not a fixed contract from project kickoff. Near-term items usually need greater clarity, while distant ideas may stay at the hypothesis stage. **Product Backlog refinement** breaks down and defines items further, yet **is not a separate mandatory Scrum event** with a fixed timebox.

### Example Product Goal

> “Learners can start, resume, and complete learning modules on their regular devices without losing progress.”

A good Product Goal guides decisions about **value**, rather than listing technologies or screen counts. The team may use outcomes like time to relocate a lesson, share of users opening the right lesson, and progress-loss defects to gauge progress. Specific metrics require clear definitions, baselines, and measurement conditions before serving as quantitative targets.

### What the Product Owner Needs to Make Transparent

| Aspect | Example Visible on the Backlog |
| --- | --- |
| **Priority order** | Why fix progress loss before building badges? |
| **Goal / value** | Which user outcome or organizational goal does this item improve? |
| **Level of understanding** | What has been verified vs. what remains an assumption? |
| **Dependencies / risks** | External APIs, security, migrations, blocked work? |
| **Slicing options** | Is there a slice deliverable sooner for early feedback? |

The Product Owner must collaborate with Developers to understand feasibility and quality; they are not the sole person inventing solutions, yet are **accountable for the Product Backlog and value**.

## 11. Sprint Backlog and Sprint Goal: Focused Yet Adaptable

The **Sprint Backlog** consists of three parts:

1. **Sprint Goal** — the why, shared objective of the Sprint (*why*).
2. **Selected Product Backlog Items** — what is planned to be done (*what*).
3. **Actionable plan for delivering the Increment** — execution approach (*how*).

It is a **plan by and for the Developers**, updated as more is learned. The Scrum Master and Product Owner support according to their accountabilities, never using the Sprint Backlog as a top-down task assignment sheet.

### Example Sprint Backlog Table

| Component | Content |
| --- | --- |
| **Sprint Goal** | Learners reopen their latest valid lesson after signing in on another device. |
| Item 1 | Display the latest lesson for the signed-in account with active access rights. |
| Item 2 | Open the right lesson via the “Resume learning” button. |
| Item 3 | Cleanly handle missing progress or progress-read service failures. |
| Technical plan | Check API, build UI flow, integrate, test permissions and regression. |
| Risks | Legacy progress data, expired access rights; confirm rules with Product Owner. |

When item 3 proves larger than expected, Developers and the Product Owner can discuss **how to reach the Sprint Goal**, adapt the plan, and keep forecasts transparent. Never hide unfinished work or quietly skip tests to claim “on plan.”

### Sprint Goal Differs from “Completing the Whole List”

A Sprint Goal is **one shared objective** creating coherence across items. It offers flexibility regarding the **exact work needed** to meet the goal. If a team sets the Sprint Goal to “Close tickets A, B, C, D,” they will struggle to decide what to preserve when feedback arrives.

Nor is the Sprint Goal identical to the Product Goal; the Product Goal is typically broader and spans multiple Sprints, whereas the Sprint Goal is **one concrete step** toward that destination.

## 12. Increment and Definition of Done: Quality Defines “Complete”

An **Increment** is a concrete stepping stone toward the Product Goal, additive to all prior Increments and **thoroughly verified to work together**. A Sprint may produce **multiple Increments**. Work is only considered part of an Increment when it meets the **Definition of Done**.

### What Is Definition of Done?

The **Definition of Done (DoD)** is a formal description of the state of the Increment when it meets the quality measures required for the product. It creates **transparency around quality and completion conditions**.

- If the organization has a **required DoD standard**, every Scrum Team must follow it as a minimum.
- If no organizational standard exists, the Scrum Team creates a DoD appropriate for the product.
- If multiple Scrum Teams work on the same product, they must **mutually define and comply with the same DoD** for that product.

**Illustrative DoD example** for an online learning product:

- Feature integrates with the existing product and works per applicable acceptance criteria.
- Critical and relevant regression tests pass; release-blocking critical defects are resolved per product standards.
- Access control, data security, and progress integrity requirements are met.
- Necessary observability, configuration, deployment, or rollback changes are prepared and verified.
- Mandatory user, maintenance, or compliance documentation is updated when impacted.

This is **not a default Scrum DoD**. Every product must define standards from its context, obligations, and risks. DoD must never become a ceremonial checkbox.

### How Does Acceptance Criteria Differ from DoD?

| Acceptance Criteria | Definition of Done |
| --- | --- |
| Describes **specific behavior of one Product Backlog Item** | Describes **shared quality standards** for an Increment to be considered complete |
| Example: “Account B cannot see A's progress” | Example: “Relevant access-control tests must pass per quality norms” |
| Varies by each story's needs and scope | Establishes a shared, transparent, consistent product standard |
| Supports confirming requirement content | Determines when output truly constitutes an Increment |

If a Product Backlog Item does not meet DoD, **it cannot be considered part of an Increment** and should not be presented as Done work at the Sprint Review; it returns to the Product Backlog for future consideration. A prototype may be used for discovery, yet must never be disguised as a quality-compliant Increment.

### Example of Checking a “Done” Claim

A team reports:

> “The ‘Resume learning’ button UI is finished and demoable, yet the API returns the wrong account in one edge case; permission tests haven't passed yet.”

Correct conclusion: the UI **may have completed some tasks**, yet the feature **does not meet DoD** and has not produced a completed Increment within the stated scope. The team must fix, test, and stay transparent with the Product Owner—never using completed task counts as a measure of product completeness.

## 13. One Sprint from Start to Finish: Connecting Every Component

### Context

A Scrum Team developing an online learning platform:

- **Product Goal:** Learners can return to lessons conveniently without losing progress.
- **Product Owner:** Analyzes needs, orders Product Backlog by value and risk.
- **Developers:** Possess development, testing, UX, and integration skills needed to build Increments.
- **Scrum Master:** Helps the Scrum Team use Scrum effectively and clears collaboration impediments.

### Illustrative Progression

| Time / Event | Accountability and Action | Artifact / Commitment Used | What Is Inspected or Adapted |
| --- | --- | --- | --- |
| **Before Sprint** | Product Owner refines and orders items with Developers and stakeholders | Product Backlog / Product Goal | What value comes first, which questions remain open |
| **Sprint Planning** | Scrum Team picks Sprint Goal; Developers select feasible items and plan | Sprint Backlog / Sprint Goal; DoD as quality baseline | Why the Sprint is valuable, what to do, and how |
| **During Sprint** | Developers build, integrate, test; consult Product Owner when new rules surface | Sprint Backlog; Increment / DoD | Whether technical and business assumptions hold |
| **Daily Scrum** | Developers inspect progress toward Sprint Goal and adapt plan | Sprint Backlog / Sprint Goal | Impediments, coordination needs, and next-day plan adjustments |
| **When a slice meets DoD** | Developers verify Increment integrates and is usable within scope | Increment / DoD | Whether the actual product meets quality standards |
| **Sprint Review** | Scrum Team and stakeholders inspect outcomes, feedback, and context | Increment / DoD; Product Backlog / Product Goal | What should change in product direction and backlog |
| **Sprint Retrospective** | Scrum Team identifies improvements in collaboration, engineering, and quality | Effectiveness, process, DoD when appropriate | How to deliver value better next Sprint |

### Mid-Sprint Incident Scenario

On day four, a tester finds that progress-saving requests can write duplicates under flaky connections.

1. **Transparency:** Developers log the defect, impact scope, reproduction steps, and test status on the Sprint Backlog or shared tool.
2. **Inspection:** During technical discussion and Daily Scrum, Developers assess how the bug affects the Sprint Goal and DoD.
3. **Adaptation:** Developers adjust implementation and add tests; the Product Owner joins if scope or work order needs adjustment.
4. **Scrum Master role:** Helps the team clear coordination impediments with other systems/teams if any, without deciding technical fixes for Developers.
5. **Result:** Only once behavior is correct, tested, and meets DoD does the feature form a completed Increment.

At the Sprint Review, users may suggest resuming exact video timestamps. The Product Owner reviews evidence and adjusts the Product Backlog. In the Sprint Retrospective, the team might adopt testing retry scenarios earlier for data-mutating stories.

**The loop takes shape:** goals guide work → Increments provide evidence → review adapts the product → retrospective adapts team capability.

## 14. Decision Matrix: Where to Look When Problems Arise

| Situation | Leading Accountability | Appropriate Event or Interaction | Artifact / Commitment to Check |
| --- | --- | --- | --- |
| A stakeholder wants to add an off-goal feature | Product Owner manages backlog order | Direct discussion; Sprint Review when appropriate | Product Backlog / Product Goal |
| Team is unsure why items were picked for the same Sprint | Scrum Team clarifies objective; Developers plan | Sprint Planning or immediate follow-up chat | Sprint Backlog / Sprint Goal |
| In-progress work is blocked by an API | Developers act to unblock; Scrum Master aids coordination effectiveness | Daily Scrum and immediate outreach to relevant owners | Sprint Backlog / Sprint Goal |
| A story demos fine yet has a permission bug | Developers uphold DoD | Inspect/test immediately; do not wait for Review | Increment / Definition of Done |
| Users do not find the new feature helpful | Product Owner reviews value; Scrum Team learns with stakeholders | Sprint Review and user research | Increment; Product Backlog / Product Goal |
| Daily Scrum drags into a status-reporting call | Scrum Master coaches Scrum understanding; Developers change usage | Sprint Retrospective or early improvement chat | Sprint Goal, Sprint Backlog, collaboration effectiveness |
| Many items are labeled “Done” yet unintegrated | Developers own quality; Scrum Team aligns on DoD | Inspect true state; improve at Retrospective | Increment / Definition of Done |
| Team constantly switches tasks for new ideas | Product Owner clarifies priorities; Developers protect focus; Scrum Master supports | Refinement, Sprint Planning, Review; interact as needed | Product Goal, Sprint Goal, both backlogs |

**Note:** Never wait for a formal event to react to a security flaw or production incident. Scrum events add a cadence of inspection, never restricting communication, learning, or responsible action to a single time slot.

## 15. Common Misconceptions About Component Relationships

| Misconception | Why Wrong or Incomplete | Proper Understanding |
| --- | --- | --- |
| **“The Scrum Master is a project manager assigning tasks and reporting status.”** | Scrum Master is accountable for establishing Scrum and team effectiveness, not replacing Developer self-management | Supports improvement, coaching, and removing impediments; team self-organizes execution. |
| **“The Product Owner alone decides the Sprint Backlog.”** | Developers are accountable for creating the Sprint plan; Sprint Planning is collaborative | Product Owner maximizes value and manages Product Backlog; Developers pick feasible work and how to do it. |
| **“Daily Scrum is individual reporting to the Scrum Master.”** | Contradicts the purpose of inspecting progress toward the Sprint Goal | Developers use 15 minutes to adapt their plan and coordinate. |
| **“Sprint Review is an approval gate required before deploying.”** | Review is not a mandatory release gate | Increments may be delivered before Review if qualified; Review is for joint inspection and adaptation. |
| **“Retrospective is just for sharing feelings.”** | Insufficient without finding opportunities to raise effectiveness and quality | Inspect the work system and select practical, trackable improvements. |
| **“The Product Backlog must be written in full detail from day one.”** | Backlog is an emergent, continuously evolving list; distant items may never be selected | Refine to the degree needed for decisions and risk. |
| **“The Sprint Backlog is an immutable contract.”** | Developers' plan adapts as more is learned | Keep the Sprint Goal; consult Product Owner if scope needs negotiation. |
| **“The Sprint Goal is just the sum of ticket titles.”** | Fails to create a shared objective to guide trade-offs under change | Write a meaningful goal reflecting value needed in the Sprint. |
| **“Code complete or demoable means the Increment is Done.”** | Increment must meet DoD and work with prior Increments | Make transparent what meets standard, what is missing, and risks. |
| **“Acceptance Criteria are the DoD.”** | AC is story-specific; DoD is the shared quality standard of the Increment | Use both to avoid missing quality or duplicating formalities. |
| **“Each Sprint must release once at Review.”** | Scrum allows multiple Increments per Sprint and delivery before Review | Distinguish creating Increments, delivering Increments, and Review timing. |
| **“Refinement is the sixth Scrum event.”** | Refinement is an ongoing activity, not a formal event | Pick timing/format so necessary items stay clear enough. |
| **“Success means velocity rises every Sprint.”** | Velocity does not directly measure value or quality and can be gamed | Look at Increments meeting DoD, outcomes, quality, and adaptability. |

## 16. Applied Exercises

### Exercise 1 — Match Artifacts and Commitments

Match each item on the left with the appropriate commitment:

| Artifact | Commitments to Choose From |
| --- | --- |
| A. Product Backlog | 1. Definition of Done |
| B. Sprint Backlog | 2. Product Goal |
| C. Increment | 3. Sprint Goal |

**Answer:** A–2, B–3, C–1. Also explain **why** each commitment is needed to inspect its corresponding artifact.

### Exercise 2 — Who Holds Accountability?

Given these statements:

1. “We need to reorder the Product Backlog after customer feedback.”
2. “We must decide how to test and integrate to meet DoD.”
3. “The Daily Scrum has turned into a management status meeting.”
4. “We need to pick a Sprint Goal based on value and real capacity.”

**Task:** identify the leading accountability and who must collaborate; do not answer by assigning everything to one person.

**Hint:** (1) Product Owner; (2) Developers; (3) Scrum Master supports Developers and Scrum Team to improve; (4) whole Scrum Team collaborates, Developers create the Sprint Backlog.

### Exercise 3 — Selecting Events for Each Question

A team has these needs:

- Review the Increment and user feedback to adapt the backlog.
- Inspect why integration bugs keep appearing late and choose an improvement action.
- Craft the Sprint Goal, select items, and create an execution plan.
- Check today's progress toward the Sprint Goal and clear blockers.

**Task:** match with Sprint Review, Sprint Retrospective, Sprint Planning, and Daily Scrum. Explain what information must be transparent at each event and **what decision** can be made.

### Exercise 4 — Is an Item Truly Done?

Story: “Learner reopens the latest lesson from the homepage.” The Developer finished the UI and demoed it successfully, yet:

- The case where account A lost course access rights has not been tested.
- The API occasionally returns account B's data when a session expires.
- CI is failing on several key integration tests.

**Task:** determine status against DoD; state what Developers must do, what the Product Owner needs to know, and how the Scrum Master can help if systemic impediments exist. Should it be presented as a completed Increment at Sprint Review?

**Hint:** Do not consider the item at DoD while access-control issues or key tests fail. A prototype may be discussed for learning if status is transparent, yet never relabel it Done to dress up reports.

### Exercise 5 — Simulating a Sprint

Assign roles: Product Owner, Scrum Master, Developers, and two stakeholders. Use the Product Goal:

> “Help learners resume lessons conveniently and reliably.”

In 30 minutes:

1. **5 min:** Product Owner describes goal, backlog, and priority order.
2. **7 min:** Scrum Team defines a Sprint Goal; Developers select items and sketch a Sprint Backlog.
3. **5 min:** Simulate Daily Scrum after a new API bug appears; specify the adapted plan.
4. **6 min:** Simulate Sprint Review with achieved results and user feedback; Product Owner updates backlog order.
5. **5 min:** Simulate Retrospective; pick one technical or collaboration improvement.
6. **2 min:** Verify whether each item called Done truly meets DoD.

**Evaluation criteria:** Product Goal and Sprint Goal are distinguishable; Sprint Backlog is created by Developers; feedback drives decisions; Increment status is not exaggerated; participants understand their accountabilities.

### Exercise 6 — Finding Breaks in the Empirical Loop

A team holds all five events, yet every Sprint shows these symptoms:

- The Product Owner only takes priorities from an executive and does not explain a Product Goal.
- Developers receive pre-assigned tasks and do not participate in planning.
- Sprint Review shows only completion-percentage slides.
- Critical defects are left off reports because “it's not time yet.”
- The Retrospective produces no changes.

**Task:** point out at least five places where **accountabilities, events, artifacts, or commitments** are disconnected. Propose one feasible action for each and signals/metrics verifiable after two Sprints.

**Hint:** Do not solve by adding more meetings. Restore self-management, make DoD and Sprint Goal transparent, inspect real Increments, and turn new information into backlog/improvement decisions.

## 17. Checklist for Operating Scrum as a System

Before or after a Sprint, a Scrum Team can ask itself:

- [ ] Is there **one Product Goal** guiding product decisions?
- [ ] Is the Product Backlog ordered and transparent enough to explain value, risk, and dependencies?
- [ ] Does the Product Owner genuinely have authority and accountability for Product Backlog ordering?
- [ ] Do Developers have the authority and skills to plan, adapt work, and build quality Increments?
- [ ] Is the Scrum Master helping Scrum be understood and enacted effectively, rather than acting as a ticket dispatcher?
- [ ] Does Sprint Planning create a **Sprint Goal, selected items, and plan** rather than just a task list?
- [ ] Does the Daily Scrum help Developers inspect progress toward the Sprint Goal and adapt their plan?
- [ ] Is the Increment verified and compliant with the **Definition of Done** before being called complete?
- [ ] Does the Sprint Review inspect real results, feedback, new context, and Product Backlog impact?
- [ ] Does the Sprint Retrospective create tracked quality and effectiveness improvements?
- [ ] Does everyone distinguish **Product Goal, Sprint Goal, and Definition of Done**?
- [ ] Is releasing understood not to be restricted solely until after Sprint Review?
- [ ] Are security, privacy, data, and mandatory obligations still properly handled?
- [ ] When new information arrives, does someone have authority to decide and act adaptively in time?

Never use this checklist to assign a “Scrum score” to compare teams. It is a tool to spot **missing links** across transparency, inspection, and adaptation.

## 18. Key Takeaways

- **Three accountabilities:** Product Owner maximizes product value and manages the Product Backlog; Developers plan, create Increments meeting DoD, and adapt toward the Sprint Goal; Scrum Master helps establish Scrum and improve Scrum Team effectiveness.
- **Five events:** The Sprint contains Sprint Planning, Daily Scrum, Sprint Review, and Sprint Retrospective; each creates an inspect-and-adapt opportunity with a distinct purpose.
- **Three artifact–commitment pairs:** **Product Backlog → Product Goal**, **Sprint Backlog → Sprint Goal**, **Increment → Definition of Done**.
- **The Sprint Goal creates focus:** Detailed plans can change as learning grows, without endangering the Sprint objective or lowering quality.
- **The Increment is substantive evidence of progress:** Demoable code is not enough; completed work must meet DoD and work with the existing product.
- **Review and Retrospective complement each other:** One inspects product outcomes and direction; the other improves how the team creates value.
- **Empiricism is the connecting thread:** Transparent artifacts enable accurate inspection, accountable people use those findings to adapt, and events provide the regular cadence for coordination.

When a Scrum Team “does all of Scrum” yet still fails to deliver value, the question to ask is not “Have we held enough meetings?”, but rather: **“Are goals, plans, quality, and results consistently visible—and can accountable people use that information to make better decisions?”**

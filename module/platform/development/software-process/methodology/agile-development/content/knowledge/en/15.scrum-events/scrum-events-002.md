# Sprint Planning: Goal, Work Selection, and Delivery Plan

In Scrum, a Sprint should not start with the simple question: "Who will take which ticket?". Merely splitting a task list among individuals may let a team finish many isolated items without producing a meaningful outcome for the product. **Sprint Planning** helps the entire Scrum Team align on **why this Sprint is valuable, what work can be Done, and how the team plans to perform it**.

For example, a team building an online learning platform wants to reduce the friction of learners searching for the lesson they were last taking. The Product Owner has a Product Backlog containing proposals for a "Continue Learning" button, cross-device sync, email reminders, and behavioral analytics. Good Sprint Planning does not try to stuff in as many items as possible; it selects a valuable **Sprint Goal**, balances capacity and risk to create **Increments meeting the Definition of Done**, and prepares a plan good enough for Developers to start and adapt during the Sprint.

This lesson belongs to the **Scrum Events** chapter in the **AGILE_DEVELOPMENT** module, connecting Agile values with early feedback, incremental product delivery, user stories, Product Backlog, Scrum, Kanban, XP, and workflow measurement. The focus is practicing Sprint Planning in the true spirit of Scrum: shared direction, realism about completion capacity, and the freedom to adapt as new things are learned.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain the purpose, participants, timebox, and outputs of Sprint Planning according to the Scrum Guide.
2. Distinguish the three topics **Why — What — How** and express them as a **Sprint Backlog** usable in daily work.
3. Write a Sprint Goal that connects the Product Goal to the Sprint's value without equating the goal to a ticket list.
4. Explain the accountabilities of the Product Owner, Developers, and Scrum Master when selecting Product Backlog Items (PBIs), planning, and handling dependencies.
5. Use realistic capacity, Definition of Done, work data, risks, and uncertainty to choose an appropriate scope.
6. Facilitate a practical Sprint Planning session with guiding questions, illustrative tables, an actionable plan, and readiness checks.
7. Avoid anti-patterns such as enforcing story-point quotas, top-down task assignment, turning the Sprint Goal into a checklist, or cutting quality when time runs out.

## 2. Where Does Sprint Planning Fit in Scrum?

Scrum is a lightweight framework that helps people generate value through adaptive solutions for complex problems. Scrum is founded on **empiricism** — making decisions based on what is observed — along with three pillars: **transparency, inspection, and adaptation**.

A Sprint has a fixed length of **one month or less**. A new Sprint starts immediately after the conclusion of the previous Sprint. During the Sprint, the Scrum Team works toward a Sprint Goal and creates Increments meeting the Definition of Done. Scrum events establish a cadence for the team to inspect and adapt:

~~~mermaid
flowchart LR
    A["Product Goal<br/>and Product Backlog"] --> B["Sprint Planning<br/>Why · What · How"]
    B --> C["Sprint Goal<br/>and Sprint Backlog"]
    C --> D["Developers create Increment<br/>inspect/adapt daily"]
    D --> E["Sprint Review<br/>inspect product with stakeholders"]
    E --> F["Sprint Retrospective<br/>improve ways of working"]
    F --> G["Next Sprint"]
    G --> B
    D -. "Increment meeting Done<br/>can be released early" .-> H["Users and feedback"]
    H -. "New information" .-> A
~~~

This is a relationship diagram, not a rigid rule that feedback may only be collected at the end of the Sprint. An Increment meeting the Definition of Done can be released before the Sprint Review; discussion, inspection, and adaptation happen continuously.

**Sprint Planning initiates the Sprint** by laying out the work to be performed. It is not meant to lock every detail through the final day, nor is it a session where a manager assigns tasks to each member.

### How Long Is This Event Timeboxed?

According to the *2020 Scrum Guide*, Sprint Planning is timeboxed to a **maximum of 8 hours for a one-month Sprint**. Shorter Sprints usually have shorter Sprint Planning. This is an **upper limit**, not a requirement to use all eight hours or a mandatory formula for scaling duration proportionally.

For instance, a team on a two-week Sprint might hold a 2–3 hour session if information has been well prepared. Another team might need longer to work through high uncertainty, provided the session remains genuinely useful and within an appropriate limit. There is no official Scrum rule saying "a two-week Sprint must meet for exactly 4 hours."

## 3. The Three Mandatory Topics of Sprint Planning: Why, What, How

The Scrum Guide structures Sprint Planning around three topics. They are **interrelated, not three mandatory separate meetings**.

| Topic | Question | Primary contributors | Outcome to clarify |
| --- | --- | --- | --- |
| **Why — Why is this Sprint valuable?** | How can the upcoming Sprint move the product closer to the Product Goal? | Product Owner proposes value; whole Scrum Team collaborates to craft the Sprint Goal | A clear **Sprint Goal** usable for guidance when changes occur |
| **What — What can be Done?** | Which PBIs can reach Done in this Sprint given current capacity and knowledge? | **Developers select PBIs** through discussion with the Product Owner | Selected set of PBIs reflecting a realistic forecast and value |
| **How — How will the chosen work get done?** | What is the way to create an Increment meeting the Definition of Done? | **Developers plan the work** and organize execution | An actionable plan covering dependencies, testing, integration, and risks |

The combined output is the **Sprint Backlog**, consisting of:

1. **Sprint Goal — Why:** shared purpose, the commitment providing direction for the Sprint.
2. **Selected Product Backlog Items — What:** the scope Developers forecast they can complete.
3. **Actionable plan — How:** how Developers intend to create Increments meeting the Definition of Done.

The Sprint Backlog is a **plan by and for the Developers**, visible in real time. It is updated throughout the Sprint as the team learns more; it is not an immutable contract signed at Sprint Planning.

## 4. Preparing Before Sprint Planning Starts

A separate "pre-planning" meeting or fixed template is not strictly required. However, Sprint Planning is far more effective when the Scrum Team has clarified key information.

| Item to prepare | Purpose | How to check |
| --- | --- | --- |
| **Current Product Goal** | Maintain value direction beyond a single Sprint | The Scrum Team understands what product state they are aiming for |
| **Ordered Product Backlog** | See the most valuable options to consider | The Product Owner can explain why top items are prioritized |
| **Input from Sprint Review and users** | Avoid planning on stale assumptions | Necessary metrics, feedback, and evidence limits are available |
| **Key PBIs refined enough** | Enable discussion of scope, examples, and risks | Developers understand desired behavior, key rules, and open questions |
| **Definition of Done** | Judge what scope can be delivered with proper quality | Applicable organizational/Scrum Team standards are clear |
| **Upcoming Sprint capacity** | Avoid pulling work as if everyone has 100% feature time | Leave, operations, dependencies, support, and real capacity are known |
| **History and flow state** | Ground forecasts in reality | Past Done PBIs, throughput, cycle time, and blocked items can be referenced |
| **Major risks and dependencies** | Avoid choosing scope on unfounded assumptions | Systems, stakeholders, or decisions that could cause delays are known |

### Refinement Is Not a Mandatory Timeboxed Scrum Event

**Product Backlog refinement** is the ongoing activity of breaking down and further defining PBIs into smaller, more precise items, adding details and estimates if the team finds them helpful. The Scrum Guide does not mandate a fixed-hour refinement meeting, nor require every PBI to have complete specification documents before Sprint Planning.

A **Definition of Ready (DoR)** may be a team working policy, but **it is not an official artifact or commitment in the Scrum Guide**. A "ready" checklist should not become a rigid bureaucratic gate preventing the team from learning through uncertain work. For overly vague PBIs, clarify them or narrow the scope rather than pretending they are understood.

## 5. Who: Who Participates and Who Holds Decision Authority?

**The entire Scrum Team participates in Sprint Planning:** Product Owner, Scrum Master, and Developers. The Scrum Team may invite other people to attend to provide advice or needed context.

| Accountability | Contribution in Sprint Planning | Should avoid |
| --- | --- | --- |
| **Product Owner** | Ensure attendees are prepared to discuss the most important PBIs and their link to the Product Goal; propose how the Sprint increases product value; explain priorities, business conditions, and negotiate scope | Deciding on Developers' behalf how many PBIs can be finished or assigning technical tasks |
| **Developers** | Co-create the Sprint Goal; **select PBIs** through discussion with the Product Owner; assess capacity, risks, and Definition of Done; **design the delivery plan** | Over-committing to meet quotas; treating unfinished PBIs as Done |
| **Scrum Master** | Help everyone understand and practice Scrum, ensure the event is positive, productive, and within the timebox; help remove collaboration impediments | Becoming the task dispatcher or forcing all teams into one planning template |
| **Invited advisors** | Provide insight on users, design, security, dependencies, operations, or product | Replacing the Scrum Team's selection and planning accountabilities |

**The Product Owner maximizes value and manages the Product Backlog; Developers forecast scope and self-organize how to create the Increment.** These two accountabilities complement each other. Neither should use job title authority to override evidence or the other's expertise.

If an organization has engineering managers, project managers, or people managers, they still have roles around resourcing, policy, and removing impediments. However, those roles do not automatically become new accountabilities inside the Scrum Team, nor should they turn Sprint Planning into a managerial task-assignment meeting.

## 6. WHY — Crafting a Sprint Goal That Makes the Sprint Valuable

The **Sprint Goal** is the single objective for the Sprint; it is the commitment tied to the Sprint Backlog. The goal helps the Scrum Team understand why the selected work matters and allows flexibility in execution as new information arises.

In Sprint Planning, the Product Owner **proposes** how the product could increase its value and utility in the current Sprint. The **whole Scrum Team then collaborates to define a Sprint Goal**, and the Sprint Goal must be finalized prior to the end of Sprint Planning.

### Examples Distinguishing Weak and Strong Sprint Goals

| Wording | Assessment | Why? |
| --- | --- | --- |
| "Complete 20 story points" | Weak | Measures estimation volume; says nothing about users or outcomes |
| "Finish PBI-12, PBI-18, PBI-23" | Weak | Copies an item list; hard to choose alternatives if scope shifts |
| "Implement API, UI, and database" | Weak | Describes technical layers, not user behavior or value created |
| "Allow logged-in learners to resume their exact in-progress lesson from the course page on the same device, protecting personal progress" | Good in illustrative context | Names target user, useful behavior, boundaries, and key quality |
| "Reduce friction for new learners continuing to their second lesson; verify by observing a pilot cohort" | Promising if measurement fits | Connects product need to learning; needs clarity on what the Increment will provide |

There is no mandatory syntax for a Sprint Goal. A goal should be **concise, understandable, valuable, and flexible enough** for Developers to renegotiate scope details while preserving shared intent.

### How Does Sprint Goal Differ from Product Goal and Definition of Done?

| Commitment | Tied to artifact | Purpose |
| --- | --- | --- |
| **Product Goal** | Product Backlog | Describes a future state of the product the Scrum Team is planning toward |
| **Sprint Goal** | Sprint Backlog | A shared objective creating focus and coherence within one Sprint |
| **Definition of Done** | Increment | Formal description of the Increment's state when it meets required quality standards |

Example: Product Goal is "Help new learners continue their learning path smoothly"; Sprint Goal is "Allow learners to reopen their in-progress lesson on the same device"; Definition of Done requires Increments to have necessary tests and quality. These are three distinct levels and do not replace one another.

### A Sprint Goal Is Not a Guarantee That Outcomes Jump Immediately

If a Sprint Goal relates to reducing learner friction, the team must still build a usable Increment and gather evidence. Seven-day retention may not have a long enough observation window by the end of the Sprint. Distinguish between **value objective**, **software delivered in the Sprint**, and **outcome evidence requiring continued tracking**; do not use an incomplete metric to declare success.

## 7. WHAT — Developers Select Product Backlog Items That Can Be Done

Once everyone understands where the Sprint's value lies, Developers discuss with the Product Owner to select **PBIs they can complete within the Sprint**. This is a **scope forecast**, not the Product Owner dictating a count or a manager assigning individual tickets.

### Factors to Consider

1. **Alignment with the Sprint Goal:** Does the selected PBI help achieve the shared outcome? If not, why is it needed this Sprint?
2. **Product Backlog ordering:** The Product Owner has ordered items by value, risk, and product direction; any change requires discussion.
3. **Actual capacity:** team members' leave, incident on-call, supporting other teams, onboarding, and mandatory duties.
4. **Size and clarity:** Are PBIs sliced small enough to form value slices, with key acceptance criteria and risks understood?
5. **Definition of Done:** Forecasts must include permissions, testing, integration, necessary deployment, and quality — not just coding hours.
6. **Dependencies:** Are external APIs, environments, designs, access rights, and decisions from other groups planned for?
7. **Historical data:** Number of Done PBIs, completion times, carried-over work, and changes in work mix or capacity.

### Example of Estimating Selection Capacity

Suppose a Scrum Team has four Developers in a two-week Sprint, but two rotate on incident on-call and one takes two days off. One cannot mechanically calculate "4 people × 10 days = 40 person-days for features." Known obligations, integration work, testing time, and real variability must be subtracted.

| Information | Illustrative example | Interpretation |
| --- | --- | --- |
| Previous two Sprints completed 5 and 4 roughly similar stories | Historical reference | Does not guarantee this Sprint will finish 4–5 stories |
| Next Sprint has partial staffing reduction | Lower capacity than some past Sprints | Be conservative with keeping the same forecast |
| One PBI integrates a new API with an external dependency | High uncertainty | Consider narrowing scope and verifying the dependency early |
| The Sprint Goal only needs one complete resume-learning flow | Vertical slice can be prioritized | No obligation to pack the Sprint with every available item |

**Velocity and story points are not mandatory Scrum metrics.** If a team uses story points for internal forecasting, keep them within the same team context and avoid treating points as a productivity commitment. Teams can also rely on throughput, cycle time, and Developers' practical judgment.

### Select Less, Yet Usable

A backlog item such as "Create progress storage table" rarely brings standalone value. Rather than pulling three technical-layer tickets as separate stories, Developers can select one vertical PBI: "Logged-in learners reopen their exact in-progress lesson from the course page." In the delivery plan, the team breaks it into UI, API, data, test, and monitoring tasks — all serving one verifiable behavior.

Choosing narrow scope **does not mean skipping safety requirements**. Authorization, protecting progress data, required tests, and the Definition of Done still apply to what is delivered.

## 8. HOW — Developers Define the Plan to Create an Increment

The Scrum Guide specifies that Developers **plan the work necessary to create an Increment that meets the Definition of Done**. They often decompose PBIs into smaller work items of one day or less for coordination convenience, though that is a **practical guideline rather than a rigid mandatory limit**. How PBIs are converted into an Increment is at the sole discretion of the Developers.

A practical plan should be clear enough for the team **to get started and know how to update it as new information arrives**.

### Essential Questions for the "How" Topic

| Question | Example for the "Continue Learning" feature |
| --- | --- |
| What is the end-to-end behavior? | Learner opens course page → sees button → clicks → opens the right lesson at saved position |
| Which components must coordinate? | UI, progress API, data layer, authentication, testing, monitoring |
| Mandatory rules? | Only view/edit current account's progress; block content when access expires |
| How will it be tested? | Has progress, no progress yet, expired access, corrupted data, navigation |
| When to integrate and verify? | Integrate frequently; automated tests starting from early slices |
| Which dependency goes first? | Progress contract API or test environment access |
| What needs early learning? | Can learners find the button? Is position restoration reliable enough? |
| What can be released when Done? | Same-device flow for an appropriate user group, with observability in place |

A strong planning approach is **standing up a thin end-to-end path early**, then expanding rules, tests, and polish. This lowers the risk of discovering on the final day that UI and API do not integrate.

### Example Breakdown of a Vertical PBI

~~~text
PBI: Learner resumes exact in-progress lesson
  ├─ Align on business examples, behavioral limits, and authorization
  ├─ Clarify progress read/write contract and test data
  ├─ Implement smallest runnable API + UI flow
  ├─ Test account isolation, invalid data, and lesson status
  ├─ Run CI, integration tests, and review per Definition of Done
  ├─ Log resume events and key errors per data policy
  └─ Verify end-to-end behavior and prepare user feedback
~~~

The lines below the PBI are **tasks Developers coordinate to execute**, not automatically separate user stories. The team can reorder, split, or merge tasks during the Sprint.

### The Plan Must Not Become "Predicting the Exact Future"

For uncertain components, the team should specify **early validation checks** and decision points. For example: "On day one, check whether the API returns valid learning positions under disconnect conditions. If not, talk with the Product Owner to adjust recovery scope and risk." There is no need to pretend to know the exact duration of every task from the start of the Sprint.

## 9. Sprint Backlog: The Concrete Output of Sprint Planning

The Sprint Backlog comprises the **Sprint Goal, selected PBIs, and an actionable plan for delivering them**. It emerges in Sprint Planning and is updated throughout the Sprint as Developers need in order to achieve the Sprint Goal.

~~~mermaid
flowchart TD
    A["Product Goal and Product Backlog"] --> B["Sprint Planning"]
    B --> C["Sprint Goal<br/>WHY — why"]
    B --> D["Selected PBIs<br/>WHAT — what"]
    B --> E["Developers' Plan<br/>HOW — how"]
    C --> F["Sprint Backlog<br/>plan by and for Developers"]
    D --> F
    E --> F
    F --> G["Inspect and update<br/>during the Sprint"]
    G -. "New information" .-> F
~~~

| Sprint Backlog component | Example | When can it be adjusted? |
| --- | --- | --- |
| **Sprint Goal** | "Eligible learners resume their in-progress lesson on the same device" | It is the guiding commitment; do not arbitrarily change the goal to legitimize whatever happened to get done |
| **Selected PBIs** | Resume flow; first-time start case; related signal measurement if fitting | Scope may be clarified and negotiated with the Product Owner as more is learned |
| **Delivery plan** | Order of API contract checks, auth tests, integration, safe release | Developers can update daily as work progresses |

During the Sprint, **no changes are made that would endanger the Sprint Goal**, **quality does not decrease**, and **scope may be clarified and renegotiated with the Product Owner** as more is learned. If the Sprint Goal truly becomes obsolete, the Scrum Guide provides that **only the Product Owner has the authority to cancel the Sprint**; that is an exception, not a reaction to every small difficulty.

## 10. Detailed Scenario: Sprint Planning for the "Continue Learning" Feature

All PBI names and numbers in this section are **hypothetical learning examples**, not metrics from an actual project.

### 10.1. Product Context

**Product Goal:** New learners can continue their learning path conveniently and reliably.

**Pre-Sprint feedback:** In several observation sessions, learners took many steps to find their current lesson again; the team lacked solid evidence on the effectiveness of reminder emails. Meanwhile, misreading progress across login sessions is a risk to prevent.

**Sprint:** Two working weeks; Scrum Team consists of a Product Owner, Scrum Master, and four Developers. Leave, operational on-call, and environment dependencies are discussed immediately when selecting scope.

### 10.2. Ordered Product Backlog

| PBI | Need / outcome | Status / risk | Consideration note |
| --- | --- | --- | --- |
| **PBI-101** | Learner with an in-progress lesson reopens the exact lesson from the course page | Flow described well enough; must ensure auth and valid data | Core of the Sprint Goal |
| **PBI-102** | Learner with no progress is guided to start the first lesson | Rules relatively clear; can be built independently with quality | Candidate if capacity remains |
| **PBI-103** | Record resume behavior and error signals per data policy | Needed to observe outcomes; must avoid sensitive data | Combine with main PBI or track separately per team setup |
| **PBI-104** | Learner continues across a different device | Sync and concurrent update risks | Should clarify/validate before committing to expand |
| **PBI-105** | Recover progress when offline | High technical and operational uncertainty | Not a first slice without safe handling |
| **PBI-106** | Send automated study reminder emails | Value not yet validated | Needs demand discovery, not necessarily priority build |

### 10.3. WHY — Choosing the Sprint Goal

The Product Owner proposes: "This Sprint we should help learners return to the exact spot where they stopped, rather than building an unvalidated reminder channel."

After discussion, the entire Scrum Team agrees:

> **Sprint Goal:** "Logged-in learners with valid course access can reopen their exact in-progress lesson from the course page on the same device, with personal progress protected."

The Sprint Goal focuses on an outcome users genuinely experience. It allows the team to change button design, storage mechanism, or task breakdown when new evidence emerges, while preserving the goal and quality.

### 10.4. WHAT — Developers Select Scope

Developers review actual capacity, known risks, and the Definition of Done, then discuss with the Product Owner to **select PBI-101**, paired with essential measurement and safeguards from PBI-103. PBI-102 can remain an option if the main part finishes with remaining capacity; PBI-104/105/106 are not promised to be Done this Sprint.

Reasoning behind this selection:

- PBI-101 directly serves the Sprint Goal.
- Starting with the single-device flow shrinks synchronization scope without skipping authorization and progress protection.
- Basic instrumentation enables observing users after release.
- Multi-device and offline work need technical uncertainty reduced before being pulled into a Sprint.

**Not selecting a PBI is not a failure.** The Product Backlog remains a prioritized list that evolves with feedback.

### 10.5. HOW — Outlining the Plan

| Illustrative stage | Planned Developer work | Check / signal criteria |
| --- | --- | --- |
| **Early Sprint** | Confirm business examples; verify progress storage, authorization, and environment | Small end-to-end path runs; major risks visible |
| **During build** | Build UI and API in vertical slices, run CI and test each change | Frequent integration; bugs caught early |
| **Expanding behavior** | Test in-progress, no-progress, and expired-access cases within scope | Mandatory cases handled properly |
| **Before calling Done** | Check acceptance criteria, Definition of Done, logs, and observability | Usable Increment, no cross-account progress leakage |
| **When safe to test** | Work with Product Owner to roll out to selected learner cohort | Data and observations on "Continue Learning" behavior |

This is an **initial plan**, not a rigid schedule forcing each row to finish on a fixed day. If the API fails correctness conditions, the team adapts execution and negotiates scope rather than dropping tests to keep progress charts pretty.

### 10.6. Summary Sprint Backlog

~~~text
SPRINT GOAL (Why)
  Eligible learners can open the exact in-progress lesson from the course page
  on the same device without exposing personal progress.

SELECTED PRODUCT BACKLOG ITEMS (What)
  PBI-101: End-to-end "Continue Learning" flow reaching Done
  Essential accompanying telemetry/checks from PBI-103
  PBI-102: dependent on capacity and Planning decision; not added implicitly to commitment

ACTIONABLE PLAN (How)
  Clarify rules & examples → validate data contract
  → implement UI/API slice → integrate & test continuously
  → check auth/edge cases → confirm Done
  → observe users, update information for Product Owner

RISKS / FOLLOW-UP
  Cross-device sync and offline are outside delivered scope,
  but must not cause data loss in the supported flow.
~~~

If PBI-102 is selected during Sprint Planning, it belongs in the Sprint Backlog; if it is merely a fallback candidate when spare time remains, keep it as a Product Backlog option rather than wording scope ambiguously.

## 11. Clarifying Acceptance Criteria and Definition of Done

Sprint Planning need not become a session to write every specification, yet the team must understand conditions well enough to forecast and start work. For PBI-101, concrete examples prevent arguments over "correct progress":

~~~gherkin
Feature: Resume in-progress lesson

  Scenario: Reopen in-progress lesson
    Given a learner is logged in and has valid access to course K
      And the learner is mid-way through lesson B in course K
      And the system has saved a valid learning position
    When the learner opens course page K and selects "Continue Learning"
    Then the system opens lesson B at the saved position
      And does not display progress belonging to another account

  Scenario: User no longer has course access
    Given the learner no longer has access rights to course K
    When the learner requests to reopen lesson B in course K
    Then the system does not return protected content of lesson B
      And displays an appropriate access-denied response
~~~

| Component | Question | Example |
| --- | --- | --- |
| **Acceptance criteria** | What specific behavior must this PBI satisfy? | Button opens right lesson; denies access when expired |
| **Definition of Done** | What shared quality standard makes an Increment Done? | Appropriate automated tests, review, integration, security, docs/monitoring per standards |
| **Outcome to monitor** | Does learner behavior improve after delivery? | Time to find lesson again, right-lesson open rate, progress errors |

A PBI satisfying acceptance criteria and Definition of Done does not automatically prove long-term business value. The team needs post-release product feedback to adapt further.

**Never defer security or data integrity to "next Sprint" if the current delivery could already cause harm.** Mandatory safeguards must exist in any Increment considered Done.

## 12. Balancing Capacity, Forecast, and Risk in Sprint Planning

Adaptive planning requires **conditional forecasting**, not turning forecasts into false certainty.

### Several Sources of Uncertainty

| Source | Signal | Appropriate handling |
| --- | --- | --- |
| **Unclear need** | Two people interpret "Continue Learning" as two different behaviors | Use examples, observe users, or narrow the story |
| **Technical risk** | Progress sync could overwrite on retry | Test risky scenarios early; consider a timeboxed spike |
| **Organizational dependency** | Need access to test environment or another team's API | Clarify owner, timing, and fallback options |
| **Variable capacity** | On-call rotation or member leave | Lower forecasted scope; do not "borrow" uncertain time |
| **Insufficient quality** | Red pipeline, unreliable test suite | Spend effort fixing quality conditions before declaring Done |
| **Scope growth** | Mandatory business rule discovered mid-Sprint | Talk with Product Owner to reorder scope while keeping Sprint Goal |

### Data Raises Questions, It Does Not Replace Developers' Decisions

If the past two Sprints completed 4 and 5 PBIs, that is reference context. Size, work type, understaffed weeks, technical debt, and Definition of Done must be understood before applying it to the new Sprint. When context shifts, using a naive average to force the team to pull five PBIs causes overload.

In Kanban systems, metrics like **WIP, throughput, cycle time, and work item age** help Developers spot blocked work and workflow variability. A Scrum Team can use these measures **within Scrum** to improve forecasting; the Scrum Guide neither forbids nor mandates a specific metric formula.

If longer-range forecasts are needed for the Product Owner, the team can express **a range or probability of hitting a milestone** grounded in relevant data; do not turn Sprint Planning into promising an exact date for unrefined epics.

## 13. Practical Sprint Planning: An Illustrative Session

For a two-week Sprint, below is a roughly **150-minute** (2.5-hour) example session. This is a practice illustration, **not mandatory sub-timeboxes in the Scrum Guide**.

| Part | Suggested time | Activity | Outcome |
| --- | ---: | --- | --- |
| **Product context and new feedback** | 15 min | Product Owner recalls Product Goal, Sprint Review changes, user data | Shared view of value opportunity |
| **Why: lock Sprint Goal** | 25 min | Discuss feasible goal, value, and boundaries; whole Scrum Team aligns | A Sprint Goal for guidance |
| **What: select PBIs** | 45 min | Developers discuss priorities, capacity, value, Done, and dependencies with PO | Reasonable selected PBIs |
| **Short break** | 10 min | Maintain focus, personal needs | Productive continuation |
| **How: delivery plan** | 45 min | Developers outline vertical flow, integration sequence, testing, risks, and coordination | Actionable initial plan |
| **Review full Sprint Backlog** | 10 min | Check goal, PBI list, plan, and open questions; confirm follow-up ownership | Transparency on knowns, unknowns, and next steps |
| **Total** | **150 min** |  |  |

The meeting does not always run strictly once through Why, What, How. While checking What, the team might notice the goal is too broad and revisit Why; while planning How, they might spot a heavy dependency and drop a PBI. **A few short loops inside the session are normal.**

### A Simple Facilitation Loop

~~~mermaid
flowchart TD
    A["Value and new feedback"] --> B["Draft Sprint Goal"]
    B --> C["Developers inspect capacity<br/>and select PBIs"]
    C --> D["Developers outline<br/>how to reach Done"]
    D --> E{"Are Sprint Goal and scope<br/>reasonable and clear?"}
    E -->|Not yet| F["Re-discuss goal,<br/>scope, or risks"]
    F --> B
    E -->|Yes| G["Finalize Sprint Backlog<br/>start Sprint"]
~~~

### Useful Questions Before Ending the Session

- If we had to explain this Sprint to a user in one sentence, what would we say?
- Do the selected PBIs combine into a meaningful Increment, or are they scattered tasks?
- What could make this forecast overly optimistic, and how will we see early signs?
- Does anyone outside the team need to make a decision? Who tracks that dependency?
- If results differ from expectations, what options remain while preserving the Sprint Goal and Definition of Done?
- Do Developers have enough clarity to start tomorrow and adapt the plan during the Sprint?

## 14. Sample Dialogue: Negotiating Scope Instead of Dictating

**Product Owner:** "Learner feedback shows many people fail to find their lesson again. I want this Sprint to deliver a usable 'Continue Learning' flow. What goal is feasible?"

**Developer A:** "We can complete the online flow on the same device. Cross-device sync still carries data-overwrite risk, so doing both together lowers the odds of reaching Done."

**Product Owner:** "Then prioritize the same-device flow, while making sure progress from another account is never exposed."

**Developer B:** "Authorization checks are mandatory from the start. I want to verify the data contract on day one and integrate UI early to avoid late bugs."

**Scrum Master:** "How should we phrase the Sprint Goal in terms of learner value? What dependencies need immediate action after Planning?"

**Developer C:** "We have a test environment waiting for access rights; I will coordinate with infrastructure. We are pulling one vertical PBI and clarifying the accompanying signal tracking."

**Product Owner:** "I agree with that ordering. If capacity remains after reaching Done, we can discuss suggesting the first lesson for new learners, without promising it upfront."

**Scrum Team:** "Sprint Goal: eligible learners can reopen their exact in-progress lesson from the course page on the same device, with personal progress protected."

A good conversation **does not need one person reading out the "right plan" to everyone**. It brings value, evidence, capacity, risk, and quality into one decision.

## 15. What Happens After Sprint Planning?

Finishing Sprint Planning does not mean the team stops planning until the next Sprint. The Sprint Backlog **emerges and changes throughout the Sprint**.

### Daily Scrum Helps Inspect and Adapt the Plan

The Daily Scrum has a **15-minute** timebox for **Developers** to inspect progress toward the Sprint Goal and adapt the Sprint Backlog as necessary. Developers can hold deeper technical discussions right after the Daily Scrum to solve problems. It is not a separate progress report for management.

### When Work Proves Harder Than Expected

Suppose on day three the team discovers legacy progress data contains invalid cases. Developers discuss with the Product Owner:

1. Is this a mandatory rule for a safe Increment?
2. Can other advanced scope be trimmed while still meeting the Sprint Goal?
3. Do we need extra coordination or dependency resolution?
4. How must Done criteria and test evidence be updated?

The team can change tasks, clarify scope, or renegotiate PBIs with the Product Owner. **Do not decrease quality and do not make changes that endanger the Sprint Goal.**

### When an Urgent Request Arrives Mid-Sprint

The Product Owner and Developers jointly assess value, urgency, impact on the Sprint Goal, operational duties, or security. Do not implicitly add every "urgent" request while keeping the entire old plan intact. If a critical incident demands immediate action, the team needs an appropriate handling policy; being transparent about forecast impact is a core responsibility.

### When a Done Increment Exists Before Sprint End

Scrum does not require waiting for the Sprint Review to release. If safety conditions are met, the product can be released for early feedback. Sprint Review remains an important occasion for the Scrum Team and stakeholders to inspect the product and decide Product Backlog adaptations.

## 16. Common Anti-Patterns in Sprint Planning

### 16.1. No Sprint Goal, Only a Ticket List

If ticket A has nothing to do with ticket B, the team cannot easily tell what to prioritize when changes hit. Establish a valuable shared goal, then select PBIs that support it.

### 16.2. Product Owner or Manager Assigns Every Task to Individuals

Developers are accountable for organizing work and planning how to create an Increment. Top-down assignment undermines self-management, hides risks, and makes adapting to new discoveries harder.

### 16.3. Using Story Points as a Required Quota

"Every Sprint must take at least 40 points" creates pressure to inflate estimates or skip testing. Story points are not a standardized productivity unit and Scrum does not require them.

### 16.4. Spending Nearly the Whole Meeting Estimating Without Discussing Why or How

Estimation aids communication around complexity, but cannot substitute for a Sprint Goal or an Increment delivery plan. If a PBI is too vague, clarify essential questions or narrow the slice.

### 16.5. Treating Sprint Planning as a "Scope Contract Signing"

In complex work, the team learns more during the Sprint. The Sprint Goal is the commitment; plans and scope can be updated within Scrum's boundaries. Rigidly holding every ticket despite new data is harmful.

### 16.6. Picking Easy Work to Report Many Done Tickets

Counting PBIs does not fully reflect value. One vertical slice enabling learners to resume an in-progress lesson can be more useful than many technical tasks "almost complete" yet unusable.

### 16.7. Ignoring the Definition of Done and Quality Work

Selecting scope based on coding hours while omitting testing, security, integration, and operability yields overly optimistic forecasts. Never call unfinished work an Increment simply because the Sprint ended.

### 16.8. Holding "Ritual Planning" with an Unrefined Product Backlog

Sprint Planning easily turns into aimless debate, though teams should not erect heavy paperwork barriers either. Practice ongoing refinement, invite knowledgeable people, and clarify **enough to make responsible selections**.

### 16.9. Filling 100% of Theoretical Capacity

People do not spend every workday coding: incidents, reviews, collaboration, and unforeseen changes occur. Forecast from realistic capacity and history, leaving room for quality and uncertainty.

### 16.10. Forgetting to Plan Feedback After the Increment

A Done feature can still fail to solve the user's need. Decide how to observe the product and collect feedback so the Scrum Team can adapt the Product Backlog, rather than merely counting closed tasks.

## 17. Special Situations and How to Handle Them

| Situation | Issue to make visible | Appropriate response |
| --- | --- | --- |
| **Product Owner unavailable or unable to clarify priorities** | Hard to determine value and select PBIs reasonably | Proactively arrange for the Product Owner to fulfill accountability; do not assume all items have equal priority |
| **A PBI carries major technical risk** | Developers cannot forecast reliably without validation | Split a smaller slice, run a timeboxed spike, or test integration early before expanding |
| **PBIs depend on one another** | Cannot build a vertical Increment if ordered poorly | Re-slice around user behavior and tackle key dependencies |
| **Team repeatedly overcommits and rolls work to next Sprint** | May stem from unclear goal, oversized scope, or blocked flow | Inspect capacity, PBI slicing, WIP, and Definition of Done; do not simply demand faster work |
| **An external fixed deadline exists** | Business/contract date differs from completion forecast | Discuss value-creating scope options, buffers, and risks; communicate honest confidence levels |
| **Sprint Goal becomes obsolete** | Goal no longer makes sense in the new environment | The Product Owner has authority to cancel the Sprint when needed; be transparent about reasons and replan |
| **Heavy unexpected operational support work** | Sprint Goal is frequently disrupted | Balance capacity and expedite policy; if work nature fits better, consider adding Kanban flow practices |

There is no single mechanism for every situation. The general principle is **transparency on risk, upholding quality, and collaborating within Scrum Team accountabilities**.

## 18. Connecting Sprint Planning with Kanban, XP, and Agile Thinking

Sprint Planning is a **Scrum event**; not every Kanban team holds Sprint Planning, and XP does not require an identical meeting. Even so, Scrum teams can learn and integrate complementary practices.

### Kanban Helps Understand Flow for Scope Selection

When a Scrum Team tracks **WIP, throughput, cycle time, and work item age**, Developers see blocked items, capacity variability, and completion trends clearly. These signals prompt questions: "How many slices can we select next Sprint and still reach Done?", "Is a review bottleneck making the plan too optimistic?". Appropriate WIP limits help finish what has started before pulling more work.

### XP Keeps the "How" Plan Adaptable

A valuable Sprint Goal is hard to achieve if code breaks whenever modified. **TDD, refactoring, pair programming, continuous integration, and small releases** shorten technical feedback loops. Developers can intentionally build integration tests, early vertical paths, and refactoring into their delivery plan — not treat them as things to do "if time remains."

### Agile Keeps Goal Selection Grounded in Value, Not Ritual

Sprint Planning creates the cadence to **set useful goals and craft adaptable plans**. Agile values show up when the Scrum Team genuinely collaborates, delivers usable Increments, gets early feedback, and adapts based on evidence. Finishing a meeting on time does not mean the Sprint succeeded if the product produces no value afterward.

## 19. Practice Exercises

### Exercise A — Classifying Why, What, How

Classify each statement as **Why**, **What**, or **How**:

1. "In-progress learners can return to the exact lesson without manually browsing lists."
2. "Select PBI-101 for the resume-learning flow and essential behavior tracking."
3. "Test unauthorized-account access before exposing to the pilot group."
4. "Do not select offline sync yet because data-loss risk remains high."
5. "Define the progress API contract and integrate UI as soon as the first slice exists."

**Hint:** (1) expresses Why as a valuable outcome; (2) belongs to What; (3) and (5) belong to How (while also being required quality conditions); (4) supports the What decision based on risk.

### Exercise B — Rewriting a Sprint Goal

A Scrum Team wrote: "Finish 32 story points; build three endpoints, two screens, and one database table."

Rewrite it as a Sprint Goal showing a user/customer-observable outcome. Then answer:

- Which PBIs could jointly serve that goal?
- If an advanced endpoint is not needed for the initial flow, how could scope be adjusted?
- Which quality standards must never be skipped?
- What feedback will the team observe to decide what comes next?

**Hint:** A strong Sprint Goal focuses on **useful behavior and clear boundaries**, such as "Logged-in learners safely reopen their exact in-progress lesson," rather than describing work volume.

### Exercise C — Selecting PBIs Under Reduced Capacity

Suppose Developers normally complete 4–5 roughly similar PBIs in a two-week Sprint, yet the next Sprint includes two days of leave for one member and an uncertain on-call duty. The Product Backlog contains:

| PBI | Description | Risk |
| --- | --- | --- |
| A | Same-device resume-learning flow, already clarified | Low to medium if authorization is ensured |
| B | Suggest first lesson when no progress exists | Low |
| C | Offline sync | High, unvalidated |
| D | Personalized reminder email content | Unproven value |
| E | Finalize resume-learning behavior telemetry | Requires data and privacy coordination |

Propose a **Sprint Goal**, PBIs to select, the first risk to address, and what stays in the Product Backlog. There is no obligation to match a historical ticket count; justify choices using value, capacity, dependencies, and Done.

### Exercise D — Mid-Sprint Changes

On day four, Developers discover progress data allows one account to read another account's records if an unchecked ID is passed. Meanwhile, a stakeholder wants to add reminder emails.

1. What must be resolved before calling the Increment Done?
2. What should Developers and the Product Owner discuss regarding scope?
3. Is the Sprint Goal still meaningful?
4. When would Sprint cancellation be considered?
5. How should the team adjust testing, monitoring, or refinement to prevent recurrence?

**Hint:** The authorization flaw is mandatory to fix within the supported flow; it cannot be skipped for time. Reminder emails should be evaluated against the Sprint Goal rather than added automatically to scope.

### Exercise E — Sprint Planning Simulation

Split into three groups representing Product Owner, Developers, and Scrum Master. Within a **45–60 minute simulated timebox**, clarify:

1. The Product Goal and product opportunity this Sprint should pursue.
2. A Sprint Goal expressible in one or two sentences.
3. PBIs Developers select and reasons for leaving risky items out.
4. A How plan featuring an end-to-end slice, testing, integration, dependencies, and open questions.
5. Full Sprint Backlog contents; conditions that would trigger mid-Sprint adaptation.

Evaluate results by **how clearly the plan can be explained and used**, not by sticky-note or story-point counts.

## 20. Checklist Before Ending Sprint Planning

- [ ] The entire Scrum Team is present and understands the event's purpose.
- [ ] The Product Owner provided Product Goal context, priorities, and key feedback.
- [ ] The Scrum Team collaborated to define a **valuable Sprint Goal**, not a list of ticket names.
- [ ] Developers discussed with the Product Owner to **select PBIs** feasible to reach Done.
- [ ] Real capacity, leave, incidents, dependencies, and historical variation were considered.
- [ ] Key PBIs are clear enough on behavior, rules, and acceptance criteria.
- [ ] Everyone knows the **Definition of Done** and mandatory quality conditions.
- [ ] Developers created an actionable How plan covering integration, testing, and early feedback.
- [ ] Major technical, value, and dependency risks have owners and validation steps.
- [ ] The Sprint Backlog shows **Why, What, How** transparently to the Scrum Team.
- [ ] Scope forecasts or story points are not treated as ironclad guarantees.
- [ ] Tasks are not assigned top-down in place of Developers' self-management.
- [ ] There is a plan to collect user feedback and adapt the backlog once Increments exist.
- [ ] The Sprint Goal is finalized before Sprint Planning ends, within the appropriate timebox.
- [ ] The team understands the plan **can adapt during the Sprint**, without lowering quality or endangering the Sprint Goal.

## 21. Further Reading and Key Takeaways

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html): foundational source on Sprint Planning, Why–What–How topics, Sprint Goal, Sprint Backlog, Developer self-management, and Definition of Done.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/): core values on collaboration, working software, feedback, and adaptability.
- [The Kanban Guide](https://kanbanguides.org/): WIP, throughput, cycle time, and work item age metrics supporting forecasting and workflow management.
- Kent Beck and Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd ed. (2004): engineering practices keeping feedback loops short and software safe to change.

**Key takeaway:** Sprint Planning is not a task-dispatch session or a rigid contract on ticket counts. It aligns the Scrum Team on **Why: why the Sprint is valuable; What: which PBIs Developers forecast can reach Done; How: how Developers will build Increments meeting the Definition of Done**. The outcome is a Sprint Backlog that has both clear direction and room to adapt to new knowledge, helping teams deliver value early and improve continuously.

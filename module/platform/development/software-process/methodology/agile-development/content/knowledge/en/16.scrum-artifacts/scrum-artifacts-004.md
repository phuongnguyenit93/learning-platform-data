# Relationships Between the Three Artifacts and Transparency in Scrum

> **Key takeaway:** Scrum has three artifacts—**Product Backlog, Sprint Backlog, and Increment**. Each artifact comes with a corresponding commitment: **Product Goal, Sprint Goal, and Definition of Done**. They are not three isolated reporting files; together, they clarify **where the product needs to go, what the team aims to achieve in the Sprint, and what software is genuinely complete**. Only with reliable status can the Scrum Team and stakeholders inspect and adapt.

## 1. Learning Objectives

After this lesson, you can:

1. State the **three Scrum artifacts** and their **three corresponding commitments** accurately according to the Scrum Guide.
2. Explain how Product Backlog, Sprint Backlog, and Increment connect into a flow of value rather than acting as three independent lists.
3. Distinguish **transparency of direction, transparency of plan, and transparency of quality/outcomes**.
4. Identify the accountabilities of the Product Owner, Developers, and the whole Scrum Team when creating, maintaining, and inspecting information.
5. Use user stories, acceptance criteria, and Definition of Done for their right purposes without turning optional tools into mandatory Scrum rules.
6. Explain how new insights from Daily Scrum, Sprint Review, and product feedback loops reshape the backlog or Sprint plan.
7. Recognize signs of **false transparency**: tickets marked Done without adequate quality, a Sprint Goal reduced to ticket counts, or a Product Backlog disconnected from product goals.
8. Connect the three artifacts with Scrum, Kanban workflow data, and XP engineering practices in adaptive software development.

## 2. Why Examine Their Relationships Instead of Just Memorizing Artifact Names?

Suppose a Scrum Team is developing an online learning platform. The Product Owner notices many users register accounts yet fail to start their first lesson. During the Sprint, Developers implement a welcome screen, a lesson-launch link, progress saving, and related tests.

At the end of the first week:

- The **Product Backlog** holds many items related to helping learners start easily.
- The **Sprint Backlog** holds the items selected by the team along with the execution plan.
- Several features run on a Developer's machine, yet have not passed integration tests.

Looking at lists in isolation, the team might say: "We completed eight tickets." Yet more important questions are:

1. Do those eight tickets bring the product closer to the **Product Goal**?
2. Does the current plan help achieve the **Sprint Goal**?
3. Which parts actually meet the **Definition of Done** and become an **Increment**?
4. Is there new evidence requiring reordering the Product Backlog or adjusting the Sprint plan?

The three artifacts and three commitments answer different yet tightly linked questions. They uphold **transparency → inspection → adaptation** — the three pillars of empiricism in Scrum.

## 3. Overview: Three Artifacts and Three Commitments

| Artifact | Commitment | What Does It Make Transparent? | Central Inspection Question |
|---|---|---|---|
| **Product Backlog** | **Product Goal** | Work needed to improve the product and the future state to pursue | "Are we prioritizing the right work to move the product closer to the goal?" |
| **Sprint Backlog** | **Sprint Goal** | Why the Sprint is valuable, selected PBIs, and the plan Developers use to execute | "Given the current state, are we progressing toward the Sprint Goal?" |
| **Increment** | **Definition of Done (DoD)** | Product parts that are genuinely integrated, usable, and meet mandatory quality standards | "What is truly finished, working properly, and meeting quality?" |

Key distinctions:

- The **Product Goal** is not the entire Product Backlog; it is the future outcome giving direction to the backlog.
- The **Sprint Goal** is not the list of selected PBIs; it explains **why** those items are worth doing in the Sprint.
- The **Definition of Done** is not a completion percentage or a promise to test later; it is the quality bar defining when work has become an Increment.

Their relationship can be illustrated as follows:

~~~mermaid
flowchart TD
    PG["Product Goal: future state to reach"] --> PB["Product Backlog: ordered list of product work"]
    PB --> SP["Sprint Planning: choose goal and suitable work"]
    SP --> SG["Sprint Goal: single objective of the Sprint"]
    SP --> SB["Sprint Backlog: Sprint Goal + selected PBIs + execution plan"]
    SG --> SB
    SB --> WORK["Developers build, integrate, test, and adapt plan"]
    WORK --> DOD{"Meets Definition of Done?"}
    DOD -->|"Yes"| INC["Increment: integrated, usable part of product"]
    DOD -->|"No"| SB
    INC --> FEEDBACK["Inspect with stakeholders and usage feedback"]
    FEEDBACK --> PB
    FEEDBACK --> PG
~~~

This diagram is only a **learning model**: in reality, new information can emerge at any moment. A Scrum Team does not have to wait until Sprint end to integrate an Increment, release when ready, or adjust its plan.

## 4. Product Backlog and Product Goal: Transparency of Direction

### 4.1. What Is the Product Backlog?

According to the Scrum Guide, the **Product Backlog** is an **ordered, continuously evolving** list of what is needed to improve the product. It is the **single source of work** undertaken by the Scrum Team for the product.

Key traits:

- **Emergent:** items, clarity, and order can change as the team learns more from users, markets, technology, or risks.
- **Ordered:** items near the top receive attention first; order reflects value, risk, dependencies, urgency, and Product Owner choices.
- **Transparent:** stakeholders can see what is under consideration, why it matters, and how well it is understood.
- **Product-oriented:** neither a dumping ground for every personal wish nor an immutable specification from project start.

A Product Backlog Item (PBI) can be a feature, bug, research item, performance improvement, security measure, or necessary technical work. **Scrum does not require PBIs to be written as user stories.**

### 4.2. The Product Goal Guides the Backlog

The **Product Goal** describes a future state of the product that serves as a longer-term target for the Scrum Team to plan against. It is the commitment of the Product Backlog.

Example:

> **Product Goal:** "New learners can find a suitable lesson, start learning, and complete their first lesson smoothly within their first week after registration."

To move closer to this goal, the Product Backlog might include:

| Illustrative PBI | Related Problem or Value | What Needs Verification |
|---|---|---|
| Clarify the new-learner journey | Unknown where learners drop off | Feedback and behavior observation |
| Add "Start first lesson" action on welcome screen | Learners may miss the next step | First-lesson open rate |
| Fix progress-saving bug on mobile | Learners lose effort and drop off | Save errors, lesson completion rate |
| Optimize loading of first lesson content | Slow page degrades experience | Load time, errors, and learning behavior |
| Add achievement leaderboard | Potentially useful, link to current goal unclear | Demand research before major priority |

Alignment is not a mechanical formula: a security PBI or data-loss fix may need very high priority because it **protects product value and responsibility**, even if it is hard to measure via immediate lesson completion rates.

### 4.3. Who Is Accountable for the Product Backlog?

The **Product Owner** is accountable for maximizing product value and effective Product Backlog management. This includes developing/communicating the Product Goal, creating and clearly communicating PBIs, ordering PBIs, and ensuring the backlog is transparent and understood.

The Product Owner can delegate some execution tasks, yet **retains ultimate accountability**. Developers, the Scrum Master, users, and stakeholders contribute evidence and knowledge. If a stakeholder wants to change the Product Backlog, they should align with the Product Owner rather than quietly assigning side work to a Developer.

### 4.4. How Detailed Should the Product Backlog Be?

There is no need to specify every idea for the next year in deep detail. PBIs close to selection should be clarified and broken down enough for planning. Distant, uncertain items can stay high-level.

**Product Backlog refinement** is the ongoing activity of breaking down and adding detail to PBIs as needed. It is **not a formal Scrum event with a mandatory timebox**.

Transparency here means seeing the **actual level of understanding**: what is clear, what remains a hypothesis, and what needs further investigation. A backlog with 500 hyper-detailed tickets that quickly go stale is not necessarily more transparent than an ordered backlog updated with fresh information.

### 4.5. Signs of an Untransparent Product Backlog

- No one outside one individual knows why a PBI is at the top.
- Multiple parallel work lists simultaneously "assign tasks" to the Scrum Team.
- The Product Goal is not used when comparing options.
- New ideas go straight into the Sprint Backlog without accountable discussion.
- PBIs are tagged "mandatory" without clear obligations or consequences if undone.
- Disproven assumptions stay at the top simply because of an old plan.

To fix this, show the goal, order, concise rationale, and sources of evidence; avoid adding a heavy form system if existing tools already support this.

## 5. Sprint Backlog and Sprint Goal: Transparency of the Active Plan

### 5.1. What Does the Sprint Backlog Contain?

The **Sprint Backlog** consists of:

1. **Sprint Goal — why is this Sprint valuable?**
2. **Selected PBIs for the Sprint — what work is selected?**
3. **Actionable plan for delivering the Increment — how will it be done?**

It is a plan **by and for the Developers**, while transparent enough for the Scrum Team to see the work intended to achieve the Sprint Goal. The Sprint Backlog is **updated throughout the Sprint** as understanding grows.

A minimal example:

~~~text
SPRINT GOAL
  New learners can open their first lesson and know progress-saving status
  within one reliable flow.

SELECTED PRODUCT BACKLOG ITEMS
  LEARN-21  Open first lesson from welcome screen
  LEARN-24  Save first-lesson progress
  LEARN-29  Display error when saving progress fails

ACTIONABLE PLAN (example, adaptable)
  - Clarify connection-loss scenarios
  - Integrate UI with progress-saving API
  - Build required behavioral and regression tests
  - Test end-to-end flow from signup to reopening lesson

CURRENT RISKS
  - Mobile test environment is not yet stable
  - Sync rule after connection drop needs clarification
~~~

This example makes **goal, scope, and plan** transparent without requiring Developers to use this exact template or number of columns.

### 5.2. The Sprint Goal Is Not "Finish All Tickets"

The Sprint Goal is the **single objective** of the Sprint, creating coherence and focus. A Sprint has a fixed timebox of one month or less, yet that does not mean every selected PBI is an unbreakable promise regardless of new information.

For example:

- **Task list:** "Welcome screen, lesson button, progress saving, page animations, and notification banner."
- **Sprint Goal:** "New learners can open their first lesson and receive reliable feedback when saving progress."

If testing reveals saving reports false success, Developers can negotiate with the Product Owner to **defer page animations** in order to complete the part critical to the Sprint Goal. That adaptation can be reasonable if the Sprint Goal is protected and quality does not drop.

### 5.3. Who Owns the Sprint Backlog?

**Developers** are accountable for creating and adapting the Sprint Backlog. During Sprint Planning, the Scrum Team crafts the Sprint Goal; Developers select feasible PBIs and plan the necessary work.

The Product Owner helps clarify value and negotiate scope when needed. The Scrum Master supports Scrum understanding and team effectiveness. Never turn the Sprint Backlog into a task list unilaterally assigned by management and use the Daily Scrum solely to audit individuals.

### 5.4. When and Why Does the Sprint Backlog Change?

During implementation, Developers may:

- Discover a PBI is larger than expected and need to break down steps.
- Uncover integration risks or critical defects that must be addressed to meet the DoD.
- Update the test plan or collaboration approach.
- Negotiate scope with the Product Owner as new learning shifts what needs doing.

According to the Scrum Guide, during the Sprint **no changes are made that would endanger the Sprint Goal**, and **quality does not decrease**. The Product Backlog can be refined and adjusted. If the Sprint Goal truly becomes obsolete, the **Product Owner has the authority to cancel the Sprint**.

Therefore, transparency does not mean the Sprint Backlog stays identical to day one; rather, it must reflect the **real plan currently used by Developers**.

### 5.5. A Purposeful Daily Scrum

The Daily Scrum is a 15-minute event for Developers to inspect progress toward the Sprint Goal and adapt the Sprint Backlog. There is no mandatory three-question script.

Example:

> "The Sprint Goal requires reliable lesson opening and progress saving. Lesson opening passed key tests, yet progress saving is blocked by an integration bug. Today the team will prioritize reproducing the defect and finishing tests instead of starting secondary PBIs."

That is inspection leading to adaptation. A round of individuals reading ticket statuses to a manager without changing the plan rarely fulfills this purpose.

### 5.6. When a Scrum Team Uses Kanban to View the Sprint Backlog

Some Scrum Teams visualize the Sprint Backlog on a board and use Kanban flow metrics such as **Work in Progress (WIP), throughput, cycle time, and work item age**. These surface blocked items, excessive concurrent work, or completion forecasts.

However, **Kanban boards, WIP limits, burndown charts, and story points are not the three artifacts of Scrum**. If used, treat them as tools supporting transparency and decisions, not substitutes for the Sprint Goal.

## 6. Increment and Definition of Done: Transparency of What Is Truly Complete

### 6.1. What Is an Increment?

An **Increment** is a concrete stepping stone toward the Product Goal. Each Increment must:

- **Be additive to prior Increments**, rather than isolated pieces that fail to work together.
- **Be verified to work with prior parts**.
- **Meet the Definition of Done** to be considered complete.
- **Be usable** for the product's purpose, even if the team chooses appropriate release timing.

One Sprint can create **multiple Increments**; they can be delivered to stakeholders before the Sprint Review. The Sprint Review **is not a mandatory approval gate for releasing**.

**Code running only on a local machine is not automatically an Increment.** A designed screen without core integrated behavior also fails to qualify as an Increment if it does not meet the product's DoD.

### 6.2. What Is the Definition of Done?

The **Definition of Done (DoD)** is a formal description of the state of the Increment when it meets the quality measures required for the product.

The moment a PBI meets the Definition of Done, an Increment is born. If a PBI **does not meet the DoD**, that work **is not an Increment**, cannot be released or presented at Sprint Review as completed; it returns to the Product Backlog for future consideration.

The DoD establishes a **shared understanding of "complete,"** preventing Developers, Testers, Product Owners, and stakeholders from judging status by conflicting standards.

An example DoD for an online learning product might include:

- Critical behavior tested with suitable success and failure scenarios.
- Changes integrated without breaking working flows.
- Access control and data protection aligned with product standards.
- User flows meeting agreed accessibility and performance levels.
- Necessary operational, error-tracking, and support information in place.

This is a **context-dependent example**, not a universal mandatory DoD list for all products. If the organization has a DoD standard, the Scrum Team must follow it as a minimum; if not, the Scrum Team creates a fitting DoD. When multiple Scrum Teams work on one product, they must mutually define and comply with **the same Definition of Done**.

### 6.3. Acceptance Criteria Differ from Definition of Done

The two concepts serve distinct roles:

| Criterion | Acceptance Criteria | Definition of Done |
|---|---|---|
| **Scope** | Behavioral/business conditions of **one specific PBI** | Shared quality bar for a product Increment to be considered complete |
| **Example** | "When network drops before save succeeds, the system does not report saved." | "Relevant integration and regression tests pass; no unresolved security risks exceed allowed thresholds." |
| **Purpose** | Clarify expectations and help verify the PBI | Ensure everyone applies the same transparent quality standard |
| **Status in Scrum** | Helpful clarification practice, not defined as an artifact in the Scrum Guide | Formal commitment of the Increment |

Acceptance criteria can be captured with Gherkin examples, rule tables, or clear natural language. Only when **both desired behavior and the DoD are met** should an item be marked Done.

### 6.4. Example Acceptance Criteria for a PBI

**User story:**

> As a new learner, I want to save progress on the first lesson so that I can continue learning without redoing completed work.

**Illustrative scenarios:**

~~~gherkin
Feature: Save progress on the first lesson

  Scenario: Save progress successfully
    Given the learner is logged in and taking a valid lesson
    When the system confirms progress has been saved
    Then the learner sees an accurate save confirmation
    And progress reads back correctly per product rules

  Scenario: Save service encounters an error
    Given the learner has unsaved progress
    When the save service returns an error
    Then the system does not falsely report progress as saved
    And the learner receives appropriate handling guidance

  Scenario: Reopen lesson on another supported device
    Given the learner's progress has been confirmed saved
    When the learner reopens the lesson on another supported device
    Then the system displays saved progress per sync rules
    And does not arbitrarily overwrite newer data with older data
~~~

These scenarios verify **PBI behavior**. Integration, regression testing, security, and required quality are still judged against the **DoD**, not replaced by these three scenarios.

### 6.5. "Meeting DoD" Is Not "Product Goal Achieved"

An Increment meeting the DoD indicates **the software is genuinely complete per quality standards**. Yet the Product Goal is a broader product-outcome state that may require real usage data.

For example:

- **Met DoD:** progress-saving flow works accurately under supported conditions.
- **Needs further observation:** after saving progress exists, do learners complete the first lesson more often?

Equating the two makes teams optimize only for PBI completion counts while missing whether the solution solves the user's real problem.

## 7. Three Artifacts Illuminate Three Perspectives of One Product

Read the following table by **layers of information**:

| Perspective | Product Backlog + Product Goal | Sprint Backlog + Sprint Goal | Increment + DoD |
|---|---|---|---|
| **Time horizon** | Longer term, evolves with new learning | Current Sprint, updated continuously | Each completed product step |
| **Core unit** | Opportunities, items needed to improve the product | Sprint Goal, selected PBIs, and how to execute | Integrated, working product part |
| **"Why?" question** | Why does the product pursue this goal? | Why is this Sprint valuable? | Why is the delivered part trustworthy enough to use? |
| **Needs transparency on** | Order, value, level of clarity, risks | Real plan, blockers, threats to Sprint Goal | Behavior, tests, integration, quality bar |
| **Inspected via** | Product data, stakeholder needs, Sprint Review | Daily Scrum and daily work | Testing, integration, Increment feedback |
| **Can adapt** | Reorder, split, edit, or drop PBIs; revisit Product Goal | Plan and detailed scope per new information | Solution, tests, integration approach, and standards per accountability |

The three artifacts **do not compete**:

- Product Backlog clarifies **which opportunities and work deserve consideration**.
- Sprint Backlog clarifies **which parts the team is executing and how**.
- Increment clarifies **what has actually been built at usable quality**.

Never infer that the Product Backlog freezes after Sprint Planning, nor that an Increment only appears at Sprint end. Transparency means reflecting **continuous reality**, not taking a snapshot plan and forcing everyone to obey it despite change.

## 8. Traceability Flow Across a Complete Sprint

An example from goal to outcome:

~~~text
PRODUCT GOAL
  New learners start and complete their first lesson smoothly
      |
PRODUCT BACKLOG
  PBI-11: Fix mobile progress-saving failure
  PBI-12: Open first lesson directly from welcome screen
  PBI-13: Improve error messages
      |
SPRINT PLANNING
  Sprint Goal: New learners open lesson and save progress reliably
      |
SPRINT BACKLOG
  Selected PBIs + plan to build, integrate, and test
      |
DEVELOPMENT + INSPECTION
  Some items meet DoD; one still has integration bug so not Done
      |
INCREMENT
  Integrated lesson-launch and progress-saving flow meeting DoD
      |
SPRINT REVIEW / USAGE FEEDBACK
  Learners open lessons more easily, yet many still stop mid-lesson
      |
ADAPTED PRODUCT BACKLOG
  Revisit priority on mid-lesson learning support, not just launch buttons
~~~

Each line does not require a separate tool or form. An issue tracker, code repository, test tool, and product analytics source can **link sufficiently to trace decisions** without duplicating all content in three places.

### 8.1. Which Links Are Worth Keeping?

| Link | Question It Helps Answer |
|---|---|
| PBI → Product Goal / user problem | "Why did we prioritize this work?" |
| Selected PBI → Sprint Goal | "Why does this item matter to the Sprint outcome?" |
| PBI → acceptance criteria | "How is correct behavior described and verified?" |
| PBI/PR/build/test → Increment | "Which changes integrated and satisfied the DoD?" |
| Increment → observed results | "Once software existed, did users act differently?" |
| New feedback → Product Backlog | "Which priority decision came from this new insight?" |

Traceability detail should be **proportional to risk**. Critical security or financial-rule changes may demand stronger evidence than a simple UI copy tweak. The purpose is supporting decisions and inspection, not building an unmaintainable paperwork warehouse.

## 9. When a Selected PBI Fails to Meet the DoD

This scenario tests the true transparency of a Scrum Team.

Suppose the Sprint Backlog includes the PBI "Save first-lesson progress." A Developer finishes coding and marks it Done. A Tester discovers that on flaky networks, the UI displays "Saved" while the backend has not confirmed.

### 9.1. Untransparent Framing

> "The PBI is 100% done, just one small bug left; put it in the Increment and fix it later."

This blurs the meaning of "Done," risks data loss, and misleads the Sprint Review about usable product state.

### 9.2. Handling Across the Three Artifacts

**In the Product Backlog:** the PBI remains work needing completion; if it fails to meet the DoD in the Sprint, return it to the Product Backlog for future consideration and order it by real value/risk.

**In the Sprint Backlog:** Developers surface the bug transparently, update the remediation plan, and assess impact on the Sprint Goal. The team can negotiate scope with the Product Owner—for example, deferring secondary screen animations to finish reliable saving.

**In the Increment:** include only parts genuinely meeting the DoD and integrated. Do not bundle an undone PBI into the Increment or present it as Done.

### 9.3. When to Consult the Product Owner?

Developers own the plan and quality, yet when fixing defects alters product scope, priority order, or Sprint Goal feasibility, they should consult the Product Owner. If safety, contractual, or operational constraints apply, consult the relevant authority.

**Never lower the DoD to keep Done ticket counts looking good.** Any adjustment to quality standards must be evaluated transparently, comply with organizational standards, and never retroactively bless incomplete work just because the Sprint is ending.

## 10. End-to-End Scenario: Learning Platform and Three Layers of Transparency

### 10.1. Product Goal and Initial Evidence

A Scrum Team managing an online learning platform has the Product Goal:

> "New learners can register, start, and complete their first lesson smoothly, with progress saved reliably."

**Hypothetical illustrative observations** show some users finish signup yet never start learning; customer support also receives reports of progress-saving failures on mobile.

The Product Owner collaborates with Developers and stakeholders to clarify the issue, then orders the Product Backlog:

| Illustrative Order | PBI | Why Related to Product Goal? | What Remains Unknown |
|---|---|---|---|
| 1 | Fix inconsistent progress saving | Prevent lost effort and mid-lesson abandonment | Is bug device- or network-dependent? |
| 2 | Launch first lesson button on welcome screen | Reduce friction at the starting step | Will it actually raise completion rates? |
| 3 | Improve save-failure notifications | Learners understand status and how to recover | What wording is clearest on mobile? |
| 4 | Full dark-mode theme option | Potential UX value | Connection to core problem unproven |

The backlog does not hide unknowns. High-priority PBIs are split as needed to pick reliable slices.

### 10.2. Sprint Planning: Goal and Selected Scope

The Scrum Team forms a Sprint Goal:

> "New learners can open their first lesson and know accurately when progress has been saved."

Developers select PBIs and plan end-to-end integration. Dark mode stays in the Product Backlog rather than becoming "mandatory work" merely because it appeared in an earlier plan.

### 10.3. Mid-Sprint: Reality Shifts

During testing, the team discovers:

- The lesson launch link works on desktop yet hits a session bug on mobile.
- Progress saving risks reporting success when the service returns an error.
- Several PBIs are waiting for a test environment, raising WIP.

Developers use the Daily Scrum to inspect progress toward the Sprint Goal. They surface blockers and adapt the plan: take on less new work, prioritize integration testing, and clarify error-display rules.

This is an **adaptive Sprint Backlog**, not a sign the Sprint Backlog is "broken" for differing from day one's snapshot.

### 10.4. Increment Verified by DoD

At Sprint end, suppose:

| Work Piece | True State | Part of Increment? |
|---|---|---|
| Open first lesson from welcome screen | Integrated, passes relevant tests and DoD | **Yes** |
| Save progress on main flow and offline loss | Edge cases handled, tested, meets DoD | **Yes** |
| Advanced visual animations | Design only, not integrated | **No** |
| Learning analytics report | Not selected or incomplete | **No** |

At the Sprint Review, the team demonstrates the **actual Increment** and discusses scope limits. Leaving another idea unbuilt does not diminish the Increment's value, provided Done items meet the DoD and operate integrated.

### 10.5. Sprint Review: Inspecting Impact, Not Just Demoing Output

Stakeholders and the Scrum Team inspect the working learning flow, pilot user feedback, and handled error scenarios. Assume **purely illustrative metrics**:

| Signal | Before Change | After Change | Cautious Interpretation |
|---|---:|---:|---|
| New users opening lesson in first session | 50% | 63% | Positive signal on starting; check segments |
| New users finishing first lesson within 7 days | 24% | 25% | Small shift; insufficient to claim Product Goal achieved |
| Reported critical progress-save bugs | 7 | 2 | Compare scope, user volume, and observation window |

These numbers do not prove causality. The team may need to research why learners open lessons more often yet still fail to finish, while continuing to watch save stability.

### 10.6. Product Backlog Changes From What Was Learned

The Product Owner can prioritize investigating whether the first lesson's content is too hard or improving mid-lesson guidance, rather than automatically pouring more effort into the welcome screen. The Scrum Team has closed the loop:

**Product Goal → Product Backlog → Sprint Goal/Sprint Backlog → Increment meeting DoD → usage evidence → adapted Product Backlog.**

Each artifact makes one decision layer transparent, and the Increment's results supply fresh data for the next layer.

## 11. Special Situations to Understand Properly

### 11.1. Multiple Increments Within One Sprint

Scrum does not require waiting until the final day of the Sprint to produce an Increment. Whenever a PBI meets the DoD and integrates with prior Increments, an Increment can emerge. Multiple Increments can occur within a Sprint and can be released prior to Sprint Review depending on product conditions.

Releasing or opening features to users must comply with safety, operational procedures, and applicable constraints. **"Meets DoD" and "released to all users" are not the same concept.**

### 11.2. Multiple Scrum Teams on One Product

When multiple Scrum Teams work on one product, they must share **one Product Goal, one Product Backlog, and one Product Owner**. Increments must work integrated together; Scrum Teams must share **one Definition of Done** so conflicting interpretations of product quality do not arise.

Each Scrum Team still self-manages its own work using its own Sprint Backlog. If each team uses a different Done bar, "Team A finished, yet the product isn't usable" keeps recurring.

### 11.3. Work Producing Knowledge Rather Than Features

User interviews, technical spikes, or risk surveys can be very useful for adapting the Product Backlog. Yet **research findings are not automatically a usable software Increment**.

Report the right type of result:

- **What was learned:** uncovered why learners drop off or discovered unsupported API behavior.
- **What is complete per DoD:** working, integrated product part meeting quality standards.

A Scrum Team can do both, provided it does not equate acquired knowledge with a built Increment.

### 11.4. Splitting a PBI Across Multiple Sprints

Breaking a large item into small, **valuable, completable slices** usually yields earlier feedback. Do not use "70% complete" on an epic to claim 70% of value was delivered when no Increment meets the DoD.

If a PBI does not reach the DoD within a Sprint, unfinished work returns to the Product Backlog for reconsideration. Developers do not need artificial partial-credit points for undone work to pad progress metrics.

### 11.5. Fulfilling or Replacing a Product Goal

A Scrum Team focuses on **one Product Goal at a time**. The team must fulfill or abandon the current Product Goal before taking on the next. When context shifts, updating the Product Goal must be clearly communicated so the Product Backlog is not ordered around an obsolete objective.

This does not stop the team from handling bugs, safety issues, or operational duties while pursuing the goal.

## 12. Transparency in Tools Does Not Mean More Dashboards

### 12.1. A Minimal Transparency Table

A team can choose to make clear:

| Information Source | Minimum Clarity Needed | Who Uses It for Decisions? |
|---|---|---|
| Product Goal | Future outcome and value beneficiaries | Scrum Team, stakeholders, Product Owner |
| Product Backlog | Ordered PBIs, risks, open unknowns | Product Owner and Scrum Team |
| Sprint Goal | Single objective to protect in the Sprint | Developers, Product Owner, Scrum Master |
| Sprint Backlog | Selected PBIs, real plan, blockers, major shifts | Developers and Scrum Team |
| Definition of Done | Agreed, consistent quality standard | Scrum Team and Increment recipients |
| Increment | What is integrated, verified, and quality-ready | Scrum Team and stakeholders |
| Product feedback | Outcomes, defects, new needs, metric limits | Product Owner and Scrum Team |

Every row does not need its own page or dashboard. Data only creates transparency when it is **accurate, current, and meaningful for decisions**.

### 12.2. Incorporating Workflow Metrics

Kanban metrics can supplement:

- **WIP:** items started but not finished; reveals when the team opens too much at once.
- **Work item age:** how long unfinished work has sat in flow; spots stalling risks.
- **Cycle time:** time taken by completed items through the workflow.
- **Throughput:** count of completed items in a time period.

To use metrics, agree on **start points, end points, and the definition of Done**. Moving PBIs that fail the DoD into Done to boost throughput **destroys transparency**.

These metrics help forecast and improve flow; they **do not replace the Product Goal or directly measure user value**.

### 12.3. Incorporating XP Practices for Trustworthy Increments

**Extreme Programming (XP)** techniques—automated testing, TDD when fitting, continuous integration, pair programming, and refactoring—lower the cost of change and speed up technical feedback.

For example, an integration test catching a progress-save bug the same day lets Developers adjust the Sprint Backlog before risk spreads. That is how engineering practices support **quality transparency** of the Increment.

Scrum does not force adopting any specific XP technique. What must hold is **accountability for creating an Increment meeting the DoD**, achieved through practices suited to context.

## 13. Common Misconceptions

| Misconception | Why Is It Wrong or Dangerous? | Right Understanding |
|---|---|---|
| "The three Scrum artifacts are Product Backlog, burndown chart, and user story." | Confuses optional tools with official artifacts | Three artifacts: Product Backlog, Sprint Backlog, Increment |
| "The Product Goal is the list of all features to build." | Loses focus on user outcomes | Product Goal describes a future state; PBIs are items helping achieve it |
| "Once locked at project start, the backlog cannot change." | Prevents adapting to new feedback | Product Backlog is emergent, ordered, and updated |
| "The Sprint Backlog belongs to the Product Owner or manager." | Developers lose self-management of their plan | Sprint Backlog is a plan by and for Developers |
| "The Sprint Goal is the sum of all Sprint tickets." | Removes unifying goal for scope trade-offs | Sprint Goal is the single objective explaining why the Sprint is valuable |
| "Any mid-Sprint change violates Scrum." | Ignores new info and clings to unviable plans | Adapt Sprint Backlog as learning grows, protecting Sprint Goal and quality |
| "Code merged means definitely Done." | May lack testing, working integration, or standards | Done must follow the Definition of Done |
| "Acceptance criteria and DoD are the same." | Misses shared standards like integration, security, regression | AC cover PBI behavior; DoD covers Increment quality |
| "Sprint Review is a release sign-off meeting." | Confuses inspect-and-adapt event with release gate | Increments can ship early; Review inspects outcomes and context |
| "Increments only exist at Sprint end." | Feedback delays and integration piles up late | Multiple Increments can emerge within one Sprint |
| "Each Scrum Team has its own DoD on the same product." | No unified quality standard when integrating | Scrum Teams on one product must share one DoD |
| "Eight Done tickets prove the Product Goal is met." | Counting outputs does not confirm user outcomes | Inspect Increments, DoD, and product evidence |
| "More dashboards mean more transparency." | Duplicate data, mismatched definitions, or confusion | Use trusted information sources and specific decision questions |
| "Finding a bug means the Sprint failed." | Encourages hiding bugs and misjudges learning | Clarify the bug, its DoD/Sprint Goal impact, and adapt responsibly |

## 14. Transparency Checklist for the Three Artifacts

### For the Product Backlog

- Is the Product Goal described clearly for the Scrum Team and stakeholders?
- Do top PBIs state priority reasons and related user problems or risks?
- Is there one clear source of work for the product, or hidden private backlogs?
- Are assumptions, dependencies, and unknowns of key PBIs clarified?
- Does the backlog change with new evidence instead of repeating an old plan?

### For the Sprint Backlog

- Does the Sprint Goal express an **outcome to achieve**, not just ticket counts?
- Can Developers see the real plan and update it as new information emerges?
- Is it clear which PBIs are blocked and how the Sprint Goal is impacted?
- When scope shifts, does the team consult the Product Owner to protect the goal?
- Does the Daily Scrum adapt the plan rather than running as individual status reports?

### For the Increment and Definition of Done

- Is there a clear DoD aligned with organizational standards and understood identically across members?
- Do items called Done genuinely meet the DoD and integrate with prior parts?
- Are failure, safety, and quality cases handled properly rather than only demoing happy paths?
- Are items failing the DoD excluded from Increments and reflected accurately in the backlog?
- Does the Sprint Review show genuinely completed product parts and discuss usage outcomes?

### For the Entire Feedback Loop

- Does every priority change tie back to the Product Goal or a clear risk?
- Is feedback from Increments used to inspect and adapt?
- Are measured metrics consistent with how the team defines completion?
- Does the team distinguish **delivered output**, **observed outcome**, and **unknowns**?

## 15. Practice Exercises

### Exercise 1 — Match Artifact to Commitment

Complete the table and explain how each pair supports transparency:

| Artifact | Commitment to Fill | Question It Helps Answer |
|---|---|---|
| Product Backlog | ? | What future state is the product aiming for? |
| Sprint Backlog | ? | What single cohesive objective should this Sprint achieve? |
| Increment | ? | Does what was delivered meet quality standards? |

**Hint:** respectively Product Goal, Sprint Goal, and Definition of Done. Do not confuse Sprint Goal with Definition of Ready, or Product Goal with a feature roadmap.

### Exercise 2 — Spotting False "Done" Reporting

A Sprint has five PBIs: three are integrated and meet the DoD, one lacks security testing, and one has only a mock UI unconnected to the backend. A manager asks to report "5/5 Done because code was pushed to the repository."

**Prompts:**

1. State what can genuinely count as an Increment.
2. Explain why the other two PBIs cannot be called Done.
3. Write a transparent update without blaming individuals.
4. List questions to discuss if the unfinished work affects the Sprint Goal.

**Hint:** the three PBIs meeting the DoD can contribute to an Increment if integrated, working together, and meeting quality. The other two must be reported accurately; do not substitute "95% coded" for Done.

### Exercise 3 — Linking Long-Term Goal and Sprint Goal

The Product Goal of a booking platform is **"Reduce user abandonment before confirming an appointment."** The Product Backlog has:

- Display time and location clearly before confirmation.
- Add homepage visual animations.
- Fix double-click confirmation creating duplicate bookings.
- Research why users fail to finish the final step.
- Add a new notification channel lacking demand evidence.

**Prompts:** propose a valuable Sprint Goal, select suitable PBIs, explain why others are excluded, and state the minimum verifiable Increment.

**Hint:** focus on accurate, reliable booking confirmation; fixing duplicate bookings carries high risk. You do not have to "do everything" in one Sprint.

### Exercise 4 — Writing Acceptance Criteria and DoD in Their Proper Roles

PBI: **"Learners can resend the account activation email if they did not receive the message."**

**Prompts:**

1. Write three acceptance criteria covering successful send, consecutive requests, and mail-service error.
2. Propose four items for a product-appropriate Definition of Done.
3. Explain why passing acceptance criteria tests yet lacking integration or security still leaves the PBI undone.
4. State one outcome to observe after release.

**Hint:** DoD could include integration, regression testing, information security, and operational observability; an outcome could be activation completion rate or fewer support tickets.

### Exercise 5 — How Should the Sprint Backlog Adapt?

Sprint Goal: **"Shoppers can see final prices and confirm orders accurately."** Mid-Sprint, Developers find a shipping-fee calculation bug; fixing it thoroughly means another decorative feature may not finish in time.

**Prompts:** build a table listing the new fact, impact on Sprint Goal, active PBIs, negotiation options with the Product Owner, and changes to the test plan. Specify what must not be traded off.

**Hint:** prioritize total-price accuracy and error handling; decorative work can be deferred, yet never lower the Definition of Done to keep Done reports looking good.

### Exercise 6 — Reading Metrics Without Confusing Them With Value

A team reports throughput rose from 12 to 20 PBIs/week. Simultaneously, post-release bugs increased and users still struggle to finish checkout.

**Prompts:**

1. What does throughput tell us, and what does it fail to tell us?
2. Should we check whether the definition of Done or PBI slicing changed?
3. Pick two quality signals and two additional outcome signals.
4. Propose one adjustment to the Product Backlog or Sprint Backlog based on evidence.

**Hint:** throughput shows flow; it does not prove the Product Goal is met or Increments are reliable. Never conclude a team is more effective solely from one rising number.

### Exercise 7 — Traceability Mapping for Your Project

Pick a feature from a real project and fill in:

~~~text
Product Goal:
User problem / product risk:
Product Backlog Item and priority rationale:
Sprint Goal:
PBIs selected in the Sprint:
Plan Developers are executing:
Acceptance criteria:
Applicable Definition of Done:
Actual completed Increment:
Work not meeting DoD, if any:
Quality signals:
User outcome to observe:
Lessons learned and next Product Backlog change:
~~~

**Self-check:** can a new team member distinguish **long-term goal**, **Sprint objective**, **work complete per DoD**, and **evidence to verify** solely from these links?

## 16. Summary

The three Scrum artifacts do not exist just to store tasks or report progress. They are three complementary views of **one product and one empirical learning loop**.

1. **Product Backlog + Product Goal:** make transparent **the destination and order of work** to improve the product; PBIs can evolve as new information arrives.
2. **Sprint Backlog + Sprint Goal:** make transparent **the near-term objective and Developers' plan**; the plan adapts during the Sprint as understanding grows, without endangering the Sprint Goal.
3. **Increment + Definition of Done:** make transparent **what parts of the product are genuinely finished**; only integrated parts meeting quality standards count as an Increment.
4. **Artifacts support the three pillars:** reliable transparency enables real inspection; meaningful inspection drives adaptation rather than maintaining empty rituals.
5. **Counting tasks is not creating value:** delivered outputs must be distinguished from user outcomes and progress toward the Product Goal.
6. **Supporting tools do not replace the framework:** user stories, acceptance criteria, Kanban boards, flow metrics, and XP practices enhance transparency and quality when used purposefully.

> **Memory question:** "Looking at our Product Backlog, Sprint Backlog, and Increment today, can we clearly explain **why we are doing it**, **what we are doing**, and **what is genuinely finished** — without dressing up work status?"

### References

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — definitions of the three artifacts and commitments, Product Owner/Developers accountabilities, Increment, Definition of Done, and inspection/adaptation.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html) — delivering valuable software, collaboration, and adapting through early feedback.
- [The Kanban Guide](https://kanbanguides.org/) — WIP, throughput, work item age, and cycle time supporting workflow observation.
- [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — testing, frequent integration, and engineering practices supporting quality Increments.

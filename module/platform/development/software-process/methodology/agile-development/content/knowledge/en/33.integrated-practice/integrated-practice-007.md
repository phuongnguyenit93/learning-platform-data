# Simulating a Sprint with Accountabilities, Events, Artifacts, and Commitments

## 1. Objective of This Integrated Practice

In standalone lessons, it is easy to remember that Scrum has three accountabilities, five events, and three artifacts. Yet once a real Sprint begins, the hard questions are rarely about memorizing names:

- If the Product Owner wants a new feature mid-Sprint, how does the team handle it?
- If the Developers find a severe authorization bug even though the UI is finished, can the story be called Done?
- Who updates the Sprint Backlog, who orders the Product Backlog, and who confirms business rules?
- Should the Daily Scrum ask each person what they did yesterday, or adjust the plan together to achieve the Sprint Goal?
- When the Sprint Review takes place, must software wait until that event to be released?
- How should a Retrospective produce concrete change instead of a list of promises?

**This exercise simulates a two-week Sprint of a Scrum Team building an online learning platform**, from the Product Goal to Sprint Planning, Daily Scrum, building the Increment, Sprint Review, and Sprint Retrospective. Learners role-play, update artifacts at each point in time, handle new information, and justify decisions with evidence.

The practice goal is to be able to:

1. Clearly distinguish **Product Owner, Developers, and Scrum Master** and their respective accountabilities.
2. Correctly use the **Product Backlog, Sprint Backlog, and Increment** along with the three commitments: **Product Goal, Sprint Goal, and Definition of Done**.
3. Run the five **Scrum events** for inspection and adaptation, rather than merely going through ceremonies.
4. Create and adapt a plan within a Sprint **without trading off access control, quality, and learner value**.
5. Combine **user stories, acceptance criteria, ATDD/XP, CI, and flow metrics** in a realistic scenario.
6. Self-evaluate a Sprint using **a usable Increment, user evidence, risks, and improvement actions**.

Scope tied to **AGILE_DEVELOPMENT**: understand Agile through early feedback, incremental delivery, and continuous adaptation; apply user stories, backlog, Scrum, Kanban, XP, and workflow metrics as needed. **All character names, numbers, and events below are fictional teaching assumptions**, not data from a real product.

> **Guiding takeaway:** A Sprint is a purposeful timebox to create at least one valuable, compliant Increment, not a race to close many tickets or a contest over who has the highest velocity.

## 2. Scrum Rules to Uphold Before the Simulation

According to the 2020 Scrum Guide, Scrum is a **lightweight framework** that helps people, teams, and organizations generate value through adaptive solutions for complex problems. It relies on **empiricism** and Lean thinking: making decisions based on what is observed, reducing waste, and adapting.

### Three Pillars and Five Values

| Element | Meaning in the Simulated Sprint |
| --- | --- |
| **Transparency** | Goals, work in progress, quality, blockers, and outcomes share a common understanding |
| **Inspection** | Regularly examine the Sprint Goal, Increment, backlog, and feedback |
| **Adaptation** | Change the plan when reality changes instead of defending an outdated plan |
| **Commitment** | Focus on working toward shared goals and quality |
| **Focus** | Prioritize meaningful value slices instead of opening too much work |
| **Openness** | Surface risks, defects, knowledge gaps, and unfavorable data |
| **Respect** | Listen to each role's expertise without attacking the person who reports a defect |
| **Courage** | Refuse to call a feature Done when it does not meet DoD, even near a deadline |

### Core Elements

| Group | Scrum Element | Role in the Scenario |
| --- | --- | --- |
| **Accountabilities** | Product Owner, Developers, Scrum Master | Who is accountable for value, the Increment, and Scrum effectiveness |
| **Events** | Sprint; Sprint Planning; Daily Scrum; Sprint Review; Sprint Retrospective | Formal moments for inspection and adaptation |
| **Artifacts** | Product Backlog; Sprint Backlog; Increment | Transparent objects for everyone to inspect |
| **Commitments** | Product Goal; Sprint Goal; Definition of Done | Targets and quality standards supported by each artifact |

**A Scrum Team is one cohesive unit**, containing no sub-teams or hierarchies like a "coding team" versus a "QA team." The team holds diverse skills while focusing together on a single Product Goal.

### Relevant Timeboxes

| Event | Scrum Guide Rule | In the Two-Week Simulation |
| --- | --- | --- |
| **Sprint** | One month or less; a new Sprint starts immediately after the previous Sprint | Two weeks, ten assumed working days |
| **Sprint Planning** | Max eight hours for a one-month Sprint; shorter is usually suitable for shorter Sprints | The team spends around two hours |
| **Daily Scrum** | 15 minutes every working day, same time and place to reduce complexity | Every working day, max 15 minutes |
| **Sprint Review** | Max four hours for a one-month Sprint | Around 90 minutes at the end of the Sprint |
| **Sprint Retrospective** | Max three hours for a one-month Sprint; concludes the Sprint | Around 60 minutes after the Review |

Durations such as **two hours, 90 minutes, and 60 minutes** are simulation choices for a short Sprint, not mandatory fixed timeboxes. The Scrum Guide does not mandate a dedicated meeting named **Backlog Refinement**: refinement is an ongoing activity to clarify and break down Product Backlog Items.

## 3. Characters, Accountabilities, and Decision Authority

Set the scenario within a single eight-person Scrum Team. The organization also has learner support staff, a data security specialist, and an operations group to collaborate with when needed.

| Character | Scrum Accountability | Role in the Simulation |
| --- | --- | --- |
| **Lan – Product Owner** | Maximize the value of the product; effective Product Backlog management | Articulates Product Goal, orders PBIs, clarifies rules, and negotiates value/scope |
| **Minh – Scrum Master** | Establish Scrum as defined; accountable for the Scrum Team's effectiveness | Supports self-management, purposeful events, impediment removal, and improvement |
| **An – Developer** | Together with Developers, create a DoD-compliant Increment, plan and adapt | API/authorization capability |
| **Bình – Developer** | Same as above | UI and accessibility capability |
| **Chi – Developer** | Same as above | Testing and edge-case analysis capability |
| **Dũng – Developer** | Same as above | Data and contract/API capability |
| **Hà – Developer** | Same as above | CI/CD and system observability capability |
| **Khoa – Developer** | Same as above | Frontend/backend capability and pairing |

Specialty labels only describe **strong skill areas**, not a hierarchy within Scrum. Chi is not a "quality sign-off gatekeeper at the end of the Sprint," Hà is not the only one allowed to think about operations, and An does not hold a monopoly over the API module.

### Accountability Is Not Task Assignment

**The Product Owner** may ask others to draft PBIs or conduct user research, yet remains accountable for effective Product Backlog management. **Developers** are collectively accountable for the Sprint plan, quality, and Increment; they may choose to pair, divide work, or reorder implementation within the bounds of the Sprint Goal. **The Scrum Master** supports Scrum and improvement capability, and is not a project manager collecting daily status reports.

### Do Not Confuse the PO with Someone Who Decides Every Technical Question

Lan has authority to confirm the required user experience and product rules within her delegated scope. An, Chi, Dũng, and teammates choose the technical approach to satisfy those rules. If a change affects data policy or content access rights outside the team's authority, they must **consult the appropriate decision-maker**. Scrum accountabilities do not override organizational or legal obligations.

### Role-Play Question

If Khoa detects a failing test, who has the right to say "just mark it Done"? **No one may bypass the Definition of Done by individual decision.** Developers must ensure the Increment meets DoD; transparency about unmet criteria is mandatory.

## 4. Product Context and User Problem

Learners on the online learning platform can enroll in courses, study lessons in sequence, and return days later. Support feedback shows that some learners **cannot find the next uncompleted lesson**, forcing them to open the lesson list and search manually.

The product has at least two rules:

1. **Linear courses:** lessons are presented in sequence; authorized learners continue from the lesson matching their progress.
2. **Approval-required courses:** an enrollment request in **PENDING** status does not yet grant access to restricted content; once eligible and moved to **ACTIVE**, access is granted per policy.

These are **assumed rules for the simulation**, not universal policies across all learning platforms.

### Product Question to Solve

> "How can authorized learners returning to a linear course open the exact next lesson quickly and clearly, while the system still protects access control and progress integrity?"

**Wrong direction:** "Build AI to recommend lessons right away" — locks in a solution before validating the need.

**Valuable direction:** "Reduce friction when resuming the right lesson" — opens multiple small options that can be tested and adjusted.

### Illustrative Baseline

Suppose during a pre-Sprint observation window:

~~~text
Eligible learners returning to linear courses: 200
Learners opening the exact next lesson in the return session: 80

Initial observed rate = 80 / 200 × 100% = 40%
~~~

These figures **only provide context for a hypothesis**; they do not by themselves explain why the remaining 120 learners failed to open the right lesson. The team may need to inspect UX, access permissions, progress data, or study motivation. They must define **"eligible,"** **"returning,"** **"right lesson,"** and the measurement window before comparing results.

## 5. Product Goal – The Product Backlog Commitment

The Product Owner and Scrum Team clarify the product direction. In the simulation:

> **Product Goal:** "Eligible learners in linear courses can reliably return and resume at the exact study position without manual searching and without receiving unauthorized access."

The Product Goal describes a **desired future state of the product**, not a promise that one Sprint will solve every device, every course type, and every data scenario.

### Why Does the Product Goal Need to Be Clear Enough?

- Gives the Product Owner a rationale to **order the Product Backlog**.
- Enables Developers to propose **simpler solutions** than the initial request.
- Helps stakeholders evaluate outcomes and trade-offs.
- Links the **short-term Sprint Goal** to long-term product value.

### The Product Goal Is Not a Single Metric

The goal can be evaluated through **rate of learners resuming the right lesson, user feedback, authorization errors, and progress integrity**. It should not be replaced by "Increase story points per Sprint by 20%."

### The Product Goal May Not Be Met After One Sprint

It is normal to need multiple Sprints to progress toward the Product Goal. The first Sprint might deliver only the **online web journey for linear courses**, without offline sync or AI suggestions. What matters is that the slice is **valuable, accurate, and meets standards**, rather than trying to build every idea at once.

## 6. Initial Product Backlog: An Ordered List

The Product Backlog is **an emergent, ordered list of what is needed to improve the product**. The Product Owner is accountable for effective backlog management; Developers are accountable for sizing PBIs when estimation is needed.

| Illustrative Order | PBI | Value and Scope | Open Questions |
| --- | --- | --- | --- |
| **1** | PB-101: API to determine next lesson with authorization check | ACTIVE learners receive valid lesson or completed status | Last lesson, hidden lesson, direct PENDING API call |
| **2** | PB-102: "Continue Learning" button and UI states | Learners have a clear path from the course page | Course completed state, no permission, network error |
| **3** | PB-103: Observe pilot outcome | Know whether learners open the right lesson using minimal data | Events, cohort, privacy, denominator |
| **4** | PB-104: Multi-device offline progress sync | Broader journey in a later step | Conflicts, offline mode, recovery capability |
| **5** | PB-105: Personalized path recommendations | Future value hypothesis | Demand, data, accuracy, cost |

This ordering is the **Product Owner's hypothetical input** for the Sprint. It may change as new findings emerge; unselected PBIs are not guaranteed commitments for the next Sprint.

### Preparing a PBI with Concrete Examples

PB-101 should not just be titled "Build next lesson API." Lan, An, Chi, and Dũng need to understand:

- Which lesson does an ACTIVE learner who completed the first lesson open next?
- If the course has no next lesson, what does the system return?
- If the requester lacks permission or is PENDING, how does the server respond?
- If progress data is missing or stale, is the response safe?

These questions make a Product Backlog Item clear enough to select and plan **without requiring full line-by-line code design before the Sprint**.

### Candidate User Story

> "As a logged-in, authorized learner in a linear course, I want to select 'Continue Learning' so I can open the exact next lesson without searching manually."

A user story is **one way to express a PBI**, not a mandatory format every Product Backlog Item must use. Bugs, risk reduction work, or technical improvements can also appear if they serve the product.

## 7. How Acceptance Criteria and Definition of Done Differ

This is a critical part of the practice because many Sprints look finished while the **Increment is not ready for use**.

### Acceptance Criteria Describe Specific Behavior

For PB-101, acceptance examples:

~~~gherkin
Feature: Continue learning for linear courses

  Scenario: Open next lesson after completing the first lesson
    Given a learner has an ACTIVE enrollment in a three-lesson linear course
    And the learner has completed the first lesson
    When the learner requests to continue learning
    Then the system returns the second lesson that the learner is authorized to open

  Scenario: No lesson left when the course is completed
    Given an ACTIVE learner has completed all three lessons
    When the learner requests to continue learning
    Then the system returns a course-completed status
    And does not return a nonexistent fourth lesson

  Scenario: PENDING user tries to open a lesson via API
    Given a learner only has an enrollment request in PENDING status
    When the learner calls the API directly to fetch a restricted lesson
    Then the system denies content access

  Scenario: Stranger tries to fetch another learner's progress
    Given the sender is not authorized to view another learner's progress
    When the sender requests the continue-learning API for that account
    Then the system does not disclose progress or restricted content
~~~

These examples are for **business validation**, not criteria copied verbatim across all products. The API may return specific status codes and response structures per the agreed contract.

### DoD Is the Shared Standard for the Increment

In the simulation, the Scrum Team follows an assumed **Definition of Done**:

| Illustrative DoD Condition | Evidence |
| --- | --- |
| Code integrated into the branch/integration mode per team policy | Build/PR and matching integration branch |
| Accepted behavior verified by tests at appropriate levels | Acceptance, unit, API/integration tests |
| No unauthorized lesson access or personal progress leakage | Risk-based security/authorization tests |
| Required CI checks green, without ignoring critical failures | Pipeline run and appropriate resolution decisions |
| Meets organizational standards for review, data handling, and operations | Review/contract, telemetry, and needed documentation |
| No unresolved blocking defects per policy | Verification logs and quality status |
| Increment is usable and integrated, not just a mocked demo | Verified in an appropriate environment |

The current DoD is the **commitment bound to the Increment**. If the organization mandates a DoD standard, the Scrum Team cannot adopt a lower DoD. The team may improve the standard through appropriate mechanisms, yet **must not lower quality mid-Sprint just for a deadline**.

### Distinguishing Three Commonly Confused States

- **Task coding finished:** merely a partially completed technical activity.
- **PBI meets DoD:** work forming a usable Increment at shared quality.
- **Released to a cohort:** target users can access it; availability may differ from the moment DoD is met.

Scrum **does not require waiting until Sprint Review to release an Increment**. The Review is not a release approval gate.

## 8. Sprint Planning: Three Topics at Kickoff

**Sprint Planning** initiates the Sprint through collaboration across the entire Scrum Team. The Scrum Guide specifies three topics: **Why is this Sprint valuable? What can be Done this Sprint? How will the chosen work get done?**

### Topic 1: Why Is This Sprint Valuable?

Lan presents the context and Product Goal; the team discusses reducing resume-learning friction. Everyone agrees on the Sprint Goal:

> **Sprint Goal:** "ACTIVE learners in linear courses on the web can use 'Continue Learning' to open the exact next lesson, with access control and quality meeting DoD, ready to pilot in the agreed cohort."

This is **one unified objective**, not three copied PBI titles labeled as a Goal. Scoping to the cohort and web channel keeps it focused, while authorization and DoD conditions protect quality.

### Topic 2: What Can Be Done This Sprint?

Developers examine actual team capacity, operational duties, past performance, uncertainty, and clarified PBIs. They select:

- **PB-101:** continue-learning API returning the right lesson with right permissions.
- **PB-102:** continue-learning button UI, completion state, and unauthorized state.
- **PB-103:** event observation for outcomes within permitted data boundaries.

**PB-104 offline sync** and **PB-105 AI suggestions** are not selected. This does not deny their future value; it keeps the Sprint Goal focused.

### Topic 3: How Will the Chosen Work Get Done?

Developers outline an initial plan:

1. Clarify acceptance examples and learning-permission invariants.
2. Verify API/authorization, including server-side denial tests.
3. Build UI based on the API contract, covering error/course-completed states.
4. Integrate continuously, keep PRs small, and run key end-to-end tests.
5. Set up minimal measurement events while protecting privacy.
6. Prepare feature flag, observability, and pilot kill switch.

### Who Estimates and Who Locks In the Amount of Work?

Developers are accountable for sizing Product Backlog Items and **selecting how much work they believe they can complete** given current capacity, after clarifying with the Product Owner. Lan **does not force-assign 20 story points**, and Minh **does not finalize the technical plan for them**.

### Output of Sprint Planning

The **Sprint Backlog** consists of the Sprint Goal, the selected PBIs, and the plan for delivering the Increment. Plan details **can continue to be refined and changed during the Sprint** — it is not a frozen ten-day contract.

## 9. Sprint Backlog – An Artifact Adapted by Developers

After Planning, a snapshot of the Sprint Backlog:

~~~text
SPRINT: 10 working days, two-week simulation
SPRINT GOAL:
  ACTIVE linear-course learners on web resume the exact lesson,
  with proper authorization, meeting DoD, ready to pilot for eligible cohort.

CHOSEN PBIs:
  PB-101 – API to select next lesson and enforce authorization
  PB-102 – UI for Continue Learning / Completed / Unauthorized
  PB-103 – Observe correct-lesson-open event within permitted scope

INITIAL PLAN:
  - PO + Developers + tester perspective: confirm acceptance examples
  - API/security tests before considering behavior safe enough
  - Early UI + API integration, small PRs, frequent CI runs
  - Check DoD per slice; prepare feature flag and pilot

RISKS / QUESTIONS:
  - Rule when a PENDING learner calls the API directly
  - Lesson ordering from Content Service; contract dependency
  - Telemetry events must avoid sending unnecessary personal data
~~~

### The Sprint Backlog Is Not a Command List

Developers may update the plan as they learn new things, for example:

- Moving someone from a new PBI to review/testing to finish a PBI close to Done.
- Adding negative-case tests upon discovering a gap.
- Working directly with the Content Service team to align on the contract.
- Negotiating scope with the Product Owner when it becomes impossible to satisfy both the goal and every secondary detail.

No one should treat evidence-based updates to the Sprint Backlog as **"breaking a commitment."** The commitment of the Sprint Backlog is the **Sprint Goal**, while the plan is an adaptive tool.

### The Sprint Goal Retains Stability

Do not arbitrarily alter the Sprint Goal just because a stakeholder thought of a new feature. During the Sprint, no changes are made that would **endanger the Sprint Goal**; quality does not decrease; scope may be clarified and renegotiated with the Product Owner as more is learned.

## 10. Two-Week Sprint Timeline: A Journey with Emerging Information

Assume the Sprint has **ten working days (D1–D10)**. Daily Scrums are held on every working day per Developers' schedule; the table below highlights **notable events**, not an exact transcript of every moment.

| Day | Key Observation or Event | Adaptive Action | Affected Artifacts |
| --- | --- | --- | --- |
| **D1** | Sprint Planning clarifies the goal and selects three PBIs | Developers plan integration aligned to DoD | Sprint Backlog formed, Sprint Goal clear |
| **D2** | Three Amigos align business examples; API/UI begin | Add negative tests and split small PRs | Details of PB-101/102 clarified |
| **D3** | API test reveals PENDING user can read lessons directly | Do not mark Done; verify and prioritize authorization | Sprint Backlog adds required fix/tests |
| **D4** | Server-side fix blocks access; CI includes denial tests | Review and re-verify access paths | PB-101 DoD evidence updated |
| **D5** | Stakeholder asks to add AI recommendations mid-Sprint | PO reviews value; avoids derailing Sprint Goal | Product Backlog updated with idea |
| **D6** | Content Service returns lesson order differently than assumed | Developers clarify contract, add integration tests | Sprint Backlog and risk log adjusted |
| **D7** | PB-101 meets DoD; PB-102 awaits review | Prioritize finishing UI before starting new work | Increment has full API slice; WIP drops |
| **D8** | PB-102 meets DoD; PB-103 checks events and privacy | Complete tests/telemetry for pilot | Increment has usable web journey |
| **D9** | PB-103 meets DoD; feature flag enabled for eligible cohort | Monitor signals and rollback path | Increment used before Sprint Review |
| **D10** | Sprint Review inspects outcomes/feedback; Retrospective improves practices | PO adapts Product Backlog; team chooses improvement action | Product Backlog updated, new action clear |

This scenario represents a **mostly successful Sprint carrying real risks**. Results cannot automatically turn "green" just because D10 arrived; each PBI is Done only with evidence of meeting DoD.

### Inspection Cadence Is Not Limited to Events

Developers may pair, review, test, and talk with the Product Owner **at any time during the Sprint**. Scrum events create a cadence for inspection and adaptation rather than forbidding collaboration outside meetings.

### Overview Diagram

~~~mermaid
flowchart TD
    PG["Product Goal"] --> PB["Ordered Product Backlog"]
    PB --> SP["Sprint Planning: Why / What / How"]
    SP --> SG["Sprint Goal + Sprint Backlog"]
    SG --> DS["Daily Scrum: inspect Goal and adapt plan"]
    DS --> DEV["Developers integrate, test, review, meet DoD"]
    DEV --> INC["Usable Increment"]
    INC --> SR["Sprint Review: inspect outcome with stakeholders"]
    SR --> PBU["Product Backlog adapted"]
    PBU --> PB
    INC --> RET["Sprint Retrospective: improve how we work"]
    RET --> NEXT["Try action in next Sprint"]
    NEXT --> SP
    DEV -. "New information" .-> DS
~~~

The diagram highlights relationships among artifacts and events; **an Increment can be created and released before the Review**, rather than appearing only after the final Sprint meeting.

## 11. Days D1–D2: From Learner Story to Verifiable Behavior

Right after Planning, the team has a **Product Backlog Item** clear enough to start, though not every edge case is listed yet. An, Chi, and Lan hold a short **Three Amigos** session.

### Three Perspectives in Clarification

| Perspective | Questions |
| --- | --- |
| **Business/Value – Lan** | What makes a learner eligible? How should course completion be shown? |
| **Implementation – An/Dũng** | Where do the API get lesson order and progress? How about concurrency and network failures? |
| **Testing/Risk – Chi** | What if a PENDING user hits the URL directly? What if someone sends another learner's ID? What about the final lesson? |

### From Conversation to Technical Plan

Developers decide to:

- Write unit tests for the next-lesson selection logic under fixed ordering.
- Use API/integration tests for **authorization**, since hiding a button in the UI does not protect direct requests.
- Add contract tests or protocol verification between Course/Content and Progress services.
- Use only synthetic or authorized learner data in tests.
- Split PRs small enough to review before the entire UI is done.

### TDD/XP Shortens the Feedback Loop

An illustrative **Red–Green–Refactor** cycle:

1. **Red:** test expects lesson two when lesson one is completed; test fails because logic does not exist yet.
2. **Green:** implement the simplest approach satisfying the agreed behavior.
3. **Refactor:** clean up code while keeping tests green and design boundaries intact.

Next, the team adds cases for the last lesson, empty data, unauthorized lessons, and race conditions at appropriate layers. **Green unit tests alone do not equal DoD**; integration risks and server-side permissions require their own evidence.

### Discussion Scenario

If Lan says "I want the button to be blue," should Developers treat that as a mandatory requirement? Clarify whether it reflects a **brand design rule, an accessibility standard, or a personal preference**. Self-management does not mean rejecting valid constraints, nor should every preference turn into a technical approval gate.

## 12. Daily Scrum: For Developers, Not a Status Meeting

On each working day of the Sprint, Developers use a **15-minute maximum** Daily Scrum to inspect progress toward the Sprint Goal and adapt the Sprint Backlog accordingly.

### Conversation Without Value

~~~text
Scrum Master: What did each of you do yesterday?
An: I coded the API; today coding more, no blockers.
Bình: I worked on UI; today more UI.
Chi: I'm testing, waiting for environment.
Scrum Master: Got everyone's status; keep pushing.
~~~

This conversation fails to show **whether the Sprint Goal is at risk and how the plan must change**.

### Effective Conversation

~~~text
An: The Sprint Goal needs authorized lesson resume. The PENDING API test is red,
    so PB-101 doesn't meet DoD yet — my top priority is reproducing and fixing it.

Chi: I have a direct request that leaks restricted content.
     I'll pair with An to verify impact and add tests.

Bình: The UI PR is ready for review, though API changes may affect it.
      Khoa, can you review the end-of-course flow before pulling another PBI?

Khoa: Sure. I'll review that before starting a new task.

Dũng: The Content Service lesson-order contract is still unclear.
      I've sent two examples with a clear contact person and response deadline.

An: So today's priorities are authorization, review, and contract confirmation.
    Let's update the Sprint Backlog; detailed debugging can happen after the meeting.
~~~

### Outcomes to Record on the Sprint Backlog

| Issue | Impact on Goal | New Plan |
| --- | --- | --- |
| PENDING reading content | Blocks PB-101 from meeting DoD | An + Chi reproduce, block unauthorized access, add integration tests |
| UI PR awaiting review | Can raise WIP, delay PB-102 completion | Khoa reviews before opening another PBI |
| Course/Content contract unclear | Risk of opening wrong lesson | Dũng follows up with right contact using concrete examples |

**The Daily Scrum is not the only time the plan can change.** For a high-impact vulnerability, the team follows security/incident procedures immediately upon discovery without waiting for the next day's meeting.

### Who May Attend?

The Daily Scrum is an event for the Developers. If the Product Owner or Scrum Master is **actively working on items in the Sprint Backlog**, they participate **as Developers**. No Scrum rule requires the Scrum Master to chair the meeting or the Product Owner to collect individual status reports.

## 13. Days D3–D4: Discovering an Authorization Bug and Choosing Action

Chi runs a simulated test:

~~~text
Given: Learner is logged in with a PENDING enrollment
When:  Directly calling the API to fetch a restricted lesson
Expected: Server denies access to the content
Actual: API returns content because it only checked whether the user was logged in
~~~

This is an **access-control failure**, not just a UI glitch. PB-101 cannot be Done. If a similar flaw exists in production, the appropriate security/incident channel must be triggered immediately; this simulation assumes the bug is caught in the integration environment.

### Options on the Table

| Option | Should Choose? | Reason |
| --- | --- | --- |
| Keep the test red but mark Done since the UI hides the button | **No** | Direct API still exposes data; violates DoD and authorization rules |
| Skip the authorization test to keep velocity up | **No** | Leaves bug unresolved and creates false reporting |
| Enforce authorization server-side and add negative integration tests | **Yes, under assumptions** | Aligns behavior with confirmed rules in the Increment |
| Halt all work indefinitely waiting for a manager | **Not by default** | If the team is authorized under policy to fix it, act proactively and escalate only what exceeds authority |
| Limit or halt rollout when risk affects users | **Yes when needed** | Protects users and data per current policy |

### Actions by Accountability

- **Developers:** reproduce, fix, test, review, and adapt the Sprint Backlog to protect the Sprint Goal.
- **Product Owner:** confirm ambiguous business rules; make scope and user impact transparent.
- **Scrum Master:** support team self-management, remove organizational impediments, and guard against pressure to "mark Done for appearances."
- **Security/Operations authorities:** engage if mitigating exposure or policy exceptions exceed the Scrum Team's authority.

### What Is the Increment at D4?

Code may pass CI after a fix, yet **only work integrated and meeting the full DoD** constitutes a usable Increment. If PB-101 still lacks a mandatory contract test, it cannot be marked Done even if unit and API tests are green.

## 14. Day D5: A New Request Arrives Mid-Sprint

A business stakeholder messages Lan:

> "Learners want AI lesson recommendations. Let's add it into this Sprint in time for Friday's showcase event."

This tests **purposeful adaptability**, rather than blindly defending the original plan or accepting every incoming demand.

### Reasonable Handling Process

1. **The Product Owner clarifies value and urgency:** is this real user feedback or a new idea?
2. **Developers assess impact on the Sprint Goal, capacity, DoD, data, and risk.**
3. If it does not serve the current Sprint Goal, **the Product Owner places the idea in the Product Backlog and orders it appropriately**.
4. If new information requires adjusting the scope of a selected PBI, Developers discuss with the PO to **renegotiate scope without losing the Sprint Goal**.
5. If the request violates data constraints or exceeds authority, **do not implement it just because someone asked**.

### Outcome in the Scenario

Lan records discovery questions for **PB-105**: do learners struggle to find the next lesson, or do they need personalized paths? The team **does not pull PB-105 into the Sprint**, staying focused on delivering an authorized, usable, measurable "Continue Learning" flow.

### Avoiding Two Extremes

- **Total scope freeze:** "Once planned, nothing may change" — contradicts the adaptive nature of the Sprint Backlog.
- **Accepting every change:** "Agile means flexible, so pull any new idea right in" — destroys focus and undermines Increment delivery.

### What If the Sprint Goal Actually Becomes Obsolete?

In Scrum, **only the Product Owner has the authority to cancel a Sprint if the Sprint Goal becomes obsolete**. Canceling a Sprint is an exceptional measure, not a routine escape hatch for technical trouble or shifting deadlines. Here, there is no evidence the Goal is obsolete, so the Sprint continues.

## 15. Day D6: An API Contract Dependency Forces Sprint Backlog Changes

Dũng discovers that the Content Service returns lessons using a **display-order attribute**, whereas the "Continue Learning" API assumed contiguous sequential numbers. Keeping the old assumption could open the wrong lesson whenever a lesson is hidden or reordered.

### What the Team Must Verify

- What is the **source of truth** for lesson sequence?
- Are there hidden or unpublished lesson statuses?
- If a learner completed lessons before the order changed, where do they resume?
- Do the API provider and consumer share the same understanding of the contract?
- Are these cases inside the Sprint's linear-course scope?

### Short Dependency Record

~~~text
PBI: PB-101 – Determine next lesson
Blocker: Unaligned interpretation of Content Service lesson ordering
Impact: Risk of opening the wrong lesson and failing acceptance criteria
Owner tracking: Dũng
Coordination contact: Content Service representative
Evidence needed: API examples for hidden lessons, reordered lessons, and final lesson
Next step: Confirm contract, write integration/contract tests
Escalation: If no decision arrives before the required integration point
~~~

### Right Actions by Developers

Developers can adapt the plan: prioritize contract tests, pair the relevant people, and narrow **confirmed scope** so they do not promise support for unverified edge cases. Whenever an adjustment affects product behavior or the likelihood of meeting the Sprint Goal, collaborate with the Product Owner.

Dũng must not report "waiting on another team" for five straight Daily Scrums without an owner, deadline, or safe fallback.

### What Does the Scrum Master Do?

Minh can help facilitate cross-team coordination or remove an organizational impediment, yet does not **decide business contracts or technical design on their behalf**. Even when external groups must collaborate, accountability for the Scrum Team remains unchanged.

## 16. Days D7–D8: Converging Toward an Increment Instead of Opening New Work

PB-101 meets DoD once permissions, lesson ordering, and related contracts are verified. PB-102 has one PR awaiting review and completion-state tests. PB-103 starts scoped instrumentation.

### A Flow-Based Choice

| Approach | Likely Consequence |
| --- | --- |
| Bình starts a new PBI because UI coding is done | Raises WIP while UI does not yet meet DoD |
| Khoa helps review PB-102 and Chi tests alongside Bình | Finishes a nearly-Done PBI and shrinks queues |
| Hà focuses solely on counting commits | Does not prove the Increment delivers value |
| Team prioritizes fixing red CI and authorization tests | Protects quality and integrability |

The team chooses **stop starting, start finishing**, drawing on Kanban/Lean thinking; Scrum does not mandate identical WIP limits for every team.

### When Is "Done" Marked?

Suppose PB-102 passes review, the UI handles the course-completed state, prevents unauthorized navigation, and relevant integration tests and CI pass. If all DoD criteria are satisfied, it can be marked Done. If tests remain missing or blocking bugs persist, **do not flip status merely to match a Sprint report**.

### Multiple Increments Can Form

Scrum permits creating **multiple Increments within a Sprint**; each adds cumulatively to prior Increments and must be verified to work together. There is no rule saying "the first Increment only exists when every Sprint PBI finishes."

For example, PB-101 can form a small integrated, DoD-compliant Increment. Once PB-102 meets DoD, the web journey gains tangible value. PB-103 adds authorized observability. Ensure **no unfinished dependency causes an unusable Increment to be called Done**.

## 17. Day D9: Early Delivery and Observing the Pilot Within Guardrails

Once PB-101 and PB-102 meet DoD, PB-103 is also verified against DoD with minimal event data. The Scrum Team can propose enabling the feature flag for an **eligible cohort** under agreed operational permissions.

### Illustrative Pilot Conditions

| Condition Area | Verification Example |
| --- | --- |
| **Access control** | API never serves restricted lessons to PENDING or unauthorized accounts |
| **Functionality** | ACTIVE users resume the right lesson; final lesson shows completed |
| **Quality** | Increment meets DoD with appropriate CI/integration tests |
| **Data** | Measurement events collect no unauthorized personal data |
| **Operations** | Telemetry, designated monitor, and feature-flag kill switch ready |
| **Scope** | Web linear courses and approved cohort only |
| **Bug channel** | Support and Developers know how to receive and triage feedback |

**Piloting is not an excuse to skip DoD.** An internal prototype or spike may not be production-ready, yet any Increment exposed to real users must comply with applicable standards and policies.

### Illustrative Short Pilot Data

Suppose during a brief observation window around D9–D10:

~~~text
Eligible returning group in pilot: 60 learners
Learners opening the exact next lesson: 33 learners

Pilot observed rate = 33 / 60 × 100% = 55%

Illustrative pre-Sprint baseline:
80 / 200 × 100% = 40%

Observed difference = 55% - 40% = 15 percentage points
Relative increase over baseline = 15 / 40 × 100% = 37.5%
~~~

These figures are **fictional, small-sample, and short-window**; they neither prove causal impact nor confirm improved long-term retention. Cohort differences, seasonality, content changes, measurement mechanics, and excluded learners must all be examined.

### Why Not Wait for Sprint Review to Release?

**Sprint Review is an inspection event to review outcomes and adapt next steps, not a mandatory release gate.** When an Increment is truly usable, meets DoD, and is permitted under release policy, delivering early yields useful feedback before the end-of-Sprint meeting.

## 18. How Artifacts Evolve Across the Sprint

The three artifacts foster transparency, and each carries a commitment. The table below captures **snapshots across stages**, not a set of extra bureaucratic paperwork.

| Point in Time | Product Backlog + Product Goal | Sprint Backlog + Sprint Goal | Increment + DoD |
| --- | --- | --- | --- |
| **Before Sprint** | Ordered list of PBIs; Product Goal on resuming learning | No Sprint Backlog for the new Sprint yet | Existing product Increments |
| **After Planning D1** | PBIs clarified; PB-104/105 remain in backlog | Sprint Goal plus PB-101/102/103 and initial plan | No new Increment required immediately at Planning |
| **D3 bug found** | Product Backlog order may stay unchanged | Add authorization fix/tests to the plan | PB-101 not yet DoD, cannot be called Done |
| **D5 AI idea** | PO logs and orders the idea appropriately | Protect Sprint Goal from unaligned scope expansion | Quality is never lowered |
| **D6 new contract** | May add questions for future PBIs | Developers adjust collaboration and tests | Marked Done only once contract is verified per DoD |
| **D7–D8** | PO continues refinement | Prioritize completing PB-101/102 | One or more DoD-compliant Increments |
| **D9** | Early pilot data informs future ordering | Track remaining items and risks | Increment usable by cohort |
| **D10 Review** | Reorder based on feedback | Current Sprint nearing end; do not turn Review into Planning | Inspect real software and evidence |

### What Belongs in Each Artifact?

- **Product Backlog:** an ordered collection of what is needed to improve the product, committed to the **Product Goal**.
- **Sprint Backlog:** **Sprint Goal + selected PBIs + plan** for delivering the Increment; commitment is the **Sprint Goal**.
- **Increment:** a concrete stepping stone toward the Product Goal, integrated, usable, and meeting the **Definition of Done**.

**Bug reports, WIP boards, test reports, deployment dashboards, and decision logs** are helpful tools, yet they are not the three official Scrum artifacts.

## 19. Sprint Review D10: Inspecting the Increment with Stakeholders

The Sprint Review exists to **inspect the outcome of the Sprint and determine future adaptations**, through collaboration between the Scrum Team and stakeholders. It is not merely a demo graded by managers.

### Illustrative 90-Minute Agenda

| Segment | Content | Participants |
| --- | --- | --- |
| **Context** | Recall Product Goal, Sprint Goal, and environmental changes | PO + Scrum Team + stakeholders |
| **Working Increment** | Web experience: ACTIVE resuming lessons, course end, PENDING denied | Developers demonstrate and discuss |
| **Done / Not Done** | PB-101/102/103 meet DoD, PB-104 not selected, cohort limits | Scrum Team transparently shares |
| **Data & Feedback** | Pilot 33/60 with caveats; support feedback, tests, and risks | Product Owner, learner support, stakeholders |
| **What Next** | Prioritize mobile sync, accessibility, or UX next? | Collaborative discussion |
| **Outcome** | Update Product Backlog and next hypotheses to test | PO accountable for backlog |

### Illustrative Dialogue

~~~text
Lan – PO: The Product Goal is helping learners return to the right lesson.
          Our Sprint Goal focused on linear courses on the web.

Chi – Developer: Here is a PENDING request calling the API directly
                 and the server denying access to restricted content.

Bình – Developer: Here is the ACTIVE flow opening lesson two and the
                  completed-course state when no lessons remain.

Support rep: Some learners switched devices and still saw stale progress.
             Is that a known limitation of the current cohort?

Dũng – Developer: Yes, offline/multi-device sync wasn't in this Sprint's slice.
                  We need to clarify use cases and data consistency risks.

Lan – PO: I'll weigh prioritizing PB-104 versus AI recommendations after
          reviewing more feedback and scoped data.
~~~

### What Should Not Happen at a Review

- Forcing Developers to read out personal task lists.
- Presenting a PBI that missed DoD as a completed Increment.
- Using a short pilot rate to claim the Product Goal is proven achieved.
- Reporting only story points without inviting stakeholder input.
- Waiting for Review "sign-off" before calling work Done when DoD is already met, or approving Done despite unmet DoD.

### Adapting the Product Backlog

For instance, after the Review, Lan keeps focus on reliability and prioritizes **investigating cross-device progress sync** over building an unvalidated AI recommendation engine. That is a **tentative decision** grounded in limited data, subject to ongoing updates.

## 20. Sprint Retrospective D10: Purposeful Way-of-Working Improvement

The Sprint Retrospective **concludes the Sprint**. The Scrum Team inspects how the last Sprint went with regards to individuals, interactions, processes, tools, and Definition of Done, identifying ways to increase quality and effectiveness.

### Do Not Turn Retro Into Individual Blame

An unhelpful framing:

> "An caused the bug because the API code lacked permissions; next Sprint An must be more careful."

A learning-oriented framing:

> "Why were direct authorization tests missing before API integration? What about our acceptance examples, test data, and review flow caused us to see this risk late?"

The Scrum Team remains accountable for fixing defects, yet **analyzing mechanisms and prevention** yields far greater value than blaming one person.

### Three Signals Worth Inspecting

| Observation | Mechanism Hypothesis | Candidate Improvement |
| --- | --- | --- |
| PENDING tests written after most API code was done | Acceptance examples lacked negative cases | Three Amigos for auth-related PBIs before In Progress |
| Lesson-order contract queried on D6 | Missing early cross-team examples | Confirm contract and create tests before dependent UI work |
| UI waited two days for review | Review deprioritized under high WIP | Finish nearly-Done PRs before pulling new work |

### Selecting One Verifiable Action

> "In the next Sprint, for every access-control PBI, Lan, one Developer, and a testing perspective will agree on at least one **allowed** example and one **denied** example before starting. Chi tracks this with the team; after the Sprint we inspect how often risks were caught pre-code, prep time, and escaped defects. Keep, adjust, or drop if unhelpful."

This action defines **scope, owner, timing, evidence, and guardrails**. It is not a vague slogan like "Communicate better."

### Improvements Can Enter the Next Sprint Backlog

In Scrum, the most impactful improvements should be addressed soon; the team may even add them to the next Sprint Backlog. There is no need to launch a massive parallel "transformation project" just to improve engineering practices inside a Sprint.

### Sensitive Issues

Retrospectives do not replace reporting channels for security, harassment, or serious misconduct. Protect privacy and engage authorized people when appropriate; never pressure individuals into sharing sensitive matters in front of the whole team.

## 21. Full Mapping Table: Accountabilities, Events, Artifacts, and Commitments

Use this table to verify whether learners connect **who is accountable** with **which object is inspected and adapted**.

| Situation | Primary Accountability | Appropriate Event / Activity | Artifact / Commitment |
| --- | --- | --- | --- |
| Define desired future product state | PO accountable for value; Scrum Team aligns | Discovery, refinement, Sprint Review | Product Backlog / Product Goal |
| Order PBIs using learner feedback | PO | Refinement, post-Review, or as needed | Product Backlog / Product Goal |
| Select feasible Sprint workload | Developers, clarifying goal with Scrum Team | Sprint Planning | Sprint Backlog / Sprint Goal |
| Plan execution and divide work | Self-managing Developers | Sprint Planning and continuously in Sprint | Sprint Backlog / Sprint Goal |
| Spot Sprint Goal at risk | Developers | Daily Scrum and any needed collaboration | Sprint Backlog / Sprint Goal |
| Spot failing API authorization test | Developers handle quality; security joins if needed | Testing/CI/incident per severity, without waiting | Increment / DoD |
| Negotiate scope mid-Sprint | Developers and PO per accountabilities | Collaborate anytime in Sprint | Sprint Backlog / Sprint Goal; Product Backlog if needed |
| Prove PBI quality completeness | Developers | Continuous review/test/CI integration | Increment / DoD |
| Inspect outcome with stakeholders | Scrum Team and stakeholders; PO adapts backlog | Sprint Review | Increment / DoD; Product Backlog / Product Goal |
| Improve collaboration and defect prevention | Scrum Team; SM supports effectiveness | Sprint Retrospective | Improvement action, possibly next Sprint Backlog |
| Apply Scrum purposefully | SM accountable for Scrum setup/effectiveness; whole team practices | Across all events | Entire Scrum system |

### Do Not Turn This Table Into a New Approval Hierarchy

The table illustrates **who owns what accountability and what must stay transparent**, not that every cell requires managerial sign-off. Wherever organizational authority is needed for data, budget, contracts, or safety, clarify those policies separately.

## 22. What If the Sprint Does Not Complete All Selected PBIs?

Scrum does not guarantee every estimate made in Sprint Planning proves exact. A Sprint may encounter new data, incidents, or external dependencies.

### Scenario Variation

Suppose PB-101 and PB-102 meet DoD, while PB-103 has not finished privacy verification on telemetry events. PB-103 **cannot be marked Done** just because "analytics is minor." It is not part of the completed Increment.

### Required Actions

1. **Be transparent** about what did and did not meet DoD, without changing status for appearances.
2. **Inspect the Sprint Goal:** do PB-101/102 already deliver an authorized web journey eligible for pilot, or was PB-103 indispensable to calling the outcome ready to trial?
3. **Negotiate scope with the PO** if new information makes the Sprint Goal hard to reach, without lowering quality.
4. **Return unfinished work to the Product Backlog** for the Product Owner to review and order appropriately, rather than automatically carrying it over as pre-committed for the next Sprint.
5. **Use the Retrospective** to improve planning, data readiness, and coordination — never as a productivity blame tool.

### Never Use Percentages to Mask Quality

Saying "PB-103 is 95% done" only expresses perceived effort, not DoD compliance. For a learner-data privacy risk, the remaining 5% may be the **most critical part**.

### Sprint Goal vs. Individual PBIs

The Sprint Goal is the overarching objective. A Sprint can **leave some planned PBIs unfinished and still achieve its Sprint Goal**, provided the resulting Increment fulfills the goal and meets DoD. Conversely, finishing many PBIs does not achieve the Sprint Goal if they fail to deliver the agreed value.

## 23. Distinguishing Three Types of Change Mid-Sprint

| Change Type | Example | How to Handle |
| --- | --- | --- |
| **Execution plan adjustment** | Shift a Developer onto review to shrink queues | Developers adapt Sprint Backlog without PO step-by-step approval |
| **Scope clarification / negotiation** | Linear web courses supported, offline sync out of scope | Developers and PO collaborate to protect Sprint Goal and feasibility |
| **Information rendering Sprint Goal obsolete** | Product policy removes the need for "Continue Learning" in target cohort | PO has authority to cancel Sprint if Goal becomes obsolete |

### A Business Policy Change Is Not "Technical Freedom"

If the team unilaterally decides PENDING users may view restricted lessons "to reduce UX friction," that is a **change in product and authorization policy**, not a technical tweak inside the Sprint Backlog. It requires business and data-control authority.

### An Urgent Bug Does Not Wait for Daily Scrum

If production leaks content to unauthorized users, the team acts immediately per incident procedure, then updates the Sprint Backlog and discusses impact with the PO. Scrum events are never barriers to incident response.

### When the PO Wants to Add a New PBI

No Scrum rule turns selected PBIs into an unchangeable contract. Neither is there a rule that "the PO can assign extra tasks anytime." Look at the **Sprint Goal, capacity, trade-offs, and Developers' self-management**.

## 24. Scrum Alongside Kanban, XP, and Lean in One Sprint

The simulation uses Scrum as its framework while combining engineering and flow practices **to address observed problems**.

### Scrum Sustains Learning Cadence and Direction

Product Goal, Sprint Goal, and DoD establish direction and quality standards; events provide regular opportunities for inspection and adaptation. They are not an "attendance system."

### Kanban Reduces Unfinished Work

The team can visualize flow as **Ready → In Progress → Review → Test/Integration → Done** with clear policies. Work Item Age of unfinished PBIs, Review/Test WIP, or blocked time show Developers the **bottlenecks hindering the Goal**.

### XP Accelerates Technical Feedback

TDD for lesson-selection rules, CI, API/contract tests, and refactoring help catch defects early. Pair programming spreads knowledge whenever multiple Developers need to support the authorization module.

### Lean Asks End-to-End Questions

Writing code one day faster only to wait five days in review does not get features to learners proportionately sooner. Shrinking batch sizes, wait times, and rework can create more value than starting more tasks.

### Do Not Confuse Framework and Complementary Practices

Using WIP limits or TDD **does not make a team stop doing Scrum**. Conversely, holding a few Scrum meetings without a Sprint Goal, DoD-compliant Increment, or true accountabilities does not constitute operating full Scrum.

## 25. Measuring Flow and Quality Without Turning Metrics Into Personal KPIs

Suppose the team tracks the three selected PBIs; every metric must include **definition and context**.

| Signal | Intended Use | Interpretation Risk |
| --- | --- | --- |
| **WIP** | Are many items open while few reach Done? | Counting subtasks inflates numbers artificially |
| **Work Item Age** | Which unfinished PBIs are aging? | Must never blame the card assignee |
| **Cycle Time** | How long from policy-defined start → Done? | Not identical to request → user availability |
| **Throughput** | Number of PBIs/value units finished per period | Varying PBI sizes skew cross-Sprint comparisons |
| **CI latency / flaky tests** | Is technical feedback fast and reliable? | Fast runs do not prove tests cover real risks |
| **Escaped defects** | Which bugs affect users post-release? | Higher report counts may reflect better detection |
| **Pilot outcome** | Did learners open the right lesson with clear cohort/denominator? | Do not infer causality from small observations |

### Example WIP and Completion Across Three Selected PBIs

| Milestone | PB-101 | PB-102 | PB-103 | Done PBIs |
| --- | --- | --- | --- | ---: |
| D3 | In Progress, auth test red | In Progress | To Do | 0 |
| D6 | Review/Test after auth fix | In Progress | To Do | 0 |
| D7 | Done | Review | In Progress | 1 |
| D8 | Done | Done | Review/Test | 2 |
| D9 | Done | Done | Done | 3 |

If WIP is defined as the count of **started PBIs not yet Done**, the snapshots show WIP of **2 at D3, 2 at D6, 2 at D7, 1 at D8, and 0 at D9**. When reading another board's charts, verify whether the card unit is a **PBI, task, or PR** — never double-count subtasks alongside their parent PBIs for the same flow.

No Scrum rule requires reporting "Done = 3." Here, the meaningful result is an **integrated, valuable, DoD-compliant Increment serving the Sprint Goal**.

### Metrics Must Resist Gaming

Never use velocity or story points to grade individuals. Never weaken DoD to boost throughput. Never drop stuck PBIs from the sample if your goal is measuring wait time; track Work Item Age alongside Cycle Time.

## 26. Guide to Facilitating the Simulation in a Class or Study Group

Learners can run this exercise in **90–150 minutes** or split across two sessions. This is a learning workshop duration, **not the actual length of a Sprint or Scrum events**.

### Preparation

- Groups of **5–8 learners**, combining roles if smaller; state dual roles clearly.
- Role cards for **PO, Scrum Master, Developers**, plus 1–2 learners playing stakeholders.
- Boards for Product Backlog, Sprint Backlog, workflow columns, and an Increment/DoD area.
- Surprise event cards for **D3, D5, D6, and D9**.
- Sample acceptance criteria, fictional test reports, and pilot outcome sheets.

### Simulation Rounds

| Round | Simulation Focus | Learner Deliverable |
| --- | --- | --- |
| **A – Kickoff** | Present Product Goal, Product Backlog order, and permission bounds | Product Goal/DoD read and understood |
| **B – Planning** | Clarify Why/What/How and craft Sprint Goal | Sprint Backlog with PBIs, plan, and risks |
| **C – Daily + Adaptation** | Receive auth bug, contract, and AI request cards | Decisions and updated Sprint Backlog |
| **D – Increment** | Apply DoD checklist to classify Done / Not Done | List of valid Increment parts and unfinished work |
| **E – Review** | Demonstrate scenario, inspect feedback and outcome | Adapted Product Backlog and new questions |
| **F – Retro** | Examine delay/defect mechanisms, pick testable action | One improvement action with owner, timeframe, guardrail |

### Role Assignment Without Creating "Fake Scrum"

A class may assign someone to challenge from a QA or operations perspective, yet when simulating Scrum, **do not invent a separate QA role with sign-off authority over DoD**. People with testing skills act as Developers when building the Increment inside the Scrum Team; external stakeholders bring business perspectives and constraints.

### Questions Facilitators Should Ask

"Which artifact, commitment, and accountability does this decision rest on?" is far more useful than "Did the team follow all the meeting rituals?"

## 27. Scenario Cards for Players

Deal cards sequentially; players should avoid reading all answers in advance.

### Card A – After Planning

> The Product Owner says: "We must finish all five PBIs because users need full functionality." Developers see only three PBIs can realistically meet DoD this Sprint. Who decides how many PBIs are selected? Is the Sprint Goal "Complete five tickets"?

**What to watch for:** Developers decide feasible capacity; the Scrum Team collaborates on a valuable Sprint Goal, while the PO owns the Product Backlog and value. Never over-commit just to appease a stakeholder.

### Card B – D3, Red API Test

> When a PENDING user calls the API directly, the backend returns restricted content. Someone suggests: "Hide the UI button for now and release anyway."

**What to watch for:** Do not mark Done or release risky exposure; respond by severity, fix authorization server-side, add tests, and keep impacts transparent.

### Card C – D5, New Request

> A stakeholder wants AI recommendations squeezed into this Sprint for Friday's showcase.

**What to watch for:** Evaluate value, impact, authority, and risk; log in Product Backlog if appropriate without breaking the Sprint Goal or data rights.

### Card D – D6, API Contract Shift

> The Content team explains lesson numbers do not match display sequence when lessons are hidden.

**What to watch for:** Developers clarify the contract, create tests, adapt the plan, and set a cross-team owner; never keep building silently on false assumptions.

### Card E – D8, Review Bottleneck

> Three PRs are waiting for review, yet one Developer wants to start PB-104 because they feel "free."

**What to watch for:** Check the Sprint Goal, WIP, and chance to finish nearly-Done PBIs; do not confuse "keeping everyone busy" with effectiveness.

### Card F – D9, Pretty Outcome, Broken Guardrail

> Many pilot learners click "Continue Learning," yet telemetry shows a PENDING account accessed a restricted lesson.

**What to watch for:** Safety guardrails outrank growth metrics; throttle/halt rollout, respond, investigate, and fix per policy without waiting for Review.

### Card G – D10, Unfinished PBI

> PB-103 is 95% complete because telemetry events still lack privacy sign-off.

**What to watch for:** Do not include in Increment; make Sprint Goal and Product Backlog impact transparent. Remaining work does not automatically carry over as pre-committed for the next Sprint.

## 28. Grading Simulation Outcomes by Evidence, Not Memorized Labels

A study group can recite 3–5–3–3 yet still make poor decisions under new data. Use this **rubric** as feedback on practice quality, not for grading real employee performance.

| Criterion | Not Yet Met | Developing | Met in Scenario |
| --- | --- | --- | --- |
| **Product Goal / Sprint Goal** | Lists tasks only | Goal exists but rarely guides choices | Uses Goal to prioritize and negotiate scope |
| **Accountabilities** | PO/SM assign tasks, Developers report | Partial delegation with overlaps | Clear, transparent decision authority |
| **Artifacts + commitments** | Only a ticket board | Has backlog/Increment, confuses Done | Accurate Product/Sprint Backlog, Increment, commitments |
| **Daily Scrum** | Roll-call status updates | Mentions blockers, lacks plan adaptation | Developers inspect Goal and adapt Sprint Backlog |
| **Quality / DoD** | Treats code complete as Done | Tests exist but miss authorization | Increment marked Done only when full DoD & safety hold |
| **Handling change** | Accepts everything or freezes everything | Adapts without stating trade-offs | States options, impacts, authority, preserves Goal |
| **Review** | Boss-facing demo for grading | Collects feedback without backlog change | Inspects Increment, outcome, adapts Product Backlog |
| **Retro** | Blames people or writes slogans | Has actions without measurement | Action has owner, scope, timing, and evidence |

### Reflection Prompt After Each Round

> "If real learners experience the result of this decision, what could improve, what could cause harm, and how would the team **know**?"

Scrum is more than meeting rules; it provides a framework for **learning from reality to create value within safe boundaries**.

## 29. Independent Practice Exercises – 15 Questions

### Additional Context

Assume by D8 of the simulated Sprint:

- PB-101 has met DoD.
- PB-102 finished coding but has not yet run unauthorized-state tests.
- PB-103 lacks proper approval for user identifiers inside events.
- A stakeholder declares: "A good KPI is 100% story points Done."
- The Product Owner wants to prioritize a new "Study Reminder Notifications" feature next Sprint.
- Integration tests catch Content Service changing lesson ordering, causing wrong lessons to open in some cases.

### Questions

1. Name Scrum's **three accountabilities** and the main responsibility of each.
2. List the **five Scrum events**; which event contains all the others?
3. Correctly pair the **three artifacts** with the **three commitments**.
4. How should Sprint Planning answer **Why, What, and How**?
5. May Developers modify the Sprint Backlog during the Sprint, and what key constraint applies?
6. Who is accountable for sizing PBIs, and who holds authority to order the Product Backlog?
7. Can PB-102 be marked Done just because coding is complete? Why or why not?
8. May PB-103 be piloted if it includes unapproved data?
9. Does saying "a PBI is 95% complete" substitute for meeting DoD?
10. When integration tests detect wrong-lesson opens, what adaptation should happen at Daily Scrum?
11. If a manager wants delivery dates and risks, must they attend Daily Scrum so each person gives a report?
12. Should the Product Owner immediately push "Study Reminder Notifications" into the current Sprint?
13. Must a DoD-compliant Increment wait until Sprint Review to be released?
14. If PB-102 is not Done at Sprint end, does it automatically become a committed item at the start of the next Sprint?
15. Choose **one Retrospective action** addressing what happened and state the evidence to check its effectiveness.

## 30. Reference Answers and Explanations

### Questions 1–3: Scrum Foundations

1. **Product Owner:** maximize product value and manage the Product Backlog effectively. **Developers:** create a usable, DoD-compliant Increment and self-manage the Sprint plan. **Scrum Master:** establish Scrum as defined and help the Scrum Team and organization improve effectiveness.
2. Five events: **Sprint** (container), **Sprint Planning**, **Daily Scrum**, **Sprint Review**, and **Sprint Retrospective**.
3. **Product Backlog ↔ Product Goal; Sprint Backlog ↔ Sprint Goal; Increment ↔ Definition of Done**.

### Questions 4–6: Planning and Self-Management

4. **Why:** why this Sprint is valuable, yielding the Sprint Goal. **What:** which PBIs can become Done this Sprint given real capacity. **How:** Developers plan how to build a DoD-compliant Increment.
5. **Yes.** Developers adapt the Sprint Backlog as they learn new information, focused on the Sprint Goal; they must not lower quality or endanger the Goal, and renegotiate scope with the PO when needed.
6. **Developers** are accountable for sizing; the **Product Owner** is accountable for ordering and effective Product Backlog management, consulting others as helpful.

### Questions 7–9: Quality and Data

7. **No.** PB-102 lacks tests for unauthorized states, failing applicable DoD/acceptance conditions, so it is not Done.
8. **No under the prompt's conditions.** PB-103 must meet data policies and mandatory checks; deploy only once valid conditions hold.
9. **No.** Completion percentage never replaces DoD verification; the remaining 5% may hold the most critical quality control.

### Questions 10–12: Inspection and Adaptation

10. Developers assess Sprint Goal impact, prioritize reproduction and fixes, coordinate with Content Service to clarify the contract, add tests, and update the Sprint Backlog — without waiting for Sprint Review to raise high-impact bugs.
11. **Not necessary.** Managers can consult the board, Increment, risks, forecasts, and appropriate channels. Daily Scrum is for Developers to inspect and adapt, not a status report for management.
12. **Not automatically.** The PO evaluates value and orders the Product Backlog; if it affects the current Sprint, they collaborate with Developers while protecting the Sprint Goal and DoD. Here, it fits refinement/a future Sprint.

### Questions 13–15: Increment, Backlog, and Improvement

13. **No.** Any Increment meeting DoD may be released mid-Sprint per release policy. Sprint Review is not a release gate.
14. **No.** Unfinished work returns to the Product Backlog to be reviewed and reordered; the next Sprint Planning decides what to select based on the new Goal and capacity.
15. Example: "In the next Sprint, before starting any PBI affecting permissions or course state, Developers and PO align on at least one allowed example and one denied example, backed by API/integration tests. Chi tracks this; we review late-caught defects and clarification time without relaxing DoD. After the Sprint, we decide to keep, adjust, or stop." This action has an **owner, scope, timeframe, and evidence**.

### What Matters in the Solutions

Good decisions do not come from memorizing rigid steps. Learners must consistently connect **user value → Goal → decision authority → DoD → verifying data → adaptation**.

## 31. Common Mistakes When Simulating a Sprint

| Mistake | Why It Is Wrong or Harmful | Better Practice |
| --- | --- | --- |
| **Sprint Goal is a list of 10 tasks** | Fails to explain why the Sprint matters | State a cohesive outcome serving the Product Goal |
| **PO assigns tasks to Developers** | Erodes self-management and blurs accountability | PO clarifies value; Developers choose implementation |
| **SM collects daily personal status** | Turns Daily Scrum into roll call | Developers inspect Sprint Goal and shared plan |
| **Using three questions guarantees good Scrum** | Ritual alone does not ensure inspection-adaptation | Check whether the plan actually adapts when needed |
| **Every planned PBI must finish at all costs** | Pressures dropping DoD when reality shifts | Keep quality transparent, adapt plan, protect Sprint Goal |
| **Arbitrarily changing Sprint Goal for a stakeholder** | Destroys focus and commitment | PO and Scrum Team weigh value; Goal isn't changed lightly |
| **Code complete equals Done** | Increment lacks verified quality | Rely on DoD and appropriate testing |
| **Keep auth tests red to hit a deadline** | Risks exposing restricted content | Fix defect, safely narrow scope, or withhold release |
| **QA tests only at the end of the Sprint** | Late feedback, expensive rework | Continuous quality across the Sprint: ATDD/CI/XP |
| **Wait until Sprint Review to release** | Delays learning and creates an artificial gate | Ship DoD-compliant Increments per policy when ready |
| **Sprint Review is a staff performance review** | Suppresses honest feedback, breeds defensiveness | Inspect Increment, environment context, and backlog |
| **Retrospective only writes "try harder"** | No way to check effectiveness | Small action with owner, timeframe, outcome/guardrail |
| **Unfinished work auto-rolls to next Sprint** | Bypasses backlog ordering and fresh capacity planning | Return to Product Backlog for re-evaluation |
| **Comparing story points across teams** | No shared unit; encourages point inflation | Use contextual data across outcomes, flow, and quality |
| **Equating DoD with PO liking a demo** | Lacks objective shared standard | DoD is the Increment's commitment |
| **Calling every UI experiment production-ready** | Confuses prototype/spike with Increment | Release only work meeting DoD and guardrails |
| **Mistaking pilot clicks for retention** | Different concepts, missing denominator | Define true outcome and measurement window |
| **Opening new PBIs while Review piles up** | High WIP, less finished value | Help finish, address blockers, protect Sprint Goal |
| **Hiding security risks to keep reports green** | Harms users and destroys transparency | Report via incident channel and act immediately |
| **Claiming "Scrum forbids changing the plan"** | Confuses the Goal with Sprint Backlog details | Developers adapt the plan toward the Goal |

## 32. One-Page Practice Template

~~~text
SPRINT NAME / DURATION:
PRODUCT GOAL:
SPRINT GOAL:
CHARACTERS AND ACCOUNTABILITIES:
  Product Owner:
  Developers:
  Scrum Master:

PRODUCT BACKLOG (ORDERED):
  1.
  2.
  3.
  Unselected items:

SPRINT BACKLOG AFTER PLANNING:
  Selected PBIs:
  Initial plan:
  DoD and guardrails:
  Dependencies / open questions:

DAILY SCRUM / MID-SPRINT DECISIONS:
  Day / new information:
  Impact on Sprint Goal:
  Action / owner / milestone:
  Sprint Backlog adjustment:
  Items requiring PO or authorized confirmation:

INCREMENT:
  Parts meeting DoD:
  Test / integration / CI evidence:
  Unfinished parts and reasons:
  Availability / feature flag / cohort (if any):

SPRINT REVIEW:
  What was delivered and inspected:
  Feedback / outcome / sample limits:
  Product Backlog adjustments:

SPRINT RETROSPECTIVE:
  Observation on ways of working:
  One improvement experiment:
  Owner / when to review / how to verify impact:
  Non-negotiable guardrails:
~~~

### A Quality Simulation Records Unknowns Too

If learners do not know an API contract or lack permission to use certain data, write **"Unknown – who confirms – by when a conclusion is needed"** rather than inventing rules to make the scenario look neat. Agile autonomy requires **evidence-based decisions under proper authority**, not pretended certainty.

## 33. Self-Assessment Checklist Before Concluding the Simulation

- [ ] Is the **Product Goal** phrased around learner outcomes and properly tied to the Product Backlog?
- [ ] Is the Product Backlog an **ordered, evolving list** rather than a fixed contract?
- [ ] Are **Product Owner, Developers, and Scrum Master** distinguished by accountability?
- [ ] Do Developers self-manage **how to build, organize work, and adapt the plan** during the Sprint?
- [ ] Does the Scrum Team share a clear understanding of the **Sprint Goal** and why the Sprint is valuable?
- [ ] Does Sprint Planning answer **Why, What, and How** rather than merely splitting tasks?
- [ ] Does the Sprint Backlog contain **the Goal, selected PBIs, and a plan** to deliver the Increment?
- [ ] Is the Daily Scrum run by Developers to **inspect the Goal and adapt the plan**?
- [ ] Does the Daily Scrum respect the **15-minute** timebox without becoming a management status report?
- [ ] Do blockers have an owner, next step, and check-in milestone rather than just "waiting"?
- [ ] When an API authorization flaw appears, does the team **refuse to mark Done or release out of policy**?
- [ ] Are **PENDING/ACTIVE states, data read permissions, and edge cases** clarified?
- [ ] Are appropriate tests applied by risk: unit, API/integration, contract, CI?
- [ ] Do completed PBIs carry **evidence of meeting DoD**?
- [ ] Are **task code complete, DoD-compliant Increment, and user availability** clearly distinguished?
- [ ] Does the Sprint Backlog adapt to new information **without breaking the Sprint Goal**?
- [ ] When stakeholders raise new requests, do the Product Owner and Developers **assess impact and scope**?
- [ ] Does the team avoid using Agile to override data policies or bypass authorized decision-makers?
- [ ] When cross-team dependencies appear, are there clear owners, questions, and escalation paths?
- [ ] Does the team monitor WIP, Work Item Age, and review/test queues when waiting occurs?
- [ ] Can Increments **be formed and delivered multiple times within a Sprint** when meeting DoD and policy?
- [ ] Does the Sprint Review include **a real Increment, feedback, and Product Backlog adaptation**, not just slides?
- [ ] Is Sprint Review **kept from acting as a mandatory release gate** or rubber-stamping unfinished PBIs?
- [ ] Does the Retrospective conclude the Sprint with **concrete improvement actions** rather than personal blame?
- [ ] Are unfinished PBIs kept transparent and **not automatically committed to the next Sprint**?
- [ ] Are outcomes evaluated with **denominators, cohorts, and measurement windows**, avoiding causal claims from tiny samples?
- [ ] Are guardrails preserved for learning permissions, data privacy, DoD, and sustainable pace?
- [ ] Can learners explain **who decided, based on what evidence, and which artifact changed** in every situation?
- [ ] Is the Scrum framework distinguished from **complementary Kanban, XP, Lean, and ATDD practices**?
- [ ] After the Sprint, does the team understand **value delivered, remaining risks, and the next experiment to run**?

**Remember:** **A Sprint is not judged by memorizing event names or closing every task.** The Scrum Team uses the **Product Goal to hold product direction, the Sprint Goal for short-term focus, and the Definition of Done to protect Increment quality**. The Product Owner maximizes value, Developers self-manage creating a DoD-compliant Increment, and the Scrum Master fosters an effective Scrum setup. Sprint Planning initiates the plan, Daily Scrum supports daily adaptation, Sprint Review inspects outcomes with stakeholders, and Sprint Retrospective improves how the team works. Only when early feedback, clear user stories, automated testing, transparent workflow, and sound risk management work together does a team truly **deliver value incrementally and adapt responsibly in the spirit of Agile**.

# Distinguishing Epic, User Story, Task, Bug, and Spike

## 1. Why Distinguish Five Types of Work Items?

A Product Backlog in software development can hold large needs requiring exploration, capabilities small enough to ship to users, technical implementation steps, defects to fix, and unanswered questions. If everything is recorded identically under the label "task," the team easily loses sight of **the value to achieve**, estimates inconsistently, and starts many items in parallel while finishing few complete outcomes.

For example, an online learning platform receives a request: "Improve how learners enroll in and start courses." During a meeting, people propose:

- Build the entire course registration system.
- Let learners enroll in a free course.
- Create an enrollment API and add a uniqueness constraint to prevent duplicate registrations.
- Fix a bug where learners are told enrollment succeeded yet still lack access to lessons.
- Check whether the current payment provider supports asynchronous transaction confirmation.

These are five types of work with distinct purposes. The team needs to know which states a **large goal**, which delivers **usable value**, which is an **implementation step**, which addresses an **existing discrepancy**, and which generates **information for a decision**.

Within Agile, distinguishing these helps connect a need to user stories and prioritization decisions; coordinate via Scrum or Kanban; apply XP engineering practices to protect quality; and observe **early feedback**, **incremental product delivery**, and **workflow** for continuous improvement.

> **Note:** Epic, user story, task, bug, and spike are widely used planning concepts and conventions, **not five mandatory item types defined by the Scrum Guide**. In Scrum, *Product Backlog Item* (PBI) is the overarching term; teams can use labels suited to managing their work. Avoid turning a project-management tool's taxonomy into a "mandatory Agile rule."

## 2. Quick Comparison Table

| Item Type | Core Question | Expected Output | Learning Platform Example |
| --- | --- | --- | --- |
| **Epic** | What large goal or cluster of needs requires multiple slices? | Value scope broken into prioritizable, deliverable parts | "Learners can enroll in and manage their courses" |
| **User story** | Who needs what capability to achieve what benefit? | Verifiable user behavior in a finished increment | "As a learner, I want to enroll in a free course to start learning" |
| **Task** | What concrete step is needed to complete the work? | A finished piece of coding, testing, or design | "Add uniqueness constraint for active enrollments" |
| **Bug (defect)** | Where does actual behavior violate agreed expectations? | Discrepancy fixed with verification evidence | "Double-clicking creates two active enrollments for the same course" |
| **Spike** | What uncertainty must be resolved before committing to a design or estimate? | Findings, evidence, recommendations, and remaining risks | "Test how payment callbacks handle duplicate webhook delivery" |

An item can **change state or be decomposed** as the team learns more. An epic can split into stories; stories have tasks; a bug might surface while building a story; a spike might yield new stories or lead the team to drop an option. These relationships are helpful, yet do not form a rigid hierarchy for every case.

### Do Not Use "Size" as the Only Criterion

Epics are usually larger than user stories, yet two items each taking three days can still be different types: a story delivers new user behavior; a spike spends three days checking feasibility; a bug spends three days restoring promised behavior. **Purpose and completion criteria** matter more than labels and hour counts.

## 3. Epic: Large Value Scope Needing Smaller Slices

An **Epic** describes a goal or set of needs too broad to implement, verify, and deliver as a single small item. It often spans multiple planning cycles or releases. Epics help connect stories to a **product outcome**, preventing the backlog from turning into a disconnected list of features.

**Example epic:**

> "Enable learners to self-enroll, view, and manage access to their courses, reducing support inquiries for enrollment confirmation."

A useful epic may note the goal, affected user groups, initial evidence, boundaries, and hypotheses still needing validation. An epic is not automatically a commitment to build every capability listed upfront. As real user behavior shifts, the contents or order of stories inside an epic can be adjusted.

### Splitting an Epic by Usable Value

Candidate value slices for the epic above:

1. Logged-in learners enroll in an **open free course** and open the first lesson.
2. Learners view their **enrolled courses list** and resume learning.
3. Eligible learners **cancel enrollment** and see clear consequences per policy.
4. Learners **enroll in paid courses** after a valid transaction is confirmed.

These slices deliver distinct, verifiable value and do not strictly have to be built in the order listed. The Product Owner and team use value, risk, dependencies, and feedback to prioritize.

**Ineffective split:** Splitting "Registration Epic" into "Database Story," "Backend Story," and "Frontend Story," where each story is only truly done when the others finish. That is actually splitting by technical layer. If no user can use anything after each individual story, the team has not gained the benefit of incremental delivery.

### When Should an Epic Be Closed?

You do not need to finish 100% of ideas ever attached to it. An epic can be considered fulfilled when target outcomes are verified and remaining ideas are no longer worth prioritizing, or it may be stopped based on new evidence. Rules for "closing an epic" are a team/organizational management policy and should be stated clearly.

## 4. User Story: A Need Small Enough to Discuss and Verify Value

A **User story** describes a capability from the beneficiary's viewpoint. Common template:

> As a **[role/beneficiary]**, I want **[capability]**, so that **[desired benefit or outcome]**.

Example:

> "As a logged-in learner, I want to enroll in an open free course so that I can start learning right from the course details page."

A story emphasizes **who** and **why**. A one-line sentence is not automatically a complete requirement. The team still must discuss key rules and examples: eligibility, permissions, repeated clicks, and feedback when a course is closed.

### 3C Completes the Story

- **Card:** short description of the need to start things off.
- **Conversation:** discussion among business, product, design, engineering, and testing.
- **Confirmation:** acceptance criteria and examples proving the right need is met.

A good story is **an invitation to discuss outcomes**. The team can change the implementation if they discover a simpler, safer, or cheaper option, provided it satisfies agreed conditions.

### Sample Acceptance Criteria

For the free-course enrollment story:

~~~gherkin
Feature: Free course enrollment

  Scenario: Successful enrollment
    Given a learner is logged in
    And the free course is open for enrollment
    And the learner has no active enrollment for that course
    When the learner confirms enrollment
    Then the system records exactly one active enrollment
    And the learner can open authorized lesson content
    And the system displays confirmation of success

  Scenario: Learner submits repeated request
    Given the learner already has an active enrollment
    When the learner resubmits enrollment for the same course
    Then the system does not create a duplicate active enrollment
    And displays the appropriate status

  Scenario: Course is no longer open for enrollment
    Given the course enrollment is closed
    When the learner requests enrollment
    Then the system rejects creating a new enrollment
    And grants no additional learning access
~~~

These criteria reflect an **illustrative policy**. In a real project, the Product Owner or authorized domain owner must confirm definitions of "open," "active enrollment," and re-enrollment rules. Never infer business rules solely from table names or habits from other products.

### Reviewing Stories with INVEST

| Letter | Meaning | Check Question |
| --- | --- | --- |
| **I – Independent** | Few dependencies | Can it reach Done without waiting for the entire epic to finish? |
| **N – Negotiable** | Open to negotiation | Do we still have choices on implementation, scope, and detail handling? |
| **V – Valuable** | Valuable | Who receives a concrete benefit when the story is finished? |
| **E – Estimable** | Clear enough to estimate | Does the team understand the work and main risks? |
| **S – Small** | Small enough | Can it be finished end-to-end within an appropriate short cadence? |
| **T – Testable** | Testable | Can we observe both passing and failing behaviors? |

INVEST is a guiding tool, not a mandatory exam. Some technical dependencies are unavoidable; the aim is making them explicit and narrowing scope to deliver value early.

## 5. Task: Concrete Steps to Bring a Story to Done

A **Task** is work the team performs to build a story's outcome or satisfy a specific technical/operational goal. Tasks are typically phrased as actions: implement, configure, design, test, review, update docs.

For example, to finish the "Free course enrollment" story, the team might break out:

- Design success and error messages suited to learner actions.
- Implement the enrollment endpoint and server-side permission checks.
- Add data rules/constraints preventing duplicate active enrollments.
- Connect the enroll button to real system state.
- Write tests for successful enrollment, closed course, and repeated requests.
- Set up post-release enrollment error monitoring.

**Crucial point:** marking individual tasks "Done" does not mean the story is complete. Only when the user flow is integrated and passes acceptance criteria plus the appropriate Definition of Done does the team have an evaluable increment.

### Must Every Task Sit Under a User Story?

No. Maintenance, operations, tool upgrades, pipeline improvements, or environment prep may exist without tying directly to one user story. Teams should attach tasks to **a concrete purpose and completion condition**, such as "Add alerts when the payment event queue exceeds threshold so ops can respond promptly."

Whether to track it as a standalone task or elevate it to a PBI depends on impact, backlog management style, and team policy. **Never invent a fake user role** for purely technical work just to legitimize it as a user story.

### Distinguishing Task and Story with One Question

If only that item is finished, **what meaningful action can a user or beneficiary perform**? If the answer is "none yet; many other pieces still need building," it is likely an implementation task rather than an independently valuable story.

## 6. Bug: Discrepancy Between Actual Behavior and Agreed Expectations

A **Bug (defect)** is a flaw causing software to behave improperly relative to expected functionality or quality. Expectations may come from acceptance criteria, business rules, API contracts, security requirements, data invariants, or baseline system properties.

Example:

> A learner clicks "Enroll" twice due to a slow network. The system creates two active enrollment records even though policy permits at most one active enrollment per learner–course pair.

This is a bug because actual behavior **violates an agreed rule**, unlike a new feature request such as "Let learners enroll in multiple cohorts simultaneously."

### Separating Bugs from Requirement Changes

| Situation | Usually Classified As | Why |
| --- | --- | --- |
| System promised at most one enrollment yet creates two | **Bug** | Violates existing agreed expectation |
| Learners want a cancel-enrollment feature never supported before | **New user story** | New capability/business need requiring prioritization |
| User says "button color isn't pretty" with no clear spec | **Feedback or improvement proposal** | Insufficient grounds to call it a defect |
| Enrollment page leaks permissions; User A sees User B's data | **Critical security bug** | Access-control violation requiring remediation |
| Endpoint is unusually slow after traffic growth; cause unknown | **Bug/incident investigation, possibly timeboxed spike** | Sign of anomaly; find root cause before choosing fix |
| Need higher throughput for new business targets; system meets old targets | **Enhancement / technical work**, depending on SLA | Changed thresholds are not always bugs in current behavior |

Classification depends on **product agreements and context**, not merely how annoyed users are.

### Bugs Found Before a Story Is Done

Suppose developers and testers are working on "Free course enrollment," and testing reveals repeated requests create duplicate enrollments. Since this violates an acceptance criterion, the story **cannot be marked Done**. The team fixes the discrepancy within the story's scope; they may log a child bug ticket for tracking, yet must never mark the story complete and push remaining broken criteria to the future if it violates the Definition of Done.

### Bugs Found After Delivery

If a completed feature exhibits an error in production, record a bug with enough data to reproduce and assess impact. This bug can become a PBI prioritized by the Product Owner, or go through a dedicated incident process if urgent. There is no rule forcing every bug to wait for the next Sprint; security, data, or service-impacting incidents should be handled per risk level and agreed processes.

### Template for an Actionable Bug Report

~~~text
Title: Repeated Enroll click creates two active enrollments
Context: Free course open, learner logged in
Steps to reproduce:
  1. Open course details page for an unenrolled course
  2. Send two enrollment requests nearly simultaneously
Actual result: Two active enrollments exist for one learner–course pair
Expected result: At most one active enrollment per rule
Impact: Corrupt data; may affect reporting and learning access
Environment and version: <actual info>
Evidence: <redacted logs or requests without sensitive info>
Status / priority: <assessed by team after verification>
~~~

Never put passwords, tokens, student PII, or sensitive data into tickets as proof. Provide enough evidence to reproduce while respecting data-protection rules.

### Severity vs. Priority

- **Severity:** the defect's impact on functionality, data, safety, security, and number of affected users.
- **Priority:** how soon the defect needs fixing given current goals, risks, costs, and dependencies.

High-severity bugs usually receive high priority, yet the two are not identical. For example, a cosmetic flaw on the homepage right before a major campaign might be prioritized quickly despite zero data loss; conversely, a rare edge-case bug needs risk assessment before deciding its fix order. Incident priority can shift rapidly as new evidence emerges.

## 7. Spike: Learning Work to Reduce Uncertainty

A **Spike** is a research, experimentation, or proof-of-concept activity with **a clearly defined question and timebox**, aimed at helping the team make a development decision. Spikes usually arise when there is insufficient information to choose an approach, estimate, or assess risk.

For instance, before building paid courses, the team does not know how the current payment gateway handles duplicate or out-of-order callbacks. A sound spike might be:

> "Within at most two working days, test duplicate/out-of-order callback behavior of the payment gateway in sandbox; compare with docs and recommend an idempotency strategy along with remaining risks."

**A spike's output** is not necessarily a production feature. It might be test findings, constrained sample code, a design decision, a risk list, a revised estimate, or the conclusion "insufficient support; switch approaches."

### Good Spikes Have Structure

| Component | Example |
| --- | --- |
| **Question** | Which mechanism safely handles duplicate payment callbacks? |
| **Why it matters** | If wrong, learners could get double access or inconsistent payment states |
| **Scope** | Test sandbox webhooks with duplicate, missing, and delayed events |
| **Timebox** | Maximum two days; re-evaluate if unanswered |
| **Output** | Test evidence, recommended option, dependencies, remaining risks |
| **Post-spike decision** | Choose implementation approach, split user stories, or defer integration |

A spike can be a **technical spike** (mainly checking technical feasibility) or a **functional/knowledge spike** (clarifying business rules, data, or usability). What matters is the specific unknown and knowing when enough has been learned.

### Three Things a Spike Is Not

1. **Not an excuse for open-ended research.** Without a question and timebox, research drags on without yielding decisions.
2. **Not automatically a value-delivering user story.** It reduces risk, yet unverified prototype code not integrated per DoD must not be called a delivered increment.
3. **Not a substitute for building the story.** After choosing an approach, the team still needs real implementation, testing, and delivery work.

If prototype code from a spike proves useful, the team can reuse it **only after reviewing and bringing it up to required quality**. Never push experimental spike code straight to production just because the research answered the question.

## 8. Relationships Among Item Types in One Example

~~~mermaid
flowchart TD
    A["Epic: Learners self-manage enrollments"] --> B["Story 1: Enroll in free course"]
    A --> C["Story 2: View my courses"]
    A --> D["Candidate Story 3: Enroll in paid course"]
    B --> E["Task: API + permission checks"]
    B --> F["Task: UI + status handling"]
    B --> G["Task: Integration tests"]
    E -. "Testing finds defect" .-> H["Bug: Duplicate clicks create two records"]
    D -. "Payment contract unclear" .-> I["Spike: Test duplicate callbacks"]
    I -. "Findings and risks" .-> D
~~~

The diagram shows **illustrative relationships**, not a mandate that bugs sit under tasks or spikes always sit under stories. A bug affecting multiple stories can be tracked independently; an exploratory spike can happen before the team even decides whether to create a story.

### How One Backlog Might Capture All Five Types

| Sample ID | Type | Summary | Appropriate Completion Criteria |
| --- | --- | --- | --- |
| EP-01 | Epic | Learners self-enroll and manage courses | Target outcomes evaluated; needed slices delivered or decision made to stop |
| US-01 | User story | Learner enrolls in a free course | Real flow works, meets acceptance criteria and DoD |
| TASK-01 | Task | Add permission check and data constraint | Change integrated and verified within work scope |
| BUG-01 | Bug | Duplicate enrollment creates twin records | Bug reproduced, fixed, regression-tested, and verified |
| SPIKE-01 | Spike | Check duplicate payment webhook callbacks | Evidence, recommendation, and next decision delivered within timebox |

Do not compare "five items Done" in this table as five equal units of value. Each type has a distinct nature and output.

## 9. How to Decide Item Type When Receiving a Request

When a request arrives, try asking in order:

1. **Is agreed behavior broken in the system?** If yes, log and verify a **bug**; determine impact and urgency.
2. **Is the main obstacle a critical unknown blocking a choice?** If yes, create a **timeboxed spike** or matching discovery activity.
3. **Is the goal too broad, spanning multiple independently deliverable behaviors?** If yes, use an **epic** to frame scope and split stories.
4. **Is there a valuable, small, verifiable behavior from a beneficiary's perspective?** If yes, describe a **user story** with acceptance criteria.
5. **Is this a concrete implementation step toward an already clear outcome?** If yes, create a fitting **task**.

These questions are **analytical prompts**, not a rigid algorithm. An incident may simultaneously need a bug to track the flaw and a spike to diagnose a tricky root cause; spike results can lead to new tasks and tests.

### Classifying Common Requests

| Request Received | Usually Fits | Reason |
| --- | --- | --- |
| "Build full learner self-management for courses." | Epic | Large scope, multiple user behaviors |
| "As a learner, I want to see enrolled courses to resume studying." | User story | Has actor, benefit, and verifiable behavior |
| "Write integration tests for the enrollment flow." | Task | A step toward finishing/assuring quality |
| "Lesson progress disappears on every page reload." | Bug if saving progress was promised | Violates expected behavior; verify first |
| "Test three caching options to see if they meet expected load." | Spike | Resolves technical uncertainty |
| "Improve system reliability and performance." | Epic/initiative or technical goal needing breakdown | Too broad; needs concrete criteria and slices |
| "Create a new table to support enrollment." | Task | Implementation detail, not a user benefit by itself |
| "Add study scheduling by time zone." | User story or epic depending on scope | New need; split by outcomes and variants |
| "Unclear whether reminder service has rate limits." | Spike | Needs measurement/lookup before designing |
| "Page-load errors after yesterday's release." | Bug/incident needing triage | System currently misbehaving; gauge urgency |
| "Check whether learners prefer reward points or study reminders." | Discovery activity / focused spike | Validating demand; not yet grounds to commit a feature |

**Counterexample:** "Spike to build the complete payment module in three months" is not a good spike because it states no learning question and spans nearly an entire project. "API story" can make sense when the primary product users are partner developers integrating the API, yet it still needs clear behavior and value for them; an endpoint name alone is insufficient.

## 10. Prioritizing and Estimating: Do Not Mix Units

The Product Owner or product lead must weigh **value, risk, urgency, dependencies, and effort** when prioritizing. You cannot deduce from item type names that "bugs always precede stories" or "epics outrank spikes." For example:

- A bug leaking personal data may require immediate incident response.
- A short spike that prevents committing to an expensive wrong architecture can be highly valuable early on.
- A story with clear usage value may outrank an ambitious epic lacking evidence.
- Internal doc cleanup can be folded into finishing a story or scheduled as improvement work based on impact.

### Estimate According to Purpose

**Epics** typically use rough relative sizing to gauge scope and investment decisions; do not pretend to have exact estimates when underlying stories remain unexplored. **User stories** can use relative estimation or forecasting via team throughput/cycle time. **Tasks** can be broken out for coordination and risk spotting; they do not necessarily need separate story points. **Bugs** require impact and complexity evaluation once enough data exists. **Spikes** should have a timebox and learning output before using findings for detailed planning.

If a team uses story points, do not treat "1 bug point = 1 story point" as a unit of value; story points are **not fixed hour equivalents** and are unfit for ranking individual productivity across a team.

### Measuring Workflow Properly

Kanban makes work status visible and limits Work in Progress (WIP). Metrics like **throughput**, **cycle time**, **work item age**, and **WIP** help locate bottlenecks, yet remember that item types vary in size and output.

For instance, a team might finish 12 technical tasks in a week while zero stories reach DoD; "12 items Done" proves no new user value was delivered. Conversely, finishing a spike that rules out a risky approach delivers strong decision value even without releasing a feature.

When comparing trends, differentiate work types, define start/end boundaries consistently, and inspect quality and outcomes alongside flow. Metrics exist to improve the work system, not to serve as developer leaderboards.

## 11. Using These Types in Scrum, Kanban, and XP

### Scrum: Product Backlog Items Do Not Depend on One Fixed Label System

The Product Backlog is an ordered list of what is needed to improve the product, managed and ordered by the Product Owner. Scrum does not require tracking tools to use the exact five types Epic/Story/Task/Bug/Spike. What matters is that items are transparent enough to be selected and worked toward the Product Goal.

- **Product Backlog refinement:** clarify, split, and estimate items as needed; tackle unknowns, verify value and risk.
- **Sprint Planning:** the Scrum Team agrees on a Sprint Goal and picks work based on priority and capacity; this can include stories, bugs, or technical work needed for the goal.
- **Sprint Backlog:** Developers can decompose selected items into tasks and adapt their plan during the Sprint.
- **Definition of Done:** a PBI contributing to an increment is only complete when the increment meets the required quality bar. Story acceptance criteria supplement, never replace, DoD.
- **Sprint Review:** inspect the increment, gather stakeholder feedback, and adapt the Product Backlog rather than counting tickets.

A bug discovered inside a story before DoD must be addressed to finish the story. For urgent new incidents mid-Sprint, the team discusses impact on the Sprint Goal and adapts pragmatically rather than claiming "Scrum forbids fixing bugs in a Sprint."

### Kanban: Make Work Types, Flow Policies, and Priority Explicit

A Kanban board can distinguish stories, bugs, spikes, or other service classes using clear labels and policies. For example, a team can define an **expedite** policy for critical incidents, limit WIP for research, and enforce review policies before a story counts as finished.

There is no need to create five separate boards if doing so destroys visibility of the overall flow. What matters is watching **blocked items, work item age, and delivery capability**, then refining policies based on evidence.

### XP: Keep Early Detection and Fixing Cheap

Practices such as automated testing, continuous integration, refactoring, pair programming where helpful, and simple design help ensure:

- Stories finish with testable behavior.
- Bugs are caught early and covered by regression tests to curb recurrence.
- Spike findings turn into reliable design/implementation when selected.
- The team can keep splitting and adapting to feedback without accumulating excessive technical risk.

**No framework or tool guarantees classification quality.** Quality comes from the team understanding each item's purpose, completion criteria, and link to product outcomes.

## 12. Common Classification Mistakes

| Anti-Pattern | Problem | Adjustment |
| --- | --- | --- |
| Calling every ticket a user story | Confuses user needs with implementation or discovery | Label by purpose; keep story outcomes clear |
| Treating an epic as just a long story | No way to slice and prioritize delivery | Split by verifiable user behavior |
| Writing "As a developer, I want to create a table" when nobody directly benefits from the table | Fake technical story with vague value | Track as a task inside a fitting story or justified technical item |
| Closing a story with failing acceptance criteria | Increment is incomplete; defects get pushed down the road | Keep story not Done and fix mandatory issues |
| Calling every change request a bug | Bug backlog bloats and obscures real defects | Check agreed behavior; prioritize new needs as changes |
| Bugs lacking repro steps and impact | Wastes time guessing; hard to prioritize | Record context, actual vs. expected, and safe evidence |
| Spikes with no question or timebox | Research drags on without yielding decisions | Specify uncertainty, output, and time limit |
| Pushing spike prototype code straight to production | Skips quality, operability, and security | Turn into proper delivery work meeting DoD |
| Splitting tasks by layer and calling each an "increment" | No complete user behavior for early learning | Deliver vertical slices across layers |
| Measuring performance by total tickets Done | Incentivizes artificial splitting and avoiding hard work | Combine outcomes, quality, and contextual flow metrics |

## 13. Practice Exercise: Classifying and Structuring a Backlog

**Scenario:** An online learning platform wants to support paid learners. Currently only free courses exist. Engineering does not yet know whether the new payment gateway handles duplicate callbacks. Meanwhile, the current version occasionally creates duplicate enrollments for free courses.

Classify each item below and explain why:

1. "Allow learners to buy courses, track payment status, and process refunds per policy."
2. "As a learner, I want to know my payment is confirmed before accessing a paid course."
3. "Implement payment webhook endpoint with signature verification."
4. "Free-course enrollment creates two active records on concurrent requests."
5. "Within at most one day, test how the payment provider handles duplicate/delayed callbacks and document idempotency recommendations."
6. "Add transaction history viewing for learners in a future release."

**Suggested Answers:**

| Item | Suggested Type | Explanation |
| --- | --- | --- |
| 1 | **Epic** | Covers multiple behaviors and business rules; hard to finish in one small slice |
| 2 | **User story** | Has beneficiary, outcome, and testability; needs clarification of transaction states |
| 3 | **Task** | Technical work supporting a selected story/increment |
| 4 | **Bug** | Deviates from rule preventing duplicate active enrollments |
| 5 | **Spike** | Aims to reduce uncertainty; timeboxed with evidence/recommendation output |
| 6 | **Candidate user story** | Can create usable value, yet needs role, benefit, and acceptance criteria before prioritizing |

After classifying, continue practicing:

- Write **three acceptance criteria** for item 2, covering confirmed, pending, and declined transactions.
- Split item 1 into **two or three vertical slices** that can be delivered and verified independently.
- Prioritize between item 4 and item 5 based on **current defect impact**, data risk, and when the integration decision is needed; explain why you cannot order items by ticket type alone.
- Define completion criteria for item 5: **what evidence suffices to choose a design**, and what must still be built and tested separately afterward?

### Example Split for the Payments Epic

**Slice A – Check order status:** learners with an existing order can see meaningful status; the system enforces permissions and never shows "paid" without valid confirmation.

**Slice B – Pay with one method:** learners initiate a transaction, real state is recorded, course access is granted only after valid confirmation; retries and duplicate callbacks are handled safely.

**Slice C – History and exception handling:** learners look up past transactions; support staff have authorized tools to inspect edge cases needing intervention.

These are **candidate slices** only; do not pretend Slice A enables buying courses before a working payment method exists. Release order depends on existing systems, finance policies, reconciliation workflows, and user-testing feasibility. Every selected slice must uphold fitting quality and integrity standards.

## 14. Checklist Before Creating or Changing a Ticket Type

- [ ] Does the item represent a **large goal**, **valuable behavior**, **implementation step**, **defect**, or **learning question**?
- [ ] If an **epic**, are target outcomes and verifiable slices described?
- [ ] If a **user story**, are beneficiary, value, and acceptance examples stated?
- [ ] If a **task**, is it clear which outcome it serves and what completion looks like?
- [ ] If a **bug**, are context, actual vs. expected behavior, impact, and safe evidence included?
- [ ] If a bug appears before a story is Done, are story quality standards preserved?
- [ ] If a **spike**, are the specific question, timebox, output, and decision to inform clearly stated?
- [ ] Are items **prioritized by value and risk** rather than solely by type label?
- [ ] Does the team distinguish when it has a **truly complete increment** versus **newly learned knowledge**?
- [ ] Are flow data and product feedback used to **improve the backlog and ways of working**?

**Key takeaway:** Epics show **big goals and broad scope**; user stories describe **deliverable value**; tasks organize **execution steps**; bugs address **broken behavior**; spikes reduce **unknowns**. Distinguishing these five types helps teams coordinate better, yet the real goal remains building quality software, getting early feedback, and adapting continuously to real needs.

# Working Software over Comprehensive Documentation

## 1. What Does the Second Agile Value Say?

One of the four values of the **Agile Manifesto** is:

> **Working software over comprehensive documentation**.

This is a **priority when forced to choose**, not a call to abandon documentation. The Agile Manifesto affirms that the items on the right still have value, while placing greater value on the items on the left. Therefore, development teams should use software that actually runs, meets needs, and has been verified as the primary evidence of progress, while creating and maintaining **documentation that is just enough, timely, and reliable**.

This value is especially important in adaptive software development: needs change, feedback arrives unevenly, and solutions are learned gradually through product deliveries. A lengthy document can capture many assumptions, but **only when the product works can users and the team test most assumptions about real-world behavior**.

Imagine two teams building an appointment booking system:

- **Team A** completes a highly detailed specification, diagrams for every screen, and a polished schedule chart, yet cannot successfully book a single appointment.
- **Team B** agrees on a small scope, documents the critical rules, and builds and tests the flow: view available slots → select a time → confirm. Team B lets users try the feature and discovers they need time zones displayed more clearly.

Team B has stronger evidence that the solution is moving closer to the goal, even though its documentation may be shorter. However, if Team B fails to document rules for preventing double-booking, data recovery procedures, or required integration contracts, the product may become hard to operate and scale. **Agile does not trade maintainability, safety, or compliance for a working demo.**

In the **AGILE_DEVELOPMENT** module, this value connects directly to delivering small increments, gathering early feedback, managing the backlog, and continuous improvement. Scrum, Kanban, or XP engineering practices can support it in different ways, yet no method turns page count into the primary measure of product value.

## 2. Why Is "Working Software" Strong Evidence?

### 2.1. Documentation Describes Intent; Software Shows Behavior

A specification may state that "users book appointments easily," yet that sentence does not answer:

- When two people select the same available slot simultaneously, how does the system handle it?
- Do users understand the error messages?
- Is data saved accurately and recoverable safely if an incident occurs?
- Is the interface usable on target devices and browsers?
- Does real feedback confirm that this is the feature they actually need?

Running software can be tested to answer those questions. **Running and verifying** helps the team uncover gaps between what was written and what actually happens.

Agile principles also emphasize that **working software is the primary measure of progress**. "Primary" does not mean "only": the team still needs to track usability value, reliability, risk, satisfaction, and product maintainability. For instance, working software that fails to solve the customer's problem has still not achieved the desired business outcome.

### 2.2. "Working" Must Be Concretely Defined

A feature should not be called complete simply because the UI looks good or code runs on a local machine. Product behavior must be evaluated within the **agreed scope** and at a quality level suited to the risk:

| Criterion | Verification Question | Example for Appointment Booking |
| --- | --- | --- |
| **Correct behavior** | Does the feature meet agreed acceptance criteria? | Users can only confirm an available time slot. |
| **Integration** | Do the UI, API, business logic, and data layer work together? | An appointment created from the UI appears accurately in storage. |
| **Testing** | Have happy paths, common errors, and critical edge cases been verified? | Two concurrent requests do not create duplicate bookings exceeding capacity. |
| **Required quality** | Are security, performance, accessibility, and reliability appropriate for the usage scope? | Unauthorized users cannot view another person's private schedule. |
| **Usability or releasability** | Is the software complete enough to be tested by appropriate users or deployed per team workflow? | Test users complete an appointment end to end. |
| **Feedback evidence** | What information did the team gather to decide the next step? | Test users report frequently misunderstanding time zones. |

The level of verification must be **commensurate with risk and stage**. A UI prototype can be useful for exploring needs, but it must be called a **prototype** and not equated with a finished, operable increment. For healthcare, payment, or device-control software, the conditions for being considered safe enough and releasable are much stricter.

### 2.3. Distinguishing Demo, Increment, Deployment, and Value

Four concepts are commonly confused:

| Concept | Meaning | What Is Not Yet Guaranteed |
| --- | --- | --- |
| **Demo** | Demonstrates an observable behavior or progress. | May not have passed all tests or met completion standards. |
| **Increment** | An additive piece of product, integrated with prior work and meeting the Definition of Done. | Not necessarily released to all users yet. |
| **Deployment/Release** | Delivers a version to a planned environment or user group. | Not guaranteed that the product produces the outcome users expect. |
| **Value/Outcome** | Real benefit or change resulting from using the product. | Requires usage evidence or measurement to confirm. |

In **Scrum**, an Increment must be usable and meet the **Definition of Done (DoD)**; a Sprint can produce multiple Increments, and releases can happen before the Sprint ends. Saying "coding is done so it's Done" easily distorts progress if the item is still waiting for testing, integration, or critical bug fixes.

## 3. Where Does "Comprehensive Documentation" Cause Problems?

The problem lies in trying to create **exhaustive upfront documentation for unverified assumptions**, or using document volume as proof in place of completed software.

### 3.1. Documentation Can Create a False Sense of Certainty

A highly detailed requirement can still rest on wrong assumptions about user needs. When something new is learned, the team must update both the solution and the corresponding specification pages. The larger and more duplicated the documentation, the higher the update cost and risk of contradictions.

For example, a team specifies 25 booking states and 40 screens before checking whether users want self-service booking at all. A week of testing might reveal that the biggest pain point is **not knowing available hours**, rendering many specified flows low priority.

### 3.2. Documentation Does Not Replace Verification

Statements such as "the system handles concurrent requests well" or "the payment flow is secure" require appropriate evidence: automated tests, load tests, security reviews, recovery drills, operational telemetry, or authoritative assessments suited to the context. Describing a property does not prove that property exists.

### 3.3. Unmaintained Documentation Easily Becomes a Risk

An API guide listing outdated parameters can cause integrating teams to implement things wrong. A runbook missing new error-handling steps can prolong incidents. Therefore, **less documentation that is accurate, discoverable, and actively maintained** is usually more useful than many pages that no longer match the product.

That does not mean writing only a few sentences in chat. For architectural decisions, legal constraints, or operational procedures requiring traceability, structured, approved, and properly stored documentation is an essential part of the product and workflow.

## 4. What Documentation Is Still Necessary in Agile?

A document should answer at least one practical question: **who needs it, to decide or do what, how long must it stay accurate, and what happens if it is missing or wrong?**

| Document Type | Purpose | How to Keep It Lean and Useful |
| --- | --- | --- |
| **Product goal and backlog** | Align on the problem, priority order, and expected outcomes. | Briefly describe beneficiaries, value, and evidence; update with feedback. |
| **User stories and acceptance criteria** | Confirm behavior to build and valid/invalid scenarios. | Use concrete examples and testable conditions instead of long, vague prose. |
| **API contracts and data models** | Help components and teams integrate reliably. | Version-control them, automate checks where possible, and update alongside API changes. |
| **Architecture Decision Records (ADRs)** | Capture context, options, rationale, and trade-offs for hard-to-reverse decisions. | One decision per short record; link documents rather than duplicating them. |
| **README and developer guides** | Help new members install, run, and test the system. | List real commands, environment requirements, and common errors; re-verify periodically. |
| **Runbooks, monitoring, and recovery** | Enable operations, incident handling, and service restoration. | Include verification procedures and owners; run drills when risk is high. |
| **Security, legal, and audit records** | Demonstrate controls, approvals, traceability, and compliance obligations. | Meet mandatory industry/organizational requirements; retain auditable evidence. |
| **User and support guides** | Help users use features correctly and self-resolve issues. | Focus on practical steps, necessary visuals, and version info. |
| **Automated tests and executable examples** | Verify behavior, catch regressions, and clarify expectations. | Keep them readable, reliable, and executed in continuous integration. |

**Tests do not replace all documentation.** Tests show what behavior is expected and verified; they typically do not fully explain **why** the team chose an architecture, **how** to recover after an incident, or **who** has authority to approve changes.

Similarly, documentation does not always have to be a long Word file. It can be a maintained architecture diagram, a wiki guide, an OpenAPI contract, behavioral examples, a decision record, or a version-controlled checklist. **The format should follow the reader and purpose.**

### 4.1. Minimum Useful Documentation Is Not Fixed

For a low-risk UI experiment, a team may only need the goal, hypothesis, measurement method, and notes on mock data. For a money-transfer mechanism, the team needs much more: business rules, access control models, security requirements, approval trails, reversal procedures, tests, and incident response playbooks.

The difference comes from **the consequence of being wrong**, not a preference for writing little or much. "Just enough" must be defined by the audience, legal requirements, handoff cost, and risk level—not a default page count for every project.

### 4.2. Living Documentation vs. Point-in-Time Decision Records

There are two distinct needs:

- **Living documentation:** must reflect the current system—for example, how to call an API, run tests, or deploy. When behavior changes, the related documentation must change with it.
- **Decision records or historical evidence:** must preserve the context at the time a decision was made—for example, why an option was chosen, compliance approvals, or periodic audit results. History must not be arbitrarily rewritten to match a newer version.

Distinguishing these two types helps the team both avoid stale docs and maintain traceability.

## 5. End-to-End Example: Developing a Course Enrollment Feature

Suppose a team is building an online learning platform. Learners want to **enroll in a course with open seats** and see the result immediately. The team is weighing two approaches:

**Documentation-first approach:** write full specifications for enrollment, cancellation, refunds, promotions, waitlists, multi-channel notifications, and numerous detailed diagrams before running any flow.

**Agile-value approach:** agree on the critical rules, pick the first valuable slice, and quickly build runnable behavior to verify.

### 5.1. Start with Goal, Assumptions, and User Story

**Goal:** eligible learners can enroll in an open course and receive reliable confirmation.

**Assumptions to verify:** a short enrollment flow helps learners complete faster; users understand "Seats Available," "Full," and "Enrolled" statuses.

**User story:**

> As a logged-in learner, I want to enroll in a course with available seats so that I can start learning without contacting support staff.

A user story is an invitation to a conversation, not a complete specification. The team needs to clarify key examples with the product owner and stakeholders.

**Testable acceptance criteria:**

1. If a learner is eligible and the course has open seats, enrollment succeeds and confirmation is shown.
2. If the learner is already enrolled, repeating the action does not create a duplicate record.
3. If the course is full, the system explains clearly and does not confirm enrollment.
4. Two nearly simultaneous requests do not push enrollments past the defined capacity.
5. Only authorized learners can view their own enrollment details.

At this stage, the team needs to **clarify behavior**, without trying to predict every future feature.

### 5.2. Use Concrete Examples as Shared Documentation and Test Anchors

Stakeholders can align on criteria using examples in a Gherkin-like syntax:

~~~gherkin
Feature: Course enrollment

  Scenario: Successful enrollment when seats are available
    Given learner A is logged in and not yet enrolled in course X
    And course X has at least one available seat
    When learner A enrolls in course X
    Then the system creates exactly one enrollment for A
    And the system displays a success confirmation

  Scenario: Repeated enrollment does not create duplicate records
    Given learner A is already enrolled in course X
    When learner A submits an enrollment request for course X again
    Then the system does not create a second enrollment
    And the system displays the current enrollment status

  Scenario: Do not confirm beyond capacity
    Given course X has only one seat remaining
    When two eligible learners request enrollment simultaneously
    Then at most one additional request is confirmed
    And the remaining request receives an appropriate result
~~~

This is an **example specification**; it only becomes an automated test when bound to test code and executed in a real test suite. Even when automated, the team still needs to review edge cases, implementation quality, and appropriate coverage.

### 5.3. Build a Vertical Slice Instead of Completing Separate Layers

The development team selects the initial scope:

- UI for learners to view status and submit an enrollment request.
- API to validate the request, check seat availability, and prevent duplicate enrollment.
- Storage and consistent concurrency control.
- Tests for critical behavior, status notifications, and integration checks.
- A brief guide to run the app and tests, along with an API contract description for related components.

~~~mermaid
flowchart LR
    A["User story and behavioral examples"] --> B["UI + API + data"]
    B --> C["Integration and testing"]
    C --> D["Increment meeting DoD"]
    D --> E["Trial use / measure feedback"]
    E --> F["Adjust backlog and documentation"]
    F --> A
~~~

This is a **vertical slice** because it delivers a behavior cutting across all necessary layers. Splitting into "database done," "API done," and "UI done" can be useful for technical coordination, yet each isolated piece does not guarantee a learner can enroll.

### 5.4. Keep a Small, Purposeful Documentation Set

Items the team should keep alongside the software:

| Content | Why Keep It? | Brief Example |
| --- | --- | --- |
| Business rules | So parties agree on how the system behaves. | "Each learner has at most one active enrollment per course." |
| Integration contract | So client and server understand payloads, error codes, and auth requirements. | Method, endpoint path, response structure, "course full" error. |
| Key technical decisions | To explain choices affecting consistency. | Why seat capacity is checked inside a transaction rather than only in the UI. |
| Run/test instructions | So others can verify and continue the work. | How to seed test data and run concurrent enrollment tests. |
| Essential operational info | To detect and handle issues upon release. | Enrollment error signals, spike alerts, investigation steps. |

The team does not need a 100-page document to prove those three scenarios. Yet if they omit concurrency rules or incident handling, they may build a feature that looks like it works but lacks reliability.

### 5.5. Gather Feedback, Then Decide the Next Increment

After letting a representative group of learners try it, data shows many **do not understand whether "Enrolled" already grants classroom access**. The team updates the confirmation copy and may add clearer status labels before building waitlists or advanced notifications.

Working software exposed this need. Short, up-to-date documentation keeps every member aligned on the new behavior. **Agile value emerges from how the two reinforce each other to learn fast and deliver a reliable product.**

## 6. Balancing Software and Documentation in Daily Workflow

### 6.1. Before Building: Write Enough to Reduce Misunderstanding

Before starting an item, the team discusses:

1. What problem is the user or stakeholder facing?
2. What is the desired outcome and what are the signs of success?
3. What is the smallest verifiable behavior?
4. Which rules, dependencies, and risks **must be clarified before coding**?
5. What needs to be recorded so others can verify, integrate, or operate it?

The output typically includes a user story, a few acceptance criteria, open questions, and required technical contracts. If security issues or legal obligations cannot yet be answered, the team must resolve them before putting the feature into corresponding use.

### 6.2. While Building: Combine Verification and Documentation Updates

Useful practices from Agile development and XP include:

- **Continuous Integration (CI):** integrate code frequently and run appropriate test suites to catch issues early.
- **Automated testing:** capture executable expectations; combine unit, integration, and end-to-end tests based on risk.
- **Code review and pairing when appropriate:** uncover requirement misunderstandings, design choices, and maintainability issues.
- **Test-protected refactoring:** improve internal structure without intentionally altering committed behavior.
- **Documentation as code:** keep technical docs close to code, review and version them alongside changes when appropriate; automatically check links, examples, or contracts if possible.

These practices increase the likelihood of having **repeatable, stable working software**, rather than software that only runs during a single demo.

### 6.3. Before Calling Something Done: Check Both Software and Required Docs

Example items in a **Definition of Done** that a team can tailor to its product:

- The feature satisfies agreed acceptance criteria.
- Code is integrated; required tests pass and critical bugs are handled per policy.
- Relevant non-functional requirements such as access control, security, performance, or accessibility are verified to an appropriate standard.
- API contracts, operational guides, and docs affected by the change are updated.
- Verification evidence, approval trails, or mandatory compliance records are stored in the proper location.
- The Increment is usable/testable within its intended scope and does not break previously completed behavior.

The Definition of Done is a **shared quality commitment**, distinct from **acceptance criteria** which are conditions specific to one item. Depending on context, "Done" can differ from "released": a completed Increment may be held before release due to rollout strategy or operational requirements.

### 6.4. At Reviews: Demonstrate Behavior, Not Just Read Reports

Instead of reporting "80% of docs written," "12 tasks completed," or "code pushed to branch," the team should:

1. Demonstrate user behavior end to end on an appropriately integrated build.
2. State clearly the working scope, limitations, and remaining risks.
3. Walk through critical scenarios together with stakeholders.
4. Capture feedback, decide backlog adjustments, and identify documentation to update.

If only a simulation or mockup exists, the team must state clearly that it is a prototype for learning. Transparency about completion status helps stakeholders make accurate decisions.

## 7. When Must Documentation Be Written First or in Parallel?

Agile values do not dictate "always code first in every situation." The sensible approach depends on **the cost of misunderstanding, level of uncertainty, number of dependents, and reversibility of the decision**.

| Context | Documentation or Evidence to Prioritize | Accompanying Software and Verification |
| --- | --- | --- |
| Low-risk user behavior experiment | Concise hypothesis, test script, and measurement plan. | Prototype or small increment for early feedback. |
| Public API for multiple partners | API contract, versioning, compatibility rules, error codes, security. | Contract tests, integration tests, runnable examples. |
| Hard-to-reverse data migration | Migration plan, backups, integrity checks, recovery plan. | Migration tests and appropriate rollback or recovery drills. |
| System with legal/audit requirements | Policies, access control, traceability, approvals, and required records. | Control verification, test evidence, and corresponding audits. |
| 24/7 operational service | Runbooks, monitoring, incident response procedures, owners. | Behavioral observability, alerts, and risk-appropriate incident drills. |
| Hard-to-reverse architecture decision | Brief ADR capturing context, options, trade-offs, and impact. | Technical spike/prototype or experiment to reduce uncertainty. |
| Onboarding and team handoff | README, needed-level architecture, run/test steps, core domain guide. | New members actually follow it and verify docs remain accurate. |

In the cases above, documentation is a **risk-reduction tool**. It may need to be completed and approved before executing a hazardous step. Prioritizing working software does not mean bypassing mandatory approval processes.

A pragmatic question is: **If the author of the documentation left today, who needs what information to continue or operate safely?** If there is no clear answer, the team is likely missing critical documentation.

## 8. Signs of Sub-Optimization and How to Adjust

| Sign | Why Is It a Problem? | Suggested Action |
| --- | --- | --- |
| Many specs and slides, yet no runnable user flow | Progress is evidenced by intent; core assumptions remain untested. | Pick a small vertical slice, integrate it, and test with users early. |
| Demo runs once on a laptop but cannot be reproduced | No evidence of integration, testing, or reliability. | Define a clear DoD, stabilize environments, and automate appropriate checks. |
| "We're Agile so we don't write docs" | Handoff, operational, security, and compliance risks rise. | Identify readers/purpose, write minimum needed docs, and assign update ownership. |
| Every change requires updating multiple duplicate descriptions | High cost, breeds contradictions, and slows feedback. | Pick a single source of truth, link docs, and auto-generate what can be generated. |
| Tests pass but users fail to complete tasks | Technical tests do not cover real usability needs. | Add user testing and outcome metrics. |
| Many tickets closed, yet late-cycle integration uncovers bugs | Individual outputs do not form a finished product increment. | Shrink item size, integrate frequently, and limit WIP. |
| API docs do not match the running version | Consumers may integrate wrongly even when current software works. | Version docs alongside API changes; add contract tests or example checks. |
| Sprint Review only shows progress charts | Stakeholders struggle to validate behavior and evolving needs. | Center the review on the Increment, stating evidence and open issues clearly. |

## 9. How to Measure Progress and Product Health Properly

Because Agile prioritizes working software, teams should look at **the ability to complete useful behavior** alongside quality and outcomes, rather than merely counting doc pages, lines of code, commits, or story points.

| Signal Group | Measurement Examples | Careful Interpretation |
| --- | --- | --- |
| **Working product** | Items meeting DoD, end-to-end behavior passing tests. | "Done" must follow the same quality standard; do not just count closed tasks. |
| **Real value** | Learner enrollment completion rate, user error rate, support tickets. | Measure goal-related outcomes; distinguish correlation from causation. |
| **Feedback speed** | Time from idea to testable validation with users. | Shorter is useful when quality and test audience remain appropriate. |
| **Workflow** | Lead time, cycle time, throughput, WIP, age of active items. | Use to improve the work system, not to rank individuals. |
| **Quality** | Regression bugs, post-release incidents, recovery time, deployment failures. | Higher speed with declining stability may be unsustainable progress. |
| **Doc maintainability** | Share of key guides that still run accurately, doc update lag after changes. | Fewer pages is not automatically better; prioritize docs that help get work right. |

**Example:** a team closes 15 tasks in a week without a single enrollment flow reaching DoD. The next week the team closes only 5 tasks, yet delivers an enrollment slice that is usable, integrated, and tested by learners. Judging by task count alone, the first week looks more productive; judging by verifiable value, the second week provides much clearer evidence of progress.

Avoid turning Increment counts or story points into quotas that force artificial task splitting. Measurement should inform decisions such as "which bottleneck keeps learners waiting?" or "where must reliability improve?"

## 10. Quick Team Practice

### Exercise 1: Choosing Evidence of Progress

You receive two reports on the enrollment feature:

- **Report A:** "Completed a 65-page business specification, architecture diagrams, and a 12-week plan."
- **Report B:** "Successfully enrolled from UI to database in the staging environment, verified full-course and duplicate-enrollment cases; incident recovery record is not yet complete."

**Questions:** Which team has stronger evidence of product behavior? What must that team do next to be ready for release?

**Hint:** Report B demonstrates far more behavior, yet is not enough to claim release readiness in every context. Check DoD, open risks, recovery capability, and operational/legal requirements. Report A may still hold necessary information; however, documentation does not prove the solution works.

### Exercise 2: Deciding Which Documents Must Exist

A team integrates automated payments with a third-party provider. Choose **three indispensable documents or pieces of evidence** in this scenario, explaining who uses them and the consequences if missing. Then propose an executable test or demonstration proving the system satisfies one critical rule.

**Reference hint:** API and authentication contracts, duplicate-transaction/idempotency rules, reconciliation and error-handling guides; combined with integration tests for duplicate webhooks and network interruptions. The final choice must rest on actual system risks and requirements.

### Exercise 3: Reviewing a User Story Before Calling It Done

For the user story "learner enrolls in a course with open seats," fill in the table:

| Question | What the Team Needs to Answer |
| --- | --- |
| What is the verifiable behavior? | Successful enrollment, full course, repeated enrollment, and concurrency cases. |
| Which components must integrate? | UI, API, business logic, storage, and authentication. |
| What quality checks are needed? | Core behavioral tests, access control, error handling, and relevant risks. |
| What documentation must be kept? | Business rules, API contracts, run/test guides, and essential operational info. |
| Who confirms the value? | Product Owner and appropriate learner/user representatives. |
| What information could change the backlog? | Confusing messages, low completion rates, actual enrollment behavior. |

After answering, pick **one small change** that shortens the time from understanding the requirement to receiving feedback while preserving quality.

## 11. Takeaways and Self-Check Questions

**"Working software over comprehensive documentation"** means prioritizing **evidence from verified software behavior** when assessing progress and learning, while writing documentation **at the right level for collaboration, integration, maintenance, operations, and mandatory obligations**. Good documentation helps build good software; working software tests what documentation describes.

Before finishing an item, ask yourself:

1. Which behavior runs end to end and who verified it?
2. Have the acceptance criteria and Definition of Done been met?
3. What did we learn from the real build or trial?
4. Which rules, decisions, contracts, and guides need to be recorded or updated?
5. If someone else took over tomorrow, could they understand, run, test, and operate this part safely?

If all five questions have clear answers and appropriate evidence, the team has moved closer to the Agile goal: **delivering useful software incrementally, gathering early feedback, and improving continuously**, rather than accumulating documents or unfinished work.

### Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Working software** | Software with usable behavior verified within agreed scope and quality. |
| **Comprehensive documentation** | Exhaustive descriptive documentation; can be costly and quickly outdated if created too early or unmaintained. |
| **Increment** | An additive product piece that is integrated and meets the Definition of Done. |
| **Acceptance criteria** | Specific conditions used to confirm an item satisfies requirements. |
| **Definition of Done (DoD)** | Shared quality standard for concluding an Increment is complete. |
| **Vertical slice** | A functional slice cutting through required layers to produce verifiable behavior. |
| **Living documentation** | Documentation updated alongside the product so it always reflects the current state. |
| **ADR** | Architecture Decision Record, capturing context, options, rationale, and consequences. |
| **Documentation as code** | Managing documentation like source code: version control, review, and automated checks where appropriate. |

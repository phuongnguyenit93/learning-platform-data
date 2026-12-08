# Developers and Accountability for Building a Usable Increment

## 1. The Developers' destination is not "finished writing code"

In Scrum, completing a function, screen, API, or test script is a necessary step, yet **does not automatically mean the product has a usable Increment**. If parts remain unintegrated, critical bugs are unresolved, or quality falls short of standards, users still do not receive a reliable result.

The Scrum Guide 2020 uses the term **Developers** for the people in the Scrum Team **committed to creating any aspect of a usable Increment each Sprint**. This accountability is not limited to programmers. Depending on the product context, Developers may contribute skills in testing, design, architecture, data, operations, security, user experience, and software engineering.

For example, on an online learning platform, the Sprint Goal is enabling learners to enroll in free courses with open seats. One person completes the registration form, another completes the API, and someone else writes tests, yet the live flow still creates two enrollments if a user clicks twice. **The goal of building a reliable Increment has not been met**, even though individuals finished their assigned pieces.

This lesson belongs to **AGILE_DEVELOPMENT**, focusing on Developer accountability within Scrum: **self-managing plans, protecting quality, adapting frequently, and jointly finishing usable software**. Practices such as user stories, backlogs, Kanban, XP, and workflow metrics appear here as supporting tools rather than rigid mandates imposed by Scrum.

> **Key takeaway:** Developers share professional accountability for creating a usable Increment that meets the Definition of Done, not merely for "finishing my own slice."

## 2. Who are Developers and what are their formal accountabilities?

### 2.1. "Developers" is an accountability, not a recruiting job title

According to the Scrum Guide 2020, a Scrum Team comprises **a Product Owner, a Scrum Master, and Developers**. These are three **accountabilities** defined in Scrum, not three departments or a hierarchy chart.

Common clarifications:

| Member or capability | Can they be a Developer in a Scrum Team? | What to understand |
| --- | --- | --- |
| Backend/frontend/mobile engineer | Yes | Contributes jointly to building an Increment meeting DoD. |
| QA or test automation specialist | Yes | Quality is a shared accountability, not just a post-coding gate. |
| UI/UX specialist building the product | Yes | Contributes to usable behavior; exact setup depends on team structure. |
| Data, infrastructure, or ops engineer | Yes | When part of the Scrum Team working together to build the Increment. |
| Security specialist | Possibly | If part of the Scrum Team; external advisors can still support without joining the Team. |
| Product Owner or Scrum Master | Hold distinct accountabilities | May contribute technical skills, yet cannot erase Developers' formal accountabilities or self-management. |

Not everyone has to be called a "coder." The word **Developers** emphasizes the capability to produce product outcomes. A Scrum Team is **cross-functional**, having or having access to all skills necessary to create value, and **self-managing**, deciding who does what, when, and how within the team.

This does not require one person to master every specialty. The team must **collaborate and share ownership** so individual skills do not turn into handoff queues with zero shared accountability.

### 2.2. Four Developer accountabilities in the Scrum Guide 2020

The Scrum Guide states Developers are always accountable for:

1. **Creating a plan for the Sprint — the Sprint Backlog.**
2. **Instilling quality by adhering to a Definition of Done.**
3. **Adapting their plan each day toward the Sprint Goal.**
4. **Holding each other accountable as professionals.**

Practical interpretation:

| Accountability | Question Developers must answer | Practical evidence |
| --- | --- | --- |
| **Creating the Sprint Backlog** | Which work should we select and how do we execute it to meet the Sprint Goal? | Sprint Goal, selected PBIs, and a Developer-created plan transparent enough for coordination. |
| **Maintaining quality per DoD** | Does what we call Done truly meet our shared quality bar? | Integrated code, tests, required controls, and verification evidence. |
| **Adapting daily** | Given today's progress and information, what next step advances the Sprint Goal? | Updated plan after the Daily Scrum or when important discoveries arise. |
| **Mutual professional accountability** | Do members protect outcomes together rather than passing blame or tossing work over walls? | Reviews, swarming on blockers, transparent progress, and knowledge sharing. |

This is **collective accountability among Developers**. It does not imply everyone edits the same line of code or votes on every choice. Members may take ownership of different parts, yet when quality or integration falters, the group steps in to protect the shared outcome.

### 2.3. Developers do not replace other accountabilities

The **Scrum Team** is accountable for creating a **valuable, useful** Increment every Sprint. Inside the team:

- The **Product Owner (PO)** is accountable for maximizing product value and effective Product Backlog management, including the Product Goal, item clarity, ordering, and transparency.
- **Developers** plan execution, choose technical approaches, uphold DoD, and adapt daily to build the Increment.
- The **Scrum Master (SM)** is accountable for establishing Scrum properly and for the Scrum Team's effectiveness; serving the team, Product Owner, and organization while causing impediment removal.

The PO should not assign detailed tasks to Developers; Developers should not unilaterally override the PO on business priorities or change business policy without proper authority. The Scrum Master improves working conditions, yet is not solely responsible for quality or fixing every technical bug.

## 3. What exactly does "a usable Increment" mean?

### 3.1. Characteristics of an Increment

An **Increment** is a concrete stepping stone toward the **Product Goal**. Per the Scrum Guide 2020:

- Each Increment is **additive** to all prior Increments.
- Each Increment is **thoroughly verified**, ensuring all Increments work together.
- In order to provide value, the Increment must be **usable**.
- Multiple Increments may be created within a Sprint.
- An Increment may be **delivered to stakeholders prior to the end of the Sprint**; the Sprint Review is never a gate to releasing value.
- Work **cannot be considered part of an Increment unless it meets the Definition of Done**.

"Usable" here does not require **opening it to all customers immediately**. An organization may roll out to a limited pilot or wait for an appropriate launch window, yet the software must **actually function reliably within its intended scope** and meet DoD.

### 3.2. Distinguishing tasks, prototypes, Increments, and releases

| Output | Example | What can be claimed |
| --- | --- | --- |
| **Completed task** | An engineer finishes the enrollment API and unit tests. | One technical task is done; end-to-end usability is unproven. |
| **Prototype / mock** | Clicking "Enroll" in UI backed by mock data. | Can test ideas and UX; does not prove real system persistence. |
| **Increment meeting DoD** | Learner enrolls via real UI, data is accurate, permissions and mandatory tests pass. | Usable product capability added and integrated with the existing product. |
| **Release / deployment to users** | Enabling the capability for a pilot learner group. | Increment has been distributed or activated for target users. |
| **Validated outcome** | Learners self-enroll successfully, reducing support tickets. | Evidence of real value, within limits of observed data. |

These levels relate yet are not interchangeable. A slick demo does not replace testing; deploying code does not prove user benefit; and a Done Increment does not need to wait until Sprint Review to be released.

### 3.3. An Increment does not have to be huge

An Increment can be tiny, provided it **adds usable product capability** and meets DoD. Examples:

- Logged-in learners can enroll in **one type of free course** with open seats, without payments or waitlists yet.
- Support staff can view enrollment status **with proper permissions** instead of querying the database manually.
- A duplicate-enrollment bug causing real harm is fixed with regression tests.

Small slices require **transparent usage boundaries**. Skipping permission checks or data consistency and calling it an "MVP" is never an excuse for shipping unsafe software.

### 3.4. Difference between Increment and Sprint Goal

The **Sprint Goal** is the single objective of the Sprint; it explains **why** the Sprint's work is valuable. An **Increment** is the concrete, verified product result produced.

Within a Sprint, Developers might finish several Increments contributing to the Sprint Goal without yet achieving the overall objective. Conversely, marking many Product Backlog Items Done does not prove the Sprint Goal was reached if they fail to deliver the capability the goal describes.

## 4. Definition of Done: quality is Developers' accountability

### 4.1. What is the Definition of Done?

The **Definition of Done (DoD)** is a formal description of the state of the Increment when it meets the quality measures required for the product. DoD creates transparency: everyone shares the same understanding of **what "complete" means**.

If the organization has a DoD standard, all Scrum Teams must follow it **as a minimum**. If none exists, the Scrum Team creates an appropriate DoD for the product. When **multiple Scrum Teams work together on one product**, they must mutually define and comply with **the same shared DoD**.

Developers are accountable for instilling quality by adhering to DoD. They cannot unilaterally skip tests or lower Done criteria to make progress look better. If a Product Backlog Item does not meet DoD, it **cannot be released or presented as a finished Increment** and returns to the Product Backlog for future consideration.

### 4.2. DoD differs from acceptance criteria

| Dimension | Acceptance criteria | Definition of Done |
| --- | --- | --- |
| **Scope** | Specific behavior, rules, or limits of one backlog item. | Shared quality standard of the Increment/product. |
| **Example** | "A learner cannot hold two active enrollments for the same course." | "Code integrated, required tests pass, access controls verified." |
| **Purpose** | Clarify what the product must do for an item. | Make completion standards transparent. |
| **Creation/clarification** | Developers collaborate with PO and domain specialists. | Scrum Team defines within org standards; Developers adhere when building Increments. |
| **When unmet** | Desired behavior is wrong; item cannot be called complete. | Work is not considered a Done Increment. |

These two standards **complement each other**. An item can pass happy-path acceptance criteria yet fail DoD because integration, security testing, API contract updates, or operational checks remain incomplete.

### 4.3. Illustrative DoD example for an online learning platform

A team might agree on a DoD suited to project risk:

- [ ] Core business behaviors and mandatory error cases are clarified and verified.
- [ ] Code is integrated into the main product baseline; build and CI checks pass.
- [ ] Unit, integration, regression, and risk-appropriate tests pass.
- [ ] Security, access-control, and data-protection constraints are verified.
- [ ] Critical quality defects violating completion policies are resolved.
- [ ] Impacted configurations, API docs, runbooks, and logs/metrics are updated as needed.
- [ ] The Increment works in the agreed target environment and scope.
- [ ] Evidence exists for the team and stakeholders to inspect; never relying on "works on my machine."

This is **not a mandatory Scrum Guide checklist**, just an illustration. Real DoDs must fit product traits, organizational standards, and risks. Not every minor change needs a full load test, yet mandatory controls cannot be bypassed.

### 4.4. Do not push quality accountability to the end of the line

Common anti-pattern:

> "The Developer finished coding; QA hasn't tested it yet, so that's on QA."

In Scrum, Developers may include testing specialists, yet **accountability for creating an Increment meeting DoD is shared**. If critical verification is unfinished, the item is not Done regardless of who is running the check.

Build quality directly into the workflow: clarify examples early, test by risk, review code, integrate often, monitor outcomes, and fix bugs while changes are small.

## 5. How do Developers build the Sprint Backlog?

### 5.1. Sprint Planning sets a shared goal and plan

In **Sprint Planning**, the Scrum Team addresses three topics:

1. **Why is this Sprint valuable?** Crafting the **Sprint Goal**.
2. **What can be Done this Sprint?** Developers select feasible Product Backlog Items through discussion with the Product Owner.
3. **How will the chosen work get done?** Developers plan the work needed to turn selected items into an Increment, often decomposing items into concrete tasks.

The **Sprint Backlog** is the artifact composed of the **Sprint Goal**, the selected Product Backlog Items, plus an actionable plan for delivering the Increment. It is a **plan by and for the Developers**, updated throughout the Sprint.

The Product Owner provides the goal, context, Product Backlog order, and business answers. Developers contribute technical assessment, capacity, and execution approach. The Scrum Master supports effective Scrum practice. **No one outside Developers should dictate how many PBIs they must take or who does each task**.

### 5.2. Forecasting based on capacity and evidence

Developers weigh:

- The Sprint Goal and value of candidate items.
- Size, complexity, and technical uncertainty.
- Available capacity, PTO, and necessary support/operational work.
- Business, environment, and cross-team dependencies.
- Ability to test, integrate, review, and meet DoD.
- Historical completion data when available and still relevant.

Illustrative example: over the past three Sprints the team typically delivered 2–3 similarly sized enrollment slices per Sprint. That history is a **forecasting input**, not a guarantee the next Sprint hits three slices. An unclear API risk or team member leave may justify selecting less.

**Scrum does not require story points, velocity, or any specific estimation technique.** Developers may use relative sizing, complexity descriptions, cycle-time data, or other useful methods. Never use points as quotas to pressure people into "taking enough work."

### 5.3. Selecting work to meet a goal, not to fill a calendar

**Weak example:** The Sprint Backlog contains unrelated items: change homepage color, add SMS, fix a dashboard, add a reporting API, and build an enroll button. The team cannot articulate a single shared outcome.

**Focused example:** The Sprint Goal is "Pilot learners can self-enroll in an open free course and receive accurate confirmation." Developers select items supporting that flow and plan integration and testing together.

Not every Sprint item must touch a single feature, yet the **Sprint Goal must provide coherence and flexibility**. When a secondary item proves unviable, Developers have a clear basis to discuss scope with the Product Owner rather than forcing every ticket closed.

### 5.4. The Sprint Backlog is a living plan

After Sprint Planning, Developers can:

- Add or refine steps needed to finish items.
- Split tasks, shift collaboration modes, and rebalance ownership.
- Update estimates/dependencies as they learn more about the system.
- Collaborate with the Product Owner to clarify or renegotiate scope as needed.
- Focus capacity on clearing impediments threatening the Sprint Goal.

The Sprint Backlog is **not a frozen contract of every task line**. However, adaptations must never endanger the Sprint Goal, and quality must never decrease. Scrum encourages responsible adaptation, not blindly absorbing requests from the latest person who asks.

## 6. Developers adapt the plan daily

### 6.1. The Daily Scrum belongs to Developers

The **Daily Scrum** is a **15-minute event for the Developers** held at the same time and place every working day of the Sprint to reduce complexity, inspect progress toward the Sprint Goal, and adapt the Sprint Backlog as necessary.

Developers choose whatever structure works best. **The Scrum Guide does not mandate the three questions** ("what did I do yesterday, what will I do today, any blockers?"). What matters is producing an **actionable plan for the next day of work**.

Example discussion:

> "Enrollment UI and API are integrated, but the test with two learners grabbing the last seat failed. To protect the Sprint Goal, two of us will investigate transactions today and one will expand tests; advanced filtering stays parked."

Conversation centers on **what must change to achieve the goal**, not individual activity reports for a Scrum Master or manager.

### 6.2. Do not wait for the Daily Scrum to solve problems

If a pipeline breaks at 10 a.m. or tests uncover a data risk at 3 p.m., Developers should coordinate immediately. The Daily Scrum does not replace daytime technical discussions, code reviews, pairing, PO clarifications, or incident response.

When an impediment exceeds their authority, the team provides concrete details so the Scrum Master can connect authorized owners or push the organization to fix systemic delays.

### 6.3. Self-management does not mean working on whatever you feel like

A self-managing Scrum Team lets Developers decide who does what, when, and how. Yet autonomy is guided by the **Sprint Goal, Product Goal, DoD, and organizational boundaries**.

For instance, a frontend engineer seeing the backend blocked can help write contract tests, pair, or clarify data rather than starting an unrelated UI feature just to stay busy.

Teams should **optimize finishing together**, not individual task-in-progress counts.

## 7. Mutual professional accountability and cross-functional collaboration

### 7.1. Shifting from "my part" to "our Increment"

Suppose a user story needs UI, API, data, testing, and environment config. If specialties merely hand work off sequentially, integration defects inevitably show up at Sprint end.

Better collaboration:

1. Align on behavior and acceptance examples before building.
2. Agree on interface contracts between components early.
3. Pair or review when decisions affect multiple areas.
4. Integrate small changes frequently.
5. Use tests and observability to verify the whole flow, not isolated modules.
6. Fix defects together until the Increment meets DoD.

This does not force everyone to become a generalist in everything; it promotes **shared understanding, reduced single-person bottlenecks**, and putting product outcomes ahead of job-title silos.

### 7.2. "Holding each other accountable" is not policing or blaming

Professional accountability means:

- Surfacing blockers, real progress, and unknowns early.
- Offering constructive technical challenge when correctness or quality is at risk.
- Reviewing changes and helping teammates fix issues as needed.
- Honoring shared agreements on DoD, coding standards, security, and API contracts.
- Asking for help and sharing knowledge rather than hiding risks.
- Giving specific, outcome-based feedback rather than blaming individuals when systems fail.

For example, a member saying "duplicate-enrollment protection lacks enough verification; we should not call it Done yet" is protecting professional standards, even if it shifts the Sprint forecast.

### 7.3. Collaboration practices

| Practice | Benefit | Caution |
| --- | --- | --- |
| **Pair programming / pairing** | Shares knowledge, tackles hard problems, catches bugs early. | Apply purposefully; do not mandate pairing for every task. |
| **Code review** | Checks correctness, maintainability, and cross-component impact. | Do not turn a single reviewer into an unnecessary bottleneck. |
| **Three Amigos** | Business, development, and testing perspectives align on behavior together. | Does not require literally three people or titles. |
| **Swarming** | Multiple members focus on finishing a stalled item. | Weigh capacity, expertise, and real need. |
| **Collective code ownership** | Reduces single-person dependency when improving code. | Keep review controls, access rights, and clear accountability. |
| **Working agreements** | Makes collaboration, quality, and response expectations explicit. | Update as the team learns; avoid turning into heavy bureaucracy. |

These practices are team and organizational choices, not mandatory parts of the Scrum Guide. What is mandatory as an accountability is **jointly creating a usable Increment**.

## 8. Slicing work into completable value slices

### 8.1. Why not slice only by technical layers?

A plan might break down into:

- Week 1: create database tables.
- Week 2: write API.
- Week 3: build UI.
- Week 4: test.

In this setup, many tasks turn Done each week, yet users gain zero usable behavior until very late. System risks only appear when components finally meet.

A **vertical slice** is a piece of product capability cutting across all needed layers so a user can perform a meaningful action. Example: a learner enrolls in a free course, and the system confirms and persists accurate data.

~~~mermaid
flowchart LR
    A["Learner selects open course"] --> B["UI submits request"]
    B --> C["API checks permissions & rules"]
    C --> D["Consistent data update"]
    D --> E["Return confirmation result"]
    E --> F["Verify Increment / gather feedback"]
~~~

### 8.2. Safe ways to slice

| Slicing dimension | First slice | Deferred to later |
| --- | --- | --- |
| **User segment** | Logged-in individual learner. | Staff enrolling on behalf of others or bulk org enrollments. |
| **Transaction type** | Free courses. | Payments, refunds, and complex bundles. |
| **Usage scenario** | One valid enrollment and core error handling. | Advanced search, waitlists, course recommendations. |
| **Channel** | Web on supported browsers. | Native mobile apps, multi-channel SMS. |
| **Rollout scope** | Selected learner pilot under safe conditions. | Broad rollout once evidence supports it. |

**Never slice by dropping minimum correctness and safety checks.** Without duplicate prevention or permission checks, you do not have a "minimal complete" version of the committed flow.

### 8.3. One small Increment beats many unintegrated tasks

Vertical slices yield real behavior feedback faster, catch integration bugs sooner, and make reprioritization easier. Yet slicing into unusable fragments solves nothing either. Developers should ask:

- What meaningful behavior can a user or verifier perform after this slice?
- Are all necessary technical layers integrated?
- Can acceptance criteria and DoD be satisfied within the Sprint?
- Are there dependencies or risks we should test early?
- If scope must shrink, which **optional** parts can wait while preserving correctness?

## 9. Hands-on example: Developers building a course-enrollment Increment

### 9.1. Context and Sprint Goal

A Scrum Team builds an online learning platform. The Product Owner hears learners must contact staff to enroll in classes. After weighing value and risk, the Product Backlog prioritizes self-enrollment first.

**Illustrative Product Goal:** Learners can independently complete enrollment in common courses, reducing reliance on manual handling.

**Illustrative two-week Sprint Goal:**

> "Pilot learners can self-enroll in an open free course and receive reliable confirmation."

Boundaries to clarify:

- Learner is logged in; free course has limited capacity.
- One learner holds at most one active enrollment per course.
- Never confirm beyond capacity even under concurrent submissions.
- Users must not view or modify someone else's data without permission.
- Meets shared DoD and product safety policies.

Capabilities **not needed in this slice**: payments, waitlists, proxy enrollment, SMS reminders.

### 9.2. A user story as a conversation anchor

> As a logged-in learner, I want to enroll in an open free course so I can join without asking support staff.

**User stories are not a mandatory Scrum artifact**. They are a handy format for the Product Owner and Developers to discuss needs; teams can express Product Backlog Items differently provided they stay transparent and clear.

Acceptance examples can resemble Gherkin syntax:

~~~gherkin
Feature: Enroll in a free course

  Scenario: Successful enrollment
    Given learner A is logged in and not enrolled in course X
    And course X has at least one open seat
    When A confirms enrollment in course X
    Then the system saves exactly one active enrollment for A
    And A receives a successful confirmation status

  Scenario: Duplicate request does not create extra records
    Given A already has an active enrollment in course X
    When A submits another enrollment request for course X
    Then the system does not create a second active enrollment
    And A receives their current enrollment status

  Scenario: Two learners compete for the last seat
    Given course X has only one seat left
    When eligible learners A and B confirm enrollment in X concurrently
    Then at most one new enrollment is confirmed
    And total active enrollments do not exceed capacity of X

  Scenario: Reject unauthorized access
    Given learner A lacks permission to modify B's enrollment
    When A requests changes to B's enrollment
    Then the system rejects the change
~~~

Gherkin scenarios describe **expected behavior**; they become automated tests only when backed by test code running in an appropriate environment. Scrum does not require Gherkin, yet teams need **credible evidence** proving agreed behavior works.

### 9.3. Developers proactively create a plan

The team has frontend, backend, testing, and infrastructure-capable members. Developers do not wait for the Scrum Master to hand out tasks one by one; they review the Sprint Goal together and agree:

| Coordination area | Why needed | Verification method |
| --- | --- | --- |
| Confirm seat rules and duplicate behavior | Prevent business misunderstanding. | PO confirms examples and boundaries. |
| Build one UI–API–data vertical flow | Deliver end-to-end enrollment capability. | Test a learner enrolling through the integrated build. |
| Handle last-seat concurrency | Protect data consistency. | Concurrency tests and data constraints. |
| Protect access control and data | Meet quality and policy bars. | Unauthorized-access tests and config checks. |
| CI integration and code review | Lower risk of conflicting edits. | Pipeline and mandatory checks pass. |
| Observe pilot learners | Verify usability and need. | Feedback from approved pilot scope. |

This is an **illustrative plan**, not rigid role-based assignment. Developers choose how to split work, align scope with the PO, and ask the Scrum Master for help clearing external dependencies when needed.

### 9.4. A technical risk that must be solved properly

When two users submit nearly simultaneously, a naive approach:

~~~text
If seat available:
    insert enrollment record
    decrement available seats
~~~

can corrupt data unless checks and updates are protected by proper consistency mechanisms.

The team can evaluate database transactions, uniqueness constraints, conditional updates, appropriate locking, or serialized processing. Example *SQL pseudocode*, solely illustrating conditional updates:

~~~sql
-- Illustrates one capacity-update step; not a complete solution.
UPDATE course
SET reserved_count = reserved_count + 1
WHERE id = :course_id
  AND reserved_count < capacity;

-- Confirm enrollment only if the transaction is valid and updates
-- exactly 1 row; enrollment insert, uniqueness, rollback, retry,
-- isolation, and idempotency must all be handled in the transaction.
~~~

**Note:** an isolated SQL snippet **does not by itself prove** duplicate prevention or capacity safety. The entire transaction must be designed and tested for race conditions, network errors, retries, existing data, database isolation behavior, and business invariants. The example simply shows why Developers must own **end-to-end correctness**, never running a single-user demo and calling it Done.

### 9.5. Mid-Sprint: discovering a defect, adapting, and helping each other

Suppose concurrency tests fail. Developers investigate together and update the Sprint Backlog:

1. Gather failure evidence and reproduction conditions.
2. Discuss a safe fix, consulting a database specialist if helpful.
3. Update regression and integration tests.
4. Stay transparent with the PO if extra effort impacts the forecast or secondary scope.
5. Prioritize finishing duplicate prevention before starting an optional course-filter feature unnecessary for the Sprint Goal.
6. Close the item only when the Increment meets DoD.

Swarming on an issue might pause someone's individual task. That is not "low productivity" if it helps the team deliver a reliable Increment.

### 9.6. Verifying the Increment and feedback

Before declaring Done, Developers need evidence across both:

**Technical quality:**

- End-to-end flow is integrated and operates within agreed scope.
- Success, duplicate, last-seat contention, and unauthorized scenarios are verified.
- Mandatory DoD checks pass.
- No severe defects remain violating completion standards.

**Usability and value:**

- Learners understand how to enroll and what status they receive.
- Pilot users provide feedback to the PO and Scrum Team on confusing parts.
- Usage signals, once sufficient data exists, inform next decisions.

An Increment meeting DoD may be **released before the Sprint Review** if policies allow. The Sprint Review remains the forum for the Scrum Team and stakeholders to inspect Sprint outcomes, context, and adjust the Product Backlog.

If work only has code, a demo, or fake-service tests without required integration checks, the team must state clearly **not Done**, never using task percentages to hide risk.

## 10. Engineering practices that help Developers deliver reliable Increments

Scrum defines a **framework of accountabilities and inspection–adaptation**, without mandating TDD, a specific CI pipeline, or a particular ticket tool. Developers choose engineering practices suited to product traits and organizational standards.

### 10.1. Practices commonly associated with XP

| Practice | How it supports Developer accountability | Boundary |
| --- | --- | --- |
| **Continuous integration (CI)** | Catches integration issues early, avoiding end-of-Sprint crunches. | Green pipelines do not automatically prove full business correctness. |
| **Test-driven development (TDD)** | Clarifies behavior during coding with short test–code–refactor loops. | Does not replace integration, UX, or security checks. |
| **Pair programming** | Shares knowledge and yields instant design feedback. | Apply contextually; do not force every task into pairing. |
| **Refactoring** | Keeps code easy to change as requirements evolve. | Requires protective tests and preserving agreed behavior. |
| **Collective code ownership** | Reduces single-specialist bottlenecks on a module. | Still obeys access rights, reviews, and change policies. |
| **Small releases / small changes** | Shrinks blast radius and accelerates feedback. | Never shrink by skipping quality or mandatory checks. |

Applying these techniques **builds quality into every step** instead of running one big test batch at Sprint end.

### 10.2. Automation and risk-based testing

A balanced testing strategy combines:

- **Unit tests:** verify calculation/transformation logic at small scope.
- **Integration tests:** verify real components working together, e.g., API and database.
- **Contract tests:** verify compatibility across dependent services.
- **End-to-end tests:** verify a few core user journeys.
- **Security/access tests:** check critical permissions and risks.
- **Exploratory testing:** uncover unexpected issues missed by scripted scenarios.
- **Nonfunctional checks:** performance, reliability, observability, or accessibility as needed.

Do not demand identical test counts for every item. Calibrate verification to **risk and DoD**. Never equate "test written" with "test run," or "mocked test passed" with "real integration verified."

### 10.3. Quality includes operability and evolvability

An Increment can pass the happy path yet remain hard to operate or use if it lacks:

- Error handling with clear messages and safe retries.
- Authorization and personal-data protection.
- Error tracking, logs, and metrics sufficient for investigation.
- Compatibility with prior components and Increments.
- Updates to affected documentation or API contracts.
- Migration, rollback, or rollout checks when data changes.

Consider these **proportionally to the product**, rather than applying a bloated static checklist. Developers work with the Scrum Team to craft a DoD reflecting what is truly required to call an Increment complete.

## 11. Dealing with dependencies and impediments outside the Scrum Team

### 11.1. Make impact transparent, do not just name the blocking team

For example, enrollment needs a staging environment from the learner-verification service, yet CI credentials are not issued. Developers cannot bypass access rules themselves. They can:

1. Describe the impacted goal and tests.
2. Specify what was verified with test doubles and what remains unverified.
3. Identify the exact owner or team authorized to provision the environment.
4. Engage the Scrum Master for impediment removal and coordination if needed.
5. Update the Sprint Backlog, forecast, and communicate impact to the PO.
6. Verify real integration tests pass before closing the impediment.

**Submitting an access ticket** does not mean the blocker is cleared. Passing mocked tests does not prove integration DoD criteria are met.

### 11.2. Boundaries of self-management and shared obligations

Developers decide many implementation details themselves; however, changes touching shared APIs, data policies, payment systems, or production safety may require consultation or approval under organizational policy.

Self-management means **proactively identifying issues, proposing options, and engaging authorized owners**, never ignoring limits for the sake of a Sprint target.

### 11.3. When the Product Owner asks to change scope mid-Sprint

If the PO or stakeholders suggest adding SMS study reminders:

- Developers and the PO clarify value and impact on the Sprint Goal.
- The new request can be ordered on the Product Backlog.
- If genuinely needed in this Sprint, negotiate scope and plans without endangering the Sprint Goal or lowering quality.
- Work needed to fix bugs inside committed scope or meet DoD is **never treated as optional scope** to drop for deadlines.

**The Sprint Backlog is the Developers' plan**, yet never disconnected from the PO's accountability for product value and Product Backlog order.

## 12. Measuring Developer accountability properly

Never evaluate Developers solely by lines of code, task counts, story points, utilization percentages, or meeting hours. Such figures incentivize keeping busy rather than creating reliable Increments.

| Signal | Question to answer | How to interpret |
| --- | --- | --- |
| **Increments meeting DoD** | What usable capability did the team genuinely add? | Keep boundaries and evidence explicit; never count prototypes as Increments. |
| **Sprint Goal progress** | Which behaviors advance our shared goal, and what blocks us? | Never infer solely from percentage of closed tickets. |
| **Defect escape / post-release bugs** | What issues slipped past verification? | Examine severity, systems, and root causes; never blame individuals. |
| **Cycle time** | How long does an item take from start to Done? | Define start/end clearly and separate work types. |
| **Work item age** | How long has an active item waited, and where is it stuck? | Use to finish work, never to score individual speed. |
| **WIP / throughput** | Is too much work open or completion slowing down? | Count does not equal value; item sizes vary. |
| **Integration & regression pass rates** | Does the team get early technical feedback? | Watch flakiness, risk coverage, and pipeline recovery time. |
| **Product outcomes** | Does the Increment help users achieve desired results? | Pair with PO and stakeholders; many factors lie outside Developers' control. |

### 12.1. Illustrating honest reporting

**Misleading report:**

> "12/14 tasks finished, 86% complete; Sprint is nearly Done."

**More transparent report:**

> "Single-learner enrollment flow is integrated, but concurrency tests for the last seat failed. The enrollment Increment does not meet DoD yet. Developers are focusing on fixing the transaction and re-testing; advanced filtering has been deferred in discussion with the PO to protect the Sprint Goal."

The second update tells the Scrum Team and stakeholders **what is usable, what fails standards, the risks, and the response plan**.

### 12.2. Avoid turning metrics into the wrong goal

- **Story points / velocity** can aid forecasting, yet are neither required by Scrum nor measures of personal productivity.
- **Throughput** can be gamed by artificially splitting tiny tasks without adding value.
- **Fewer reported bugs** does not mean high quality if people stop logging issues.
- **Closing tickets early** creates no Increment if integration and verification are incomplete.

Use metrics to **ask questions and improve the work system**. Value and quality are the targets; metrics are learning instruments.

## 13. Anti-patterns that stop Developers from delivering usable Increments

| Anti-pattern | Consequence | Corrective action |
| --- | --- | --- |
| **"Code complete" called Done** | Integration, testing, and defects pile up later. | Apply shared DoD and require completion evidence. |
| **QA as a separate post-Sprint gate** | Increments never truly finish inside the Sprint. | Build testing capability into Developers/Scrum Team and Sprint flow. |
| **Managers assign individual tasks and dictate how** | Developers lose self-management and Sprint Backlog ownership. | Developers build and adapt plans; others support goals and boundaries. |
| **Daily Scrum as roll-call reporting** | Fails to inspect Sprint Goal or adapt plans. | Focus on shared progress, blockers, and next actions. |
| **Each specialty works only in its silo** | Long handoffs, late integration errors, no Increments. | Vertical slices, pairing, reviews, swarming when blocked. |
| **Splitting tasks by layer without usable behavior** | Sprint ends with many Done tasks but zero usable value. | Slice by user journey/need and integrate early. |
| **Lowering DoD to hit dates** | False Done claims, rising security and operational risk. | Protect DoD; negotiate optional scope or update forecasts. |
| **Hiding risks to look on schedule** | Lack of transparency breaks inspection and adaptation. | Encourage early reporting backed by evidence and options. |
| **Starting new work while items wait in test** | High WIP, rising cycle time, fewer Done outcomes. | Swarm on bottlenecks and limit WIP sensibly. |
| **Release = Sprint Review must approve** | Unnecessary delay in delivering value. | Separate Increment Done, release, and Review; follow explicit deployment policies. |
| **Overriding product policies unilaterally** | Solutions violate business rules. | Clarify with PO/authorized owners while keeping implementation ownership. |
| **Chasing velocity over outcomes and quality** | Splitting for points while skipping hard-to-measure risks. | Watch Increments, DoD, value, and reliability. |

## 14. Practice exercises and suggested answers

### Exercise 1 — Who is accountable for what?

A Scrum Team building "Learner course enrollment" faces these questions:

1. Should paid enrollment sit ahead of or behind free enrollment in the Product Backlog?
2. Which database transaction approach will Developers use to prevent duplicates?
3. Who creates and updates the Sprint Backlog when extra integration tasks emerge?
4. Who helps the team clear an impediment caused by slow sandbox provisioning?
5. Who is accountable for upholding DoD while building the Increment?

**Suggested answers:** (1) PO is accountable for Product Backlog order; Developers supply risk and effort insight. (2) Developers decide the technical solution within shared standards. (3) Developers. (4) Scrum Master causes impediment removal and coordinates environment owners; the team remains proactive. (5) Developers are accountable for adhering to DoD; the Scrum Team shares accountability for a valuable Increment.

### Exercise 2 — What counts as Done?

At Sprint end, the team has:

- A: Enrollment form renders properly with mock data.
- B: Enrollment API has unit tests, not yet tested with UI.
- C: End-to-end enrollment runs, concurrency tests pass, and DoD is met.
- D: Feature works yet has a critical authorization bug.

**Question:** Which items belong in the completed Increment, and why?

**Suggested answer:** Under these assumptions, **C** meets the bar for a usable Increment. A is a prototype or component piece; B lacks integration proof; D violates quality/safety. In practice, every item must still be checked against the shared DoD and supporting evidence.

### Exercise 3 — Write a Sprint Goal from a task list

Candidate backlog:

- Build enrollment endpoint.
- Add enrollment database table.
- Build course-selection UI.
- Test duplicate enrollment and capacity.
- Add SMS study reminders.
- Build analytics dashboard.

Write **one Sprint Goal** useful to learners; pick the work needed for the first Increment and explain what can wait.

**Example answer:**

> "Pilot learners can self-enroll in an open free course, receive accurate confirmation, and have duplicate-free data."

The end-to-end flow plus tests protecting correctness are required; SMS and the analytics dashboard can wait unless mandated by goals, policies, or contractual obligations.

### Exercise 4 — Adapting the plan when tests fail

By day six of a two-week Sprint, tests reveal two concurrent learners can still claim seats beyond capacity. One stakeholder asks to skip the test to demo on schedule, while the PO wants to add advanced filters.

Propose:

1. What should Developers do immediately?
2. What information must be shared with the PO?
3. How can the Scrum Master help?
4. Why cannot the Increment be called Done while mandatory tests fail?
5. How can scope be negotiated to protect the Sprint Goal?

**Suggested answer:** Developers prioritize reproducing and fixing the bug, updating tests, plans, and forecasts, and transparently reporting impact to the PO. The Scrum Master helps clear specialist/environment blockers; the team can defer advanced filters without lowering DoD. An Increment is Done only after mandatory behavior passes verification.

### Exercise 5 — From departmental handoffs to vertical slices

Current setup:

> Analysis finishes and hands to backend → backend hands to frontend → frontend hands to QA → QA hands to ops. Only one integration test run happens at Sprint end.

Design a new collaboration approach delivering at least **one usable slice in the Sprint**:

- Who joins to clarify examples and criteria?
- When does the team agree on API contracts and run integration tests?
- What work can safely run in parallel?
- When one skill hits a bottleneck, how do others help?
- What evidence proves the Increment meets DoD?

**Suggested answer:** Hold multi-perspective business–dev–test conversations; agree on contracts early and test continuously; split small end-to-end behaviors; limit WIP; collect integration and test evidence before marking Done.

### Exercise 6 — Reading metrics without fooling yourself

A team increases closed tickets from 12 to 25 per Sprint, yet production bugs rise and integrated items sit waiting in "Testing" for days.

**Question:** Can we conclude Developers delivered more value? Which other signals should the team inspect?

**Suggested answer:** No. Inspect Increments meeting DoD, Sprint Goal attainment, ticket sizes, quality, wait/cycle time, WIP, and user outcomes. Actions might include lowering WIP, strengthening CI/tests, pairing, and proper vertical slicing.

## 15. Checklist before Developers declare an Increment complete

### Before and during the Sprint

- [ ] Developers understand the Sprint Goal and desired user value.
- [ ] Selected Product Backlog Items serve the goal and match realistic capacity.
- [ ] Sprint Backlog is created by Developers, transparent, and adaptable.
- [ ] Key business rules are clarified with the PO/authorized owners.
- [ ] Work is sliced into usable slices rather than technical layers only.
- [ ] Data, security, integration, and dependency risks are surfaced early.
- [ ] The team collaborates daily to finish active work and address impediments.

### Verifying Done

- [ ] Core user behaviors and mandatory failure cases are verified.
- [ ] Code, data, UI, and integration contracts work together.
- [ ] Required tests and DoD quality controls are executed and pass.
- [ ] No critical defects remain violating completion standards.
- [ ] Impacted docs/runbooks and configurations are updated when needed.
- [ ] The product slice is genuinely **usable** within the announced scope.
- [ ] Done status has evidence, not just a demo or verbal claim.
- [ ] Anything short of DoD is reported openly and excluded from the finished Increment.
- [ ] New feedback is shared with the PO to adapt the Product Backlog and next plan.

This checklist illustrates thinking habits; it does not replace a team's actual DoD or organizational standards. What matters is **shared understanding, verification, and accountability for outcomes**, not adding forms for form's sake.

## 16. Summary

**Developers in Scrum are accountable for creating every aspect required for a usable Increment each Sprint.** Their four formal accountabilities are: **creating the Sprint Backlog; instilling quality by adhering to a Definition of Done; adapting their plan daily toward the Sprint Goal; and holding each other accountable as professionals**.

To succeed, Developers self-manage inside a cross-functional Scrum Team, clarify requirements with the PO, slice work into valuable slices, integrate and test early, address blockers proactively, stay transparent when work is not Done, and continuously improve engineering practices. The Scrum Master supports the team and organization; the PO guides value and Product Backlog order; yet **Developers can never hand off quality or Sprint planning accountability to another role**.

The visible result should not merely be lines of code written or tickets closed, but **integrated, reliable Increments meeting DoD and capable of delivering value to users**. Grounded in real outcomes and feedback, the Scrum Team continues inspecting, adapting, and moving closer to the Product Goal.

### Key terminology

| Term | Meaning |
| --- | --- |
| **Developers** | Members of the Scrum Team committed to creating any aspect of a usable Increment each Sprint. |
| **Accountability** | Formal responsibility answerable for outcomes of a Scrum role. |
| **Scrum Team** | Self-managing, cross-functional unit comprising Product Owner, Scrum Master, and Developers. |
| **Product Owner** | Person accountable for maximizing product value and managing the Product Backlog. |
| **Scrum Master** | Person accountable for establishing Scrum and Scrum Team effectiveness, serving team and organization. |
| **Product Goal** | Commitment describing a future product state in the Product Backlog. |
| **Sprint Goal** | Commitment stating the single shared objective of a Sprint. |
| **Sprint Backlog** | Sprint Goal, selected Product Backlog Items, and Developer-created execution plan. |
| **Increment** | Additive, integrated, verified, usable stepping stone toward the Product Goal meeting DoD. |
| **Definition of Done (DoD)** | Shared quality standard determining when an Increment is complete. |
| **Acceptance criteria** | Specific criteria clarifying desired behavior of a backlog item. |
| **Vertical slice** | Behavioral slice cutting across necessary layers to provide end-to-end usability. |
| **Daily Scrum** | 15-minute Developer event to inspect Sprint Goal progress and adapt the plan. |
| **Cross-functional** | Having/having access to all skills needed to create value, minimizing handoff dependencies. |
| **Self-managing** | Internally deciding who does what, when, and how within the team's accountabilities. |
| **WIP** | Work items started but not yet finished. |
| **Cycle time** | Elapsed time from starting work to completion per team conventions. |

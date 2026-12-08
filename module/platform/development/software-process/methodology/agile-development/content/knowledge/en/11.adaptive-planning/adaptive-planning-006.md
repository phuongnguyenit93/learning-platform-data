# Defining Short-Term Goals and Deliverable Slices of Value

## 1. Why Does Agile Planning Start with Goals and Value?

In software development, long-term plans often contain many assumptions about demand, technology, capacity, and cross-team dependencies. Some assumptions can only be validated when users actually interact with the product. Therefore, Agile encourages **planning over near-term horizons, delivering usable product increments, gathering feedback, and adjusting next steps**.

This does not mean working without a plan. A team still needs to know where it is heading, what is worth prioritizing, what work can finish, and which quality constraints apply. The difference is that **goals guide work selection**, while execution plans update with new information.

For example, a team building an online learning platform might receive a list of requests:

- Redesign the course page.
- Add an enrollment API.
- Create an enrollment database table.
- Send confirmation emails.
- Build an admin dashboard.

That list describes **tasks**. It does not answer what users will gain after the coming cycle. If the team finishes three of the five tasks yet learners still cannot enroll in a course, it is hard to prove the product moved closer to its desired outcome.

A more useful short-term goal would be:

> Over the next two weeks, build an end-to-end free-course enrollment flow for a trial learner group so they can pick an open course, enroll, and receive reliable confirmation.

This goal helps the team choose an appropriate **value slice**, rather than measuring progress purely by task count.

In the **AGILE_DEVELOPMENT** module, defining short-term goals connects directly to user stories, the Product Backlog, Scrum, Kanban, XP technical practices, and workflow measurement. Every approach relies on a clear shared view of **the value to create and the evidence confirming that value**.

## 2. Distinguishing Goals, Outcomes, Outputs, and Tasks

These four concepts are related but not interchangeable:

| Concept | Question | Example in Course Enrollment |
| --- | --- | --- |
| **Goal** | What change does the team want to achieve in a given timeframe? | Enable trial learners to self-enroll in free courses. |
| **Outcome** | When using the product, how do real user behaviors/benefits change? | Learners finish enrollment without asking staff for help. |
| **Output / increment** | What new working capability does the product gain? | Flow to view open seats → enroll → persist result → confirm. |
| **Activity / task** | What work must the team perform? | Write API, update UI, handle DB transactions, write tests. |

**A goal is not a task list.** Saying "finish 8 tickets" does not indicate whether those 8 tickets help solve a user problem. Saying "increase successful learner enrollments by 20%" is a measurable outcome target, yet the team needs baseline data, a timeframe, trial scope, and realistic influence before treating it as a fair commitment.

A complete framing includes:

1. **Purpose:** specific problem and audience.
2. **Expected outcome:** what users can do better.
3. **Deliverable part:** product behavior complete enough to use or validate.
4. **Evidence:** acceptance criteria, tests, and usage signals.
5. **Boundaries:** timeframe, user scope, quality, and dependencies.

Not all usage outcomes appear the instant software finishes. Teams can **commit to quality and product scope within their control**, while treating user behavioral metrics as **hypotheses to measure**—avoiding promises heavily shaped by marketing, seasonality, or external factors.

### 2.1. Good Goals Guide Choices Without Locking Solutions

Compare:

> "Finish new enrollment page with framework X, build three APIs, and migrate data to table Y."

versus:

> "Trial learners can complete enrollment for an open course on the web and know for certain their result was saved."

The first locks down implementation details. The second lets the team work with the Product Owner to find ways to deliver value within known constraints. If existing architecture already offers a suitable API, the team can reuse it rather than building a new API just to match an initial plan.

The goal must still state **mandatory boundaries**. For example: no duplicate enrollments, no leaking learner data, no skipping essential integration tests, and no breaking shared API contracts without coordinating with owners.

### 2.2. Goals Provide Direction; Completion Criteria Provide Verification

Two distinct questions:

- **Was the goal achieved?** Can learners in the trial scope self-enroll validly?
- **Is the Increment Done?** Do product parts declared finished satisfy the Definition of Done?

A team can produce an Increment meeting DoD while the product hypothesis remains unconfirmed because too few users tried it. This does not make the Increment "technically unfinished," yet reminds the team that **delivering software and proving usage outcomes are two separate steps**.

## 3. Choosing a Near-Term Timeframe While Keeping Long-Term Direction

Adaptive planning usually spans multiple levels, each with different detail and certainty:

| Planning Horizon | What to Clarify | Appropriate Detail Level |
| --- | --- | --- |
| **Vision / strategy** | Who does the product serve, what problem does it solve, and what long-term value? | Broad direction; revisited when context shifts. |
| **Product goal** | Medium-term capability/outcome needed to move toward the vision? | Clear target; multiple solution paths stay open. |
| **Short-term goal** | Within the near work cycle, what useful change should be finished or validated? | Concrete enough to select backlog items and measure results. |
| **Near-term execution plan** | Which items, in what order, who coordinates, and what dependencies? | More detailed, updated as learning grows. |
| **Daily / continuous adjustment** | Where are things stuck, and what next step achieves the goal? | Based on current reality and workflow. |

In Scrum, the **Product Goal** is the commitment tied to the Product Backlog, and the **Sprint Goal** is the commitment tied to the Sprint Backlog. In Kanban, teams can use short-term service/product goals paired with intake policies and review cadences without requiring a fixed Sprint.

**There is no single right length for every short-term goal.** Two weeks may suit a team able to integrate and gather feedback regularly; another team may choose one week or a few days for an experiment. If using Scrum, a Sprint has a fixed length of **one month or less**. Short cycles help when a team can complete and validate something, rather than simply multiplying meetings.

### 3.1. Rolling-Wave Planning: More Detail Near, Less Detail Far

Instead of predicting every item over the next six months at equal granularity, a team can:

1. Keep the product goal and mandatory milestones clear.
2. Clarify items likely to be executed soon.
3. Break down large or risky parts before starting.
4. Use results from each delivery to adjust the order and detail of upcoming items.

This is often called **rolling-wave planning**. The core idea is increasing detail as decision time nears and information grows more reliable.

## 4. How to Write Actionable Short-Term Goals

A simple template:

> Within **[timeframe/work cadence]**, the team aims for **[useful outcome for a specific audience]** by delivering or validating **[concrete product capability]**, with **[success evidence]** and **[non-negotiable constraints]**.

**Example:**

> Within a two-week work cycle, enable trial learners to self-enroll in an open free course and receive confirmation. The team expects to deliver an end-to-end UI-to-data slice, test duplicate enrollments and last-seat contention, and measure completion rate alongside feedback on enrollment-status clarity.

The template does not force every goal to contain a numeric metric. A goal like **"let support staff look up enrollment status with proper permissions without direct database access"** can still be verified through clear usage scenarios.

### 4.1. Five Tests for a Goal

| Test | Question | Sign It Needs Revision |
| --- | --- | --- |
| **Value-linked** | Who benefits and why? | Goal only lists technical tasks. |
| **Focused** | Can the team explain one shared outcome? | Bundles unrelated themes into a single goal. |
| **Verifiable** | What do we observe to know we moved closer to or achieved the goal? | "Improve experience" without concrete behavior. |
| **Feasible near-term** | Is there a small enough part with integration/test opportunity? | Finishes isolated technical layers, still unusable. |
| **Explicit constraints** | Are quality, security, audience, and dependencies stated? | Team must guess policies or lower bars to hit dates. |

Goals should not turn into mechanical volume quotas. A target like **"100% of tickets closed by Friday"** incentivizes artificial ticket splitting or premature Done marking. Define outcomes from the user's and product quality's perspective.

### 4.2. One Goal, Many Ways to Reach It

A short-term goal should leave room for the team to choose solutions:

- Reuse existing components if they satisfy requirements.
- Pick a small slice to test the most critical assumption.
- Reorder details when new dependencies emerge.
- Drop a low-value secondary feature to protect the core outcome.
- Consult accountable decision-makers when business rules are unclear.

The team must stay transparent with the Product Owner and stakeholders when these adjustments affect forecasts or scope.

## 5. Defining What a "Deliverable Slice of Value" Is

### 5.1. An Increment Is Not Half-Finished Work

An **Increment** is an additive step toward the product, integrated with previously finished parts and usable within the intended scope. In Scrum, an Increment must meet the **Definition of Done (DoD)**; a Sprint can have multiple Increments, which may be released before the Sprint finishes.

An isolated API not yet integrated, a UI running solely on mock data, or a created database table is not automatically deliverable value to learners. Those may be necessary technical progress, yet **should not be described as a completed user flow**.

Distinguish three levels:

| Level | Example | What Can Be Claimed? |
| --- | --- | --- |
| **Task complete** | Wrote seat-count logic and unit tests. | One technical task finished per its criteria. |
| **Increment complete** | Learner enrolls end-to-end on integrated flow, system persists accurately, DoD met. | Product gained usable capability in the defined scope. |
| **Usage outcome proven** | Real trial users finish enrollment faster without serious bugs. | Evidence on value hypothesis, within data and trial limits. |

**Done does not necessarily mean "broadly released."** An Increment can be verified and ready for use while the organization picks release timing separately per operational, safety, or product goals.

### 5.2. Choosing a Vertical Slice

A vertical slice is a complete piece of user behavior cutting across **all necessary technical layers** so users can perform a meaningful task.

Example for course enrollment:

~~~mermaid
flowchart LR
    A["Learner views open seats"] --> B["Selects and submits enrollment"]
    B --> C["Checks rules and permissions"]
    C --> D["Persists enrollment consistently"]
    D --> E["Displays result"]
    E --> F["Measures feedback / adapts"]
~~~

Not every slice needs every block in the diagram. Scope depends on architecture and real needs, yet a deliverable slice must create **end-to-end verifiable behavior**.

### 5.3. Useful Ways to Split Slices

| Splitting Dimension | Early Slice | Deferred Part |
| --- | --- | --- |
| **By user journey** | Enroll in an open course. | Reschedule, cancel, enroll on behalf of others. |
| **By user group** | Logged-in individual learners. | Admins enrolling groups at once. |
| **By business rule** | Free enrollment with fixed capacity. | Paid enrollment or waitlists. |
| **By scenario** | Happy path and essential error cases for correctness. | Independent advanced variants. |
| **By channel** | Supported web experience. | Native mobile app or multi-channel notifications. |
| **By automation level** | Process for a small trial group operating safely. | Large-scale automation once demand is proven. |
| **By integration complexity** | One required integration with clear contract. | Extra integrations not serving initial value. |

**Never split by dropping correctness, security, core error handling, or the Definition of Done.** Only defer independent capabilities or cases unnecessary in the stated usage scope. For instance, "course enrollment" cannot be called complete if two learners picking the last seat exceed capacity.

### 5.4. Checking Delivery Readiness of a Slice

A good slice needs:

1. Appropriate users or validators.
2. A clear behavior/outcome solved.
3. Data boundaries, access permissions, and critical error cases handled.
4. Integration into the existing product rather than running only in isolation.
5. Compliance with DoD and acceptance criteria.
6. Ability to gather feedback or validate key risks/assumptions.

If a small enough slice cannot fit inside the timeframe, the team can prioritize a **timeboxed technical exploration** to cut uncertainty and update the plan. However, a spike producing only knowledge/recommendations **must not automatically be called a functional product Increment**.

## 6. Real-World Scenario: Short-Term Planning for Course Enrollment

### 6.1. Context and Hypothetical Numbers

An online learning platform lets learners browse a course catalog, yet they currently submit requests through staff to enroll. The team wants to pilot self-enrollment.

Initial info is **strictly illustrative assumptions**:

- About 80 enrollment requests per week go through staff.
- Current process makes learners wait during business hours.
- It is unclear if learners complete self-service smoothly via an online UI.
- The team has UI, backend, testing, and business coordination capacity over the next two weeks.

The broader product goal is **reducing manual effort in the learner onboarding journey**. The team must pick a small enough step to learn early.

### 6.2. Writing the Short-Term Goal

**Suggested goal:**

> Over a two-week work cycle, pilot a free-course enrollment flow for logged-in learners so they can pick open courses, enroll themselves, and get reliable confirmation. Use trial feedback to decide the next improvement step.

**Agreed boundaries:**

- Support only free courses and individual logged-in learners.
- View remaining seats, enroll, persist exactly one valid enrollment, and show confirmation.
- Full capacity and duplicate enrollments must be handled properly.
- Protect personal data and access permissions per policy.
- No payments, proxy enrollment, waitlists, or SMS reminders yet.

The goal is specific enough to guide work order without locking technology choices or a rigid task table.

### 6.3. Identifying Deliverable Parts and Candidate Items

| Candidate | Expected Value | Needed for First Slice? | Illustrative Decision |
| --- | --- | --- | --- |
| View courses with open seats | Learners find valid options. | Yes | Include. |
| Submit and save enrollment safely | Learners complete the action. | Yes | Include. |
| Handle duplicate requests and last-seat contention | Protects accuracy. | Yes | Include in acceptance/quality standards. |
| Show clear results and errors | Learners know if enrollment succeeded. | Yes | Include. |
| Advanced multi-criteria search | Speeds finding suitable courses. | Not mandatory for small trial. | Defer or split out. |
| Online payment | Adds paid-course flow. | No; out of scope this cycle. | Future backlog. |
| SMS study reminders | Reduces missed schedules. | No | Backlog, needs demand discovery. |

This is **goal-driven scope selection**, not judging deferred items as unimportant. If trial results show the biggest issue is learners failing to find courses, backlog order can change.

### 6.4. User Story and Verification Examples

**User story:**

> As a logged-in learner, I want to enroll in an open free course so I can start studying without asking support staff.

A few examples can clarify acceptance criteria:

~~~gherkin
Feature: Learner self-enrolls in a free course

  Scenario: Successful enrollment when seats remain
    Given learner A is logged in and not enrolled in course X
    And course X has at least one open seat
    When A confirms enrollment in course X
    Then the system saves exactly one active enrollment for A
    And A sees a success confirmation message

  Scenario: Repeated enrollment creates no duplicate record
    Given learner A already has an active enrollment in course X
    When A submits another enrollment request for course X
    Then the system does not create a second active enrollment
    And A receives the current enrollment status

  Scenario: Two learners pick the last seat
    Given course X has only one seat remaining
    When two eligible learners concurrently confirm enrollment
    Then at most one new enrollment is confirmed
    And total enrollments do not exceed X's capacity

  Scenario: Unauthorized learner access
    Given a user lacks permission to enroll on behalf of learner A
    When that user attempts to modify A's enrollment
    Then the system denies the modification
~~~

This is **behavior specification by example**. It becomes automated tests only when wired to code and executed at appropriate test layers. The team still must confirm business policies with accountable authorities and verify related quality requirements.

### 6.5. Creating an Execution Plan Without Locking Everything Upfront

A near-term plan might look like:

| Activity | Purpose | Completion Signal |
| --- | --- | --- |
| Clarify enrollment rules and concurrency cases | Cut misunderstandings and data risks. | Product lead agrees on behavioral examples. |
| Build UI-to-data slice | Have one end-to-end behavior to verify. | Enrollment succeeds on integrated build. |
| Add error, permission, and contention tests | Protect correctness. | Mandatory tests satisfy DoD. |
| Trial with representative learner group | Test value hypothesis. | Interaction data, feedback, and open issues captured. |
| Review results and backlog | Decide where to invest next. | New priorities backed by reasons and evidence. |

Activities can overlap; there is no need to finish an entire "analysis phase" before starting testing. For example, the team can clarify concurrency rules while implementing a small slice, provided critical decisions are confirmed before release.

### 6.6. Defining Success with Two Layers of Evidence

**Layer A — Delivery evidence within team control:**

- End-to-end enrollment flow works within trial scope.
- Acceptance criteria and Definition of Done are satisfied.
- No overbooking, no duplicate enrollments, permissions protected.
- Results integrated, demonstrable, and verifiable in a suitable environment.

**Layer B — Value evidence learned from users:**

- How many trial users finish without assistance?
- Which steps confuse users or cause drop-offs?
- Do learners understand enrollment status and remaining seats?
- Does staff manual effort actually drop in the trial scope?

If not enough users have tried it yet, do not claim the business goal succeeded. The team can report **Increment complete; hypothesis on reducing support work awaits sufficient data**.

## 7. Linking Short-Term Goals to Scrum

### 7.1. Product Goal, Sprint Goal, and Increment

In the 2020 Scrum Guide, three commitments correspond to three artifacts:

| Artifact | Commitment | Meaning |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Describes a future state of the product the Scrum Team aims toward while improving it. |
| **Sprint Backlog** | **Sprint Goal** | Single objective for the Sprint; creates focus, coherence, and flexibility in choosing work. |
| **Increment** | **Definition of Done** | Describes the quality state required for product work to be complete. |

The **Sprint Goal** is crafted by the Scrum Team during Sprint Planning. Developers and the Product Owner identify Product Backlog Items supporting that goal; Developers plan how to build them.

A good Sprint Goal **is not simply restating a list of Product Backlog Items**. It explains why the team is building the selected items together.

**Weak example:**

> "Finish enrollment API, enrollment UI, database table, and email page."

**Focused example:**

> "Trial learners can self-enroll in an open free course and receive reliable confirmation."

If it turns out automated emails are unnecessary for the trial while confirmation UI is essential, the team has grounds to negotiate scope while keeping the core goal.

### 7.2. Inside a Sprint, the Goal Guides Plan Adjustments

Scrum relies on inspection and adaptation. During a Sprint:

- No changes are made that would **endanger the Sprint Goal**.
- Quality **does not decrease**.
- The Product Backlog is refined as needed.
- Scope may be clarified and renegotiated with the Product Owner as more is learned.

If duplicate-enrollment handling proves harder than expected, Developers evaluate solutions and remaining work, discussing with the Product Owner deferring advanced filtering or a non-essential capability. Never skip concurrency tests or mark Done while data could still corrupt just to meet Sprint end.

If the Sprint Goal becomes obsolete because context shifted, **the Product Owner has the authority to cancel the Sprint** per Scrum. That is an exception, not the default option whenever a new request arrives.

### 7.3. Sprint Review and Retrospective Serve Two Purposes

- **Sprint Review:** The Scrum Team and stakeholders inspect Sprint outcomes, environmental changes, and next opportunities; the Product Backlog may be adjusted. Demonstrate working Increments and discuss value, rather than reporting task ratios.
- **Sprint Retrospective:** The team inspects quality, effectiveness, and collaboration; selects improvements for the next cycle, such as shortening test wait times or improving user story splitting.

Sprint Review does not replace receiving feedback during the Sprint. Teams can talk with users and test as soon as suitable product slices exist.

### 7.4. Distinguishing Sprint Plan from Fixed Item Commitments

The Sprint Goal is the directional commitment, whereas the Sprint Backlog is **the plan updated by Developers during the Sprint**. Product Backlog Items can be clarified, split, or renegotiated in scope as new insights emerge.

Treating every selected ticket as an unchangeable commitment pressures teams into sacrificing correctness or ignoring new data just to close tasks. Abandoning a shared goal and chasing every newest request destroys focus. The Sprint Goal balances both needs.

## 8. Linking Short-Term Goals to Kanban and Continuous Flow

Kanban typically uses **continuous workflow** with intake policies, WIP limits, and review cadences, rather than forcing all work into Sprints.

Teams still need near-term goals, for example:

> "Over the next few weeks, cut learner wait time for enrollment confirmation by bringing the first self-enrollment flow into trial, while keeping duplicate-enrollment defects within agreed standards."

To turn goals into workflow, a team can:

1. Order the backlog by value, risk, dependencies, and urgency.
2. Clarify **Ready** policies for items eligible to start.
3. Split work into slices small enough to complete.
4. Maintain **WIP limits** to prevent starting too much work.
5. Use **pull**: accept work when capacity opens, prioritizing finishing active items.
6. Monitor cycle time, work item age, throughput, and product feedback.
7. Revisit priority order and goals when data signals adjustments are needed.

Example workflow:

~~~mermaid
flowchart LR
    A["Ideas / Backlog"] --> B["Clear enough to work"]
    B --> C["In development"]
    C --> D["Testing / Review"]
    D --> E["Done per policy"]
    D --> C
    E --> F["Feedback and outcome measurement"]
    F -. "Adjust priorities" .-> A
~~~

States are illustrative. The team must define start/end points, how blocked items are shown, transition criteria, and what qualifies as Done. An item waiting in testing **remains unfinished work**, even if code is already written.

### 8.1. Do Not Turn Short-Term Goals into a "Pull Everything" List

In Kanban, the backlog may hold many valuable items, yet the work system is constrained by capacity and WIP. If three items await integration, starting five new items just to keep everyone busy can lengthen delivery time.

Teams should check **what is closest to finishing, what impediment blocks value, and what smallest missing slice remains** to achieve a verifiable outcome.

## 9. Role of XP Technical Practices and Definition of Done

A short-term goal helps only if the team can produce reliable Increments. Practices commonly tied to **Extreme Programming (XP)** shorten technical feedback loops:

- **Continuous integration:** changes are integrated and checked frequently, avoiding late integration defects.
- **Automated testing:** feedback on core behaviors and regressions; match test depth to risk.
- **Test-driven development (TDD) where suitable:** clarifies behavior via test–code–refactor cycles, without replacing integration tests and business validation.
- **Pair programming and code review:** share knowledge, validate solutions, and spot risks early.
- **Test-protected refactoring:** keeps design easy to change as rules evolve.
- **Close collaboration with domain experts:** clarifies rules and edge cases before drift spreads.

The **Definition of Done** should reflect standards required for the product: behavior verified, code integrated, security/permissions checked, impacted docs updated, and no critical defects violating completion policies.

### 9.1. Example DoD for the Enrollment Flow

This is an example for team discussion, not a universal checklist for every project:

- [ ] Key acceptance criteria confirmed with Product Owner/accountable authority.
- [ ] UI → API → data flow works in an appropriate integrated environment.
- [ ] No duplicate enrollments, no capacity overruns under concurrent requests.
- [ ] Mandatory tests pass; critical defects resolved per policy.
- [ ] Access permissions and personal data checked appropriately for risk.
- [ ] Impacted guides, API contracts, or operational docs updated.
- [ ] Increment integrates with prior versions and is usable within stated scope.

If software does not meet DoD, make transparent that the work is **not Done** and adjust the plan accordingly. Never quietly lower quality to claim a short-term goal was reached.

## 10. Forecasting Capacity and Managing Uncertainty

### 10.1. A Forecast Does Not Guarantee Everything Finishes

When planning short-term work, teams must forecast what **can likely finish** with current capacity. Forecasts should consider recent data, complexity, available members, dependencies, testing, and uncertainty.

Illustrative example: over recent cycles, the team typically finished **3–5 similarly sized items** every two weeks under similar collaboration conditions. A plan stuffing 12 items at once likely needs splitting, reordering, or reconsideration. The range 3–5 is a **hypothetical observation in the example**, not a standard productivity benchmark.

Do not turn item counts, story points, or hours into guaranteed formulas. Two items both called "user story" can differ widely in risk and complexity. Hours worked do not equal delivery duration when approvals and integration waits intervene.

### 10.2. Forecasts Should Include Assumptions and Limits

A useful forecast can record:

| Item | Example |
| --- | --- |
| **Goal** | Bring free-course self-enrollment flow into trial. |
| **Planned deliverable** | View seats, enroll, prevent duplicates, confirm, and required tests. |
| **Conditions** | Sandbox accounts ready; Product Owner confirms enrollment rules. |
| **Main risk** | Last-seat concurrency turns out more complex than expected. |
| **Risk mitigation** | Test concurrent transactions and verify API contract early. |
| **Deferrable** | Advanced filters, SMS reminders, and dashboard. |
| **Completion evidence** | Increment meets DoD, verified by trial group. |
| **Checkpoint** | When technical test results or initial user feedback arrive. |

Conditions and assumptions should be visible to stakeholders. If a key dependency goes unmet, update the forecast early instead of clinging to an unfounded delivery date.

### 10.3. Controlling Scope Changes During Execution

Mid-cycle, new requests may arrive like online payments or SMS study reminders. Distinguish:

- **Clarifying agreed behavior:** e.g., defining exact handling of repeated enrollment clicks.
- **Fixing defects / meeting DoD:** e.g., fixing duplicate persistence or permission flaws.
- **Expanding product capabilities:** e.g., adding proxy enrollment or payments.
- **Changing technical approach:** e.g., revising transaction mechanism to preserve agreed behavior.

An expansion request may carry high value, yet should be **evaluated and prioritized transparently**. If pulled in immediately, negotiate what gets deferred or replaced, along with impacts on goals, quality, and dependencies.

## 11. Measuring Progress by Value and Delivery Flow

Do not judge progress solely by percentage of tickets closed or lines of code written. Teams must know **what usable value exists, whether delivery flow is stable, and whether users achieve better outcomes**.

| Signal Group | Question | Example | Interpretation Limit |
| --- | --- | --- | --- |
| **Completed capability** | What new thing can the product do? | End-to-end enrollment flow meeting DoD. | Does not prove real benefit until actually used. |
| **User outcomes** | What do users do better? | Learner self-enrollment success rate. | Needs sufficient data and accounting for external factors. |
| **Feedback latency** | How long from idea to validating hypothesis? | Time from picking slice to learner trial. | Fast data from the wrong audience misleads learning. |
| **Cycle time** | How long does an item take from start to finish? | Execution duration per slice. | Start/end boundaries must be defined consistently. |
| **Lead time** | From agreed request/intake point to delivery/completion? | Time learner or Product Owner waits for item. | May include long pre-start queues. |
| **WIP / work item age** | Is too much work in flight or stuck? | Three items sitting in testing for days. | Ask why before changing WIP limits. |
| **Throughput** | How many items reach Done per period? | Slices finished per week. | Does not directly measure value; depends on slicing. |
| **Quality** | Is the Increment reliable? | Post-release defects, deploy failures, data incidents. | Never trade severe bugs for speed. |

### 11.1. Example: Measuring Results Without Overpromising

Suppose before the trial, staff handled 100% of enrollments. After opening the new flow to a small group, **30 eligible users** are invited and **21** complete enrollment unaided.

\[
\text{Trial completion rate}=\frac{21}{30}\times 100\%=70\%.
\]

The 70% figure is **illustrative data**, describing only the 30 users in the example. It does not prove every user group will hit 70% or that the new feature alone caused the change. The team must inspect what blocked those who did not finish and identify the highest-value fix.

A good short-term goal gives the team **the chance to get this data early**, instead of waiting to build numerous auxiliary features before testing.

### 11.2. Status Reports Should State Evidence and Unknowns

Instead of:

> "Sprint 75% done, 15 tasks closed."

State:

> "The UI-to-data enrollment flow runs and passes main tests. Testing two concurrent requests for the last seat is waiting on the integration environment, so the Increment does not yet fully meet DoD. The team is coordinating sandbox access; advanced filters are deferred to keep the enrollment goal reliable."

This style tells stakeholders **existing value, current limits, and next decisions**. It enables adjusting plans based on reality.

## 12. When Short-Term Plans Do Not Go as Expected

Adaptive planning does not mean "change anything however you want." When data contradicts predictions, categorize and handle responsibly:

| Situation | Verification Question | Reference Action |
| --- | --- | --- |
| **Requirement harder than expected** | Can we split smaller while keeping correct behavior and quality? | Try a smaller technical option, negotiate deferring secondary capability. |
| **External dependency delayed** | Can we draft a contract, test double, or work on independent items within WIP? | Coordinate accountable owners, update forecast early. |
| **Feedback disproves hypothesis** | Which value was not proven? | Adjust next-phase goal/priorities, consider stopping investment. |
| **Safety or data issue discovered** | Which incident response or mandatory controls apply? | Prioritize per severity, never skip to hit Sprint end. |
| **Goal packs too many capabilities** | What is the core outcome and smallest valuable slice? | Split independent features, reorder backlog. |
| **Work finished without feedback** | Which users, environment, or telemetry are needed? | Set next value-validation step, avoid guessing success. |

In Scrum, mid-Sprint changes must protect the Sprint Goal and never reduce quality; scope is clarified/negotiated per rules. In Kanban, teams adjust intake order, flow policies, and WIP based on evidence. In both, **plans should openly state uncertainty and reasons for change**, rather than quietly altering commitments.

### 12.1. When a Deliverable User Feature Isn't Immediately Possible

Sometimes work must focus on infrastructure, compatibility upgrades, or risk discovery. Teams can set a **verifiable short-term learning goal**:

> "This week, verify whether the concurrent enrollment mechanism preserves seat counts under expected load and pick an implementation approach based on results."

The output can be **test results, architectural decisions, and reproducible tests**. Report its true nature: an exploration step supporting the next decision, **not claiming it is a functional Increment with direct end-user value**.

Once uncertainty drops, return promptly to deliverable slices, avoiding prolonged research disconnected from product goals.

## 13. Anti-Patterns That Undermine Adaptive Planning

| Anti-Pattern | Consequence | Correction |
| --- | --- | --- |
| **Goal is just a task list** | Unclear whether closed parts create shared value. | Describe user outcomes and behaviors before picking tasks. |
| **Committing to user outcomes as fully within team control** | Misinterpretation when real data differs from predictions. | Separate commitments on Increment/DoD from outcome hypotheses to measure. |
| **Finishing technical layers without a usable flow** | Feedback arrives late; high integration risk. | Split vertical slices and integrate often. |
| **Cramming every new request into current Sprint/scope** | Scope creep, rising WIP, fewer Done items. | Negotiate order/trade-offs; place independent capabilities in backlog. |
| **Lowering test standards to hit delivery date** | False Done status and future defects. | Protect DoD, trim optional scope, or update forecast. |
| **Using story points/tickets as value metrics** | Focuses on producing numbers rather than outcomes. | Track Increments, outcomes, and quality. |
| **Picking goals too large for a short window** | Nothing useful deliverable; poor predictability. | Find smallest valuable, verifiable behavior. |
| **Keeping plans fixed despite changed feedback** | Continuing to build low-value items. | Review backlog and goals at suitable cadences. |
| **Starting too much work to keep everyone busy** | Context switching, bottlenecks, long cycle times. | Limit WIP, prioritize finishing slices. |
| **Demoing only UI or mocks and declaring Done** | Stakeholders misunderstand real capability. | Distinguish prototypes from integrated Increments meeting DoD. |
| **Omitting dependencies and forecast assumptions** | Surprises when integration or feedback stalls. | Publish conditions, risks, and checkpoints. |

## 14. Practice Exercises

### Exercise 1 — Rewriting a Goal Around Value

A team receives a list:

- Build enrollment API.
- Design form.
- Add database table.
- Send confirmation email.
- Write admin dashboard.

**Task:** write a focused short-term goal for a two-week cycle; pick what is deliverable and name two items that can be deferred.

**Hint:**

> "Trial learners can self-enroll in an open free course and receive accurate confirmation."

The slice needs UI, logic, data, and appropriate tests; admin dashboard and automated emails can be evaluated and deferred if not required by the goal or current obligations. Never drop duplicate checks or access permissions just to save effort.

### Exercise 2 — Distinguishing Increments from Technical Progress

Given three scenarios:

1. Backend finished the enrollment creation API with passing unit tests; UI not integrated.
2. UI uses mock data to demonstrate the enrollment flow; nothing persists.
3. Learners complete enrollment end-to-end in an integrated environment, data is accurate, mandatory tests and DoD pass.

**Question:** which scenario proves a usable functional Increment exists? What evidence do the other scenarios produce and what do they need to reach Done?

**Suggested answer:** scenario 3 qualifies as an Increment within the stated scope. Scenario 1 shows component progress; scenario 2 can be a helpful prototype for UX feedback. Neither proves integrated product behavior meeting DoD.

### Exercise 3 — Adjusting Plans When Dependencies Surface

**Context:** mid-cycle, the team finds another team's learner-permission API is unready. It is a mandatory condition for self-enrollment.

Propose:

1. How to describe the impact on the goal, Increment, and DoD.
2. Which people/roles to coordinate with to clarify contract and timing.
3. Which work can proceed safely in parallel.
4. Conditions to mark the blocker cleared.
5. When to revisit scope or forecasts.

**Hint:** use contract tests against an agreed contract and test doubles for independent work; never treat mocked tests as proof of full integration. Contact the API owner early, update status, and discuss secondary scope with the Product Owner if the goal is affected.

### Exercise 4 — Picking the First Slice for Customer Support

Suppose a team wants to reduce time customers spend tracking support requests. Backlog includes: create ticket, view status, file upload, live chat, SLA reporting, and three notification channels.

Identify:

- One verifiable short-term user outcome.
- One deliverable end-to-end slice.
- Capabilities to defer.
- Key acceptance criteria and DoD.
- Feedback metrics to evaluate whether the goal helped.

**Hint:** try "customer creates a request and looks up recorded status" first; enforce permission rules and accurate data, deferring extra channels/analytics if independent. After delivery, measure how often customers still contact support to ask status.

### Exercise 5 — Forecasting with Data, Not Mechanical Item Counting

A team has illustrative data from the past four two-week cycles: **3, 4, 3, 5** comparable items finished, yet next Sprint one member is on leave and a new API remains unconfirmed.

**Questions:**

1. Should the team firmly commit to finishing six items?
2. What information must be gathered before forecasting?
3. Which goal and slice must be protected?
4. To raise certainty, how should work be split or dependencies reduced?

**Hint:** past data is only a forecast input; reduced capacity and API risk lower certainty. Inspect item types, work item age, dependencies, and ability to finish one valuable slice before pulling more work.

## 15. Pre-Lock Checklist for Short-Term Plans

- [ ] Goal ties to a clear problem/user/outcome, not just a task list.
- [ ] There is a deliverable value piece or testable hypothesis suited to the timeframe.
- [ ] Deliverable work is split into end-to-end usable slices.
- [ ] Scope includes error cases and mandatory quality; deferred parts are explicit.
- [ ] Acceptance criteria and Definition of Done are clearly understood.
- [ ] Major technical, business, security, and dependency risks are identified.
- [ ] Forecast relies on real capacity and lists key assumptions.
- [ ] Handling for emergent requests and prioritization authority are agreed.
- [ ] Workflow/WIP allows focusing on finishing rather than opening too many items.
- [ ] Users, environment, or telemetry exist to gather post-delivery feedback.
- [ ] Metrics reflect both delivery quality and usage outcomes.
- [ ] Checkpoints exist to revisit goals and update the backlog on new information.

Do not turn the checklist into a slow procedure for tiny tweaks. Pick detail proportional to risk and value, keeping focus on **delivering reliable software and learning early**.

## 16. Key Takeaways

A **short-term goal** answers what useful change the team wants to produce or validate in the near term. A **deliverable slice of value** is product behavior small enough to finish, integrate, verify, and put into use within the intended scope. **Adaptive planning** is continuously adjusting order and execution based on risk, capacity, dependencies, and feedback.

Agile teams do not need every detail on day one, yet must state clearly **why they are doing it, what must be right, which outcomes can be verified, and what decisions change as they learn**. Scrum provides the Sprint Goal and Increment to inspect and adapt within timeboxes; Kanban helps manage continuous flow and WIP; XP helps keep small Increments high quality.

A good plan can evolve in details while still **keeping valuable goals, making trade-offs transparent, and avoiding declaring completion before software meets quality standards**.

### Key Terms

| Term | Short Meaning |
| --- | --- |
| **Short-term goal** | Focused, verifiable near-term goal within a work cadence. |
| **Outcome** | Change in user or organizational behavior/benefit after using the product. |
| **Output** | Concrete deliverable or product artifact from development. |
| **Increment** | Additive product piece integrated, usable, and meeting DoD. |
| **Vertical slice** | Behavioral slice passing through all needed components to deliver end-to-end usability. |
| **Product Goal** | Commitment regarding the future state of the product in Scrum. |
| **Sprint Goal** | Commitment to a single Sprint objective, allowing flexibility in how it is achieved. |
| **Sprint Backlog** | Sprint Goal, selected Product Backlog Items, and Developers' execution plan. |
| **Definition of Done (DoD)** | Shared quality standard defining a completed Increment. |
| **Rolling-wave planning** | Planning near work in more detail than distant work, updating as understanding grows. |
| **Forecast** | Projection of what can likely finish based on evidence and assumptions. |
| **Work in Progress (WIP)** | Items started but not yet finished. |
| **Cycle time / Lead time** | Measures of processing time and wait/delivery time between clearly defined milestones. |
| **Spike** | Bounded exploration/validation activity to reduce uncertainty before a decision. |

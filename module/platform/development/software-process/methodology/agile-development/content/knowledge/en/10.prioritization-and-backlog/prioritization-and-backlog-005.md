# Clarifying and Splitting Backlog Items Before Selection

A team building an online learning platform has the top item in its backlog: **“Build a course registration system.”** The item is marked high priority because many learners need it. Only during Sprint Planning do people begin asking: free or paid courses, is an account required, what happens if payment fails, when is access granted, and do we have to integrate a live payment gateway right away? The meeting drags on, yet the team still does not know which part can be finished in the Sprint.

This is a common issue in adaptive requirements management: **an item has value, yet remains too broad, vague, or laden with dependencies to pull responsibly into execution**. Selecting too early causes teams to miss real needs, wait repeatedly for decisions, or end up with technical pieces that deliver no usable capability. Conversely, trying to analyze every item months ahead bloats the backlog and wastes effort when priorities shift.

In Agile, the solution is **selective, just-in-time clarification and splitting—just enough to decide the next step**. Items close to execution need deeper understanding; distant ideas or unproven value propositions can stay high-level. Teams clarify the problem, split into verifiable slices, address key uncertainties, and select based on goals, value, risk, and real capacity.

This lesson belongs to the **Prioritization and Backlog** chapter of the **AGILE_DEVELOPMENT** module. It connects user stories and the Product Backlog with Scrum, Kanban, XP technical practices, and workflow metrics, helping teams deliver incrementally, get early feedback, and continuously improve.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **ideas**, **backlog items**, **backlog refinement**, **prioritization**, **selection for execution**, **acceptance criteria**, and **Definition of Done**.
2. Ask the right questions to clarify an item before the team decides whether to bring it into execution.
3. Recognize overly large items, complex dependencies, or insufficient evidence; pick an appropriate response rather than guessing estimates.
4. Split by **vertical functional slices** to create inspectable Increments while distinguishing them from horizontal technical-layer splits.
5. Apply splitting techniques by user flow, business rules, variants, data scope, and uncertainty while protecting quality.
6. Apply Scrum principles in refinement and Sprint Planning, and understand how Kanban replenishment and WIP policies relate to ready items.
7. Walk through a practical example turning a broad requirement into small items, acceptance criteria, validation evidence, and next selection decisions.

## 1. Why clarify before selecting work?

In Scrum, the **Product Backlog** is an emergent, ordered list of work needed to improve the product. It evolves as the team learns about users, the market, technology, risks, and opportunities. An item may start as a short idea; as it nears execution, it needs clarification so Developers can evaluate and implement it.

In another workflow such as Kanban, requests still must be clarified before being **pulled** into the workflow under agreed policies, even without Sprints. Column names and meeting styles may differ, while the core principle stays the same: **start only when there is enough clarity on what to build and a path to completion**.

### 1.1. What happens when items are selected too early?

| Symptom | Likely Consequence | Example |
| --- | --- | --- |
| Unclear goal | Build the requested feature accurately without solving the problem | Build a chatbot when users mainly face unclear error messages |
| Unbounded scope | Work keeps expanding, hard to forecast | “Payments” ends up covering every card type, refunds, invoicing, and reconciliation |
| Missing acceptance criteria | Each person defines “done” differently | UI reports success even when backend fails to save the order |
| Undiscovered dependencies | Ticket gets blocked mid-work | Payment gateway has no sandbox environment |
| High technical uncertainty | Baseless estimates, heavy rework | Unsure if legacy system supports per-course authorization |
| Split by department | Isolated tasks finish without end-to-end functionality | UI finishes this Sprint, API next Sprint, integration testing end of quarter |
| Too much started at once | High context switching, waiting, slow early feedback | Ten items in progress, zero items completed |

### 1.2. Clarifying does not mean writing full specs for every idea

A backlog may hold dozens or hundreds of ideas whose priorities shift. If the team specifies every item in detail before coding, large amounts of work are wasted when product hypotheses change. **Refinement is an iterative activity**, applied proportionately to items likely to be selected soon.

A practical tiering approach:

- **Distant ideas:** state target user, problem, and expected value; detailed AC or estimates may not be needed yet.
- **Items under consideration:** clarify hypothesis, benefits, risks, dependencies, and splitting options.
- **Items likely to be selected soon:** align on scope, behavioral examples, acceptance criteria, quality conditions, unknowns, and needed verification.
- **Items in progress:** continue discussing and adapting as new facts surface, keeping changes to scope, goals, and quality transparent.

Do not treat these tiers as four mandatory Scrum columns. They illustrate how to allocate clarification effort according to proximity and decision uncertainty.

## 2. Distinguishing clarification, prioritization, and selection

Three related activities serve different purposes:

| Activity | Guiding Question | Desired Outcome |
| --- | --- | --- |
| **Clarification / refinement** | Do we understand enough about the item's need, scope, criteria, size, and risk? | Item becomes more transparent, split, or enriched for decision-making |
| **Ordering / prioritization** | Among current options, what should be considered first for value, risk, dependency, or obligation? | A justified order adaptable to new evidence |
| **Selection** | Given current goals and capacity, which specific items should the team start? | Selected work has a path to completion, generates feedback, and serves the goal |

**High priority does not automatically mean ready.** For example, “support payments” is valuable and urgent yet lacks partner details, security clarity, or transaction rules. The team can prioritize an integration-validation slice or risk-discovery task first instead of pulling an ill-defined mega-item into a Sprint.

**Ready also does not automatically mean do it right away.** A crystal-clear, easily estimated UI tweak with complete AC may still wait behind fixing a critical access bug or completing work toward the Product Goal.

### 2.1. Refinement in Scrum is an ongoing activity

Per the 2020 Scrum Guide, Product Backlog refinement is the act of **breaking down and further defining Product Backlog Items** into smaller, more precise items. It is an ongoing activity to add details such as description, order, and size. Scrum does not prescribe a mandatory refinement meeting with a fixed duration.

In Scrum:

- **Product Owner** is accountable for effective Product Backlog management, including developing and communicating the Product Goal, ensuring transparency, and ordering Product Backlog Items.
- **Developers** are accountable for sizing Product Backlog Items. The Product Owner may help clarify and negotiate trade-offs to reduce size or risk.
- **The Scrum Team** collaborates with appropriate stakeholders to reduce uncertainty around value, behavior, and feasibility.
- Items the Scrum Team can complete within one Sprint are deemed ready for selection in **Sprint Planning**; shared understanding for this typically emerges through refinement.

There is no official Scrum role called “Ready approver.” An internal **Definition of Ready** can be a helpful agreement, yet the Scrum Guide requires no such artifact or commitment. Do not turn checklists into rigid gates that block collaboration or stall vital work.

### 2.2. In Kanban, pull criteria must be explicit

A team using Kanban can define a **commitment point** or pull policies suited to their operations. For example, a request is only pulled from “Selected” to “In Progress” when:

- The goal or intended effect is clear enough.
- The business decision-maker is identified.
- Key dependencies are clarified or have a handling plan.
- How completion is verified under quality policy is clear.
- WIP limits and system capacity allow pulling more work.

Policies should be inspected and improved, especially if service targets suffer from long wait times or vague items. Kanban does not require Sprint Planning to introduce work into the flow.

## 3. Seven question groups to clarify an item

When receiving a request such as “Build an order management page,” teams can draw on seven question sets. Do not ask every question on every item; pick those suited to the risks and goals.

### 3.1. Users, problems, and value

- Who actually faces the problem: buyer, support staff, admin, or partner?
- What **job** do they need to complete, and in what context?
- Has the current obstacle been observed or merely assumed?
- If solved well, what behavior or capability changes?
- What data, feedback, support tickets, or observations back this up?

An illustrative user story:

> **As a** learner who paid, **I want** to view my course enrollment order status myself **so that** I know when I can start learning without contacting support.

This story starts a conversation, not a full specification. The team still needs to clarify which statuses “order status” includes and who can view them.

### 3.2. Scope and what is left out of the slice

- What is the smallest usable or verifiable behavior?
- Which cases are **mandatory** for this behavior to be correct and safe?
- Which variants can be prioritized later?
- What remains undecided that could heavily impact design?
- Is any scope creeping in “while we're at it” without serving near-term goals?

For example, the initial version might only support **viewing the status of an existing order**, excluding invoice exports, editing payment details, refunds, or multi-store reporting.

### 3.3. Business rules and observable behavior

- When an action succeeds, how do data and UI change?
- Which state transitions are valid or invalid?
- Could duplicate clicks, duplicate data, timeouts, dropped connections, or dependency failures happen?
- Who is authorized to read or modify the data?
- What edge cases would cause serious defects if skipped?

The answers help write **acceptance criteria** rather than just listing buttons or technical components.

### 3.4. Data, integration, and dependencies

- Which data source is the reliable source of truth?
- Are required APIs, legacy systems, providers, or test environments unavailable?
- Is data migration or backward compatibility with current versions needed?
- Are credentials, configurations, and points of contact ready?
- If a dependency isn't ready in time, is there an honest, safe fallback slice?

For instance, to display “Paid,” the team must know where authoritative status comes from. Never assume clicking a “Pay” button means the transaction succeeded.

### 3.5. Quality and constraints

- What security, privacy, accessibility, performance, or reliability requirements apply?
- Are there legal, contractual, or organizational standards to meet?
- What belongs in the shared **Definition of Done** vs. item-specific **acceptance criteria**?
- If a check cannot yet be run, how does that affect calling the item Done?

Never carve out a “small” slice by omitting needed authorization checks or showing users inaccurate transaction states.

### 3.6. Verification evidence and feedback

- How do we verify correctness: unit, integration, API, end-to-end, exploratory testing, or accessibility checks?
- What test data or environments are required?
- Who inspects the Increment and when?
- After delivery, what signals indicate users genuinely benefited?
- What would cause us to reorder priorities or change the solution?

Software passing technical checks shows the **output** works as intended. User outcomes still require observing behavior, feedback, and real-world context.

### 3.7. Size, uncertainty, and ability to finish

- Does the team understand enough for Developers to assess size?
- Can this slice reach Done within the selection window?
- What drives most uncertainty: demand, engineering, data, integration, or approvals?
- What timeboxed experiment or discovery task reduces uncertainty?
- If too large, how can it be split so each part yields independent evidence?

Do not ask “how many exact days will this take?” when the team has not even agreed on functionality. **High uncertainty is useful management information**, not a reason to invent a number to fill a form.

## 4. Acceptance criteria define the boundaries of “working right”

Even a small backlog item stays vague if nobody knows what counts as correct. **Acceptance criteria (AC)** should express observable behavior in specific contexts, covering both happy paths and critical risks.

Example for **“View course enrollment order status”**:

| ID | Illustrative Acceptance Criterion |
|---|---|
| AC-01 | Logged-in learners see only their own order list with current status from the authoritative data source. |
| AC-02 | While payment confirmation is pending, the UI displays “Processing,” never assuming “Paid.” |
| AC-03 | Once payment is validly confirmed, order status reflects the result and learning access appears only after entitlement provisioning completes per product rules. |
| AC-04 | Learners cannot view or query orders belonging to other accounts via UI or related APIs. |
| AC-05 | When the status service temporarily fails, the UI shows a load failure state with an appropriate retry option, rather than displaying stale data as confirmed current state. |
| AC-06 | Status details and related controls meet the product's accessibility requirements. |

This is a **learning example**, not a complete specification for a live payment system. Concrete statuses must match data models, refund policies, sync windows, security, and linked systems.

### 4.1. Specification by example with Given–When–Then

When stakeholders interpret behavior differently, examples help:

~~~gherkin
Feature: View course enrollment order status

  Scenario: Order awaiting payment confirmation
    Given learner A is logged in
    And order D of A is awaiting payment confirmation
    When A opens the detail page for order D
    Then the system displays the processing status
    And the system does not show that D is paid

  Scenario: Cannot view another account's order
    Given learner A is logged in
    And order E belongs to account B
    When A attempts to access order E
    Then the system denies access per policy
    And no private details of order E are exposed
~~~

The Gherkin above is an **illustrative specification**, not proof that automated tests were executed. Evidence must come from checks actually run against an appropriate build and environment.

### 4.2. AC, DoD, and outcomes serve distinct roles

- **Item AC:** Which business behaviors must hold in this slice?
- **Definition of Done:** Which shared quality standards apply to the Increment before it counts as complete?
- **Outcome:** After using the product, do users accomplish their goals better?

For instance, a status screen might pass AC and DoD, yet users still call support because labels like “Processing” or “Confirmed” are confusing. In that case, the **output may be complete**, while the value hypothesis needs inspection and adjustment via the backlog.

Do not pull outcomes into DoD in ways that make software permanently unfinishable when user metrics take weeks to observe. At the same time, never skip DoD just to ship a feature fast “to get data.”

## 5. Splitting into vertical functional slices

**Splitting** turns an oversized item into parts with clearer goals, behaviors, and verification. The most useful split for product development is usually a **vertical slice**: a small part cutting across all needed layers to deliver a usable capability or testable hypothesis.

### 5.1. Horizontal vs. vertical slicing

Suppose the item is “Register for a course.”

**Horizontal slicing by technical layer:**

~~~text
Ticket 1: Build all registration screens
Ticket 2: Write all registration APIs
Ticket 3: Design all database tables
Ticket 4: Write tests for the whole registration system
~~~

Each ticket can be huge and dependent on the others. When the UI finishes, learners still cannot register; integration and real bugs may wait multiple Sprints to surface.

**Vertical slicing by user behavior:**

~~~text
Slice 1: Logged-in learner enrolls in a free course
         and sees the course in their learning list.

Slice 2: Learner gets clear feedback when enrollment fails
         or the course is closed to registration.

Slice 3: Learner enrolls in a paid course via a chosen method,
         with reliable transaction confirmation.

Slice 4: Learner views pending payment, cancellation/failure
         statuses and acts according to policy.
~~~

Each slice includes the corresponding UI, business logic, data, tests, and integration. **Reaching Done on Slice 1** means a real free-enrollment flow works within the agreed scope; it does not mean the full registration system for all course types is finished.

Diagram:

~~~mermaid
flowchart LR
    subgraph H["Horizontal split by layer"]
      UI["Complete UI"] --> API["Complete API"] --> DB["Complete Database"]
    end
    subgraph V["Vertical split by behavior"]
      F["Free course enrollment\nUI + API + data + tests"]
      P["Paid course enrollment\nUI + API + data + tests"]
      E["Error handling\nUI + API + data + tests"]
    end
~~~

The diagram only illustrates the two styles. In practice, dedicated architectural or platform work may still be needed; the key rule is **never use an isolated technical task as evidence that users received a new capability**.

### 5.2. What makes a slice small enough?

A good slice typically:

1. **Clearly contributes to a user goal** or reduces an uncertainty/risk needed for value.
2. **Has explicit scope and boundaries:** which users, states, data types, or rules are included.
3. **Has observable behavior:** supports designing AC and verification evidence.
4. **Can finish at full quality standards:** without lowering DoD or dropping safety controls.
5. **Is independent enough to select and forecast:** dependencies are managed, not waiting for the whole large feature to verify.
6. **Is meaningful for feedback:** from users, stakeholders, or appropriate technical checks.

A slice does not have to generate revenue by itself or launch immediately to all customers. It can be finished and checked in an appropriate environment, released behind a feature flag, or shown to a pilot group; **clearly state its limits** so a test build is not mistaken for full production capability.

## 6. Common splitting techniques

No single formula fits every item. Choose a splitting dimension anchored in **behavior, value, and risk**, avoiding arbitrary splits purely along technical component names.

### 6.1. Split by steps in the user journey

Original item: “Manage the full course registration lifecycle.”

Can be separated into:

1. Learner views course details and registration eligibility.
2. Learner enrolls in an open free course when eligible.
3. Learner views enrollment status.
4. Learner cancels enrollment within permitted rules.
5. Learner pays for a paid course and receives valid access.

Not every step is independent or equal in priority. The team should pick **one complete small flow** as the first slice, then expand based on evidence.

### 6.2. Split by business rules

Original item: “Apply all discount policies at course checkout.”

Can start with a clear, useful rule and expand:

| Slice | Supported Rule | Note |
|---|---|---|
| 1 | One valid promo code on an eligible course | Must never miscalculate totals or bypass security |
| 2 | Expired and ineligible codes | Clarify rejection behavior and user message |
| 3 | Usage count limits | Requires concurrency handling and data correctness |
| 4 | Combining multiple promotions | Clarify stacking order and conflict rules |

A simple initial slice must still be **correct within its declared scope**. Do not allow wrong pricing on excluded cases just to claim the first part shipped.

### 6.3. Split by data type or user segment

For example, search supports courses, instructors, and articles. The first slice can let users search **courses** with real data and clear criteria, then add **instructors** and **articles**.

Or an internal report initially serves one authorized role before expanding to other roles. In all cases, authorization rules on existing data must hold; never use segment splitting as an excuse to neglect privacy for other groups.

### 6.4. Split by scenario complexity

For example, an appointment scheduling feature:

- First slice: book an open slot under agreed timezone and rules.
- Next slice: reschedule within permitted rules.
- Subsequent slice: handle conflicts and waitlists.
- Later slice: recurring bookings or external calendar sync.

However, **essential failure cases** should not be pushed entirely into later slices. Even in the first slice, prevent invalid double-booking when concurrent users exist, handle bad requests, and enforce access control.

### 6.5. Split by channel or device

A product may start with a supported web flow before expanding to mobile web or native apps if appropriate. Once a channel is declared supported, applicable quality and accessibility levels must be maintained. Never call a web-only UI sufficient if the product contractually requires multi-channel support from day one.

### 6.6. Split by simple behavior then expand

For example, learning analytics:

1. Learner sees count of completed lessons in a course.
2. Learner sees weekly progress.
3. Learner filters by time period.
4. Learner sees advanced analytics or study suggestions.

Splitting does not mean building a “fake” first version displaying arbitrary numbers. Every slice must compute accurately for the **scope it supports**.

### 6.7. Split to validate a risky hypothesis

If an item is big because the team does not know whether a recommendation algorithm is accurate enough or a partner integration is feasible, run a **timeboxed spike** or **small experiment** before committing to full implementation.

Example:

> Within at most two days, test in sandbox whether the partner API provides required transaction statuses; document capabilities, limits, risks, and next decision.

**A spike is learning work**, not automatically a finished product Increment in Scrum. Its output should be concrete evidence and a decision, after which the team selects a product slice that can reach DoD. If spike results are unreliable, state that plainly rather than using a mocked prototype to promise integration certainty.

### 6.8. When splitting breaks integrity

Stop if a split causes:

- One part to corrupt data or break consistency.
- Users to enter an incomplete flow and mistakenly think they succeeded.
- Testing or security to become “do later” with no minimal protection.
- Partial release to violate contracts or regulations.
- Dependency overhead to outweigh early feedback benefits.

Change the split dimension, use feature flags or suitable test environments, add guardrails, and stay transparent about verified capabilities. **Smaller is only better when it remains accurate, safe, and useful for decisions.**

## 7. Using INVEST as guiding questions, not rigid laws

**INVEST** is a practical set of criteria for reviewing user story quality:

| Letter | Meaning | Refinement Question |
|---|---|---|
| **I — Independent** | Relatively independent | Can the story be finished and verified without waiting for the entire epic? |
| **N — Negotiable** | Negotiable | Does the story express a need, or did it lock down an unnecessary technical solution? |
| **V — Valuable** | Valuable | Does this behavior help users/stakeholders or reduce a necessary risk? |
| **E — Estimable** | Reasonably estimable | Do Developers understand scope, dependencies, and uncertainty well enough to judge size? |
| **S — Small** | Small enough | Can the team complete this within the selection window while keeping quality? |
| **T — Testable** | Verifiable | Are there clear AC and ways to observe pass/fail behavior? |

INVEST is a **heuristic**, not an “Agile compliance certificate.” A story may legitimately depend on a migration, an architectural risk, or a legal decision. The job is to **surface and manage dependencies**, not artificially chop stories just to check off all six letters.

For example, “save favorite courses” is valuable and testable; yet if accounts or user storage do not exist yet, its independence and size must be re-evaluated. The team can build a minimal account slice first or prioritize another more valuable capability.

### 7.1. Size and estimation are discussion tools

Overly large items usually hide unknowns. Developers can use relative sizing, t-shirt sizing, probabilities, or another forecasting method to discuss size and risk. **Story points are not absolute time units, do not measure value, and are unsuitable for comparing individual productivity or different teams.**

Separate three questions:

1. **Is it valuable?** The Product Owner and stakeholders weigh impact and goals.
2. **Is it clear and small enough?** Developers and relevant peers check scope, dependencies, and feasibility.
3. **When should we pick it?** Consider current goals, backlog order, capacity, quality, and risks.

Estimates can change as new facts emerge. That does not automatically mean the team failed earlier; refinement is the very process of reducing uncertainty before committing.

## 8. End-to-end example: from large epic to selected slices

> **Hypothetical scenario:** Items and figures below are for learning only. They are not a real product's backlog or outcomes.

An online learning platform wants learners to self-register and start courses, reducing support inquiries.

### 8.1. Initial requirement is not ready for selection

**Epic:** “Build complete course registration system.”

In early conversation, everyone assumes different things:

- The Product Owner wants fewer manual steps for learners.
- A Developer thinks a full payment gateway integration must be built.
- QA expects all refund states to be handled.
- Support staff want users to clearly see why an order was rejected.
- Operations worries about granting access before payment settles.

Keeping this as one story and asking to “estimate it for the Sprint” leaves uncertainty across **scope**, **business rules**, and **integration**. Clarifying goals, splitting slices, surfacing risks, and prioritizing is far more effective.

### 8.2. Clarifying the user and desired outcome

The team aligns on:

> **Product goal for this improvement phase:** Eligible learners can smoothly self-register and begin courses with clear statuses, proper authorization, and fewer support requests.

Signals to observe post-release:

- Rate of users completing registration and entering the first lesson themselves.
- Time from starting registration to receiving valid access.
- Rate of support tickets due to unclear status.
- Guardrails on unauthorized access, duplicate transactions, and provisioning errors.

These signals are **outcomes and quality indicators to observe**, not promises that every slice will instantly lift numbers.

### 8.3. Splitting the epic into concrete capabilities

| Illustrative ID | Smaller Item | Declared Scope | Verifiable Evidence |
|---|---|---|---|
| **REG-01** | Enroll in free course | Logged-in learner, open course accepting enrollment | Enrollment succeeds, access granted to right course, no duplicates |
| **REG-02** | Handle ineligible cases | Closed course, unauthorized account, or invalid input | System rejects cleanly, clear message, no improper access |
| **REG-03** | Display enrollment status | Own account's orders/enrollments across agreed statuses | UI and API reflect true state; cannot read others' orders |
| **REG-04** | Pay with one supported method | One live payment flow meeting integration and compliance rules | Transaction status verified reliably, no premature access |
| **REG-05** | Handle incomplete/failed payments | Pending, failed, duplicate retries, dependency failures | No false success message; user sees clear next options |
| **REG-06** | Refunds/cancellations per policy | Permitted cases for a later phase | Data rules and post-refund access revocation verified |

This is **one proposed breakdown**, not a hardcoded build sequence. If the platform only sells paid courses, REG-01 may bring no target user value; the team should choose a different slice, such as a sandbox transaction or a safely verified limited payment flow.

### 8.4. Refining REG-01 enough to consider for selection

**User story REG-01**

> As a logged-in learner, I want to enroll in an open free course so that I can start learning immediately without contacting support.

**Slice boundary:** One open free course with no payment involved. Paid courses, approval queues, or complex seat caps become separate items if not needed in this slice.

**Illustrative AC:**

| ID | Expected Behavior |
|---|---|
| AC-01 | When an eligible learner enrolls in an open free course, the system creates an enrollment link for the exact account and course. |
| AC-02 | After successful enrollment, the learner sees the course in their course list and can open permitted content. |
| AC-03 | Duplicate enrollment requests do not create duplicate records corrupting data or access rights. |
| AC-04 | When a course is closed or the user is ineligible, the system rejects properly and grants no access. |
| AC-05 | Another account cannot call APIs to grant or alter enrollments illegitimately. |
| AC-06 | When the enrollment service fails, the UI never displays success without reliable confirmation and shows an appropriate message. |

**Dependencies:** Login accounts, course data, and consistent entitlement logic must exist. If missing, re-evaluate slice feasibility. A tiny enabling task may accompany the slice, or ordering may shift.

**Evidence:** Verify UI–API–data behavior, access control and idempotency tests, execution on agreed build/environment; post-release observe self-enrollment rate and real errors.

**DoD:** Apply product-wide quality standards, including integration, relevant testing, and security checks. **Passing AC alone does not guarantee DoD** if shared quality standards fail.

### 8.5. Assessing readiness without confusing it with priority

After refinement, the team sees:

| Item | Value / Urgency | Clarity & Ability to Finish | Illustrative Decision |
|---|---|---|---|
| REG-01 — Free course enrollment | High if many free courses exist | Relatively clear; verifiable end-to-end | Consider early if aligned with Product Goal |
| REG-02 — Ineligible cases | Critical for correctness and safety | Essential cases can travel with REG-01 | Keep mandatory guards in first slice, split advanced variants if sensible |
| REG-03 — View status | Helpful, cuts support questions | Needs status & data source alignment | Clarify further then pick by value |
| REG-04 — Payment | Potentially core value, even most urgent | Partner integration capabilities unknown | Prioritize integration risk check or limited transaction slice |
| REG-05/06 — Payment exceptions/refunds | Some mandatory correctness or legal cases | Many rules and dependencies | Separate essential guards from advanced cases; consult business & security |

Never drop critical payment safeguards just to defer exceptions. If a paid flow requires transaction verification and duplicate protection, those belong in the minimum baseline for the flow to work correctly.

### 8.6. Deciding what to select for the next Sprint

Suppose a Sprint Goal could be: **“Logged-in learners can self-enroll in eligible free courses and begin learning.”**

During Sprint Planning:

1. The Scrum Team collaborates to clarify **why the Sprint is valuable** and sets a fitting Sprint Goal.
2. Developers select needed Product Backlog Items considering capacity, Definition of Done, active work, and influencing factors.
3. Developers plan how to build a quality Increment; the Product Owner helps clarify priorities and negotiate scope when appropriate.
4. If unresolved dependencies prevent REG-01 from finishing, the team adjusts selection or resolves uncertainty first.

Sprint success is an **Increment genuinely meeting DoD and moving toward the Sprint Goal**. “Built 100% of UI and 80% of API” does not equal learners successfully enrolling.

### 8.7. Using feedback to decide the next slice

Once working software exists, the team might notice learners struggle to find the enroll button, or notifications lag despite successful enrollment. Fresh data might lead the team to fix the current flow before opening payments. Conversely, if free flows see few users and the business urgently needs paid courses, the Product Owner can reorder the backlog.

**Refinement and selection are not once-a-quarter decisions.** They update as product evidence, shifting needs, or new risks emerge.

## 9. Using story mapping to see the full journey before slicing

**User story mapping** arranges user needs or activities chronologically across a journey, then places variations or detailed items beneath them to identify sensible release slices.

A simple text map:

~~~text
JOURNEY:         Find Course    Pick Course     Enroll             Start Learning
                     |              |              |                     |
First slice:     View details -> Free course -> Valid enrollment -> Open first lesson
                     |              |              |                     |
Expand:          Adv filters  -> Paid course -> Checkout         -> Manage access
                     |              |              |                     |
Add:             Suggestions  -> Promo codes -> Refunds          -> Track progress
~~~

Note that the map does not mean skipping error handling or minimum security in the “First slice” row. Mandatory conditions for the initial flow to be safe and accurate must be built into that slice.

### 9.1. When is story mapping useful?

- An epic spans many journey steps and groups disagree on scope.
- There are too many disconnected backlog items hard to tie back to user needs.
- You need a **verifiable first release** while still seeing the expansion path.
- Hidden dependencies make a seemingly logical delivery sequence unable to produce a working flow.

A story map is a discussion tool; it does not automatically yield independent items or the right priority order. Technical, value, and quality checks are still required.

## 10. Clarify uncertainty and dependencies before estimating

An item can take long because there is lots of work, or because the team **does not know what it needs to build**. Both cases require different handling.

### 10.1. Classifying uncertainty

| Uncertainty Type | Symptom | Appropriate Reduction Step |
|---|---|---|
| **Demand** | Unclear if users want the feature or if the real issue lies elsewhere | Interviews, task observation, prototype, or value test |
| **Business** | Stakeholders disagree on states, permissions, pricing, or edge cases | Discuss business examples, agree on AC and rules |
| **Technical** | Unsure if APIs, performance, architecture, or libraries suffice | Timeboxed spike, proof of concept, targeted benchmarks |
| **Data** | Unsure about quality, sources, migration, or consistency | Inspect representative samples, trace sources, controlled test migration |
| **External dependency** | Partner, other team, access, legal, or environment not ready | Identify contacts, prerequisites, decision dates, and fallbacks |
| **Release / ops** | Unclear monitoring, rollback, permissions, or incident process | Clarify DoD, rehearse in suitable environment, test deployment |

### 10.2. When to run a spike?

A spike helps when a question **cannot be reasonably answered through conversation or existing documentation**, and the answer strongly impacts selection or estimates.

Example:

> Within a fixed timebox, test connecting to the sandbox payment API to determine callback states, idempotency behavior, and environment limits. Expected outputs: documented test results, list of limits, risks, and proposed implementation slice.

The result might be **“insufficient data”** if the test environment is unrepresentative. That is still useful if the team learns what is missing and how to decide next.

Do not turn every vague item into a standalone spike. Many unknowns clear up quickly by asking the right person or observing one user session.

### 10.3. Do not use splitting to hide dependencies

Suppose the “Paid” screen requires confirmation from a payment gateway. A frontend ticket could finish displaying a mocked state, yet if the Product Owner or team reports that as a finished payment capability, reporting becomes misleading.

A prototype can test layout; mark it explicitly as **display evidence**, not a complete payment Increment. If the Sprint Goal is delivering a working payment flow, ensure real transaction confirmation and required safeguards are integrated.

## 11. Criteria to weigh before selecting an item

There is no universal official “Ready checklist” for every Agile team. Below are **questions supporting discussion**, not a mandatory approval gate.

| Question Area | Self-Check |
|---|---|
| Value | Is the item clearly linked to the Product Goal, need, or priority risk? |
| User & context | Do we know who uses it, under what conditions, and the desired outcome? |
| Scope | Is it clear what is in, what is deferred, and whether that boundary makes sense? |
| Behavior | Are examples/AC clear enough for stakeholders to agree on right vs. wrong? |
| Quality | Can it meet DoD and applicable safety, security, and accessibility standards? |
| Dependencies | Have blocking dependencies been surfaced with a handling plan? |
| Size | Can Developers reasonably judge size and expect to finish in the selection window? |
| Verification | Is there a way to test the Increment and gather appropriate feedback? |
| Decision authority | Do we know who clarifies business rules, orders priority, and picks technical design? |
| Active work | Will pulling this item worsen WIP and delay nearly finished items? |

If information is missing, the team can **clarify further, split smaller, choose an experiment, or reorder**. Neither force every item to be 100% written before talking, nor pull large vague items into execution just because “it's next in line.”

### 11.1. A concise working agreement

~~~text
BEFORE SELECTING:
  - Understand the user and expected value.
  - Have consistent scope and key behavioral examples.
  - Know risks, dependencies, and open decisions.
  - Developers judge the slice can finish meeting DoD.
  - Have ways to verify and gather feedback.

IF NOT YET READY:
  - Clarify / split / test uncertainty / reorder.

DURING EXECUTION:
  - Make newly learned facts transparent.
  - Adapt plan and scope within proper authority.
  - Never arbitrarily lower Definition of Done.
~~~

This is merely a sample team policy. Scrum prescribes no mandatory Definition of Ready; any agreement should be revisited if it slows down completion rather than helping.

## 12. Prioritizing clarified items by value, risk, and ability to finish

Clarity enables better choices; it **does not dictate priority automatically**. Once options are understood, the Product Owner and stakeholders weigh specific factors.

| Factor | Question | Example |
|---|---|---|
| User value | Who benefits and how severe is their current hurdle? | Does a login bug affect many learners? |
| Product goal | How does the item advance current goals? | Fix activation flow ahead of secondary polish |
| Urgency / Cost of Delay | What happens if postponed? | Compliance cutoff, active user-impacting incident |
| Risk reduction / info gain | Which major hypothesis does this test? | Sandbox integration before committing full checkout |
| Size & early delivery | Can a valuable slice finish within current capacity? | Complete enrollment flow instead of disconnected UI pieces |
| Dependencies | Does it unlock other critical work? | Permission rules needed before automated provisioning |
| Quality & obligations | Are there mandatory defects or requirements? | Patch authorization bug ahead of cosmetic tweaks |

Methods like **MoSCoW**, value/effort comparison, or Cost of Delay models can be used if helpful. Scores still encode assumptions and false precision; never treat them as formulas replacing judgment and accountability.

### 12.1. Example of a simple decision table

| Item | Expected Value | Main Uncertainty | Reasonable Approach |
|---|---|---|---|
| Fix missing access after payment bug | Very high, hits core usability | Integration root cause | Prioritize investigation and fix by severity |
| End-to-end free course enrollment | High if sufficient users exist | Low/medium when dependencies ready | Pick small slice to ship and gather feedback |
| Checkout with new provider | High, yet high integration risk | API and regulatory conditions | Clarify/approve and validate risks before broad rollout |
| Change course card color | Low or unclear | Likely very easy | Keep in backlog, do not pull just because it is “easy” |

**The table illustrates discussion logic**, not a universal ranking for every product. For a paid-only platform, priorities look very different. Always return to the specific product's needs and constraints.

## 13. How Scrum and Kanban select items

### 13.1. In Scrum Sprint Planning

Sprint Planning addresses three topics:

1. **Why is this Sprint valuable?** The Product Owner proposes how the product could increase value; the Scrum Team collaborates to define a Sprint Goal.
2. **What can be Done this Sprint?** Through discussion with the Product Owner, Developers select Product Backlog Items for the Sprint; selection reflects capacity, past performance, DoD, and current understanding.
3. **How will the chosen work get done?** Developers plan to create an Increment meeting DoD; plan details can adapt as more is learned.

Backlog refinement equips near-term items with enough clarity for that conversation; it **does not replace planning and negotiation during Sprint Planning**.

If Developers discover an item thought small is actually too large, they can renegotiate scope with the Product Owner while keeping the Sprint Goal and quality intact. **The Sprint Goal is the focal point**, not a vow to force every task of the initial plan through at any cost.

### 13.2. In Kanban, pull by policy and capacity

A team maintaining a continuous service may not use Sprints. They clearly define **workflow**, pull policies from queues, and WIP limits.

Example:

~~~text
Request Recorded
        |
        v
Needs Clarification / Split
        |
        v
Eligible for Consideration
        |
    Select by goal,
    risk, policy
        |
        v
In Progress  --(WIP limited)-->
        |
        v
Verify / Meets Completion Policy
~~~

If WIP is full, the sensible move may be **helping finish or unblock** active items even if clearly defined requests wait in the queue. Metrics such as **work item age, cycle time, throughput, and WIP** surface waiting and improve predictability.

Faster completion alone does not prove users receive greater value. Teams still need to tie pull policies to service goals, quality levels, and real feedback.

### 13.3. XP helps small slices finish safely

A cleanly split backlog still stalls if integration takes weeks or regression testing is sluggish. XP-aligned practices such as **continuous integration, targeted automated testing, TDD when appropriate, refactoring, pair programming when needed, and small releases** lower the cost of producing Increments.

For example, a discounted-price calculation slice needs unit tests for rules, integration tests for order data, and transaction case checks. If each slice breaks earlier parts, the team is not genuinely delivering sustainable increments.

## 14. Measuring whether refinement and splitting improve delivery

Do not judge refinement solely by **meeting hours**, **new user story counts**, or **% of tickets with all fields filled**. Its purpose is helping the team make smarter work choices and complete value flow with less waiting and rework.

| Signal | What It May Indicate | Limitations to Remember |
|---|---|---|
| **Work item age** | Which active items have lingered too long and need help or re-splitting? | Must distinguish work types and start points |
| **Cycle time** | Once started, how long until an item reaches completion? | One small item does not equal another in value |
| **WIP** | Are too many items started without finishing? | Low WIP does not automatically prove quality or value |
| **Throughput** | How many items complete in a period? | Artificial ticket splitting inflates throughput without adding value |
| **Blocked work** | Which dependencies routinely go unclarified before selection? | Look for root causes; never punish/reward by blocker counts |
| **Rework from misunderstood requirements** | Were AC, business examples, or pre-work chats clear enough? | Not every change from new learning is waste |
| **Increments meeting DoD** | Which product capabilities genuinely finished? | Still needs user feedback to assess value |
| **Time to useful feedback** | Are we getting insights to adjust priorities earlier? | Feedback must be reliable and goal-relevant |

For instance, if items repeatedly pile up in “Integration Testing,” the team may need earlier end-to-end slicing or better test environments. If many items block on missing business decisions, invite business experts earlier into refinement.

**Do not make “smaller stories at all costs” a goal.** Rewarding item counts encourages breaking work into dozens of non-independent pieces. Evaluate the speed and reliability of delivering **meaningful capabilities**.

## 15. Common pitfalls and how to address them

### Pitfall 1: Picking by ease instead of value

Changing a button color is crystal clear while an authorization bug is complex. The team pulls the easy item to log more Done tickets.

**How to handle:** Check the Product Goal, user impact, risks, and obligations first. Clarity and small size help execution, not priority ordering by themselves.

### Pitfall 2: Calling an epic a user story because it fits the template

“As a customer, I want to manage all transactions to complete my buying journey” can still hide dozens of rules and systems.

**How to handle:** Pinpoint concrete behaviors and scenarios; split into verifiable slices.

### Pitfall 3: Splitting into frontend, backend, database and calling them independent stories

Technical tasks are necessary, yet often deliver no standalone user capability upon completion.

**How to handle:** Keep technical tasks inside a functional slice; ensure the final Increment integrates cleanly.

### Pitfall 4: Pushing all error cases to next Sprint

The first slice “finishes” yet grants wrong course access or processes duplicate charges.

**How to handle:** Keep essential error cases and mandatory safeguards inside the current slice; defer only non-essential variants within declared scope.

### Pitfall 5: Forcing estimates without information

The team is pressured for an exact number on an untested integration with an unknown partner API.

**How to handle:** Surface the uncertainty, clarify dependencies, or run a timeboxed test before forecasting.

### Pitfall 6: Turning Definition of Ready into a bureaucratic gate

An item needs sign-offs across multiple departments even when experts are available to collaborate directly.

**How to handle:** Treat checklists as collaboration agreements; adjust policies based on risk, authority, and real effectiveness. Scrum prescribes no formal Definition of Ready.

### Pitfall 7: Over-refining distant uncertain work

The team writes detailed AC and test cases for every future roadmap feature, only to delete them when priorities shift.

**How to handle:** Refine by proximity, risk, and uncertainty. Keep distant items directional.

### Pitfall 8: Confusing AC with DoD

A story meets business behavior yet lacks integration, security checks, or general quality standards.

**How to handle:** Keep AC for item-specific behavior and DoD for Increment-wide quality; only recognize Done when applicable standards pass.

### Pitfall 9: Assuming “already split” means dependencies are solved

A chain of small tickets can still stall because all of them wait on one partner API.

**How to handle:** Trace the path from request to Increment, identify blockers, owners, and dependency verification steps.

### Pitfall 10: Turning backlog refinement into task assignment

A manager assigns individual tasks before Developers jointly discuss how to create the Increment.

**How to handle:** In Scrum, keep Product Owner accountable for ordering and Developers accountable for sizing and execution planning; refinement builds product and work understanding rather than replacing Developer self-management.

### Pitfall 11: Failing to update the backlog after new insights

Users revealed different needs, yet the team builds the original list simply because it was already broken down.

**How to handle:** Treat the backlog as an evolving list; adjust order, descriptions, or stop items when evidence points to higher-value paths.

### Pitfall 12: Using ticket count as a productivity target

A team splits work into 40 tiny tickets to boost Done counts, creating handoffs and obscuring end-to-end flow.

**How to handle:** Look at Increments, time to feedback, quality, and achieved value; use flow metrics to improve the system, not rank individuals.

## 16. Practical workflow for a refinement session

Here is an **illustrative 50–60 minute agenda** for an item likely to be selected soon. Adjust for complexity and team practices; Scrum requires neither this specific meeting nor this duration.

| Duration | Activity | Expected Result |
|---|---|---|
| 0–10 min | Recap user, problem, goal, and current evidence | Team understands why the item matters |
| 10–20 min | Clarify rules, behavioral examples, essential exceptions | Unclear questions surfaced and recorded |
| 20–35 min | Story mapping or slicing by value/risk | Several small options with clear boundaries |
| 35–45 min | Review AC, DoD, dependencies, verification plan | Clarity on what can finish and remaining risks |
| 45–55 min | Developers size; Product Owner discusses value & order | Grounded selection basis, no forced fake estimates |
| 55–60 min | Record decisions, question owners, and review date | Backlog updated, next steps clear |

Never end a refinement session merely saying “needs more info” without knowing **what info, who can provide it, and when it is needed for a decision**.

### 16.1. Refined item template

~~~text
ID / TITLE:
USER / PROBLEM:
EXPECTED VALUE / GOAL LINK:

SLICE SCOPE:
  Included:
  Excluded:

EXAMPLES / ACCEPTANCE CRITERIA:
  AC-01:
  AC-02:
  AC-03:

QUALITY / CONSTRAINTS:
  Applicable DoD:
  Security / privacy / accessibility / performance:

DEPENDENCIES:
  Known:
  Unknown:
  Owner to clarify:

NEEDED EVIDENCE:
  Tests / environment / feedback:

SIZE / UNCERTAINTY:
  Developers' assessment:
  Risks & assumptions:

DECISION:
  Refine further / split / select / defer:
  Rationale:
  Review date:
~~~

This template is not a mandatory Scrum artifact. Teams should keep only fields that genuinely cut misunderstandings and aid decisions, linking to existing tool details rather than duplicating data.

## 17. Applied exercises

### Exercise A — Spotting an under-clarified item

Backlog item: **“Improve course search, high priority, 8 story points, do next Sprint.”**

List:

1. At least five clarifying questions needed before Developers can forecast completion.
2. A more concrete user goal.
3. Two verifiable slices.
4. One quality condition or risk that must not be skipped.

<details>
<summary>Suggested answer</summary>

Ask what course types users search for, current pain points, keyword vs. filter search, which data and access permissions may be shown, how relevance is defined, empty-result behavior, data sources, and acceptable latency. A clearer goal could be “learners find courses matching their desired topic with fewer retries.” Two slices: search by course title on real data; filter results by one valuable topic group. Ensure private courses are never leaked across permissions; test behavior and integration quality. An 8-point estimate lacks basis without scope clarity.

</details>

### Exercise B — Horizontal or vertical split?

A team proposes three user stories:

- “Build checkout frontend.”
- “Build checkout backend.”
- “Create checkout database tables.”

**Task:** Explain the drawbacks of treating these as three independent stories. Propose one small vertical slice and three key acceptance criteria.

<details>
<summary>Suggested answer</summary>

All three tasks are needed yet produce no usable checkout flow alone. A vertical slice could be a test checkout transaction in sandbox with one method, saving reliable status and showing accurate results. Criteria: success is marked only after authoritative confirmation; failed/pending transactions never grant false learning access; repeated clicks or callbacks do not cause duplicate processing; sensitive info is protected per policy. Clearly note sandbox only verifies integration, not live transaction readiness.

</details>

### Exercise C — High priority yet not ready

A partner integration feature has huge business impact. The team lacks sandbox credentials, does not know how the partner sends events, and lacks confirmed transaction rules. A stakeholder demands putting the whole feature into the Sprint as “priority number one.”

**Task:** Propose a responsible alternative action and conditions for selecting an actual implementation slice.

<details>
<summary>Suggested answer</summary>

The team can prioritize clarifying credentials, partner contacts, security requirements, and a timeboxed spike checking APIs/callbacks. The Product Owner keeps urgency high in the backlog without forcing Developers to pretend uncertainty vanished. Once integration states and limits are clear, split one verifiable transaction flow with AC, DoD, error paths, and mandatory risks. If legal or partner constraints remain missing, state conditional forecasts and dependencies instead of making a baseless commitment.

</details>

### Exercise D — Reading Done status in Kanban

A board shows eight items “In Progress,” three “Awaiting Testing,” and zero items Done this week. Meanwhile, five new requests have crystal-clear AC.

**Task:** Would you pull the five new items immediately? Propose two policy changes and two metrics to watch.

<details>
<summary>Suggested answer</summary>

Do not blindly pull all five while WIP is high. Prioritize helping finish items in testing, set or tighten appropriate WIP limits, surface blocked items and wait reasons, and align on Done exit criteria. Track work item age, cycle time, and WIP to evaluate changes. If a critical incident demands immediate handling, use an explicit expedite policy and inspect its impact on active work.

</details>

### Exercise E — Rewriting untestable AC

Story: “As a learner, I want fast and friendly registration results.”

Current AC: “Page looks nice, runs fast, zero bugs.”

**Task:** Rewrite three observable AC and state what info must be added before measuring performance.

<details>
<summary>Suggested answer</summary>

Example: on valid registration, the user sees accurate enrollment status and the course appears in their learning list; on a closed course, the system rejects clearly and grants no access; on service failure, the UI never fakes success and offers retry. For performance, define thresholds, measurement method, load levels, data, and environment before confirming “fast.” Replace “looks nice” with design/usability criteria or appropriate user evaluation results instead of subjective judgment.

</details>

### Exercise F — New findings change backlog order

The team thoroughly refined “Registration tutorial video” without starting it yet. Learner testing shows the biggest blocker is expired email verification links with no way to request a resend.

**Task:** Should they pick the video just because refinement is done? Propose the next selection and how to verify it.

<details>
<summary>Suggested answer</summary>

Do not select it just for sunk refinement effort. The Product Owner can move expired-link handling ahead based on user impact, define a slice allowing safe link resends, write AC for expired status, resend rate limits, and preventing account leakage. Developers inspect completion feasibility under DoD and email dependencies. Post-release, track self-verification success rates and related errors, and assess whether the video is still needed.

</details>

## 18. Self-assessment checklist before selecting work

For a backlog item likely to be selected soon, the team can jointly check:

1. Which problem or product goal does the item serve, and is there initial evidence?
2. Who is the user or beneficiary? What task do they need to complete?
3. Is slice scope clear, with deferred parts transparently noted?
4. Can it be split further while preserving accurate, safe, verifiable behavior?
5. Have key success, failure, and constraint cases been discussed?
6. Are there observable acceptance criteria and appropriate verification methods?
7. Does the team understand the boundary between item-specific AC and shared DoD?
8. Are there technical, data, partner, or decision dependencies that could block work?
9. If risk is high, what is the smallest experiment or spike to reduce uncertainty?
10. Do Developers understand enough to judge size and ability to finish?
11. Is the item prioritized for value and risk, or merely because it's easy or heavily documented?
12. If using Scrum, how does the item support a proposed Sprint Goal?
13. If using Kanban, do pull policies and current WIP limits permit starting?
14. Once the Increment is inspected, what feedback could lead to Product Backlog changes?
15. If not clear enough, are there a specific owner and time to resolve missing details?

Perfect answers to every item are not required before every minor change. The goal is **seeing the truth about needs, scope, finishability, and uncertainty** to select work responsibly.

## 19. Key takeaways

- **Refinement is continuous clarification and splitting**, focused on likely selections proportional to uncertainty and risk. No need to specify the entire backlog upfront.
- **Priority, readiness, and selection are three distinct decisions.** A high-value item may need risk verification first; a crystal-clear item may not belong at the front of the line.
- **Vertical slicing enables working Increments.** Never equate isolated frontend, backend, and database tasks with completed user capabilities.
- **Acceptance criteria and DoD complement each other.** Even small slices must uphold correct behavior, data integrity, and mandatory quality.
- **Sizing and estimates must rest on real understanding.** When unclear, ask questions, run a timeboxed spike, or re-split; avoid false-precision forecasts.
- **In Scrum**, the Product Owner owns backlog ordering, while Developers size and select fitting work in Sprint Planning; refinement is neither a mandatory event nor an official Definition of Ready gate.
- **In Kanban**, pull criteria, WIP limits, and completion policies keep flow moving toward value; do not pull extra work merely because a backlog item was refined.
- **Deliver small parts to learn early.** After each Increment, fresh feedback can reshape order, descriptions, or implementation plans.

Before moving a backlog item into “In Progress,” ask: **“Do we clearly understand who needs what and why? What is the smallest part we can finish to standard? What remains unknown? What evidence will guide our next decision?”** Properly clarified items help teams avoid illusionary progress and deliver user value sooner.

## Guiding references

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html): Product Backlog refinement, Product Owner and Developers accountabilities, Sprint Planning, Sprint Goal, and Definition of Done.
- [Manifesto for Agile Software Development — Principles](https://agilemanifesto.org/principles.html): frequent delivery of working software, responding to change, and collaboration.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/): workflow definitions, WIP, policies, and flow metrics.
- [Agile Alliance — Glossary](https://agilealliance.org/agile101/agile-glossary/): user stories, backlog refinement, INVEST, and supporting practices.

# ATDD and Agreeing on Acceptance Criteria Before Implementation

## 1. What Problem Does ATDD Solve in Software Development?

A team developing an online learning platform receives a user story: "As a learner, I want to enroll in a course so I can start learning right away." The Product Owner assumes "enrollment succeeded" means an eligible learner is granted course access; the programmer thinks the API just needs to save a record; the tester expects every course to go through an approval step. If these three do not talk before implementation, each may execute accurately under their own interpretation while **the shared product gets the business logic wrong**.

**Acceptance Test-Driven Development (ATDD)** is a collaborative approach where stakeholders **agree on concrete examples of acceptable behavior before implementation**, then use them to guide development and verify outcomes. Examples can become automated acceptance tests or be verified through suitable means. ATDD is not merely "QA writing tests earlier," but a process for forming **shared understanding** across business, development, and testing.

ATDD supports the aims of Agile Development: describing needs via user stories, refining the Product Backlog, building software incrementally, receiving early feedback, and improving. It is especially useful when:

- A business phrase has multiple interpretations, such as "enrolled," "eligible," or "lesson completed."
- Errors in authorization, data, or payment rules carry heavy impact.
- Multiple people work on different parts of one user journey.
- The team frequently discovers missing requirements or faces heavy rework after demos.
- An item needs clear evidence of completion rather than "looks like it runs."

> **Core principle:** Before building a solution, jointly answer **"Which examples prove this behavior meets the need?"**. Tests then turn shared understanding into repeatable feedback.

A story that passes ATDD can still fail to create expected value: acceptance criteria prove **conformity to agreed behavior**, not that **the product hypothesis was right**. The team still needs to observe users and measure outcomes after delivery.

## 2. Distinguishing Acceptance Criteria, Acceptance Tests, and Business Outcomes

The following terms are often used interchangeably even though they answer different questions.

| Concept | Primary Question | Example on Learning Platform |
| --- | --- | --- |
| **Need / user story** | Who needs what capability and why? | Learner wants to enroll in a free course to begin learning |
| **Business rule** | Under what conditions must the system act how? | Approval-required courses do not grant access prior to approval |
| **Acceptance criteria** | What conditions mark a specific story as meeting requirements? | Valid enrollment creates exactly one active registration, no duplicates |
| **Acceptance example / test** | With concrete data and action, what is the expected outcome? | When a learner resends the request, the system still holds one active registration |
| **Definition of Done (DoD)** | What shared quality standard must the Increment reach? | Integrated, appropriately tested, data protected, no blocking defects |
| **Product outcome** | Did users actually achieve the desired benefit? | More eligible learners successfully enroll and open the first lesson |
| **Release decision** | Should the Increment be exposed to which user group and when? | Enable feature for one course group after operational conditions pass |

**Acceptance criteria do not replace DoD.** A story can satisfy the "no duplicate enrollment" rule yet fail mandatory authorization or integration checks, meaning it still fails the shared completion standard. Conversely, a green pipeline does not prove business requirements were stated accurately in the first place.

### "Acceptance" in ATDD Does Not Mean an End-of-Project Sign-Off Meeting

ATDD targets **criteria agreed upfront** and checked continuously during work. An organization may still require User Acceptance Testing (UAT), legal reviews, or contractual operational approvals; those activities are not automatically replaced by ATDD. What matters is avoiding waiting until UAT to discover for the first time that everyone interpreted behavior differently.

### Level of Specificity Makes the Difference

- Vague: "Learner enrolls successfully."
- Better: "Eligible learner can enroll in an open course."
- Verifiable: "For an open free course requiring no approval, when a logged-in learner with no active registration confirms enrollment, the system creates exactly one active registration and grants lesson access per policy."

The third level specifies **initial conditions, action, and observable outcomes**. From there, the team can ask about boundary cases before writing code.

## 3. ATDD Is a Collaborative Activity, Not QA's Sole Responsibility

A common practical technique is the **Three Amigos** conversation—three perspectives that need to appear, not necessarily strictly three individuals:

1. **Business/product perspective:** user problem, desired value, rules, exceptions, and priorities.
2. **Development perspective:** feasibility, design, data, related systems, dependencies, and technical risks.
3. **Testing/quality perspective:** ways the system can fail, boundary data, observability of outcomes, and required evidence.

| Perspective | Typical Questions | Contribution to ATDD |
| --- | --- | --- |
| **Product Owner / business representative** | "When is the learner truly granted access?" | Confirms rules, value, scenarios, and out-of-scope decisions |
| **Developers** | "What if two requests arrive at the same time?" | Exposes dependencies, testable design, suggests slices |
| **Tester / quality-minded role** | "What if already enrolled, network drops, course closed, or unauthorized?" | Uncovers boundary cases and missed risks |

In Scrum, the Product Owner is accountable for effective Product Backlog management; Developers are accountable for creating an Increment meeting the Definition of Done. ATDD helps these roles **share the same target outcome**, without creating a new mandatory Scrum role or dumping all quality accountability onto testers.

### Business Representatives Must Hold Appropriate Decision Authority

If the question "does this course need approval?" sits unanswered for days, Developers may guess on their own or get blocked. The business representative must be ready to confirm rules within delegated authority, and have a fast channel to authoritative decision-makers for legal, financial, or product policy questions.

Do not turn Three Amigos into a forum where a senior title dictates answers while others merely listen. A tester's observation about an authorization flaw can outweigh a stakeholder's screen-layout preference.

### Do Not Wait for Scheduled Meetings When Urgent Questions Arise

Three Amigos is a **collaboration habit**, not a scheduled Scrum event. The team can hold a brief session while refining a story, chat immediately when new findings emerge, or bring an example back for confirmation. The goal is shortening the time between **a business question** and **an actionable decision**.

## 4. From User Story to Examples: A Practical ATDD Workflow

A pragmatic ATDD loop typically moves through these steps. Order can iterate as the team learns more; it is not a document frozen once upfront.

1. **Pick a small value slice near execution.** Identify user, problem, and goal; avoid starting with a huge epic.
2. **Explore rules and examples.** Three perspectives surface normal cases, boundary cases, discrepancies, and risks.
3. **Clarify scope boundaries.** What belongs in this story, what does not, and which systems are involved?
4. **Write acceptance criteria in shared language.** Describe observable outcomes without locking down classes, database tables, or UI technologies.
5. **Turn key examples into tests.** Automate at appropriate layers; for aspects requiring human observation, define purposeful manual verification.
6. **Observe failing tests before implementing behavior.** For automated tests written ahead, verify they fail because behavior is missing or wrong—not due to meaningless config errors.
7. **Build solutions in small slices, running tests repeatedly.** Pair with unit-level TDD where helpful; let the acceptance suite provide behavioral feedback.
8. **Check DoD and integrated Increment.** Verify shared quality, permissions, data, and needed operational conditions.
9. **Demonstrate/review with business.** Confirm examples truly reflect usage, not just green test suites.
10. **Release, observe, and learn when appropriate.** Use outcomes to update the Product Backlog and criteria for subsequent slices.

~~~mermaid
flowchart TD
    A["User story + user goal"] --> B["Three Amigos: explore rules, risks, and examples"]
    B --> C["Acceptance criteria + scope boundaries"]
    C --> D["Acceptance tests for key examples"]
    D --> E["Implement in slices + TDD when helpful"]
    E --> F["Automated and integration checks"]
    F --> G{"Meets acceptance criteria and DoD?"}
    G -->|"Not yet"| H["Clarify discrepancy, fix, and rerun"]
    H --> E
    G -->|"Met"| I["Usable Increment"]
    I --> J["User feedback, outcomes, and backlog"]
    J -. "New evidence" .-> B
~~~

**The most valuable output of discovery** is not necessarily a long Gherkin file. It might be the decision: "Approval-required courses are excluded from the first story because we will test automatic enrollment first," paired with open questions and clear criteria for the chosen slice.

## 5. Running Example: Enrolling in a Free Course

### 5.1. Context and Assumptions

Suppose the learning platform has two kinds of free courses:

- **No-approval course:** eligible learners enroll and immediately gain learning access.
- **Approval-required course:** learners submit a request, await a decision, and gain access only after valid approval.

Learners sign in with individual accounts; the system must protect personal data and never create duplicate active registrations for the same learner and course. These are **illustrative rules for the lesson**. In a real product, stakeholders must confirm enrollment policies, permission states, and rejected-request handling.

An initial epic might be "Manage study enrollment." The team splits it into valuable slices:

| Slice | User Behavior Delivered | What Is Not Built Yet in This Slice |
| --- | --- | --- |
| **Story A** | Enroll in an open free course requiring no approval | Approval-required courses, payments, advanced notifications |
| **Story B** | Submit request and view pending-approval status | Multi-level approval tools or advanced reporting |
| **Story C** | Authorized approver processes request; learner receives access after approval | Automating all exception policies |
| **Story D** | View enrollment history and clear statuses | Large-scale data analytics |

ATDD helps decide **which slice is understood well enough to execute**, avoiding lumping an entire epic into one hard-to-accept requirement. Interdependent slices must be planned so each Increment truly integrates and works within its chosen scope.

### 5.2. Selected User Story

> As a logged-in, eligible learner, I want to enroll in an open free course requiring no approval so I can access the first lesson immediately without asking support staff.

The near-term goal is the **enroll and open first lesson** flow with accurate status, not "build registration screen" or "create endpoint." Business confirms several conditions:

- The learner must have an authenticated identity.
- The course is open for enrollment and does not require approval.
- One learner has **at most one active registration** for the same course.
- Lesson access is granted according to confirmed registration status.
- Outsiders cannot enroll on behalf of someone else by tampering with an ID in the request.

The team has not yet decided whether emails are needed, how cancellation works, or course changes post-enrollment. These are recorded as **out of scope / pending clarification**, rather than silently assumed as new requirements.

## 6. Three Amigos Session: What to Ask Before Coding?

Suppose refinement focuses on Story A. Participants might start by walking through three examples: a new learner enrolling successfully, a learner resending due to slow network, and an unauthorized user trying to access the course.

| Discovery Question | Why Ask? | Illustrative Decision |
| --- | --- | --- |
| Does "open" mean before deadline, seats remaining, or both? | Easy to create mismatched UI vs. API rules | Course accepts enrollments when status is OPEN and existing constraints are valid |
| What if an already-enrolled learner submits again? | Retries or double-clicks create duplicates | Do not create a new active registration; return existing status |
| What if two requests arrive simultaneously? | Simple check-then-write suffers race conditions | Protect invariant at storage/transaction layer appropriately |
| Can someone enroll on behalf of another account via API? | Privilege escalation and data leak risk | Derive learner from authentication context; enforce server-side permissions |
| Which status grants permission to open the first lesson? | "Request submitted" easily mistaken for "accepted" | Only ACTIVE status grants access in this example |
| What if the course already closed enrollment? | Happy path is insufficient | Reject new request with appropriate response |
| What if persistence succeeded yet network response was lost? | Users will retry; idempotency needed | Repeated request must read existing outcome without creating a new record |
| What audit/trace info must the system store? | Supports investigation, operations, data obligations | Diagnostic signals without logging tokens or sensitive data |

### Distinguishing Three Types of Information

**Confirmed fact:** policy for no-approval free courses grants immediate learning access after valid enrollment.

**Hypothesis needing validation:** learners drop off because status messages are unclear.

**Engineering design decision needing Developer research:** which unique constraint, transaction, and retry mechanism prevents duplicates in the current architecture.

ATDD helps surface all three kinds of information, yet **never lets meetings replace technical verification or user research**.

## 7. How Are Good Examples Written?

An acceptance example should answer three observable questions:

1. **Given – initial condition:** what state is the system/user in?
2. **When – action or event:** what happens?
3. **Then – expected outcome:** what result can the user or system observe?

Gherkin is not mandatory; example tables or concrete prose also work well. **Gherkin** is useful when the team wants examples in shared language that can potentially connect to automated tests.

### 7.1. Gherkin for the Enrollment Flow

~~~gherkin
Feature: Enroll in a free course without approval
  As an eligible learner
  I want to enroll in an open course
  So that I can start learning under granted permissions

  Scenario: First-time enrollment succeeds
    Given the learner is logged in and eligible
    And the free course is open and does not require approval
    And the learner has no active registration for the course
    When the learner submits an enrollment request for the course
    Then the system holds exactly one active registration for the learner and course
    And the learner is granted learning access per policy
    And the displayed status is "Enrolled"

  Scenario: Resubmitting request when an active registration exists
    Given the learner already has an active registration for the course
    When the learner resubmits an enrollment request for the same course
    Then the system does not create an additional active registration
    And the outcome indicates the learner is already enrolled

  Scenario: Course has closed enrollment
    Given the learner is logged in and not enrolled in the course
    And the course no longer accepts enrollments
    When the learner submits an enrollment request
    Then the system does not create a new active registration
    And an appropriate rejection result is displayed

  Scenario: Cannot enroll on behalf of another account
    Given user A is logged in
    And user A is not permitted to manage registrations for user B
    When user A attempts to submit an enrollment request on behalf of user B
    Then the system rejects the unauthorized operation
    And no active registration is created for user B
~~~

These scenarios describe **verifiable behavior** without dictating endpoints, UI frameworks, or class names. Technical details needed for automated tests are determined when implementing the test suite at the right layer.

### 7.2. Avoid Over-Specifying Non-Business Details

Brittle example:

> "When clicking CSS selector .button-blue:nth-child(2), the React component calls setState three times and the database inserts into table enrollment_v2."

That example depends heavily on coding details. If the team refactors the UI or storage without changing user behavior, tests fail pointlessly.

Better example:

> "When an eligible learner confirms enrollment, the system creates a single active registration and enables opening lessons per policy."

In automated tests, selectors or concrete queries are sometimes necessary; **implementation details should live in test support layers**, not crowd out business language in acceptance criteria.

### 7.3. One Example Does Not Replace the Whole Specification

Gherkin illustrates key rules, yet cannot guarantee every edge case was considered. If study access expires, involves payments, or has prerequisites, stakeholders need additional examples. Having **a few purposefully chosen examples** beats hundreds of repetitive scenarios creating false completeness.

## 8. Using Example Tables to Surface Variants and Boundary Cases

When multiple conditions combine, decision tables help participants spot missing cases before coding.

### Illustrative Rule Table for No-Approval Course Enrollment

| Authenticated | Eligible | Course Open | Existing ACTIVE Registration | Expected Outcome |
| --- | --- | --- | --- | --- |
| No | — | Yes | No | Do not enroll; require authentication per policy |
| Yes | No | Yes | No | Reject for eligibility reason; grant no new access |
| Yes | Yes | No | No | Do not create new registration |
| Yes | Yes | Yes | No | Create exactly one active registration; grant access per policy |
| Yes | Yes | Yes | Yes | Do not create extra registration; return enrolled status |

**The "—" means the trailing condition does not affect that branch**, not that arbitrary inputs can skip security checks. Exact validation ordering and returned error details must obey policies preventing data leakage.

Such a table is useful because it raises questions:

- If a course closes after a learner enrolled, does **existing learning access** remain?
- If a learner becomes ineligible after turning ACTIVE, is access revoked?
- If the system receives two concurrent requests from the same learner, does the invariant still hold?
- If a request is PENDING, should resending return PENDING or create a new request?

Questions exceeding the current story's scope must be **clearly recorded and routed to decision-makers**, never silently assigned a default outcome.

### Scenario Outline Table Example to Reduce Duplication

~~~gherkin
Scenario Outline: Do not create new registration when enrollment conditions fail
  Given the learner is logged in with eligibility "<eligibility>"
  And the course has enrollment status "<course_status>"
  And the learner has no registration for the course
  When the learner requests enrollment
  Then the system does not create an active registration when conditions are invalid

  Examples:
    | eligibility  | course_status |
    | NOT_ELIGIBLE | OPEN          |
    | ELIGIBLE     | CLOSED        |
~~~

In a real project, expected outcomes can be written per row if rejection reasons and messages differ. Scenario Outline is not an end in itself; use it only when the table helps readers **see differences clearly** rather than obscuring meaning.

## 9. How Do We Know Acceptance Criteria Are "Good Enough" to Start?

No mandatory checklist fits every user story. Use quality questions during refinement:

| Criterion | Check Question |
| --- | --- |
| **Tied to value** | Do examples help confirm users achieve what they need? |
| **Concrete** | Can Given/When/Then or equivalent descriptions be understood without guessing? |
| **Observable** | Can outcomes be confirmed via UI, API, data, or valid traces? |
| **Bounded** | Is it clear what belongs to the story and what is not promised? |
| **Covers key risks** | Are success, failure, boundary data, permissions, and critical errors included? |
| **Not locked to implementation** | Will code refactoring or UI tweaks preserve the example's business meaning? |
| **Authorized confirmation** | Were business rules clarified by someone with authority, not invented by tests? |
| **Actionable** | Does the team know what to build, what needs a spike, or external dependencies? |
| **Aligned with DoD** | Is there no assumption that green acceptance tests allow skipping shared checks? |

If critical questions remain unanswered, keep the story in refinement or run a **timeboxed spike** to reduce uncertainty. Do not force distant future ideas to have complete tests before the Product Owner decides whether they are worth prioritizing.

### Distinguishing "Clear Enough" from "Zero Uncertainty"

Clear enough to start means **implementers understand scope and how to verify outcomes**, while major risks have been identified to an acceptable degree. During implementation, the team may still discover new facts and revisit business stakeholders.

ATDD does not require freezing requirements. On the contrary, it makes **changes in understanding explicit** through new examples or adjusted criteria.

## 10. Turning Examples into Valuable Automated Tests

An acceptance example is a **verifiable behavioral specification**. It does not have to execute at the UI layer to be valuable. Depending on architecture and risk, checks can run at service, API, integration, or end-to-end layers.

| Check Layer | Example for Enrollment Story | Advantage | Limitation |
| --- | --- | --- | --- |
| **Unit test / TDD** | Closed-course rule blocks enrollment; state transitions accurately | Very fast, guides step-by-step design | Does not prove API access or real transactions |
| **Service/component acceptance test** | Given concrete inputs/objects, service returns right business status | Fast feedback, close to business language | May use fakes, hiding infra mismatches |
| **API integration test** | Enrollment request creates one registration in DB and enforces permissions | Verifies real contracts and data | Environment setup takes time |
| **Contract test** | API consumers agree on ACTIVE/PENDING/REJECTED meanings | Reduces cross-team mismatches | Insufficient to verify entire user journey |
| **End-to-end UI test** | Learner enrolls and opens first lesson through UI | Verifies critical user path | Often slow and sensitive to UI changes |
| **Security/concurrency checks** | Cannot enroll for another account; concurrent requests create no duplicates | Protects critical invariants | Requires suitable data and environment |

### Choose the Lowest Layer That Still Yields Required Evidence

To prove next-lesson selection math is right, unit tests usually suffice for the pure rule. To prove **access is not wrongly granted when calling the API directly**, a UI-only test is insufficient. To prove two requests do not create duplicate data, unit tests with a fake repository may miss transactions or race conditions.

ATDD does not mean "automate every scenario through a browser." A small set of end-to-end tests for critical flows, combined with fast tests at lower or integration layers, usually delivers **faster and more trustworthy feedback**.

### When Can You Not Automate Yet?

Some examples require human judgment, such as "does the learner understand the pending-approval message?" or a compliance decision needing specialist sign-off. The team can still:

- Explicitly record criteria and observation/evaluation methods.
- Identify who confirms and what evidence must be stored.
- Automate the parts that can be checked objectively.
- Never label unverified parts as automated.

ATDD aims for **verifiability and shared understanding**, not high automation percentages at any cost.

## 11. Illustrating an API-Level Acceptance Test

Suppose the system exposes an HTTP interface for enrollment. An API-level acceptance test can be described using a **hypothetical contract**, independent of a specific framework:

~~~text
Given:
  - Learner A is authenticated
  - Course K is a free, open, no-approval course
  - A has no active registration for K

When:
  - A sends an enrollment request for course K
  - A resends the request unsure whether the first response arrived

Then:
  - Both attempts yield consistent business outcomes
  - Data holds only one ACTIVE registration for (A, K)
  - A has permission to open the first lesson per policy
  - Another learner B gains no permissions or data from this action
~~~

### Test Evidence to Collect

In the automated suite, verify:

1. **Contract response:** HTTP status and body carry agreed business semantics. Do not assume a specific status code if the API has no agreed contract yet.
2. **Data invariant:** querying the test environment confirms only one active registration for the learner–course pair.
3. **Access permission:** eligible learner opens content; unauthorized users remain blocked.
4. **Retries and concurrency:** sequential retries **differ** from concurrent requests; if risk is high, test both.
5. **Test repeatability:** fixtures are created and cleaned properly, without using real info or assuming test ordering.

Never let a test assert only "HTTP 200" and conclude the whole journey passed acceptance. A green status code can accompany wrong data, missing permissions, or duplicate registrations.

### Separating Business Language from Test Control Code

In Gherkin execution frameworks, step definitions translate "course is open and needs no approval" into data preparation, "learner enrolls" into an API call, and "one active registration exists" into an assertion. Business readers should understand examples without reading database setup details.

Teams should build a **just-enough test support layer** to avoid code duplication. However, excessive abstraction can obscure tests and create a "test language" disconnected from business meaning.

## 12. Using Acceptance Tests to Drive Sliced Implementation

An ATDD development cycle may proceed as:

1. Three Amigos align on the "enroll in open free course" scenario.
2. The team creates or describes an acceptance test for the scenario; if automated ahead, confirm it currently **fails specifically due to missing behavior**.
3. Developers use **TDD Red–Green–Refactor** loops to build smaller rules, such as course status, learner status, and duplicate checks.
4. Integrate service, API, and persistence; rerun the acceptance test.
5. Add the "resubmit request" scenario and uncover the need for idempotency.
6. Add server-side permission checks and unauthorized-access scenarios.
7. Run other mandatory quality checks per DoD.
8. Gather feedback from business stakeholders and usage data before expanding the next slice.

~~~mermaid
flowchart LR
    A["Agreed acceptance examples"] --> B["Acceptance test not yet passing"]
    B --> C["TDD/unit tests for small rules"]
    C --> D["Implement and integrate"]
    D --> E["Acceptance tests + DoD checks"]
    E --> F{"Behavior and quality met?"}
    F -->|"Not yet"| G["Analyze error/assumption and update"]
    G --> C
    F -->|"Met"| H["Usable Increment + feedback"]
~~~

**You do not always need to automate every scenario before writing the first line of code.** What is essential in mindset is **agreeing on how success is recognized before implementation**, then turning it into evidence as early as possible. Sometimes the team needs minimal scaffolding to run tests, or purposeful manual testing before automation capacity exists.

### Only Update Tests After Clarifying Rules

If an acceptance test turns red after code changes, check:

- **Code bug** relative to agreed behavior?
- **Test bug** due to misunderstanding or non-business assertions?
- **Requirement changed** and needs authorized confirmation?
- **Unstable test environment** causing unrelated failures?

Never tweak expected results just to turn the pipeline green without understanding why the behavioral contract changed.

## 13. Integrating ATDD into CI and Definition of Done

When a team practices ATDD yet only runs tests on a tester's machine, feedback still arrives late and results differ across machines. **Continuous Integration (CI)** keeps re-verifying behavioral commitments whenever code integrates.

An illustrative pipeline for the learning platform:

~~~mermaid
flowchart TD
    A["Small change integrated"] --> B["Build + static checks"]
    B --> C["Unit tests"]
    C --> D["Service/API acceptance tests"]
    D --> E["Appropriate integration + contract + security checks"]
    E --> F["Selected critical E2E/smoke tests"]
    F --> G["Artifact meets required technical checks"]
    G --> H["Other DoD conditions and rollout decision"]
    B -. "Failure" .-> X["Investigate, fix, and rerun"]
    C -. "Failure" .-> X
    D -. "Failure" .-> X
    E -. "Failure" .-> X
    F -. "Failure" .-> X
    X --> A
~~~

ATDD does not prescribe one tool or fixed pipeline order. **Fast, stable** checks should usually provide early feedback; checks needing complex infrastructure must still be placed to protect critical risks.

### Automated Acceptance Tests Are Not the Whole Definition of Done

A DoD may require:

- Acceptance results match agreed criteria.
- Code is reviewed and integrated into the shared version.
- Appropriate regression, authorization, and security tests are executed.
- API and data contracts remain consistent.
- Relevant operational, error-observability, migration, or rollback scenarios are addressed.
- No blocking defects remain per shared quality policy.

**A PBI is only Done when it meets the product's DoD**, not merely because a few acceptance tests passed. In Scrum, an Increment can be released prior to Sprint Review once release conditions are met; Sprint Review is not a testing/quality-approval gate replacing DoD.

### Failing Tests and Flaky Tests

Automated tests help only when trusted. When a pipeline goes red, the team must distinguish behavioral bugs from test-data, environment, timing, and random concurrency errors. Never silently disable mandatory checks because they cause delays; fix instability sources, reduce dependencies, use reproducible data, and surface risks transparently.

## 14. How Do ATDD, BDD, TDD, and UAT Differ?

| Approach / Activity | Focus | Example |
| --- | --- | --- |
| **ATDD** | Roles jointly define acceptance conditions **before implementation**, using examples to guide development | Verify enrollment states and learning access via scenarios |
| **BDD** | Discover and express behavior in **shared language**, often using examples/Gherkin | "Given learner is pending approval, When opening lesson, Then access is not yet granted" |
| **TDD** | Small **Red–Green–Refactor** loops to develop and design code | Test ACTIVE transition rule before writing logic |
| **UAT** | Users/business verify fitness for need in a defined acceptance context | Training rep tests enrollment flow ahead of a launch |
| **Exploratory testing** | Tester actively explores, observes, and uncovers unlisted discrepancies | Try unusual action sequences when network drops |

These practices are **not mutually exclusive**. BDD can serve as the collaboration and example-writing style within ATDD. TDD helps build each code part satisfying those behaviors. UAT and exploratory testing can discover unforeseen things; when a new rule surfaces, bring it back into the business story and add appropriate tests.

### ATDD Does Not Mean "Everything Must Be Written in Gherkin"

A decision table or state diagram may explain business logic better than dozens of Given–When–Then lines. The team should pick verifiable representations suited to readers. Gherkin is an **expression tool**, not the goal of ATDD.

### ATDD Is Not Testing as a Substitute for Trust

Agreeing on acceptance criteria reduces misunderstandings; it does not replace frequent collaboration. If a new criterion emerges during implementation, responsible people must clarify **rationale and scope impact**, rather than treating old test lists as an "unchangeable contract."

## 15. Managing Changing Acceptance Criteria in Agile

Agile encourages adapting to feedback; ATDD must **explicitly record when assumptions change** so arguments like "passes old test yet misses new need" do not arise.

### A Grounded Change Scenario

Initially, a story covered only no-approval free courses. At Sprint Review, an instructor notes many real courses require approval before granting access. This may be:

- **A new story** for the pending-approval flow, if the current implementation matches agreed scope.
- **A defect** if approval-required courses were already described in the current story's criteria yet the system granted immediate access anyway.
- **A scope change** if the organization decides to add a new rule to an active item.

Classification cannot rely solely on "the system doesn't do it yet." Compare against existing requirements/criteria and product decisions.

### How to Update a Criterion

1. State the new evidence or scenario.
2. Identify which business rule changed and who has authority to confirm.
3. Assess impact on scope, design, data, testing, and plan.
4. Choose to split a story, add a PBI, fix a bug, or adjust current criteria.
5. Update examples and corresponding tests, retaining decision history if needed to understand why it changed.
6. Communicate to implementers and relevant stakeholders.

### "Freezing Criteria" Can Reduce Learning

Do not use ATDD as an excuse to reject every piece of new feedback. Conversely, **do not constantly alter behavior silently** without discussing impact with implementers. The right balance is transparent scope, evidence-based change, and preserved quality.

## 16. Anti-Patterns That Erode ATDD Value

| Anti-Pattern | Consequence | Correction |
| --- | --- | --- |
| **Only QA writes acceptance tests after coding finishes** | Wrong assumptions surface only at cycle end | Jointly explore rules and examples before implementation |
| **Criteria merely say "works properly"** | Cannot verify outcomes; everyone interprets differently | Use concrete cases and observable outcomes |
| **Product Owner skips refinement** | Tests encode engineering guesses | Involve someone knowledgeable and authorized on business rules |
| **Three Amigos becomes a status-report meeting** | Fails to uncover rules and boundaries | Focus on examples, decisions, and open questions |
| **Testing only the happy path** | Permission, retry, and boundary-data bugs slip through | Explore negative and high-risk cases |
| **Running all acceptance tests through the UI** | Slow/flaky suite, delayed feedback | Choose execution layer by behavior and risk |
| **Tests tightly coupled to class/database details** | Refactoring turns tests red despite unchanged behavior | Express business contracts, hide mechanics in test helpers |
| **Mocking every external system** | Misses contract, transaction, and race-condition errors | Add appropriate integration/contract tests |
| **Treating passing tests as DoD** | Insufficiently tested Increments get marked Done | Check both acceptance criteria and shared quality |
| **Long Gherkin nobody reads or understands** | Specs become hard-to-maintain code | Keep shared language and short, meaningful examples |
| **Blurring prototypes with usable products** | Stakeholders assume prototype is release-ready | Clearly label capabilities and unmet conditions |
| **Editing expected results just to clear red** | Hides bugs or unapproved requirement shifts | Clarify root cause before editing tests |
| **Writing detailed tests for every distant idea** | Waste before knowing if investment is worthwhile | Prioritize upcoming PBIs and risks needing early learning |
| **Ignoring user feedback because tests passed** | Built to spec yet creates no outcome | Combine Sprint Review, observation, and real value metrics |
| **Using test/coverage counts to rank individuals** | Encourages superficial checks, hides risk | Use data to improve system quality |

### An Easy-to-Run Test Is Not Always Worth Automating

If a behavior is used only once, changes constantly, and is hard for machines to observe, automation may cost more than its value. Conversely, authorization rules, money, data integrity, and transaction flows repeat often and carry high risk, warranting suitable automated evidence. Prioritize **feedback reliability and risk coverage**, not test counts.

## 17. Combining ATDD with Scrum, Kanban, XP, and Lean

### With Scrum: Increasing Product Backlog and Increment Transparency

ATDD supports Product Backlog refinement and pre-Sprint Planning discussions: participants share understanding of a value slice, acceptance checks, and unknowns. During the Sprint, Developers can use acceptance tests to check progress toward an Increment meeting DoD. Sprint Review offers a chance to inspect actual results and adapt the Product Backlog; Sprint Retrospective helps improve discovery and test automation.

**Scrum does not mandate ATDD, Gherkin, or Three Amigos as a dedicated event.** Use them when they strengthen empiricism and quality, without replacing Scrum accountabilities and commitments.

### With Kanban: Reducing Clarification Waits and Rework

ATDD can reduce cases where an active PBI stalls waiting for business answers. The team can track **work item age**, **cycle time**, **WIP**, and **throughput** to spot items waiting long for criterion alignment or defect fixes.

Yet do not treat writing many tests as an excuse to start dozens of PBIs simultaneously. A healthy flow needs stories clarified just in time, split small enough, and finished before starting too much new work.

### With XP: Combining Acceptance Examples and TDD

ATDD supports **right business behavior**; TDD supports **designing and verifying small code steps**. XP's automated testing, CI, refactoring, and technical collaboration keep feedback fast. They reinforce each other: an acceptance test can stay red while Developers turn multiple unit tests green, then verify the whole slice upon integration.

### With Lean: Reducing Waste from Misunderstood Requirements

A 20–40 minute conversation clarifying rules before building can prevent days of rework later. Do not turn every item into a chain of long workshops; pick **questions likely to alter design or value**, reducing handoffs, waiting, and tests that add no evidence.

## 18. How Do We Measure ATDD Effectiveness?

An organization can check whether the new way of working yields **fewer misunderstandings and more reliable delivery**. Place metrics in context rather than inferring causality from just a few observations.

| Indicator | Question to Answer | Warning |
| --- | --- | --- |
| **Rate of stories reopened due to business misunderstanding** | Did early examples reduce rework? | Must define cause clearly, not just count reopened tickets |
| **Wait time for business decisions** | How long are items stuck in Q&A? | Do not reward "asking no questions," which increases guessing |
| **Post-release defects tied to acceptance rules** | Were there defects examples should have caught? | Analyze severity, defect type, and measurement conditions |
| **CI feedback latency** | How long from a change to learning a behavior broke? | High speed is useless if tests lack trustworthiness |
| **Flaky tests** | Do random failures erode trust in signals? | Do not turn off mandatory checks to make numbers pretty |
| **Cycle time** | Did story time from start to Done shrink? | Scope and story sizes must be comparable |
| **User outcomes** | Did successful enrollment and first-lesson opening rates improve? | Do not confuse passing tests or button clicks with real value |

### Example of Observing an Improvement

Suppose before trying ATDD, many enrollment stories only uncovered missing state rules during late UAT. The team decides over the next three cycles that when picking an important PBI, they will jointly draft examples for main, unauthorized, and retry cases with business before implementation.

Afterward, the team compares:

- Number of items needing fixes due to **missing rules**.
- Wait time for business confirmation.
- Data and authorization defects after integration/release.
- Increment completion and learner outcomes.

If bugs drop yet story difficulties varied wildly or the pipeline was upgraded simultaneously, interpret cautiously. A good practice can be **keeping ATDD for high-uncertainty items** and scaling detail down for simple work, rather than forcing every ticket through an identical ritual.

## 19. Practice Exercise: Aligning on Acceptance Before Implementing Approval-Required Flow

### 19.1. Context

The online learning platform is about to launch courses requiring coordinator approval for enrollment. Initial user story:

> "As a learner who submitted an enrollment for an approval-required course, I want to know the status of my request so I know when I am allowed to start studying."

The Product Owner notes learners should not wait in confusion. Developers expect three statuses: PENDING, ACTIVE, REJECTED. The tester worries learners might use direct links to open lessons while still awaiting approval. Some learners previously resent requests multiple times on slow networks.

**Exercise assumptions:** these statuses are valid for approval-required courses, only ACTIVE permits opening restricted content, and authorized approvers are defined. In reality, these must be confirmed with the business.

### 19.2. Tasks

1. Run a Three Amigos discussion: write at least **six questions** needing answers before implementation.
2. Separate **confirmed rules, hypotheses, and technical decisions**.
3. Define **one small story slice** and features deferred for later.
4. Write **three to five scenarios** covering PENDING, ACTIVE, REJECTED, missing permissions, and resending requests.
5. Pick the **appropriate test layer** for each scenario; explain why UI tests alone cannot prove permissions.
6. Identify which cases require an **integration test with a real database or equivalent**.
7. Build a **traceability matrix** from acceptance criteria to test evidence.
8. Propose one **outcome metric** and two post-release **guardrails**.
9. If mid-Sprint business changes the rule so "PENDING may view public intro lessons," how will you update examples and scope?

### 19.3. Reference Solution: Clarifying Questions

- Who may submit enrollment requests, and when is the course still accepting them?
- Who has authority to approve/reject, and what decision audit trail must be stored?
- While PENDING, which public content may the learner view?
- Does the system grant access immediately upon approval, or is an extra confirmation step needed?
- Via which channel are learners notified of status; is sending email mandatory?
- If requests are resent or arrive concurrently, may two PENDING requests be created?
- When REJECTED, can the learner resubmit, after how long, and who decides?
- If an approval arrives after the course has closed, which rule governs handling?

Not everything must be answered inside one story. Questions strongly impacting **access permissions, data, and verifiability** must be confirmed before locking completion scope.

### 19.4. Suggested Story Slice and Gherkin

**First slice:** eligible learner submits a request to an approval-required course, receives PENDING status, can view their own status, and **is not yet granted access to restricted lessons**. Advanced approval tools, custom emails, and post-REJECTED resubmission policies can live in other items if undecided.

~~~gherkin
Feature: Tracking approval-required course enrollment requests

  Scenario: Submitting a new request succeeds
    Given the learner is logged in and eligible to request enrollment
    And the course is open and requires approval
    And the learner has no active or pending request
    When the learner submits an enrollment request
    Then the system records one request in PENDING status
    And the learner can view their own status
    And access to restricted lessons is not yet granted

  Scenario: Resubmitting while pending approval
    Given the learner has a PENDING request for the course
    When the learner resubmits an enrollment request for the same course
    Then the system does not create a duplicate PENDING request
    And the returned status remains PENDING

  Scenario: Unapproved learners cannot open restricted content
    Given the learner has a PENDING request for the course
    When the learner uses a direct link requesting a restricted lesson
    Then the system refuses to serve restricted content

  Scenario: Others cannot view a learner's request
    Given user A is logged in and is not permitted to manage B's requests
    When user A requests B's registration status
    Then the system denies unauthorized data access
~~~

For ACTIVE/REJECTED transitions, the team needs a separate story or criteria confirming **who changes status**, approval conditions, lesson viewing, and corresponding notifications. Do not cram the full approval workflow into the first slice if the goal is enabling submission and tracking.

### 19.5. Sample Traceability Matrix

| Behavior / Criterion | Priority Evidence | Reason |
| --- | --- | --- |
| Valid request creates PENDING | API acceptance + database integration test | Verifies contract and persisted state |
| Resending creates no duplicate PENDING | Integration test; concurrency test if risk is high | Unit tests with fakes miss race conditions |
| PENDING cannot open restricted lessons | API/security integration test | Permissions must be enforced server-side |
| Learner views own status | API test + one critical-flow UI test | Verifies both state and UI comprehension |
| User A cannot view B's data | Security/API test | Never rely on hiding a UI button |
| Approver transitions to ACTIVE | Add tests only once approval rules are finalized | Avoid guessing without business decisions |

### 19.6. Handling New Feedback and Measuring Value

If the business later confirms "PENDING may still open **public** intro lessons," distinguish **public lessons** from **restricted content** and add examples for each. Do not alter tests to permit full-course access merely because intro lessons are an exception.

**Outcome:** percentage of eligible learners successfully submitting requests and understanding their status/next step over an observation window, appropriately measured. **Guardrails:** never grant access to restricted content when ineligible; never create duplicate requests/registrations or expose another user's status.

An effective ATDD session need not resolve every scenario in one sitting. It must help the team **align on what will be built, know which questions remain unclear, and have examples to verify outcomes**.

## 20. ATDD Checklist Before Starting and Upon Delivery

- [ ] Does the user story clearly state **the beneficiary, capability, and value to create**?
- [ ] Have business, Developers, and testing perspectives **jointly discussed key examples**?
- [ ] Does the business confirmer have sufficient understanding/authority or an escalation path?
- [ ] Have **facts, hypotheses, constraints, and technical options** been distinguished?
- [ ] Is story scope split small enough to finish and verify at a sensible cadence?
- [ ] Do acceptance criteria express **observable behavior**, not merely feature names?
- [ ] Have **success, failure, boundary data, and permission/data risks** been considered?
- [ ] Are **out-of-scope or undecided items** clearly recorded?
- [ ] Are examples readable in shared language without deep dependence on class/UI details?
- [ ] Is automated/manual testing chosen **proportionally to risk and feedback cost**?
- [ ] Can acceptance tests deliver **early, stable, diagnosable** signals?
- [ ] Are key invariants on **transactions, concurrency, and access rights** tested at proper layers?
- [ ] When tests turn red, does the team check **wrong code, wrong test, wrong environment, or changed requirement** before editing expected results?
- [ ] Are tests integrated into CI or a repeatable process, not run only manually on private machines?
- [ ] Are acceptance criteria combined with **Definition of Done**, never treated as replacing DoD?
- [ ] When new information emerges, are criteria and backlog **updated transparently**?
- [ ] Are **test pass, UAT, release decision, and product outcome** kept distinct?
- [ ] Does the team use discrepancy/rework data to improve discovery and testing?
- [ ] Are Scrum, Kanban, XP, and Lean practices used to **deliver reliable Increments and learn early**?

**Takeaway:** ATDD moves the discussion of **"what is acceptable behavior?"** ahead of implementation. Through concrete examples and collaboration among business, development, and testing, teams reduce misunderstandings, establish a basis for acceptance tests, and receive early automated feedback. Combining ATDD with **TDD, CI, Definition of Done, and user feedback** enables Agile to deliver software incrementally while protecting quality, adapting requirements on evidence, and focusing on real value.

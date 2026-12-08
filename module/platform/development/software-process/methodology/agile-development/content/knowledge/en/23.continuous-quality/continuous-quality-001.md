# Quality as a Shared Responsibility Across the Entire Development Cycle

## 1. Quality Is Not One Person's Job at the End of the Process

Imagine a team building a course enrollment feature on an online learning platform. The Product Owner has described the need, Developers write the API and UI, testers run scenarios, and the operations team deploys. At the end of the Sprint, the UI works well in a single-user demo. But when two learners enroll in the last seat at the same time, the system confirms both; another person can read enrollment information they do not have permission to access.

If the team says **"Developers are done; QA hasn't found the bug yet"**, they are dividing responsibility by department without solving the product's problem. The bug may stem from many places: business rules that did not clarify concurrency cases, an inappropriate transaction design, missing test scenarios, an environment unlike production, or a release decision that ignored risk. No single final testing step can fix every deviation formed earlier.

**Continuous quality** is a mindset and way of organizing work in which **quality is built into every decision and every step that creates value**, verified repeatedly, and continues to be observed after the software enters use. It encompasses **defect prevention, early detection, responsible fixing, and learning from feedback**, rather than merely increasing the number of tests.

In the **AGILE_DEVELOPMENT** module, continuous quality connects directly to Agile values:

- **Individuals and interactions:** people who understand the business, people who build the product, people who test, and people who operate talk together.
- **Working software:** the result must be integrated, meeting the necessary behavior and quality conditions, not merely "finished coding."
- **Customer collaboration:** verifying the real user problem, not just an incomplete specification.
- **Responding to change:** using new evidence to add scenarios, adjust design, and improve the process.

This topic can be applied with Scrum, Kanban, XP, Lean, or other Agile approaches. **Not every organization must use the same test suite or the same role diagram**, but each team needs transparency on who decides what, which standards must be met, and what evidence proves the software can be used reliably.

> **Key thesis:** Quality is a shared responsibility for **product outcomes and the working system**; test specialists are not the only ones accountable, and shared responsibility does not erase the specific accountability of each role.

## 2. What Is Software Quality?

### 2.1. "Working" Is Necessary but Not Sufficient

A feature can work properly under normal operations and still have poor quality:

- **Functional correctness:** a learner enrolls in a valid course and receives the right result; duplicate, full-capacity, or unauthorized enrollments are rejected.
- **Reliability:** the system does not lose data or confirm incorrectly when network errors, retries, or concurrent access occur.
- **Safety and security:** learner information cannot be read or modified without authorization; secrets and login sessions are protected.
- **Performance:** users receive responses within acceptable limits at the expected load.
- **Usability and accessibility:** the interface is clear and can be operated via keyboard or assistive technology when within the scope of requirements.
- **Operability:** logging, alerts, and recovery mechanisms exist when incidents occur.
- **Maintainability/changeability:** code structure and tests help the team continue making safe changes when requirements evolve.
- **Compatibility:** APIs, data, and previous Increments work together.
- **Obligations and privacy:** data handling or industry practices comply with applicable requirements.

These aspects do not carry equal weight in every situation. A prototype with mock data and a real payment system have different risks. The team needs to **clarify the quality required for the specific scope of use**, rather than declaring "high quality achieved" without criteria.

### 2.2. Quality Includes "Building Right" and "Building the Right Thing"

| Perspective | Question | Example |
| --- | --- | --- |
| **Building the product right** | Does the software behave correctly, securely, and reliably within the committed scope? | One learner does not have two active enrollments for the same course, even when resending the request. |
| **Building the right product** | Does this capability actually solve a user or organizational problem? | Learners can enroll without calling support staff. |

A system with thousands of passing tests can still **create no value** if users do not need that capability. Conversely, an idea loved by users still cannot be called a finished product if it causes data loss or violates safety conditions.

Continuous quality therefore combines **verifying how it is built** with **feedback on value**. Satisfaction metrics must not be used to hide security flaws, nor should test counts be used as sufficient proof of product effectiveness.

### 2.3. Quality Is Defined by Context and Verified

Instead of saying "the page must be fast", the team can discuss:

> In the scenario where a logged-in learner views the course list, response time at the projected load must meet the agreed threshold. Results need to be measured on a sufficiently representative environment and dataset before expanding usage.

**Do not apply a single generic millisecond threshold** across all systems. Performance targets must fit user journeys, devices, load, constraints, and measurement methods. The same applies to reliability, privacy, or accessibility: **criteria and verification conditions** are needed, not just an adjective.

## 3. Shared Responsibility Does Not Mean Everyone Does the Exact Same Thing

### 3.1. The "Whole-Team Quality" Mindset

**Whole-team quality** means those involved in creating the product **jointly own the quality outcome**, detecting and resolving issues within their area of expertise, without waiting for a group at the end of the process to "take all responsibility."

That does not require every member to write automated tests, design UX, or perform threat modeling identically. Shared responsibility is demonstrated by:

1. **Clarifying quality early:** asking questions and identifying risks together.
2. **Not pushing defects downstream:** performing appropriate checks where changes are created.
3. **Cross-disciplinary collaboration:** when a constraint spans multiple components, stakeholders understand and resolve it together.
4. **Status transparency:** not calling a piece of work Done if mandatory standards are not met.
5. **Improving the system:** defects become learning data about the product, tests, engineering, and collaboration.

### 3.2. Who Contributes What?

| Participant | Key Contribution to Quality | What to Avoid |
| --- | --- | --- |
| **Product Owner / product decision-maker** | Clarifies needs, value, Product Backlog ordering, business rules, and acceptance scope. | Dictating technical details without discussion or treating mandatory quality issues as optional. |
| **Developers in a Scrum Team** | Plans implementation, designs, codes, integrates, tests, and adheres to the Definition of Done when creating an Increment. | Taking responsibility only for personal code snippets and tossing bugs to "QA." |
| **Test / quality engineering specialist** | Leads testing mindset, designs scenarios, explores risks, builds automation, and analyzes evidence. | Becoming an approval bottleneck for every change or the sole "owner" of defects. |
| **UX/accessibility specialist** | Observes users, evaluates journeys, usability, and accessibility. | Being invited only after the UI is already built. |
| **Security, legal, privacy specialist** | Clarifies obligations, threat models, controls, and assesses risk within authority. | Appearing only on release preparation day or being bypassed when risk is high. |
| **Operations/SRE/DevOps** | Reliability, observability, environments, deployment, rollback, incident response, and operational feedback. | Receiving the product only as a "finished package" without guidance or monitoring. |
| **Scrum Master** | Supports Scrum adoption and Scrum Team effectiveness, helping remove impediments affecting quality and collaboration. | Being turned into a test approver or testing task assigner. |
| **Users, customers, stakeholders** | Confirms problems, rules, and real-world usage outcomes. | Being treated as the ones expected to discover all technical bugs in production. |

**In the Scrum Guide 2020**, a Scrum Team consists of **a Product Owner, a Scrum Master, and Developers**. "Developers" is the accountability for people creating any aspect of a usable Increment; a testing specialist may belong to Developers. The rows in the table represent **practical capabilities**, not additional official Scrum roles.

### 3.3. There Must Be Specific Decision-Making Accountability

Shared responsibility **must not turn into "everyone is responsible so nobody decides."** For example:

- Who confirms the **duplicate enrollment rule**? The Product Owner in coordination with business authority.
- Who decides the **transaction control mechanism**? Developers with appropriate architecture/data specialists, per organizational policy.
- Who decides **whether to open the feature to customers**? The person with release authority under the defined product/operations process.
- Who updates the **security incident risk level**? The risk owner and qualified specialists per policy.
- Who adheres to the **DoD when creating an Increment in Scrum**? Developers; the Scrum Team is collectively accountable for creating a valuable Increment.

The team should agree on **who decides, who executes, who must be consulted, and who must be informed** for key risks. This enables autonomy alongside accountability without requiring approval layers for every minor action.

## 4. Quality Across the Lifecycle: From Idea to Operations

### 4.1. Viewing the Entire Development Cycle

~~~mermaid
flowchart LR
    A["Discovery / demand feedback"] --> B["Backlog / clarification"]
    B --> C["Design / risk analysis"]
    C --> D["Code + early testing"]
    D --> E["Integration + verification"]
    E --> F["Delivery / release"]
    F --> G["Operations / observation"]
    G --> H["Feedback and improvement"]
    H -. "New information" .-> A
    H -. "Update risks, priorities" .-> B
~~~

This is a **sequence of activities for thinking**, not departments handing off sequentially. In Agile, a cross-functional team can perform many activities in parallel, revisit clarification as they learn more, and deliver small slices frequently.

### 4.2. Quality Must Be Built at Every Step

| Phase | Quality Question | Ways to Detect/Prevent Early |
| --- | --- | --- |
| **Problem discovery** | What difficulty are users actually experiencing? | Interviews, task observation, hypothesis testing, distinguishing outcome from output. |
| **Backlog / refinement** | Are pass/fail conditions, boundaries, and exceptions clear? | Acceptance examples, business–dev–test conversations, risk analysis. |
| **Design** | Are data, permissions, integrations, and partial failures handled? | Design review, proportional threat modeling, prototyping, failure mode analysis. |
| **Development** | Can changes be verified without breaking existing behavior? | Unit tests, TDD where appropriate, pairing, code review, static analysis. |
| **Integration** | Do the parts work together in the shared version? | CI, contract/integration tests, reproducible environments, safe test data. |
| **Pre-delivery verification** | Does the slice meet acceptance criteria and quality standards? | Risk-based exploratory/E2E/nonfunctional tests, DoD, deployment checks. |
| **Release** | Can the system be changed in a controlled way and recovered if needed? | Release policy, permissions, rollout, smoke tests, monitoring, rollback plan. |
| **Operations** | Are users receiving value and is the system operating reliably? | Telemetry, incident response, support feedback, outcome and error analysis. |
| **Improvement** | What conditions caused defects to appear/escape and what practices work? | Retrospective, post-incident review, small measurable experiments. |

Quality **cannot be "tested in" at the end to compensate for uninformed decisions**. For example, if business rules have not defined who may cancel an already-started course, a test can only verify an assumption without knowing whether that assumption is right.

### 4.3. Not Every Step Requires a Formal Meeting

A small team can clarify rules in a 15-minute conversation and examples in a ticket. A critical payment system may need specialist review, traceability evidence, and policy approvals. **The level of activity and documentation should be proportional to risk**, but mandatory standards cannot be skipped merely to reduce ceremony.

## 5. Clarifying Requirements Through Examples Instead of Waiting for Bugs

### 5.1. "Three Amigos" and Quality Starting at Refinement

A useful technique is **Three Amigos**: combining **business, development, and testing** perspectives to clarify how behavior must work. It does not strictly require three individuals or three job titles. For sensitive data, someone knowledgeable in privacy can join; for high load, a performance specialist can be added.

Example user story:

> As a logged-in learner, I want to enroll in a free course with available seats so that I can join learning without needing support staff.

Questions that must be answered:

1. What makes a learner **eligible**?
2. Is "available seats" calculated at display time or when the request is confirmed?
3. If two identical requests are sent, what must the result be?
4. If two learners compete for the last seat, how does the system decide and report the outcome?
5. Can a learner view/edit another person's enrollment?
6. If the API times out after saving successfully, how must a retry be handled?
7. Which parts are built in the first slice; which belong to a later roadmap?

These questions **build quality before code exists** because they prevent the team from implementing conflicting assumptions.

### 5.2. Verifiable Acceptance Criteria

Some examples in Gherkin-like syntax:

~~~gherkin
Feature: Free course enrollment

  Scenario: Successful enrollment
    Given learner A is logged in and has no active enrollment for course X
    And course X has at least one available seat
    When A confirms enrollment in course X
    Then the system saves exactly one active enrollment for A
    And A sees the accurate confirmation status

  Scenario: Repeated request
    Given A already has an active enrollment for course X
    When A resends the enrollment request for course X
    Then the system does not create a second active enrollment
    And A receives the current status

  Scenario: Two learners select the last seat simultaneously
    Given course X has only one seat remaining
    When A and B are both eligible and send enrollment requests for X concurrently
    Then at most one new enrollment is confirmed
    And total active enrollments do not exceed X's capacity

  Scenario: Unauthorized access
    Given learner B does not have permission to read A's private enrollment details
    When B requests to view A's enrollment
    Then the system denies access

  Scenario: Retry after unclear network result
    Given A's first request was validly saved
    And the network response to A was interrupted
    When A retries the enrollment request for the same course
    Then the system does not create duplicate enrollment side effects
    And A can determine the actual enrollment status
~~~

Gherkin helps **describe discussable examples**, but does not become an executable test on its own without test code, data, and the right environment. Even passing automated tests do not prove every scenario has been thought of.

### 5.3. Checking Both Positive and Negative Examples

| Example Type | Purpose | Enrollment Case |
| --- | --- | --- |
| **Happy path** | Normal valuable behavior. | An eligible learner enrolls with seats available. |
| **Boundary value** | Testing limit edges. | One seat left, just reached capacity, capacity of 0. |
| **Negative case** | Testing valid rejection. | Not logged in, invalid permission, course full. |
| **Concurrency** | Testing near-simultaneous actions. | Two people competing for the last seat. |
| **Retry / idempotency** | Preventing duplicate effects on network failure. | Clicking confirm twice, timeout then resending. |
| **Integration failure** | Keeping data correct when dependencies fail. | Confirmation service or DB returns partial failure. |
| **Experience / accessibility** | Testing real usability. | Clear messages and feedback for assistive technology. |

Not every PBI needs every test type. The team uses **risk analysis** to select the necessary level. For the non-exceeding capacity rule, concurrency testing is crucial; for a minor button label change, the same high-load suite may not need manual re-execution if appropriate controls already exist.

## 6. Distinguishing Acceptance Criteria, Definition of Done, and Release Policy

### 6.1. Three Different Questions

| Concept | Core Question | Example |
| --- | --- | --- |
| **Acceptance criteria** | What must a specific item do, and under what conditions? | "Repeated enrollment requests do not create a second active record." |
| **Definition of Done (DoD)** | What **shared quality standard** must an Increment meet to be considered complete? | "Code integrated, mandatory tests pass, access permissions verified, usable." |
| **Release policy** | When and how may the capability be delivered to target users? | "Roll out to a pilot group, monitor errors, and have a recovery plan." |

Acceptance criteria **do not replace DoD**; DoD **does not automatically replace the release process**; releasing **does not automatically prove user value has been achieved**.

### 6.2. DoD According to Scrum Guide 2020

In Scrum:

- **Definition of Done** is a formal description of the state of the **Increment** when it meets the quality measures required for the product.
- **Developers** are accountable for instilling quality into the software by adhering to the DoD.
- If an organization has a DoD standard, the Scrum Team adheres to it as a minimum; if not, the Scrum Team creates an appropriate DoD.
- Multiple Scrum Teams working together on **one product** must mutually define and comply with **one shared DoD**.
- Work **that does not meet the DoD cannot be considered part of a completed Increment**, nor presented as Done at the Sprint Review.
- A Sprint can have multiple Increments; an Increment that meets the standard may be released before the Sprint Review. The Review is not a mandatory gate for release.

**DoD is the commitment of the Increment**, alongside the Product Goal as the commitment of the Product Backlog and the Sprint Goal as the commitment of the Sprint Backlog. Continuous quality does not alter official Scrum accountabilities.

### 6.3. Example DoD for the Enrollment Feature

The team can propose a DoD suited to the system:

- [ ] Business behavior and mandatory failure cases have been verified against acceptance criteria.
- [ ] UI, API, data, and related dependent components are integrated.
- [ ] Build, unit tests, integration/contract tests, and risk-based checks pass.
- [ ] Authorization, personal data, and invalid access controls have been verified.
- [ ] Race conditions, duplicate enrollments, and critical transaction failures are appropriately tested.
- [ ] No critical defects violating completion standards remain; status of remaining risks is transparent.
- [ ] Code/design review and necessary security or compliance conditions pass.
- [ ] API docs/contracts, migrations, operational guides, and observability are updated where impacted.
- [ ] The Increment is usable within the announced scope and has required evidence.

This is an **illustrative checklist**, not a mandatory DoD for every Scrum Team or every PBI type. The team must choose standards suited to the product and organizational policies. For systems handling real money, other controls may be mandatory.

### 6.4. Avoiding "Redefining Done" Under Deadline Pressure

For example:

> "The API returned the right result in the demo, but the concurrency test failed. Let's move it to Done and create a bug to fix next Sprint."

If preventing over-capacity enrollment is mandatory behavior, that approach **fakes status**. The team should:

1. Openly state which condition is unmet and its impact.
2. Collaborate to resolve it or reduce **optional** scope after discussing with the proper authority.
3. Never skip mandatory safety/quality checks to report attractive progress.
4. Only consider an Increment Done when the DoD is genuinely met.

Conversely, the team also needs to avoid an infinite DoD containing every imaginable test. Standards must be **clear, necessary, verifiable, and sustainable**.

## 7. Shift-Left and Shift-Right: Check Early, Keep Learning After Delivery

### 7.1. Shift-Left Does Not Mean Handing All Testing to Programmers

**Shift-left testing/quality** brings risk identification, clarification, and verification activities **earlier** into the development cycle. For example:

- Testers join refinement to spot missing scenarios.
- Security specialists review a sensitive data flow during design.
- Developers write tests and run CI while changes are still small.
- UX practitioners test an interaction before building the entire UI.

The idea is to **fix problems while the cost of change is still low**, not to dump all specialized QA work onto Developers and disband needed capabilities.

### 7.2. Shift-Right Does Not Mean Using Production as a Test Environment

**Shift-right** emphasizes observing quality under **real usage conditions**: telemetry, logs, traces, error rates, performance, customer support, controlled experiments, and post-incident reviews.

It does not mean:

- Putting software that skipped mandatory checks into production to "test for real."
- Arbitrarily using customers' personal data.
- Assuming that rolling back code automatically undoes all data side effects.
- Bypassing safety, legal, or incident management obligations.

**Shift-left and shift-right complement each other**: early checks reduce the chance of bugs reaching users; post-deployment observation catches what test environments fail to reproduce or incorrect value assumptions.

### 7.3. Continuous Learning Loop

~~~mermaid
flowchart TD
    A["Needs and risks"] --> B["Examples / verification criteria"]
    B --> C["Design and code with tests"]
    C --> D["CI + integration testing"]
    D --> E{"Meets Done / release criteria?"}
    E -- "Not yet" --> F["Fix, clarify, or adjust scope"]
    F --> B
    E -- "Yes" --> G["Controlled rollout"]
    G --> H["Observation, feedback, incidents"]
    H --> I["Improve product and ways of working"]
    I --> A
~~~

This feedback loop can happen multiple times within a Sprint or in a continuous Kanban flow. There is no need to wait for a centralized testing phase at the end of a project.

## 8. Development Practices That Build Quality Into the Product

### 8.1. TDD: Verifying Behavior in Small Loops

**Test-Driven Development (TDD)** typically follows the **Red → Green → Refactor** rhythm:

1. **Red:** write a test expressing missing behavior or an unfixed bug; confirm the test fails for the expected reason.
2. **Green:** write the minimal code to make the test pass.
3. **Refactor:** improve structure while keeping behavior protected by tests.

For example, if the business rule is "a learner may have only one active enrollment per course", Developers can start with a unit test for the isolated rule, then add integration tests proving the constraint on real data and under concurrent requests.

TDD does not replace user verification or distributed testing. Areas like visual UI, performance handling, or third-party integrations require complementary techniques.

### 8.2. Code Review, Pairing, and Collective Ownership

| Practice | Quality Benefit | Risk if Applied Superficially |
| --- | --- | --- |
| **Pair programming** | Immediate feedback, shared understanding, early detection of design issues. | If both misunderstand a rule, it stays wrong; business rules must still be verified. |
| **Code review** | Checks behavior, compatibility, safety, and maintainability. | Oversized PRs or time-starved reviewers lead to rubber-stamp approvals. |
| **Refactoring** | Keeps code understandable and changeable across Sprints. | Lacking protective tests can cause unintended behavior changes. |
| **Continuous Integration** | Catches integration errors while changes are small. | A green pipeline does not prove all risks are covered. |
| **Collective code ownership** | Reduces single-person dependency, increases mutual support. | Still requires clear access permissions, review rules, and accountability. |
| **Small changes / short-lived branches** | Reduces cognitive load per integration, eases fault isolation. | Merging unsafe parts or unreliable tests can break mainline. |

Practices often associated with XP are **tools supporting continuous quality**, not mandatory Scrum ceremonies.

### 8.3. Stopping Defects Before They Move Downstream

In the pipeline, the team can place checks such as linting, compilation, unit tests, integration tests, contract tests, security scanning, and risk-based environment tests. A useful working agreement:

> "If a mandatory integration check fails, do not declare that build ready for delivery. The whole team proactively fixes or safely reverts it before continuing."

**Keeping mainline healthy** keeps technical feedback trustworthy. If CI is frequently red and everyone ignores it, early defect detection degrades. However, not every minor tool warning needs to halt the entire organization; the team must clarify **risk levels and mandatory gates**.

## 9. Designing a Risk-Based Testing Strategy

### 9.1. Multi-Layered Testing Because Each Layer Sees Something Different

| Test Layer / Type | What It Typically Detects Well | What It Typically Does Not Prove |
| --- | --- | --- |
| **Unit tests** | Rules, algorithms, small-scope state transformations. | Correctness when real services and DB interact. |
| **Component tests** | Behavior of one component with controlled dependencies. | Full user journey or production configuration. |
| **Contract tests** | Interface compatibility between consumer and provider. | All internal logic bugs or anomalous system data. |
| **Integration tests** | DB, API, transactions, messages, cooperating services. | Real user experience and all non-functional traits. |
| **End-to-end tests** | A few critical journeys from start to finish. | All combinations, concurrent load, or security vulnerabilities. |
| **Exploratory testing** | Unanticipated issues from behavior and feedback. | Consistent repeatable regression unless findings are captured. |
| **Performance/load tests** | Latency, throughput, and bottlenecks under simulated load. | Business or security correctness under all conditions. |
| **Security tests/reviews** | Certain vulnerabilities, permissions, configurations, or threats. | No tool guarantees zero remaining vulnerabilities. |
| **Accessibility/usability tests** | Accessibility, comprehension, and user operation. | Does not automatically guarantee data accuracy or backend reliability. |
| **Resilience/recovery tests** | Recovery under component failure, network loss, restarts. | Product value or all user interactions. |

The **test pyramid** is a helpful model: many fast, focused tests at small scope, plus an intentional number of integration and E2E checks. It is not a mandatory ratio like "70/20/10" forced onto every product.

### 9.2. Starting From Consequential Failure Scenarios

A simple analysis table:

| Risk | Likelihood/Impact to Understand | Appropriate Verification Evidence |
| --- | --- | --- |
| Duplicate enrollment on retry | Can corrupt data and increase support load. | Unit test + retry request integration test, check data constraints. |
| Exceeding capacity on concurrent signups | Causes false confirmations and disputes. | Concurrency integration test on proper DB/transaction. |
| Learner views another person's data | Serious privacy risk. | API authorization testing and data boundary checks. |
| Partner API changes | Causes integration failures invisible to unit tests. | Contract tests, integration tests, change notifications. |
| Confusing return results | Users retry, generating support tickets. | User observation, exploratory/usability testing. |
| System slow at enrollment opening | Learners cannot finish tasks, abnormal load spikes. | Load/performance testing at grounded load levels. |
| Post-deployment bugs undetected | Prolongs incidents and damage. | Observability, alerts, smoke tests, and response drills. |

**Do not infer risk level solely from current test count.** A tuition payment feature may require financial controls and legal obligations beyond these examples. The team must consult qualified authorities when outside its expertise.

### 9.3. Risks Are Re-Evaluated When New Information Arrives

Initially the team assumed enrollment happened one user at a time. When opening limited-seat classes, concurrent load surged. **The likelihood of concurrency bugs changed**, so tests, architecture, and release policies may need updating.

Adding tests upon discovering new risks is proper Agile behavior. But if mandatory quality conditions are not yet met, the team must state **not Done** rather than claiming "a new requirement appeared so it can be skipped."

## 10. System-Wide Quality: Security, Performance, Data, and Accessibility

### 10.1. Many Risks Do Not Fit Inside a Single User Story

A user story may describe course enrollment, but foundational qualities like privacy, observability, or API compatibility affect **multiple product slices**. Without someone accountable for defining and checking cross-cutting policies, teams easily repeat mistakes.

Questions to ask early:

| Aspect | Design Question | Verification Approach |
| --- | --- | --- |
| **Security** | Who may call the API; where are authentication and authorization enforced? | Unauthorized access tests, threat model review when risk is high. |
| **Privacy** | What data must be stored, who reads it, how long is it kept? | Permission checks, data flow checks, applicable retention/deletion policies. |
| **Consistency** | Under partial failures or concurrent requests, is data accurate? | Transaction, retry, rollback, and idempotency tests. |
| **Availability & recovery** | When a dependency drops, what state do users receive? | Failure simulation, bounded retry tests, recovery checks. |
| **Performance** | What latency affects users at what load? | Measure on representative environment/inputs, check agreed thresholds. |
| **Accessibility** | Can keyboard and screen-reader users complete the task? | Appropriate automated checks and manual evaluation by specialists. |
| **Maintainability** | Can future team members understand and modify safely? | Reviews, static analysis, tests, concise in-place docs. |
| **Operability** | Can errors be detected and investigated early? | Traces/metrics/logs, alerts, and risk-based drills. |

### 10.2. Do Not Treat Automated Checks as Absolute Guarantees

A security scanner may miss business logic flaws; performance tests may not reflect class-opening day traffic; accessibility tools cannot judge whether spoken error messages make sense to users. Quality requires **combining evidence from tools, specialists, and usability testing**.

### 10.3. Protecting Data During Testing

Teams should not copy production personal data into test environments or logs carelessly. Considerations:

- Use mock, synthetic, or safely anonymized data where appropriate.
- Restrict access permissions and retention periods per regulations.
- Never expose secrets in pipelines, screenshots, or bug reports.
- Verify data sanitization, access controls, and real-data usage policies if permitted.
- When testing with users, establish consent, explain purpose, and protect privacy per applicable requirements.

**Testing quality cannot be achieved by creating a new data breach.**

## 11. Quality in CI/CD: Verifying Every Small Change

### 11.1. How Continuous Integration Supports Shared Responsibility

**Continuous Integration (CI)** encourages merging small changes into a shared development line frequently and checking the integrated build with appropriate automated verifications. In a cross-functional team:

- Developers are responsible for writing changes and tests matching behavior/risks.
- Testing specialists help select checks capable of detecting defects, improving test data and automation strategy.
- Architecture, security, or operations specialists help build necessary system checks.
- The entire team watches and fixes mainline/pipeline failures, rather than treating "QA tests" as a separate silo.

A pipeline that runs continuously while long-lived branches only merge at the end of the Sprint **does not provide early integration feedback**. Conversely, continuous integration without proper checks can frequently break the shared line.

### 11.2. An Illustrative Pipeline

~~~mermaid
flowchart TD
    A["Small change / PR"] --> B["Static checks + build"]
    B --> C["Unit tests"]
    C --> D["Risk-based contract / integration tests"]
    D --> E{"Mandatory checks pass?"}
    E -- "No" --> F["Investigate, fix, or safely revert"]
    F --> A
    E -- "Yes" --> G["Review and merge to mainline"]
    G --> H["Shared integration build checks"]
    H --> I{"Meets DoD and delivery criteria?"}
    I -- "Not yet" --> J["Continue refining / verifying"]
    J --> D
    I -- "Yes" --> K["Controlled release and observation"]
~~~

The diagram is only an **example of organizing check gates**, not a mandatory order or toolset. Some checks may run in parallel, on a merge queue, per environment stage, or before release depending on risk type. Regardless of arrangement, distinguish **checks that ran and passed**, **checks not run**, and **checks that ran and failed**.

### 11.3. Rules When the Pipeline Goes Red

A working agreement might be:

1. Mandatory check failures on mainline must be visible and prioritized by impact.
2. The person with change context collaborates with qualified peers to find root cause; do not default to blaming individuals.
3. Separate **product bugs, test bugs, environment failures, and flaky tests** based on evidence.
4. Fix or safely revert if needed, preserve trace evidence, and re-verify the integrated build.
5. Never mark a check as "passed" simply by skipping, random reruns, or lacking an environment to run it.
6. After recovery, improve tests, pipeline, or review practices if recurring causes appear.

When a data leak or user-impacting incident occurs, trigger the **appropriate incident response process** instead of waiting for a scheduled meeting.

### 11.4. Quality Gates Should Protect Against Risk, Not Just Block Progress

A good *quality gate* has:

- **Clear purpose:** what behavior, data, or obligation does it protect?
- **Transparent criteria:** check conditions and decision authority.
- **Actionable feedback:** failures provide enough information to reproduce and fix.
- **Proportional cost:** optimizes runtime without dropping mandatory controls.
- **Improvement mechanism:** if a gate produces false alarms or misses issues, the team measures and fixes it.

For example, a PR updating instructional text may not need a manual 30-minute load test if the change does not touch processing paths. But a PR modifying seat reservation mechanics must have necessary consistency verification before being considered complete. **Optimizing a pipeline** means placing checks at the right milestone, not dropping critical checks.

## 12. End-to-End Example: Sharing Responsibility for the Course Enrollment Flow

### 12.1. Product Context and Goals

A Scrum Team on an online learning platform has an illustrative **Product Goal**:

> Eligible learners can self-enroll in free courses via the web and receive accurate status, without staff intervention for normal cases.

In the upcoming Sprint, the team agrees on the **Sprint Goal**:

> Pilot learners can enroll in a free course with available seats; the system protects data, prevents duplicate enrollments, and clearly reports outcomes.

The team includes frontend, backend, testing, UI design, and deployment support capabilities. **All contribute to the Increment**, rather than forming a handoff chain of "business done → code done → QA done → ops handles the rest."

### 12.2. Step A — Clarify Value and What Must Not Go Wrong

The Product Owner and business experts confirm the scope:

- Learners must be logged in and eligible to participate.
- Only **free** courses with available seats within the pilot scope are supported.
- One learner cannot hold two active enrollments for the same course.
- The system must not confirm more seats than capacity, even on near-simultaneous requests.
- No unauthorized reading or modification of another learner's data.
- Clear outcome if seats are full, requests repeat, or status is uncertain after a timeout.

Payments, waitlists, unenrollment, and SMS **are not in the first slice** unless mandatory. Narrowing scope lets the team deliver a valuable Increment early; **never narrow scope by dropping committed correctness conditions**.

### 12.3. Step B — Place Risks and Verification Techniques Side by Side

| Specific Risk | Perspective Contributors | Early Detection | Verification Before Done |
| --- | --- | --- | --- |
| Two people compete for last seat | PO, backend, QA, data specialist if needed | Seat-contention business examples; transaction design. | Concurrency integration test and capacity constraint checks. |
| Retry creates duplicate enrollment | UX, backend, QA | Timeout/double-click examples; idempotency discussion. | Repeat-request tests, no duplicate data, clear status. |
| Reading another person's data | Backend, security, QA | Permission and account boundary analysis. | API authorization tests, returned-data inspection. |
| API and UI interpret status differently | Frontend, backend, QA | Sample responses and shared contract. | Contract/integration tests, UI testing on real data. |
| Learners misunderstand messages | PO, UX, QA, representative learners | Prototypes, copy review. | Observe test users, adjust messaging. |
| Errors invisible after rollout | Developers, operations | Design correlation IDs and business metrics. | Check logs/metrics/alerts, smoke test on target environment. |

This table does not turn each hazard into a separate meeting or document. It helps **bring the right expertise in at the right time**, then choose the required evidence.

### 12.4. Step C — Slice Work Into Usable Vertical Slices

A weak plan:

~~~text
Week 1: backend complete
Week 2: frontend complete
Week 3: hand over to testing
Week 4: integrate and fix bugs
~~~

An Agile approach coordinates early to get **an end-to-end flow** quickly:

1. Build UI to select an available course and a minimal API contract.
2. Integrate the API with real data in an appropriate test environment.
3. Add data constraints, contention handling, and repeat-request scenarios before calling the enrollment flow Done.
4. Verify permissions, error handling, and usability on the integrated build.
5. Deliver the DoD-compliant Increment to pilot learners per policy.

Many small PRs/commits can support one PBI, but **merging a PR does not automatically create an Increment**. Code hidden behind a feature flag that lacks full behavior or fails DoD remains work in progress, even when safely integrated into mainline.

### 12.5. Step D — Define the Minimum Test Matrix for the Slice

| Scenario | Sample Input | Result to Prove | Possible Verification Level |
| --- | --- | --- | --- |
| Valid enrollment | A not enrolled, 5 seats left. | Saves one active enrollment; accurate response. | Unit + integration + representative E2E. |
| Duplicate enrollment | A sends two requests for same course. | Second request does not increase active records. | Unit + integration/idempotency. |
| Full capacity | Course has 0 seats left. | Appropriate rejection, data unchanged. | Unit + API/integration. |
| Last-seat contention | A and B send concurrently, 1 seat left. | At most one request confirmed; capacity not exceeded. | Concurrency integration test on proper DB. |
| Wrong permission | B reads A's enrollment. | Rejected, no data leaked. | Authorization API test + review. |
| Timeout after commit | Server saves successfully but response drops. | Retry creates no duplicate side effects; user learns real status. | Fault/retry integration test. |
| UI states | Success, full capacity, temporary error. | Clear content, no misleading final state. | Component/E2E + usability review. |

This is a **learning example set**, not a full specification for a production system. Depending on risk, add performance, recovery, cross-browser, accessibility, and organizational policy tests.

### 12.6. Step E — Quality Is Checked Inside the Sprint

An illustrative progression:

| Time | What the Team Does | What Is Learned |
| --- | --- | --- |
| **Start of Sprint** | PO, Developers, and test specialist discuss last-seat contention. | Discovers need to protect data consistency. |
| **During design** | Backend and DB specialist check transaction mechanism. | Finds a safer option than naive "read then write." |
| **During implementation** | Small PRs, reviews, CI runs matching tests. | API/contract errors appear while changes are narrow. |
| **During integration** | Frontend and backend connect flow; QA explores failure cases. | Finds "course full" message is unclear. |
| **During concurrency test** | Last-seat contention test fails. | Quality criterion unmet; team must fix before Done. |
| **After fixing** | Re-run tests, check permissions and regression, check DoD. | Increment can be confirmed if all criteria pass. |
| **During pilot rollout** | Monitor errors and learner feedback. | Gains data on usability and remaining risks. |

The key point is **no "wait for QA at the end" phase**. The testing specialist engages from asking questions, Developers verify their own work, PO clarifies business rules, and operations highlights real-world risks.

### 12.7. When a Mandatory Defect Is Found on the Final Day

Suppose the concurrency test still fails, yet a stakeholder wants the demo on schedule. The team must be transparent:

> "The single-user flow is integrated, but the non-exceeding capacity condition is not met yet. We cannot call the enrollment capability Done. The team is prioritizing fixing and verifying this, and may defer advanced filtering to protect the Sprint Goal and quality standards."

The team may **present what was learned** or demo a prototype clearly labeled as such if appropriate, but must never present an item failing DoD as a completed Increment. The Scrum Team can renegotiate forecast/scope while preserving mandatory quality.

### 12.8. When Testing With Users

Even when tests are green, learners may fail to understand how to tell if enrollment succeeded. The team should observe real tasks with proper consent and scope, collect qualitative/quantitative data, and let the Product Owner decide whether **improving messaging** should be prioritized next.

If the new behavior **does not violate** agreed criteria and DoD, it can be an improvement PBI. If an error shows the system **fails an existing commitment**, the team must treat it as a defect to resolve, not label it a "new requirement" just to dodge accountability.

## 13. Defect Management: Fixing Issues and Learning From Failure Conditions

### 13.1. How Defects Differ From New Feature Requests

| Situation | Nature | How to Handle |
| --- | --- | --- |
| API returns another person's data against defined permissions | **Defect / security incident** | Assess impact, handle per policy, and verify regression. |
| Learners want SMS study reminders not previously requested | **New need / enhancement** | PO evaluates value, risk, dependencies, and backlog order. |
| Test shows enrollment exceeds capacity in an undone item | **Failure to meet committed behavior** | Continue work/rework within item; do not declare Done. |
| Post-release uncovers an unhandled network edge case | **Defect to evaluate** | Log, classify impact, prioritize fix, and learn from test gap. |
| Users request paid course types beyond free-course scope | **Scope expansion** | Clarify a new PBI instead of treating the old feature as endlessly undone. |

Every case should rely on **commitments made, actual behavior, risk, and evidence**. Do not classify something as "bug" or "new feature" solely based on who filed the ticket.

### 13.2. Distinguishing Severity, Priority, and Urgency

- **Severity:** consequence or degree of impact if the defect occurs.
- **Priority:** order in which it should be handled relative to other work, considering value, risk, and dependencies.
- **Urgency:** time sensitivity, such as an active incident causing harm or a deadline with consequences.

A minor UI bug may be prioritized for a quick fix because it sits right inside the slice being delivered; a data leak may require immediate incident response due to severe consequences. Never use defect counts as a proxy for severity.

### 13.3. A Transparent Defect Resolution Lifecycle

~~~mermaid
flowchart TD
    A["Defect detection / feedback"] --> B["Gather evidence and assess impact"]
    B --> C{"Actively causing harm?"}
    C -- "Yes" --> D["Respond and contain impact per policy"]
    C -- "No" --> E["Prioritize and plan resolution"]
    D --> F["Reproduce and analyze root cause"]
    E --> F
    F --> G["Fix + add verification"]
    G --> H["Review, integration, regression"]
    H --> I{"Behavior / quality standard met?"}
    I -- "No" --> F
    I -- "Yes" --> J["Deliver, monitor, and extract lessons"]
~~~

Complex software can have bugs that do not reproduce immediately. Even then, the team must document uncertainty, observed traces, impact scope, and next investigation steps; **never mark a defect "non-existent" simply because it failed to reproduce in one environment**.

### 13.4. Defects Before Done vs. Defects After Done

When testing finds a bug **before the Done milestone**, the item goes back to fixing but remains part of **the same unfinished work**; do not create a separate ticket just to inflate throughput counts.

When a bug is discovered **after an Increment has met DoD and been delivered**, a new defect/incident can be created, linked to the originating change, and handled by risk level. This does not mean every later defect proves the prior DoD was applied dishonestly; software quality requires learning from unforeseen conditions. If an item was actually marked Done **by mistake or after skipping mandatory checks**, correct the record and improve verification conditions with traceability.

### 13.5. Using Post-Incident Reviews to Fix the System

A recurring defect can prompt these questions:

1. Which rule was left unclarified?
2. Which design allowed the invalid state?
3. Why did tests miss it or fail to run at the right time?
4. Were there unannounced API, data, or configuration changes?
5. Did WIP pressure, deadlines, or unclear accountability cause a necessary step to be skipped?
6. What measure prevents recurrence and how will its effect be verified?

A post-incident review **does not hunt for a scapegoat**, yet it still establishes who owns the fix, who approves within authority, and when outcomes are checked. Psychological safety to report bugs goes hand-in-hand with professional accountability.

## 14. Post-Release Quality: Operations and Feedback Are Part of Development

### 14.1. Release Is Not the End of Learning

Once an Increment is opened to appropriate users, further learning may include:

- Actual enrollment success rate versus expectations.
- Network error patterns and how users retry.
- Response times under real class-opening traffic.
- Support request rates and confusing messages.
- Data, permission, or integration bugs absent in test environments.
- New operational risks as user volume grows.

The team must turn that data into **product, engineering, and operational decisions**; collecting logs that no one reads or without action thresholds still allows quality to erode silently.

### 14.2. Observability Serves Users, Not Just Servers

**Logging, metrics, and tracing** help investigate state; they should not contain unnecessary sensitive information. For the enrollment flow, teams can observe:

| Signal | What Can Be Inferred | Caution |
| --- | --- | --- |
| Enrollment requests by outcome | Frequency of success, full capacity, transient errors. | Distinguish valid business rejections from product failures. |
| 5xx error rate | Infrastructure or server processing issues. | Misses business errors that return 200 erroneously. |
| Key API latency | Are users waiting too long? | Inspect distributions and load context, not just averages. |
| Detected inconsistent enrollment data | Are business invariants violated? | Can be a critical signal even at low rates. |
| Retry and timeout counts | Are users encountering uncertain results? | Check idempotency and ability to query real state. |
| Enrollment support ticket volume | Is the experience confusing? | Influenced by user scale and support channels. |

Do not collect personal data beyond purpose merely to boost observability; apply correlation IDs, access controls, and proper retention policies.

### 14.3. Distinguishing SLI, SLO, and SLA

In reliability engineering:

- **SLI (Service Level Indicator):** a measurement of a service property, e.g., ratio of valid requests handled successfully.
- **SLO (Service Level Objective):** an internal or agreed target for an SLI over a measurement window.
- **SLA (Service Level Agreement):** a service agreement with corresponding terms/obligations; not automatically identical to an SLO.

Illustrative example: in a measurement period, **995 out of 1,000** valid enrollment attempts met the agreed definition of "success":

\[
\text{Success rate}=\frac{995}{1000}\times100\%=99{,}5\%.
\]

This number **does not tell the whole quality story**: five failed requests may cause wildly different damage; sample size, excluded errors, and load must be specified. A high success rate also does not prove zero authorization flaws or corrupt data. Without baseline data, do not invent a fictional SLO and claim the system meets it.

### 14.4. Controlled Deployment to Reduce Impact

Options such as **canary release**, **user cohort rollout**, **feature flags**, **blue–green deployment**, or **rollback** can help reduce risk when applied properly.

However:

- A flag hiding a UI button is not API authorization control.
- A canary does not protect the system from irreversible data corruption even on a small cohort.
- Reverting code does not unsend emails, transactions, or external data writes.
- Schema changes require backward/forward compatibility, migration, and recovery plans.
- Systems with strict safety or compliance mandates must follow their release policies.

**Small deployments** aid observation and limit blast radius; they are not a license to push unverified mandatory changes into live environments.

### 14.5. Post-Incident Review and Sustainable Learning

After resolving an incident, the team can record:

1. Affected users and duration of impact.
2. Timeline from first signal to recovery.
3. Technical and organizational conditions contributing to the failure.
4. What helped detect/mitigate impact, and what was missing.
5. Actions with owners, deadlines, and evidence of effectiveness.
6. Necessary updates to DoD, tests, monitoring, release process, or backlog.

Do not judge a post-incident review by page count or how many individuals are named. Its value lies in **making similar incidents less likely to recur or less harmful** after improvements.

## 15. Measuring Continuous Quality Without Creating Perverse Metrics

### 15.1. Using a Balanced Set of Signals

| Metric Group | Examples | Question to Answer |
| --- | --- | --- |
| **Product quality** | Defect severity, post-release bugs, data discrepancies, permission breaches. | Is the product reliable within its scope of use? |
| **Early detection** | Bugs found in refinement, review, CI, vs. post-release. | Can learning be shifted earlier? |
| **Verification reliability** | Job failure rate from flaky tests, pipeline recovery time, blocked mandatory checks. | When CI is green/red, can the team trust and act on it? |
| **Workflow** | WIP, work item age, cycle time, throughput. | Is work stalling in review, testing, or dependencies? |
| **Delivery capability** | Lead time for changes, deployment frequency, change failure rate, recovery time. | Is the team delivering fast while staying safe? |
| **User value** | Enrollment completion rate, task duration, support feedback. | Does working software solve the needed problem? |
| **Team sustainability** | Emergency interruptions, on-call overload, unmanageable backlog. | Is the system forcing humans to compensate for process flaws? |

Teams may reference **DORA** practices when measuring software delivery performance and operational stability, but **should not turn any metric set into an individual evaluation formula**. Metric definitions and reference frameworks evolve; what matters is team agreement on exact calculation, scope, and purpose.

### 15.2. Defect Escape Rate — Useful but Easily Misread

Suppose within **the same observation window and logging rules**, the team finds **30 bugs before delivery** and **5 bugs after delivery**. A descriptive indicator could be:

\[
\text{Post-delivery defect escape rate}
=\frac{5}{30+5}\times100\%
\approx14{,}3\%.
\]

This is a **calculation example**, not proof of a good or bad system without knowing:

- Severity of the five post-delivery bugs.
- Scope and user exposure.
- Testing depth and detection capability at each stage.
- Counting rules for duplicates, re-reported bugs, and time window.
- Whether the team is encouraged to report bugs honestly.

If an organization rewards teams for having "few reported bugs", people may stop logging defects and metrics will look prettier while quality deteriorates.

### 15.3. Coverage: Useful If You Know What It Does Not Measure

**Code coverage** shows how many code statements/branches were executed during tests, per the tool's measurement method. Coverage **does not prove**:

- Assertions check the right behavior.
- Important business cases are covered.
- No concurrency, privacy, or integration defects remain.
- Boundary values and failure conditions are handled.

**100% coverage does not equal 100% quality.** A team can track coverage to spot untested code areas while relying on risk criteria, reviews, and other tests to judge true quality.

### 15.4. Reading Metrics Systemically, Not Judging Individuals

Suppose deployment frequency rises and cycle time drops, yet severe data incidents increase. One cannot conclude "Agile is faster so it succeeded." The team must examine whether DoD was under-applied, tests missed new conditions, schema changes broke compatibility, or rollouts lacked monitoring.

Conversely, a rise in bugs **found before release** can be a positive sign if the team added early checks. Distinguish **more bugs detected** from **more bugs created**, then examine real impact.

### 15.5. Clear Definitions of Time and Units

If the team measures:

- **WIP:** items Started but not Finished at snapshot time.
- **Cycle time:** elapsed time from Started to Finished for completed items.
- **Work item age:** elapsed time from Started to present for unfinished items.
- **Throughput:** count of Finished items in a measurement period.

then Started/Finished boundaries must be published and kept consistent. If "Done" previously meant code merged and now means deployed and verified for users, **cycle times across the two periods cannot be compared as the same metric** without noting the boundary change.

## 16. Balancing Speed, Quality, and Cost of Change

### 16.1. "Going Fast" by Skipping Quality Can Slow the Whole System

Suppose a team tries to shorten a Sprint by skipping integration tests. They might log more Done tickets that week, but if they must fix post-deployment data corruption and handle support tickets, **the time to deliver reliable value to users** can end up even longer.

An analytical view:

| Option | Short-Term Gain | Long-Term Risk / Impact |
| --- | --- | --- |
| Skip all integration tests | Saves current test runtime. | Contract/transaction errors detected late, risking real harm. |
| Automate high-risk scenarios | Initial cost to build test suite. | Fast, repeatable regression feedback. |
| Slice into small vertical slices | Requires clarifying scope and contracts. | Early delivery, fewer unintegrated changes. |
| Limit WIP | A member may pause starting a new task. | Reduces waiting, raises collective completion rate. |
| High-risk design review | Extra discussion effort before coding. | Can avoid multi-component rework or severe incidents. |
| Clarify acceptance criteria early | Requires PO/domain expert time. | Reduces misunderstandings and hidden scope creep. |

Good choices rest on **risk level, data, and goals**, not assumptions that adding process always raises quality or cutting process always boosts speed.

### 16.2. Defect Prevention Techniques Have Costs and Benefits

Continuous quality includes:

- **Prevention:** clarifying requirements, design, training, early tests, reviews.
- **Appraisal/detection:** testing, inspections, measurement, and verification.
- **Failure/rework:** fixing bugs before or after delivery, recovery, and support.

These categories help frame the **cost of quality**, without needing a fake precision monetary model for every defect. A hard-to-reproduce bug can cause reputational or privacy damage far exceeding code-fix time; economic assessment must weigh consequence severity and uncertainty.

### 16.3. Technical Debt Affects Future Quality

**Technical debt** describes design or code trade-offs that can make future changes harder. Not every unoptimized snippet is severe debt; not every refactoring yields equal value.

When deciding whether to address it, the team can ask:

1. Where does current structure increase defects, fix time, or coupling?
2. What risk emerges if we keep deferring?
3. Which parts can be addressed incrementally alongside value changes?
4. Which tests make refactoring safe?
5. Does the Product Owner understand the protective benefit or future capabilities unlocked?

Technical improvements should not always be treated as "outside product work", yet neither should the "quality" label justify evidence-free refactoring projects unrelated to real problems.

### 16.4. When Time Is Insufficient to Reach Required Quality

The team can:

- Narrow **optional feature scope** in agreement with the value owner.
- Split into an Increment that is genuinely usable and verifiable.
- Defer the release decision or use appropriate deployment mechanisms when unacceptable risks remain.
- Request specialist, environment, or dependency-unblocking support.
- Make limits and unknowns transparent, and update forecasts.

Do not lower the DoD or drop mandatory security/safety controls just to look "on time." **A deadline is a constraint to manage**, not magic that turns flawed software into Done.

## 17. Combining Scrum, Kanban, XP, and Lean to Sustain Quality

### 17.1. Scrum: Quality Is Bound to the Increment and Goals

In Scrum:

- **Product Goal** steers long-term product state.
- **Sprint Goal** creates a shared objective for the Sprint.
- **Definition of Done** makes transparent when an Increment meets quality standards.
- **Developers** choose how to execute, adapt the plan, and adhere to the DoD.
- **Product Owner** manages value and the Product Backlog, clarifying product trade-offs.
- **Scrum Master** helps the Scrum Team improve effectiveness and address collaboration impediments.

Quality must be built inside the Sprint, not relegated to a default "testing Sprint" after every development Sprint. A Sprint can produce multiple DoD-compliant Increments; items failing DoD are not counted as completed Increments.

### 17.2. Kanban: Quality Appears in Flow Policies

A team using Kanban can define:

- Entry policies for pulling an item from the backlog.
- Exit criteria for moving from Developing to Review/Verify.
- WIP limits and pull policies.
- How blocked items, rework, defects, and work item age are recorded.
- **Finished point** and required evidence to call Done.
- Flow metrics to spot waiting and bottlenecks.

If tests fail in Verify, **do not move the card to Done to boost throughput**. The item stays in WIP until criteria pass; quality and transparency must take priority over closed card counts.

### 17.3. XP: Quality as Daily Engineering Discipline

TDD, pairing, refactoring, CI, collective ownership, and small changes support early verification. Yet engineering practices must connect to product needs and risks: abundant unit tests do not replace business review; a green CI build does not replace checking data compatibility and permissions.

### 17.4. Lean: Optimizing the Whole Value Stream Without Blame

Lean thinking emphasizes:

- **Reducing waste** such as waiting for review, rework, and starting too much work.
- **Respect for people:** whoever finds a defect can speak truthfully and receive support.
- **Continuous improvement:** try small changes, verify evidence, then adjust.
- **Whole-system view:** never polish Team A's metrics by shifting incidents or manual work onto Team B or users.

### 17.5. A Coordinated Practice Chain

| Phase | Practices Available | Quality Protected |
| --- | --- | --- |
| Clarifying PBIs | Three Amigos, acceptance examples. | Correct understanding of behavior and exceptions. |
| Selecting work | Product Goal, backlog ordering, Kanban WIP. | Value focus without overload. |
| Design/implementation | XP TDD, pairing, review, threat modeling. | Correct logic, structure, and risk-based controls. |
| Integration | CI, short-lived branches, contract/integration tests. | Components work together. |
| Completion | Scrum DoD or transparent Done policy. | Prevents swapping "coded" for "usable." |
| Release/operations | Rollout, observability, incident response. | Limits impact, catches real-world issues. |
| Improvement | Retrospective, Lean PDCA, postmortem. | Systemic causes addressed, fewer recurrences. |

There is no need to adopt every ceremony from every method at once. **Select practices purposefully**, preserve official elements of any framework the team claims to use, and avoid adding approval gates that do not raise quality.

## 18. Anti-Patterns That Erode Shared Quality Ownership

| Anti-Pattern | Consequence | Corrective Action |
| --- | --- | --- |
| **"QA owns all quality"** | Bugs pushed downstream, accountability misunderstood. | Whole-team quality; test specialists contribute dedicated expertise. |
| **"Code complete" called Done** | Unintegrated, risks unverified; distorted metrics. | Shared DoD and completion evidence. |
| **Testing only in a final phase** | Late discovery, costly multi-component fixes. | Clarify and test from refinement through CI; observe post-release. |
| **PO writes vague requirements** | Team guesses behavior, heavy rework. | Acceptance examples, edge-case and permission questions. |
| **Green automation = guaranteed right** | Business flaws outside coverage or production failures. | Multi-layered evidence, exploratory/usability/production feedback. |
| **Mock tests pass = real integration passes** | Contract, schema, or transaction bugs surface post-merge. | Contract/integration tests on suitable environments. |
| **Close old item and open new bug before Done** | Hides cycle time and unfinished work. | Rework inside same item; preserve honest status and history. |
| **Skip concurrency tests to hit release** | Data risk and liability to users. | Keep mandatory standards; negotiate scope/delivery cadence. |
| **Measure only individual bug counts** | Encourages hiding bugs and finger-pointing. | Measure system health, severity, detection capability, and learning. |
| **Mandate 100% coverage for all modules** | Produces superficial tests while missing real risks. | Choose verification by behavior and risk level. |
| **Mainline stays red while taking new work** | Hard to verify changes, accumulating rework. | Integration recovery policy and priority on mandatory fixes. |
| **Security reviewed only on release day** | Architectural and data flaws hard to fix late. | Build security/privacy into design and impact-based testing. |
| **No authority to stop a risky change** | Staff see bugs yet cannot act. | Clear alert rules, decision owners, and escalation paths. |
| **Treat production as substitute for mandatory tests** | Users absorb unmitigated risks. | Shift-right supplements, never replaces pre-release checks. |
| **Rollback = Git code revert** | Data, emails, and external side effects persist. | Design migration, recovery, and rollback per risk. |
| **Postmortem seeks someone to blame** | People hide problems, systemic causes remain. | Post-incident reviews focused on evidence and improvement actions. |
| **Shrink WIP or cycle time by renaming Done** | Fake improvement reports, no value delivered. | Keep consistent measurement boundaries; cross-check quality and outcomes. |
| **Quality is a long checklist nobody understands** | Adds bureaucracy, hides critical risks. | Product-specific, transparent, verifiable standards. |

## 19. Applied Exercises and Suggested Answers

### Exercise 1 — Identifying Quality Responsibilities

A Scrum Team is creating a course enrollment Increment. Situation:

1. The Product Owner has not clarified whether a learner can re-enroll in the same course.
2. A Developer says: "I finished the API; QA can test the data part themselves."
3. A test specialist discovers a bug in the last-seat contention scenario.
4. The Scrum Master sees the integration environment lacks granted permissions.
5. Operations knows the rollout could overload the system.

**Task:** identify the appropriate action for each party; who holds decision authority and who is accountable for creating a DoD-compliant Increment?

**Suggested guide:** The PO clarifies the rule with the relevant business authority; Developers collaborate on design, testing, fixing, and complying with the DoD; the test specialist provides evidence and contributes verification ideas; the SM facilitates removing the environment impediment; operations flags release risk and proposes controls. In Scrum, **Developers** are accountable for adhering to the DoD when creating an Increment, and the Scrum Team shares accountability for value. No role may serve as a dumping ground for "all quality."

### Exercise 2 — Acceptance Criteria and DoD

The item "Learner self-enrolls in free course" has the acceptance criterion:

> "When an eligible learner submits enrollment for a course with seats, the system returns confirmation."

The team's DoD requires authorization testing, integration, critical regression, and data consistency. A single-user demo succeeds, yet the API still allows viewing another user's enrollment.

**Question:** is the item Done? What should be added to acceptance criteria to avoid misunderstanding?

**Suggested guide:** **Not Done**, as it violates DoD and safety. Add examples for access permissions, repeat requests, full-capacity cases, and last-seat contention based on risk, and verify them with appropriate tests.

### Exercise 3 — Designing a Risk-Based Test Matrix

A system has three capabilities:

- A: keyword course search.
- B: enrolling in a seat-limited course.
- C: tuition payment and refunds.

Select **at least three verification types** for each capability and explain why the same level of testing is not applied to all three.

**Suggested guide:**

- **A:** filter unit tests, API result tests, usability/accessibility evaluation, and proportional performance checks.
- **B:** rule unit tests, DB/concurrency/retry integration tests, authorization, and core E2E.
- **C:** add transaction, idempotency, reconciliation, permission/data, provider integration, recovery verification, and applicable financial obligations. Involve qualified specialists for payment risks.

Selection depends on **consequence of failure**, not just code length.

### Exercise 4 — Why Green CI Is Not Enough

A build has 300 passing unit tests and 95% code coverage, yet:

- Integration tests on a suitable real DB have not run.
- Concurrent enrollment tests are unwritten.
- There is no verification that users understand the confirmation message.
- The pipeline is skipping permission checks because the sandbox is down.

**Task:** name at least four remaining risks and a verification plan before calling the Increment Done.

**Suggested guide:** data consistency, contention, privacy, UX, and integrability risks. Restore the environment and permission checks, run data/concurrency tests, test the real flow, and gather appropriate feedback; never use 95% coverage as an excuse to skip verification.

### Exercise 5 — Distinguishing Defects From New Scope

After free course enrollment is released:

1. A learner receives two active enrollments after resending a request.
2. Users ask for SMS reminders on study days.
3. Users find the "course full" message confusing even though it met earlier criteria.
4. Users can view another learner's records.
5. A request arrives to add paid course enrollment.

**Task:** preliminarily classify the items and state how to handle them.

**Suggested guide:** (1) and (4) are defects needing risk assessment and prioritized fixes; (2) and (5) are typically enhancements/new features; (3) may be a usability issue to investigate, distinguishing **violating committed criteria** from improvement opportunities. The PO manages backlog ordering; serious safety bugs must follow incident response policy.

### Exercise 6 — Reading Metrics Without Fooling Yourself

The team reports:

| Illustrative Period | Pre-Delivery Defects | Post-Delivery Defects | Median Cycle Time |
| --- | ---: | ---: | ---: |
| Month A | 20 | 8 | 9 days |
| Month B | 35 | 5 | 7 days |

**Questions:**

1. Can we conclude quality was better in Month B?
2. Why might an increase in pre-delivery defects found be a good thing?
3. What additional data needs inspection?
4. What harmful behaviors emerge if bug counts become individual KPIs?

**Suggested guide:** cannot conclude from the table alone. The team may have added early testing and caught more bugs before release; or code quality worsened or work types shifted. Examine severity, user scope, change volume, risk, Done standards, bug-logging rules, and product impact. Do not use metrics that incentivize hiding defects.

### Exercise 7 — Planning Response to Post-Rollout Errors

After opening a feature to 10% of learners, monitoring detects rising error rates. Some enrollment requests time out, and it is unclear whether the system saved them successfully.

Create a plan covering:

1. Checking impact, severity, and decision authority.
2. Actions to contain impact or pause rollout.
3. Gathering evidence to distinguish timeouts from storage failures.
4. Handling retry/idempotency to prevent duplicate records.
5. Results needing verification before resuming release.
6. One post-incident improvement action.

**Suggested guide:** per incident response, inspect safe request IDs and transaction states; pause or narrow scope per authority and risk; check records before allowing retries; fix and run regression integration tests; add telemetry/network-failure scenarios to prevent recurrence. Do not assume rolling back code automatically fixes already-written data.

### Exercise 8 — Improving a Bottleneck Between Development and Testing

A team has high WIP. Each Sprint, Developers open many tickets, testing piles up in the final two days, and often no Increment finishes. A manager proposes hiring more testers.

Design an improvement experiment using **Plan–Do–Check–Act (PDCA)**:

- **Plan:** state causal hypothesis and baseline signals.
- **Do:** pick a small collaboration or workflow change.
- **Check:** choose metrics for quality and wait time.
- **Act:** decide to keep, adjust, or revert.

**Example:** hypothesis that splitting work by backend–frontend–QA delays testing. Try limiting WIP, clarifying examples upfront, pairing testers with Developers, and building vertical slices; track cycle time, work item age in Verify, post-release bugs, and DoD-compliant Increments. If bottlenecks remain due to true environment or skill constraints, invest in the actual constraint rather than blindly adding headcount.

## 20. Continuous Quality Practice Checklist

### Before Starting a PBI

- [ ] PBI has a clear enough user/business purpose and scope for discussion.
- [ ] PO/authority has confirmed key business rules.
- [ ] Examples exist for success, failure, boundaries, and major exceptions.
- [ ] Data, concurrency, permission, security, performance, and operational risks are weighed proportionally.
- [ ] Testing, UX, security, data, and operations expertise are engaged when relevant risks exist.
- [ ] The team understands how acceptance criteria, DoD, and release policy differ.

### During Design and Development

- [ ] Developers share responsibility for product quality, not tossing everything to QA.
- [ ] Changes are small enough for frequent review and integration.
- [ ] Risk-appropriate tests exist, not just happy path.
- [ ] API/schema contract changes include compatibility plans when needed.
- [ ] Authorization and personal data are controlled with proper authority.
- [ ] CI/pipeline provides reliable feedback; failures are addressed rather than hidden.
- [ ] Testing impediments are surfaced and resolved before piling up at Sprint end.

### Before Declaring Completion

- [ ] Required behavior and acceptance criteria are verified.
- [ ] Software is integrated, and mandatory tests have **genuinely run and passed**.
- [ ] Access permissions, data consistency, and appropriate-risk failure scenarios are checked.
- [ ] No critical issues violating DoD/organizational standards remain.
- [ ] Quality evidence is reviewable; unverified areas are explicitly noted.
- [ ] Product slice is usable within announced scope, not merely demoed with mock data.
- [ ] If DoD is unmet, work **is not called a Done Increment**.

### During Release and Operations

- [ ] Release process has authorized decision-makers and required controls.
- [ ] Mechanisms exist to observe errors, performance, and business outcomes post-rollout.
- [ ] Mitigation/recovery plans and data/side-effect impacts are identified where needed.
- [ ] User and support feedback has a path back to the Product Backlog.
- [ ] Post-Done defects are logged, prioritized, and handled by impact.
- [ ] Significant incidents receive reviews focused on systemic causes and preventive actions.

### When Improving Ways of Working

- [ ] Team reviews WIP, cycle time, work item age, incidents, and outcomes in context.
- [ ] Bug counts, coverage, commits, or story points are never used to rank individual productivity.
- [ ] New discoveries lead the team to update tests, DoD, or collaboration when needed.
- [ ] Verification remains proportional to risk and does not turn into empty bureaucracy.
- [ ] Team members can report bugs and ask questions without fear of humiliation or retaliation.
- [ ] Each improvement change has a hypothesis, owner, and evidence evaluating effectiveness.

This checklist is a prompt for **discussing and selecting practices**, not a mandatory form. Teams must maintain organizational quality policies and only add items that genuinely make the product more trustworthy.

## 21. Summary

**Quality in Agile is a shared responsibility across the entire development lifecycle**, from demand discovery, backlog refinement, design, and coding through integration, verification, release, operations, and improvement.

- **Product Owner and domain experts** help clarify what is right and what value is needed.
- **Developers** build usable Increments, weave quality into daily work, and adhere to the Definition of Done in Scrum.
- **Test, UX, security, data, and operations specialists** bring vital perspectives to spot and reduce risk.
- **Scrum Master or team facilitators** help improve collaboration effectiveness and remove impediments per their accountability.
- **Users and running systems** supply evidence to improve both the product and ways of working.

Practices such as **Three Amigos, acceptance criteria, risk-based testing, TDD, reviews, CI, DoD, controlled rollouts, observability, and post-incident reviews** reinforce one another. No single practice replaces the rest, and a green pipeline does not automatically prove holistic quality or value.

The goal is not to find as many bugs as possible to "hand over to QA", nor to run the fewest tests just to ship fast. The goal is to **prevent issues early, detect deviations while cheap to fix, deliver trustworthy Increments, and learn from real-world use**. That is the foundation of adaptive, sustainable Agile software development.

### Key Terms

| Term | Meaning |
| --- | --- |
| **Continuous quality** | Quality built, verified, and improved continuously across the whole development lifecycle. |
| **Whole-team quality** | Mindset where all capabilities on a team share accountability for product quality. |
| **Quality Assurance (QA)** | Activities and practices ensuring processes/systems produce quality products; not synonymous with end-of-cycle testing alone. |
| **Quality Control (QC)** | Checking/verification activities to detect deviations in product outputs. |
| **Acceptance criteria** | Specific criteria clarifying expected behavior/outcomes of a backlog item. |
| **Definition of Done (DoD)** | Commitment describing the quality state of an Increment in Scrum. |
| **Increment** | Integrated, usable product advancement that meets the DoD. |
| **Three Amigos** | Cross-perspective conversation among business, development, and testing to clarify behavior. |
| **Shift-left** | Moving clarification, prevention, and risk verification activities earlier. |
| **Shift-right** | Observing quality in real-world usage/operations to continue learning. |
| **Risk-based testing** | Choosing test types and depth based on likelihood and consequence of risk. |
| **TDD** | Test-Driven Development: Red–Green–Refactor loop where tests guide implementation. |
| **CI** | Continuous Integration: frequent integration with automated verification of the shared codebase. |
| **Contract test** | Checking the interface agreement between communicating components or services. |
| **Exploratory testing** | Simultaneous learning, test design, and execution guided by observations during testing. |
| **Defect** | Deviation between actual behavior and what has been defined as right in context. |
| **Observability** | Ability to infer system internal state from signals like logs, metrics, and traces. |
| **SLI / SLO / SLA** | Service Level Indicator / Service Level Objective / Service Level Agreement. |
| **Canary release** | Deploying first to a small portion of usage, monitoring, then expanding with control. |
| **Post-incident review** | Reviewing an incident to understand causes and improve the system, without blaming individuals. |
| **WIP** | Work in Progress: items started but not yet completed. |
| **Cycle time** | Elapsed time from Started to Finished under a published workflow. |
| **Technical debt** | Technical trade-offs that may raise future cost and risk of change. |
| **PDCA** | Plan–Do–Check–Act: plan, test a change, check results, and adjust. |

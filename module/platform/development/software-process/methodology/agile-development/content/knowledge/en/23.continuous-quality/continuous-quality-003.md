# Building Testing Into Every Increment

## Learning Objectives

After this lesson, you will be able to:

- Explain why **every product increment** must be verified for behavior, integration, and quality, rather than waiting for an "end-of-project testing phase."
- Distinguish **Increment in Scrum**, **vertical slice**, **Product Backlog Item (PBI)**, **acceptance criteria**, and **Definition of Done (DoD)**.
- Organize testing end-to-end from **needs clarification → example design → coding → integration → software delivery → receiving feedback**.
- Select appropriate checks across **unit, component, API/integration, contract, end-to-end** levels alongside exploratory and non-functional testing, without mechanically chasing fixed test ratios.
- Practice **TDD, Given–When–Then examples, and three-perspective collaboration** to clarify behavior early and reduce regression defects.
- Build a **CI** feedback path with automated tests, trustworthy test data and environments; explain the roles of **regression testing, feature flags, and post-release observation**.
- Apply this to an online learning platform: incrementally deliver the flow **browse courses → enroll → open lesson → resume learning**, with each part verified and sufficiently high quality.
- Recognize signs of quality being pushed to the end and propose a small improvement evaluable by evidence.

## 1. Incremental Delivery Does Not Mean Deferring Testing

Suppose an online learning platform team plans to deliver three slices of work:

1. View Java course details.
2. Enroll in a free course.
3. Open the first lesson with valid access permissions.

An unsafe plan often looks like: build the UI in Sprint 1, build the API in Sprint 2, integrate in Sprint 3, and "hand over to QA" at month-end. Meanwhile, the team might report **80% coded**, yet learners still cannot complete a single useful journey.

A quality-focused incremental approach asks a different question:

> **After each increment slice, what part of the product actually works, has been verified, and can safely combine with earlier parts?**

For example:

- After slice 1, learners view the course list and details; this flow is integrated and verified for display, permissions, and appropriate data.
- After slice 2, learners can enroll in a free course per confirmed rules; slice 1's tests **must still pass**.
- After slice 3, enrolled learners open private lessons; non-enrolled users **are denied unauthorized access**. Not only is the new feature tested, the journey from step one onward is verified end-to-end.

This requires **testing to travel with each increment**, not appear as an independent batch of work once programmers are "done with their part."

### 1.1. Why Does Early Defect Detection Pay Off?

If a wrong enrollment rule is caught while Product Owner and Developers discuss examples, the fix cost may simply be clarifying one sentence. If caught after the API, UI, database, and dependent services are implemented, the team may have to modify multiple components, migrate state, and retest legacy flows.

There is no fixed formula claiming **a late-found bug always costs N times more**. Real cost depends on defect type, tight coupling, and testability. Yet **shortening the feedback loop** cuts how long misunderstandings propagate into downstream decisions.

### 1.2. Transparency About Being "Done"

The following statements are **not synonymous**:

| Statement | What It May Prove | What It Does Not Automatically Prove |
| --- | --- | --- |
| "Code is finished." | Implementation exists on a branch or environment. | Integrated, bug-free, or valuable to users. |
| "Unit tests pass." | Those isolated unit checks ran successfully. | API, data, and user journey are all right. |
| "QA looked at the UI." | Some cases were checked by a human. | All acceptance criteria and DoD are met. |
| "Pipeline is green." | Configured pipeline steps ran and passed. | Every untested risk has disappeared. |
| "Increment meets DoD." | Increment satisfies defined completion and quality standards. | The capability is necessarily open to all users. |
| "Released." | Changes reached the target environment or user group. | User impact matched the initial hypothesis. |

An Agile team practicing continuous quality must **report true status**, especially when deadline pressure tempts marking Done to replace delivering value.

## 2. Increment, PBI, Vertical Slice, and Definition of Done

### 2.1. Increment According to the Scrum Guide

Per the **Scrum Guide 2020**, an **Increment** is a concrete stepping stone toward the Product Goal; it adds to prior Increments, is thoroughly verified so all Increments work together, and must be **usable**. Multiple Increments may be created within a Sprint.

**Definition of Done (DoD)** is the commitment attached to the Increment: a formal description of the state of the Increment when it meets the quality measures required for the product. A PBI contributes to an Increment only upon meeting the DoD. If unmet, that work **cannot be considered a Done Increment** and returns to the Product Backlog for future consideration.

**Sprint Review is not a mandatory gate to release.** An Increment may be delivered to users prior to Sprint Review once it satisfies the DoD and applicable release requirements.

### 2.2. A PBI Is Not Necessarily an Independent Increment in Every Respect

A **Product Backlog Item** is an item in the Product Backlog—whether a product capability, bug fix, improvement, or other needed work. A PBI can contribute a step forward; never assume moving a board card automatically gives the product a sufficiently high-quality Increment.

A **vertical slice** is a way of splitting work across needed layers—such as UI, logic, data, security, and testing—to deliver a usable/verifiable outcome. Teams can slice this way for early feedback instead of splitting strictly by technical layers.

For example:

| Split by Specialty, Finishing Only One Piece | Split Into Vertical Value Slices |
| --- | --- |
| "Create all enrollment database tables." | "Logged-in learner enrolls in **one free course with open seats**." |
| "Build every access-control API." | "Enrolled learner **opens the first lesson**, non-enrolled users are denied." |
| "Code the entire progress UI." | "Learner **resumes the right in-progress lesson** on one device per confirmed rule." |

Vertical slicing **does not permit cutting mandatory quality**. Even a small slice still needs access control, data handling, and risk-proportional testing.

### 2.3. Acceptance Criteria and DoD Complement Each Other

- **Acceptance criteria:** rules and outcomes **specific to one PBI**, e.g., "duplicate enrollment creates no extra record."
- **DoD:** quality standards **shared across the Increment**, e.g., "code integrated, required checks pass, permissions and data verified per risk."
- **Acceptance testing:** proving those business conditions via scenarios, data, and observation.

**Overlap** can occur. If an access-control PBI has the acceptance criterion "non-enrolled users cannot open lessons", while shared DoD requires testing related security constraints, one test suite can supply evidence for **both perspectives**.

> **Never call an item Done just because main acceptance criteria passed in isolation while integration tests or DoD criteria remain missing.**

## 3. Testing Should Start Before Coding

A team can prevent many defects by discussing **"what does right look like?"** before writing code. This aligns with Agile and practices such as **Acceptance Test-Driven Development (ATDD), Example Mapping, and Behavior-Driven Development (BDD)** when applied purposefully.

### 3.1. Three-Perspective Collaboration

A brief conversation can include:

1. **Product perspective:** what outcome do users need; which rules create value?
2. **Development perspective:** data, states, boundaries, dependencies, and possible technical failures?
3. **Testing/quality perspective:** normal, abnormal, boundary, and risk cases needing proof?

Example PBI:

> "As a logged-in learner, I want to enroll in an open free Java course to start learning."

Questions that build shared understanding:

- Does enrollment allow **the same person clicking twice**?
- Is there a capacity limit? Who gets the **last seat** when two requests arrive concurrently?
- Can unauthenticated users enroll?
- Does "enrollment succeeded" mean **immediate permission to open lessons**?
- If saving enrollment succeeds yet granting access fails, how is consistency handled?
- Can a learner have an existing enrollment in a canceled state?

These questions help business authority lock down required rules while flagging technical risks needing early tests.

### 3.2. Using Examples to Close Understanding Gaps

A short example table:

| Case | Initial State | Action | Expected Outcome |
| --- | --- | --- | --- |
| **Success** | Valid learner, not enrolled, course open with seats. | Confirm enrollment. | Exactly one valid enrollment and success response. |
| **Resubmit** | Learner already enrolled. | Resend request. | No duplicate record created; return fitting status. |
| **Course full** | Course full per confirmed rule. | Request new enrollment. | Do not exceed capacity; explain clearly. |
| **Unauthenticated** | No trusted learner identity. | Send request. | Deny unauthorized enrollment; prompt appropriate auth. |
| **Concurrent last seat** | Exactly one seat left, two valid requests. | Send near-simultaneously. | Do not exceed capacity; consistent outcomes. |
| **Inconsistent state** | Enrollment saved, lesson view access not yet granted. | Attempt to open lesson. | Detect discrepancy, handle via designed mechanism; no false success. |

This table is a **teaching example set**, not a substitute for product decisions. Confirm capacity, permission granting, and consistency rules before turning them into executable tests.

### 3.3. Writing Examples in Given–When–Then

```gherkin
Feature: Free course enrollment

  Scenario: Learner enrolls successfully
    Given Lan is logged in and not enrolled in "Introductory Java"
    And the course is open for enrollment with seats available
    When Lan confirms enrollment
    Then the system records exactly one valid enrollment
    And Lan receives a success response

  Scenario: Enrollment request is resent
    Given Lan already holds a valid enrollment for "Introductory Java"
    When Lan resends the enrollment request
    Then the system does not create an extra enrollment
    And Lan sees the enrolled status

  Scenario: Learner cannot enroll when course is full
    Given Nam is logged in and not enrolled in "Introductory Java"
    And the course is at capacity per business rules
    When Nam confirms enrollment
    Then the system does not record a new enrollment for Nam
    And Nam is notified that the course is full
```

**Gherkin is a language for describing examples**; it does not automatically become an executable test without step mappings, data, environment, and assertions. Likewise, BDD **is not merely writing Given–When–Then**; the core value is **jointly discovering and understanding behavior**.

## 4. Embedding Testing Across Every PBI's Lifecycle

A strategy can begin at **requirements clarification** and continue through post-deployment feedback.

| Moment | Verification Activity | Useful Outcome |
| --- | --- | --- |
| **Refinement / discovery** | Question rules, draft positive/negative examples, spot risks and dependencies. | Clear enough acceptance criteria; assumptions labeled. |
| **Slice planning** | Identify main paths, exceptions, test layers, data, and environments. | Plan capable of producing a DoD-compliant Increment. |
| **Design and coding** | Unit/component tests, TDD where fitting, logic and security reviews. | Fast technical feedback, fewer local bugs. |
| **Early integration** | API/integration/contract tests, schema and real-interaction verification. | Prevents isolated "green" code failing system-wide. |
| **Slice completion** | Selective acceptance/E2E tests, exploratory testing, risk-based non-functional checks. | User journey works, DoD criteria satisfied. |
| **Pre-release** | Verify quality policies, configs, data, rollback/roll-forward, observability. | Grounded basis for safely reaching users. |
| **Post-release** | Monitor errors, real behavior, performance, alerts, and feedback. | Reveals how well value hypothesis holds and any new issues. |

**Not every item must run every test type at the same depth.** What matters is **risk justification**, alignment with DoD, and catching defects early enough.

### 4.1. Treating Quality as Real Planned Work

When Developers pull a PBI, work estimates must account for:

- Clarifying business examples and data.
- Writing/updating tests.
- Writing or adjusting production code.
- Integrating and handling constraints.
- Verifying related permissions and data.
- Completing docs, observability, and operability if DoD requires.

Planning purely around **typing code**, then assuming "another QA team" will test later, risks queues, unfinished Increments, and inaccurate progress reporting.

### 4.2. Don't Wait for the Full System to Test

A strength of vertical slicing is **each part proves a useful behavior on its own**. Yet incremental integration also requires that adding new behavior **never breaks previously delivered behavior**.

For example, after adding "Enroll", the team must still verify "Browse courses." After adding "Open lesson", the team still checks both "Browse courses" and "Enroll"—using regression tests at appropriate layers, not necessarily manually re-running full UI journeys on every commit.

## 5. Multi-Layered Test Strategy: Fast Feedback and Sufficient Realism

There is no mandatory "70% unit, 20% integration, 10% UI" ratio for every product. The **testing pyramid** generally recommends many small, fast tests and fewer high-value cross-system checks. Other shapes, like the **testing trophy** or **testing honeycomb**, can fit depending on architecture and risk.

Choose **required confidence at reasonable cost and feedback speed**.

### 5.1. Layers and Distinct Purposes

| Layer / Test Type | Main Question | Example | Risk if Misused |
| --- | --- | --- | --- |
| **Unit** | Does one small rule work across cases? | Reject enrollment when course is closed. | Over-mocking, coupling tests to implementation details. |
| **Component/module** | Does a functional module work with few dependencies? | Enrollment service handles states and persistence. | Using fakes inconsistent with the real database. |
| **API/integration** | Do components, DB, queues, or services cooperate properly? | Prevent duplicate enrollment on concurrent API calls. | Testing only happy paths, skipping retries and concurrency. |
| **Contract** | Do integrating parties share schema and field semantics? | Permissions API returns defined status codes. | Syntactically valid contract while business behavior is wrong. |
| **End-to-end (E2E)** | Does a critical journey work across real boundaries? | Learner enrolls and opens private lesson. | Too many long, slow, easily flaky tests. |
| **Exploratory** | Are there unexpected bugs or unmodeled risks? | User switches accounts/networks while opening lesson. | Random clicking without charter goals or recorded observations. |
| **Security/accessibility/performance** | Is non-functional quality adequate for current risks? | No cross-user reads, keyboard operation, target load handled. | Superficial checkbox runs ignoring primary risks. |

**One bug does not need testing at every layer.** Pick the lowest layer that proves the rule, adding integration/E2E layers where real interactions must be proven.

### 5.2. Test Selection Flowchart

```mermaid
flowchart TD
    A["A behavior or risk needing verification"] --> B{"Verifiable via local rule?"}
    B -->|Yes| C["Fast-feedback unit/component test"]
    B -->|No or insufficient| D["Appropriate integration/contract test"]
    C --> E{"Real dependencies, user flows, or operational risks?"}
    D --> E
    E -->|Yes| F["Add targeted E2E / non-functional checks"]
    E -->|No| G["Rely on existing evidence"]
    F --> H["Exploratory testing and observation as needed"]
    G --> H
    H --> I["Evaluate DoD and remaining unverified gaps"]
```

This diagram is a **way of asking questions**, not a rigid algorithm. A **concurrent transaction consistency** risk may need an integration test early even when unit logic looks trivial.

### 5.3. Feedback Speed Is Also a Property of the Test Suite

A suite taking hours can discourage Developers from integrating frequently. Yet stripping slow tests just for a "fast green pipeline" erodes quality.

Balanced options include:

- Run a small, reliable check suite **on every local change**.
- Run relevant integration/contract tests on pull requests or at integration.
- Run broader regression suites on a fitting cadence, without delaying critical failure feedback until post-release.
- Optimize slow tests, test data, environments, and parallel execution where justified.
- Clearly distinguish **mandatory quality gates** from supplementary/exploratory measurements.

## 6. TDD Builds Small Slices With Fast Feedback

**Test-Driven Development (TDD)** is a hallmark XP practice, often described by the **Red → Green → Refactor** loop:

1. **Red:** write a test describing one small desired behavior, confirm it fails for the right reason.
2. **Green:** write just enough code to pass the test, without building unneeded future features.
3. **Refactor:** improve internal design without intentionally altering verified behavior.
4. Repeat, integrate early, and update tests when business rules intentionally change.

TDD does not replace acceptance criteria, exploratory testing, or integration checks. It is a **design and behavior feedback mechanism at the appropriate layer**.

### 6.1. Java 17 Example — Can a Learner Enroll?

Suppose business rules are confirmed:

- Only authenticated users may enroll.
- Already-enrolled users receive **ALREADY_ENROLLED**, creating no extra record.
- Closed courses reject new enrollments.
- Full courses reject new enrollments.
- Negative counts or negative capacity are disallowed.

We start with a **pure decision**, without directly writing to a DB:

```java
enum EnrollmentDecision {
    CAN_ENROLL,
    ALREADY_ENROLLED,
    UNAUTHENTICATED,
    CLOSED,
    FULL
}

final class EnrollmentPolicy {

    EnrollmentDecision evaluate(
            boolean authenticated,
            boolean alreadyEnrolled,
            boolean courseOpen,
            int capacity,
            int enrolledCount) {

        if (capacity < 0 || enrolledCount < 0) {
            throw new IllegalArgumentException("Invalid capacity or count");
        }
        if (!authenticated) {
            return EnrollmentDecision.UNAUTHENTICATED;
        }
        if (alreadyEnrolled) {
            return EnrollmentDecision.ALREADY_ENROLLED;
        }
        if (!courseOpen) {
            return EnrollmentDecision.CLOSED;
        }
        if (enrolledCount >= capacity) {
            return EnrollmentDecision.FULL;
        }
        return EnrollmentDecision.CAN_ENROLL;
    }
}
```

Example tests using **JUnit 5** (requires JUnit dependency in the project):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class EnrollmentPolicyTest {
    private final EnrollmentPolicy policy = new EnrollmentPolicy();

    @Test
    void learnerCanEnrollWhenCourseIsOpenAndHasSpace() {
        assertEquals(
            EnrollmentDecision.CAN_ENROLL,
            policy.evaluate(true, false, true, 30, 29));
    }

    @Test
    void repeatRequestDoesNotCreateNewEnrollment() {
        assertEquals(
            EnrollmentDecision.ALREADY_ENROLLED,
            policy.evaluate(true, true, true, 30, 30));
    }

    @Test
    void courseAtCapacityRejectsNewEnrollment() {
        assertEquals(
            EnrollmentDecision.FULL,
            policy.evaluate(true, false, true, 30, 30));
    }

    @Test
    void unauthenticatedLearnerCannotEnroll() {
        assertEquals(
            EnrollmentDecision.UNAUTHENTICATED,
            policy.evaluate(false, false, true, 30, 1));
    }

    @Test
    void negativeCountsAreInvalid() {
        assertThrows(IllegalArgumentException.class,
            () -> policy.evaluate(true, false, true, 30, -1));
    }
}
```

In a real TDD session, **each test is written and run before its matching implementation**, growing code incrementally. This lesson shows the finished code so learners see the rules clearly; do not mistake it as an instruction to type all production code before writing tests.

### 6.2. What Do These Unit Tests Not Prove?

This method **does not persist enrollments** and has no DB atomicity. Even when `enrolledCount == capacity - 1` passes, **two concurrent requests** can both read "one seat left" and both write, exceeding capacity.

Hence we must add **integration tests** for actual persistence with the DB/transaction or concurrency controls. Also check:

- One learner sends two concurrent requests → does not create two records.
- Two learners compete for the last seat → capacity is not exceeded.
- Retry after timeout → idempotency follows policy.
- Lesson access is granted only once enrollment status is valid.
- DB unavailable → never falsely confirms success or leaves invalid data.

That is why **good unit tests are necessary yet insufficient** to declare an entire Increment Done.

## 7. Integration and API Contract Testing per Increment

At the product level, bugs frequently emerge **between components**:

- Frontend misinterprets `ALREADY_ENROLLED`.
- Enrollment API returns success before DB commits properly.
- Lesson-access service reads enrollment status from a lagging replica/cache.
- User switches accounts while client retains stale course info from the old account.
- Access-grant event delivers twice and creates inconsistent state.

### 7.1. Testing Critical Boundaries

| Boundary | Check Examples |
| --- | --- |
| **UI → API** | Error fields, messages, and permission states interpreted accurately. |
| **Service → DB** | No duplicate enrollment, seat counts non-negative/within limits, proper transactions. |
| **Service → queue/events** | Duplicate/delayed/out-of-order messages handled per defined strategy. |
| **Service → Service** | Data contracts and API versions compatible; external errors handled. |
| **State → access control** | Only users holding valid permission at request time open private content. |
| **Deployment → schema** | Coexisting app versions do not corrupt data. |

**Contract testing** catches divergent interface expectations between two sides, yet a syntactically valid contract **does not replace verifying real business rules**.

### 7.2. Don't Mock So Much That You Hide Real Risks

Mocks shine in unit tests to isolate dependencies and stay fast. Yet if every test mocks DBs, queues, and permission services with "ideal" replies, teams miss **transaction, serialization, timing, and data-sync bugs**.

A balanced strategy:

- Unit tests for local logic.
- Integration tests with real components or faithful test doubles for **interaction risks**.
- Contract tests for interfaces with independent consumers.
- Selective E2E/acceptance tests for critical value journeys.

Choose production fidelity proportional to cost and risk; there is no need to spin up a full production clone on every unit test run.

## 8. Regression Testing: New Increments Must Not Break Existing Value

**Regression testing** detects unintended regressions in previously working behavior after code, config, data, or integration changes.

For example, adding "paid courses" might modify `LessonAccessPolicy` and accidentally block **free courses** that already worked. Regression checks can protect existing behavior:

- Learners enrolled in free courses still view private lessons.
- Non-enrolled users are still rejected.
- Resent enrollment requests create no duplicates.
- Existing lesson completion status is preserved.
- Older API payloads remain valid for active clients.

### 8.1. Regression Scope Map

One way to organize by change:

| Increment Slice | New Feature Testing | Regression Scope to Preserve |
| --- | --- | --- |
| **I1 — Browse courses** | Courses appear with accurate info and status. | Relevant auth/platform baseline flows. |
| **I2 — Enroll** | Success, resend, full, unauthenticated, concurrent. | I1 and auth integration. |
| **I3 — Open lesson** | Valid access, unauthorized denial, error handling. | I1, I2, and account switching. |
| **I4 — Resume learning** | In-progress, unstarted, lost access, inconsistent data. | I1–I3 and standard lesson-open flow. |
| **I5 — Paid courses** | Payment confirmation, new policy permissions, retries. | Free enrollment, lesson access, and prior progress. |

Every case need not run via UI. A strong regression suite blends **fast small tests** with **focused integration tests**.

### 8.2. Long-Lived Branches Delay Feedback

When a large feature lives on an isolated branch for weeks, parallel codebase changes cause painful merge conflicts and bugs. **Frequent integration**, small changes, feature flags (when fitting), and continuous regression checks reduce this risk.

Feature flags **never replace security**, nor excuse corrupt data states or skipping DoD. A feature toggled off for general users still needs policy-compliant verification to integrate safely.

## 9. CI and Continuous Testing: Creating Trustworthy Automated Feedback

**Continuous Integration (CI)** helps Developers integrate changes frequently and get feedback from automated checks. **Continuous Testing** means designing verification activities that run regularly across the lifecycle and on meaningful events, rather than bundling into a "final test phase."

Neither means **automating everything**. Human testing, product observation, security evaluation, and business conversations remain essential where risk requires.

### 9.1. Illustrative CI Pipeline

```mermaid
flowchart LR
    A["Small change"] --> B["Build and basic static checks"]
    B --> C["Unit/component tests"]
    C --> D["Needed integration/contract tests"]
    D --> E["Risk-based security/quality checks"]
    E --> F{"Ready to integrate?"}
    F -->|No| G["Fix bugs, re-check"]
    G --> B
    F -->|Yes| H["Integrate, produce verified build"]
    H --> I["Critical journey / release readiness checks"]
    I --> J["Observe and collect deployment feedback"]
```

This is an **illustrative pipeline architecture**, not a mandatory tool sequence. Some checks run in parallel, some before merge or after environment provisioning. Which step acts as a gate depends on **DoD, risk type, and organizational policy**.

### 9.2. How Should Teams React When the Pipeline Goes Red?

Teams need clear agreements:

- **Never normalize a chronically broken build**.
- Determine whether the root cause is a real bug or a flaky test, log it, and address it.
- Prioritize restoring integration health so subsequent changes get trustworthy feedback.
- If a mandatory quality gate fails, **do not mark the Increment Done** just to hit a date.
- Never disable tests merely to turn charts green without risk review and authorized sign-off.

Sometimes systems distinguish blocking vs. non-blocking failures per agreed policy; yet **non-blocking does not mean harmless** and still warrants attention.

### 9.3. Continuous Delivery and Continuous Deployment Differ

- **Continuous Delivery:** keeping software in a frequently releasable state with necessary controls.
- **Continuous Deployment:** automatically pushing qualifying changes to production per defined process.

A Scrum Team can create **multiple Increments per Sprint** and release whenever appropriate; no need to wait for Sprint Review. Yet "continuous" is never an excuse to bypass mandatory approvals or deploy unsafely.

## 10. Non-Functional Testing Must Start From the Very First Slice

Quality is not solely **functional behavior**. An increment can pass every happy path yet still leak data, corrupt records, or lock out users needing accessibility support.

### 10.1. Security and Privacy Risks

For a learning platform:

- **Authorization:** non-enrolled users cannot access private content by guessing URLs.
- **Data isolation:** user A cannot read/modify user B's progress.
- **Authentication:** never trust identity just because a client sends `learnerId`.
- **Data handling:** limit sensitive details in logs; protect tokens and enrollment states per policy.
- **Transactions:** never grant access before payment is reliably confirmed.
- **Input handling:** validate parameters and data boundaries affecting behavior.

These checks may combine **unit + integration + security tests** depending on context. If access control is a primary product risk, you cannot "save security testing for next Sprint" and call the current slice a usable Increment.

### 10.2. Accessibility and Usability

A "Start learning" UI might only be tested with a mouse on a large monitor, missing:

- Keyboard navigation.
- Control names/labels readable by assistive technologies.
- Clear communication of error states.
- Visibility and usability on small screens.
- Information conveyed not solely via color.

The team should adopt accessibility criteria matching the product and applicable standards (e.g., **WCAG** where required), testing early on new UI components instead of waiting until the whole app is built.

### 10.3. Performance and Reliability

If enrollment triggers slow queries, adding more courses or users degrades the experience. Performance verification can include:

- Measuring response time under **clearly defined load**, instead of saying "fast."
- Testing capacity and concurrent traffic proportional to product forecasts.
- Checking behavior when dependent services respond slowly or become unavailable.
- Evaluating retries and idempotency when requests arrive multiple times.
- Monitoring errors and response times post-deployment.

**Never impose a universal millisecond threshold** across every project; targets must stem from real needs, system capacity, and quality agreements.

## 11. Exploratory Testing Remains Essential Even With Strong Automation

**Exploratory testing** blends learning about the product, designing tests, and observing results on the fly. It catches bugs that pre-scripted suites miss.

### 11.1. A Purposeful Exploratory Testing Session

Example charter:

> **During this session on "Resume learning", hunt for bugs when learners switch accounts, lose connectivity, open two tabs, or switch devices—especially cases that might leak private lessons or overwrite progress.**

The tester can:

1. Seed data for two accounts with different permissions.
2. Open the same course in two tabs or on two devices.
3. Vary operation order: open lesson, mark complete, navigate back, log out.
4. Briefly drop network connectivity while saving progress.
5. Record **observations**, data, and reproduction steps.
6. Convert important defects into suitable automated tests where worthwhile.

A good exploratory session has **purpose and risk notes**, not "random clicking" followed by declaring the system fine.

### 11.2. When Should Newly Found Bugs Be Automated?

If a defect risks recurring and reproduces reliably, teams usually add a **regression test** at the proper layer. Not every finding needs a slow E2E test; often a small integration test protects the rule cleanly.

If the root cause involves **hard-to-test design**, that signals a need to revisit architecture or boundaries, not just add another test case.

## 12. Test Data and Environments Determine Reliability

A test can pass or fail due to **inconsistent test data**, shared environments, or shifting external dependencies—eroding Developers' trust in the suite.

### 12.1. Common Causes of Flaky Tests

- Tests depending on **execution order**, accounts, or records left by prior tests.
- Two tests modifying shared data concurrently.
- Using **fixed sleeps** instead of bounded condition waits.
- Depending on real-time clocks, timezones, or unstable generators.
- Flaky external network calls or connections.
- Running in parallel without resource isolation or state cleanup.
- UI tests relying on brittle CSS selectors unrelated to behavior.

### 12.2. Ways to Improve

| Problem | Practical Remedy |
| --- | --- |
| Data bleeding between tests | Independent fixtures, transaction rollbacks where fitting, controlled cleanup. |
| Clock-dependent tests | Inject controllable clocks; define time boundaries explicitly. |
| Unstable external APIs | Unit/contract tests with fitting test doubles, plus controlled integration tests. |
| Parallel runs colliding on resources | Isolated namespaces or dedicated resources, proper locking if needed. |
| Slow, flaky E2E | Prune duplicate E2E tests, fix selectors/condition waits, push checks down where reasonable. |
| Sensitive data in test environments | Generate synthetic data, anonymize/mask per policy, restrict access and logs. |

Never copy real learner data into test environments **without proper authorization and controls**. Quality cannot be bought by violating privacy.

### 12.3. Never "Fix" Flaky Tests by Ignoring Them Permanently

When an important test is persistently unstable, the team should:

1. Reproduce and separate app bugs from test bugs.
2. Identify root cause and fix the source of nondeterminism.
3. Log and manage remaining risk if temporarily quarantined.
4. Assign an owner and conditions to **restore the check**.

Ignoring tests without tracking **breaks the feedback loop**; it creates fake green builds while lowering confidence.

## 13. Testing Each Increment and Managing Release

Having a **DoD-compliant Increment** does not automatically mean opening the feature to all users. Per policy, teams may use staged rollouts, feature flags, canaries, or phased deployments to **reduce risk impact**.

### 13.1. A Layered Strategy

1. **Before integration:** code and change tests meet required conditions.
2. **At integration:** unit/integration/contract tests and fitting quality gates.
3. **Before enabling feature:** required E2E, permission, data, config, and recovery checks.
4. **During controlled rollout:** monitor errors, response times, and behavior by user cohort.
5. **Post-rollout:** review data, feedback, incidents, and improvements for the next Increment.

If feature flags **hide unfinished work** inside an internal deployment, clearly distinguish **safely integrated code** from **a feature meeting the Increment's DoD**. Flags neither fix missing tests nor replace backend authorization.

### 13.2. Example Post-Release Bugs

The team enables "Resume learning" for a learner cohort and discovers:

- Switching devices occasionally opens the wrong lesson.
- API returns stale progress when two saves occur close together.
- After logout, the browser cache still displays a private lesson title.

The team responds proportionally to risk: contain blast radius, fix the bug, assess data and permissions, add fitting reproduction tests, and learn from the incident. **Post-release feedback supplements pre-release testing**, never legitimizing skipped upfront controls.

## 14. Quality Accountability Inside the Scrum Team and Collaboration

### 14.1. Developers Share Accountability for Creating Usable Increments

In the **Scrum Guide 2020**, Developers are accountable for creating any aspect of a usable Increment each Sprint, including instilling quality by **adhering to a Definition of Done**.

"Developers" in Scrum **means more than code writers**. Specialists in testing, UX, analysis, data, or operations can belong to Developers when directly building the Increment.

This does not require everyone to share **identical testing expertise**. It means quality is **never a downstream handoff that other Developers can ignore**.

### 14.2. How Product Owner and Scrum Master Contribute

| Accountability | Contribution to Increment Quality | What Not to Misread It As |
| --- | --- | --- |
| **Product Owner** | Clarifies value, Product Backlog order, business rules, and scope trade-offs against goals. | Authority to unilaterally lower DoD to "temporarily accept" subpar software. |
| **Developers** | Designs, implements, integrates, tests, and builds a DoD-compliant Increment; self-manages collaboration. | Coding alone and waiting for QA to "do quality." |
| **Scrum Master** | Helps the team understand Scrum, improve effectiveness, and remove organizational impediments hurting Increment creation. | Task dispatcher or sole person accountable for fixing bugs. |
| **Stakeholders / users** | Provides feedback and validates usage results, limits, and business risks. | Replacing technical and quality verification responsibilities. |

If the organization defines a **minimum DoD**, the Scrum Team must adhere to it. When multiple Scrum Teams work on one product, they must **mutually define and adhere to a shared DoD**. Acceptance criteria vary per PBI, yet **the meaning of Done for one product must remain transparent**.

### 14.3. Avoid Creating a "Mini-Waterfall" Inside a Sprint

An anti-pattern:

```text
Days 1–5: Business Analyst clarifies everything
Days 6–9: Developers write code
Day 10: QA tests everything
Day 11: Pile-up bug fixing
Day 12: Integration
Day 13: Sprint Review
```

When discrepancies appear only in the final days, risk to the Sprint Goal and DoD spikes. A healthier collaboration rhythm:

- Product, engineering, and testing perspectives clarify items early together.
- Developers build **small vertical slices continuously**, integrating and verifying daily where appropriate.
- When defects surface, collaborate to fix immediately rather than bouncing cards across queues.
- Daily Scrum inspects progress toward the Sprint Goal and adapts the Sprint Backlog.
- Sprint Review inspects a **real Increment**, not a staged demo hiding bugs.

## 15. End-to-End Scenario: Four Increments of an Online Learning Platform

Suppose the Product Goal is:

> **Learners can independently find a Java course, enroll, and resume studying with reliable access control and progress data.**

The team chooses to deliver **vertical value slices**. Milestones I1–I4 below illustrate **learning and delivery order**, not a rigid rule forcing one Sprint or one release per slice.

### 15.1. Slice and Testing Map

| Illustrative Increment | Learner Value | Functional and Integration Tests | Quality to Protect |
| --- | --- | --- | --- |
| **I1 — Browse courses** | View Java course info and open enrollment status. | Course list, details, empty data, nonexistent course handling. | No private content leaks, clean display, clear error behavior. |
| **I2 — Free enrollment** | Enroll validly and get accurate feedback. | Already enrolled, full, unauthenticated, concurrent, persistence. | No duplicate/over-capacity records, consistent permissions and data. |
| **I3 — Open first lesson** | Enrolled users open private content. | E2E enroll → open lesson; valid/invalid permission tests. | No unauthorized access; I1–I2 regression passes. |
| **I4 — Resume learning** | Return to right in-progress lesson after leaving. | In-progress, unstarted, multi-tab, expired access. | No overwritten progress, no data leaks; I1–I3 regression passes. |

At each slice, the team applies a **clear shared DoD**. Specific checks vary with risk, yet I2 cannot be called Done if persistence fails, nor I3 called Done if non-enrolled users still open private lessons.

### 15.2. Critical End-to-End Scenarios

A journey-level test might be expressed as:

```gherkin
Feature: New learner onboarding journey

  Scenario: Enroll and open first lesson
    Given Lan is logged in and not enrolled in "Introductory Java"
    And the course is open with seats available
    When Lan enrolls successfully in the course
    And Lan chooses to open the first lesson
    Then Lan views private lesson content per valid permissions

  Scenario: Another account cannot reuse Lan's access
    Given Lan is validly enrolled in "Introductory Java"
    And Nam is logged in without enrolling in that course
    When Nam requests the private lesson via Lan's direct link
    Then the system denies private content to Nam
```

These are **representative scenarios**, not the full test suite. Many conditions like capacity limits, network drops, post-unenrollment access, or concurrency belong at lower/integration layers if more effective.

### 15.3. When Is a Slice Small Enough?

A good slice usually:

- Carries clear **value or a learning hypothesis**.
- Has verifiable scope and acceptance criteria.
- Crosses the needed components to yield a real outcome.
- Does not **hide mandatory testing** into a later slice.
- Has clear enough risks and dependencies to plan.
- Integrates with prior product work and can meet DoD.

If "build the entire progress system" is too huge, the team can deliver **"save and reopen an in-progress lesson on one device"** first—provided selection rules neither lose data nor grant wrong permissions and still fit the product goal.

### 15.4. What If a Slice Does Not Finish Within a Sprint?

Do not relabel status to report Done. In Scrum, a PBI failing DoD **does not contribute to a completed Increment**. The Scrum Team stays transparent about work completed, why DoD was missed, impact on the Sprint Goal, and next steps. The Product Owner re-evaluates Product Backlog ordering; Developers improve slicing and testing habits.

**The goal is not finishing every initially planned card, but delivering real value and learning promptly while keeping quality intact.**

## 16. Measuring Continuous Quality Without Chasing "Test Counts"

Measurement helps teams spot systemic issues and verify improvement impact, never to rank individuals.

| Signal Group | Practical Question | Example |
| --- | --- | --- |
| **Done evidence** | Do PBIs/Increments genuinely meet DoD? | Count of items lacking mandatory checks at Sprint end. |
| **Feedback speed** | How quickly do Developers spot post-change bugs? | Time for pipeline to return useful results. |
| **Test reliability** | Are green/red signals trustworthy? | Flaky test rate, reruns without code fixes. |
| **Escaped defects** | Do critical bugs appear after delivery? | Access leaks, lost data, regression incidents. |
| **Rework** | Are we fixing lots due to misunderstood specs or late integration? | Items bounced back from late-stage bugs. |
| **Flow** | Is work stalling in testing or integration? | Work item age, cycle time, WIP. |
| **Learner outcome** | Does technically correct software help users? | Enrollment completion rate, lesson resume rate, course completion. |

### 16.1. Avoiding Arbitrary Metric Interpretation

Example across two roughly comparable experimental periods:

| Hypothetical Signal | Before Improvement | After Improvement |
| --- | ---: | ---: |
| Mainline pipeline feedback time | 45 minutes | 12 minutes |
| PBIs blocked in testing > 3 days in period | 7 | 3 |
| Severe authz bugs escaping to production in period | 2 | 1 |
| Median cycle time of comparable PBIs | 10 calendar days | 7 calendar days |

These figures are **purely illustrative**. They do not prove faster pipelines **alone** cut cycle time or bugs. Inspect PBI types, sample sizes, team capacity, metric definitions, and concurrent changes.

Likewise:

- **High code coverage** does not guarantee tests check the right behavior or risks.
- **Many tests** do not guarantee better bug detection.
- **Zero reported bugs** can stem from too few users or blind observability.
- **Higher throughput** does not automatically mean higher quality or value.

### 16.2. Tracking Residual Risks

A concise pre-DoD check note:

```text
Increment/PBI: Free course enrollment

Verified:
- Normal enrollment and repeat-request rules.
- API + DB integrated in verification environment.
- Non-enrolled users cannot open private lessons.
- Related regression checks pass.

Unverified or risks:
- Last-seat contention across two concurrent requests.
- Retry after timeout during DB error.

Decision:
- If these checks are mandatory DoD/risk criteria,
  do not mark PBI Done yet; add checks and resolve.
- If an assumption is unclear, clarify with authority,
  adjust plan and scope transparently.
```

This is a **discussion template**, not a default DoD for every project. Never treat logging "known risks" as permission to skip mandatory quality conditions.

## 17. Common Pitfalls When Testing Increments

### Pitfall 1 — "First release is just an MVP, no need for thorough testing"

An MVP can be small to learn fast, yet must never violate access control, lose data, or cause unsafe side effects. **Functional scope can shrink; required quality standards still apply.**

**Fix:** pick small valuable slices and verify per risk from day one.

### Pitfall 2 — Splitting Sprints by department: backend first, QA last

Parts stay unintegrated, bug feedback piles at the end. Everyone looks busy yet no usable Increment exists.

**Fix:** organize around value slices, collaborate on testing alongside Developers, finish small flows one by one.

### Pitfall 3 — Writing acceptance criteria after coding ends

Criteria easily turn into descriptions of **what was coded**, rather than **what users actually need**.

**Fix:** discuss examples early, clarify counter-examples, and update when new evidence emerges.

### Pitfall 4 — Unit tests are green so integration tests are skipped

Authorization, concurrency, and DB state defects live at **boundaries**. Testing pure functions never proves the database handles transactions properly.

**Fix:** add focused integration/contract tests targeting interaction risks.

### Pitfall 5 — Writing too many E2E tests

Long, flaky, slow UI suites degrade feedback speed.

**Fix:** keep few E2E tests for core journeys; verify most rules at unit/component/API layers where fitting.

### Pitfall 6 — QA as the sole "gatekeeper"

Developers offload quality to one tester and pull new work even as test queues grow.

**Fix:** Developers share Increment accountability; testing specialists help design strategy, data, and risk exploration rather than carrying quality alone.

### Pitfall 7 — Ignoring flaky tests to keep CI green

CI dashboards look pretty while Developers lose reliable failure signals.

**Fix:** fix nondeterminism root causes; limit and actively manage test quarantine if genuinely needed.

### Pitfall 8 — Testing only normal behavior

Happy-path enrollment works, yet retries, last-seat races, or another user hitting old URLs cause critical defects.

**Fix:** clarify edge cases and risks right in refinement; pick the right test layers.

### Pitfall 9 — Counting "code complete" as a Done Increment

If DoD lacks mandatory checks, the item is unfinished per Scrum, even if programmers or the Product Owner want rosy progress charts.

**Fix:** preserve honest status terminology, plan all work to quality completion, never lower DoD mid-Sprint to dodge defects.

### Pitfall 10 — Measuring only test counts and code coverage

A team can hit high coverage yet lack access-control or concurrent data tests.

**Fix:** combine evidence of behavior, quality attributes, escaped bugs, flow, and outcomes; use coverage to spot gaps, not as an end goal.

### Pitfall 11 — Testing each Increment separately without testing them together

I2 passes alone, I3 passes alone, yet combined they fail.

**Fix:** every Increment must be verified to **work alongside prior Increments**; maintain integration and regression checks.

### Pitfall 12 — Checking bugs only at Sprint Review or post-production

Teams wait until a showcase to discover integration errors, missing data, and wrong rules.

**Fix:** check multiple times daily in short feedback cycles; Sprint Review inspects product and context, **never serving as the first test point**.

## 18. Practice Exercises

### Exercise A — Designing a Test Suite for an Increment Slice

PBI:

> "As a logged-in learner, I want to enroll in an open free Java course so I can learn immediately."

Create:

1. **Six acceptance criteria** with observable outcomes: normal case, resend, full capacity, unauthenticated, last-seat contention, and one data error.
2. **Four unit tests** for local rules.
3. **Two integration tests** involving DB or concurrent transactions.
4. **One E2E test** for the journey enroll → open lesson.
5. **Two non-functional checks** covering permissions and data.
6. A table distinguishing **what belongs to shared DoD** versus PBI-specific criteria.

**Hint:** avoid stuffing every case into E2E. If capacity or idempotency rules remain vague, flag them as assumptions and seek confirmation before locking test outcomes.

### Exercise B — Separating Per-Increment Tests From Regression

The team has delivered:

- **I1:** browse courses.
- **I2:** free enrollment.
- **I3:** open private lesson.

Next up is **I4: resume in-progress lesson**.

Answer:

1. Which new I4 behaviors need verification?
2. Which I1–I3 cases must keep working?
3. Which tests belong at unit, API/integration, and E2E layers?
4. If progress saves across two devices, what new risks appear?
5. If DoD fails because an authorization test fails, how must I4's status be reported?

**Guidance:** new and regression checks complement each other; call an Increment Done only when applicable quality criteria pass.

### Exercise C — Reading a CI Pipeline

Pipeline output:

```text
Build: PASS
Unit tests: PASS
Integration tests: FAIL (duplicate enrollment)
UI smoke test: PASS
Security permission check: NOT RUN
```

Answer:

1. Can the enrollment Increment be declared Done? Why or why not?
2. Why does a green UI smoke test not override the integration failure?
3. Where should the team inspect the duplicate-enrollment root cause?
4. Which steps must rerun after fixing?
5. What must change in the pipeline or DoD if permission checks are mandatory yet went unexecuted?

**Hint:** one failing or unrun mandatory check cannot be masked by other green checks. Report true status and resolve before declaring Done.

### Exercise D — Designing an Exploratory Testing Session

Scenario: learners can **resume an in-progress lesson** across multiple devices.

Write a **test charter** including:

- Exploration goal.
- Context/input data.
- At least five operation variations (account switch, network drop, two tabs, two devices, expired access).
- How to document reproducible bugs.
- Security or data risks to watch.
- One automated regression test you would add if a real defect surfaces.

Avoid writing "test all cases"; explain **why the chosen scenarios carry risk**.

### Exercise E — Improving a Team Bottlenecked at Testing

A Scrum Team runs two-week Sprints. At Sprint end, Developers report 12 PBIs coded, yet only three reach DoD because most await integration testing.

Propose a multi-Sprint experiment plan covering:

1. Problem and suspected root causes to verify.
2. How to slice into **vertical slices** and limit work in progress (WIP).
3. Collaboration rhythm across product, Developers, and testers.
4. Tests to run earlier and CI improvements.
5. How to protect the Sprint Goal and DoD.
6. **Flow, quality, and outcome** metrics for evaluation.
7. Criteria to keep, adjust, or stop the experiment.

**Guidance:** reducing WIP and testing early can finish more high-quality slices, yet must be verified by data—never judge success merely by cards changing columns.

### Exercise F — Evaluating Quality Data Without Jumping to Conclusions

During an experiment period, the team reports:

- Faster pipeline feedback.
- Lower median cycle time.
- Automated test count nearly doubled.
- One severe authorization bug still escaped to production.
- Course completion rate did not visibly change.

Analyze:

1. What shows **signs of improvement**?
2. What remains **unproven** regarding quality and value?
3. Which layer or rule gap does the authorization escape suggest?
4. Why does doubling test counts not mean doubling quality?
5. What extra data and follow-up experiments are needed?

### Self-Check Table

| Question | Sign of True Understanding |
| --- | --- |
| What does building testing into every increment mean? | Each slice carries evidence of behavior, integration, quality, and relevant regression. |
| How does an Increment differ from code complete? | Must be usable, work with prior slices, and satisfy DoD. |
| How do acceptance criteria differ from DoD? | One is item-specific; the other is the quality commitment bound to the Increment. |
| Do unit tests replace integration tests? | No; DB/API/permission boundaries need risk-proportional verification. |
| Does green CI guarantee zero bugs? | No; only what was actually checked and passed. |
| Is exploratory testing needed? | Often vital to uncover risks unmodeled in automated checks. |
| When does non-functional testing start? | From risk identification in the very first slice, never deferred by default to project end. |
| Who is accountable for quality in Scrum? | Developers share accountability for creating a DoD-compliant Increment. |
| How should improvements be measured? | Done evidence, feedback speed, escaped bugs, flow, and outcomes; not test counts alone. |

## 19. Core Takeaways

1. **Testing is part of every Increment**, not a phase detached from development. Small slices must exhibit **correct behavior, sufficient quality, clean integration, and non-regression**.
2. **Acceptance criteria** clarify what a PBI must do; **Definition of Done** clarifies the quality bar every Increment must meet. They complement each other and can share verification evidence.
3. **Clarifying examples early** across product, development, and testing perspectives cuts misunderstandings before code appears.
4. **Unit, component, integration, contract, E2E, exploratory, and non-functional checks** target different risks; pick appropriate layers rather than chasing fixed percentage formulas.
5. **TDD and CI** shorten technical feedback loops, yet do not replace user journey checks, permissions, data integrity, or hunting new risks.
6. **Regression testing** guards existing value as each new slice integrates. System growth must never break prior Increments.
7. **Reliable test data and environments** matter as much as test count. Flaky tests must never be ignored indefinitely just to keep pipelines green.
8. **Developers share quality accountability**; Product Owner clarifies value and rules, Scrum Master helps the team use Scrum effectively, and stakeholders give feedback.
9. **Controlled release and observation** supplement pre-release testing; never treat production as the sole place to catch known permission/data bugs.
10. **Measure value, quality, and flow together** to verify whether an improvement actually works rather than just inflating test counts or Done cards.

When starting any increment slice, ask:

> **"What evidence will prove the new behavior works, the product stays safe, and existing behaviors continue working?"**

## References

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Increment, Definition of Done, Developer accountability, events, and inspect–adapt mechanisms.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — working software, early and frequent delivery, technical excellence, and feedback.
- Kent Beck, *Test-Driven Development: By Example* (2002), Addison-Wesley — Red–Green–Refactor cycle and test-driven design.
- Kent Beck and Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd edition (2004), Addison-Wesley — TDD, CI, refactoring, and agile engineering practices.
- Martin Fowler, [The Practical Test Pyramid](https://martinfowler.com/articles/practical-test-pyramid.html) — test layering and automation trade-offs.
- Martin Fowler, [Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration and automated verification.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/) — expressing business examples with Given–When–Then.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — WIP, cycle time, work item age, and workflow management.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — risk-based web application security testing reference.
- [W3C — Web Content Accessibility Guidelines (WCAG)](https://www.w3.org/WAI/standards-guidelines/wcag/) — accessibility requirements and testing techniques.

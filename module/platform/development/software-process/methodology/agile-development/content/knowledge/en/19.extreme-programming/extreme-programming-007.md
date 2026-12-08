# Test-Driven Development and Automated Feedback

## 1. Why Does Adaptive Software Development Need Short Technical Feedback Loops?

A Scrum Team building an online learning platform wants learners to return to their active lesson. The team adds a "Resume Learning" button, updates the progress API, and deploys to staging. The UI works in the first demo, yet when a learner has completed the final lesson, the API returns a nonexistent lesson. When someone uses a direct link, the system occasionally skips the authorization check.

If those discrepancies surface only days later or after release, the team must reconstruct context, edit multiple areas, re-test, and possibly repair affected data. **The cost of late feedback** is not merely extra bug-fixing time: it erodes the ability to adapt to new needs.

**Test-Driven Development (TDD)** is an engineering practice closely tied to Extreme Programming (XP). With TDD, a developer starts with a small test describing desired behavior, observes it fail for the right reason, writes just enough code to pass the test, and then improves design while keeping tests green.

**Automated feedback** extends this idea beyond one machine: test suites, quality checks, continuous integration, and product monitoring supply early signals whenever a change violates confirmed expectations. Both layers reinforce each other:

- **TDD** drives thinking about behavior and design in tiny steps.
- **Automated testing/integration** catches repeated regressions, even when many people or components change together.
- **User feedback** confirms whether technically correct behavior actually creates product value.

XP is not just writing tests first; collaborative practices, continuous integration, refactoring, and small releases equip teams to **respond to change while preserving quality**. In Agile, this supports user stories, backlogs, Scrum, Kanban, and flow metrics rather than replacing product decisions.

> **Core idea:** Test-driven development is not about chasing a huge test-case count. It is a way to build feedback loops small enough to clarify required behavior, spot bugs early, and evolve design confidently.

## 2. What Is TDD, and What Lies Outside Its Scope?

TDD typically follows the **Red – Green – Refactor** cycle:

1. **Red:** write a new test for unmet behavior; run it and see it fail for the expected reason.
2. **Green:** write the smallest reasonable production change so the new test and related tests pass.
3. **Refactor:** improve code structure, remove duplication, clarify names, and preserve verified behavior.
4. **Repeat:** pick the next meaningful case and repeat the small loop.

~~~mermaid
flowchart LR
    A["One small behavior to build"] --> B["RED: Write test failing for right reason"]
    B --> C["GREEN: Write enough code to pass"]
    C --> D["REFACTOR: Improve design"]
    D --> E["Rerun relevant test suite"]
    E --> F{"Another important case?"}
    F -->|"Yes"| A
    F -->|"Not now"| G["Integrate, run broader checks, gather feedback"]
~~~

### Distinguishing the Three States

| Stage | What Must Be Observed | Warning Sign of Doing It Wrong |
|---|---|---|
| **Red** | Test fails because behavior is wrong, proving the test can catch the target defect | Test fails from missing dependency, broken config, or unrelated environment error |
| **Green** | New behavior passes without breaking previously verified behaviors | Tweaking assertions to look green, skipping failure cases, or disabling tests |
| **Refactor** | Design improves while observable behavior stays unchanged and tests stay green | Altering business rules without a new test or coupling tests to internal details |

A TDD cycle can take minutes, with no mandatory fixed duration. TDD does not demand writing the entire test suite upfront before any code exists; it is a sequence of **small consecutive steps**.

### TDD Differs from "Writing Tests Afterward to Boost Coverage"

Writing tests after code still adds value, especially for adding regression protection to legacy systems. Yet when tests come after all design choices, teams easily test how the existing code happens to work instead of asking "what behavior is truly needed?"

In TDD, the first test is an **executable statement of desired behavior**. It encourages designing an easy-to-use, easy-to-test interface rather than merely verifying whatever was already written.

### TDD Alone Does Not Guarantee Zero-Bug Software

A green unit test suite does not prove:

- APIs of two services stay compatible in an integrated environment.
- Authorization is enforced server-side in every scenario.
- Legacy data and migrations are safe.
- The system handles production load.
- Real users understand the UI and reach desired outcomes.

Hence TDD must combine with suitable test levels, Definition of Done, and product feedback. **Correctly tested behavior can still be a feature nobody needs.**

## 3. Selecting a Small Behavior from a User Story Before Coding

Example user story for a learning platform:

> As a learner with access to a linear course, I want to open the next lesson after what I have completed so I can keep studying without hunting through a list.

Before coding, the team clarifies:

- Does a **linear course** mandate sequential study?
- By what rule is a lesson counted **completed**?
- If zero lessons are completed, which lesson is next?
- If the final lesson is completed, what does the system show?
- Can an unauthorized user hit a direct URL?
- Can progress sources be missing or updated from multiple devices?

For the TDD example below, we **assume** a linear course has at least one lesson, lessons are numbered 1 to N, and `completedLessons` is the count of consecutive initial lessons completed. The method's sole purpose is determining the **next lesson number**, without checking permissions, storage queries, or device sync.

This boundary is intentional: a pure rule lends itself cleanly to unit testing; external behaviors need higher-level checks.

| Case | Input Data | Expected Result |
|---|---|---|
| None completed yet | completedLessons = 0, totalLessons = 3 | Lesson 1 |
| Completed first lesson | completedLessons = 1, totalLessons = 3 | Lesson 2 |
| Completed final lesson | completedLessons = 3, totalLessons = 3 | No next lesson |
| Progress exceeds lessons | completedLessons = 4, totalLessons = 3 | Reject invalid data |
| Course has no lessons | completedLessons = 0, totalLessons = 0 | Reject invalid input per example contract |

These rules are chosen **to learn TDD**, not as a mandatory rule for all learning platforms. For elective courses, conditional locks, or non-sequential progress, the team must adjust the model and tests.

## 4. Java/JUnit Example: Moving from Red to Green and Refactor

### 4.1. Red – Write a Test for the Clearest Behavior

Suppose the project uses Java and JUnit Jupiter (JUnit 5). First test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.OptionalInt;
import org.junit.jupiter.api.Test;

class LessonNavigatorTest {
    @Test
    void returnsNextLessonAfterFirstCompletedLesson() {
        LessonNavigator navigator = new LessonNavigator();

        OptionalInt actual = navigator.nextLesson(1, 3);

        assertEquals(OptionalInt.of(2), actual);
    }
}
~~~

To observe a test failing for wrong behavior, we can create a temporary stub **not yet satisfying the rule**:

~~~java
import java.util.OptionalInt;

public final class LessonNavigator {
    public OptionalInt nextLesson(int completedLessons, int totalLessons) {
        return OptionalInt.empty();
    }
}
~~~

When run, the test expects lesson 2 yet receives "empty." That is a **meaningful Red**. If a test fails only from missing JUnit or a package typo, fix the setup before using results to reason about behavior.

### 4.2. Green – Smallest Code Passing the Current Case

We can replace the implementation with:

~~~java
import java.util.OptionalInt;

public final class LessonNavigator {
    public OptionalInt nextLesson(int completedLessons, int totalLessons) {
        return OptionalInt.of(completedLessons + 1);
    }
}
~~~

The first test turns green. Yet this code **fails for the final lesson or invalid inputs**. TDD encourages picking the next concrete case instead of assuming one green test suffices.

### 4.3. Adding Tests to Drive Boundary Rules

Expand the test class to cover key cases:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.OptionalInt;
import org.junit.jupiter.api.Test;

class LessonNavigatorTest {
    private final LessonNavigator navigator = new LessonNavigator();

    @Test
    void startsAtFirstLessonWhenNoneCompleted() {
        assertEquals(OptionalInt.of(1), navigator.nextLesson(0, 3));
    }

    @Test
    void returnsNextLessonAfterFirstCompletedLesson() {
        assertEquals(OptionalInt.of(2), navigator.nextLesson(1, 3));
    }

    @Test
    void returnsNoNextLessonWhenCourseCompleted() {
        assertEquals(OptionalInt.empty(), navigator.nextLesson(3, 3));
    }

    @Test
    void rejectsProgressOutsideCourseBounds() {
        assertThrows(IllegalArgumentException.class,
                () -> navigator.nextLesson(4, 3));
        assertThrows(IllegalArgumentException.class,
                () -> navigator.nextLesson(-1, 3));
        assertThrows(IllegalArgumentException.class,
                () -> navigator.nextLesson(0, 0));
    }
}
~~~

Tests are added **case by case across consecutive TDD cycles**; the combined snippet shows the full contract after exploring boundaries.

### 4.4. Green and Refactor – Clean, General Implementation

~~~java
import java.util.OptionalInt;

public final class LessonNavigator {
    public OptionalInt nextLesson(int completedLessons, int totalLessons) {
        if (totalLessons < 1
                || completedLessons < 0
                || completedLessons > totalLessons) {
            throw new IllegalArgumentException("Invalid course progress");
        }

        if (completedLessons == totalLessons) {
            return OptionalInt.empty();
        }

        return OptionalInt.of(completedLessons + 1);
    }
}
~~~

This design avoids returning nonexistent lesson numbers and cleanly expresses completion with `OptionalInt.empty()`. Once green, variable names, input validation, or structure can be refactored **without altering behavior**.

Refactor only with reason: if the class is already clear, do not invent extra abstraction layers merely to prove a Refactor step happened.

### 4.5. What Should Each Test Prove?

- **Main case:** from 1/3 advances to lesson 2.
- **Start case:** from 0/3 opens lesson 1.
- **Completion boundary:** from 3/3 must not return lesson 4.
- **Invalid inputs:** negative progress, progress beyond total lessons, or non-positive lesson totals are rejected under the chosen contract.

This is solely a **unit test of pure logic**. It does not yet prove learners have valid permissions, progress saves properly, or the UI handles `OptionalInt.empty()` cleanly. Those require other test layers.

## 5. Properties of Useful TDD Tests

Not every automated test gives good feedback. Slow, flaky, cryptic, or over-coupled tests erode team trust.

| Property | Practical Meaning | Example |
|---|---|---|
| **Specific behavior** | Test clearly explains what must hold | "No next lesson after completing final lesson" |
| **Deterministic** | Same inputs yield identical results | Avoid reliance on random wall-clock timing |
| **Properly isolated** | Can rerun reliably, independent of other test ordering | Each test prepares its own state |
| **Fast at unit level** | Red–Green–Refactor loops stay uninterrupted | Avoid booting the entire app to test a pure function |
| **Easy to diagnose failures** | Name, assertions, and messages pinpoint broken behavior | Distinguish "unauthorized" from "no lesson" |
| **Not coupled to internals** | Can refactor while behavioral tests retain value | Do not assert exact call counts on private methods |
| **Capable of catching real bugs** | If behavior is intentionally broken, test turns red | Sanity-check signals by mutating expected behavior |
| **Maintainable** | Data builders and helpers stay clear without hiding business logic | Data names express learner state |

### Arrange – Act – Assert Pattern

A readable structure:

1. **Arrange:** prepare inputs and objects.
2. **Act:** invoke the behavior under test.
3. **Assert:** verify meaningful outcomes.

There is no rigid rule forcing exactly one assertion per test. Multiple assertions verifying one cohesive behavior can make sense. On the other hand, one sprawling test checking everything makes failures hard to diagnose.

### Testing Boundary Data Instead of Only the "Happy Path"

Think in **equivalence partitions** and **boundary values**: zero lessons, one lesson, final lesson, empty inputs, changed permissions, retried requests, concurrent requests. Avoid creating thousands of pointless tests. Pick key cases driven by **product risk** and past bug patterns.

## 6. Test Doubles: Using Fakes, Stubs, and Mocks at the Right Level

When software touches databases, emailers, or payment gateways, unit tests need fast, controllable isolation. **Test double** is the umbrella term for objects replacing or simulating a dependency during testing.

| Common Type | Role | When to Use |
|---|---|---|
| **Stub** | Returns canned data to put the system into a specific scenario | Simulate a closed course state |
| **Fake** | Working simplified implementation, such as an in-memory repository | Test domain logic independent of real database |
| **Mock** | Verifies interactions with a collaborator against expectations | Verify a notification event was requested |
| **Spy** | Records calls/info for post-action inspection | Confirm an external call happened per rule |

Terminology varies slightly across libraries. What matters is **distinguishing what is under test**: business outcomes vs. internal object interactions.

### The Problem of Over-Mocking

Suppose an enrollment test asserts `validateUser()` runs once, then `repository.save()` once, then `notifier.send()` once. When the team refactors while preserving external behavior, tests break solely because internal call ordering changed.

When users care about **avoiding duplicate enrollments and granting access only after conditions hold**, prefer asserting **observable state and outcomes**. Verify interactions only when the interaction itself is the contract—such as dispatching an email command after an event.

### Fakes Can Hide Real Database Differences

An in-memory repository does not faithfully simulate transactions, uniqueness constraints, locks, concurrent requests, or connection drops. A unit test passing with a fake does not prove two concurrent enrollment requests will avoid duplicate records. For critical rules, add **integration tests against real storage technology or an equivalent environment**.

## 7. TDD, ATDD, and BDD: Three Complementary Perspectives

**TDD** focuses on small coding and design steps. **Acceptance Test-Driven Development (ATDD)** emphasizes collaborating on acceptance criteria before implementation. **Behavior-Driven Development (BDD)** emphasizes expressing behavior through shared language and testable examples. They can work together without being full synonyms.

| Approach | Primary Question | Example |
|---|---|---|
| **TDD** | What behavior must a small code change exhibit? | `nextLesson(3, 3)` returns "no next lesson" |
| **ATDD** | How do Product Owner, Developers, and testers agree a story succeeds? | Authorized learner opens next lesson; outsiders are blocked |
| **BDD** | Can business scenarios be expressed as clear shared examples? | Given – When – Then for resume learning |

### Gherkin Example for the Same User Story

~~~gherkin
Feature: Resume learning on the course platform

  Scenario: Learner with access opens the next lesson
    Given the learner is signed in and has access to the linear course
    And the learner completed the first of three lessons
    When the learner selects "Resume Learning" on the course page
    Then the system opens the second lesson

  Scenario: Learner completed the final lesson
    Given the learner has access and completed all three lessons
    When the learner opens the course page
    Then the system displays a completed status
    And does not navigate to a fourth lesson

  Scenario: Unauthorized user
    Given the user lacks access to the course
    When the user requests a direct link to a lesson
    Then the server denies access to restricted content
~~~

These examples are **acceptance criteria** and need not all execute through a browser. Business rules can be verified via API/service tests while reserving end-to-end tests for core journeys. Avoid duplicating identical checks across every layer without gaining extra bug detection.

### From Acceptance Criteria to TDD Loops

One example—"learner completed three lessons"—can decompose into:

1. Unit test for the rule finding no next lesson.
2. Service test translating business state to the appropriate status.
3. API integration test verifying auth/permissions and HTTP response.
4. Focused UI test verifying completion notice and absence of broken links.

This illustrates **risk-based test tiering**, not a rule forcing four tests per acceptance criterion.

## 8. Automated Feedback Across Testing Layers

A strong feedback system does not stop at unit tests. It places checks where defects surface **close to the change** and stay easy to diagnose.

| Layer / Check Type | What Does It Protect? | Characteristics & Limits |
|---|---|---|
| **Unit test** | Small logic, boundaries, rules, state transitions | Fast, precise, yet typically blind to integration bugs |
| **Component / service test** | One service via public contract with controlled dependencies | Catches more than unit tests, yet differs from full environment |
| **Integration test** | Interaction with databases, queues, caches, external systems | Crucial for transactions/data; needs reliable environment |
| **Contract test** | Agreement between API/event provider and consumer | Cuts breaking changes across collaborating teams |
| **End-to-end test** | User journeys spanning multiple components | Valuable for core flows, yet slower and environment-sensitive |
| **Security checks** | Authorization, sensitive data, dependency, and config risks | Select methods via threat model and constraints |
| **Performance / reliability checks** | Latency, load handling, recovery | Requires suitable load models; does not replace functional tests |
| **Static analysis / build checks** | Compile errors, style rules, certain code defects | Fast yet never proves business behavior |

### The Test Pyramid Is a Heuristic, Not a Quota

A common strategy uses many fast low-level tests, fewer end-to-end tests, and targeted integration checks at risky boundaries. More important than diagram shape are **feedback cost, defect-catching power, and maintainability**.

Avoid routing every check through the UI merely because it "acts like a real user": slow, frequently changing UIs produce flaky tests. Equally, never skip end-to-end checks on vital journeys like granting course access after payment just because unit tests are green.

### Example Needing Integration Tests, Not Just Pure Unit Tests

The rule "at most one active enrollment per learner per course" can break when two concurrent requests both read "none exists" and then insert rows. A service method doing **check-then-insert** is rarely concurrency-safe.

Protecting this rule may require unique database constraints, transactions, or idempotency keys. Integration tests must verify two concurrent requests and how the system reports outcomes. This shows **unit-level logic and infrastructure reality need two distinct feedback loops**.

## 9. Continuous Integration (CI): Bringing Feedback from One Machine to the Shared Product

In XP, continuous integration helps members merge small changes frequently into a shared branch/build and detect discrepancies early. CI works when vital signals run automatically and failures trigger action—not merely when an organization boasts a pretty dashboard.

An illustrative feedback chain:

~~~mermaid
flowchart TD
    A["Small change + local unit tests"] --> B["Commit / integrate per team policy"]
    B --> C["Build + static checks"]
    C --> D["Unit tests"]
    D --> E["Integration / contract tests"]
    E --> F["Smoke test critical flows"]
    F --> G["Deployable artifact"]
    G --> H["Deploy / rollout when conditions met"]
    H --> I["Monitoring + user feedback"]
    C -. "Failure" .-> X["Raise signal, fix, and rerun"]
    D -. "Failure" .-> X
    E -. "Failure" .-> X
    F -. "Failure" .-> X
    X --> B
~~~

### Ordering Checks by Speed and Risk

A sensible layout runs **fast, stable, low-cost** checks first for quick feedback, followed by database or environment-heavy suites. Yet no single order fits every project. A super-fast security check can run early; a long load test might run on schedule or ahead of relevant changes.

### Example Commands for a Gradle Java Project

~~~text
# Illustrative example, depending on the project's Gradle setup
./gradlew test
./gradlew check

# On Windows, use the corresponding wrapper:
gradlew.bat test
gradlew.bat check
~~~

These commands only illustrate the idea. **Never assume the `check` task already runs every integration, security, or end-to-end suite**: projects must configure them explicitly. This lesson does not require running these commands to understand TDD.

### Acting When the Pipeline Turns Red

- Distinguish real code defects from environment hiccups or flaky tests.
- Prioritize fixing a broken shared build before piling more changes on top.
- Never skip tests or weaken assertions just to turn the build green.
- Treat overly slow or unstable pipelines as systemic problems needing improvement.
- Log and investigate recurring anomalies to raise signal quality.

**Successful CI does not equal released.** Delivery/deployment also depends on operational controls, data readiness, safety, business timing, and rollout decisions. Scrum's Definition of Done defines the quality bar for a complete Increment; release planning is related yet distinct.

## 10. Designing Reliable Feedback Loops: Fast Alone Is Not Enough

A suite finishing in three minutes yet failing randomly trains the team to ignore warnings. Conversely, a rock-solid suite running once every three days catches bugs too late. Balance **latency, signal quality, and actionability**.

### Three Properties to Observe

1. **Feedback latency:** elapsed time from change to learning there is an issue. Measure per stage if helpful.
2. **Signal quality:** when tests turn red, do they reflect real defects? Do tests fail randomly?
3. **Actionability:** do failure messages clarify enough for owners to diagnose and fix?

| Problem | Common Causes | Improvement Direction |
|---|---|---|
| Slow unit tests | Many tests unnecessarily boot the entire app | Extract pure logic; cut unneeded test dependencies |
| Flaky tests | System clock, network, shared data, run order, concurrency | Control time/data, use appropriate doubles, isolate state |
| Cryptic CI failures | Noisy logs, vague test names, missing failure details | Name tests by behavior; log safe diagnostic context |
| Green tests yet production bugs | Missing contracts, real data, or concurrency checks | Add integration/contract/risk-based tests and live monitoring |
| Pipeline too long | Every commit runs every heavy suite | Tier checks by risk while preserving mandatory quality gates |
| Team ignores red tests | Persistent flakiness without cleanup policy | Assign ownership to fix unreliable signals; keep coverage transparent |

### Keep Test Data Safe and Reproducible

Never place passwords, tokens, or real learner records into logs or test fixtures. Integration environments should use synthetic or properly sanitized data. Tests should clean or isolate state to avoid cross-test pollution. For time-dependent flows, **control the clock source** instead of assuming a test executes within a specific second.

### Handle Flaky Tests Responsibly

An occasionally failing test is no excuse to disable it forever. If temporary quarantine is needed to protect feedback, log the risk, owner, and restoration plan—and never mark an Increment Done while a mandatory DoD check remains unverified.

## 11. Using TDD to Drive Clean Design, Not Complex Structure

TDD exerts healthy design pressure: if an object is painful to test because it mixes database, HTTP, clock, and global config, it likely needs **business rules** separated from **infrastructure**.

For "Resume Learning":

- **Pure rules:** compute next lesson from validated progress info.
- **Permission rules:** determine whether learner has course access.
- **Service orchestration:** load progress, check permissions, apply rule, return status.
- **HTTP / UI:** map status into messages and navigation.
- **Infrastructure:** database, cache, logs, tracing, events, operations.

Each layer can be tested at an appropriate scope. Separation helps only if it **cuts coupling and clarifies behavior**. Never wrap every class in interfaces, factories, and fake repositories solely to call everything "testable."

### Refactoring vs. Changing Behavior

Changing "open next lesson" to "open latest incomplete lesson" is a **business behavior change**. Revisit acceptance criteria, write tests expressing the new behavior, and update code.

Renaming `completedLessons` to `completedCount` or extracting duplicate logic without altering observable results is **refactoring**. Unit tests should stay green; if tests break solely because a private method changed, the tests were over-coupled to internals.

### Where to Start on Untested Legacy Code?

In legacy systems, writing tests before every change is not always easy. A practical path:

1. Pick one small, risky, well-bounded behavior.
2. Capture current behavior with **characterization tests** where needed, separating what currently happens from what users want.
3. Introduce seams to isolate dependencies without booting the whole system.
4. Add tests for the new rule, edit minimally, and preserve regressions.
5. Improve structure step-by-step instead of rewriting everything at once.

**Characterization tests do not mean old behavior is right**; they show when an unintended change occurs. The Product Owner and domain experts still decide what to keep or fix.

## 12. Integrating TDD and Automated Feedback with Scrum, Kanban, and XP

### XP: Where TDD Operates Inside a Practice System

TDD builds feedback loops at the coding level. XP also promotes frequent integration, small increments, refactoring, collaboration, and high technical standards. Together, green tests make the next change **less risky**, letting teams respond to feedback without runaway fix costs.

### In Scrum: Tests Help Meet the Definition of Done

Scrum prescribes neither TDD nor specific tools, yet requires every Increment to satisfy the **Definition of Done**. Developers own quality and may adopt TDD, automated integration tests, reviews, or other techniques to meet DoD.

During Sprint Planning and refinement, stories need clear value and acceptance scenarios. During the Sprint, Developers can use Red–Green–Refactor per slice. Sprint Review inspects the Increment and product feedback; Sprint Retrospective adjusts testing and CI practices if quality or feedback speed slips.

If unit tests pass yet authorization checks required by DoD were skipped, the PBI is **not Done**. A Product Owner's nod at Review cannot override quality standards.

### In Kanban: Shrinking Review/Test Queues and Rework

A Kanban board reveals items queuing for review, testing, or deployment. TDD/CI cuts defect-discovery waits and avoids batching large changes. Teams can watch **WIP, cycle time, work item age, and throughput** to check if automated feedback helps items finish faster and more predictably.

What counts is **shortening start-to-Done time**, not just running more tests. An overly heavy, untiered pipeline can become a bottleneck itself.

### Preserve User Feedback Loops

TDD asks "does code follow assumed behavior?", whereas Sprint Review, product observation, and discovery ask "is that behavior worth building and genuinely useful?" Neither replaces the other. Agile products need both **technical correctness** and **market/user fit**.

## 13. Measuring Practice Effectiveness Without Turning Tests into Vanity KPIs

Metrics help spot bottlenecks or risks, yet must never rank individuals or reward gaming.

| Indicator | Helpful Question | Misreading to Avoid |
|---|---|---|
| **CI feedback time** | How soon after change do we get actionable signals? | Faster pipelines are better even when dropping vital checks |
| **Flaky test rate** | How many failures are unstable and untrusted? | Many green tests mean zero bugs |
| **Escaped defects** | Which risks did the test suite miss? | Counting bugs without weighing severity |
| **Red-build recovery time** | How fast does the team restore the feedback loop? | Chasing fewer red builds by running fewer tests |
| **Cycle time & work item age** | Are testing/integration creating long queues? | Blaming individuals for aging stories while ignoring dependencies |
| **Coverage** | Which lines ran during tests? | High coverage proves behaviors and requirements are right |
| **Mutation testing (if apt)** | Do tests detect small behavioral mutations? | High mutation score replaces integration/user tests |
| **User outcomes** | Does the Increment actually improve learning? | Equating more green tests with higher value |

### Coverage Is a Signal, Not the Ultimate Goal

100% line coverage can still miss what matters most: two concurrent enrollment requests, unauthorized API routes, legacy data quirks, or duplicate payment callbacks. Conversely, high-quality tests targeting top risks yield far more value than padding coverage on trivial code.

**Measurement matters when it informs design and process adjustments**, never when it forces developers to add meaningless assertions.

### Combining Technical Feedback and Flow Data

Suppose before improvement, integration bugs surfaced after three days; after adding contract tests to CI, API incompatibilities appear the same day. That is a positive signal if:

- Checks do not trigger excessive false alarms.
- Cycle time or bug-fix duration genuinely drops.
- Production bugs do not rise.
- The team keeps delivering useful Increments meeting DoD.

Avoid drawing firm conclusions from a couple of weeks if item types, staffing, or architecture shifted sharply. Watch **trends with context** and keep experimenting.

## 14. Common Anti-Patterns in TDD and Automated Feedback

| Anti-Pattern | Why It Hurts | How to Improve |
|---|---|---|
| Writing lots of tests at the end and calling it TDD | Lacks test-driven design feedback loop | Start from one small behavior: Red–Green–Refactor |
| Treating environment-broken tests as a valid Red step | Fails to verify behavior | Fix setup first; test must fail for the right reason |
| Changing assertions to pass instead of fixing product code | Hides defects | Re-verify behavioral contract with domain experts |
| Writing huge implementations for one test | Hard to isolate errors and refactor | Work in small verifiable slices |
| Coupling tests tightly to private methods and internal call counts | Refactorings break tests needlessly | Test observable outcomes and contracts |
| Mocking every database and API | Misses transactions, contracts, concurrency | Add integration tests matching real risks |
| Pushing all tests through the UI | Slow and flaky; hard to pinpoint failures | Tier across unit, integration, contract, and E2E |
| Having only unit tests and claiming security | Misses API/environment permission gaps | Threat-based security and integration tests |
| Ignoring red CI | Erodes signal trust; defects pile up | Restore shared build; fix flakiness and root causes |
| Disabling tests long-term to make release | Loses regression safety; may violate DoD | Expose risks; fix instead of hiding |
| Running thousands of slow tests after every tiny edit | Late feedback; blocks flow | Tier suites and run fast checks first |
| Chasing 100% coverage | Adds hollow tests without necessarily cutting bugs | Focus on key behaviors and high risks |
| Doing TDD without talking to users | Can build the wrong thing flawlessly | Pair with ATDD/BDD, Sprint Review, discovery |
| Aimless excessive refactoring | Adds churn, risk, and cost | Refactor in small steps when design clearly improves |

### "Green Tests" Does Not Mean a Completed User Story

A story can span UI, API, access control, data, and ops. If individual helpers have green unit tests yet the journey remains unintegrated, the team still lacks a DoD-compliant Increment. DoD is Scrum's quality commitment; acceptance criteria describe story behavior; CI and test tiers are means to satisfy them.

## 15. Hands-On Exercise: Practicing TDD for Free-Course Enrollment

### 15.1. Context

An online learning platform has a user story:

> As a signed-in learner, I want to enroll in an open free course so I can start learning without contacting support.

The product owner clarifies **illustrative** rules:

1. An eligible learner and open course allow successful enrollment.
2. One learner can hold at most one active enrollment for the same course.
3. Courses closed for enrollment reject new enrollments.
4. Unauthorized users cannot use API paths to enroll on another account's behalf.
5. If requests repeat due to slow networks, results remain consistent with no duplicate active enrollments.

### 15.2. Learner Tasks

1. Pick **one smallest rule** suitable for writing a unit test first—e.g., closed courses reject enrollment.
2. Write the test name and **Arrange – Act – Assert** steps expressing the rule.
3. Describe how **Red** should fail, what minimal **Green** change passes it, and what **Refactor** can improve without changing behavior.
4. Choose the next edge case for the next TDD cycle.
5. Separate **what unit tests can verify** from **what needs integration tests**, especially preventing duplicates under concurrency.
6. Write at least two Gherkin examples for domain experts to confirm.
7. Propose a simple CI pipeline and explain which stage gives the fastest feedback.
8. Name **two guardrails** and one feedback metric checking whether the new approach protects value.

### 15.3. Suggested Solution Hints

**First unit test:** "When a course is closed, an otherwise valid learner enrollment request is rejected." Arrange a course with CLOSED status, invoke the enrollment rule, assert rejection and no access-grant decision emitted.

**Red:** current implementation does not check course status so it returns success instead of rejection. **Green:** add status check returning appropriate rejection. **Refactor:** clarify status representation, extract readable helper if reducing duplication, keep tests green.

**Next cycles:** open course; learner already enrolled; unauthorized learner; duplicate request. For duplicate prevention, unit tests verify logic when the repository reports "already exists," yet **cannot prove** safety when two concurrent transactions both see "not yet present." Database integration and concurrency testing under a consistent design are required.

**Example acceptance criteria:**

~~~gherkin
Feature: Free course enrollment

  Scenario: Valid enrollment
    Given the learner is signed in and eligible
    And the free course is open for enrollment
    And the learner has no active enrollment for the course
    When the learner confirms enrollment
    Then the system holds exactly one active enrollment
    And the learner receives study access per policy

  Scenario: Repeated enrollment request
    Given the learner already has an active enrollment for the course
    When the learner resends the enrollment request for the same course
    Then the system does not create a duplicate active enrollment
    And responds with an appropriate status

  Scenario: Course closed for enrollment
    Given the free course is no longer accepting enrollments
    When the learner submits an enrollment request
    Then the system rejects creating a new enrollment
    And grants no additional study access
~~~

**Suggested pipeline:** compile & static checks → unit tests → integration/contract tests with real database → select critical flow checks → package → deploy when conditions pass. Fastest feedback comes from the fast, reliable unit suite without dropping mandatory gates to shrink runtime.

**Guardrails:** never grant improper access; never duplicate or corrupt active enrollment data. **Technical metric:** time from change to CI catching mismatches; also watch flaky tests, production bugs, and cycle time. **Outcome:** percentage of eligible learners successfully enrolling and opening lesson one, defined and measured with a clean denominator.

No single class layout or mock tool is uniquely right here. Prioritize **behavioral contracts, risk verification, and reliable feedback**.

## 16. Checklist for Applying TDD and Automated Feedback

- [ ] Does the team understand the **beneficiary, desired behavior, and acceptance criteria** before writing tests?
- [ ] Do TDD loops start with **one small case**, not a full upfront implementation?
- [ ] In Red, does the test fail **for the right reason**?
- [ ] In Green, do the new test and related tests **all pass**?
- [ ] Does Refactor preserve behavior, keep tests green, and genuinely clarify design?
- [ ] Do test names and assertions express **observable outcomes**, avoiding tight coupling to internals?
- [ ] Were **boundaries, invalid inputs, permissions, and high-risk scenarios** checked?
- [ ] Are test doubles used intentionally without masking real transaction/API flaws?
- [ ] Are unit, integration, contract, E2E, and security checks tiered by **risk and feedback cost**?
- [ ] Are automated tests repeatable, properly isolated, and free of sensitive data leaks?
- [ ] Does CI deliver fast, diagnosable signals acted upon when red?
- [ ] Are flaky tests tracked and fixed rather than silenced indefinitely?
- [ ] Are stories/Increments marked Done only upon **meeting DoD**, not just green unit tests?
- [ ] Does the team distinguish **technical feedback** from **user value feedback**?
- [ ] Are Scrum, Kanban, and XP combined to support **incremental delivery and continuous improvement**?
- [ ] Are coverage, test counts, and velocity kept free from **ranking individuals or gaming reports**?
- [ ] Does the team learn from escaped production defects and strengthen tests at the appropriate level?

**Key takeaway:** **TDD** uses the **Red–Green–Refactor** cycle to design and guard each small behavior; **automated feedback** across multi-layer tests and continuous integration exposes deviations early on the shared product. Both must combine with **Definition of Done, user feedback, and workflow management**. Together, XP's engineering practices help Agile not only deliver frequently, yet **change safely, learn quickly, and sustain verifiable quality**.

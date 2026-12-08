# Unit Testing and the Automated Feedback Foundation

A team developing a coding learning platform is assigned the **"Resume In-Progress Lesson"** feature. A programmer updates the rule for selecting the next lesson, tests it manually on the UI, and sees everything working. Two days later, users report bugs: if all lessons in a course are completed, the system reopens an old lesson; if an account no longer has access rights, a direct link can still open the content.

The problem is not merely missing one manual check. The team lacks a system that provides **fast, repeatable, and reliable feedback** when code changes. When every change must wait until the end of the Sprint to be verified, the cost of finding root causes and fixing defects usually rises, and releasing an Increment safely becomes unpredictable.

**Unit testing** verifies the behavior of sufficiently small units of code with clear boundaries. When these tests are automatically run frequently—combined with builds, code convention checks, integration tests, and appropriate quality guardrails—the team builds an **automated feedback foundation**. That foundation does not prove software will "never have bugs," but it catches many issues earlier, makes design changes more confident, and reserves human time for hard questions machines cannot answer on their own.

This lesson belongs to the **Engineering Practices** chapter of the **AGILE_DEVELOPMENT** module. It connects directly to Agile values: **delivering working software frequently, early feedback, cross-functional collaboration, and continuous improvement**. Unit tests, TDD, CI, and workflow signals support the team in implementing user stories, managing the backlog, and creating Increments in Scrum or operating flow with Kanban sustainably.

## 1. Learning Objectives

After studying this lesson, you can:

- Explain **what unit testing is, what counts as a "unit,"** and why counting tests alone is insufficient to judge quality.
- Distinguish **unit, component, integration, contract, end-to-end, and exploratory testing** by goal, boundary, and feedback speed.
- Write unit tests using **Arrange–Act–Assert** or **Given–When–Then** structure, name tests after behavior, and test both normal and boundary cases.
- Use **Java and JUnit Jupiter** examples to test lesson-selection rules; understand the example's limits compared to a real system.
- Identify when to use **stubs, fakes, and mocks** and when not to mock a dependency.
- Understand the **Red–Green–Refactor** cycle of Test-Driven Development (TDD) and cases where TDD brings benefits.
- Describe feedback levels from **IDE/local → pull request → CI → integration environment → post-release observation**.
- Design a transparent **automated verification pipeline** with build, format/lint, unit test, and risk-based supplementary checks.
- Handle *flaky tests*, slow test suites, dependent data, CI failure reporting, and the risk of "false green builds."
- Evaluate improvements using **feedback time, test reliability, regression defects, Definition of Done fulfillment**, and user outcomes.

## 2. What Is Unit Testing?

### 2.1. A "Unit" Is a Testable Behavioral Boundary

A **unit test** is a repeatable verification of the behavior of a software unit **within a clearly defined scope**. A unit can be a function, class, small module, or tightly collaborating group of objects; there is no universal rule that a unit must be exactly one method.

Examples in a learning platform:

- Rule selecting the **next lesson** from the count of completed lessons.
- Rule classifying **in-progress / completed** status.
- Rule calculating quiz scores from answers.
- Rule normalizing input data.
- Rule detecting expired access rights based on provided data.

These examples can be tested quickly with small data and clear expected results. A unit test is not a simulated browser running an entire user journey.

### 2.2. Unit Tests Verify Behavioral Contracts

Suppose the rule for a simple course is:

> If a learner has completed the first **k** lessons in a course with **n** lessons, the next lesson is the one at index **k** (0-based). If all **n** lessons are completed, there is no next lesson.

Unit tests should verify:

- When `k = 0`, select the first lesson.
- When `0 < k < n`, select the lesson at index `k`.
- When `k = n`, return "no next lesson."
- When data is invalid, report an understandable error.

They do **not** need to care whether the UI is blue or the button is on the right; those belong to other verification boundaries.

### 2.3. Tests Check an Expectation, Not a Copy of Production Code

A test is useless if it merely rewrites the exact production algorithm and compares the two results. If the algorithm misunderstood the rule, both can be wrong together.

**Test expectations should be based on business examples, specifications, or contracts that are relatively independent of implementation details**. For example, "once finished, there is no next lesson" is a rule that can be discussed with the Product Owner; whether the code uses `if`, a loop, or a stream is not the test's focus.

## 3. Why Are Unit Tests the Foundation of Fast Feedback?

### 3.1. Small Feedback Windows Make Fixes Easier

When a Developer changes 15 lines and runs tests within seconds, a new bug usually has a narrow search scope. If integration testing discovers a defect a week later across multiple items, the team must inspect many commits, dependencies, and assumptions that have changed.

We can visualize a development loop:

```mermaid
flowchart LR
    A["Clarify expected behavior"] --> B["Write or select test"]
    B --> C["Make a small code change"]
    C --> D["Run automated checks"]
    D --> E{"What is the feedback?"}
    E -->|Red: defect or risk| F["Understand root cause and fix"]
    F --> D
    E -->|Green with proper evidence| G["Refactor / integrate"]
    G --> H["Get feedback from other layers"]
    H --> A
```

Green is a **signal that the checked conditions pass**, not a certificate of perfect software.

### 3.2. Enabling Design Changes Without Fear of Breaking Existing Behavior

When behavioral tests exist, the team can refactor code structure and quickly verify whether existing contracts still hold. This is especially useful in XP, where **simple design, refactoring, and frequent integration** help the team adjust solutions to new understanding.

A reliable test suite reduces the "do not touch this area because nobody knows what will break" mindset. Yet if tests only check implementation details, refactoring can turn many tests red even when behavior is correct. Thus **choosing the right test boundaries** matters as much as test count.

### 3.3. Supporting Collective Code Ownership

In *collective code ownership*, multiple Developers can improve code wherever needed. Unit tests, coding conventions, and CI create a **shared feedback layer** helping someone who did not write the original code verify behavior themselves.

However, tests do not replace reading context, consulting domain experts, or high-risk reviews. An automated feedback foundation supports collaboration; it **does not legitimize uninformed code edits**.

### 3.4. Reducing Manual Repetition, Not Eliminating Human Testing

Unit tests can automatically check hundreds of small data combinations. That frees testers' time for:

- Exploring unexpected behaviors.
- Finding gaps in how the team understood needs.
- Checking user experience and accessibility.
- Discovering risks in combinations of multiple services.
- Evaluating real data and complex usage contexts.

**Automate what is repeatable; use humans to ask questions current tests do not yet know to ask.**

## 4. Distinguishing Verification Layers

Terminology may vary slightly between teams or documents. What matters is **stating the purpose, boundaries, and dependencies** of each test group.

| Verification Layer/Type | What We Want to Know | Typical Dependencies | Relative Speed |
| --- | --- | --- | --- |
| **Unit test** | Is a small rule/behavior correct with controlled inputs? | Mostly in-process; may use test doubles | Usually fast |
| **Component test** | Does a relatively independent component uphold its contract? | May use real memory and substitute dependencies | Fast to moderate |
| **Integration test** | Do real components collaborate properly? | Database, API, message broker, or controlled config | Moderate to slow |
| **Contract test** | Do API provider and consumer share compatible contract understanding? | Contracts, schemas, and two-sided test suites | Varies by scope |
| **End-to-end (E2E)** | Does a journey work properly from start to finish? | UI, multiple services, environment, and data | Usually slower and more sensitive |
| **Exploratory testing** | Is there an important issue not yet captured as a test? | Human understanding, observation, and judgment | No fixed duration |
| **Non-functional testing** | Does the system meet performance, security, accessibility, or reliability constraints? | Specialized tools/environments | Varies widely |

**Fast unit tests do not mean unit tests should be used for every risk.** Unauthorized access bugs may only appear when authentication layers, APIs, and the database interact. UI behavior may be right in the service while the button fails to work. The team should place verification at **the lowest layer still capable of detecting the issue of concern**, combined with end-to-end checks on critical paths.

### 4.1. The "Test Pyramid" Is a Guiding Model, Not a Rigid Quota

A common illustration is **many small fast tests**, **fewer integration tests**, and **a few critical end-to-end tests**. The intent is sufficiently fast feedback while still protecting interfaces between components.

There is no mandatory ratio like "70% unit, 20% integration, 10% E2E" applicable to every system. Teams handling complex business logic need many useful unit tests; teams integrating multiple systems may need greater emphasis on contract and integration tests. Consider **risk, architecture, reliability, and maintenance cost**.

### 4.2. Some Defects Are Only Caught at Higher Layers

| Defect Example | Why Unit Tests Are Not Enough | Supplementary Verification |
| --- | --- | --- |
| API parameters mapped incorrectly | Business function may be right while controller is wrong | Integration/HTTP contract test |
| Account B reads A's progress | Trusted identity check may sit outside the tested function | API access check with real authentication |
| Database changes column type and loses data | In-memory unit tests do not verify migrations | Migration/integration test with suitable schema |
| "Resume" button does not appear on mobile | Service logic is right but UI or breakpoint is wrong | E2E/experience check |
| Pipeline builds green yet cannot deploy | Build/test does not check all operational conditions | Packaging, deployment, and observability checks |

## 5. What Characteristics Make a Good Unit Test?

### 5.1. Fast, Independent, Repeatable, and Self-Validating

Commonly encouraged properties:

- **Fast:** fast enough for Developers to run frequently while writing code.
- **Independent:** results do not depend on the execution order of other tests.
- **Repeatable:** same code version and inputs yield the same result, avoiding real-time or drifting-data dependencies.
- **Self-validating:** tooling automatically reports pass/fail based on clear assertions.
- **Timely:** tests are written while behavior is clear, ideally before or alongside code changes.

This is a **common mnemonic set of properties**, not a legal standard or mandatory audit for every test.

### 5.2. A Test Should Have an Understandable Reason to Fail

For example:

> "When all lessons are completed, no next lesson index must be returned."

If the test turns red, the reader knows which behavior was violated. Conversely, a test named `testMethod1` with 15 unrelated assertions is hard to diagnose and easily becomes a check tightly bound to the current structure.

**A single test may contain multiple assertions** if they verify one cohesive behavior. A mechanical "one assert per test" rule is unnecessary, yet keeping **one primary reason to fail** aids readability.

### 5.3. Arrange – Act – Assert Structure

A readable layout:

1. **Arrange:** prepare controlled data, dependencies, and state.
2. **Act:** invoke the behavior under test.
3. **Assert:** verify observable outputs or side effects.

**Given–When–Then** can also be used when discussing acceptance criteria. Both help separate **context → action → outcome**.

### 5.4. Testing Behavior Over Implementation Details

Prioritize testing these questions:

- Given this data, which result is correct?
- Given invalid input, what is the response?
- Without permission, what must be rejected?
- After a change, which public contracts must hold?
- Which boundary cases carry risk?

Do not default to tests asserting every private method name, every getter call count, or how a loop iterates. Tests overly tied to implementation turn red during refactoring even when behavior remains right, reducing feedback value.

## 6. Java Example: Testing the Next-Lesson Selection Rule

Suppose the Product Owner and Developers agree on a simple scope:

- A course has lessons ordered sequentially.
- `completedPrefixCount` is the number of initial consecutive lessons completed.
- Lesson indices are **0**-based.
- If the entire course is completed, the system returns **no lesson remaining to resume**.
- Negative inputs or completed counts exceeding total lessons are invalid.

These are **assumptions for the example**, not automatically applicable to systems with optional lessons, lesson skipping, or other unlock rules.

### 6.1. Simple, Testable Production Code

Example using **Java 17+** and the standard library:

```java
import java.util.OptionalInt;

public final class ResumeLessonPolicy {

    public OptionalInt nextLessonIndex(
            int completedPrefixCount,
            int totalLessons) {

        if (totalLessons < 0) {
            throw new IllegalArgumentException("totalLessons must not be negative");
        }

        if (completedPrefixCount < 0
                || completedPrefixCount > totalLessons) {
            throw new IllegalArgumentException("Invalid completedPrefixCount");
        }

        if (completedPrefixCount == totalLessons) {
            return OptionalInt.empty();
        }

        return OptionalInt.of(completedPrefixCount);
    }
}
```

The function is **pure** at the example level: it takes two integers, makes no database, network, or system-clock calls, and mutates no external state. This allows testing many cases quickly and relatively stably.

### 6.2. Unit Tests with JUnit Jupiter

JUnit Jupiter (commonly called JUnit 5) example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.OptionalInt;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ResumeLessonPolicyTest {

    private final ResumeLessonPolicy policy = new ResumeLessonPolicy();

    @ParameterizedTest
    @CsvSource({
        "0, 5, 0",
        "2, 5, 2",
        "4, 5, 4"
    })
    void returnsNextLessonForIncompleteCourse(
            int completed,
            int total,
            int expectedIndex) {

        // Arrange: inputs are defined in each CsvSource row
        // Act
        OptionalInt actual = policy.nextLessonIndex(completed, total);

        // Assert
        assertEquals(OptionalInt.of(expectedIndex), actual);
    }

    @Test
    void returnsNoNextLessonWhenAllLessonsAreComplete() {
        OptionalInt actual = policy.nextLessonIndex(5, 5);

        assertTrue(actual.isEmpty());
    }

    @Test
    void returnsNoNextLessonForEmptyCourse() {
        assertTrue(policy.nextLessonIndex(0, 0).isEmpty());
    }

    @Test
    void rejectsCompletedCountGreaterThanTotal() {
        assertThrows(
                IllegalArgumentException.class,
                () -> policy.nextLessonIndex(6, 5)
        );
    }

    @Test
    void rejectsNegativeCompletedCount() {
        assertThrows(
                IllegalArgumentException.class,
                () -> policy.nextLessonIndex(-1, 5)
        );
    }

    @Test
    void rejectsNegativeTotalLessons() {
        assertThrows(
                IllegalArgumentException.class,
                () -> policy.nextLessonIndex(0, -1)
        );
    }
}
```

The examples reflect **the stated business behavior**, independent of the UI. `@ParameterizedTest` and `@CsvSource` allow verifying the same rule across multiple data sets without duplicating test methods. To run in practice, the project must properly configure JUnit Jupiter and the corresponding test runner.

### 6.3. Why Are These Tests Useful?

- Tests read like **living behavioral documentation**: others know the system's rules.
- When changing the algorithm, feedback appears quickly.
- When a boundary case breaks, the test name tells you what to check.
- Test data is small, independent of databases or UI.
- Other Developers can refactor knowing the minimum cases that must keep passing.

Yet we must clearly state **what the tests do not prove**:

- Does the learner still have course access rights?
- Is progress saved and read for the right account?
- Does the API obtain identity from a trusted source?
- Does the course have flexible lesson ordering or hidden content?
- Does the UI navigate the learner to the right URL?
- Does the real environment handle slow networks, failures, or device switching safely?

**Unit tests are one layer in a system of evidence, not the entire proof**.

## 7. Boundaries and Invalid Cases: A Major Source of Unit Test Value

### 7.1. Do Not Only Test the "Happy Path"

For the completed-lesson count rule, notable combinations include:

| Group | Input | Expectation |
| --- | --- | --- |
| **Course start** | `completed=0, total=5` | Select index `0` |
| **Mid-course** | `completed=2, total=5` | Select index `2` |
| **Near end** | `completed=4, total=5` | Select index `4` |
| **Course finished** | `completed=5, total=5` | No next lesson |
| **Empty course** | `completed=0, total=0` | No next lesson |
| **Exceeds lesson count** | `completed=6, total=5` | Reject invalid data |
| **Negative value** | `completed=-1, total=5` | Reject invalid data |
| **Negative total** | `completed=0, total=-1` | Reject invalid data |

Start/end tests are usually cheap yet catch **off-by-one** errors. However, there is no need to create thousands of redundant tests if a set of examples already covers key rules and boundaries.

### 7.2. Testing Invariants

A useful invariant for this example:

> If a next lesson index exists, it must be **non-negative and less than the total number of lessons**.

A check over valid number pairs can be added:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;

class ResumeLessonInvariantTest {

    @Test
    void nextLessonIndexIsAlwaysInsideCourseBounds() {
        ResumeLessonPolicy policy = new ResumeLessonPolicy();

        for (int total = 0; total <= 20; total++) {
            for (int completed = 0; completed <= total; completed++) {
                var next = policy.nextLessonIndex(completed, total);

                if (next.isPresent()) {
                    assertTrue(next.getAsInt() >= 0);
                    assertTrue(next.getAsInt() < total);
                }
            }
        }
    }
}
```

This is a **test scanning a finite data set**, not formal verification or proof for all integer values. It illustrates thinking in terms of **important properties** beyond individual concrete examples. With property-based testing libraries, the team can generate more inputs, though they must still identify the right properties.

### 7.3. Testing Bad Inputs Purposefully

Do not try every meaningless combination just to inflate test counts. Prioritize:

- Real business boundaries.
- Data that might be corrupted during migration or sync.
- Situations that previously caused incidents.
- Untrusted inputs from APIs.
- Missing data, duplicates, or revoked-permission states.

**A good unit test must answer: "Which risk or rule does it protect?"**.

## 8. When Code Has Dependencies: Test Doubles and Verifiable Design

Not all business code is pure. A service may need to fetch data, call external systems, use a clock, or send notifications. Test doubles help replace certain dependencies **at clear boundaries** in unit tests.

### 8.1. How Do Stubs, Fakes, Mocks, and Spies Differ?

| Concept | Typical Role | Example |
| --- | --- | --- |
| **Stub** | Provides predetermined data or responses | Fake API always returning that the course still has access |
| **Fake** | Simplified working implementation with valid test behavior | Repository holding progress in memory instead of a database |
| **Mock** | Verifies interactions/call expectations between components | Asserting an event is emitted once upon transaction completion |
| **Spy** | Records interactions for inspection; may wrap a real implementation or double | Recording notification contents requested to be sent |

Terminology may vary across libraries. **Do not choose a mock just because a framework makes it easy**. Ask whether the test needs to check an **observable result** or an **interaction that is genuinely part of the contract**.

### 8.2. Example Replacing a Dependency with a Small Stub

The system must decide whether a learner has permission to resume a course. We can route access lookup through an interface:

```java
@FunctionalInterface
interface CourseAccess {
    boolean canAccess(String learnerId, String courseId);
}

final class ResumeAccessPolicy {
    private final CourseAccess courseAccess;

    ResumeAccessPolicy(CourseAccess courseAccess) {
        this.courseAccess = courseAccess;
    }

    boolean canResume(String authenticatedLearnerId, String courseId) {
        return courseAccess.canAccess(authenticatedLearnerId, courseId);
    }
}
```

In tests, replace `CourseAccess` with a lambda returning the desired value:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;

class ResumeAccessPolicyTest {

    @Test
    void permitsResumeWhenAccessServiceAllowsIt() {
        CourseAccess allowed = (learnerId, courseId) -> true;
        var policy = new ResumeAccessPolicy(allowed);

        assertTrue(policy.canResume("learner-A", "course-K"));
    }

    @Test
    void rejectsResumeWhenAccessServiceDeniesIt() {
        CourseAccess denied = (learnerId, courseId) -> false;
        var policy = new ResumeAccessPolicy(denied);

        assertFalse(policy.canResume("learner-A", "course-K"));
    }
}
```

**Very important limitation:** the two tests only prove the service **forwards the decision** from the `CourseAccess` dependency. They **do not prove the real system authenticates identity properly** or that the access service works accurately. If this logic is too thin, tests have limited value; do not build intermediary layers merely to add more tests.

The team needs additional tests where **`authenticatedLearnerId` is genuinely extracted from a trusted session/token**, where course permissions are verified, and where the API returns data. This example shows how **mocks/stubs can create false confidence if they replace the very thing that needs verification**.

### 8.3. Dependencies That Should Be Controlled

- **System clock:** inject a `Clock` or time-provider function instead of calling current time in many places.
- **Random/UUID:** use predictable sources in tests when exact outputs must be checked.
- **Database:** use fakes for DB-independent rules; use integration tests with an appropriate DB to verify transactions, queries, and schemas.
- **External HTTP/API:** use stubs/contract tests for error cases and timeouts; include real contract checks when needed.
- **File system:** use isolated temporary directories or an appropriate abstraction layer.
- **Message queue:** test event-emission logic at the unit level, but check actual serialization and delivery at the integration/contract layer.

### 8.4. Avoiding Over-Mocking

A test expecting 12 calls to internal methods can fail during refactoring even when user outcomes do not change. In that case, the test protects **current structure** instead of **valuable behavior**.

Prefer **state-based testing** (checking observable outputs/state) when appropriate. Use **interaction-based testing** when interaction is an important contract, such as "do not send payment a second time" or "must publish an event after the transaction succeeds."

## 9. Testable Design (*Testability*) Is Not Designing Solely for Tests

### 9.1. Designs That Commonly Make Testing Hard

- Long functions that simultaneously compute, call DBs, send emails, and log.
- Shared state mutable from many places.
- Dependencies on clocks and environments that tests cannot control.
- Config/secrets read directly inside business logic.
- Instantiating external services directly inside constructors.
- Business logic tightly coupled to UI frameworks.
- Methods mutating multiple states without exposing a clear contract.

These signs also make **code hard to understand and modify in production**, not just hard to unit test.

### 9.2. Separating Business Logic from Infrastructure Wiring

Example:

```text
HTTP Controller
    |
    v
Application Service ----> Permission Gateway
    |
    +----> ResumeLessonPolicy (pure rule, fast unit test)
    |
    +----> Progress Repository (database, integration test)
```

The diagram is an **illustrative architectural option**. Not every project needs four layers or many interfaces. Separating boundaries should serve **understandability, changeability, and verifiability**.

### 9.3. When Should You Refactor for Testability?

If testing a small calculation requires booting the entire application and database, consider separating the calculation from infrastructure. However, **do not add countless interfaces, factories, and adapters just to mock easily** if they complicate the system more than the benefit gained.

A cautious approach:

1. Capture existing behavior with tests at an appropriate boundary.
2. Pick one small structural change.
3. Run verification.
4. Repeat when benefits are clear.
5. If behavior changes, separate it from pure refactoring so reviews are easier.

## 10. Test-Driven Development: Red – Green – Refactor

**TDD** is an XP practice in which the unit test feedback loop is brought **directly into the design and programming process**.

### 10.1. Three Core Steps

1. **Red:** write a test expressing a behavior that does not yet exist; run it and see it fail for the expected reason.
2. **Green:** write the simplest code sufficient to make the new test pass without breaking old ones.
3. **Refactor:** improve code/test structure, preserve verified behavior, and rerun tests.

```mermaid
flowchart LR
    A["Red: new test fails for the right reason"] --> B["Green: make behavior pass checks"]
    B --> C["Refactor: simplify structure"]
    C --> D["Rerun all related checks"]
    D --> E["Pick next small behavior"]
    E --> A
```

A cycle can be very short if the slice is small. TDD must not be understood as "write all tests at the start of the Sprint and write all code at the end."

### 10.2. Evolution Example of the Lesson Rule

**Cycle 1:** when zero lessons are completed in a five-lesson course, the next index is 0.

**Cycle 2:** when two of five lessons are completed, the next index is 2.

**Cycle 3:** when all five lessons are completed, there is no next lesson.

**Cycle 4:** input `completed > total` is rejected.

Across cycles, tests force the team to clarify behavior. In the refactor step, the team can consolidate input checks into a more readable block, improve naming, and rerun the suite.

### 10.3. TDD Does Not Mean Unit Tests Suffice for Everything

In a real system, the "resume lesson" rule still needs verification at the API, database, access-permission, and UI layers. TDD helps **design and verify small behaviors**; it does not replace integration testing, exploratory testing, or product observation.

TDD is also not a mandatory requirement of Scrum. An Agile team can apply TDD to suitable business logic while using other strategies for UI, legacy systems, or high-uncertainty exploratory work.

## 11. What Layers Form an Automated Feedback Foundation?

Unit tests are only one part. A good practical foundation surfaces feedback **closest to where decisions are made**, then expands check scope according to risk.

### 11.1. Feedback Loops from Near to Far

| Feedback Loop | When | Type of Information Received |
| --- | --- | --- |
| **In IDE/local** | Immediately while writing or editing code | Compile, format, lint, focused unit tests; feedback in seconds to minutes |
| **Before opening PR** | Before sharing changes | Related unit suite, structural checks, selected integration tests |
| **CI on commit/PR** | When changes are pushed to shared branch or proposed for merge | Clean build, lint/format, automated tests, contract and policy checks |
| **Integration/staging environment** | When real components must be checked | DB migrations, API contracts, end-to-end behavior, configuration checks |
| **Post-release** | When software is used | Real errors, performance, data correctness, user outcomes, operational alerts |

**Feedback closer to the person making the change is more convenient to fix**, yet local checks alone are insufficient. The team needs additional feedback at boundaries unit tests cannot verify.

### 11.2. Illustrative Pipeline Structure

```mermaid
flowchart TD
    A["Commit or Pull Request"] --> B["Checkout + deterministic build environment"]
    B --> C["Compile / config checks"]
    C --> D["Formatter / lint / static checks"]
    D --> E["Unit tests"]
    E --> F{"Fast checks pass?"}
    F -->|No| G["Report clear error, stop/mark failed status"]
    F -->|Yes| H["Appropriate integration / contract tests"]
    H --> I["Risk-based security/quality checks"]
    I --> J{"Mandatory gates pass?"}
    J -->|No| G
    J -->|Yes| K["Eligible for integration review per policy"]
    K --> L["Release checks and observation if deployed"]
```

The pipeline above is a **conceptual diagram**, not a ready-to-run configuration. Organizations can run steps in parallel, use caching, split test tiers, or test across OSes to optimize feedback time. The goal is **clear, reproducible results tied to the exact revision and actionable when red**.

### 11.3. Short Verification Policy Example

```text
When a Developer opens a Pull Request:
  1. Verify the project builds cleanly.
  2. Check mandatory style/format and static rules.
  3. Run related unit tests and the shared fast check suite.
  4. Run integration/contract tests per change and policy.
  5. Surface clear errors and safe logs if a step fails.
  6. Merge only when agreed CI/review conditions are met.

After merging:
  - Run appropriate checks on the shared branch.
  - Act quickly if the main branch breaks.
  - Evaluate additional release/DoD conditions before publishing the product.
```

This policy can be implemented with many different CI/CD systems. **No single tool or step order is mandated in Agile, Scrum, or XP.**

## 12. A Good CI Foundation Needs Transparency and Trust

### 12.1. Every Test Result Must Tie to Exact Code and Conditions

An "All tests passed" message lacks critical facts if we do not know:

- Which revision/commit was tested?
- Which Java version and dependencies were used?
- Which test suite actually ran, and was anything skipped or filtered?
- What were the environment and test data?
- Were any unstable tests or warnings ignored?
- Do failure logs provide enough detail to find root causes without leaking secrets?

**CI results are scoped evidence**, not an absolute safety label.

### 12.2. Repeatable Builds

Factors that should be controlled where appropriate:

- Compiler/runtime versions.
- Library and plugin versions.
- Test configuration, environment, and required variables.
- Test data and seeds.
- Network or external service access.
- Caches and generated files from prior runs.

A test passing on machine A while consistently failing on machine B may reflect environment dependencies. The goal is **same code, same described conditions → consistent enough results to trust**.

### 12.3. Fast Feedback Without Cutting Essentials

The team can split verification by speed:

| Check Group | Possible Execution | Benefit |
| --- | --- | --- |
| **Very fast** | In IDE or pre-commit | Catches basic syntax/logic errors |
| **Fast and mandatory** | Every PR/commit | Blocks common regressions and formatting issues |
| **Deeper** | By change type, on main branch, or appropriate triggers | Checks DB, API, security, E2E, and configuration |
| **Specialized/high-risk** | Pre-release or scheduled with suitable conditions | Performance, deep security checks, large-scale migrations |

Do not drop a mandatory security check merely because it runs slowly. Instead, improve automation, environments, or risk classification. **Optimizing feedback time must go with quality control**.

### 12.4. "Green Build" Does Not Mean "Release Ready"

CI can confirm the code builds and declared tests pass. Yet releasing also depends on:

- Meeting the Increment's Definition of Done.
- Security, privacy, data, and operational constraints.
- Decisions to enable/disable features based on product goals.
- Monitoring and recovery capability if defects occur.
- Required documentation or coordination per policy.

In Scrum, the **Definition of Done** is a commitment tied to the Increment; a PBI that has not met the DoD is not part of a Done Increment, even if several CI steps are green.

## 13. Handling Red Pipelines and Flaky Tests

### 13.1. Classifying Failures Before Fixing

| Failure Type | Example | How to Handle |
| --- | --- | --- |
| **Code/behavior bug** | Wrong assertion after changing lesson-selection rule | Reproduce, verify requirement, fix code or test expectation if requirement intentionally changed |
| **Incorrect test** | Test expects old behavior even though business rule changed | Confirm with requirement owner, update contract and test with evidence |
| **Unstable test** | Occasionally fails due to parallel runs, timing, or test order | Find non-determinism source, isolate data/clock, handle synchronization properly |
| **Environment/infra** | DB fails to start, out of disk space, runner error | Investigate and restore environment; ensure real check results |
| **Wrong integration contract** | Mock always returns OK while real service returns a different schema | Update contract, add contract/integration tests |
| **Config/version error** | Runtime or dependency differs from expected environment | Pin and publish appropriate configuration |

A red pipeline **does not automatically mean the Developer just wrote bad code**. Yet one should not bypass verification to merge simply by suspecting infrastructure.

### 13.2. Flaky Tests Erode Trust in Feedback

A *flaky test* is a test that passes or fails inconsistently even when key code/conditions have not changed in an expected way. Common sources:

- Dependence on wall-clock time or time zones.
- Shared data where one test affects another.
- Concurrent execution using unisolated resources.
- Relying on non-deterministic collection ordering.
- Waiting with fixed `sleep` durations instead of conditions.
- Calling uncontrolled real network services.
- Race conditions or async events not awaited properly.
- Incomplete cleanup after tests.

When tests are unstable, the team can slip into a habit of "rerun until green," reducing the ability to catch real bugs.

### 13.3. Replacing the Real Clock with a Controllable Clock

Example of an access-expiry rule:

```java
import java.time.Clock;
import java.time.Instant;

public final class AccessExpiryPolicy {
    private final Clock clock;

    public AccessExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

Tests do not need to wait for real time to pass:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

class AccessExpiryPolicyTest {

    private final Clock fixedClock = Clock.fixed(
            Instant.parse("2026-01-01T10:00:00Z"),
            ZoneOffset.UTC
    );

    private final AccessExpiryPolicy policy =
            new AccessExpiryPolicy(fixedClock);

    @Test
    void isActiveBeforeExpiry() {
        assertFalse(policy.isExpired(
                Instant.parse("2026-01-01T10:00:01Z")));
    }

    @Test
    void isExpiredAtTheExactExpiryInstant() {
        assertTrue(policy.isExpired(
                Instant.parse("2026-01-01T10:00:00Z")));
    }
}
```

With fixed inputs and clock, tests run stably without `Thread.sleep()`. The team still must clarify the **business rule at the exact expiry instant**, time zones, and data boundaries; tests do not decide on behalf of the Product Owner.

### 13.4. Can a Flaky Test Be Temporarily Quarantined?

A severely unstable test can strip meaning from the entire pipeline. A responsible policy may allow **controlled quarantine**, but requires:

- Recording the risk the test protects and the reason for quarantine.
- Assigning an owner and an appropriate remediation deadline.
- Using an alternative check if the risk is critical.
- Not calling the suite "complete" when mandatory checks are omitted.
- Clearly displaying quarantined test counts and trends.
- Restoring the test once the root cause is resolved.

**Do not quarantine critical security tests to fabricate a green build**. Temporarily excluding a test must follow risk and organizational process, not be the default solution.

## 14. Test Quality: Coverage Does Not Equal Defect-Detection Capability

### 14.1. What Does Code Coverage Tell Us?

**Code coverage** describes how much code is executed when running a test suite according to a specific metric. Common metrics:

- **Line coverage:** percentage of lines executed.
- **Branch coverage:** percentage of conditional branches executed.
- **Method coverage:** percentage of methods invoked by tests.
- **Condition coverage:** depending on tooling, examines logical conditions in finer detail.

A suite with 100% line coverage **can still lack critical assertions** or verify wrong expectations. For instance, a test calling the lesson-selection function without checking the returned index still marks lines as "executed."

### 14.2. Use Coverage to Find Gaps, Not as the Sole KPI

Useful when:

- Finding unexecuted risky branches.
- Spotting legacy methods with no protective tests.
- Comparing coverage changes on modified code.
- Helping assess where unit/integration tests are needed.

Risks when misused:

- Writing assertion-free tests to boost percentages.
- Testing private method details without checking contracts.
- Skipping E2E or contract tests because "coverage is already high."
- Treating percentage gains as user-value gains.
- Enforcing uniform targets across generated code, configuration, and business logic despite different natures.

### 14.3. Mutation Testing: Checking Tests' Ability to Catch Faults

**Mutation testing** introduces small alterations into code (such as changing `<` to `<=`) and observes whether tests detect the anomaly. It can reveal tests that execute code without properly guarding behavior.

For instance, if changing the condition:

```java
if (completedPrefixCount == totalLessons) {
    return OptionalInt.empty();
}
```

into an incorrect condition, the "entire course completed" test should detect it. However, mutation tools can be slow and produce meaningless mutants; scope and interpretation must be chosen carefully. It **does not replace behavioral verification in production**, merely adding one lens on test quality.

## 15. Automated Feedback Foundation and Definition of Done

In Scrum, the **Definition of Done (DoD)** describes the state of an Increment meeting product quality standards. It is a **commitment tied to the Increment**; a PBI that has not met the DoD cannot be considered part of a completed Increment.

### 15.1. Example DoD with Automated Verification Elements

A Scrum Team might agree (as an example only):

- Code is integrated into the shared mainline per policy.
- Mandatory build and static checks pass.
- Unit tests for key business rules pass.
- Integration/contract tests appropriate to changes pass.
- Authorization and sensitive-data cases are verified per risk.
- No unresolved severe defects affect the Increment scope.
- Necessary documentation or API contracts are updated.
- The Increment is usable in the defined context.

**The Scrum Guide does not prescribe a specific list of test tools for the DoD**. If the organization has a DoD standard, the team must comply with at least that standard; otherwise, the Scrum Team defines an appropriate DoD. Multiple Scrum Teams on the same product need a shared DoD.

### 15.2. Rules Must Not Be Conflated

- **Unit tests green:** one layer of evidence.
- **CI green:** configured steps passed.
- **PBI Done:** all Increment DoD conditions satisfied.
- **Usable Increment:** verified and appropriately integrated product portion.
- **Released:** delivered to a user group per release decision.
- **Outcome:** users actually accomplish their goal better.

These states are **distinct**, though related. A PBI may not yet be broadly released while already meeting DoD; conversely, a green pipeline does not turn a feature missing authorization checks into Done.

### 15.3. Quality Is the Whole Team's Work

According to the Scrum Guide, **Developers are accountable for quality by adhering to the DoD**. This does not mean every Developer must personally write every type of test; specialists in testing, UX, operations, and engineering collaborate to create the Increment.

**Do not push "testing" into an end-of-Sprint gate owned by one individual**, causing many items to be labeled "code complete" yet never reaching Done on time.

## 16. End-to-End Scenario: From Requirement to Automated Feedback

A Scrum Team developing an online learning platform receives a requirement:

> "As a learner, I want to resume an in-progress lesson so I do not waste time searching for content when returning to a course."

The Product Owner and Developers clarify the initial scope: **on the same device, logged-in learner, course still accessible**. Offline sync and multi-device support are options to consider later.

### 16.1. Step 1 — Separate Value Hypothesis from Required Behavior

**Value hypothesis:** returning learners can start their study session faster and drop off less due to searching for lessons.

**Required behavior:**

1. Retrieve exact progress tied to the authenticated learner.
2. Determine the next lesson according to agreed rules.
3. Do not open content whose access rights have expired.
4. When no progress exists, provide a valid starting path.
5. When old progress data is invalid, handle it clearly and safely.

**Outcomes** will be observed via learner experience; **unit tests** primarily verify independently testable rules.

### 16.2. Step 2 — Classify Verification by Risk

| Risk/Behavior | Unit Test | Other Checks to Consider |
| --- | --- | --- |
| Select correct next lesson index | Test `ResumeLessonPolicy` with boundary data | Integration test with real lesson list |
| Course completed | Test returning "no lesson left" | UI displays completed status properly |
| Account A's progress not exposed to B | Test ownership rules if applicable | API integration/security test using A/B sessions |
| Legacy data missing fields | Test handling invalid input | Migration/integration test with valid sample data |
| Do not open expired course | Test expiry rule or permission condition | API/E2E verifying actual permissions |
| "Resume" button easy to notice | Not suitable via business unit test alone | User observation, UX/accessibility |
| Progress persisted reliably | Test save logic against interface | Integration test with DB and transactions |

The team does not try to **simulate the entire world in unit tests**. They choose mutually supporting layers.

### 16.3. Step 3 — Work in Small Loops

A Developer picks up the next-lesson selection PBI:

- Discusses examples with the Product Owner and domain-knowledgeable peers.
- Writes tests for "course start," "mid-course," and "course completed."
- Makes the code pass tests.
- Refactors names and return types if needed.
- Runs the fast test suite.
- Integrates the small change through CI.
- Collaborates with a tester to create API tests verifying the right account.

Work **passes through tests, integration, and verification during development**, instead of piling up on the final day.

### 16.4. Step 4 — Pipeline Catches a Defect

In a Pull Request, the test:

```text
returnsNoNextLessonWhenAllLessonsAreComplete()
```

fails because the new version returns the last lesson's index. The team inspects the diff and sees the Developer used `completedPrefixCount - 1` when the course is complete—an inference violating the contract.

They fix the rule, rerun tests, and check related paths. This exemplifies **valuable early feedback**: the bug is caught before the feature is merged and shipped to users.

### 16.5. Step 5 — A Vulnerability Not Caught by Unit Tests

All unit tests of `ResumeLessonPolicy` pass. However, an API integration test shows a request reading another account's progress still receives data because the endpoint trusts `learnerId` from the request body.

This is not a reason to abandon unit tests. It illustrates **the boundary limits of verification**. The team must:

1. Obtain a trusted identity source from session/token.
2. Enforce permissions at API boundaries and data rules.
3. Add tests for the A/B account scenario.
4. Fix production code and rerun verification layers.
5. Check whether the DoD needs clarification regarding access control.
6. If the system already has users and data was affected, handle according to security and incident policies.

**A green build at one layer must not be used to ignore failure evidence at another layer**.

### 16.6. Step 6 — Sprint Review and User Feedback

When the Increment meets DoD, the team demonstrates completed behavior and gathers feedback. If learners still cannot find the "Resume" button, the problem may lie in UX rather than lesson-selection logic.

The Product Owner updates the backlog based on what was learned: perhaps prioritizing clearer placement over building a complex progress dashboard right away. **Automated feedback confirms software does not break known behaviors; product feedback checks whether the team solved the right problem**.

### 16.7. Step 7 — Sprint Retrospective

The Scrum Team can examine:

- Which tests caught bugs early?
- Which did not, and why?
- Is CI feedback fast enough for Developers to run frequently?
- Are flaky tests causing people to take results lightly?
- Which items waited too long for testing/integration?
- Are any access-control boundaries not yet expressed as checks?
- What small improvement can be tried in the next Sprint?

An illustrative action:

> "In the next Sprint, every PBI touching learner data must discuss an A/B account example during refinement. Developers will add access-permission verification at the appropriate API layer and track regression defects. We will review CI feedback time, flaky test counts, and DoD fulfillment at the next retrospective."

## 17. Building a Testing Strategy Based on Risk and Feedback Cost

### 17.1. Not Every Line of Code Carries Equal Risk

| Change Type | Prominent Risk | Priority Verification |
| --- | --- | --- |
| Renaming internal field without contract impact | Build errors or leftover references | Compiler, related unit tests, lint |
| Pricing/fee calculation rules | Wrong amounts, boundary data, rounding | Case-table unit tests, integration test, business review |
| Access permission handling | Unauthorized data access | Policy unit tests, API security/integration tests, specialist review |
| Database migration | Data loss, compatibility errors | Migration rehearsal, integration tests, proper rollback plan |
| Major UI change | Uncompletable journey, accessibility | Component/E2E tests, user observation |
| Async synchronization | Race conditions, duplicate events, wrong order | Rule unit tests, integration/contract tests, retry and idempotency checks |
| Fixing a flaky test | Loss of defect detection if test fixed wrongly | Reproduce root cause, verify test still fails when behavior is broken |

### 17.2. Do Not Treat Testing as a Final Phase

If all code is handed to "QA" only near Sprint end, unit tests may not save integration time. The team should split PBIs into verifiable **vertical slices**, collaborating early across business understanding, Developers, and testing.

A proper slice is not "build database first, API second, UI third" and marking each layer as a Done product. It is **valuable end-to-end behavior**, accompanied by appropriate tests and quality.

### 17.3. Prioritizing Test Investment

When a legacy system lacks tests, you do not need to write tests for the entire repository before changing anything. You can prioritize:

1. Areas currently being modified that carry high risk.
2. Rules that frequently cause regression defects.
3. Parts that can be tested quickly and independently.
4. Data/API contracts hard to spot via casual observation.
5. Integration points that often cause long waits or erode team confidence.

For hard-to-test code, start with **characterization tests**: recording current behavior to understand it before changing. Yet keep **existing behavior** separate from **desired correct behavior**, especially when fixing a business bug.

## 18. Measuring the Effectiveness of the Automated Feedback Foundation

### 18.1. Do Not Use Test Count as the Sole KPI

A team can grow from 500 to 1,500 tests while the pipeline slows threefold, flaky tests multiply, and bugs still escape to production. Test quantity does not prove quality.

Useful questions:

- **How long** does it take from a code change until the Developer receives feedback?
- **How frequent** are false/flaky results?
- **Which regressions** are caught before merge, and which reach users?
- How does the **percentage of selected PBIs reaching DoD** change?
- Have **review/integration wait times** decreased?
- Are tests clear enough for someone else to edit an unfamiliar module?
- Is the team confident changing code without long-lived branches or waiting on specialists?

### 18.2. An Illustrative Tracking Table

| Signal | How to Read | Caution |
| --- | --- | --- |
| **Unit test suite duration** | Cost of the inner feedback loop | Too fast yet lacking value is also bad |
| **Mandatory CI time on PR** | Delay before changes can be integrated | Separate runner queue wait from execution time |
| **Flaky/rerun rate** | Result trustworthiness | Multiple reruns to get green should not count as success |
| **Broken build rate and recovery time** | Ability to keep main branch usable | Separate code errors from infrastructure errors |
| **Regressions escaping to real environments** | Important verification gaps | Counts are influenced by traffic and reporting habits |
| **Time from PBI start to Done** | Overall impact on workflow | Influenced by PBI size/type, WIP, and dependencies |
| **Ability for multiple people to edit a module** | Knowledge sharing and lower bus factor | Do not use file/commit counts as individual metrics |
| **User outcomes and quality** | Is the product actually useful and safe? | Do not equate green build with value |

### 18.3. Example of Reading Data Properly

Suppose in an exercise a team sees before–after numbers after improving tests:

| Illustrative Metric | Before | After |
| --- | ---: | ---: |
| Unit test suite time | 3 min | 2 min |
| CI wait time on PR | 25 min | 12 min |
| Recorded flaky tests/month | 12 | 4 |
| Post-release regressions/month | 6 | 3 |
| PBIs meeting DoD per Sprint | 7 | 8 |

Numbers are **only for analysis practice**, not real data or causal proof. Signals look positive, yet before concluding, ask:

- Were change scale and complexity comparable?
- Did other improvements happen simultaneously?
- Were defects recorded completely, and did user volume change?
- Was check quality lowered to gain speed?
- Is the defect reduction sustained across multiple Sprints?

**The goal of measurement is supporting improvement decisions**, not punishing someone whose test failed.

## 19. Combining with Scrum, Kanban, XP, and Backlog

### 19.1. In Scrum

- **Product Owner** helps the team understand PBI goals and business examples.
- **Developers** are accountable for creating Increments and adhering to the DoD; building tests is part of creating quality, not just "QA's job."
- **Scrum Master** supports Scrum Team effectiveness and helps remove systemic impediments like chronically failing CI or large testing queues.
- **Sprint Planning** selects work based on realistic capacity, including verification effort.
- **Daily Scrum** helps Developers adapt to finish PBIs to DoD.
- **Sprint Review** focuses on the Increment and value; a green test suite does not replace user feedback.
- **Sprint Retrospective** selects technical improvements such as earlier testing, reducing flakiness, or increasing CI reliability.

The Scrum Guide **does not mandate JUnit, TDD, a test pyramid model, or a specific CI pipeline**. Those are engineering practices that can help a team fulfill Scrum commitments.

### 19.2. In Kanban

A Kanban system can visualize work across steps:

```text
Ready -> In Progress -> Review -> Verification -> Done
              WIP 2       WIP 2          WIP 2
```

This is an **illustrative board**, not a mandatory structure. Automating unit/integration tests can reduce verification waits; however, if the Review column is blocked due to too few authorized approvers, adding tests alone may not solve the whole problem.

Signals like **WIP, work item age, cycle time, and throughput** reveal how flow is affected. Flow metrics do not replace quality and outcome signals.

### 19.3. In XP

XP champions **TDD, Continuous Integration, Refactoring, Pair Programming, Collective Code Ownership, and Small Releases**. Practices reinforce one another:

- Clear tests make changes safer.
- Pairing aids behavior understanding and shares test-writing skill.
- CI catches integration defects early.
- Refactoring keeps code simple enough to keep testing and changing.
- Collective ownership lets others add tests/fix bugs wherever needed per rules.
- Delivering small software pieces brings user feedback sooner.

Do not adopt each practice as an isolated ritual while losing sight of **creating valuable, changeable software**.

### 19.4. User Stories, Backlog, and Measuring Value

A user story might state:

> "As an in-progress learner, I want to reopen the exact latest lesson so I can resume learning faster."

**Acceptance criteria** help the team discuss behavior; unit and integration tests convert part of those expectations into checks. Yet a story is only well chosen when **learner value** is understood, and the Increment is only Done when quality is met.

After delivery, the Product Owner must inspect feedback: do learners actually start faster? **Tests protect correctness; product data helps evaluate usefulness**.

## 20. Common Mistakes

| Mistake | Consequence | Adjustment |
| --- | --- | --- |
| "Having many unit tests makes the system safe." | Neglects API, data, permissions, and user journeys. | Test by risk across multiple layers. |
| "Unit tests must test every private method." | Brittle tests break on refactoring even when behavior is unchanged. | Prioritize contracts and observable outcomes. |
| "Mocking all dependencies is complete testing." | Tests may prove mocks work, not real integration. | Keep clear boundaries and necessary integration/contract tests. |
| "Only test the happy path." | Boundary or bad-data bugs slip through. | Test start/end, invalid cases, high risks. |
| "100% coverage proves zero bugs." | Coverage does not prove assertions or behaviors are sufficient. | Review test quality and uncovered risks. |
| "TDD means writing all tests before designing." | Loses small feedback loops and learning. | Red–Green–Refactor per small behavior. |
| "Only QA writes tests." | Testing arrives at Sprint end; Developers lack close feedback. | Quality is the whole team's responsibility; specialties complement each other. |
| "A green build is enough for Done." | DoD, security, usability, or release readiness may remain unmet. | Distinguish CI from Increment, DoD, and release. |
| "Red pipeline? Rerun until green." | Masks flakiness or real bugs, erodes trust. | Find root cause, control sources of non-determinism. |
| "Slow tests? Drop all integration tests." | Risks at interfaces between services may be missed. | Tier tests, optimize environments, select checks by risk. |
| "Tests depend on production data for realism." | Risks data leaks, unrepeatability, and user impact. | Use suitable test data and safe environments. |
| "No review needed if unit tests exist." | Tests do not automatically review all design decisions and risks. | Use review/pairing proportional to risk. |
| "Red tests prove the new Developer is bad." | People hide defects, quality drops. | Treat red tests as system signals to investigate. |
| "Add tests for every bug without classifying cause." | Suite bloats without fixing bottlenecks. | Ask why the bug escaped, pick the right verification layer. |
| "Every test must run on every keystroke." | Feedback too slow, breaks focus. | Use a fast local loop and deeper loop in CI. |
| "Tests are only valuable when finding lots of bugs." | Misses prevention and safe-refactoring benefits. | Value responsiveness, shared knowledge, and code changeability too. |
| "Running faster is always better." | Can reduce quality or raise production bugs. | Balance speed, reliability, outcomes, and side effects. |
| "A Kanban board with many Done tickets is good." | May optimize output instead of value. | Combine workflow, DoD, and user feedback. |

## 21. Four-Week Plan to Build a Feedback Foundation

This is a **step-by-step implementation suggestion** for an Agile team lacking automated tests, not a mandatory process.

| Week | Goal | Activities | Evidence to Check |
| --- | --- | --- | --- |
| **1 — Assess current state** | Know risks and feedback latency | Pick 1–2 error-prone behaviors; record build, test, CI times, flaky spots, and verification gaps | Risk list with examples, baseline metrics |
| **2 — Fast unit test loop** | Protect key business rules | Write normal/boundary tests; separate logic from dependencies when beneficial; name clearly and run easily locally | Repeatable suite, other Developers understand tests |
| **3 — Shared feedback via CI** | Every change passes reliable checks | Automate build, format/lint, unit tests, and needed integration/contract tests; publish results | PRs have transparent results, stable runners, diagnosable failures |
| **4 — Learn and improve** | Measure impact on workflow and quality | Inspect flakiness, CI duration, regressions, non-Done items; pick next small improvement | Adjustment decisions based on data, not just test counts |

If a project has high safety constraints or sensitive data, appropriate verification and controls are needed from the start; **do not use a four-week roadmap as an excuse to delay mandatory guardrails**.

### 21.1. Useful Collaboration Roles

- **Developers:** jointly design and maintain tests, code, and pipelines needed to create the Increment.
- **Testing specialists:** help uncover unclear cases, design test data, and shape verification strategy.
- **Product Owner:** clarifies goals, behavioral examples, and value-based priorities.
- **Scrum Master:** helps remove systemic impediments reducing Scrum Team effectiveness.
- **Operations/Security/DBA when needed:** support environments, access permissions, monitoring, and risk guardrails.

Exact responsibilities depend on organizational structure; the goal is **cross-functional collaboration**, not shifting all testing onto one person or separate department.

## 22. Checklists for Developers and Scrum Teams

### 22.1. Before Writing Tests

- [ ] Know the **user behavior or business rule** to protect.
- [ ] Distinguish **expected value** from current implementation details.
- [ ] Have examples of normal inputs, expected outcomes, and boundaries.
- [ ] Know which risks require unit, integration, contract, or E2E tests.
- [ ] Identified expectation sources: acceptance criteria, PO discussions, contracts, or suitable docs.
- [ ] Picked a small yet meaningful test boundary.

### 22.2. When Writing and Running Unit Tests

- [ ] Test name describes conditions and required behavior.
- [ ] Clear arrange, act, and assert sections.
- [ ] Test runs fast, independently, and repeatably.
- [ ] No uncontrolled dependencies on real time, network, or shared data.
- [ ] Does not mock the exact behavior under verification.
- [ ] Tests important boundaries and invalid inputs.
- [ ] Assertions actually check outcomes rather than just invoking code for coverage.
- [ ] When red, output gives enough detail to understand what broke.

### 22.3. When Integrating and Delivering an Increment

- [ ] Build, formatter/linter, and mandatory unit suite pass.
- [ ] Appropriate integration/contract/E2E or security checks executed.
- [ ] Logs, test data, and CI reports do not leak secrets.
- [ ] Pipeline only turns green after running all published steps.
- [ ] Flaky tests are not ignored without policy and tracking.
- [ ] Review/pairing performed proportionally to risk.
- [ ] Definition of Done met; do not call "code complete" "Done."
- [ ] Appropriate post-release error monitoring and user feedback collection in place.

### 22.4. When Improving Practices

- [ ] Track feedback time and reliability, not just test count.
- [ ] Inspect regression defects and why they escaped.
- [ ] Prioritize improving high-risk and frequently changing code.
- [ ] Avoid creating excessive brittle tests tied to implementation.
- [ ] Evaluate impact on cycle time, WIP, and ability to reach DoD.
- [ ] Combine quality with user outcomes.
- [ ] Agree on an improvement experiment with a review milestone.

## 23. Practice Exercises

### Exercise 1 — Identify the Right Verification Layer

For the "Resume Lesson" feature, assign each requirement to **unit, integration, contract, E2E, or experience testing** (multiple layers may apply) and explain:

1. Selecting the next lesson from the count of completed lessons.
2. API returning progress for the exact authenticated account.
3. Database persisting reliably across application restarts.
4. "Resume" button displayed clearly and easy to find on mobile.
5. Internal API and client sharing the same understanding of the `nextLessonId` field.

### Exercise 2 — Add Boundary Tests

For `ResumeLessonPolicy.nextLessonIndex` in section 6, propose at least five tests covering:

- Empty course.
- Learner completed all lessons.
- Completed count exceeds total.
- Negative values.
- Single-lesson course.

Explain **which rule is protected**, rather than merely listing inputs.

### Exercise 3 — Unit Tests Green Yet API Still Leaks Data

A service has comprehensive unit tests for the next-lesson rule. However, the endpoint takes `learnerId` from the request without checking that it matches the login session.

State:

1. What did the unit tests prove?
2. Why was the authorization bug not caught?
3. Where must A/B account tests be placed?
4. What must be addressed before declaring the PBI Done?

### Exercise 4 — Distinguish Stubs and Integration Tests

A payment module mocks the payment gateway to always return "success." Unit tests pass, yet production sees timeouts and retries causing duplicate transactions.

State:

- Which contract should be tested at the unit level?
- When is a mock needed to verify **no second call**?
- Which contract/integration tests are still required?
- How are idempotency and payment data risks protected?

### Exercise 5 — Red–Green–Refactor

Describe three TDD cycles for the rule:

> "If a learner still has access and has not completed the course, the system picks the next lesson; if completed, there is no lesson left to study."

In each cycle, record the expected red test, minimal green code, and potential refactoring step.

### Exercise 6 — Handling a Flaky Test

An access-expiry test uses `Instant.now()` and `Thread.sleep(1000)`. It occasionally fails in CI while usually passing on a laptop.

Explain:

1. What sources of non-determinism may exist?
2. How does injecting `Clock.fixed` help?
3. Why is "rerun until green" a dangerous sign?
4. If quarantining the test is necessary, what policies and guardrails must exist?

### Exercise 7 — Reading Coverage Properly

A team achieves **98% line coverage**, yet tests lack an assertion for when a learner has completed the course. After a logic edit, the product wrongly reopens the last lesson.

Analyze why high coverage was insufficient, write a compensating test, and suggest when mutation testing is helpful.

### Exercise 8 — Designing a Short Pipeline

Design a CI pipeline for a mid-sized Java team. Describe:

- Very fast local checks.
- Mandatory PR steps.
- When integration and security risk checks should run.
- How to surface root causes when tests fail.
- How to handle a broken main branch.
- Why a green pipeline does not automatically mean the Increment is released.

### Exercise 9 — Analyzing Before–After Metrics

Using the illustrative table in section 18.3 (unit tests 3→2 min, CI 25→12 min, flaky 12→4, regressions 6→3, PBIs Done 7→8):

1. State three positive signals.
2. List at least four confounding factors.
3. Propose one quality guardrail metric.
4. Write a cautious conclusion, **without claiming unproven causality**.

### Exercise 10 — Retrospective on Automated Feedback

In the last Sprint, three PBIs were integrated only in the final two days. CI takes 40 minutes; the team often ignores red results assuming tests are flaky.

Select **one or two improvement experiments** for the next Sprint—such as reducing WIP, fixing key flaky tests, slicing smaller, or speeding up the unit suite. Record **owner, evaluation milestone, measurement signals, and DoD guardrail**.

## 24. Core Takeaways

**Unit testing checks behavior at small, deterministic, repeatable boundaries.** It helps Developers get fast feedback, protect business rules, and refactor more safely. Tests should express **behavior**, have clear expectations, check boundary cases, and avoid pointless dependence on wall-clock time or external data.

**An automated feedback foundation** combines unit tests with builds, formatters/linters, CI, integration/contract tests, and risk-based verification layers. **Green CI does not prove the whole product is right**; build, DoD, release, and user outcome are distinct concepts.

**TDD, pair programming, refactoring, and Continuous Integration** support XP in making small, verifiable changes. In Scrum, these practices help Developers create Increments meeting the Definition of Done; in Kanban, they can reduce waiting time and workflow variability. However, **test counts, coverage, or velocity do not measure value by themselves**.

An Agile team learns effectively by sustaining the loop: **clarify behavior → write appropriate verification → make small changes → get automated feedback → integrate and deliver safely → observe users → improve**. The goal is not having as many tests as possible, but **valuable software that can change frequently with reasonable confidence**.

## References

1. Kent Beck, *Test Driven Development: By Example* (2002) — Red–Green–Refactor cycle and design through tests.
2. Kent Beck & Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd ed. (2004) — testing, continuous integration, refactoring, pairing, and XP values.
3. [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — JUnit Jupiter, `@Test`, `@ParameterizedTest`, `@CsvSource`, and assertions for Java.
4. Martin Fowler, [UnitTest](https://martinfowler.com/bliki/UnitTest.html) — understanding unit testing, boundaries, and feedback value.
5. Martin Fowler, [TestPyramid](https://martinfowler.com/bliki/TestPyramid.html) — strategy for combining test layers by cost and confidence.
6. Martin Fowler, [Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration, automated builds, and feedback on code changes.
7. Martin Fowler, *Refactoring: Improving the Design of Existing Code*, 2nd ed. (2018) — incremental structural changes while preserving behavior.
8. [Agile Alliance — Extreme Programming (XP)](https://agilealliance.org/glossary/xp/) — technical and collaborative practices supporting fast feedback.
9. [The Scrum Guide](https://scrumguides.org/scrum-guide.html), November 2020 edition — Scrum Team, Developers, Increment, Definition of Done, and empirical inspect-and-adapt events.
10. [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — delivering working software, technical attention, early feedback, and continuous improvement.
11. [Kanban Guide](https://kanbanguides.org/english/) — managing and observing workflow, WIP, work item age, throughput, and cycle time.

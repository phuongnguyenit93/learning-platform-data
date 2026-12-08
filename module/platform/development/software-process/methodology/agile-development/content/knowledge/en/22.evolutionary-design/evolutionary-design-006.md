# Safe Refactoring Backed by Testing Evidence

## 1. Why Does Evolutionary Design Require Safe Refactoring?

A Scrum Team developing an online learning platform delivered the "Continue learning" feature. In the first version, the rule determining the next lesson lived in one small service. A few Sprints later, the platform supports linear courses, self-paced open courses, learners switching devices, and more complex access conditions. The same rule gets copied into the API, the course page, and a study-reminder job.

When the Product Owner proposes a change—"learners who completed the final lesson should see a completed status"—Developers face a worrying situation: editing one snippet could break learning paths, progress reports, or access permissions. The team faces two bad options: **hesitate to change out of fear of breaking the system**, or **patch code quickly and let bugs surface late in production**.

**Evolutionary design** views software design as something refined continuously as the team understands more about needs, data, rules, and technical limits. Instead of predicting the entire architecture upfront, the team builds enough structure for the current problem, tests assumptions, and improves structure as new evidence arrives.

**Refactoring** is changing the **internal structure** of software while **preserving observable behavior** under its current contract. It makes code easier to understand, reduces duplication, and lowers the cost of future changes. **Testing** is a vital source of evidence confirming that structural edits have not accidentally broken active behavior.

Examples:

- Merging two duplicated progress checks into one shared helper while keeping identical outputs: **refactoring**.
- Changing the rule "next lesson in sequence" to "system-recommended lesson": **business behavior change**.
- Changing an endpoint used by the mobile app without compatibility support: **external contract change**, which cannot simply be called safe refactoring.
- Adding tests around legacy functionality before restructuring: **building feedback guardrails**, grounding the refactor in evidence.

Within **AGILE_DEVELOPMENT**, this practice supports incremental Increment delivery, early feedback, and responsive change across Scrum, Kanban, and XP. TDD, regression testing, continuous integration, and the Definition of Done let teams evolve design **without trading off quality every time a new user story arrives**.

> **Core principle:** Refactoring is not "rewriting to look pretty." Identify the contract to preserve, protect it with meaningful tests, change structure in small steps, and verify continuously.

## 2. How Do Refactoring, Bug Fixing, Feature Additions, and Rewrites Differ?

In technical discussions, saying "We need to refactor" can hide very different intents. Classify them so **evidence, risk, and planning** match the actual work.

| Activity | Primary purpose | Observable behavior | Example |
| --- | --- | --- | --- |
| **Refactoring** | Improve structure, readability, and modifiability | **Preserved per protected contract** | Extract duplicated progress-check helper |
| **Bug fix** | Correct behavior that violates the right rule | **Changes from wrong to right** | Block unauthorized users from opening lessons via direct link |
| **Feature development** | Satisfy a new need or capability | **Adds/changes capabilities** | Allow learners to pick custom learning paths |
| **Architectural change** | Adjust system structure, responsibility boundaries, or deployment | May preserve or alter behavior; usually higher risk | Extract progress service from a monolith |
| **Rewrite** | Replace most of an implementation with a new one | Easy to miss or break contracts without evidence | Rebuild the entire enrollment module on another platform |

Real backlog items often combine multiple types of work. For instance, fixing a lost-progress bug may require **writing a reproduction test → fixing behavior → refactoring state handling → running integration tests**. Crucially, do not bundle everything into one giant commit and call it all a refactor: when tests turn red, the team struggles to tell which part changed the outcome.

### Refactoring Is Not Synonymous with "Performance Optimization"

Replacing an algorithm with a faster one yielding equivalent outputs and observable contracts can be an internal improvement. However, performance itself may be an **observable requirement**: latency, resource usage, return ordering, or query limits can affect users. If a performance change alters outputs or committed operational conditions, treat it as a behavior/contract change and verify accordingly.

### Do Not Refactor Broken Behavior Assuming It Must Be Preserved

A legacy system may grant wrong permissions or allow duplicate enrollments. Characterization tests capture that behavior to prevent accidental drift while splitting code, yet **broken behavior must never become the permanent acceptance standard**. Separate:

1. **Actual current behavior** – what the code does today.
2. **Correct business behavior** – what authorized domain owners confirm.
3. **Structural change** – code improvement without intentionally changing contracts.
4. **Intentional behavior change** – fixing bugs or adding agreed capabilities.

## 3. What Does "Preserving Behavior" Actually Preserve?

Observable behavior is more than a single method's return value. Depending on context, it can include:

- Business outcomes: which lesson opens, which enrollment state is created.
- Error outcomes: which inputs are rejected, which exceptions or contract error codes are returned.
- Access control: who sees content, and who is blocked even via direct API calls.
- Data: what changes persist, and how invariants and integrity are maintained.
- External interfaces: endpoints, schemas, event contracts, API statuses.
- External side effects: whether duplicate emails, charges, or notifications are triggered.
- Committed operational qualities: latency bounds, ordering, availability, or required audit logs.

Not every internal detail is a contract. Renaming a local variable or extracting a private helper rarely affects callers. Yet a public method invoked across many components can be a **contract**, even if programmers think of it as "just a technical detail."

### Example Contract Matrix for "Continue Learning"

| Condition | Behavior to preserve during refactoring | Appropriate verification |
| --- | --- | --- |
| Authorized learner finished 1/3 lessons | Opens lesson 2 | Unit/service tests plus one flow test |
| Authorized learner finished zero lessons | Starts at lesson 1 per course rules | Rule unit test, service test |
| Learner finished the final lesson | Does not generate nonexistent lesson 4 URL | Boundary unit test, selective API/UI test |
| Unauthorized user | Cannot access restricted content | Security/API integration test |
| Negative progress or above total lessons | Does not silently send learner to wrong lesson | Unit test and API error handling |
| Legacy progress records | Preserves meaning across schema or adapter edits | Integration/contract test with representative fixtures |

**Ordering and error reporting can also matter.** For example, the system may intentionally check permissions before exposing progress validation details; swapping the order can leak information through error messages. If you want to change the contract, treat it as an intentional change rather than "code cleanup."

### When Should You Ask Business Stakeholders?

If it is unclear whether "completed the last lesson" means finished watching the video, passed a quiz, or received instructor grading, that is a **business question**. Developers should not pick a rule unilaterally and write tests to legitimize their guess. Use refinement, Three Amigos/ATDD, or direct conversation with the Product Owner and domain experts to confirm.

## 4. What Evidence Do Tests Provide—and What Do They Not?

A test suite is a **bounded set of evidence**: it verifies the scenarios and properties it was designed to check. Green tests raise confidence, yet are not mathematical proof that the entire system is defect-free.

| Evidence source | Can protect | Does not guarantee on its own |
| --- | --- | --- |
| **Unit test** | Pure rules, boundary values, state transitions | Real transactions, cross-service APIs, integrated permissions |
| **Component/service test** | Behavior via service interfaces with controlled dependencies | Real whole-system behavior when dependencies are mocked |
| **API/contract test** | Provider–consumer contracts, response shapes/statuses | End-to-end business workflows |
| **Integration test** | Database, queue, transactions, component compatibility | All user scenarios or external systems |
| **End-to-end test** | One realistic journey across key components | Every variant; UI tests are often slow and environment-sensitive |
| **Security/performance checks** | Authorization, data leaks, performance/reliability per criteria | Product value or unknown vulnerabilities |
| **Observability and canary** | Anomalies in live environments, post-deploy impacts | Does not replace pre-release testing |
| **Review and domain expertise** | Missing test/design risks, flawed assumptions | Does not replace execution evidence |

### "Easy" Refactors vs. "High-Risk" Refactors

Renaming a small private variable with IDE tooling needs far less verification than splitting a service handling payments or changing an API contract with multiple clients. **Evidence rigor must scale with impact.**

Whenever refactoring touches access control, long-lived data, concurrency, or external integrations, add tests at the appropriate boundaries. Unit tests on a new class cannot prove data invariants or compatibility when two service versions coexist.

### "High Coverage" Can Still Miss Critical Behavior

100% line coverage does not guarantee catching two concurrent enrollment requests, one account reading another account's data, or a migration dropping legacy records. Coverage shows **which code executed**, whereas test assertions and risk modeling decide **what was actually verified**. Mutation testing can test assertion strength in places, yet still does not replace integration testing or security analysis.

## 5. The Safe Refactoring Loop: Prepare – Small Change – Verify

A practical workflow can include:

1. **Define a concrete design goal.** E.g., reduce progress-rule duplication before adding error-prone edge cases.
2. **Bound the behavior to preserve.** Identify caller contracts, high-risk scenarios, and data invariants.
3. **Build or strengthen test evidence.** Use existing tests, add missing cases, consider characterization tests for legacy areas.
4. **Confirm a green baseline.** Ensure tests reflect true behavior and pipelines/environments are reliable; if tests already fail, understand why.
5. **Make one small structural change.** E.g., extract method, rename, move method, controlled deduplication.
6. **Run appropriate tests.** Start fast at unit level, then run broader risk-based checks before integrating.
7. **Review behavioral differences and diffs.** When tests go red, distinguish structural mistakes, test data, environment issues, or wrong assumptions.
8. **Integrate early into mainline.** Use CI, contract/integration tests, and avoid long-lived branches.
9. **Iterate step by step**, expanding refactoring only while evidence remains solid.
10. **Evaluate outcomes.** Is code easier to change, less duplicated, or lower-risk in practice? Were new bottlenecks introduced?

~~~mermaid
flowchart TD
    A["Refactoring goal + contract boundaries"] --> B["Select regression and risk tests to protect"]
    B --> C["Reliable test baseline"]
    C --> D["One small structural change"]
    D --> E["Run appropriate tests + inspect diff"]
    E --> F{"Contract behavior preserved?"}
    F -->|"No / unclear"| G["Investigate, revert, or fix small step"]
    G --> C
    F -->|"Yes"| H["CI, contract/integration tests as needed"]
    H --> I{"Further valuable improvements?"}
    I -->|"Yes"| D
    I -->|"No"| J["Integrate, record outcomes, continue delivery"]
~~~

**You do not need to run full end-to-end suites after every variable rename.** Optimize feedback speed by running fast local tests during edits, then applying broader risk-based suites at integration and before declaring an Increment satisfies the Definition of Done.

### Refactoring Should Have a Clear Stopping Point

A reasonable goal is "consolidate progress checks into one place, remove two copies, and add tests for final lessons and invalid inputs." A goal like "make the architecture super clean" can drag on without bounds, struggle to justify value, and morph into a rewrite.

## 6. Java Example: Two Duplicated Rules Before Refactoring

Suppose a module has two methods: one builds the URL for the next lesson and one builds its display label. Both check access permission and completed lesson count.

**Illustrative contract:**

- If the learner lacks access: return `"NO_ACCESS"`.
- If authorized, yet total lessons is invalid or completed count is out of bounds: throw `IllegalArgumentException`.
- If all lessons are completed: return `"FINISHED"`.
- If lessons remain: `linkFor` returns `/lessons/N`, `labelFor` returns `Lesson N`, where N equals consecutive completed lessons plus one.

This rule serves **linear courses** only, not self-paced open courses or multi-device sync scenarios. Access permission is passed in as a parameter to illustrate contract vs. structure; in real systems, **server-side authorization** also requires API/integration testing.

### 6.1. Code Before Refactoring

~~~java
public final class LessonNavigation {
    public String linkFor(int completed, int total, boolean hasAccess) {
        if (!hasAccess) {
            return "NO_ACCESS";
        }
        if (total < 1 || completed < 0 || completed > total) {
            throw new IllegalArgumentException("Invalid progress");
        }
        if (completed == total) {
            return "FINISHED";
        }
        return "/lessons/" + (completed + 1);
    }

    public String labelFor(int completed, int total, boolean hasAccess) {
        if (!hasAccess) {
            return "NO_ACCESS";
        }
        if (total < 1 || completed < 0 || completed > total) {
            throw new IllegalArgumentException("Invalid progress");
        }
        if (completed == total) {
            return "FINISHED";
        }
        return "Lesson " + (completed + 1);
    }
}
~~~

The code behaves correctly within its assumptions, yet **validation and course-completion rules are duplicated**. Someone might fix `completed == total` in `linkFor` and forget `labelFor`. This is a purposeful refactoring opportunity.

### 6.2. Write Behavioral Tests Before Changing Structure

Example using JUnit Jupiter (JUnit 5):

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class LessonNavigationTest {
    private final LessonNavigation navigation = new LessonNavigation();

    @Test
    void keepsLinkAndLabelForNextLesson() {
        assertEquals("/lessons/2", navigation.linkFor(1, 3, true));
        assertEquals("Lesson 2", navigation.labelFor(1, 3, true));
    }

    @Test
    void startsAtFirstLessonWhenNoneCompleted() {
        assertEquals("/lessons/1", navigation.linkFor(0, 3, true));
        assertEquals("Lesson 1", navigation.labelFor(0, 3, true));
    }

    @Test
    void returnsFinishedAtLastLesson() {
        assertEquals("FINISHED", navigation.linkFor(3, 3, true));
        assertEquals("FINISHED", navigation.labelFor(3, 3, true));
    }

    @Test
    void deniesAccessBeforeExposingProgressValidation() {
        assertEquals("NO_ACCESS", navigation.linkFor(-1, 0, false));
        assertEquals("NO_ACCESS", navigation.labelFor(-1, 0, false));
    }

    @Test
    void rejectsInvalidProgressForAuthorizedLearner() {
        assertThrows(IllegalArgumentException.class,
                () -> navigation.linkFor(4, 3, true));
        assertThrows(IllegalArgumentException.class,
                () -> navigation.labelFor(-1, 3, true));
        assertThrows(IllegalArgumentException.class,
                () -> navigation.linkFor(0, 0, true));
    }
}
~~~

We protect **observable results and meaningful check ordering**, rather than asserting that the code must contain two `if` statements or a specific private method. Once tests pass on the old code, the team has a foundation to try structural edits.

### 6.3. Refactor: Consolidate the Rule into One Private Method

~~~java
import java.util.OptionalInt;

public final class LessonNavigation {
    public String linkFor(int completed, int total, boolean hasAccess) {
        if (!hasAccess) {
            return "NO_ACCESS";
        }
        OptionalInt next = nextLessonNumber(completed, total);
        return next.isPresent()
                ? "/lessons/" + next.getAsInt()
                : "FINISHED";
    }

    public String labelFor(int completed, int total, boolean hasAccess) {
        if (!hasAccess) {
            return "NO_ACCESS";
        }
        OptionalInt next = nextLessonNumber(completed, total);
        return next.isPresent()
                ? "Lesson " + next.getAsInt()
                : "FINISHED";
    }

    private OptionalInt nextLessonNumber(int completed, int total) {
        if (total < 1 || completed < 0 || completed > total) {
            throw new IllegalArgumentException("Invalid progress");
        }
        return completed == total
                ? OptionalInt.empty()
                : OptionalInt.of(completed + 1);
    }
}
~~~

What changed is **structure**: one shared rule instead of two copies. What stayed fixed per contract:

- Same public methods and parameters.
- Same links, labels, finished state, and access denials.
- Same invalid-input conditions and exception types.
- Same priority checking access before exposing progress errors.

After this step, re-run unit tests to confirm **no observable differences in protected scenarios**. New scenarios may still need additional tests; there is no absolute guarantee where tests do not cover every contract edge.

### 6.4. Why Does the Private Method Not Need Direct Testing?

`nextLessonNumber` is an implementation detail. Testing the two public methods ensures **Extract Method** does not couple tests to private naming or extraction choices. If tests only pass after rewriting assertions to fit the new code, double-check whether you accidentally changed behavior instead of refactoring.

### 6.5. When Should This Code Evolve Further?

If multiple course types arrive later, the team may model a lesson-selection policy rather than checking a single `completed` integer. That is **evolutionary design driven by new demand**. Do not add a complex plugin system, interface tiers, and hierarchies just because you imagine dozens of future course types.

## 7. Common Refactoring Moves and Required Verification

| Technique | Goal | Risk / verification |
| --- | --- | --- |
| **Rename internal variable/method** | Clearer domain intent | IDE, compiler, and relevant tests; verify public API scope |
| **Extract Method** | Break up long functions, name rules | Tests protecting branches and check order; avoid altering side effects |
| **Inline Method** | Remove abstraction layers that obscure code | Behavior tests and check call sites |
| **Move Method/Field** | Place responsibility where it belongs | Boundary tests and dependency impact checks |
| **Extract Class** | Split two responsibility groups changing for different reasons | Public API tests; watch data links and lifecycle |
| **Remove Duplication** | Single source for one rule instead of copies | Test variants to avoid merging distinct business rules |
| **Introduce Parameter Object** | Group related parameters, clarify contract | Verify signature compatibility with existing callers |
| **Replace Conditional with Polymorphism/Strategy** | Separate complex behavior variants | Protect all existing branches, errors, and boundary values |
| **Encapsulate Collection/State** | Prevent external invalid state mutations | Verify invariants and observable interactions |

Do not apply every technique in a single story. If a structural edit makes code harder to grasp, adds indirection, and increases comprehension time, it is rarely an improvement.

### Small Reversible Steps Beat "Major Surgery"

For a long function: first add tests for key business branches; extract one pure calculation; run tests; rename clearly; run tests; separate database dependencies; verify integration. Every step **can be understood and reverted** if surprises arise.

Conversely, changing schemas, splitting services, swapping HTTP frameworks, and altering authorization rules in one change turns red test suites into a diagnostic nightmare. For major transitions, find ways to break out **compatible incremental steps**.

## 8. Legacy Code: Building Characterization Tests When No "Safety Net" Exists

In a legacy system, you may encounter a 1,000-line routine with zero tests, direct database calls, system clock reads, and email sending. You cannot simply say "refactor safely" when the team **does not know current behavior and has no way to detect differences**.

**Characterization tests** record part of **actual existing behavior** to catch unintended changes. They are especially useful when reliable specifications are missing. Yet they never prove old behavior is right for the business.

### 8.1. Practical Workflow for Legacy Systems

1. **Identify an observable boundary:** a public API, a batch job, or a function with clear inputs/outputs.
2. **Pick representative data and risky cases:** main paths, boundaries, error cases, and legacy data.
3. **Run the current version in a safe environment:** record reproducible outputs and conditions.
4. **Write tests capturing current state:** mark clearly that tests protect compatibility, not necessarily right rules.
5. **Control sources of nondeterminism where appropriate:** clocks, randomness, external services, test fixtures.
6. **Introduce a small "seam":** move external side effects behind a controllable adapter or boundary.
7. **Refactor one step and verify:** if outputs differ, investigate before accepting.
8. **Reconcile against business rules:** if legacy behavior is wrong, plan an intentional behavior change with new criteria.

### 8.2. How Can Golden Master / Snapshot Testing Help?

Given a chosen input dataset, the team records outputs from the old version as a **baseline**, then runs the new version to compare. This helps spot discrepancies in systems difficult to unit test.

However, if the baseline contains **old bugs, sensitive data, random timestamps, or unstable ordering**, literal comparisons can be noisy or leak data. You must:

- Use reproducible, non-sensitive test data.
- Normalize only **non-contract fields**, never masking important behavior.
- Document known baseline bugs requiring separate fixes.
- Pair with business acceptance tests rather than treating snapshots as the sole truth.

### 8.3. Creating a "Seam" to Test Dependencies

A progress service that calls the database, reads system time, checks permissions, and sends notifications directly is hard to test. Separate **pure rules** from infrastructure adapters, then use purposeful test doubles to construct scenarios.

However, fake databases do not fully simulate transactions, locks, or concurrency. Even when unit tests pass, data invariants and cross-component interactions must still be guarded by **risk-appropriate integration/contract tests**.

## 9. Refactoring Code While Preserving API and Data Contracts

Some changes look like "restructuring" yet directly affect active callers. For example, renaming JSON fields, changing `PENDING` to `WAITING`, converting a sync API to async, or altering database schemas without backward compatibility.

### 9.1. Expand – Migrate – Contract for Non-Simultaneous Changes

A common low-risk strategy for changing contracts:

1. **Expand:** add new fields/contracts while still supporting the old format.
2. **Migrate:** move callers and data incrementally; verify both old and new formats work during transition.
3. **Contract:** drop old compatibility parts only after proving no dependents remain and data migrated validly.

For example, the old API returns `lastCompletedLesson`; the new model needs `completedLessonIds` for open courses. Never delete the old field immediately while mobile apps still use it. Supply compatible transitional data, migrate clients one by one, monitor errors, and clean up the old contract once criteria pass.

~~~mermaid
flowchart LR
    A["Current contract/data"] --> B["EXPAND: support old + new structures"]
    B --> C["MIGRATE: transition clients/data in waves"]
    C --> D{"Compatibility and quality evidence met?"}
    D -->|"Not yet"| E["Fix, monitor, and re-verify"]
    E --> C
    D -->|"Yes"| F["CONTRACT: remove legacy structure cleanly"]
~~~

This is a **contract transition strategy** supporting evolutionary design, not a pure method-level refactor. Because it manages external change, it needs separate planning, decision authority, and evidence.

### 9.2. Key Verification Checks During Transitions

| Area | Evidence to inspect |
| --- | --- |
| **API/contract** | Old and new consumers read valid statuses; error codes and key fields stay intact |
| **Data migration** | Legacy data converts completely without loss/duplication; verification and recovery exist |
| **Transactions/concurrency** | Duplicate or concurrent requests do not break invariants |
| **Authorization** | No wrong permissions granted under either old or new state |
| **Operations** | Multi-version deploys, rollbacks, and error monitoring evaluated per data characteristics |
| **User journeys** | Critical flows continue working as parts roll out |

### Feature Flags Do Not Solve Every Risk

A feature flag helps hide or enable behavior during rollout. It **cannot automatically repair miswritten data or undo destructive migrations**. Data changes require backup/recovery plans, compatibility, and checks aligned with operational policies.

## 10. Multi-Layer Testing When Refactoring Across Components

When extracting a progress module out of a monolith, risks shift from algorithms alone to **inter-service communication**. Combine evidence across layers:

| Test layer | Example check when extracting progress module |
| --- | --- |
| **Unit** | Linear next-lesson selection rules remain unchanged |
| **Service/component** | Service returns `FINISHED` for learners who completed the course |
| **Contract** | Course-page clients parse both old and new response fields during transition |
| **Database integration** | Progress writes, retries, and migrations preserve data integrity |
| **Security/API** | Cannot fetch another learner's progress by swapping IDs |
| **End-to-end** | Authorized learner opens the next lesson from the course page |
| **Observability** | Suitable telemetry catches error spikes and anomalies post-rollout |

### Gherkin Expressing User Contracts

~~~gherkin
Feature: Continue learning after improving progress module design

  Scenario: Authorized learner opens the next lesson
    Given the learner is logged in and has access to the linear course
    And the learner completed the first lesson of a three-lesson course
    When the learner opens the course page and chooses "Continue learning"
    Then the system opens the second lesson
    And saved progress is not corrupted

  Scenario: Completing the final lesson
    Given an authorized learner who completed all three lessons
    When the learner opens the course page
    Then the system displays the completed status
    And does not generate a link to a fourth lesson

  Scenario: Unauthorized access
    Given a user without permission to access the course
    When the user requests the API to open a restricted lesson
    Then the system denies restricted content
    And does not expose another learner's private progress data
~~~

These examples represent **behaviors to maintain**, yet do not cover all multi-device sync, legacy data, or high-load cases. Explicitly note unprotected areas instead of claiming "100% safe refactor."

## 11. Combining TDD, ATDD, and Characterization Tests

| Practice/technique | When to use | Contribution to refactoring |
| --- | --- | --- |
| **TDD – Red/Green/Refactor** | Developing or editing a small rule | Steers design and builds fast behavioral safety nets |
| **ATDD** | Stories/business criteria lack shared understanding | Aligns acceptance examples before building changes |
| **BDD/Gherkin** | Need shared language between business and engineering | Creates readable examples verifiable at appropriate layers |
| **Characterization tests** | Legacy code lacks specs/evidence | Captures existing behavior to flag unintended changes |
| **Contract/integration tests** | Refactoring touches DB, APIs, messages, or multiple modules | Catches wiring defects unit tests miss |
| **Exploratory testing** | Complex behavior, new risks, or knowledge gaps | Uncovers edge cases scripted suites overlooked |

### TDD and Refactoring Share a Crucial Boundary

The **Red – Green – Refactor** loop builds new behavior from tests and refines design while green. In a **pure refactor**, start with **existing behavior protected by green tests**, adjust structure step by step, and keep tests green after each move. Intentionally writing a red test for missing behavior moves into **feature development or bug fixing**, no longer pure refactoring.

### ATDD Keeps Refactoring Anchored to Needs

Suppose Developers want to merge multiple enrollment statuses into one enum. If business stakeholders distinguish `PENDING` from `ACTIVE` regarding learning permissions, merging must not erase that meaning. A brief Three Amigos chat and example table verify boundaries before restructuring.

## 12. Organizing Automated Feedback and CI to Catch Drift Early

Manual verification of refactors fails predictably: developers forget certain tests, teammates introduce new APIs, or branches merge after mainline diverged widely.

**Continuous Integration (CI)** re-runs appropriate checks as code integrates frequently. An illustrative pipeline:

~~~mermaid
flowchart TD
    A["Small refactor + local unit tests"] --> B["Integrate change"]
    B --> C["Build/static checks"]
    C --> D["Unit + service tests"]
    D --> E["Contract/integration tests"]
    E --> F["Smoke/E2E and key risk checks"]
    F --> G["Increment evaluated against DoD"]
    G --> H["Appropriate rollout and feedback monitoring"]
    C -. "Red" .-> X["Identify root cause and fix"]
    D -. "Red" .-> X
    E -. "Red" .-> X
    F -. "Red" .-> X
    X --> B
~~~

### Practical Agreements When CI Turns Red

1. Verify whether the failure stems from the new edit or a flaky test/pipeline.
2. Never edit expected results to "match new code" without an explicit behavior-change decision.
3. If a contract broke unintentionally, revert or fix the refactor before piling on more edits.
4. If new tests uncover an **old bug**, separate the business defect from the refactor goal and report the risk.
5. Do not permanently disable mandatory checks merely for speed.

A slow, flaky pipeline also needs fixing. Yet **dropping heavy tests** is wrong when those tests guard critical data, permissions, and compatibility.

### Do Not Run Every Test at Every Step

During `Extract Method` on a pure class, fast unit tests offer rapid feedback. Before merging or releasing an API-touching refactor, run broader suites. Test execution strategy balances **feedback latency, risk level, reliability, and infrastructure cost**.

### Unexecuted Code Is Not Runtime Evidence

Java/JUnit examples here illustrate how to write tests and refactors; in real projects, **execute them in proper environments** alongside integration suites. Reading code or reviewing tests on paper does not prove the system works live.

## 13. Controlled Rollout and Production Observability

Even when unit, integration, and contract tests pass, major refactors can still hit real-environment characteristics tests failed to simulate: concurrent load, legacy data, rare clients, network glitches, or specific configs.

For high-risk changes, consider:

- **Canary rollout:** serve a controlled slice of traffic and inspect signals before widening.
- **Feature flags:** toggle behavioral paths where design and data permit.
- **Shadow traffic/differential testing:** compare old and new outputs on eligible requests without unintended side effects.
- **Parallel run:** execute both paths for a bounded period to verify output agreement.
- **Observability:** watch errors, latency, anomalous states, and user outcomes.

These techniques carry their own costs and risks. For example, **never execute the same real payment or send the same customer email twice** just to compare versions. Shadow traffic must handle personal data and side effects safely.

### Define Guardrails Before Deployment

| Guardrail | Example signal | When to act |
| --- | --- | --- |
| **Access control** | Unblocked unauthorized access attempts or data exposure signs | Follow incident response immediately; never wait for Sprint Review |
| **Progress integrity** | Lost, duplicated, or corrupted progress records | Investigate, limit blast radius, recover per policy |
| **API reliability** | Error rates, timeouts, latency vs. targets | Check acceptance thresholds and rollback readiness |
| **Learning capability** | Rate of eligible learners opening the right next lesson | Verify the feature remains usable post-change |

Do not invent arbitrary percentages for every product. Thresholds, alert rules, and mitigations must match **real risk and operational commitments**.

### Rollback Is Not Always Enough

Rolling back application code restores behavior only when no incompatible data changes occurred. If a migration deleted records or wrote invalid states, **data recovery, forward fixes, and consistency verification** are needed. Data-touching refactors must plan for this upfront.

## 14. How Much Refactoring Is Enough? Tying Code Quality to Product Value

Not every imperfect snippet demands immediate refactoring. Good engineering lowers change costs, yet technical investment must weigh **impact, edit frequency, risk, and product goals**.

### Prioritize High-Friction Code Areas

| Signal | Meaning to examine | Suitable approach |
| --- | --- | --- |
| Duplicated rule drifting between two places | High change cost, bug-prone | Write variant-protecting tests, then consolidate |
| Every tiny edit breaks many integration tests | Over-tight design/coupling or implementation-coupled tests | Review test design and separate boundaries |
| One class handles HTTP, DB, auth, and business rules | Hard to grasp and isolate failures | Extract pure rules or adapters incrementally |
| Code review queues choke on giant PRs | Slow feedback, high integration risk | Split refactoring into small, reviewable steps |
| Stable, rarely changed, low-risk feature | Likely low ROI right now | Note technical debt and monitor; skip stylistic rewrites |
| Core module facing major upcoming business changes | Current design may block delivery | Targeted refactor ahead of or alongside the new slice, keeping tests green |

### Boy Scout Rule Within Sensible Limits

"Leave code slightly cleaner than you found it" supports steady improvement: better naming, removing minor duplication, adding a missing test. Yet if a tiny bug-fix PR restructures dozens of unrelated files, review load and risk climb. Distinguish **tidy improvements scoped to current work** from **major refactors needing separate plans and evidence**.

### Framing Refactoring Value to the Product Owner

Instead of "we want to clean up the module," clarify:

> "Enrollment permission logic is duplicated in three places; the last two edits broke another path. We want to add regression tests for access scenarios and consolidate the rule into one place. This lowers the risk of shipping broken permissions when adding approval-based courses and helps deliver future changes faster and safer."

This framing connects technical work to **product risk, delivery capability, and upcoming needs**. You do not need fabricated dollar ROI metrics; recurring bugs, fix durations, and uncertainty serve as concrete evidence.

## 15. How Do Scrum, Kanban, XP, and Lean Support Safe Refactoring?

### XP: Testing and Refactoring as a Continuous Engineering Rhythm

In XP, **TDD, refactoring, continuous integration, simple design, and collaborative practices** keep code evolving in small steps. When tests guard behavior, refactoring stops being a delayed "big cleanup" and happens alongside value delivery.

### Scrum: Quality Bound to Definition of Done

Scrum mandates no specific refactoring technique, yet **Increments must meet the Definition of Done**. Developers own quality and choose refactoring and tests needed to satisfy DoD and reduce risk across Product Backlog Items. The Product Owner provides value context and orders the Product Backlog effectively.

**Sprint Review** inspects Sprint outcomes and product direction—it is not a late QA gate for code failing DoD. **Sprint Retrospective** helps the team uncover why refactoring gets delayed, such as oversized PRs, weak CI, or missing improvement space.

### Kanban: Reducing Refactoring Queue Time

A small refactor can drag on for weeks if items sit awaiting review, testing, or constant interruptions from concurrent work. Using **WIP limits, work item age, cycle time, and throughput** surfaces bottlenecks so work finishes before new work starts.

Never treat merged pull request counts as a value metric. Successful refactoring **preserves behavior and makes future changes safer**, not just more commits.

### Lean: Optimizing the Whole System

If programmers code faster while defects surface late in QA, value delivery remains slow. Lean highlights wait time, rework, integration, and operations across the **entire value stream**, from need to usable Increment. Targeted refactoring cuts **waste caused by hard-to-change structure** when it genuinely reduces bugs and lead time.

### ATDD and User Stories Still Matter

Technical refactoring does not verify whether the team understood the right need. For new capabilities, user stories and acceptance examples define desired behavior; TDD/refactoring support safe implementation. Tests verify code against criteria, while the product still needs **user outcome** tracking and real feedback.

## 16. Measuring Refactoring Impact Without Vanity Metrics

Structural edits should be evaluated against their stated goal. Useful signals:

| Metric/evidence | Question | Caution |
| --- | --- | --- |
| **Regressions in related code** | Do subsequent edits trigger fewer unintended bugs? | Never generalize from one Sprint or one incident |
| **Time to change one rule** | How many places and how long to add a business variant? | Tasks of differing complexity may not compare directly |
| **CI feedback latency** | How fast and reliably are regressions caught? | Fast pipelines missing critical tests are inadequate |
| **Test flakiness/reproducibility** | Are red builds meaningful and diagnosable? | Never delete tests just to turn builds green |
| **Cycle time/work item age** | Do stories in that code area finish more steadily? | Account for work type, WIP, and dependencies |
| **Edit scope per change** | Are multiple copies still edited across the codebase? | Line counts do not directly measure design quality |
| **Contract/integration failures** | Are component contracts breaking unintentionally less often? | Separate intentional changes from compatibility bugs |
| **Outcomes and guardrails** | Are users served safely and achieving goals? | Clean code that increases data bugs is failure |

### Example Interpretation

Suppose the team previously edited three classes to adjust a progress rule, and post-refactor only one edit point plus a fast regression suite is required. That is **evidence of improved adaptability in that scenario**. Still monitor upcoming real changes to confirm the abstraction stays helpful rather than introducing new coupling.

If line count drops 20% while adding cryptic conditionals and brittle tests, you cannot claim a successful refactor from line reduction alone.

## 17. Anti-Patterns That Turn Refactoring into Risk

| Anti-pattern | Consequence | Adjustment |
| --- | --- | --- |
| **Changing behavior and structure in one huge step** | Red tests hard to diagnose, hard rollback | Separate refactoring from features/bug fixes whenever practical |
| **Relying solely on unit tests** | Misses API, DB, authorization, and concurrency bugs | Add risk-based contract/integration/security tests |
| **Treating 100% coverage as safety proof** | May still miss key assertions or edge cases | Check boundary behaviors, invariants, and real failures |
| **Refactoring legacy code without knowing current behavior** | Accidentally breaks behaviors clients rely on | Use characterization tests, observation, and contract clarification |
| **Treating golden masters as absolute business truth** | Freezes legacy bugs or sensitive data | Separate current state from desired rules with domain owners |
| **Coupling tests tightly to private methods** | Valid structural changes break tests | Prefer testing observable contracts |
| **Mocking every integration** | Misses transaction, contract, and race bugs | Keep selective integration tests for high risks |
| **Long-lived unintegrated refactoring branches** | Merge conflicts, drift from mainline | Slice small and integrate frequently |
| **Breaking APIs/schemas without compatibility** | Breaks clients and data during coexisting deploys | Use Expand–Migrate–Contract and compatibility checks |
| **Assuming feature flags fix bad data** | Code rollback leaves corrupted data behind | Prepare data recovery and migration plans |
| **Skipping red tests to merge on time** | Loses safety evidence; Increment may fail DoD | Investigate failures rather than hiding risk |
| **Polishing structure unrelated to demand** | Over-investing in stable low-value code | Focus on high-friction, high-risk, active areas |
| **Letting refactors snowball into full rewrites** | Slow value delivery, too many unknowns at once | Slice smaller, use strangler/adapters, compatible steps |
| **Equating "green tests" with "valuable product"** | Technically sound yet unhelpful to users | Keep measuring outcomes and Product Goal progress |
| **Ranking individuals by refactor/ticket counts** | Encourages performative splits and hides errors | Use metrics to improve whole-team delivery |

### Not Every Risk Needs Another UI Test

If a pure rule executes in milliseconds, do not spin up a browser for every case. If bugs happen at the contract between two services, adding dozens of unit tests inside one service will not help. Place checks at the **test layer closest to where the risk occurs**.

## 18. Practice Exercise: Refactoring the Enrollment Status Module

### 18.1. Scenario

The learning platform has two nearly identical code paths:

- An API returning enrollment request status for UI display.
- A service deciding whether a learner can open the first lesson.

Both inspect `PENDING`, `ACTIVE`, and `REJECTED`, yet logic is duplicated. One programmer plans to unify them into `isEnrolled()` returning `true` for both `PENDING` and `ACTIVE`, arguing "the learner submitted a request." That risks granting access before approval.

**Agreed illustrative business rule:** only `ACTIVE` grants access to restricted content; `PENDING` merely means waiting; `REJECTED` grants no access. No business rule change is requested in this exercise.

### 18.2. Learner Tasks

1. State the refactoring goal and list **observable behaviors that must hold**.
2. Write at least **five regression tests** covering the three statuses, unauthorized users, and invalid inputs.
3. Explain why allowing `PENDING` to open lessons is a **behavior change**, not refactoring.
4. Pick one small step to remove duplication without conflating rules.
5. Identify which tests belong at **unit**, **API/integration**, and **security** layers.
6. Outline the execution sequence: baseline tests, one structural edit, re-test, integrate, inspect outcomes.
7. If legacy databases store `WAITING` mapped to `PENDING`, how would you verify compatibility?
8. State one metric for **code changeability** and two post-refactor guardrails.

### 18.3. Contract and Reference Example Table

| Enrollment status | Can learner view their own status? | Can open restricted content? | Primary evidence |
| --- | --- | --- | --- |
| **PENDING** | Yes, if authenticated and owner | **No** | Service test, API authorization test |
| **ACTIVE** | Yes, if owner | **Yes**, if other permission checks pass | Unit/service + integration |
| **REJECTED** | Yes, if policy permits viewing own outcome | **No** | Service/API test |
| **No enrollment** | May view unenrolled state per policy | **No** | API test |
| **Another user accessing data** | **No** | **No** | Security/API test |

The team must keep **status display rules** separate from **access-granting rules**, even though both use the same enum. Both can share a status type while keeping distinct, expressive methods: `canViewEnrollmentStatus` and `canAccessLesson`. Never overload an ambiguous boolean `isEnrolled` for both purposes.

### 18.4. Behavioral Tests Expressed in Gherkin

~~~gherkin
Feature: Preserve permission rules while refactoring enrollment status

  Scenario: Pending request does not grant lesson access
    Given a learner has an enrollment request in PENDING status
    When the learner requests to open a restricted lesson
    Then the system denies restricted content

  Scenario: Active enrollment allows learning per policy
    Given a learner has an ACTIVE enrollment and meets access conditions
    When the learner opens an allowed lesson
    Then the system grants access to that lesson

  Scenario: Outsiders cannot view another learner's status
    Given user A lacks permission to view B's enrollment data
    When user A requests B's enrollment status
    Then the system denies access to that data
~~~

### 18.5. Reference Solution for the Refactoring Workflow

**Step 1 – Baseline:** capture current behavior with tests for `PENDING`, `ACTIVE`, `REJECTED`, missing enrollment, invalid data, and unauthorized access. If legacy code violates rules, log it as a **separate bug to fix**, never adopting the bug as the target contract.

**Step 2 – Extract rule:** extract shared status mapping or data conversion logic while keeping **two separate decision methods**: which status is viewable and which grants access.

**Step 3 – Small tests:** run unit/service tests for each status, confirming identical results. Continue consolidating step by step, re-testing after each move.

**Step 4 – Integration:** run API/security tests verifying no cross-user status reads or lesson access while PENDING. If an adapter maps `WAITING` to `PENDING`, create legacy data fixtures and test both reads during transition.

**Step 5 – Delivery:** CI runs mandatory checks, the team inspects diffs, and evaluates Definition of Done. For high-risk rollouts, monitor permission defects and anomalous states post-deploy.

**Design metric:** number of places edited when changing a status rule or review/test cycle time for comparable changes. **Guardrails:** never grant access for PENDING/REJECTED; never leak another user's status. Also track data defects and learner experience.

### 18.6. Extension Exercise: When a Real Business Change Arrives

After refactoring, the Product Owner confirms that learners in `PENDING` status **may view a public intro lesson**, while still blocked from restricted lessons. Explain:

- Which acceptance criteria must be updated?
- Does `canAccessLesson` need to consider **lesson type**?
- Which tests prove public lessons open while restricted lessons stay blocked?
- Is this pure refactoring or an **intentional behavior change**?

Reference answer: this is a **new behavior change**, needing new examples and tests. Never interpret it as "every PENDING user can study." Good prior refactoring lets you add the rule with **less duplicated editing**, yet never decides business policy on its own.

## 19. Checklist Before, During, and After Refactoring

- [ ] Does the refactoring goal name the **friction or risk to reduce**, not just "make code pretty"?
- [ ] Are **refactoring, bug fixes, features, and contract changes** distinguished?
- [ ] Are observable behaviors to preserve identified, especially **permissions, data, errors, and APIs**?
- [ ] Did authorized stakeholders clarify ambiguous business rules?
- [ ] Does a **trustworthy test baseline** exist before editing code?
- [ ] Is untested legacy code guarded by characterization tests/fixtures?
- [ ] If current behavior is buggy, has the team avoided turning the bug into a permanent rule?
- [ ] Is each refactoring step small enough to **understand, test, and revert** if needed?
- [ ] Do unit tests target **observable behavior at clean boundaries**, not private method calls?
- [ ] Do database, API, event, or concurrency changes have matching **integration/contract tests**?
- [ ] Are security, authorization, and data risks addressed rather than masked by high coverage?
- [ ] Does CI give fast, reliable feedback, and does the team investigate red builds?
- [ ] Is there a compatibility path for legacy clients/data where needed?
- [ ] Are feature flags/canaries used **intentionally**, never as substitutes for data recovery plans?
- [ ] Must the Increment still **meet the Definition of Done** before completion?
- [ ] Are structural edits kept bounded rather than drifting into an endless rewrite?
- [ ] Is refactoring judged by **changeability, regressions, and quality**, not lines of code?
- [ ] Are Scrum, Kanban, XP, and Lean applied to reduce risk and improve value flow?
- [ ] Post-refactor, does the team continue gathering user feedback and measuring outcomes?

**Remember:** Evolutionary design is sustainable only when teams can **improve structure without breaking committed behavior**. Regression tests, characterization tests, API/integration evidence, TDD, and CI create feedback loops for controlled small-step refactoring. When changes touch contracts or data, protect compatibility and recoverability—not just green unit tests. Combining refactoring with **Definition of Done, user stories, Scrum, Kanban, XP, and flow metrics** enables Agile teams to change safely, deliver incrementally, and learn continuously from real value.

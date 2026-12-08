# Continuous Refactoring to Preserve the Ability to Change

A team building an online learning platform starts with a small requirement: **learners reopen a video at the position where they paused**. A few Sprints later, the product needs multi-device support, offline handling, updated progress rules, and per-course authorization. If old logic gets copy-pasted across controllers, nested conditionals grow hard to read, and tests lack reliability, every new feature costs more effort than the last.

The team might choose "just add another `if` branch to finish this Sprint" and plan a month-long rewrite later. Meanwhile, ongoing edits keep tangling the structure further. **Extreme Programming (XP)** proposes a different path: continuously **refactoring** the code areas actively being changed, keeping designs simple and guarded by tests so the ability to change does not erode over time.

Most importantly: **refactoring means changing internal structure without intentionally altering externally observable behavior**. It is not a catch-all label for any "code cleanup," never replaces testing, and never permits quietly altering business rules while restructuring.

This lesson belongs to the **Extreme Programming** chapter of **AGILE_DEVELOPMENT**, where Agile aims for early feedback, incremental delivery, and continuous improvement. Continuous refactoring supports user stories, backlogs, Scrum, Kanban, and XP practices by enabling teams to keep shipping small feature slices without paying mounting integration, bug-fix, and change costs.

After studying this lesson, you can:

1. Explain refactoring and distinguish it from adding features, fixing bugs, performance tuning, and system rewrites.
2. Explain why refactoring is a **frequent, purposeful** activity in XP rather than a late-project "cleanup phase."
3. Perform small, verifiable refactorings backed by tests and continuous integration.
4. Spot **code smells** and choose suitable techniques rather than editing by personal preference.
5. Refactor Java code step-by-step while preserving outputs and edge cases using JUnit tests.
6. Handle sparsely tested legacy code, external dependencies, and risks in data, APIs, security, and concurrency.
7. Integrate refactoring into Scrum/Kanban cadences while maintaining transparency on value and Definition of Done.
8. Evaluate outcomes through changeability, flow time, and quality—not merely deleted line counts.

## 1. What Is Refactoring?

**Refactoring** is altering the internal design or structure of software through controlled steps while **preserving the external behavior that users or integrated systems rely on**.

Common transformations include:

- Renaming methods or variables to express true intent.
- Splitting a long method into smaller, clearly purposed methods.
- Eliminating duplicated logic and consolidating a business rule in its proper home.
- Moving responsibilities to the right class or module.
- Simplifying unwieldy branching structures where appropriate.
- Breaking circular dependencies and separating business logic from I/O.
- Improving testability without changing results delivered to users.

**The goal is not creating more classes or making code look "pretty" by personal taste.** The goal is cutting the cost of understanding, verifying, and modifying software where real needs exist.

### 1.1. What Does "Preserving Behavior" Mean Specifically?

Observable behavior extends beyond a method's return value. Depending on scope and system contracts, it can include:

| Behavior Category | Example to Preserve During Refactoring |
|---|---|
| **Business output** | Video resume position restored accurately; error codes/eligibility rules unchanged. |
| **Side effects** | Writing data, emitting events, or sending notifications follow identical rules. |
| **Access permissions** | Learners cannot read another account's progress. |
| **API contracts** | Response format, HTTP statuses, fields, and client compatibility. |
| **Stored data** | Persisted values, transaction rules, and status semantics remain unaltered unintentionally. |
| **Edge cases** | Null, negative, boundary values, errors, or timeouts behave as committed. |
| **Critical non-functionals** | Performance bounds, load handling, concurrency, and safety constraints still hold. |

Sometimes old structure hides a **real defect**. In pure refactoring, the team notes that bug and **separates the behavioral fix into its own change** for proper review, testing, and explanation. Never sneak business rule edits into a pull request labeled "cleanup only."

### 1.2. Distinguishing Types of Changes

| Work Type | Goal | Intended Change to External Behavior? |
|---|---|---|
| **Refactoring** | Improve structure and changeability. | **No**. |
| **Adding a feature** | Deliver new capability to users/systems. | **Yes**. |
| **Bug fix** | Correct behavior deviating from valid expectations. | **Yes**, on the faulty case. |
| **Performance tuning** | Improve speed or resources against measured targets. | Functional behavior usually preserved; operational properties **intentionally change**. |
| **System rewrite** | Replace a major implementation with new structure. | May intend to preserve behavior, yet carries far larger scope and risk. |
| **API or schema upgrade** | Alter contracts, data models, or platforms. | Can change compatibility; not automatically pure refactoring. |

In practice, an improvement initiative may span several categories. What matters is **separating and stating the change type, expected results, and verification measures clearly**.

## 2. Why Must Refactoring Be Continuous?

In an evolving product, new requirements emerge continually and the team's grasp of the domain keeps shifting. A design well suited for three cases today becomes a burden when ten cases arrive tomorrow.

If a team only adds features:

1. Similar logic spreads across multiple places.
2. New business conditions get wedged into already long methods.
3. Modules tangle together in obscure directions.
4. Each edit requires reading lots of code, testing many paths, and coordinating many people.
5. People avoid touching tricky areas, adding yet another workaround layer instead.
6. Ability to change keeps shrinking.

Refactoring breaks that cycle **before it turns into a massive overhaul project**.

~~~mermaid
flowchart TD
    A["New user story or change"] --> B["Understand code and quality rules"]
    B --> C{"Does current structure impede change?"}
    C -->|"Negligibly"| D["Implement small value slice"]
    C -->|"Yes"| E["Add / check behavioral safety net"]
    E --> F["Small refactoring, preserving behavior"]
    F --> G["Run tests and integrate"]
    G --> H{"Behavior and constraints still hold?"}
    H -->|"No"| I["Revert / fix last step"]
    I --> E
    H -->|"Yes"| D
    D --> J["Meet DoD, gather feedback"]
    J --> K["Learn next needs"]
    K --> A
~~~

The diagram highlights that **refactoring is part of continuous development**, not a mandatory gate ahead of every edit. When code is already simple and safe, do not "refactor for the sake of refactoring."

### 2.1. Changeability Is a Product Asset

Good changeability enables the team to:

- Add a business rule without editing dozens of files.
- Understand and test impact within a narrow scope.
- Integrate continuously with fewer conflicts.
- Fix bugs faster with fewer regressions.
- Onboard newcomers into modules with clear responsibilities.
- Adapt to user feedback rather than dodging requests due to messy code.

This is **indirect yet tangible value**: refactoring may not ship a brand-new screen today, yet preserves the team's capacity to deliver value across all future changes.

### 2.2. Not Every Piece of Code Deserves Immediate Refactoring

A stable module that rarely changes and poses low risk may need no major investment. Conversely, an area edited nearly every Sprint, prone to defects, or causing people to dodge features is a prime candidate.

Prioritize refactoring by **change frequency, comprehension difficulty, defect cost, coupling, risk, and upcoming work value**—not raw line counts or class-name length.

## 3. Five XP Values Create the Climate for Refactoring

XP rests on foundational values: **communication, simplicity, feedback, courage, and respect**.

| XP Value | Connection to Continuous Refactoring |
|---|---|
| **Communication** | Developers discuss domain meaning and code responsibilities; never refactor on private guesses while contracts stay vague. |
| **Simplicity** | Keep design fit for current needs; avoid building complex abstractions for unverified futures. |
| **Feedback** | Tests, CI, reviews, and users quickly reveal whether edits are safe and helpful. |
| **Courage** | Dare to improve bad structure, voice risks, and revert a refactoring step when safety slips. |
| **Respect** | Never blame the original author of legacy code; collaborate to keep code maintainable for future teammates. |

In XP, refactoring pairs with **TDD, pair programming, continuous integration, collective code ownership, coding standards, simple design, and sustainable pace**. These practices reinforce one another:

- Good tests make refactoring less risky.
- Refactoring makes writing tests and future changes easier.
- CI catches regressions while changes remain small.
- Pairing/reviews prevent design insight from sitting in one head.
- Simple design prevents refactoring toward speculative over-architecture.

Never treat this as requiring **all** XP practices upfront before refactoring a single method. Establish appropriate safety measures and grow team capability incrementally.

## 4. Red–Green–Refactor: A Small, Safe Loop

In **Test-Driven Development (TDD)**, the cycle is commonly framed as:

1. **Red:** write a test for new behavior and watch it fail because the behavior does not exist yet.
2. **Green:** write minimal code to make the new test and related tests pass.
3. **Refactor:** improve structure **without changing newly verified behavior**, then rerun tests.

~~~mermaid
flowchart LR
    A["Red: test for new behavior"] --> B["Green: just-enough implementation"]
    B --> C["Refactor: improve structure"]
    C --> D["Run tests / CI, preserve results"]
    D --> E["Next behavior slice"]
    E --> A
~~~

**Important note:** when improving existing code **without adding behavior**, start from **Green**: confirm existing tests pass, make one refactoring step, and confirm they remain Green. Never intentionally fabricate a failing test solely to call the activity TDD.

### 4.1. How Small Should a Refactoring Step Be?

A small step might be:

- Renaming an ambiguous variable.
- Extracting a complex expression into a descriptive variable/helper.
- Extracting a method keeping exact parameters and return values.
- Moving a rule to its rightful class.
- Removing a duplicate branch **after verifying logical equivalence**.

After each step, run fast relevant tests and inspect the diff. Broader integration, contract, or full suites run at additional checkpoints, especially before merging and when touching key boundaries.

### 4.2. Avoid Mixing Refactoring and Behavioral Changes in the Same Step

Suppose a progress calculation needs updating:

- Step A: add tests capturing current behavior.
- Step B: extract methods and rename, **keeping outputs unchanged**.
- Step C: add tests describing the new business rule.
- Step D: implement the new rule.

If a test fails, the team knows immediately whether it broke during **structural change** or **business change**. That cuts debugging effort and makes reviews far clearer.

## 5. Recognizing Code Smells: Cues to Investigate, Not Verdicts

A **code smell** is a structural sign that code may be hard to understand, test, or modify. It **does not prove a bug exists** and does not require fixing every smell immediately.

| Code Smell | Signs | Risk When Changing | Refactoring Options to Consider |
|---|---|---|---|
| **Long Method** | One method handles multiple concepts and scenarios. | Hard to spot key rules or test parts separately. | Extract Method, name conditions, reduce nesting. |
| **Duplicated Code** | Same business rule copy-pasted across locations. | Edit one spot, miss the others. | Consolidate rules sharing domain meaning into one home. |
| **Large Class / God Object** | One class knows or does far too much. | Every edit hits the giant class; coupling grows. | Extract Class; split responsibilities by domain. |
| **Feature Envy** | Method reads heavy data from another object to decide. | Logic sits far from data/rule owner. | Move Method or rebalance responsibilities. |
| **Long Parameter List** | Method takes many easily swapped parameters. | Easy to pass wrong order; signature edits ripple widely. | Parameter Object when domain meaning coheres. |
| **Primitive Obsession** | Domain rules passed around as raw strings/numbers. | Invalid values leak across layers. | Value Object or validated domain type. |
| **Conditional Complexity** | Deeply nested or repeated branching. | New cases multiply unpredictable paths. | Guard clauses, Extract Method, Strategy when genuinely warranted. |
| **Shotgun Surgery** | One small change forces edits across many unrelated files. | Easy to miss a spot; heavy review burden. | Group logic by responsibility; cut coupling. |
| **Divergent Change** | One class changes for multiple unrelated business reasons. | Blurred scope and ownership. | Split responsibilities; reduce intersections. |
| **Data Clumps** | A group of parameters always travels together. | Scattered validation, prone to inconsistency. | Group into a value object carrying rules. |
| **Speculative Generality** | Many interfaces/configs built for unused future options. | Raises complexity and change cost. | Delete unused abstractions; simplify. |

### 5.1. Smells Must Be Judged in Context

A clean, linear 40-line method may be easier to maintain than 12 tiny methods bouncing calls back and forth. Two similar snippets representing **two independent business rules with separate reasons to change** should not necessarily be merged.

Ask: "When a new requirement arrives, what is hardest to change and why?" Pick refactorings targeting **real friction**, rather than chasing static metrics blindly.

### 5.2. Prioritize Areas Under Active Change

A useful habit is improving **the code area you are working in** within a safe scope. When editing a duplicated rule, cleaning up related duplicates makes sense. Yet do not sprawl into unrelated modules merely to hit a line-count target.

## 6. Java Example: Refactoring Video Resume Rules

Suppose a team has a simple rule picking video playback position when a learner returns. The example stays intentionally limited to **pure logic**—omitting real auth, I/O, or UI—to spotlight refactoring clearly.

**Existing rules:**

- No access to video → cannot play, return **DENIED**.
- Invalid video duration (less than or equal to 0) → cannot play, **UNAVAILABLE**.
- No saved progress or saved value <= 0 → play from beginning, **START**.
- Saved position within final 10 seconds or exceeding duration per legacy rule → play from beginning, **RESTART**.
- Otherwise → play from saved position, **RESUME**.

**Important:** the "final 10 seconds" rule might warrant revisiting with the PO later, yet **current refactoring must preserve it intact** until a separate business change approves changing it.

### 6.1. Initial Version: Nested Conditionals

Java 17 example using a **record** for the decision:

~~~java
public final class ResumePolicy {
    public record Decision(
            boolean canPlay,
            int startSecond,
            String reason) {}

    public Decision decide(
            boolean canAccess,
            int durationSeconds,
            Integer savedSecond) {

        if (canAccess) {
            if (durationSeconds > 0) {
                if (savedSecond == null || savedSecond <= 0) {
                    return new Decision(true, 0, "START");
                } else {
                    if (savedSecond >= durationSeconds - 10) {
                        return new Decision(true, 0, "RESTART");
                    } else {
                        return new Decision(true, savedSecond, "RESUME");
                    }
                }
            } else {
                return new Decision(false, 0, "UNAVAILABLE");
            }
        } else {
            return new Decision(false, 0, "DENIED");
        }
    }
}
~~~

This works within stated bounds, yet readers must trace nested **if/else** blocks to see precedence: access → duration → progress → end threshold. Adding new rules risks growing deep, fragile methods.

### 6.2. Refactoring Step 1: Guard Clauses

Preserve exact class name, method name, parameters, record, reason codes, and precedence. Move early exits to the top:

~~~java
public final class ResumePolicy {
    public record Decision(
            boolean canPlay,
            int startSecond,
            String reason) {}

    public Decision decide(
            boolean canAccess,
            int durationSeconds,
            Integer savedSecond) {

        if (!canAccess) {
            return new Decision(false, 0, "DENIED");
        }
        if (durationSeconds <= 0) {
            return new Decision(false, 0, "UNAVAILABLE");
        }
        if (savedSecond == null || savedSecond <= 0) {
            return new Decision(true, 0, "START");
        }
        if (savedSecond >= durationSeconds - 10) {
            return new Decision(true, 0, "RESTART");
        }
        return new Decision(true, savedSecond, "RESUME");
    }
}
~~~

This is a **structural change**: flattening conditionals with zero new behavior. Afterward, run tests and inspect the diff immediately.

### 6.3. Refactoring Step 2: Naming the Rules

Suppose progress rules get referenced while building resume features, and the team wants conditions self-explanatory:

~~~java
public final class ResumePolicy {
    public record Decision(
            boolean canPlay,
            int startSecond,
            String reason) {}

    public Decision decide(
            boolean canAccess,
            int durationSeconds,
            Integer savedSecond) {

        if (!canAccess) {
            return new Decision(false, 0, "DENIED");
        }
        if (durationSeconds <= 0) {
            return new Decision(false, 0, "UNAVAILABLE");
        }
        if (hasNoSavedProgress(savedSecond)) {
            return new Decision(true, 0, "START");
        }
        if (isNearEnd(savedSecond, durationSeconds)) {
            return new Decision(true, 0, "RESTART");
        }
        return new Decision(true, savedSecond, "RESUME");
    }

    private boolean hasNoSavedProgress(Integer savedSecond) {
        return savedSecond == null || savedSecond <= 0;
    }

    private boolean isNearEnd(int savedSecond, int durationSeconds) {
        return savedSecond >= durationSeconds - 10;
    }
}
~~~

This version preserves **exact condition order and comparison expressions**, while revealing intent through helper names. It need not be the ultimate design for every future need; it is simple and testable today.

### 6.4. "While I'm Here" Changes to Avoid

During refactoring, someone might propose:

- Changing the 10-second threshold to 15 seconds.
- Rewinding 5 seconds for learner context.
- Returning a different error code or return type.
- Automatically saving progress to the database.
- Allowing unauthenticated previews.
- Clamping out-of-bounds progress to max duration.

Those ideas may be valid, yet all **alter behavior or contracts**. Make them separate changes with their own acceptance criteria and tests—**never hide them inside a refactor-only commit**.

## 7. Regression Tests for the Java Example

A solid safety net verifies **branches and boundaries**, not just one happy case.

**JUnit 5** example for the final **ResumePolicy**:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ResumePolicyTest {
    private final ResumePolicy policy = new ResumePolicy();

    @Test
    void deniesWhenAccessIsMissing() {
        assertEquals(
                new ResumePolicy.Decision(false, 0, "DENIED"),
                policy.decide(false, 100, 50));
    }

    @Test
    void rejectsInvalidDuration() {
        assertEquals(
                new ResumePolicy.Decision(false, 0, "UNAVAILABLE"),
                policy.decide(true, 0, 20));
        assertEquals(
                new ResumePolicy.Decision(false, 0, "UNAVAILABLE"),
                policy.decide(true, -1, 20));
    }

    @Test
    void startsWhenProgressIsMissing() {
        assertEquals(
                new ResumePolicy.Decision(true, 0, "START"),
                policy.decide(true, 100, null));
        assertEquals(
                new ResumePolicy.Decision(true, 0, "START"),
                policy.decide(true, 100, -2));
        assertEquals(
                new ResumePolicy.Decision(true, 0, "START"),
                policy.decide(true, 100, 0));
    }

    @Test
    void resumesBeforeFinalTenSeconds() {
        assertEquals(
                new ResumePolicy.Decision(true, 89, "RESUME"),
                policy.decide(true, 100, 89));
    }

    @Test
    void restartsAtBoundaryAndAfterIt() {
        assertEquals(
                new ResumePolicy.Decision(true, 0, "RESTART"),
                policy.decide(true, 100, 90));
        assertEquals(
                new ResumePolicy.Decision(true, 0, "RESTART"),
                policy.decide(true, 100, 101));
    }
}
~~~

**Why pick these cases?**

- **No access:** highest-precedence condition, preventing unauthorized progress return.
- **Zero or negative duration:** preserves invalid-input handling.
- **Null, 0, or negative progress:** preserves "no saved progress" semantics.
- **89 and 90 seconds on a 100-second video:** guards the boundary just before and at threshold.
- **101 seconds:** preserves legacy overflow handling, even if the team wants to revisit it in another story.

These tests **do not cover every production condition**. If logic affects authorization, clocks, concurrency, I/O, or API contracts, add tests at those levels too.

### 7.1. Reading Results Accurately

If tests stay Green before and after refactoring, the team has **stronger evidence** that tested behaviors did not change. One cannot deduce absolute behavioral identity from a finite test suite alone.

The safety net must match **scope, risk level, and depended-upon contracts**.

### 7.2. Connecting with Gherkin and User Requirements

Equivalent rules can be clarified at the behavioral level:

~~~gherkin
Feature: Resume partially watched video

Scenario: Learner has access and valid saved position
  Given the learner has permission to watch a 100-second video
  And the system holds a saved position of 89 seconds
  When the learner reopens the video
  Then the system selects a start position of 89 seconds

Scenario: Learner is denied access
  Given the learner lacks permission to watch the video
  When the learner requests to resume the video
  Then playback access is denied
  And no restricted progress data is exposed

Scenario: Position sits at final ten-second boundary
  Given the learner has permission to watch a 100-second video
  And the system holds a saved position of 90 seconds
  When the learner reopens the video
  Then the system selects restarting from the beginning per current rules
~~~

**Gherkin** aligns behavior with the Product Owner and domain experts; **JUnit** guards implementation logic. Neither TDD nor refactoring replaces checking that agreed requirements themselves are right.

## 8. A Practical End-to-End Refactoring Workflow

Complex tooling is unnecessary for every edit. This workflow gives a clear control path:

### Step 1 — State the Reason to Refactor

Example: "When adding a rule for incomplete lessons, we have to edit the same condition across three services, risking inconsistency."

Avoid vague excuses: "I dislike how this class looks; rewrite it prettier."

### Step 2 — Bound Scope and Contracts to Preserve

Identify:

- Which methods/APIs are touched?
- Which data or states can users/partners observe?
- What are the key edge cases and error paths?
- Are security, concurrency, performance, or real-time constraints involved?
- Do client apps or background jobs depend on current behavior?

### Step 3 — Build the Safety Net

Run existing tests. If edge cases are missing, add tests before refactoring. On legacy code, start with **characterization tests** capturing actual behavior, separating what must remain from what needs a dedicated bug fix.

### Step 4 — Pick One Small Refactoring Move

For example: **Extract Method** on a condition, rename to reflect intent, or separate pure logic from data access.

Do not bundle framework upgrades, log rewrites, bug fixes, API changes, and database migrations into one move without compelling cause.

### Step 5 — Run Checks and Inspect Diff

- Fast relevant unit tests.
- Integration/contract tests when crossing boundaries.
- Linter, build, or static checks if used by CI.
- Inspect diff for accidental branch shifts, constants, error handling, or side effects.

If results surprise you, **revert the tiny step** before continuing. An easily revertible refactoring beats a giant edit with obscure bugs.

### Step 6 — Integrate Frequently

Keep commits small with clear intent; focus reviews on **behavioral equivalence and structural improvement**. Never hold a multi-week refactoring branch while others edit the same area if smaller steps exist.

### Step 7 — Continue the User Story and Reach DoD

Refactoring is not the final delivery of value. Proceed to implement needed feature slices, integrate, verify, and bring the Increment to Done. If structural work carries major risk or requires dedicated investment, stay transparent with the PO and stakeholders.

### Pre-Merge Check Template

~~~text
Refactoring purpose:
  Which structure impeded change and what improved?

Scope:
  Which files/modules/contracts changed or stayed intact?

Behavior to preserve:
  Outputs, errors, permissions, data, side effects, compatibility.

Evidence:
  Before/after tests, integration/contract, boundary checks.

Risks:
  Concurrency, performance, config, migration, older clients.

Rollout:
  Need split commits, feature flag, or rollback plan?

Outcome:
  How is structure simpler, and what remains unknown?
~~~

Trim this template for tiny refactorings. The goal is **enough transparency for review**, not bureaucratic overhead.

## 9. Common Refactoring Techniques and How to Choose

| Technique | When Useful | What to Check |
|---|---|---|
| **Rename Variable/Method** | Name is vague or misstates domain meaning. | External callers, serialization, reflection, dynamic queries. |
| **Extract Method** | A logic block has distinct meaning and clutters the caller. | Side-effect order, mutated variables, exceptions. |
| **Inline Method** | Intermediate helper only forwards trivially, hurting readability. | Overrides, visibility, call sites. |
| **Extract Variable** | Complex boolean/expression carries domain meaning. | Avoid changing evaluation count of side-effecting calls. |
| **Replace Nested Conditional with Guard Clauses** | Deep nesting obscures main flow. | Condition precedence and boundary handling. |
| **Move Method/Field** | Logic sits away from the owner of data or responsibility. | Public API boundaries, state access, coupling. |
| **Extract Class** | One class serves multiple unrelated reasons to change. | Object lifecycle, transactions, thread safety. |
| **Introduce Parameter Object** | Parameter group travels together with shared meaning. | Public contracts, caller compatibility, immutability. |
| **Replace Conditional with Polymorphism/Strategy** | Multiple behaviors vary independently along clear axes. | Avoid deep hierarchies if only two simple conditions exist. |
| **Encapsulate Collection** | Internal collections mutated externally bypassing domain invariants. | Caller compatibility and collection expectations. |
| **Remove Duplication** | Same rule must change across multiple spots. | Confirm shared domain meaning, not just syntax match. |
| **Introduce Abstraction/Seam** | Need to isolate dependency for testing or swapping. | Ensure abstraction has clear purpose rather than empty indirection. |

### 9.1. Choose by Expected Cost of Change

For example, when adding a quiz type:

- With three simple rules, one clear method may suffice.
- If each quiz type has independently evolving grading, payloads, and criteria, **Strategy** can isolate differences.
- If quiz types require versioned persistence and transactions, structural choices involve data contracts and migrations—not just class refactoring.

Never pick a design pattern first and hunt for a problem; start from **real variation points and verification needs**.

### 9.2. Do Not Merge Duplication Prematurely

Two snippets looking identical today may represent **two independent rules** that diverge tomorrow. Merging them behind flag parameters raises coupling.

**Merge only when sharing business or structural reason to change**, with evidence that consolidation eases future edits rather than entangling unrelated features.

## 10. Refactoring in Under-Tested Legacy Systems

This is often the hardest setting: old code, sparse docs, tight database and external dependencies, weak tests, and fear of touching anything.

### 10.1. Avoid Immediate Full Rewrites

"Rewrite cleanly from scratch" sounds tempting yet carries major risks:

- Existing behavior may hide undocumented rules.
- New features keep arriving while the rewrite lags behind.
- Hard to verify exact data and client parity.
- No guarantee the new structure avoids the old maintainability traps.
- Long stretches without shippable value heighten business risk.

Prefer **incremental improvement around actively changing areas**, or a phased replacement strategy when truly necessary.

### 10.2. Characterization Tests: Capturing Actual Behavior

**Characterization tests** record current inputs and outputs to guard against unintended changes. They do not validate that old behavior matches current user needs.

For instance, legacy code returns `"RESTART"` when saved position equals **duration minus 10 seconds**. Lacking a spec, tests first protect that observed rule. Updating the threshold after consulting the PO becomes a separate **functional change**.

Sources to observe:

- Confirmed real user examples.
- Privacy-safe representative test data.
- Current API responses and integration contracts.
- Controlled, valid operational logs/events.
- Existing tests, including key failure cases.

Never dump raw production state blindly into golden snapshots; they may leak sensitive data or cement bugs nobody wants kept.

### 10.3. Creating Seams to Isolate Dependencies

A **seam** is a spot enabling swapping or controlling a dependency during testing or migration. For instance, instead of business logic calling a payment gateway directly everywhere, place that interaction behind a clean boundary so business decisions can be tested independently.

Never wrap every object in an interface without a testing or replacement need. Target **one boundary causing real pain**, using minimal abstraction to control it.

### 10.4. Focus on High Risk First

Prioritize tests and refactoring in areas involving:

- Money transactions or critical data.
- Authorization and privacy.
- Logic with incident history.
- Dependencies slated to change in coming Sprints.
- High rework cost if broken late.

One small, safe, reversible refactoring usually beats an unrecoverable architectural overhaul.

## 11. Refactoring Across API, Database, and Deployment Boundaries

Edits confined inside private methods stay bounded by local tests. Touching **public APIs, persisted data, events, or multi-version deployments** requires compatibility planning and multi-step rollouts.

**Distinguish:** restructuring internal code is refactoring; migrating schemas or altering external contracts is a **broader system change** and should not casually be called pure refactoring.

### 11.1. Expand–Migrate–Contract for Schema Changes

Suppose progress storage must evolve from one legacy field to a multi-device model. An incremental sequence:

| Stage | Change | Control Condition |
|---|---|---|
| **Expand** | Add new structure able to coexist with current data. | Old versions still run; schema edits stay compatible. |
| **Migrate** | Read/write or sync per clear policy; migrate data gradually. | Check consistency, errors, recovery, and permissions. |
| **Verify** | Validate data, performance, conflicts, and user behavior. | Compatibility evidence, not just "migration script exited 0." |
| **Contract** | Drop old structure once all dependents switched safely. | Zero old clients/jobs/versions still reading legacy fields. |

This is a **system-evolution strategy**, not a promise that internal behavior stays identical every step. The goal is **keeping external usage contracts intact throughout transition**.

### 11.2. Branch by Abstraction

To replace a major component, create an abstraction boundary and roll in the new implementation gradually instead of maintaining a giant long-lived branch.

Define:

- Contract both implementations obey.
- Contract and edge-data tests.
- Selection and monitoring mechanisms.
- Fallback path on errors.
- Criteria for deleting legacy code.

**Feature flags** support controlled rollouts, yet do not automatically solve data compatibility, async jobs, or already-written side effects.

### 11.3. Never Sneak API Changes Inside a Refactor

Renaming a JSON field, altering HTTP statuses, or reordering events breaks clients. To change a contract:

- State requirement and impact explicitly.
- Prepare backward compatibility or versioning if needed.
- Agree on transition timing and steps.
- Verify via contract/integration tests.
- Communicate with users or integrated teams.

Never hide externally visible changes behind a **refactor-only** label.

## 12. Subtle Risks: Concurrency, Performance, and Security

Refactoring can keep unit tests green while breaking properties visible only in complex environments.

### 12.1. Order of Side Effects

Two logically equivalent conditionals with reversed service-call order can behave differently when calls produce side effects.

For instance, a method checks access, logs, and emits an event. If refactoring emits the event **before checking access**, data could leak even when the final return remains `"DENIED"`.

**Protection:** test side effects and event ordering whenever contractual, not solely return values.

### 12.2. Concurrency and Transactions

Splitting a method into two helpers can unintentionally shift transaction boundaries, locks, or write timing. In booking systems, consistency when **two users book the same slot** is critical.

**Protection:** integration and concurrency tests, explicit data invariants, log monitoring, and error recovery plans.

### 12.3. Performance and Load

Identical business results from a new structure might introduce extra queries, memory, or latency—such as turning one batch query into N+1 queries.

**Protection:** preserve critical performance bounds and benchmark under representative load when risk warrants.

### 12.4. Security and Privacy

Moving authorization logic from controllers into a service can be good refactoring, provided **every protected call path still invokes it**. Another endpoint or background job might hit a new path lacking equivalent enforcement.

**Protection:** test access control at proper boundaries, audit call paths, and enforce fail-closed defaults when conditions are missing.

## 13. How XP Practices Support Continuous Refactoring

| Practice | How It Helps | Limits to Understand |
|---|---|---|
| **TDD** | Fast tests guard behavior and give feedback per structural step. | Poor tests may miss real contracts. |
| **Pair Programming** | Two people share rule understanding and spot drift immediately while editing. | Does not replace automated tests or user feedback. |
| **Continuous Integration** | Catches integration regressions across frequent small changes. | Pipeline must stay trustworthy, not merely compile. |
| **Simple Design** | Keeps architecture lean for current needs, avoiding speculative investments. | Simple never means dropping known constraints. |
| **Collective Code Ownership** | Removes "only one person dares touch this" bottlenecks; drives shared cleanup. | Needs standards, tests, and dialogue to avoid uninformed edits. |
| **Coding Standards** | Keeps code uniformly readable, cutting context-switch and review friction. | Never turn style preferences into endless debates. |
| **Small Releases** | Shrinks change batches, enabling early feedback. | Releases still must meet quality and operational criteria. |
| **Sustainable Pace** | Preserves capacity to think, test, and refine long-term. | Never use "speed" to normalize chronic overtime. |

A team can have great CI yet still struggle to change code due to copied logic. Conversely, heavy refactoring without early integration invites conflicts and risk. **Practices reinforce one another as a learning loop**, not standalone checkboxes.

## 14. Embedding Refactoring into Scrum, Kanban, and Product Plans

Refactoring seldom shows up directly as a user-facing story, yet shapes future Increment delivery. Manage it **transparently by value**, avoiding both extremes: "every refactor needs a separate project approval" or "Developers spend a whole Sprint cleaning code unannounced."

### 14.1. Small Refactoring Inside a User Story

While building a "Resume Learning" slice, Developers need a new progress rule. Nested conditions make edits error-prone. They can:

1. Add regression tests.
2. Refactor the affected method.
3. Implement the new behavior with tests.
4. Bring the entire change to DoD.

This is **technical work required to craft a quality Increment**. Not every variable rename warrants its own Product Backlog Item.

### 14.2. Large or High-Risk Improvements

If multiple teams must shift service boundaries, migrate data, or untangle a long-standing architectural dependency, the work may:

- Require explicit time and capacity forecasting.
- Affect product scope or release dates.
- Require coordination with ops, security, or partners.
- Warrant an **enabler / technical backlog item** with clear finish criteria and rationale.

The Product Owner needs impact visibility to manage the Product Backlog and maximize value; Developers contribute technical insight, risk, and options. A "technical" label **does not mean automatic low priority**, nor does it automatically outrank urgent user needs.

### 14.3. Scrum: Protecting Sprint Goal and Definition of Done

In Scrum:

- The **Product Owner** is accountable for Product Backlog value and ordering.
- **Developers** self-manage execution to deliver Increments meeting **Definition of Done**.
- The **Scrum Master** supports Scrum effectiveness, removes impediments, and improves collaboration.
- The **Sprint Goal** guides work selection and intra-Sprint adaptation.
- **Sprint Review** inspects results and adapts priorities.
- **Sprint Retrospective** surfaces technical bottlenecks and improvement experiments.

When refactoring helps a story safely meet DoD, it is part of achieving the Sprint Goal. If an unexpected large refactoring surfaces, **expose its impact and negotiate scope** rather than silently extending the Sprint or lowering DoD.

**A Done Increment can be delivered before Sprint Review** when release readiness allows; good refactoring and CI support that capability without dictating release timing alone.

### 14.4. Kanban: Managing Flow Instead of Piling "Half-Cleaned Code"

In Kanban, substantial refactoring items follow explicit WIP policies or dedicated work-item policies, tracking cycle time and work item age to avoid opening too many structural edits concurrently.

Example:

~~~text
Ready -> Develop (WIP <= 3) -> Review (WIP <= 2) -> Verify -> Done

PBI-A: complete progress-view flow
PBI-B: isolate API dependency for contract testing
PBI-C: urgent authorization fix per expedited policy
~~~

This is just a board example with illustrative WIP limits. Teams should see **which items sit closest to Done** and clear bottlenecks instead of stuffing more refactoring cards into "In Progress."

### 14.5. Avoiding Default "Hardening / Tech-Debt Sprints"

Occasionally an organization sets aside an end-of-quarter Sprint for "technical debt cleanup." That may help in rare situations, yet ignoring structure during every other Sprint causes change costs to mount steadily.

Better to **weave needed quality and refactoring into normal development rhythm**, while planning major architectural debts transparently as dedicated items.

## 15. Technical Debt and Refactoring: Related Yet Distinct

**Technical debt** refers to future costs incurred from design or implementation choices that make change, maintenance, or operation harder. Not all technical debt is resolved by refactoring.

Examples:

| Problem | Possible Solution | Is Code Refactoring Alone Enough? |
|---|---|---|
| Resume logic copied across four services. | Consolidate rule and test behavior. | **Possibly**, if contracts stay intact. |
| Missing integration tests for authorization. | Build tests, tighten DoD, review risks. | **No**; safety net is missing. |
| Legacy database cannot handle new data volume. | Evaluate data model, migration, performance, ops. | **Not automatically**. |
| Public API has vague partner contracts. | Align contracts, versioning, compatibility tests. | **No** if contracts must change. |
| Hard-to-read variable names and deep nesting. | Rename, Extract Method, flatten nesting. | **Possibly**, after verification. |
| Slow, flaky CI environment. | Fix pipeline, test isolation, infrastructure. | Not merely production-code refactoring. |
| Approval process delays releases by days. | Streamline organizational/decision flow. | Outside code refactoring. |

### 15.1. Prioritize by Cost of Delay and Risk Reduction

Ask:

- Which user stories or goals is this problem impeding?
- Left untouched, which costs will climb?
- What is the smallest fix yielding real improvement?
- Do we need tests added first?
- What outcome will prove the investment paid off?
- When should we re-evaluate if data is sparse?

Avoid assigning an arbitrary "tech debt score" as an absolute decision rule. Ground priorities in value, risk, and changeability context.

## 16. Measuring Changeability Before and After Refactoring

You cannot declare refactoring successful merely from **deleting 500 lines**, **adding 20 interfaces**, or **passing a static quality gate**. Such signals can inform, yet never directly prove value.

### 16.1. Metrics Tied to Changeability

| Perspective | Question | Usable Signals |
|---|---|---|
| **Change localization** | How many spots change for one new rule? | Files/places touched per requirement, meaningful coupling levels. |
| **Completion time** | Does a value slice pass Dev–Review–Verify faster at constant DoD? | Cycle time, blocked time, work item age across comparable items. |
| **Quality** | Are regressions, review rework, and severe incidents dropping? | Defect trends, post-review rework loops, categorized production bugs. |
| **Verifiability** | Do useful checks run faster, more reliably, and more independently? | CI feedback latency, test stability, risk-behavior coverage. |
| **Collaboration** | Can others understand and edit the area easily? | Review quality, single-person bottlenecks, engineer feedback. |
| **Predictability** | Does work here show fewer surprise uncertainties? | Cycle-time spread, blocked items, surprise dependencies. |
| **Product value** | Can the team ship and learn from useful changes sooner? | Time from idea to feedback, user task completion rate. |

### 16.2. Conditional Before/After Example

Suppose before refactoring, progress rules lived in four spots and related stories suffered multiple integration-bug loops. Afterward, the rule sits in one home, contract tests improve, and similar stories pass review in fewer rounds.

That looks encouraging, yet before attributing causality check:

- Were work types comparable across periods?
- Did Definition of Done stay constant?
- Did staffing experience or tooling change?
- Were story counts and sample sizes sufficient?
- Did speed gains accompany rising defects elsewhere?

Never claim "refactoring boosted productivity 40%" from a handful of uncontrolled examples.

### 16.3. Metrics to Avoid as Personal Targets

- Lines of code deleted or added.
- Methods/classes created by refactoring.
- Commits tagged `refactor`.
- Story points completed by an individual.
- High coverage percentages without test quality checks.
- Defect counts pinned solely to one person.

Turning these into reward/punishment quotas drives teams to **optimize numbers instead of real changeability**.

## 17. Real-World Scenario: Adding a "5-Second Rewind" Rule

The team already refactored **ResumePolicy** with protective tests. Now the Product Owner hears feedback: many learners want videos to **step back 5 seconds** on resume to regain context.

### 17.1. Why Is This No Longer Pure Refactoring?

Previously, 60 seconds into a 100-second video resumed at **60**. Under the new request, it may return **55**. External behavior **changed**, demanding a user story/acceptance criteria and new tests.

Prior refactoring still paid off because logic was clear and the edit point obvious—yet shifting 60 → 55 must never be labeled "code cleanup."

### 17.2. Safe Execution Path

1. PO and Developers clarify rules: which cases apply the 5-second rewind?
2. Lock limits: never return negative positions; do START and RESTART rewind?
3. Write tests describing the new behavior (**Red**).
4. Make minimal changes passing tests (**Green**).
5. Refactor structure if needed without further behavior shifts (**Refactor**).
6. Run regression, integration, and DoD checks.
7. Ship a small slice and gather experience feedback.

Example acceptance criteria for non-near-end positions:

~~~gherkin
Feature: Rewind for context when resuming study

Scenario: Resume with sufficient prior playback time
  Given the learner has permission to watch a 100-second video
  And the system saved 60 seconds of progress
  When the learner chooses to resume the video
  Then the new start position rule returns 55 seconds

Scenario: Never produce a negative start position
  Given the learner has permission to watch a 100-second video
  And the system saved 3 seconds of progress
  When the learner chooses to resume the video
  Then the start position is at least 0
~~~

**Note:** this proposes **new** behavior, not proof that `ResumePolicy` in Section 6 already implements it. End thresholds, invalid inputs, and save rules must be clarified before changing code.

### 17.3. Link Back to Changeability

If the team edits one clear spot, adds two or three focused tests, and integrates safely, that offers practical evidence that prior refactoring **lowered friction for adding value**.

## 18. Anti-Patterns in "Continuous Refactoring"

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| **Big-bang cleanup** | Edits hundreds of files at once; hard to review and isolate bugs. | Break into small, compatible, revertible steps. |
| **Refactoring without a safety net** | Easily alters behavior unintentionally. | Add risk-scoped tests first; verify after every step. |
| **Mixing bug fixes and refactoring silently** | Hard reviews and debugging; contracts can shift unseen. | Separate behavioral edits from structural edits; state each clearly. |
| **Adding abstractions for imagined futures** | Multiplies classes and coupling; harder to read. | Favor simple design sufficient for known needs. |
| **Merging syntactically similar yet distinct rules** | Locks independent business policies together. | Merge only when reasons to change truly match. |
| **Refactoring unused areas while core work blocks** | Misses value delivery; fuzzy priorities. | Base priorities on real impact, risk, and Product Backlog. |
| **Dropping DoD to make cleanup time** | Erodes quality, creating more debt. | Keep DoD intact; negotiate scope if capacity runs short. |
| **Holding long-lived refactoring branches** | Merge conflicts, stale tests. | Integrate early; use branch by abstraction if needed. |
| **Assuming green unit tests guarantee everything** | Misses compatibility, data, concurrency, or security. | Verify contracts and risks at matching layers. |
| **Replacing design judgment with static scores** | Games metrics while code grows harder to read. | Pair reviews, clarity, changeability, and real outcomes. |
| **Blaming legacy code authors** | Hurts collaboration; hides risks. | Review historical context; improve shared design together. |
| **Zero refactoring because "it adds no features"** | Fix and change costs spiral upward. | Factor engineering upkeep into delivery plans and DoD. |

## 19. Practice Exercise: Refactoring Without Changing Behavior

A team builds a Java learning platform. This method computes quiz result statuses:

~~~java
public final class QuizStatus {
    public String status(
            boolean submitted,
            Integer score,
            boolean reviewed) {

        if (submitted) {
            if (score == null) {
                return "PENDING_SCORE";
            }
            if (reviewed) {
                if (score >= 80) {
                    return "PASSED_REVIEWED";
                }
                return "RETRY_REVIEWED";
            }
            if (score >= 80) {
                return "PASSED";
            }
            return "RETRY";
        }
        return "NOT_SUBMITTED";
    }
}
~~~

**Current requirement:** preserve exact outputs for all described cases. Changing business logic belongs to a separate story.

### Tasks

1. **Describe behavior:** Build a truth table for **submitted**, **score** (null, 79, 80), and **reviewed**.
2. **Spot smells:** Which condition repeats? Where is readability poor? Is there any smell **not needing** edits?
3. **Test first:** Write at least six tests guarding all branches and the 80 boundary.
4. **Refactor:** Propose an **Extract Method** or guard-clause cleanup clarifying logic.
5. **Verify:** Compare before/after outputs, checking **null score** and **submitted=false**.
6. **Boundary:** If users want to lower the pass threshold from 80 to 75, how should that change be organized?
7. **Workflow:** If refactoring PRs wait three days for review after one hour of coding, what should the team fix?
8. **Measure results:** Propose one changeability signal, one flow metric, and one quality indicator.

### Reference Refactoring Solution

~~~java
public final class QuizStatus {
    public String status(
            boolean submitted,
            Integer score,
            boolean reviewed) {

        if (!submitted) {
            return "NOT_SUBMITTED";
        }
        if (score == null) {
            return "PENDING_SCORE";
        }
        if (reviewed) {
            return reviewedStatus(score);
        }
        return unreviewedStatus(score);
    }

    private String reviewedStatus(int score) {
        return score >= 80 ? "PASSED_REVIEWED" : "RETRY_REVIEWED";
    }

    private String unreviewedStatus(int score) {
        return score >= 80 ? "PASSED" : "RETRY";
    }
}
~~~

This solution preserves:

- **NOT_SUBMITTED** whenever not submitted, even with a score or `reviewed=true`.
- **PENDING_SCORE** when submitted with `score=null`, regardless of `reviewed`.
- The **score >= 80** threshold and exact status strings.
- Separation of reviewed vs. unreviewed branches.

It **does not** introduce an enum or change public APIs; type improvements can be weighed later with compatibility planning if helpful.

### Reference JUnit Tests

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class QuizStatusTest {
    private final QuizStatus quiz = new QuizStatus();

    @Test
    void preservesBranchesAndBoundary() {
        assertEquals("NOT_SUBMITTED", quiz.status(false, 99, true));
        assertEquals("PENDING_SCORE", quiz.status(true, null, true));
        assertEquals("PENDING_SCORE", quiz.status(true, null, false));

        assertEquals("RETRY", quiz.status(true, 79, false));
        assertEquals("PASSED", quiz.status(true, 80, false));

        assertEquals("RETRY_REVIEWED", quiz.status(true, 79, true));
        assertEquals("PASSED_REVIEWED", quiz.status(true, 80, true));
    }
}
~~~

Changing the threshold from 80 to 75 must be handled **as a separate behavioral change** with new requirements and tests. If review wait time is the real bottleneck, improving review policies, PR size, or WIP beats typing code a few minutes faster.

## 20. Knowledge Self-Check

**Question 1.** Does refactoring mean editing code so users receive a new feature?

**Answer:** No. Refactoring improves internal structure while preserving external behavior; adding features changes behavior and must be verified separately.

**Question 2.** In TDD, must you intentionally write a new failing test during the Refactor step?

**Answer:** No. Red expresses **new behavior** ahead of implementation; Refactor improves design while existing tests stay Green and must keep them Green.

**Question 3.** Why shouldn't duplicated logic in two spots always be merged automatically?

**Answer:** The two spots may express independent business rules. Premature merging creates unwanted coupling; inspect reasons to change and domain meaning first.

**Question 4.** All unit tests pass after refactoring. Can API and authorization checks be skipped?

**Answer:** Never by default. Safety nets must fit scope and risk. When edits touch contracts, state, permissions, or external interactions, test at matching levels.

**Question 5.** Is changing a response code from "DENIED" to "NO_ACCESS" pure refactoring?

**Answer:** No if callers rely on that string. That alters a contract or observable behavior and must be managed and tested separately.

**Question 6.** An area gets edited every Sprint and everyone dreads touching it; what value can refactoring bring there?

**Answer:** Cuts risk of edits, reading/testing cost, and rework; restores the team's speed at shipping value slices in upcoming Sprints.

**Question 7.** Is a production schema change safe solely because unit tests are Green?

**Answer:** No. Evaluate migration steps, version compatibility, live data, transactions, rollback plans, and integration tests.

**Question 8.** Should a team spend days refactoring an untouched module solely because a static analyzer scores it low?

**Answer:** Not automatically. Weigh value, risk, change frequency, and opportunity cost. Defer if it threatens neither goals nor required quality.

**Question 9.** Can Sprint Goal and DoD be dropped to run a fast "cleanup Sprint"?

**Answer:** No. Keep goals and scope transparent, negotiate substantial work with the Product Owner, and maintain DoD for the Increment.

**Question 10.** Why isn't reduced line count proof that refactoring succeeded?

**Answer:** Shorter code can still be cryptic, tightly coupled, or subtly broken. Evaluate clarity, editability, quality, and delivery flow.

**Question 11.** To avoid risky big rewrites, where can a legacy team begin?

**Answer:** Target actively changing areas, capture behavior with characterization tests, create needed seams, refactor in small steps, and verify compatibility.

**Question 12.** When tests expose a bug in old behavior, should you fix it inside the refactoring commit?

**Answer:** Record it, confirm intended behavior, and make a separate bug fix or clearly separated edit. Never disguise business changes under a refactor-only label.

## 21. Daily Work Checklist

Quick check ahead of a pull request containing refactoring:

### Before Editing

- [ ] Can I state the **change friction** this refactoring aims to solve?
- [ ] Are behavioral boundaries and contracts to preserve identified?
- [ ] Do suitable tests exist, or is there a plan to add a safety net before editing?
- [ ] Were data, access control, concurrency, performance, and dependency risks checked if relevant?
- [ ] Is scope small enough, or split into safe incremental steps?

### While Editing

- [ ] Does each step target one meaningful structural improvement?
- [ ] Avoided silently changing business rules, error messages, or API contracts?
- [ ] Were tests run after key steps and upon integration?
- [ ] Is the diff reviewable and relatively easy to revert?
- [ ] Avoided adding new classes/abstractions based solely on unproven guesses?

### Before Finishing

- [ ] Did behavioral, integration, and relevant risk tests pass?
- [ ] Are Definition of Done and quality standards upheld?
- [ ] Does the PR explain why the new structure is easier to change?
- [ ] Are feature/bug edits (if any) separated or clearly called out and tested?
- [ ] Are deployment, migration, error monitoring, or rollback plans covered where needed?
- [ ] Can stakeholders see Sprint/release scope impact if refactoring was substantial?

### Afterward

- [ ] Did the improvement actually ease the stated friction?
- [ ] Did adding the next behavior touch fewer scattered spots?
- [ ] Did cycle time, blocked time, defects, or rework shift meaningfully?
- [ ] Did any new complexity or risk emerge needing adjustment?

Checklists support conversation, **never mandatory gates for every variable rename**.

## 22. Key Takeaways

- **Refactoring alters internal structure while preserving observable behavior.** It differs from adding features, fixing bugs, tuning performance, and changing contracts.
- **In XP, refactoring is small and continuous**, woven alongside TDD, CI, pairing, and simple design instead of saved for massive rewrites.
- **Red–Green–Refactor** keeps boundaries crisp: add behavior with tests, then refine structure while tests stay Green.
- **Code smells are clues**, not a mandatory todo list. Prioritize by impact on changeability and risk.
- **Safe refactoring needs an appropriate test net**, covering boundaries, permissions, side effects, and external contracts where needed; Green is never absolute proof.
- **Legacy code improves incrementally**, starting with characterization tests, seams, and high-churn areas rather than default full rewrites.
- **APIs, databases, and multi-version deployments** demand compatibility, migration, and recovery checks beyond pure code refactoring.
- **Routine refactoring fits inside user-story work**; large architectural shifts belong transparently in the Product Backlog and Sprint Goal discussions.
- **Kanban reveals WIP and wait times; Scrum guards goals and DoD; XP supplies engineering rigor for safe change.** All three complement one another.
- **Never measure success by deleted lines or individual story points.** Watch safe editability, quality, delivery flow, and product outcomes.
- **Simplify for current needs without dropping known constraints.** Good refactoring makes the next change clearer, easier to test, and less risky.

Continuous refactoring does not mean spending every day "polishing code." It is the discipline of **not letting today's valuable changes destroy tomorrow's ability to change**. When structure improves in small tested steps, teams ship software incrementally, learn early, and adapt to users without paying the price of risky rewrites.

# Adding XP Practices to Strengthen Quality and Changeability

A Java learning platform team uses Scrum. Sprint Planning happens on schedule, the Product Backlog is ordered, Daily Scrum runs consistently, and instructors attend Sprint Review. Yet at the end of every Sprint, Developers still spend days merging code branches, fixing regression test failures, and untangling "small" changes that trigger cascading breaks. New Sprints begin while bugs from the prior Sprint remain unresolved. The Product Owner wants to test a new quiz-scoring rule, yet the team estimates weeks because they fear breaking existing scoring logic.

Does the team need another Scrum event or tighter planning? Probably not. These bottlenecks lie largely in **how software is built and maintained**. The team can adopt **Extreme Programming (XP)** practices such as behavior-first testing, continuous refactoring, frequent integration, pair programming, and simple design. The goal is not "XP certification" or closing more tickets, but **reducing risk when changing code and keeping software continuously evolvable, verifiable, and deliverable**.

The lesson **"Adding XP Practices to Strengthen Quality and Changeability"** belongs to the **Approach Selection** chapter of the **AGILE_DEVELOPMENT** module. The module's focus is understanding Agile values and principles via early feedback, incremental delivery, and continuous improvement; practicing user stories, backlogs, Scrum, Kanban, XP, and workflow metrics to pick the right coordination mix. Here we focus on a practical question: **when, why, and how to supplement the team's current approach with XP practices**.

Examples in Java and JUnit 5 illustrate techniques; they do not assume every project shares the same framework, repository, or pipeline. Educational code snippets do not replace integration, security, performance, or release governance of real production systems.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a team with **clear Scrum events or a Kanban board** can still struggle with quality and changeability.
2. Recognize XP values and the meaning of **feedback, communication, simplicity, courage, and respect**.
3. Choose XP practices based on **problems, evidence, risk, and changeability**, rather than applying them mechanically.
4. Practice the **Test-Driven Development (TDD) cycle: Red → Green → Refactor** on testable Java rules.
5. Distinguish unit, integration, contract, acceptance, and security tests, along with the limits of coverage.
6. Practice **safe refactoring and simple design** to lower the cost of change.
7. Design **Continuous Integration (CI), short-lived branches, fast tests, and clear build feedback**.
8. Pick situations suited to **pair programming, ensemble programming, reviews, and collective code ownership**.
9. Connect XP with **Definition of Done, user stories, Sprint Goals, Kanban WIP, and small releases**.
10. Build an incremental adoption plan for **legacy code, new teams, and heavily constrained systems**.
11. Measure improvements using **flow, escaped defects, CI reliability, time-to-feedback, and outcomes**.
12. Practice through exercises, worked guidance, and a checklist.

## 1. Clear Agile Coordination Does Not Guarantee Changeable Code

Scrum provides an inspect-and-adapt framework around Product Goals, Sprint Goals, Increments, and events. Kanban visualizes flow, controls WIP, and tracks flow metrics. Yet if code is hard to test, module boundaries are blurry, and every edit breaks multiple features, **seeing the problem does not automatically solve the engineering problem**.

For instance, a team may:

- Run two-week Sprints yet integrate code only on the final day.
- Pick small PBIs yet touch the same 3,000-line class for every PBI.
- Report passing unit tests while never checking contracts between the scoring API and UI.
- Have a DoD lacking automation so verification takes days every cycle.
- Say "we need better quality" in Retrospectives without trying a concrete engineering practice.
- Hand over an Increment only for production to fail three days later, forcing the team to backtrack.

Those signals call for **early engineering feedback, safe modification, and collaboration inside code**, not merely more detailed planning.

### 1.1. Quality Ties Directly to Changeability

Quality is not only having few bugs right now. It is also the ability to **understand, verify, modify, and extend behavior without unintended regressions**.

When structure is clear, tests are trustworthy, and integration is continuous:

1. Developers try small changes faster.
2. Mistakes surface in minutes/hours instead of Sprint end.
3. Fixing, recovering, and changing direction cost less.
4. The PO can reorder the Product Backlog based on feedback more easily.
5. The team gains opportunities to ship small Increments, learn early, and improve continuously.

These are **enablers of adaptability**, not automatic guarantees that adding one tool creates value.

## 2. What Is XP and Where Does It Fit in Approach Selection?

**Extreme Programming (XP)** is an Agile methodology emphasizing technical quality, fast feedback, collaboration, and responsiveness to changing requirements. XP consists of interconnected values and software-engineering practices. Many XP practices apply even when a team does not call itself an XP team.

| XP Value | Meaning | Illustrative Behavior |
|---|---|---|
| **Communication** | Share understanding; surface differing assumptions. | Pairing and clarifying acceptance criteria with domain experts. |
| **Simplicity** | Build a solution good enough for what is known, ready to evolve. | Avoid building a complex plugin framework when only one rule exists. |
| **Feedback** | Get early signals from code, integration, and users. | TDD, CI, Increment demos, observing learners. |
| **Courage** | Dare to improve design, voice risks, and change methods. | Refactoring confusing areas backed by a safety net. |
| **Respect** | Respect teammates, users, quality, and sustainable pace. | Blameless reviews, upholding DoD, no endless forced overtime. |

Different XP sources/editions group and name practices slightly differently. Never treat **a fixed checklist of practices** as mandatory for every team.

### 2.1. Commonly Useful XP Practices

- **Test-Driven Development (TDD)** and automated testing.
- Continuous **Refactoring**.
- **Continuous Integration (CI)** and frequent integration.
- **Simple design**, evolutionary architecture.
- **Pair programming** and sharing knowledge directly within work.
- **Collective code ownership** paired with shared quality standards.
- **Coding standards** and readable code.
- **Small releases** and user feedback.
- **Customer collaboration / whole team** to clarify rules.
- **Sustainable pace** to preserve long-term capability.
- **Acceptance tests** built from business examples.
- Timeboxed **spikes** to resolve technical uncertainty.

Not all belong exclusively to XP, and **you do not need to change your governance framework** to adopt them.

## 3. How XP Complements Scrum and Kanban

| Aspect | Scrum | Kanban | XP |
|---|---|---|---|
| **Focus** | Inspect and adapt per Sprint; build Increments. | Manage flow via WIP and explicit policies. | How to build quality code and change safely. |
| **Coordination unit** | Product Backlog, Sprint Backlog, Increment. | Work items moving through Definition of Workflow. | Small changes, tests, CI, pairing, feedback. |
| **Feedback** | Events/Increments; may release before Sprint Review. | Continuous through workflow. | Continuous at code, integration, and user layers. |
| **Measures** | Goals, Increments, quality; optional velocity. | Throughput, cycle time, WIP, work item age. | CI health, regressions, change safety, plus flow/outcomes. |
| **Not prescribed** | Does not mandate TDD/pairing/CI. | Does not dictate how to test/refactor. | Does not replace team product goals/prioritization accountability. |

### 3.1. Inside Scrum

- Preserve **Product Goal, Sprint Goal, Definition of Done**, and Scrum Guide events.
- PO orders Product Backlog and value; Developers decide how to build Increments.
- Use TDD on suitable logic, pairing on high-risk areas, CI for integration, and ongoing refactoring.
- Mark Done only when DoD passes; Sprint Review does not replace quality checks.
- Retrospectives inspect whether engineering practices genuinely reduced impediments.

### 3.2. Inside Kanban

- Define Started, Done, WIP, and blocked policies.
- Keep work items small enough for frequent integration and verification.
- Use TDD/CI/refactoring to shorten time to Done.
- When review becomes a queue, try pairing or continuous reviews instead of opening more tickets.
- Track flow and quality together, not just Done counts.

### 3.3. Avoid "Stacking Every Ceremony"

Adding XP standups, new Scrum checklists, and extra Kanban columns helps nothing if engineering habits stay unchanged. **Pick practices targeting observed impediments**, avoid duplicate tracking, and keep accountabilities crisp.

## 4. Start from Symptoms Rather Than a Favorite Practice List

| Symptom | Hypothesis to Test | Candidate Practice | Signals to Watch |
|---|---|---|---|
| Scoring-rule bugs recur. | Missing examples and reliable regression checks. | TDD + acceptance tests + pairing. | Escaped defects, repeat bugs. |
| End-of-Sprint merge conflicts. | Long-lived branches, infrequent integration. | CI, small changes, short-lived branches. | Integration time, conflicts. |
| Fixing A breaks B. | High coupling, weak safety net. | Characterization tests + refactoring. | Regressions, blast radius. |
| Reviews wait for days. | High WIP, reviews detached from workflow. | Pairing, frequent reviews, WIP policy. | Blocked time, review wait. |
| Only one person can touch a module. | Rigid ownership, lack of sharing. | Pair rotation, collective ownership with safeguards. | Bus factor, onboarding time. |
| Code finished yet unusable. | Horizontal slicing, late integration. | Vertical slicing, acceptance tests, CI. | DoD-compliant Done, time-to-Increment. |
| Overtime rises while rework climbs. | High WIP and fatigue. | Sustainable pace, simple design, WIP control. | Cycle time, bugs, team feedback. |
| Stakeholders say "not what I meant." | Specs lacked examples and early feedback. | Example mapping, customer collaboration, small releases. | Misunderstanding rework, time-to-feedback. |

### 4.1. Select Using Evidence

CI will not solve **nobody knowing the right business rule**. TDD will not stabilize **flaky third-party partner sandboxes**. Pairing helps nothing if two people sit on one call doing two separate tasks.

Ask: **"Which practice has a clear mechanism to reduce this bottleneck, and how will we verify results?"**

### 4.2. Adopt Step by Step

Swapping all tools, branching strategies, coding standards, pipelines, and DoD in one week makes it impossible to tell what helped and what clogged things up. Start with **one or two mutually reinforcing practices**, backed by a baseline and checkpoint.

## 5. Layers of Technical and Product Feedback

~~~mermaid
flowchart TD
    A["User intent + acceptance examples"] --> B["Small work slice"]
    B --> C["TDD: Red → Green → Refactor"]
    C --> D["Pair / Review / Standards"]
    D --> E["CI: unit, integration, contract, security checks"]
    E --> F{"Meets Definition of Done?"}
    F -->|"Not yet"| C
    F -->|"Yes"| G["Usable Increment"]
    G --> H["Appropriate release + observation"]
    H --> I["Value, quality, operations feedback"]
    I --> J["Adjust Backlog / flow / design"]
    J --> B
~~~

| Layer | Provides Evidence About | Cannot Prove on Its Own |
|---|---|---|
| **Unit tests** | Small rules and code-level regressions. | Real APIs, end-to-end permissions, user demand. |
| **Pair/review** | Unclear assumptions and design issues. | Cannot replace executing automated tests. |
| **CI** | Code integrates through designed checks. | Green build does not mean zero bugs remain. |
| **Acceptance/integration** | Multi-layer behavior and contracts. | Does not prove users value the outcome. |
| **Release/telemetry** | Operations and real user behavior. | Does not prove causality by default. |
| **User review** | What to prioritize or pivot. | Does not replace DoD or security checks. |

**Short, trustworthy feedback** lets the team fix a small slice right away instead of rewriting large blocks at Sprint end.

## 6. Test-Driven Development: Red → Green → Refactor

**TDD** is a development loop where Developers express a behavior as a small test, observe it fail because the behavior is missing (**Red**), write minimal code to pass the test (**Green**), then improve structure while preserving behavior (**Refactor**).

~~~mermaid
flowchart LR
    R["RED: test fails for the right reason"] --> G["GREEN: minimal code making test pass"]
    G --> F["REFACTOR: improve structure, keep tests green"]
    F --> R
~~~

### 6.1. Red Must Fail for the Right Reason

A test failing to compile due to missing imports, broken network calls, or bad fixtures is not proof of missing product logic. Fix execution setup first, then confirm **the test expresses the unmet requirement**.

### 6.2. Green Is Not Gaming the Test

Write just enough code to satisfy the tested requirement, **without hardcoding answers merely to pass one example**. Refactor to keep design clear across small iterations.

### 6.3. Refactor Preserves Behavior

Changing a scoring rule or API error contract is a **business change**, requiring updated acceptance criteria/tests. Never call behavior changes "refactoring" to avoid discussing them with the PO.

### 6.4. TDD Does Not Pick the Right Product for You

Tests can stay green while coding the wrong rule for learners. Combine **domain understanding, integration testing, authorization, data, performance, and user feedback** rather than equating TDD with complete quality.

## 7. Java Example: TDD for a Multiple-Choice Quiz Scoring Rule

A PBI:

> As a learner, I want my multiple-choice quiz scored by number of correct answers so I understand my result and continue learning.

For practice, the team isolates **pure logic** from API and database concerns:

- Each correct answer scores 1 point.
- Incorrect or unanswered items score 0.
- A quiz with zero questions is invalid input.
- Each question ID appears at most once in the Map.
- Authorization, attempt limits, idempotency, and persistence are checked at appropriate layers rather than assumed inside this class.

### 7.1. RED — Write the Test First

Example using JUnit 5 in a configured project:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.util.Map;

class QuizScorerTest {
    @Test
    void countsOnlyCorrectAnswers() {
        var correct = Map.of(
            "Q1", "A",
            "Q2", "C",
            "Q3", "B"
        );
        var submitted = Map.of(
            "Q1", "A",
            "Q2", "B",
            "Q3", "B"
        );

        var scorer = new QuizScorer();
        assertEquals(2, scorer.score(correct, submitted));
    }
}
~~~

Initially the test fails because scoring logic is absent; create class/method stubs and verify the test fails because **the requirement is not yet implemented**. This illustrates the Red step, not a mandate to keep the shared project build red.

### 7.2. GREEN — Implement Minimal Logic

~~~java
import java.util.Map;
import java.util.Objects;

public final class QuizScorer {
    public int score(
        Map<String, String> correct,
        Map<String, String> submitted
    ) {
        Objects.requireNonNull(correct, "correct");
        Objects.requireNonNull(submitted, "submitted");

        if (correct.isEmpty()) {
            throw new IllegalArgumentException(
                "Quiz must have at least one question"
            );
        }

        int points = 0;
        for (var question : correct.entrySet()) {
            String id = question.getKey();
            String expected = question.getValue();

            if (expected != null
                    && submitted.containsKey(id)
                    && expected.equals(submitted.get(id))) {
                points++;
            }
        }
        return points;
    }
}
~~~

This snippet scores against trusted inputs. **Never accept the answer key from the client in a real API**. A Map guarantees unique keys in memory, yet **does not protect against duplicate submissions or saving scores twice**.

### 7.3. Add Edge-Case Tests via Red–Green–Refactor

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.Map;

class QuizScorerEdgeCasesTest {
    private final QuizScorer scorer = new QuizScorer();

    @Test
    void unansweredQuestionScoresZero() {
        assertEquals(1, scorer.score(
            Map.of("Q1", "A", "Q2", "B"),
            Map.of("Q1", "A")
        ));
    }

    @Test
    void unknownQuestionDoesNotIncreaseScore() {
        assertEquals(0, scorer.score(
            Map.of("Q1", "A"),
            Map.of("Q999", "A")
        ));
    }

    @Test
    void emptyQuizIsInvalid() {
        assertThrows(IllegalArgumentException.class,
            () -> scorer.score(Map.of(), Map.of()));
    }

    @Test
    void emptySubmissionHasZeroCorrectAnswers() {
        assertEquals(0, scorer.score(
            Map.of("Q1", "A"),
            Map.of()
        ));
    }
}
~~~

In real TDD, teams **add one behavior per small cycle**, rather than writing all tests upfront as condensed here.

### 7.4. REFACTOR — Clarify Structure

Once tests are green, you can:

- Name classes, methods, and domain concepts clearly.
- Extract a scoring policy only when real product variants emerge.
- Remove duplicated logic and clarify null/invalid inputs.
- Keep public interfaces small and stable.
- Re-run all relevant tests after every edit.

Do not build ten interfaces upfront to "prepare for a future" lacking evidence.

### 7.5. Risks Beyond the Example

- Answer keys must come from a trusted source.
- Learners must be authorized to take quizzes and read results.
- Each submission needs clear rules and identity.
- Retries/duplicates must be handled at the persistence/API layer.
- Transaction failures must never report false success.
- Personal data and logs must be protected.
- Multi-select questions, partial credit, or negative marking need explicit rules.

Hence **unit TDD protects only part of behavior**, insufficient alone to mark an Increment Done.

## 8. Acceptance Tests Connect Code to User Outcomes

The Product Owner and instructors do not merely need a working `QuizScorer` class; **learners need to submit quizzes and view accurate results in the real flow**.

~~~gherkin
Feature: Reliable Java quiz submission

Scenario: Eligible learner submits a valid quiz
  Given a learner authorized to take quiz "Java Basics"
  And the quiz has three questions with confirmed answer keys
  When the learner submits answers with two correct
  Then the system saves one valid attempt result
  And displays two out of three correct per rules

Scenario: Resending an already-processed request
  Given request "attempt-42" was already processed successfully
  When the system receives the exact same request again
  Then no business-rule-violating duplicate result is created
  And the response status matches the initial processing outcome

Scenario: Unauthorized access
  Given an account lacking permission to view another learner's result
  When that account requests results by another learner's ID
  Then the system denies access per policy
  And exposes no private scores or answers

Scenario: Unable to confirm persistence
  Given an authorized learner submitting a quiz
  And the score-persistence service is unavailable
  When the learner submits the quiz
  Then the UI does not falsely confirm a successful save
  And presents an accurate status and next action
~~~

**Acceptance criteria** describe PBI-specific behavior; the **Definition of Done** is the shared quality bar for Increments (integration, tests, permissions, operations within scope). Green unit tests while an API leaks another learner's score **do not meet DoD**.

### 8.1. Example Mapping Before Coding

Domain experts and Developers can map:

- **Rule:** each correct answer earns one point.
- **Example:** two of three correct earns 2 points.
- **Question:** do blank answers deduct points? Are retakes allowed?
- **Risk:** do retries create two attempts? Could answer keys come from the client?
- **Decision:** rule owner clarifies and records acceptance criteria.

TDD works best when **testing the right confirmed rules**, rather than locking unproven assumptions in code.

## 9. TDD, Test-First, and Test-After: Pragmatic Application

| Approach | Benefit | Limits to Control |
|---|---|---|
| **TDD Red–Green–Refactor** | Encourages testable design, fast feedback, early regression catch. | Testing only easy logic still misses contracts/permissions. |
| **Acceptance test-first** | Clarifies end-to-end behavior and business alignment. | Using E2E for every small case becomes slow and brittle. |
| **Code then add tests in same change** | Can fit gradual legacy migration or post-spike work. | Easy to drop edge/risk cases under deadline pressure. |
| **Characterization tests** | Captures existing behavior before legacy refactoring. | Can lock in bugs too; separate current vs. desired behavior. |
| **Exploratory testing** | Finds bugs outside encoded assumptions. | Weak safety net unless recurring flaws get automated. |

### When TDD Fits Well

Especially valuable for scoring rules, state transitions, data transformations, policies, and components with crisp contracts.

### When Not to Force It as Dogma

- Short spikes exploring unfamiliar technology.
- UX prototypes awaiting user evaluation before locking contracts.
- Legacy code lacking seams, needing characterization tests first.
- Hardware/external dependencies hard to set up, requiring thoughtful test doubles or environments.

This **never waives DoD** when moving a solution into the real product.

## 10. Refactoring: Improving Structure While Preserving Behavior

**Refactoring** is intentional internal restructuring to make code clearer, less duplicated, and less coupled **without altering observable behavior**.

A bloated `QuizService` might verify permissions, score answers, save scores, issue certificates, send emails, and write logs. Every new request risks touching the whole system.

### Small Refactoring Steps

1. Identify contracts and error paths that must stay intact.
2. Add or strengthen tests covering current behavior.
3. Make **one small structural change**, e.g., extract `QuizScorer`.
4. Run tests, CI, and code review.
5. Check whether structure is genuinely clearer and less coupled.
6. Continue if it reduces the cost of the next change.

### Distinguish Refactoring from Changing Behavior

Changing the scoring formula is a **functional change**. Moving scoring logic into a pure class with identical inputs and outputs is refactoring.

Avoid bundling schema changes, rule changes, permission edits, and multi-package moves into one giant PR when they can be split into verifiable steps.

### Tests Are Not an "Absolute Shield"

Without negative authorization, retry, or concurrency tests, green unit tests can hide severe flaws. **Safety nets must match risk**, not just test counts.

## 11. Simple Design and Evolutionary Architecture

**Simple design** means building structure **just sufficient for known needs, easy to read, easy to test, and adaptable as new insights emerge**.

Two extremes:

- **Over-engineering:** building a plugin framework, event bus, and 12 abstraction layers for one scoring rule.
- **Under-engineering:** putting permissions, scoring, transactions, emails, and certificates inside one controller method with zero tests.

An illustrative structure:

~~~text
QuizSubmissionController
   -> AuthorizationPolicy
   -> QuizSubmissionService
       -> QuizScorer
       -> AttemptRepository
       -> OutcomeEventPublisher (only when truly needed)

Conditions:
   - Authorization policies at explicit boundaries
   - Pure scorer, easy to TDD
   - Consistent persistence with proper idempotency
   - Contract/integration tests across dependencies
   - Design adaptable to new evidence
~~~

This is not a mandatory architecture blueprint. Defer unneeded abstractions, yet **do not defer hard-to-reverse decisions on data, permissions, or compatibility**.

### Questions to Check Design

- Does adding a new scoring rule force edits across unrelated classes?
- Do rule unit tests run fast and read clearly?
- Do API changes maintain consumer compatibility?
- Can a newcomer locate where to change code and understand why it was designed that way?
- Can an area be refactored without fear of breaking critical paths?

## 12. Continuous Integration: Catching Integration Errors While Small

**CI** is the practice of frequently integrating changes into the shared codebase, using automated builds and tests to catch issues early.

~~~mermaid
flowchart LR
    A["Small change + local tests"] --> B["Short commit / PR"]
    B --> C["Build + static checks"]
    C --> D["Unit tests"]
    D --> E["Integration / contract / security checks"]
    E --> F{"CI green and review sufficient?"}
    F -->|"No"| G["Fix fast; do not integrate broken code"]
    G --> B
    F -->|"Yes"| H["Integrate to mainline"]
    H --> I["Verify Increment / DoD"]
~~~

### Making CI Actually Work

- Integrate **frequently**, avoiding multi-week isolated branches.
- Assign response to red builds; never leave them broken.
- Run checks reflecting real risks, not merely formatters.
- Keep tests fast and stable enough for Developers to trust.
- Surface clear error logs without leaking secrets/private data.
- Prevent reviews and pipelines from forming long queues.
- Never bypass mandatory checks to merge on time for a report.

### CI, Continuous Delivery, and Continuous Deployment Differ

- **CI:** frequently integrating and verifying changes.
- **Continuous Delivery:** keeping software reliably ready to release, subject to release decisions.
- **Continuous Deployment:** automatically deploying qualifying changes per policy.

A green pipeline does not prove users received value. Deployment is not release; release may still depend on feature flags, cohorts, operations, and approval authority.

### Short-Lived Branches and Trunk-Based Development

Short-lived branches and small changes reduce merge conflicts. **Trunk-based development** supports CI, though it is not the sole badge of XP. Where policy requires PR reviews, use short branches and CI pre-merge; never cite "CI" as an excuse to drop mandatory reviews.

## 13. Testing Layers: Fast Feedback Must Stay Trustworthy

| Layer | What to Verify | Risk If Misused |
|---|---|---|
| **Unit/component** | Scoring rules, state transitions, pure policies. | Over-mocking; tests only assert methods were called. |
| **Integration** | API–database, transactions, real appropriate dependencies. | Running full stack for every rule makes suites sluggish. |
| **Contract** | Producer/consumer agree on schemas, statuses, semantics. | Wrong business contracts can still pass green. |
| **Acceptance** | End-to-end behavior from user examples. | Happy paths only, skipping permission/network errors. |
| **Security/privacy** | Permissions, secrets, data, trust boundaries. | Scanners do not replace negative tests/reviews. |
| **Performance/resilience** | Load, timeouts, retries, recovery. | One test does not prove all of production. |
| **Exploratory/usability** | Cases outside encoded assumptions. | Unlogged findings let bugs recur. |

### Test Pyramid Is Guidance

Usually aim for many fast low-level tests and fewer E2E tests focused on high-risk journeys. Still, no fixed ratio fits every system. The goal is **catching the right bug types quickly and reliably**.

### Coverage Is Not the Sole Quality Metric

A suite with 100% line coverage can still miss retries, authorization, or data corruption. Conversely, low coverage on critical logic is a warning sign. Combine **assertion quality, negative cases, escaped defects, and CI trust**—never use coverage as an individual KPI.

### Flaky Tests Erode Trust

When tests pass and fail randomly due to clocks, shared state, race conditions, or network environments, triage and fix them. Never delete important tests without compensating controls just to keep pipelines green.

## 14. Pair Programming: Exposing Assumptions While Coding

**Pair programming** is two Developers solving **one problem** together in real time, rotating roles:

- **Driver:** writes code/tests.
- **Navigator:** watches risks, design, edge cases, and next steps.

Swap roles regularly rather than letting senior members type everything while newcomers only watch.

### When Pairing Brings High Value

- Sensitive scoring rules or tricky edge cases.
- Authorization paths or critical data handling.
- Risky legacy refactoring.
- Reviews turning into queues.
- Modules known by only one person.
- Hard-to-diagnose test failures.
- Onboarding via real work.

### When to Consider Other Options

- Small, clear, low-dependency tasks with minimal knowledge-sharing benefit.
- Both people need independent research before syncing.
- Lacking reliable connection or overlapping working hours.
- Forced all-day pairing causing fatigue and loss of focus.

**Pairing is not opening a video call to work on two separate tasks.**

### Example

A writes a test "resubmitting a processed request creates no duplicate result." B asks: "What counts as the same request: `requestId`, `attemptId`, or payload hash?" They uncover a **missing business contract**, clarify it with the domain authority, and then code. The biggest payoff comes from catching wrong assumptions **before they become production architecture**.

## 15. Ensemble Programming, Reviews, and Collective Ownership

**Ensemble/mob programming** puts a small group on one problem with clear interaction rules, rotating the keyboard. Useful for architecture or cross-team risks, yet weigh opportunity cost; not every PBI warrants the entire team sitting together.

**Code reviews** complement pairing. In systems with mandatory controls, pairing does not automatically replace independent approval. Reviews should focus on:

- Behavior/acceptance criteria.
- Permissions, data, concurrency, and error paths.
- Tests, readability, simplicity.
- Contract compatibility and rollout.
- Unresolved decisions/ADRs.

**Collective code ownership** reduces single-person dependencies so Developers can improve many areas under shared standards. It requires CI, tests, coding standards, reviews, and knowledge sharing. **It never means everyone gets access to all data or can bypass security policies.**

## 16. Coding Standards, Whole Team, and Shared Understanding

### Coding Standards

Shared standards cut reading/review overhead:

- Consistent class, method, and package naming.
- Automated formatting where appropriate.
- Conventions for error handling, logging, and sensitive data.
- Readable tests, fixtures, and test data.
- Dependency/secret policies and contract versioning.
- Review rules when modifying permissions, data, or APIs.

Never hold long debates over whitespace when a formatter can settle it. **Standards reduce friction**, rather than grading individual talent.

### Whole Team and Business Collaboration

This does not mean the PO sits beside Developers eight hours daily. What is needed is **fast enough Q&A and feedback paths**:

- Rule owners are reachable for clarification.
- Acceptance criteria include concrete examples.
- Open assumptions are tracked with owners.
- User stories are sliced into valuable increments.
- Stakeholders inspect Increments early and respond.
- Scope decisions never appear arbitrarily just because Developers found something easy to code.

Distributed teams can use asynchronous example mapping, short sync calls, and decision logs to preserve shared context.

## 17. Sustainable Pace: Changeability Requires a Sustainable Rhythm

A team cannot endlessly fix quality through sustained overtime. Fatigue degrades reviews, testing, and communication, often driving rework higher.

Warning signals:

- Every Sprint demands overtime to "hit velocity."
- Post-release bugs climb.
- High WIP, few PBIs meeting DoD.
- Reviews and incident fixes happen after hours by default.
- Developers skip refactoring or tests because they are judged solely by ticket counts.
- One hero solves every hard bug with no knowledge-sharing mechanism.

Improvements:

1. Protect DoD and guardrails.
2. Cap WIP; finish active work before opening more.
3. Slice work smaller.
4. Cut rework via examples, TDD, and CI.
5. Rotate pairs to lower bus factor.
6. Negotiate scope with the PO when capacity shifts.
7. Manage incidents via shifts and clear authority.
8. Gather team feedback to adapt ways of working.

Sustainable pace does not mean refusing genuine emergencies, but **not letting emergencies become the default operating model**.

## 18. Legacy Code: Applying XP in Controlled Slices

A team maintaining a multi-year learning platform may encounter:

- An oversized scoring class calling the database while computing grades.
- Static dependencies, system clocks, and HTTP clients mixed inside one method.
- Few unit tests; slow, unstable integration suites.
- Original authors have moved to other teams.
- Legacy data holding "unusual" edge cases nobody dares touch.
- Changing one feature requires days of manual regression testing.

Demanding "100% TDD across the whole codebase starting tomorrow" is unrealistic. A better strategy is **building control points around what is about to change**, then improving structure incrementally.

### 18.1. Incremental Strategy

1. **Isolate real changes:** which PBIs must touch legacy code? Where do major risks sit?
2. **Pin down current behavior:** which examples, tests, and data capture what the system does today?
3. **Write characterization tests:** record observed behavior to detect unintended side effects.
4. **Clarify right behavior:** if old behavior is a bug, separate preserving it temporarily from intentional business fixes.
5. **Create seams:** extract boundaries around time, database, HTTP, or rules.
6. **Refactor in tiny steps:** run tests and CI after each move.
7. **Apply TDD to new behavior:** pass new rules through Red–Green–Refactor.
8. **Add integration/contract tests:** verify seams hold in the real system.
9. **Remove old code once unreferenced:** avoid maintaining dual logic paths forever.
10. **Log decisions and remaining risks:** never claim "modernized" merely for moving files.

### 18.2. Characterization Tests Do Not Mean Legacy Behavior Is Right

Suppose legacy code has a bug: blank answers score one point under a rare condition. A characterization test records this to **prevent silent regressions**. Once the PO/domain owner confirms it should be fixed, write a **test for the right behavior** and change it intentionally. Never preserve bugs forever just because old tests pass.

### 18.3. Extracting Pure Logic

~~~text
BEFORE:
  LegacyQuizController
    - Read HTTP request
    - Check permissions
    - Fetch questions from DB
    - Compute score in 200 lines of if/else
    - Save result
    - Send email

SAFE STEP:
  LegacyQuizController
    - Keep current input/output and transactions
    - Delegate verified rules to QuizScorer
    - Maintain regression + integration tests for real flow

WITH EVIDENCE:
  QuizSubmissionService
    - Separate scoring rules, permissions, storage, notifications
    - Preserve contracts for old clients while still active
~~~

The goal is not splitting one class into ten microservices. The goal is **changing rules without endangering everything else**.

## 19. Branch by Abstraction and Compatible Evolution

When part of a system must be replaced gradually without downtime, use **branch by abstraction**:

1. Define a stable interface/boundary.
2. Place the current implementation behind that boundary.
3. Build the new implementation in small steps running shared contract tests.
4. Switch traffic safely (config, routing, feature flag) per policy.
5. Monitor, reconcile results, and limit blast radius.
6. Remove the old implementation once consumers migrate and evidence holds.

### Example: Replacing Scoring Logic

A new scoring engine applies initially to one trial assessment type while the API retains its contract. You can run **shadow calculations** in a permitted environment comparing old vs. new scores before cutting over, provided you:

- Never alter official scores accidentally.
- Trigger zero side effects such as issuing duplicate certificates.
- Never send personal data to unauthorized systems.
- Identify which differences are **intentional rule changes**.
- Assign an owner to resolve mismatches.

### 19.1. Expand–Migrate–Contract for Data

For hard-to-rollback schema changes, an illustrative sequence is:

1. **Expand:** support both old and new columns/structures.
2. **Migrate:** backfill data incrementally with reconciliation.
3. **Switch:** cut readers/writers over after testing.
4. **Contract:** drop old structures only once genuinely safe.

**Rolling back code does not roll back data.** A feature flag can hide a UI path yet cannot undo written records or emitted messages. XP keeps changes small and tested, while migrations, backups, monitoring, and release authority still require careful governance.

## 20. CI Across Multiple Feedback Speeds

A good pipeline need not run every check at the exact same moment. Layer feedback so Developers get critical signals quickly while deeper checks still run when needed.

| Layer | Purpose | Examples |
|---|---|---|
| **Local/fast checks** | Catch common mistakes rapidly. | Formatter, compile, pure unit tests, relevant lints. |
| **Pre-merge CI** | Block serious integration and contract errors. | Unit suite, selective integration, relevant auth negative tests, review. |
| **Post-merge/mainline CI** | Protect shared codebase. | Build, reliable integration/contract suites, artifact verification. |
| **Scheduled/deeper tests** | Catch heavy or rare risks. | Performance, resilience, deep security scans/analysis. |
| **Pre-release checks** | Prove readiness for a specific rollout. | DoD, migrations, observability, release approvals, rollback readiness. |
| **Post-release monitoring** | Capture operational and user signals. | Error rate, latency, data integrity, task success, incident signals. |

**Never move a mandatory check post-release if doing so creates unacceptable risk.** Layering reduces waste and speeds safe feedback without bypassing guardrails.

### 20.1. Illustrative Verification Pipeline

~~~text
On Pull Request open:
  1. Compile + formatter/lint
  2. Code and domain-rule unit tests
  3. Critical integration + contract tests
  4. Relevant negative authorization tests
  5. Dependency/secret checks per policy
  6. Review against clear criteria

On merge:
  7. Mainline build + integration environment checks
  8. Produce versioned artifact
  9. Confirm DoD, migrations, and required risk checks

On release:
  10. Verify permissions, operational readiness, and approval authority
  11. Controlled rollout
  12. Observe errors and feedback
  13. Halt/recover if stop conditions trigger
~~~

Exact step ordering and execution points vary by architecture; this is a **thinking model**, not a copy-paste config for every CI server.

### 20.2. When the Build Goes Red

A working agreement should specify:

- Who gets notified?
- Do mainline merges pause?
- Which environment reproduces the error?
- Who owns fixing, reverting, or escalating?
- How are false positives/flaky tests handled?
- Are root causes and preventive actions logged for repeats?

If everyone keeps merging while mainline stays red for days, CI turns into a **decorative dashboard**, no longer trustworthy feedback.

### 20.3. Measuring Pipeline Stability

Watch not only average runtime, but also:

- Feedback-time distribution, especially very slow runs.
- Failure rate from real product bugs vs. infra/test flakes.
- Rerun-to-green rate without code changes.
- Mean time from red build to recovery.
- Changes blocked by queues, environments, or approvals.
- Coverage of high-risk paths, not merely line coverage.

## 21. Small Releases and Early Feedback: Pairing XP with Product Strategy

**Small releases** deliver quality slices of value to users earlier, clarifying demand and cutting pivot costs. Connect them with how the PO manages the Product Backlog and release constraints.

### Example: Slicing the Quiz Feature

| Slice | Valuable Behavior | Supporting XP Techniques | Evidence to Gather |
|---|---|---|---|
| **I1** | Authorized learner submits a short quiz and sees correct count. | TDD for QuizScorer, acceptance tests, CI. | Accurate rules, safe permissions, clear learner status. |
| **I2** | Learner reviews saved results across sessions. | Integration/contract tests, data refactoring. | Zero cross-user leaks, safe on retries. |
| **I3** | Learner gets explanations for wrong answers. | Pairing with instructor/PO, example mapping. | Learner understands explanation and continues. |
| **I4** | Eligible learner earns a valid certificate. | TDD business rules + idempotency tests. | Zero duplicate awards, accurate eligibility. |
| **I5** | Expand to more question types and study modes. | Simple design, refactoring as real variants emerge. | Confirmed demand and preserved quality. |

A new slice can ship before Sprint Review if it meets DoD and release conditions. **Sprint Review is not a mandatory release gate** under Scrum.

### 21.1. Feature Flags and Small Rollouts

Feature flags separate deployment from release and enable cohort rollouts. Yet:

- They never replace permission/data testing.
- They must not excuse shipping non-DoD code.
- Each flag needs an owner and cleanup plan once obsolete.
- Understand how toggling back affects written data or side effects.
- Pair with clear stop conditions and telemetry.

### 21.2. Do Not Equate Many Releases with Creating Value

Shipping 20 times a week while nobody uses features or errors climb proves nothing. Watch **time to useful feedback, quality, and learner outcomes**, rather than optimizing raw deploy counts.

## 22. XP and Security, Data, and Compliance Risks

XP practices tighten feedback yet **grant zero permission to skip mandatory controls**. For example, a Java grading PBI can touch:

- Authority to read/write results.
- Learner PII and log retention.
- Idempotency on submit/retake.
- Course-system contract changes.
- Rules preventing premature certificate issuance.
- Data retention limits and audit requirements.
- Compatibility as schemas evolve.

### 22.1. Embedding Security into Acceptance Criteria / DoD

Example acceptance criteria:

~~~gherkin
Feature: Only owners or authorized users may view results

Scenario: Learner reads own results
  Given a logged-in learner authorized for the assessment
  When requesting their own results
  Then the system returns permitted data per policy

Scenario: Learner tries to read another learner's results
  Given an account unauthorized for result "attempt-other"
  When requesting result "attempt-other"
  Then the system denies access per policy
  And leaks no score or private information

Scenario: Score-write request is resent
  Given request "req-42" was validly processed
  When the same request is resent
  Then the system creates no policy-violating duplicate result
~~~

Major permission changes require both **specialist review and risk-based tests**—never treat 100% coverage as sufficient approval.

### 22.2. Authority and Approvals

- PO owns Product Backlog value and ordering in Scrum.
- Developers own building DoD-compliant Increments.
- Scrum Master supports effective Scrum across team and organization.
- Authority for **security, legal, release, or residual risk acceptance** follows actual policy.

Pairing, CI, or "we agreed in Retrospective" never substitutes for legally or policy-mandated sign-offs.

## 23. Distributed Teams, Time Zones, and Adopting XP

Remote teams can still pair, run CI, and share code ownership. Success conditions shift when working hours do not overlap.

### Purposeful Remote Pairing

- Pick a well-defined problem worth solving together.
- Share acceptance criteria, failing tests, and code branch ahead of time.
- Agree on a short duration and session goal.
- Use approved sharing tools protecting secrets/data.
- Rotate Driver/Navigator.
- Log decisions and link PRs/tests so other time zones can continue smoothly.
- Never turn pairing into an exhausting 8-hour call.

### Asynchronous Feedback

When hours do not overlap:

- CI and logs provide **inspectable evidence**.
- Small PRs describe behavior, tests, and risks.
- Contracts/ADRs carry enough context for the next person.
- Reviews have owners/response windows aligned to time zones.
- Handoffs state verified status and next actions.

### When Not to Force Synchronous Pairing

Teams without safe overlap hours can favor **frequent async reviews, rotating short ensemble slots, test-first habits, and crisp docs**, rather than forcing night shifts. XP serves quality and respect, never destroying sustainable pace.

## 24. Measuring Quality and Changeability: Look at the System, Never Rank Individuals

An XP adoption experiment needs a **baseline** and signals showing whether things improved. No single number captures overall quality.

| Lens | Illustrative Metric | Limits |
|---|---|---|
| **Flow** | Cycle time, throughput, WIP, work item age, blocked time. | Changing ticket slicing shifts counts. |
| **Change safety** | Escaped defects by severity, post-release incidents. | Misses undetected bugs; needs context. |
| **CI feedback** | CI duration, test flakiness, time to fix red builds. | Fast pipelines missing checks give false comfort. |
| **Release capability** | Time from Done to Released, lead time for changes. | Many deploys do not prove value. |
| **Reliability** | Failed changes, recovery time, error/load rates in use. | Requires consistent incident/failure definitions. |
| **Design changeability** | Time to change a tested rule, blast radius, rework level. | Hard to reduce to one score. |
| **Knowledge sharing** | People able to edit an area safely, onboarding friction. | Never evaluate individuals by PR counts. |
| **Outcomes** | Rate of learners submitting validly, understanding results, continuing lessons. | External factors also move outcomes. |

DORA metrics on delivery speed and stability can help at the system level when clearly defined and contextualized. Never treat one organization's average as a mandatory target for different teams.

### 24.1. Illustrative Before–After Data

Suppose before improvements, cycle times across five comparable PBIs (in working days) were:

| Phase | PBI Data | Median |
|---|---|---|
| **Before** | 8, 11, 10, 14, 9 | 10 |
| **After** | 7, 6, 8, 7, 6 | 7 |

Observed **median** dropped from 10 to 7 days—a 3-day shift across two small samples.

Yet **you cannot credit XP alone** if concurrently:

- Later PBIs were smaller or easier.
- Team membership changed.
- An external dependency resolved.
- Definition of Done was lowered.
- Started/Done tracking rules changed.
- Production bugs look low only because observation time is short.

Hold **DoD, quality, PBI type, and measurement rules** steady, gather more observations, and pair with qualitative feedback.

### 24.2. When Coverage Rises While Quality Stays Flat

Moving coverage from 50% to 85% is a technical signal. Yet if tests merely verify method calls and miss grading bugs, they prove no product safety. Combine **assertion strength, covered risks, escaped defects, and confident refactoring**.

### 24.3. Never Use XP to Manufacture Points KPIs

A pair of Developers may solve a brutal bug in a day while someone else closes many small tickets. Ticket or point counts cannot rank individual productivity. Pairing and collective ownership break especially badly if tools credit only committers.

## 25. Decision Matrix: Which Practices to Add First?

| Team Condition | Viable Starting Choice | What to Watch Out For |
|---|---|---|
| **Greenfield code, clear rules, low dependencies** | TDD on logic, fast CI, coding standards. | Avoid building abstractions for imaginary futures. |
| **Under-tested legacy** | Characterization tests, small-slice refactoring, CI on touched areas. | Do not rewrite everything before delivering value. |
| **Heavy cross-team API dependencies** | Contract tests, cross-team pairing/reviews, frequent integration. | Keep contract owners and change rights clear. |
| **Review bottlenecks** | Small PRs, pairing, review policies, WIP limits. | Do not force the entire team onto every PBI. |
| **High post-release bugs** | Negative/acceptance/integration tests, CI, DoD, small rollouts. | Do not just add unit tests while skipping incident analysis. |
| **Remote across time zones** | CI, small PRs, decision logs, voluntary overlap-hour pairing. | Do not force odd hours or unrecorded calls. |
| **New members unfamiliar with domain** | Pair rotation, example mapping, readable tests. | Do not turn pairing into permanent one-way shadowing. |
| **Real deadline pressure** | Vertical slices, keep DoD, CI, scope-based forecasting. | Never cut testing or "close points" to look on track. |
| **High security/compliance demands** | Test-first on sensitive logic, permission checks, CI evidence, authorized reviews. | XP never replaces mandatory sign-offs or standards. |
| **Steady flow yet low outcomes** | Customer collaboration, acceptance examples, small releases, discovery. | More TDD will not fix building the wrong product. |

### 25.1. Risk-Based Selection Rules

When several options look appealing, prioritize practices that:

1. Address the **biggest bottleneck/risk** to the goal.
2. Can run in a **small yet observable** scope.
3. Preserve DoD and existing constraints.
4. Have champions/co-learners, not just top-down orders.
5. Include data and feedback evaluation.
6. Can stop or pivot if evidence fails to support them.

## 26. Six-Week Adoption Roadmap: Do Not Change Everything at Once

This is **an illustrative plan**, not a mandatory recipe for every team.

| Phase | Experiment | Expected Evidence |
|---|---|---|
| **Week 1: Baseline** | Pick an actively changing code area; measure cycle time, bugs, CI, review wait. | Understand pain points and trial targets. |
| **Week 2: Small feedback** | TDD on one pure rule and CI unit tests on PRs. | Red–Green–Refactor practiced; bugs caught earlier. |
| **Week 3: Legacy safety net** | Characterization tests and refactoring one seam. | Existing behavior preserved; new rules easier to add. |
| **Week 4: Integration & collaboration** | Contract tests, small PRs, pairing on risky areas. | Shorter review/integration waits; fewer misunderstandings. |
| **Week 5: Increment & release** | Ship one vertical slice through DoD; observe suitable users. | Quality + outcome evidence. |
| **Week 6: Inspect & adapt** | Retrospective on metrics and team experience. | Keep/adjust/drop practices; pick next bottleneck. |

If CI is badly broken or a severe security bug exists, **do not wait for the roadmap week**; address immediate risks and controls first.

### 26.1. A Good Experiment Needs Explicit Success Criteria

Example:

> "For the next two Sprints, on PBIs changing scoring logic, Developers will apply TDD to pure rules and run unit/integration checks in CI before merge. We expect fewer scoring bugs escaping to end-to-end testing and shorter diagnosis time, without noticeably worsening cycle time or DoD. If suites turn flaky or tests clash with current design, the team will improve seams/fixtures rather than dropping key tests."

This is a **testable, adjustable hypothesis**, not a mandate that "everyone hits 100% TDD."

## 27. Applying XP Inside Sprint Planning and Definition of Done

### 27.1. Before the Sprint

- PO clarifies user goals and PBI order.
- Developers check whether PBIs have clear examples, slices, and dependencies.
- Identify major test/integration/permission risks.
- Estimate/forecast by team convention if used, covering **all work to hit DoD**, not coding alone.
- Never split "write tests" into a next-Sprint task to keep points tidy.

### 27.2. During the Sprint

- Pick a small PBI and build it **end-to-end**.
- Apply TDD to fitting logic and tests at needed boundaries.
- Run CI frequently and address red builds promptly.
- Pair/review risky areas.
- Refactor after each green loop while tests protect behavior.
- Watch blocked/WIP items; focus on pushing PBIs to Done.
- When new uncertainty surfaces, Developers align scope with the PO within Sprint Goal and DoD bounds.

### 27.3. Illustrative Definition of Done

~~~text
INCREMENT DEFINITION OF DONE — example, not universal standard

- PBI satisfies end-to-end behavior per acceptance criteria.
- Code integrates with current product and passes policy review.
- Appropriate unit/integration/contract tests pass.
- Negative authorization tests pass on sensitive data paths.
- Zero known defects violating mandatory safety standards.
- Data, migrations, retries, and recovery handled per risk.
- CI/mainline stays healthy with this change.
- Necessary operational docs/telemetry updated.
- Does not break prior Increments within supported scope.
~~~

The Scrum Guide defines **Definition of Done as the commitment of the Increment**; organizations may set minimum baselines. XP makes meeting DoD more reliable rather than replacing DoD with slogans like "we always write TDD."

## 28. When Not to Apply an XP Practice Rigidly

Mature engineering judgment may mean **skipping** a practice on certain tasks once trade-offs are understood.

### 28.1. Do Not Force Two-Person Pairing on Every Edit

Fixing a simple text label with CI and review may not warrant pairing. Reserve pairing for **high risk, uncertainty, or knowledge-sharing payoff**.

### 28.2. Do Not Write Full End-to-End Tests Before Understanding Rules

For murky problems, run **example mapping, prototypes, or spikes** first; once behavior is clear, design tests at the right layers. Never lock unconfirmed business guesses into test suites.

### 28.3. Do Not Rewrite All Legacy Code Out of Tech-Debt Fear

Refactor areas actively changing, backed by a safety net and clear goal. Big rewrites inflate risk, delay value, and often recreate old bugs inside a new architecture.

### 28.4. Do Not Speed Up Integration by Deleting Necessary Tests

To speed CI, split suites, fix flaky tests, cache builds, or safely parallelize; **never quietly delete negative authorization tests or mandatory contract checks**.

### 28.5. Do Not Mistake Feature Flags for Release Readiness

An off-switch flag does not prove code is safe or roll back corrupt writes. Releasing still requires guardrails, approvals, and operational readiness.

### 28.6. Do Not Claim XP Replaces Scrum or Kanban Everywhere

One team succeeds with Scrum/Kanban plus select XP practices; another uses a different setup shaped by dependencies, risks, regulatory constraints, or work streams. **Judge by results and contextual fit**, not framework labels.

## 29. End-to-End Scenario: Choosing XP for a Java Assessment Team

An eight-member Scrum Team builds Java quiz features for courses in two-week Sprints. The Product Owner wants learners taking quizzes, viewing scores, and getting feedback over the next four weeks.

### Initial State

- Product Backlog is ordered and Sprint Goals are clear, yet code often misses integration by Sprint end.
- One legacy module scores quizzes, saves attempts, and emits certification events.
- Developers keep branches open for days; merge conflicts erupt at Sprint end.
- Unit tests cover mostly happy paths; integration suite runs manually.
- Every Sprint burns two to three days fixing integration errors.
- Resubmitted quiz requests after timeouts can record two attempts.
- PO/instructors have not finalized whether blank answers deduct points.
- The team plans to launch the whole feature in one big release.

Simply commanding "everyone write TDD" still leaves **idempotency, permissions, and business-rule gaps**. Complementary practices are required.

### 29.1. Analysis and Decisions

| Problem | Prioritized Intervention | Benefit Mechanism |
|---|---|---|
| Unsettled scoring rules. | Example mapping and acceptance criteria with PO/instructors. | Tests verify confirmed rules instead of guesses. |
| Hard-to-change legacy scorer. | Characterization tests, extract scorer, TDD new rules. | Builds safety net and cuts coupling. |
| Long branches, late integration. | CI + small changes/PRs + frequent merges. | Exposes conflicts early. |
| Duplicate submits on retry. | Pairing at idempotency boundaries + integration tests. | Clarifies request identity, transactions, races. |
| Permission risks. | Negative authorization tests + specialist review. | Protects data and DoD. |
| Late learner feedback. | Vertical slices + controlled releases. | Validates value before scaling. |
| Single-person legacy knowledge. | Pair rotation + standards + collective ownership. | Cuts single-point dependency. |

### 29.2. Sprint Goal and Vertical Slices

**Candidate Sprint Goal:**

> "Authorized learners can submit a basic Java quiz, receive accurate scores, and see clear submission status even during network errors."

The first slice covers one question type, confirmed scoring rules, authorization, retry safety, and UI avoiding false success messages. These conditions **must meet DoD**, never treated as optional follow-ups.

Subsequent slices can cover cross-session review, wrong-answer explanations, and certificates once value/risks are clear. No immediate need for leaderboards, AI hints, or email integrations.

### 29.3. An XP Practice Sequence Inside the Sprint

1. **Example mapping:** domain experts and Developers settle scoring, blanks, retries, and retakes.
2. **Pairing:** two Developers ask what makes two requests the same submission.
3. **TDD:** write scoring test, watch it fail, write minimal code, refactor.
4. **Characterization tests:** guard untouched legacy behaviors.
5. **CI:** integrate small edits continuously; run unit/integration/contract checks per risk.
6. **Review:** check permissions, persistence, concurrency, error paths.
7. **DoD:** mark Done only when Increment is usable and meets standards.
8. **Small release:** once ready, open to an authorized learner group and observe.
9. **Inspect/adapt:** feed observations back into Product Backlog and team practices.

### 29.4. Concurrent Request Risk

Unit TDD on `QuizScorer` **will not catch duplicate writes**. Two requests can both read "no attempt yet" and both insert. Design and test against the real contract:

- Identify `requestId`, `learnerId`, `attemptId`, and permissions.
- Enforce idempotency at the right boundary.
- Database unique constraints or equivalent mechanisms.
- Transactions and race-condition handling.
- Consistent responses for valid retries.
- Audit/telemetry leaking zero PII/answer keys.
- Negative tests and concurrency integration tests.

~~~mermaid
sequenceDiagram
    actor Student as Learner
    participant UI as UI
    participant API as Submission API
    participant Auth as Authorization
    participant Store as Attempt Store
    Student->>UI: Click Submit
    UI->>API: Submit with requestId
    API->>Auth: Verify permissions and attempt state
    Auth-->>API: Check result
    API->>Store: Persist via idempotency/transaction
    Store-->>API: Result or safe error
    API-->>UI: Return true status
    Note over UI,API: Retry with same requestId per consistent contract
~~~

This diagram **does not replace real transactional architecture**. Isolation levels, constraints, retry policies, and failures must be chosen and tested against the real database and system.

### 29.5. Evaluation After Two Sprints

Ask more than "how many points were added?":

- Do scoring and duplicate-submit bugs still occur?
- Did review and integration times drop?
- When rules change, do Developers trust the safety net?
- Is CI less flaky?
- Are Increments meeting DoD more reliably?
- Are learners submitting and understanding scores better?
- Is the team working sustainably with less rework?

If flow speeds up while permission bugs rise, the improvement cannot be called successful.

## 30. Workshop: Selecting XP Practices Grounded in Evidence

A short workshop moves a team from debating "Scrum or XP?" to running an evaluable experiment.

### Step 1 — Gather Real Impediments

Each person brings one recent example: blocked PBI, stalled PR, incident, red build, regression bug, or late business feedback, linked from authoritative tools.

### Step 2 — Trace Testable Causes

Example:

> Submission bug hit production → tests covered happy path only → acceptance criteria omitted retries → retake rules unconfirmed → bring domain owner and examples before adding more tests.

Never jump to "Developers were careless" without evidence.

### Step 3 — Match Practices

- **TDD** when small rules break frequently.
- **CI/short branches** when merges and tests happen late.
- **Refactoring/characterization** when legacy resists edits.
- **Pairing/ensemble** when knowledge is siloed or risk is high.
- **Customer collaboration/example mapping** when domain understanding diverges.
- **Small releases** when user feedback lags.
- **Sustainable pace/WIP control** when busyness yields heavy rework.

### Step 4 — Pick a Trial Slice

Test on one "Quiz Submission" feature over two Sprints rather than overhauling company-wide processes. Scope must be representative enough to observe quality.

### Step 5 — Set Baseline and Guardrails

Baseline: cycle time, review wait, flaky tests, escaped defects, time to learner feedback. Guardrails: DoD, permissions, zero wrong scores, no sustained overtime.

### Step 6 — Owner, Checkpoint, and Decision

Name who supports TDD/CI, who clarifies business rules, who tracks metrics, when to evaluate, and keep/adjust/stop rules. Never end with a slogan like "let's write cleaner code."

## 31. Experiment Card Template for Adding XP

~~~text
EXPERIMENT: TDD + CI for Quiz Submission Flow

PROBLEM:
  Scoring bugs and duplicate requests;
  rework surfaced at Sprint end.

HYPOTHESIS:
  If we clarify acceptance examples, TDD pure rules,
  and run CI integration checks pre-merge, bugs surface earlier.

SCOPE:
  One Java quiz-submission slice, two Sprints.
  No forced overhaul across all legacy code yet.

PRACTICES:
  - Red–Green–Refactor for scoring rules.
  - Characterization tests for touched legacy paths.
  - Appropriate CI/contract/negative tests.
  - Pairing at concurrency and permission boundaries.
  - Small PRs and continuous reviews.

BASELINE:
  Cycle time, review wait, escaped defects,
  flakiness, and red-build recovery time.

GUARDRAILS:
  Definition of Done and learner data/permissions.
  Never skip mandatory checks; no sustained overtime.

OWNERS:
  Developers operate CI/tests.
  PO clarifies goals/acceptance criteria.
  Authorized owners decide applicable constraints.

CHECKPOINT:
  Inspect each Sprint; evaluate after two Sprints.

DECISION:
  Keep / adjust / expand / stop, backed by evidence.
~~~

This card aids experimentation; **it is not a mandatory Scrum or XP artifact**. If details live in the primary backlog or decision log, link instead of duplicating.

## 32. Common Anti-Patterns

| Anti-Pattern | Consequence | Replacement |
|---|---|---|
| **Mandate 100% TDD on every line.** | Chases ratios over feedback quality. | Pick testable behaviors/risks; practice real loops. |
| **Write tests after code and call it TDD.** | Loses Red–Green–Refactor loop. | Trial on a new rule with tests failing rightly first. |
| **Unit tests substitute for integration.** | Misses transactions, APIs, permissions, concurrency. | Layer tests to match protected properties. |
| **Coverage as personal KPI.** | Weak assertions or gaming coverage. | Watch escaped defects, negative tests, safety nets. |
| **Pairing turns into watching juniors.** | One watches passively; little sharing. | Rotate roles; solve together. |
| **Pair on every single ticket.** | Wastes capacity or causes burnout. | Pick by risk and payoff. |
| **Collective ownership drops reviews.** | Anyone edits without boundary/contract care. | Keep standards, tests, and proper reviews. |
| **Refactor means rewrite entire system.** | Huge risk/waste before getting feedback. | Small-slice refactoring with characterization tests. |
| **CI runs formatters only.** | Rules/APIs/permissions still break. | Add checks matching real risks. |
| **Merge on red builds.** | CI stops protecting mainline. | Clear owner and fix/revert agreements. |
| **Delete flaky tests without a plan.** | Loses critical controls. | Fix root causes or put interim controls in place. |
| **Sprint-long branches.** | Conflicts surface late. | Small edits, frequent integration. |
| **Rank by PR/commit counts.** | Encourages fake micro-splitting. | Measure system flow and quality/outcomes. |
| **Simple design means zero structure.** | Code turns messier on edits. | Minimalism with clear boundaries and tests. |
| **Drop QA/security for small releases.** | Ships bugs and risks to users. | Keep DoD; cut scope, never safety. |
| **Auto-deploy means no release rights.** | Confuses engineering capability with authority. | Separate CI/CD, deploy, and release. |
| **XP used to force rising velocity.** | Points inflate while quality erodes. | Forecast honestly; track value/quality. |
| **Force pairing after hours.** | Breaks sustainable pace. | Use overlapping hours and async reviews. |
| **Skip PO because tests pass.** | Wrong-rule tests still pass green. | Example mapping and domain feedback. |
| **No baseline/checkpoint.** | Impossible to know if changes helped or hurt. | Trial small, observe, and adapt. |

## 33. Practice Exercise: Combining Scrum and XP When Bugs Rise

A team of six Developers, one Product Owner, and one Scrum Master builds Java learning features in two-week Sprints with a shared DoD.

**Scenario data:**

1. Sprint Goal is clear, yet PBIs miss DoD due to Sprint-end integration.
2. Code branches stay open 8–12 days; merges clash at Sprint end.
3. CI takes 45 minutes; ~20% of runs require reruns from flaky tests.
4. An 1,800-line legacy class scores quizzes, saves progress, and emits certificates.
5. Learners sometimes resubmit after timeouts; databases record two results.
6. Acceptance criteria "submit succeeds" omits network errors/retries.
7. Unit coverage is 82%, lacking negative tests for viewing others' scores.
8. Only one Developer understands certificate issuance.
9. Code reviews wait two days because reviewers carry too much WIP.
10. PO wants to test wrong-answer explanations for one class of learners.
11. Management demands raising velocity from 25 to 40 points/Sprint as a KPI.
12. Two Developers in distant time zones cannot pair daily for long blocks.
13. Basic submission must launch before term start; dashboard/email obligation unclear.
14. Someone proposes turning off permission checks to cut CI to 20 minutes.
15. Team has two Sprints to trial improvements without halting delivery.
16. A build deployed to production with flag OFF; reports claim "released."

### Tasks

1. Pick **three top-priority problems** and explain their impact.
2. Pick **2–4 XP practices** complementing Scrum and their mechanisms.
3. Write a Sprint Goal framed around **learner outcomes**.
4. Split into **2–3 usable vertical slices**.
5. Allocate checks across **unit TDD, integration/contract, and security tests**.
6. Describe a Red–Green–Refactor loop for one scoring rule.
7. Propose incremental legacy refactoring without halting delivery.
8. Improve CI and long branches without dropping mandatory checks.
9. Design reviews/pairing fitting two time zones.
10. Explain why 82% coverage does not prove quality.
11. Identify retry idempotency risks and how to test them.
12. Distinguish Done, Deployed, and Released.
13. Respond to the 40-point velocity demand while supporting forecasts.
14. Choose two flow metrics, two guardrails, one outcome, and a qualitative channel.
15. Draft a two-Sprint experiment card with checkpoints and adjustment rules.
16. If cycle time rises while escaped defects fall, how should that be interpreted?

## 34. Reference Guidance

### 34.1. Priorities and Practices

| Problem | Selected Practice | Mechanism |
|---|---|---|
| **Duplicate submits and missing permission checks.** | Acceptance examples, negative tests, pairing on concurrency/permissions. | Catches critical data risks; upholds DoD. |
| **Hard-to-change legacy, untested rules.** | Characterization tests, extract one seam, TDD new rules. | Builds safety net while shipping Increments. |
| **Late integration, flaky CI, stalled reviews.** | Reliable CI, short branches/PRs, continuous reviews/WIP limits. | Shortens feedback latency. |

Pair rotation/collective ownership can also cut bus factor, weighing capacity and time-zone cost.

### 34.2. Sprint Goal and Vertical Slices

**Sprint Goal:**

> "Authorized learners can submit basic Java quizzes and see accurate results, with zero duplicate writes on retry and zero false success alerts."

Candidate slices:

- **I1:** submit a multiple-choice quiz and see accurate scores; permissions/retries/errors/DoD complete.
- **I2:** review saved results across sessions, protecting data.
- **I3:** explain one incorrect question type once PO/instructors clarify value.

Do not split database, API, UI, and QA into four fake Increments lacking end-to-end behavior.

### 34.3. Testing Layers

- **TDD unit:** right/wrong/blank scoring, pure state transitions.
- **Integration:** submit requests, transactions, duplicates, unique constraints, concurrency.
- **Contract:** API status/body on success, timeout, resubmission.
- **Security:** negative authorization tests on `learnerId`/`attemptId`, preventing score/log leaks.
- **Usability:** observe learners understanding submitted vs. unconfirmed states.

**Red:** test with three questions and two correct returns 2; verify failure reason. **Green:** write minimal scorer passing test. **Refactor:** clarify names/boundaries while tests stay green. Repeat loops for blanks and confirmed rules.

### 34.4. Legacy, CI, and Time Zones

- Write characterization tests on old paths before refactoring.
- Move scoring logic into a testable component in small steps.
- Never rewrite an 1,800-line class all at once.
- Fix flaky tests via root cause and policy rather than silently dropping permission checks.
- Small PRs, frequent builds/contract tests, prompt red-mainline fixes.
- Pair during overlapping hours for risky areas; run async reviews with crisp descriptions/CI/tests.
- Protect sustainable pace; avoid forcing overtime.

### 34.5. Metrics, Statuses, and KPIs

- **Done:** Increment meets DoD.
- **Deployed:** build resides on environment.
- **Released:** feature enabled for authorized cohort; flag OFF means not Released.

Story-point velocity is an internal scale, not a direct measure of productivity or value. **Same-team** history can inform conditional forecasts, yet **never mandate raising points to 40**. For real deadlines, negotiate scope and value order; never lower DoD.

- **Flow:** cycle time Started → Done, review blocked time.
- **Guardrails:** zero policy-violating duplicates, zero unauthorized score reads.
- **Outcome:** rate of learners submitting and understanding results in a well-defined trial flow.
- **Qualitative:** observe learners submitting under flaky networks and ask how they interpret notices.

**Experiment:** for two Sprints, trial TDD scoring rules, stable CI, and idempotency pairing, measuring before–after and checking each Sprint. If cycle time rises while escaped defects fall, assess **bug severity, PBI type, long-term drag, capacity, and user feedback**, never judging from one metric alone.

## 35. Knowledge Self-Check

**Q1.** Why might Scrum or Kanban need XP practices as supplements?

**A:** Coordination frameworks guide goals and flow without prescribing test, refactoring, CI, or pairing techniques; XP supplies practices for quality Increments and safe change.

**Q2.** Does XP require teams to adopt every practice immediately?

**A:** That is rarely wise. Choose practices targeting real risks/bottlenecks, test small, measure, and adjust, while understanding how practices reinforce one another.

**Q3.** What is Red–Green–Refactor?

**A:** Write a test for new behavior and watch it fail for the right reason, write minimal code to pass, then improve structure without changing behavior.

**Q4.** Do passing `QuizScorer` unit tests prove the whole flow is safe?

**A:** No. Permissions, contracts, databases, transactions, concurrency, retries, and DoD quality still remain.

**Q5.** Do characterization tests mean legacy behavior is correct?

**A:** No. They pin current behavior as a safety net. Old bugs still need deliberate fixes once business owners confirm.

**Q6.** May refactoring change a learner's score?

**A:** Not by definition of refactoring. Changing rules is a behavior change requiring separate acceptance criteria/tests.

**Q7.** Does simple design mean skipping structure, tests, or permissions?

**A:** No. It means just-enough design that stays understandable/changeable while keeping essential boundaries and standards.

**Q8.** Does Continuous Integration mean auto-releasing every commit?

**A:** No. CI means frequent integration and checks; Delivery/Deployment and release have distinct conditions.

**Q9.** Must pair programming apply to every PBI?

**A:** No. Prioritize high-risk, uncertain, review-bottlenecked, or knowledge-silo areas, accounting for capacity and time zones.

**Q10.** Does collective code ownership eliminate permissions and reviews?

**A:** No. Standards, tests, reviews, and practical access limits remain necessary.

**Q11.** Does 100% coverage guarantee zero bugs?

**A:** No. Coverage ignores assertion strength, data, permissions, concurrency, or user needs if those go untested.

**Q12.** Why do flaky tests erode CI value?

**A:** Developers stop trusting signals, rerun blindly, and miss real defects. Fix root causes or apply transparent interim controls.

**Q13.** Can a small release waive DoD because the cohort is small?

**A:** No. Shrink scope or cohort within safe bounds without dropping mandatory controls.

**Q14.** Is velocity a good KPI for XP success?

**A:** No. It relies on internal point scales and does not directly measure quality or value. Watch flow, escaped defects, CI health, and outcomes.

**Q15.** When does example mapping matter more than writing more tests?

**A:** When rules are unclear or stakeholders disagree; tests lock in wrong assumptions unless clarified first.

**Q16.** Why does XP engineering still need user feedback?

**A:** Bug-free code can still build something nobody wants. Small Increments and user reviews guide what to build next.

## 36. Checklist for Adding XP Responsibly

### Before Choosing

- [ ] Real quality/changeability pain points identified.
- [ ] Evidence gathered from PBIs, CI, incidents, flow, and feedback.
- [ ] Technical, business, dependency, and coordination causes separated.
- [ ] No practice chosen merely for trendy names.
- [ ] Quality goals and constraints clarified.

### During Development

- [ ] TDD applied to testable behaviors and clear rules.
- [ ] Acceptance/integration/contract/security tests guard critical boundaries.
- [ ] Refactoring backed by a safety net and clear structural aim.
- [ ] Simple design avoids over-engineering and under-protection.
- [ ] CI runs frequently, reliably, with red-build agreements.
- [ ] PRs/branches stay small to prevent Sprint-end merge pain.
- [ ] Pairing/ensemble chosen by risk and payoff.
- [ ] Collective ownership includes coding standards, reviews, and proper access limits.
- [ ] Sustainable pace respected.

### When Delivering Increments

- [ ] PBIs form valuable vertical slices, not layer-only tasks.
- [ ] Acceptance criteria cover success/error/permission/retry appropriately.
- [ ] DoD preserved; never call "90% coded" Done.
- [ ] New changes stay compatible with prior Done Increments.
- [ ] Done, Deployed, and Released remain distinct.
- [ ] Releases respect cohort, authority, and safety rules.
- [ ] Real user feedback loops back into the Product Backlog.

### During Evaluation

- [ ] Baseline and checkpoint established.
- [ ] Flow, quality, and outcomes measured together.
- [ ] Coverage/test flakiness read in context.
- [ ] Never rank individuals by commits, PRs, points, or hours online.
- [ ] Side effects on WIP, CI time, fatigue, and dependencies checked.
- [ ] Keep, adjust, expand, or stop decision made.
- [ ] Improvements help ship software safely and change faster.

This checklist aids **decision-making**, not an administrative gate for every small edit.

## 37. Summary: XP Lowers the Cost of Change

- **XP adds quality software-crafting practices** to Scrum, Kanban, and Agile coordination models.
- **Pick from real symptoms:** regressions, rigid code, late integration, stalled reviews, siloed knowledge, or slow value feedback.
- **TDD Red–Green–Refactor** provides small feedback loops, behavior clarity, and continuous design improvement.
- **Acceptance tests and example mapping** keep tests anchored to real business rules.
- **Refactoring and simple design** keep code changeable without building speculative architecture.
- **CI, small PRs, and frequent integration** surface bugs early; pipelines must stay reliable and red builds owned.
- **Pairing, ensemble, and collective ownership** strengthen quality and knowledge sharing alongside proper permissions and sustainable pace.
- **Legacy code needs incremental safety nets:** characterization tests, seams, small refactorings, TDD for new behaviors.
- **DoD, permissions, data, and compatibility are guardrails**, never deferred to boost velocity.
- **Small releases connect engineering to user feedback**; Done, Deployed, and Released are not identical.
- **Never impose XP by rigid decree**; run an experiment with baseline, checkpoints, and clear decisions.
- **Measure flow, quality, and value together**, without treating coverage, commits, or story points as ends in themselves.

When considering XP, ask: **"Which practice helps the team catch mistakes earlier, change code more safely, and get a slice of real value to users while protecting quality standards?"** Answering through **a small, evidence-backed experiment with clear review points** is how Agile and XP combine to keep software both reliable and responsive to new feedback.

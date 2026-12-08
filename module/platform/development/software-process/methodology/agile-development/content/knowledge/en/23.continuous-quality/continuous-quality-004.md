# Organizing Multi-Level Testing With Fitting Feedback Loops

> **Key idea:** Continuous quality in Agile is never achieved by waiting until Sprint end to run one massive test suite. An effective strategy combines **multiple test levels**, chooses **the closest level providing sufficient evidence** for each risk, and places feedback at **a moment when recipients can fix mistakes at reasonable cost**. Unit tests, component tests, contract tests, integration tests, end-to-end tests, exploratory testing, and production observation must **complement one another**, not duplicate the exact same scenario across every layer.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **multi-level testing** and **short feedback loops** together produce reliable Increments, rather than merely increasing test counts.
2. Distinguish **static checks, unit, component, contract, integration, end-to-end, exploratory testing**, and quality-attribute checks like security, performance, and accessibility.
3. Choose test levels based on **risk, boundaries observed, speed, stability, diagnosability, and maintenance cost**.
4. Design feedback loops from **pre-coding → Developer workstation → pull request/CI → integration → release → real usage**, with clear quality policies at every point.
5. Use **TDD, BDD, ATDD, Definition of Done, and acceptance criteria** in their proper roles, avoiding confusion between development practices and test levels.
6. Identify and fix **flaky tests, overly slow suites, unrepresentative environments, unstable test data, duplication, and tests coupled to implementation details**.
7. Craft a test strategy for a software flow spanning API, database, UI, and external service dependencies.
8. Evaluate effectiveness via **quality signals, feedback speed, workflow, and user outcomes**, without turning coverage or test counts into ends in themselves.

## 2. Introduction: Why "Leave All Testing to Sprint End" Is Dangerous

A Scrum Team builds an online learning platform. The Product Owner prioritizes a feature helping learners save progress so they can resume lessons after switching devices or experiencing network drops.

The team implements:

- Frontend showing a saved confirmation message.
- API receiving progress-update requests.
- Database storing lesson position.
- Identity service checking access permissions.

Each Developer tests their piece manually. Only at Sprint end do they test from UI down to the database. Then they discover:

- The API accepts payload yet the UI reports success **before** storage confirmation.
- Dropped responses leave learners unsure whether progress saved.
- Unauthorized users can read another person's progress in an edge case.
- A schema change broke an existing flow.

Bugs span multiple layers. Fixing them forces revisiting business decisions, UI code, API contracts, storage logic, and environment config. Root-cause diagnosis drags on because changes accumulated over many days.

**Not every defect can be stopped right at the unit test level.** Yet when a team places fitting checks at critical boundaries and runs them early enough, many problems never wait until Sprint end to surface.

> The strategy design question is not "How do we add the most tests?", but **"Which risks must we learn about early at which layer, who needs the results, and what action follows when a check fails?"**

## 3. A Mental Model: Risk – Test Level – Feedback Timing

### 3.1. Three Axes to Consider Together

| Axis | Main Question | Example |
|---|---|---|
| **Risk / behavior** | What failure hurts user value or harms the organization? | False save confirmation, unauthorized data read |
| **Test level** | Which boundaries must be crossed for trustworthy evidence? | Function, service, API–database, whole journey |
| **Feedback loop** | When are results needed to fix before defects spread? | While coding, in CI, pre-release, post-rollout |

These three axes **do not collapse into one**. A contract test can run locally and in CI. An E2E test can run pre-release in the pipeline and post-deploy in a suitable environment. A unit test can be written via TDD or added after fixing a regression bug.

### 3.2. Multi-Layer Feedback Model

~~~mermaid
flowchart TD
    P["Product Goal and user problem"] --> D["Business examples / acceptance criteria"]
    D --> U["Fast feedback: static checks, unit/component"]
    U --> C["Boundary feedback: contract, integration"]
    C --> E["Journey feedback: selective E2E, exploratory"]
    E --> Q{"Meets Definition of Done and release criteria?"}
    Q -->|"No"| F["Clarify bug, fix at source, re-run checks"]
    F --> U
    Q -->|"Yes"| I["Integrated Increment, controlled release"]
    I --> O["Production observation and user feedback"]
    O --> P
~~~

The diagram does not imply every change travels one rigid straight line. In practice, when an E2E test catches a bug, the team should **push a check down to a smaller level if possible** for faster, steadier detection next time.

### 3.3. The Goal of Multiple Layers Is Not "Testing the Same Thing Over and Over"

Consider one rule: **never report "Saved" unless the backend confirmed storage**:

- **Unit:** does a service's status-mapping decision behave right on failure?
- **Contract:** do UI and backend agree on the meaning of API response codes/fields?
- **Integration:** do real database write failures propagate accurately to the API?
- **E2E:** does the learner actually see the appropriate status in the UI?
- **Production observation:** under real networks and devices, do false messages or lost progress occur?

These questions **relate yet differ**. Intentional overlap on high-risk journeys can help; cloning hundreds of UI scenarios just to check simple logic branches makes suites slow and brittle.

## 4. Map of Testing Levels

### 4.1. Key Distinctions Table

| Level / Type | Boundary Tested | Primary Risks Caught | Typical Speed | What It Cannot Prove Alone |
|---|---|---|---|---|
| **Static checks** | Code/types/config without full app execution | Type errors, style violations, certain bug patterns and risky configs | Usually fast | Real runtime behavior and business value |
| **Unit test** | Small rule inside one code unit; dependencies may use test doubles | Conditionals, math, state transitions | Usually very fast | Contracts across services and real environments |
| **Component/service test** | One component or service via its public interface | Service-level behavior, internal collaboration | Fast to moderate | Whole system or real external systems |
| **Contract test** | Expectations between interface/API provider and consumer | Schema, type, field, or communication rule drift | Fast to moderate depending on setup | Full end-to-end business success |
| **Integration test** | Two or more real parts interacting: API–DB, service–queue, adapter–dependency | Connection, mapping, transaction, config, data bugs | Moderate to slower | Complete end-user journey |
| **End-to-end (E2E)** | Critical journey across multiple components, often from UI | Wiring gaps from user view, navigation, real error handling | Typically slower and more environment-sensitive | Every logic branch, device, and outcome |
| **Exploratory test** | Tester actively explores and adapts experiments | Strange edge cases, misunderstandings, friction, off-script behavior | Depends on scope | Repeatable automated regression later |
| **Quality attribute checks** | Security, performance, resilience, accessibility at fitting layers | Non-functional or cross-cutting risks | Varies widely | No single tool covers everything |
| **Production observation** | Telemetry, logs, metrics, traces, user feedback | Deviations under real usage, load, and data | Continuous or periodic | Never replaces pre-release protection |

Speed is a tendency, **not a fixed law**: a small integration test on a temporary DB can outrun a heavily mocked unit test; an E2E test can run steadily when environments are tightly managed.

### 4.2. Static Checks: Catching Bugs Before Running

Examples:

- **Compilation / type checking** catches bad interface calls or mismatched types.
- **Formatters / linters** keep style consistent and flag suspicious patterns.
- **Static analysis** spots certain security or quality flaws.
- **Dependency / secret scanning** catches vulnerable libraries or secrets accidentally committed to the repository.

**Limits:** green type checks do not ensure learners' progress saves accurately; secret scanning does not replace security strategy or authorization testing. Respond proportionally to finding severity instead of ignoring recurring alerts.

### 4.3. Unit Tests: Fast Feedback on Small Rules

A good unit test should:

- Express inputs and expected outcomes clearly.
- Run fast enough for Developers to run continuously.
- Avoid real wall-clock time, test ordering, network, or real databases unless needed.
- Focus on **preserved behavior**, without locking down internal implementation steps.
- Point relatively quickly to the root cause when failing.

Example: when the repository reports storage failure, the status mapper must return **FAILED**, never **CONFIRMED**.

Not every class needs a 1:1 test file. Coverage should track **risk and behavior**, not source folder structure.

### 4.4. Component Tests: Checking One Component's Behavior

A component test can instantiate a service with its internal collaborators, swap external adapters for controlled test doubles, and invoke its **public interface** to verify behavior.

Example: calling an endpoint on a backend component backed by a controlled fake store, verifying response and validation. It covers more interactions than a unit test while staying fast without booting the entire platform.

**Note:** teams do not always name unit/component/service tests identically. Explicitly document **what is real, what is a test double, and which boundary is verified** rather than arguing labels.

### 4.5. Contract Tests: Preserving Agreements Between Parties

When UI and API or two services evolve independently, defects can hide between them. For instance, UI treats **status = SAVED** as durably persisted, whereas API uses it to mean **request received**.

Contract tests can verify:

- Request/response structure and data types.
- Required fields, allowable values, and versioning rules.
- Semantics of critical error states.
- Compatibility between provider and consumer within agreed scope.

Teams can use **schema-based** or **consumer-driven contract testing** where appropriate. A verified contract **does not guarantee full business correctness**: both sides can honor the schema yet save wrong progress due to internal rule flaws.

### 4.6. Integration Tests: Verifying Real Parts Working Together

Examples:

- Real backend hits a test database to write/read progress.
- Service publishes an event to a message broker and consumer handles it properly.
- API interacts with identity service in a test environment.
- Database migrations remain compatible with essential queries.

Integration tests are vital for **transactions, serialization, configuration, permissions, and dependency error handling**. However, sharing test accounts without cleanup quickly makes suites hard to run and unstable.

For higher reliability, prefer isolated data, isolated environments, controlled cleanup, pinned dependency versions, and reproducible outcomes.

### 4.7. End-to-End: Testing Few Journeys That Truly Matter

E2E tests typically answer questions like:

- Can a learner log in, open a lesson, save progress, and reopen it?
- Do failure messages display accurately when the API returns errors?
- Are backend features left unwired from the UI caught?

**Never create an E2E test for every small calculation.** Use unit/component tests for rich rule permutations; reserve E2E for high-value journeys or wiring risks lower layers struggle to prove.

E2E tests need not hit **every** external system; unstable third parties can be stubbed under a faithful contract in some runs, paired with dedicated integration/contract tests against real dependencies.

## 5. Concrete Example: One Rule, Multiple Feedback Levels

### 5.1. Business Rule to Protect

> "The application reports progress as saved only upon valid save confirmation; when failed or outcome is undetermined, never display a false success confirmation."

Before writing tests, the team clarifies:

1. What counts as **valid confirmation**?
2. Which states can occur: **CONFIRMED, FAILED, UNKNOWN**?
3. On timeout, may it retry? If so, how are idempotency and reconciliation handled?
4. What does the learner see, and which actions remain available?
5. Which policies fall within the current slice's scope?

Implementing ad-hoc retries before confirming these rules risks data loss or duplicate writes.

### 5.2. Illustrative Java/JUnit 5 Unit Tests

Design a class translating technical outcomes into business statuses. The snippet below is a **standalone rule example**, not a real persistence API.

~~~java
enum RepositoryOutcome {
    STORED, REJECTED, NO_RELIABLE_RESPONSE
}

enum SaveStatus {
    CONFIRMED, FAILED, UNKNOWN
}

final class SaveStatusMapper {
    SaveStatus map(RepositoryOutcome outcome) {
        return switch (outcome) {
            case STORED -> SaveStatus.CONFIRMED;
            case REJECTED -> SaveStatus.FAILED;
            case NO_RELIABLE_RESPONSE -> SaveStatus.UNKNOWN;
        };
    }
}
~~~

Some unit tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class SaveStatusMapperTest {
    private final SaveStatusMapper mapper = new SaveStatusMapper();

    @Test
    void confirmsOnlyAfterStoredOutcome() {
        assertEquals(
            SaveStatus.CONFIRMED,
            mapper.map(RepositoryOutcome.STORED)
        );
    }

    @Test
    void failureMustNotLookLikeSuccess() {
        assertEquals(
            SaveStatus.FAILED,
            mapper.map(RepositoryOutcome.REJECTED)
        );
    }

    @Test
    void missingResponseIsNotConfirmed() {
        assertEquals(
            SaveStatus.UNKNOWN,
            mapper.map(RepositoryOutcome.NO_RELIABLE_RESPONSE)
        );
    }
}
~~~

This snippet uses **modern Java switch expressions**. For older Java versions, adjust syntax accordingly. No real storage implementation is present here; thus these tests prove **only the three-state mapping**, not database durability or accurate UI display.

### 5.3. Contract Test at the UI–API Boundary

An **illustrative contract example, not a mandatory HTTP standard**:

~~~json
{
  "saveStatus": "UNKNOWN",
  "messageCode": "SAVE_RESULT_UNAVAILABLE",
  "progressVersion": null
}
~~~

Contract test questions:

- When the API lacks confirmation proof, is **saveStatus** allowed to be **CONFIRMED**? **No**, per this rule.
- Does the UI handle **UNKNOWN** without showing a false success toast?
- Are required fields consistent with the API version and active consumers?
- If a new status is added, does the consumer fail safely rather than assuming success?

Contract tests must protect **shared semantic meaning**, not merely valid string schemas.

### 5.4. Integration Test With Real Storage in Test Environment

An integration case:

~~~text
Given:
  Create an authorized test learner with initial progress at minute 3.

When:
  Send a save request for minute 5 through the real API backed by a test database.

Then:
  API reports CONFIRMED only after data meets confirmation criteria.
  Reading progress back returns minute 5 per product rules.

And:
  Under a deliberately induced write error in the test environment,
  API never reports CONFIRMED.

Cleanup:
  Delete test data or roll back transaction per environment mechanism.
~~~

This verifies **API–database coordination**, though not yet whether learners see the right message in the UI.

### 5.5. Acceptance/E2E Test for a Critical Journey

~~~gherkin
Feature: Save and resume learning progress

  Scenario: Learner saves successfully and resumes lesson
    Given learner has access to lesson "Basic Java"
    And the lesson currently has progress at minute 3
    When learner continues to minute 5
    And the system confirms progress saved
    Then learner sees status "Saved"
    And reopening the lesson restores progress per product rules

  Scenario: Save failure never shows success notification
    Given learner has unconfirmed progress
    When learner triggers save
    And the storage service returns an error
    Then UI does not announce "Saved"
    And learner sees appropriate status and recovery guidance
~~~

Gherkin steps use English keywords; automating them requires **step definitions**, test data setup, and an environment—the feature file itself **is not an executed test**.

### 5.6. Which Bug Belongs at Which Level?

| Hypothetical Bug | Level Enabling Earliest Detection | Why? |
|---|---|---|
| Mapping **REJECTED** to **CONFIRMED** | Unit | Small mapping logic defect |
| Backend renames field **saveStatus** | Contract | Consumer relies on API structure |
| DB write fails due to bad migration | Integration | Requires real schema and query interaction |
| UI always pops green toast despite API FAILED | UI component or selective E2E | Needs state-to-display wiring check |
| Learners misunderstand UNKNOWN state | Exploratory/UX test | Comprehension and experience issue |
| Bug only triggers on specific device/network | Targeted device checks and real observation | Needs matching conditions |

**Optimization mindset:** when an E2E test uncovers a mapping logic bug, add a unit test at the small layer for fast, steady feedback next time; keep enough E2E tests to protect the user journey.

## 6. Organizing Feedback Loops by Timing

### 6.1. From Understanding Requirements to User Operation

| Timing | Priority Feedback Type | Who Reacts | Possible Decisions |
|---|---|---|---|
| **Discovery / refinement** | Business examples, counter-examples, acceptance criteria, risks | Product Owner, Developers, Tester, specialists | Confirm scope, split PBIs, clarify unknowns |
| **Coding on Developer machine** | Types/lint, fast unit/component tests, TDD | Developer and pair partner | Fix logic/design immediately |
| **Pull request / CI** | Build, static checks, unit/component, key contract/integration, review | Developers and stakeholders | Block or revise subpar changes |
| **Integration on shared branch** | Cross-service contracts, data integration, smoke, regression checks | Scrum Team / relevant engineers | Restore trustworthy integration state |
| **Pre-release** | Critical E2E, risk-based security/performance/operational readiness | Developers, operations, authorities as needed | Release, narrow scope, or delay |
| **Post-release** | Logs/metrics/traces, synthetic checks, user feedback, outcomes | Scrum Team, operations, Product Owner | Respond, roll back, update Product Backlog |

No rule dictates **each test suite runs at only one point**. Key checks often run repeatedly across points; exact policy depends on cost and harm if bugs reach users.

### 6.2. Closer Feedback to Source Means Easier Fixes

A bad conditional caught during unit testing is usually far simpler to diagnose than the same flaw surfacing in a browser E2E test three weeks later. Yet shortening feedback **does not mean stuffing all testing into unit level**.

The aim is finding **the earliest point with enough evidence**:

- Type or format error → compiler/static checks.
- Local rule/calculation error → unit test.
- API contract drift → contract test.
- DB/queue coordination error → integration test.
- End-to-end journey flaw → E2E/exploratory.
- Real load and data anomalies → performance/resilience tests and observation.

### 6.3. Fast Feedback Must Stay Trustworthy

A pipeline finishing in two minutes that frequently gives **false greens** is unhelpful. A thorough suite taking three hours per commit risks being bypassed.

When structuring feedback loops, balance:

1. **Detection power:** which critical errors become visible?
2. **Latency:** how long is the wait?
3. **Stability:** do tests fail due to factors unrelated to code?
4. **Diagnosability:** do failures pinpoint rules or flash vague reds?
5. **Maintenance cost:** do tests break from harmless internal refactoring?
6. **Unrun risk:** are mandatory criteria being delayed dangerously?

Thus fast tests and deep tests **complement each other**, rather than simply ranking "faster is always better."

## 7. Building a Multi-Tier Test Pipeline

### 7.1. Example Risk-Aligned Pipeline

~~~yaml
# Illustrative YAML pseudocode, not tied to a specific CI provider.
on_local_change:
  - compile
  - static_checks
  - fast_unit_and_component_tests

on_pull_request:
  - compile_and_static_analysis
  - unit_and_component_tests
  - critical_contract_tests
  - selected_integration_tests
  - review_and_security_checks_as_required

on_mainline:
  - integration_and_database_migration_tests
  - smoke_tests_of_integrated_build
  - regression_checks_appropriate_to_risk

before_release:
  - critical_user_journey_e2e_tests
  - access_control_and_security_validation
  - performance_or_resilience_checks_when_required
  - operational_readiness_and_release_criteria

after_release:
  - deployment_smoke_checks
  - telemetry_and_error_monitoring
  - feedback_and_outcome_review
  - rollback_or_mitigation_when_thresholds_require
~~~

This is an **organizational illustration**, not a mandatory tool list or duration schedule. Critical security controls should never run "only when convenient"; if mandatory before merge or release, the pipeline must reflect that.

### 7.2. Fast-Path and Deep-Path Strategies

The **fast path** can cover compilation, linting, unit tests, and essential component/contract tests, giving frequent feedback while Developers write code.

The **deep path** can cover heavier integration tests, selective E2E regression, performance, and resilience checks—running at points matching cost and risk, yet **before risky actions are allowed** when mandatory.

Scheduled runs expand coverage but **never replace mandatory gates**. Discovering a severe payment flaw the next morning after release fails product safety needs.

### 7.3. Caution With "Change-Based Test Selection"

A CSS color tweak may not need a full load test each time. Yet impact-analysis heuristics can miss indirect coupling. Therefore:

- Maintain a **core test suite** running on every significant change.
- When using **test impact analysis**, keep selection rules transparent and periodically validated.
- Changes touching permissions, payments, data, or schemas usually need deeper verification.
- Still run broad regression suites on a sensible cadence to catch selection blind spots.

Never shave a few CI minutes by silently dropping needed quality signals.

### 7.4. Distinguishing Build, Merge, Release, and Rollout

- **Build succeeded:** code compiled/packaged under configured conditions.
- **Tests passed:** executed checks succeeded under specified conditions.
- **Merge/integrate:** change joined shared codebase/system.
- **Increment meets DoD:** integrated product slice meets Scrum Team/product quality standards.
- **Release/deploy:** change pushed to an environment or users per process.
- **Rollout:** proportion of users with the change activated, adjustable dynamically.
- **Outcome achieved:** evidence users/product actually moved closer to goals.

Never conflate these terms. **Green CI does not automatically prove DoD** if critical checks live outside the pipeline.

## 8. Quality Attributes Require Multi-Level Verification

A product can be **functionally correct** yet insecure, slow, inaccessible, or fragile under failure. Multi-level strategy therefore extends beyond happy-path unit–integration–E2E.

### 8.1. Security and Access Control

For a learning platform, security checks may span:

- **Static/dependency/secret checks:** catch suspicious configs or dependencies early.
- **Unit/component:** verify authorization rules inside key components.
- **API/integration:** verify learner A cannot read or alter learner B's progress without permission.
- **Risk-based security testing:** verify sessions, access limits, configs, and data flows in appropriate environments.
- **Production:** monitor unusual access with minimal data; restrict log access per policy.

No automated test guarantees "absolute security." Checks must align with **threat models, protected data, and compliance mandates**; high-risk changes may require specialist or authority sign-off.

### 8.2. Performance and Load Capacity

A unit test verifies logic in milliseconds yet says nothing about thousands of learners saving progress concurrently.

Check levels:

- **Microbenchmarks** when tuning specific logic, controlling measurement noise.
- **Component/integration performance tests** for queries, connections, and data paths.
- **Load tests** in sufficiently representative environments to inspect latency, throughput, and error rates under load.
- **Stress/resilience tests** by risk to inspect slow/unavailable dependencies or resource exhaustion.
- **Production monitoring** measuring latency and errors across segments, avoiding averages alone.

Performance must connect to **users and service targets**. Never treat a developer-machine benchmark as a production guarantee.

### 8.3. Accessibility and User Experience

Automated checks catch some HTML, label, or contrast bugs, yet cannot certify assistive-technology users can finish the task.

A pragmatic strategy:

- Static/a11y checks for baseline issues.
- Keyboard interaction and focus-state checks at component/UI level.
- Testing key journeys with assistive technologies within appropriate scope.
- User observation, interviews, or exploratory testing for wording, error messages, and task completion.

A "Save failed" toast may be backend-accurate yet confusing or silent to a screen reader. **Protocol correctness does not equal experience correctness.**

### 8.4. Resilience and Data Consistency

Relevant checks:

| Risk | Test Levels to Consider | Example |
|---|---|---|
| Request–response timeout | Component/contract/integration | Never assume save failed or succeeded without evidence |
| Duplicate sends from user retries | Unit/integration | Idempotency or reconciliation per business policy |
| Database restarts mid-transaction | Integration/resilience | Clean transaction behavior and recovery |
| Duplicate or out-of-order events | Component/integration | Consumer handles duplicates and ordering per contract |
| Incompatible data migrations | Migration/integration test | New version reads/writes eligible records properly |
| Post-release error rollback | Deployment/recovery checks | Safe return to known state per policy |

**Never blindly add retries to every error.** For payments, writes, or side-effect operations, unguided retries can worsen corruption.

### 8.5. Exploratory Testing Finds What Scripts Never Wrote

**Exploratory testing** merges system learning, test design, and test execution in one activity. It excels when:

- Business behavior has many uncharted exceptions.
- UI offers diverse user interaction paths.
- Networks, devices, or browsers vary widely.
- Changes touch UX and error messaging.

Example **illustrative 30-minute exploratory session**:

1. Goal: hunt scenarios where "UI says saved yet data is wrong."
2. Scope: one lesson, test user, interrupted network, reopen flow.
3. Actions: drop network before/after submit, refresh, double-click, switch tabs.
4. Notes: reproduction steps, observed states, anonymized data.
5. Decisions: bugs to fix, rules to clarify, regression tests worth automating.

**Never turn exploratory testing into aimless clicking**, nor let automation crowd out exploratory testing completely.

## 9. Test Reliability: Avoiding False Signals and Test Queues

### 9.1. What Is a Flaky Test?

A **flaky test** passes sometimes and fails sometimes **without reliably corresponding to code behavior changes** under equivalent conditions.

Common causes:

- Race conditions and async operations not waiting on proper signals.
- Hardcoded delays or system clock dependencies.
- Shared, unisolated test data.
- Unstable external networks/environments.
- Order dependency or leftover state from prior runs.
- Assertions overly sensitive to timing, animations, or environment differences.

Do not label every unreproduced failure "flaky" immediately; it may be a real concurrency bug needing investigation.

### 9.2. How to Fix Instead of Rerunning Until Green

1. Preserve **failure evidence**: scenario, seed, build version, safe logs, timestamp.
2. Reproduce under controlled environment and data.
3. Classify: product bug, test bug, infrastructure issue, or missing contract?
4. Fix root cause: replace fixed sleeps with state waits, isolate data, stabilize dependencies.
5. Run targeted repeats to confirm stability.
6. If **quarantined**, record owner, risk level, scope, and restoration criteria; never treat skipped critical checks as passed.

**"Rerun until green" is not a quality policy.** It can mask severe race conditions and destroy CI trustworthiness.

### 9.3. Data and Environments Are Part of the Test Strategy

Good tests need trustworthy environments:

| Issue | Consequence | Improvement |
|---|---|---|
| Tests share accounts and records | Cross-test interference, order dependency | Provision isolated data and clean within scope |
| Reliance on manually tweaked demo environments | Bugs unreproducible | Manage config, versions, and environments in code |
| Using real sensitive data | Privacy and compliance risk | Use synthetic/policy-compliant sanitized data |
| Tests read wall clock or real time | Failures across timezones or holidays | Inject/control clocks at fitting layer |
| Unstable partner API contracts | CI goes red outside team control | Stub to contract; verify real compatibility on cadence |
| E2E coupled to fragile CSS selectors | Tests break despite right behavior | Use stable locators; check user-facing signals |

Do not try to make every test environment **identical to production** by copying real data; choose fidelity proportional to risk, cost, and security.

### 9.4. Test Doubles: Used in the Right Place

A **fake repository** keeps unit tests fast and isolated, yet fakes can diverge from real databases. A **mock** verifies key interactions, yet asserting every internal call breaks refactoring needlessly.

Practical guidance:

- Use test doubles to **isolate logic** and simulate hard-to-reach failure states.
- Use contract/integration tests to verify **real dependency boundaries** against false assumptions.
- Prefer asserting **meaningful outcomes**, checking interaction details only when part of a protected contract.
- Never treat an all-mock green suite as proof the whole system works.

### 9.5. Feedback Speed and Testing WIP

If Developers open many PBIs and dump them into Testing at Sprint end, queues grow even when individual tests run fast.

Combined improvements:

- Split PBIs into **small vertical slices** spanning coding, integration, and fitting verification.
- Hold acceptance-criteria discussions before implementation.
- Apply **WIP limits** to stop starting too much concurrent work.
- Prioritize unblocking PBIs waiting in review/testing before pulling new work.
- Automate stable repetitive checks and reserve exploratory testing for thinking work.
- Clarify Definition of Done so unverified PBIs are not prematurely called Done.

Kanban **exposes wait points**, while multi-level testing **shortens feedback at every step**.

## 10. TDD, BDD, and ATDD Put Tests to Their Proper Purpose

### 10.1. TDD: Guiding Code With Small Tests

**Test-Driven Development** typically follows **Red–Green–Refactor**:

1. Write a failing test for one small behavior.
2. Write minimal code to pass.
3. Refactor and re-run tests.

TDD typically relies on fast unit/component tests, though not all TDD tests must be unit tests. It improves code design and safe modifiability, **without discovering user needs on its own**.

### 10.2. ATDD: Guiding With Acceptance Examples

**Acceptance Test-Driven Development** defines examples proving a PBI/feature is acceptable **before implementation**. Product Owner or business proxy, Developers, and Tester clarify:

- Success scenarios.
- Key failures or exceptions.
- Boundaries, security, and unknown states.
- Current scope limits.

Acceptance tests may live at API/component/integration or UI layers depending on behavior; **ATDD does not always mean browser tests**.

### 10.3. BDD: Clarifying Meaning Before Writing Scenarios

**Behavior-Driven Development** fosters rule discovery via conversation, expressing examples in shared language, and automating where fitting. One framing is **Discovery → Formulation → Automation**.

**Given–When–Then is helpful syntax, not the entirety of BDD.** A Gherkin file can pass yet specify wrong behavior if the team never agreed on what "saved" means.

### 10.4. Combining Without Duplicating Tests

For one PBI:

1. BDD reveals where business and technical assumptions diverge.
2. ATDD turns agreed examples into acceptance criteria.
3. TDD helps Developers build small rules cleanly.
4. Contract/integration/E2E verify relevant boundaries.
5. DoD guards Increment quality; user feedback confirms outcomes.

One business example can serve **both BDD and ATDD**. Never build two identical test suites just to satisfy methodology labels.

## 11. How Scrum, Kanban, and XP Support Continuous Quality

### 11.1. Scrum: Increment Quality Cannot Be Hidden

Per the Scrum Guide:

- **Product Backlog** has commitment **Product Goal**.
- **Sprint Backlog** has commitment **Sprint Goal**.
- **Increment** has commitment **Definition of Done**.

**Developers** are accountable for adhering to DoD when creating an Increment. If a PBI fails DoD, it is not a completed Increment, must not be released or presented as Done at Sprint Review, and unfinished work returns to the Product Backlog.

Test feedback loops connect to:

| Scrum Event / Activity | Opportunity to Spot and Improve Quality |
|---|---|
| Product Backlog refinement | Clarify risks, acceptance examples, and slice PBIs smaller |
| Sprint Planning | Craft Sprint Goal, plan execution and verification for valuable slices |
| Daily Scrum | Check Sprint Goal risks, blockers, and adapt Sprint Backlog |
| Sprint Review | Inspect genuinely Done Increment, outcomes, and stakeholder needs |
| Sprint Retrospective | Fix root causes of slow tests, late bug discovery, and flaky quality |

**Scrum prescribes no specific testing toolset.** TDD, BDD, ATDD, CI, test pyramids, and WIP limits are complementary choices selected by context.

### 11.2. Kanban: Feedback Must Travel With Workflow

Kanban helps teams define **workflow**, control WIP, and track metrics:

- **WIP:** how many items started but not yet Done?
- **Work item age:** how long has an open item been waiting?
- **Cycle time:** how long did Done items take from start to finish?
- **Throughput:** how many items finished in a period?

If PBIs age in the integration test column, causes may be slow environments, unstable test data, inaccessible dependencies, or oversized PBIs. Renaming columns fixes nothing; examine actual causes.

**Lowering WIP does not guarantee higher throughput**, yet helps focus on finishing open work and cutting queues alongside fitting policies.

### 11.3. XP: Engineering Discipline for Short, Reliable Loops

**Extreme Programming** contributes practices like:

- **TDD and refactoring:** small feedback loops, keeping design adaptable.
- **Pair programming and collective ownership:** catches misunderstandings, shares knowledge, prevents single-person bottlenecks.
- **Continuous Integration:** frequent integration feedback.
- **Small releases:** delivering quality slices for early validation.
- **Customer collaboration:** keeping tests anchored to valuable behavior.

These practices **reinforce each other**: trustworthy CI lets many people safely edit code; small changes ease CI diagnosis; tests protect refactoring; small releases validate product hypotheses.

### 11.4. Lean: Reducing the Cost of Bugs Spreading Downstream

Lean promotes **building quality in at the source**:

- Catch deviations as close to creation as practical.
- Never push defective work downstream just to mark an upstream column complete.
- Reduce batch sizes and unneeded work in progress.
- Make defects and blockers visible to fix systemic causes.

Early feedback does not mean halting all work whenever any minor check fails. Response must match **risk, consequence, and quality policy**.

## 12. Case Study: Designing a Test Portfolio for the Progress-Save Flow

### 12.1. Product Context

A Scrum Team maintains an online learning app. New learners can register, open lessons, and save progress to resume later.

**Product Goal:** enable learners to smoothly start and complete their first lesson without losing progress under supported conditions.

**Illustrative Sprint Goal:** "Learners open the first lesson, save progress, and receive accurate feedback on save success or failure."

The system spans:

- Web/mobile UI.
- Progress API.
- State database.
- Identity/access-control service.
- Monitoring and support feedback systems.

The team cannot run every expensive check on every tiny edit, yet cannot rely on a handful of unit tests alone.

### 12.2. Building a Risk Table Before Picking Tools

| Risk | Impact Level | Priority Test Levels | Feedback Needed Before |
|---|---|---|---|
| Logic reports success when save failed | High (false user expectation) | Unit + component | Code merge |
| UI misreads API status | High | Contract + UI component | Merge/integrate |
| DB writes wrong progress version | High (data loss) | Integration with fitting DB | Release |
| Another account reads private progress | Very high (privacy) | Rule unit tests + API/integration security | Merge/release per policy |
| Open-lesson → save → reopen flow breaks | High | Core journey E2E | Release |
| Save page lags at high usage | Per service target | Performance + production monitoring | Release/rollout per risk |
| Error message confuses learners | Medium (hurts UX) | Exploratory/UX/accessibility | Pre- and post-release |
| Learners drop out because lesson is too hard | Affects product outcome | Observation, behavior analytics, research | Once usage data exists |

Impact ratings are **illustrative assumptions**. Real products must weigh laws, contracts, data sensitivity, and real consequences.

### 12.3. Slicing and Choosing Sufficient Checks

First slice:

> "On a connected device, learners receive save confirmation once the backend returns valid save persistence; when failed or undetermined, UI never displays false success."

Out of initial scope: full offline sync and multi-device conflict resolution. Never treat unsolved out-of-scope items as handled without requirements and evidence.

The team selects:

1. **Unit/component:** save-status mapping and UI messaging.
2. **Contract:** CONFIRMED, FAILED, UNKNOWN interpreted identically across UI/API.
3. **Integration:** API–database save and readback in test environment, including failure injection.
4. **E2E:** one core journey from open lesson to save/reopen, plus one key failure scenario.
5. **Security:** data access permissions per policy.
6. **Exploratory:** network drop, tab switch, and rapid double-clicks hunting unanticipated issues.
7. **Production:** error rates and user reports during fitting rollout.

### 12.4. One Cycle Inside the Sprint

**Before coding:** Product Owner, Developers, and Tester clarify "saved." They write acceptance examples for success, failure, and unknown states. Security advisor notes cross-account read risks.

**During coding:** Developers apply TDD for status mapping, keep changes small, and refactor. UI component tests verify FAILED never triggers a success banner.

**In CI:** static checks, unit/component, and contract tests run; key integration tests guard API–DB alignment.

**At integration:** team provisions isolated test data, checks save/readback and migrations. A transaction bug surfaces; the team fixes it before pulling more PBIs.

**Pre-release:** core E2E, access permissions, and DoD operational checks pass. Unsupported offline behavior is not presented as complete.

**Controlled post-release:** team watches save-failure rates and lost-progress reports; if error spikes appear, they respond per policy and verify recovery.

### 12.5. Incident: Integration Test Fails Intermittently

Suppose the progress-save integration test **randomly fails** under parallel CI runs. The team refuses to delete the test or force it green. Investigating reveals two tests share an account and mutate one record concurrently.

Resolution:

- Give each test its own isolated account/record.
- Ensure proper test-scoped cleanup.
- Synchronize strictly on confirmed state, removing fixed sleeps.
- Run repeated controlled iterations to verify stability.
- Add test-data isolation policy to prevent recurrence.

CI returns to being a **trustworthy signal**, instead of noisy alarms everyone ignores.

### 12.6. Hypothetical Post-Improvement Data

Suppose two observation periods show **purely illustrative numbers**:

| Signal | Before | After | What Still Needs Checking |
|---|---:|---:|---|
| Median CI feedback | 22 min | 9 min | Were any key checks skipped? |
| PBIs reopened for late integration bugs | 7 | 3 | Were logging rules and PBI count comparable? |
| Post-release progress-save bugs reported | 16 | 5 | Were user volume and window equivalent? |
| Work item age waiting in testing | Several > 10 days | Down to few | Was work hidden in an untracked column? |
| Learners completing lesson 1 within 7 days | 27% | 30% | Did content, campaigns, or devices also change? |

These figures **do not prove** test layering alone caused the outcome shift. Examine data quality, sample sizes, instrumentation, confounders, and sufficient duration.

### 12.7. Lessons From the Case Study

- Unit tests speed up logic fixes yet **never replace** access-control or database checks.
- Contract tests protect communication semantics, not UI friendliness.
- Integration tests catch real dependency flaws; staying trustworthy demands data/environment hygiene.
- Selective E2E tests protect a core journey without duplicating every branch.
- Exploratory and production feedback uncover what **was never in the spec**.
- DoD guards **completed Increment** meaning, while Product Goal requires user evidence.

## 13. Measuring Test Portfolio and Feedback Effectiveness

### 13.1. Never Pick One Single KPI

| Metric Group | Examples | Question Answered | Potential Misinterpretation |
|---|---|---|---|
| **CI feedback** | Median and distribution of time to result | Do Developers learn of mistakes early? | Can look "fast" by dropping vital tests |
| **Test reliability** | Flaky rate, rerun count, time to fix red builds | Are test results trustworthy for decisions? | Real code bugs mislabeled as flaky |
| **Detection by stage** | Bugs caught at unit/integration/E2E/production | Are risks caught too late? | Classification rules must stay consistent |
| **Post-release quality** | Severe bugs, incidents, time to restore | What impact do users experience? | Depends on traffic volume and observability |
| **Maintenance cost** | Tests breaking on behavior-neutral UI tweaks | Are tests duplicated or implementation-coupled? | Not all test updates are waste |
| **Workflow** | WIP, work item age, cycle time, throughput | Is testing blocking Done? | Does not directly measure user value |
| **Product outcome** | Learners resume and complete lessons | Is the Increment solving the problem? | Must examine segments and concurrent changes |
| **Team health** | Review load, rework, overtime | Is the feedback process sustainable? | Averages hide localized overload |

### 13.2. Numbers Need Clear Definitions

**CI feedback time** can measure from push/pull-request to **actionable, trustworthy feedback for Developers**. Do not mix queue time, runtime, and human review wait if measuring different things.

**Flaky test rate** needs a clear detection rule: e.g., tests showing inconsistent outcomes over total evaluated tests in a period, classified by cause. Never treat every rerun as proof of test flakiness.

**Defect escape** tracks verified post-release defects, yet must weigh severity, affected user count, detectability, and observation window. Never count every bug equally.

**Coverage** shows executed code per chosen instrumentation, **not whether tests checked the right rules or prevented major bugs**.

### 13.3. Selecting Improvements via Hypotheses

~~~text
Observation:
  E2E suite runs slowly and fails often due to shared data.
  Simple API errors surface only during end-of-Sprint E2E runs.

Hypothesis:
  Moving API contract and small logic checks down to unit/component,
  while isolating E2E data,
  will yield faster and more reliable feedback.

Experiment:
  Select progress-save PBIs and common error scenarios.
  Keep core-journey E2E; add contract/unit tests near source.
  Isolate test data and clear testing queues.

Signals:
  CI duration, flaky rate, contract errors caught pre-merge,
  work item age, and DoD-compliant PBIs.

Guardrail signals:
  Production bugs, high-risk coverage, ops load, maintenance cost.

Review point:
  After several Sprints with sufficient data and user feedback.

Decision:
  Keep, adjust, or stop based on evidence.
~~~

This is an **improvement experiment template**, not a rule forcing identical Sprint counts across all teams.

## 14. Common Misconceptions

| Misconception | Why It Is Dangerous | Better Approach |
|---|---|---|
| "More tests is always better." | Duplicate, slow tests missing real risks | Pick tests by behavior/risk and feedback value |
| "Unit tests alone suffice since they're fast." | Misses integration, config, UI, and data | Add selective contract/integration/E2E |
| "E2E alone suffices since it mirrors users." | Slow feedback, brittle tests, hard diagnosis | Push rule checks down to smaller layers where feasible |
| "Contract tests prove business logic right." | Two services match schema yet misinterpret business rule | Combine business examples and integration/acceptance tests |
| "All acceptance tests must run in a browser." | High cost and UI fragility | Verify at lowest layer yielding sufficient evidence |
| "TDD = unit testing." | Confuses development technique with test scope | Separate test-first loop from test boundaries |
| "BDD = Given–When–Then." | Valid syntax lacking shared understanding | Prioritize Discovery and concrete business examples |
| "High coverage proves software safety." | Critical cases may remain untested | Apply threat/risk-based testing and layered controls |
| "Red CI? Just rerun until green." | Masks flakiness or real race conditions | Investigate root cause; stabilize tests and environment |
| "Just move slow tests to nightly runs." | Bugs ship to releases before nightly results arrive | Enforce essential gates per risk level |
| "Testing on production data is most realistic." | Privacy breaches and uncontrolled mutations | Use test, synthetic, or policy-sanitized data |
| "Green build = PBI Done." | May lack acceptance criteria, DoD, or integration | Verify complete completion standards |
| "Testing is QA's job at Sprint end." | Bugs and misunderstandings pile up late | Quality is shared responsibility from refinement to ops |
| "Behind a feature flag means no testing needed." | Toggled states or transitions may fail badly | Verify risky states and state transitions |
| "Cut CI duration at all costs." | Feedback turns fast yet blind or wrong | Balance speed, accuracy, stability, and diagnosability |
| "Green tests mean Product Goal achieved." | Quality output does not guarantee outcome | Observe user behavior and product feedback |

## 15. Multi-Level Testing Checklist

### Before Implementing a PBI

1. **Product Goal:** Which value or key risk reduction does this PBI serve?
2. **Business rules:** Which success, failure, and unknown states need clarity?
3. **Boundaries:** Which code, APIs, databases, UI, and dependencies participate?
4. **Risks:** Does it touch data, security, payments, performance, access, or accessibility?
5. **Acceptance:** Are acceptance criteria verifiable and mutually understood?
6. **Scope:** Can we deliver a small vertical slice, integrate, and learn early?

### During Development

7. **Unit/component:** Are small rules guarded by fast tests?
8. **Contract:** Do parties agree on formats and status meanings?
9. **Integration:** Which real dependencies must be verified?
10. **E2E:** Which user journey needs protection?
11. **Exploratory:** Which scenarios might automation miss?
12. **CI:** Do results arrive fast enough, clearly pinpoint cause, and remain reliable?
13. **Test data:** Is data isolated and sensitive info protected?
14. **Flakiness:** Are erratic failures investigated instead of ignored?
15. **WIP:** Is work awaiting review/testing visible so the team finishes it?

### Before and After Release

16. **DoD:** Is the Increment genuinely integrated and meeting mandatory standards?
17. **Gates:** Did essential risk-based checks finish before release decisions?
18. **Rollout:** Are post-deploy detection and mitigation paths ready?
19. **Production:** Is telemetry enough to spot errors without leaking unauthorized data?
20. **Outcome:** Which user outcome, denominator, and window are observed?
21. **Adaptation:** Are tests, Product Backlog, or workflows adjusted upon new info?

This checklist is a **decision support tool**, not a demand to sign dozens of forms for tiny edits.

## 16. Practice Exercises

### Exercise 1 — Choosing Appropriate Test Levels

Propose the **earliest useful check level** and one complementary check for each risk:

1. A discount calculation function can return negative values against business rules.
2. API renames a field while UI still reads the old name.
3. Database migration drops historical records on upgrade.
4. Payment flow works in service yet UI reports completion prematurely.
5. Unauthorized user reads another learner's progress.
6. Lesson page slows drastically under heavy concurrent access.

**Hint:** skip E2E for simple math; never cite unit tests to claim real DB migrations are safe.

### Exercise 2 — Designing a Test Portfolio for a User Story

User story: "As an in-progress learner, I want to save and reopen progress so I don't have to redo lessons."

Fill out the table:

| Risk | Acceptance Example | Unit/Component | Contract/Integration | E2E/Exploratory | Post-Release Feedback |
|---|---|---|---|---|---|
| Success | ? | ? | ? | ? | ? |
| Save service fails | ? | ? | ? | ? | ? |
| Timeout with unknown result | ? | ? | ? | ? | ? |
| Must not read others' data | ? | ? | ? | ? | ? |

**Hint:** cells may say "unnecessary" with clear rationale, yet high risks require solid evidence and protected DoD.

### Exercise 3 — Evaluating a Slow Pipeline

A team has 600 fast unit tests, 80 integration tests sharing one database, and 250 browser E2E tests. Pull requests wait endlessly while many browser tests fail randomly.

**Tasks:**

1. Name three likely causes of slow/poor feedback.
2. Pick two behaviors currently tested via E2E that belong in unit/component/contract.
3. Identify which E2E tests should stay due to journey risk.
4. Propose how to isolate data and address flaky tests.
5. Name three before/after signals to verify improvement works.

**Hint:** do not mass-delete E2E tests just for CI speed before knowing what risks they guard.

### Exercise 4 — Distinguishing Three Save States

Product Owner asks: "Show saved immediately on click." Developers know the backend can time out.

**Tasks:**

1. Write three BDD Discovery questions clarifying meaning.
2. Write ATDD acceptance examples for **CONFIRMED, FAILED, and UNKNOWN**.
3. Pick two or three TDD unit tests for mapping logic.
4. Name one contract test and one integration test needed.
5. Explain why timeouts **must not arbitrarily be treated** as guaranteed failure or success.

**Hint:** behavior must reflect outcome evidence and reconciliation policy, not merely request dispatch.

### Exercise 5 — When Green Tests Still Do Not Equal Done

Mid-Sprint, a PBI passed unit, component, and acceptance tests; yet mandatory access-control tests failed, staging lacks the change, and essential error tracking is missing.

**Task:** explain which parts fail Definition of Done, what the team must make transparent in the Sprint Backlog, how to negotiate with the Product Owner, and what may be shown at Sprint Review as a completed Increment.

**Hint:** never legitimize non-DoD work merely because business tests pass or code is written.

### Exercise 6 — Fixing a Flaky Integration Test

A progress-save integration test passes in isolation yet fails under parallel runs. Two tests mutate a shared account.

**Tasks:**

1. Classify suspected causes and evidence to capture.
2. Propose isolated data creation, cleanup, and concurrency control.
3. State when to quarantine and exact restoration criteria.
4. Explain why repeated reruns are not a sustainable fix.
5. Define how to verify stability after fixing.

### Exercise 7 — Organizing Risk-Aligned Release Testing

A team ships two changes the same week: changing a lesson-button color and updating access-control rules on the progress API.

**Task:** contrast needed unit, contract/integration, E2E, security checks, and post-release observation. Specify which gates must run pre-merge or pre-release versus periodic cadence where risk permits.

**Hint:** never apply identical test weights to unequal risks, yet always uphold DoD and mandatory controls.

### Exercise 8 — Designing a Feedback-Loop Improvement Experiment

Across three Sprints, the team caught integration bugs too late and PBIs piled up in Testing. Write an improvement experiment:

~~~text
Related Product Goal / Sprint Goal:
Problem and baseline evidence:
Risks needing earlier feedback:
Checks to move down to unit/component/contract:
Integration/E2E tests to keep:
CI / pull request policies:
Test data and flaky-handling policies:
WIP and blocker controls in Testing step:
Cycle time, work item age, defect, and CI signals:
Quality and sustainable-pace guardrails:
Review point and keep/adjust/stop criteria:
~~~

**Self-assessment:** does the team know **which risk each test type guards, when it runs, who reacts on red, and whether feedback arrives early enough**?

## 17. Summary

Continuous quality is not a race to maximize test counts. It is organizing **complementary feedback loops** to shrink the time between a deviation appearing and the team noticing, fixing, and re-verifying it.

Key takeaways:

1. **Match test level to risk boundaries:** unit/component for small rules; contract for API agreements; integration for real cooperating parts; selective E2E for user journeys.
2. **Include non-functional and human layers:** static checks, security, performance, resilience, accessibility, exploratory testing, and real observation catch risks happy-path functional tests miss.
3. **Design fitting feedback loops:** fast tests near coding, boundary checks before bad changes spread, risk-aligned deep checks pre-release, and ongoing learning from production.
4. **Keep feedback trustworthy:** isolate data, eliminate flakiness, address red builds, use test doubles judiciously, and test real dependencies when needed.
5. **TDD, BDD, ATDD are learning and development methods**, not synonyms for unit/E2E tests; combine them without duplicating acceptance examples.
6. **Uphold Definition of Done:** green CI is insufficient if the Increment is unintegrated or skips mandatory quality.
7. **Scrum, Kanban, and XP reinforce one another:** Scrum protects goals and completion standards, Kanban exposes workflow and bottlenecks, and XP strengthens frequent technical feedback.
8. **Measure real outcomes:** watch feedback time, flakiness, post-release bugs, workflow, and user outcomes together.

> **Guiding question:** "For our next major bug, **which test level can warn us earliest while staying trustworthy**, and how will the team act immediately upon that signal?"

### References

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Increment, Definition of Done, Developer accountability, and inspect–adapt cycles.
- [Agile Alliance — Test-Driven Development](https://agilealliance.org/glossary/tdd/) — role of TDD and test-driven development feedback.
- [Cucumber — Behavior-Driven Development](https://cucumber.io/docs/bdd/) — discovering behavior, specification by example, and collaboration.
- [Martin Fowler — Test Pyramid](https://martinfowler.com/bliki/TestPyramid.html) — reasoning about test layers, feedback, and test costs.
- [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration, fast feedback, and fixing integration failures.
- [Google Testing Blog](https://testing.googleblog.com/) — technical discussions on test strategy, reliability, and automation.
- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, WIP, throughput, work item age, and cycle time.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html) — delivering valuable software frequently, technical excellence, and continuous improvement.

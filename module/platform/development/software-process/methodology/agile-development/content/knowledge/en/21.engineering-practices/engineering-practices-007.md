# Continuous Integration with Short-Lived Branches

## 1. Why Does Agile Need Frequent Code Integration?

In software development, multiple people often work on one system simultaneously: one person edits the UI, another changes an API, another alters data or adds tests. If everyone works on separate branches for weeks before merging, the product can hit **code conflicts, mismatched communication contracts, data defects, incompatible changes, and failing integration tests** right as the delivery window runs out.

A team can report having completed almost all tasks yet still lack **integrated, usable** software. That state contradicts Agile's aim of early feedback, incremental delivery, and continuous adaptation.

**Continuous Integration (CI)** is the practice where developers **frequently integrate changes into a shared branch**, and each integration is verified by automated build and testing checks. Combining CI with **short-lived branches** shrinks the volume of unverified changes held apart, thereby lowering the risk of merging product parts.

For example, a team building an online learning platform has a Sprint Goal that **learners can self-enroll in an open free course and receive accurate confirmation**. Backend updates the API response structure, frontend updates notifications, and testers add a scenario for two learners competing for the last seat. If the team integrates small changes frequently, misunderstandings about APIs and data surface right away instead of only on demo day.

In the **AGILE_DEVELOPMENT** module, CI is an engineering practice supporting Agile values: **working software**, early feedback, cross-functional collaboration, and continuous improvement. It complements Scrum, Kanban, and **Extreme Programming (XP)** practices, without replacing the Product Goal, backlog prioritization, or understanding real user needs.

> **Principle:** Until integrated and verified against the shared version, code that is "done on a local machine" has not yet proved the product works properly alongside other changes.

## 2. Clarifying CI, Mainline, Short-Lived Branches, and Release

### 2.1. CI Is a Team Habit, Not Just a Test-Running Machine

A system can run Jenkins, GitHub Actions, GitLab CI, or similar pipeline tools and **still not practice CI well** if team members keep separate branches for weeks and only merge at month-end.

CI encompasses two dimensions:

1. **Frequent integration:** changes enter a shared development line (mainline/trunk) at a sufficiently short cadence.
2. **Automated verification and fast feedback:** builds, tests, and suitable checks run so the team quickly learns whether changes broke the shared software.

A green pipeline running solely on an isolated branch **does not prove two branches work together**. Likewise, merging frequently without tests can produce a chronically broken mainline.

### 2.2. Distinguishing Terms

| Concept | Meaning | What Not to Confuse It With |
| --- | --- | --- |
| **Mainline / trunk** | Primary shared development line, typically the **main** branch. | Not automatically the live production version. |
| **Integration** | Bringing changes into the shared line and checking compatibility. | Not synonymous with releasing to customers. |
| **Short-lived branch** | Branch implementing a small change, existing briefly before integration or deletion. | Has no mandatory day limit universal to all teams. |
| **Trunk-based development (TBD)** | Approach emphasizing frequent integration to trunk, via controlled direct commits or very short branches. | Does not mandate skipping code review or letting everyone push directly to main. |
| **CI pipeline** | Automated check sequence on change, such as build, unit tests, integration tests. | Does not automatically guarantee all business or safety scenarios are right. |
| **Continuous Delivery** | Keeping software releasable via a defined process, often with a release decision step. | Does not require automatically deploying every change to production. |
| **Continuous Deployment** | Automatically deploying verified changes to production per policy. | Not suitable by default for every system with operational constraints. |
| **Release** | Making a version/capability available to target users. | Merge time and deploy time can happen separately. |

### 2.3. An Ideal Feedback Chain

~~~mermaid
flowchart LR
    A["Pick a small slice"] --> B["Edit code and local tests"]
    B --> C["Push short branch / open PR"]
    C --> D["CI: build and test"]
    D --> E{"Meets integration conditions?"}
    E -- "Not yet" --> F["Fix, rerun checks"]
    F --> C
    E -- "Yes" --> G["Integrate into mainline"]
    G --> H["Check mainline / integrated build"]
    H --> I["Ready for delivery per policy"]
    I --> J["User feedback and improvement"]
~~~

The diagram depicts **one common operational flow**, without mandating Pull Requests or identical gates for every team. Teams may run different checks depending on risk, yet must maintain **a mechanism to detect and remediate when integration breaks the shared version**.

## 3. Why Do Long-Lived Branches Increase Risk?

### 3.1. Long-Lived Branches Widen the Gap Between Versions

Suppose two teams start from version V1:

- Team A changes how registrations are stored to support course cancellation.
- Team B changes the seat-count API to show status faster.
- For three weeks, both keep separate branches and test only their own code.

When merging back together, the team can hit:

1. **Textual conflicts:** changes edit the same lines of code.
2. **Semantic conflicts:** Git merges cleanly without warning, yet combined logic fails.
3. **Contract conflicts:** APIs or data changed under assumptions that no longer hold.
4. **Migration conflicts:** both branches alter schema versions incompatibly.
5. **Test/infrastructure drift:** pipelines, libraries, and configs diverge between branches.
6. **Late feedback:** fix costs climb because authors switched context or dependent decisions spread wide.

**Not every conflict is one Git detects.** Two branches can merge cleanly yet create duplicate registrations or mismatched error codes at runtime.

### 3.2. Comparing Short-Lived and Long-Lived Branches

| Aspect | Short-Lived Branches, Frequent Integration | Long-Lived Branches, Late Integration |
| --- | --- | --- |
| **Merge size** | Usually smaller, easier to review and verify. | Easily accumulates many entangled changes. |
| **Shared feedback latency** | Catches conflicts and integration defects early. | Often caught only when feature is nearly done. |
| **Context knowledge** | Changes are fresh; authors explain easily. | Authors forgot details or shifted priorities. |
| **Reversibility** | Usually easier to isolate when changes are small. | Hard to disentangle one bug from bundled edits. |
| **Inter-person/team dependencies** | Chance to adjust contracts early. | Wrong assumptions can spread across many branches. |
| **Risk** | Does not vanish; still needs tests and review. | Integration risk and rework cost tend to grow with divergence. |

Short branches **do not guarantee quality on their own**. If a team continuously pushes untested changes into mainline, results can worsen. Benefits come from **integration frequency combined with checks, bounded change size, and rapid response to failures**.

### 3.3. How Short Is Short?

In many trunk-based practices, feature branches stay **very short**, often aiming to integrate within a day or a couple of days rather than weeks. This is a **practical improvement target**, not an official Scrum rule or a law claiming a three-day branch is wrong.

Appropriate lifetime depends on the work, test capacity, review policy, and risk. What to monitor:

- Does the branch keep drifting far from mainline?
- Is a PR too large for reviewers to comprehend?
- Do integration tests catch discrepancies fast?
- Can work be split into smaller steps still safe to merge?
- Is a systemic cause making branches wait long for review?

**Branch age** is a signal to ask about workflow, not an excuse to punish someone holding an old branch without examining blockers.

## 4. Trunk-Based Development and Two Common Patterns

### 4.1. Direct Integration with Appropriate Safeguards

In some small teams, members integrate very small changes directly into mainline when:

- Suitable local and automated checks exist.
- Team maintains review/pairing policies suited to risk.
- Mainline is monitored continuously.
- Team can quickly fix or revert on failure.

This shrinks branch lifetimes, yet **does not mean everyone should have unrestricted push rights to protected branches**. Many organizations require pull requests, reviewers, and branch protection per policy.

### 4.2. Very Short Feature Branches with Small Pull Requests

A common approach:

1. Branch off the latest mainline.
2. Make **one narrow change**, with necessary tests.
3. Push and open a Pull Request early for feedback.
4. Run CI, fix errors, and review per team rules.
5. Sync with mainline or use a merge queue if needed.
6. Merge once conditions pass; close/delete the integrated branch.

**Illustrative Git flow example** (assuming repo has **main**, Git permissions, and review policies configured):

~~~bash
# Sync with mainline
git fetch origin
git switch main
git pull --ff-only origin main

# A small change slice
git switch -c feat/enrollment-status

# ... edit code and add/update tests ...
git status
git add .
git commit -m "Show confirmed enrollment status"
git push -u origin feat/enrollment-status

# Open PR via platform UI or CLI.
# Merge only after passing mandatory checks and reviews.
~~~

**Note:** commands illustrate the workflow only, not commands run in a learner's repo. Inspect changes before running **git add .** to avoid accidentally staging secrets, personal data, build outputs, or unrelated configs. Use **git add <path>** for specific files.

In enterprise settings, branch protection rules may mandate additional checks. Never **force-push to mainline**, disable security hooks, or skip reviews merely to claim branches are short.

### 4.3. With Many Concurrent PRs, Mainline Still Needs Verification

A PR that is green against mainline at time T can break when another PR merges ahead of it. The team can:

- Require updating branches with mainline before merge.
- Run checks against the predicted merge result.
- Use a **merge queue** to test PR combinations sequentially.
- Rerun critical checks on mainline post-merge.

Do not equate "green PR" with "mainline is always green." The **verification point for the shared integrated build** must still be published and observed.

### 4.4. Must Every Project Use Trunk-Based Development?

No single branching strategy fits every context. Products maintaining **multiple concurrent release versions**, patching older releases, or meeting specialized regulations may require release/maintenance branches.

Even with release branches, a team can still:

- Integrate active development frequently on trunk.
- Keep patches small and traceable.
- Use automated tests and regression checks across versions.
- Avoid developing massive features solely on isolated long-lived branches.

A **policy-governed release branch** is not always the anti-pattern of a long-lived feature branch. Distinguish intent and synchronization mechanisms.

## 5. Splitting Changes Small Enough to Merge Frequently

### 5.1. A Large Feature Need Not Be One Large PR

Suppose the backlog includes **learners cancelling course enrollment**. Building UI, API, data, email, permissions, and refunds all inside a multi-week branch carries huge integration risk.

The team can split technical changes into:

1. Adding an API contract or data structure compatible with the live version.
2. Adding server-side handling logic and tests behind an unexposed mechanism.
3. Adding UI and permission conditions in small increments.
4. Testing the end-to-end integration flow.
5. Enabling for a trial group once delivery criteria are met.

Small technical steps **can merge before the full feature releases**, provided they are safe and do not break existing product behavior.

### 5.2. Distinguishing PR Size from Value Slice Size

| Level | Question | Example |
| --- | --- | --- |
| **Commit** | Which narrow change can be understood and checked? | Add tests for enrollment status. |
| **Pull Request** | Which change set can be independently reviewed/integrated? | Return enrollment status in API compatibly. |
| **Product Backlog Item / user story** | Which user behavior must be satisfied? | Learner knows whether enrollment succeeded. |
| **Increment** | Which integrated product part is usable and meets DoD? | Learner sees live status in UI within defined scope. |
| **Release** | When is the capability exposed to target users? | Enable status flow for pilot learners. |

**One PBI need not equal one PR.** Multiple small PRs can form one useful Increment. However, do not label hidden, non-usable individual PRs as a completed Increment if the Definition of Done requires actual usability.

### 5.3. Splitting by Verifiable Change

A change suited for early merge usually has:

- Narrow purpose with clearly stated context.
- Existing behavior preserved or intentionally managed when changing.
- Tests matching the risk of the change.
- No need to merge several other branches simultaneously just to build.
- API/schema impacts announced and kept compatible when required.
- A remediation or revert plan if issues surface.

If every PR constantly needs another PR merged at the exact same time to avoid breaking the product, that signals a need to **split differently, use branch by abstraction, or evolve contracts in compatible steps**.

## 6. What Makes Up a Reliable CI Pipeline?

### 6.1. The Goal Is Accurate and Timely Feedback

A pipeline must be fast enough that authors still remember their edits, and reliable enough that when it reports errors, the team actually acts. A pipeline taking hours, flipping green/red randomly, or skipping key tests causes branches to linger longer.

Typical check layers:

| Layer | Goal | Usually Appropriate Timing |
| --- | --- | --- |
| **Structure and code hygiene** | Check formatting, lint, configs, compile errors. | Very early on PR or pre-push. |
| **Unit tests** | Guard small rules and algorithms with fast feedback. | On every relevant change. |
| **Integration / contract tests** | Verify APIs, data, and components cooperate properly. | PR and/or mainline depending on risk and runtime. |
| **Security / dependency checks** | Catch vulnerabilities in components/dependencies and policies. | Per policy, both on change and periodically. |
| **Core end-to-end tests** | Verify critical user journeys. | On integrated build, before verification milestones. |
| **Performance, resilience, specialized checks** | Verify specific non-functional risks. | At suitable milestones; not run fully on every commit by default. |

The aim is not shoving every heavy test into step one and making people wait. **Tier checks**: a very fast set for early feedback; deeper checks running in parallel or at integration/release gates. Never skip mandatory checks before a specific decision simply because they run slowly.

### 6.2. Basic Pipeline on PR and Mainline

~~~mermaid
flowchart TD
    A["Change pushed"] --> B["Load config, check code"]
    B --> C["Build + unit tests"]
    C --> D["Required integration / contract tests"]
    D --> E{"Mandatory checks pass?"}
    E -- "No" --> F["PR blocked from merge / needs fix"]
    E -- "Yes" --> G["Review and permission checks"]
    G --> H["Merge to mainline"]
    H --> I["Verify shared integrated version"]
    I --> J{"Mainline stable?"}
    J -- "No" --> K["Prioritize restoring mainline"]
    J -- "Yes" --> L["Safe to continue integrating/delivering"]
~~~

Depending on tooling, steps can run in parallel or different orders; review/approval rules may be independent of the pipeline. What matters is clarity on **who can merge, which checks are mandatory, and actions when checks fail**.

### 6.3. Example GitHub Actions Configuration for a Java Gradle Project

The snippet below **merely illustrates CI check structure**. It assumes the project has Gradle Wrapper, uses Java 21, and configures checks inside the **check** task. Adapt to reality before use:

~~~yaml
name: ci

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  build-and-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - uses: gradle/actions/setup-gradle@v4
      - name: Compile and run configured checks
        run: ./gradlew --no-daemon check
~~~

**Explanation:**

- **pull_request** verifies changes pre-merge; **push to main** checks the actual mainline state.
- **permissions: contents: read** enforces least privilege for jobs needing only code read access.
- **gradlew check** must be configured to run the project's right check set; it does not automatically include all integration, security, or end-to-end tests.
- Action versions, JDK, runner platforms, and pinning mechanisms must follow organizational policy. In supply-chain-sensitive systems, **pinning actions to full commit SHAs**, vetting sources, and controlled updates may be required.
- Never put secrets in logs, grant production privileges to arbitrary PRs, or run untrusted code with sensitive credentials.

Real Java CI pipelines may use Maven, Gradle, GitLab CI, Jenkins, or other solutions. Do not switch tools merely because the example shows GitHub Actions.

### 6.4. Fast Feedback Does Not Come from Caching Alone

Ways to speed up feedback safely:

- Run unit tests and static checks early.
- Split test suites by type and balance parallelism.
- Cache dependencies **safely**, never caching outputs that hide important changes.
- Use reproducible test environments.
- Trim redundant tests while keeping core risk coverage.
- Inspect runner wait time, setup time, and test runtime to fix the real bottleneck.

**Fast yet untrustworthy** is not the goal. If caching yields stale passes or tests depend on order, a green pipeline loses meaning.

## 7. What Bugs Does Automated Testing Help CI Catch?

### 7.1. Three Complementary Test Levels

| Level | Course Enrollment Example | What Is Usually Not Yet Proven |
| --- | --- | --- |
| **Unit test** | A function rejects enrollment when capacity is invalid. | Does not prove two concurrent requests won't exceed capacity on real DB. |
| **Integration / contract test** | API saves data accurately, responses match frontend; tests last-seat race. | Not certain learners understand UI in real browsers. |
| **End-to-end test** | Learner signs in, picks course, enrolls, and sees confirmation. | Does not cover all edge risks, concurrent load, or security bugs. |

**Test pyramid** thinking guides having many fast checks at lower layers and a sensible count of cross-system checks. Do not turn the pyramid into a rigid numerical formula for every project.

### 7.2. An Acceptance Scenario for Real Integration

Gherkin example:

~~~gherkin
Feature: Free course enrollment

  Scenario: Learner enrolls when seats remain
    Given learner A is logged in and not enrolled in course X
    And course X has at least one seat remaining
    When A sends an enrollment request for course X
    Then only one active registration is saved for A
    And A sees a success confirmation message

  Scenario: Resubmitting does not create duplicate registration
    Given A already has an active registration for course X
    When A resends the same enrollment request for course X
    Then the system does not create a second active registration
    And A receives the current registration status

  Scenario: Two learners pick the last seat
    Given course X has only one seat remaining
    When two eligible learners concurrently confirm enrollment
    Then at most one new registration is confirmed
    And total active registrations do not exceed capacity
~~~

Examples describe behavior; they **do not automatically become automated tests** without test code, environments, data, and suitable reproduction setups. Even when the pipeline is green, verify whether real risk cases are actually covered.

### 7.3. Random Failures Must Never Be Ignored

A **flaky test** can yield different outcomes even when software and inputs are essentially unchanged. Common causes:

- Shared test data modified by parallel jobs.
- Dependencies on wall-clock time, run order, time zones, or environment.
- Waiting on async tasks via fixed **sleep** instead of proper synchronization.
- Unstable network, external services, or CI environments.
- Concurrency tests that only intermittently trigger a race bug.

When tests fail frequently, teams easily adopt the habit of clicking **rerun until green** without investigating, eroding CI trust.

A sensible policy:

1. Record failure rates and reproducible failure conditions.
2. Classify product bug, test bug, or environment error based on evidence.
3. Fix the root cause, improve observability, and isolate test data.
4. Only quarantine tests temporarily under transparent decisions, risk review, and a restoration plan; **never skip mandatory checks on core functionality or safety**.

### 7.4. Pre-Merge PR Tests and Post-Merge Checks Both Matter

Checks running on an isolated branch may miss interactions across combined PRs. Thus systems with many concurrent merges should consider testing the **merge result**, using a merge queue, and continuing checks on mainline.

If critical tests run nightly rather than per PR, the team must know **when results become available** and **whether the integrated build counts as deliverable beforehand**. That is a risk and Definition of Done decision, not just pipeline tuning.

## 8. Feature Flags: Integrating Early Without Exposing Features Yet

### 8.1. Why Decouple Merge from Release?

Sometimes a feature needs many small changes, yet the team avoids leaving code on a separate branch for weeks. A **feature flag (feature toggle)** lets code enter mainline under an on/off condition, enabling new behavior only once ready.

For example, an **enrollment cancellation** flow under development:

- New API added compatibly yet not called by regular users.
- Cancellation UI hidden while flag is off.
- Tests verify old and new paths as needed.
- Once the full flow meets standards, enable for a pilot learner group.

**A feature flag is a feature-exposure control**, not proof the feature is complete.

### 8.2. Illustrative Pseudocode

~~~java
// Illustrative, not a complete production implementation.
public EnrollmentResult cancelEnrollment(
        User user, Enrollment enrollment) {
    if (!featureFlags.enabledFor("cancel-enrollment", user)) {
        return EnrollmentResult.unavailable();
    }

    // Must still authenticate, check permissions, and enforce business rules
    // in the server-side execution path.
    authorization.requireCanCancel(user, enrollment);
    enrollmentPolicy.requireCancellationAllowed(enrollment);
    return enrollmentService.cancelSafely(enrollment);
}
~~~

**Security note:** a flag disabled in the UI **is not an authorization boundary**. Users can still invoke APIs directly; the system must enforce authentication, authorization, and business rules in appropriate places regardless of flag state.

### 8.3. Flag Types and Lifecycle Risks

| Flag Type | Example Purpose | What to Watch |
| --- | --- | --- |
| **Release flag** | Hide capability not yet rolled out widely. | Remove once rollout decision completes. |
| **Experiment flag** | Split eligible cohorts to compare experiences. | Requires proper measurement design and privacy protection. |
| **Operational flag** | Disable a path during an incident. | Must verify disable path, data state, and operational permissions. |
| **Permission/entitlement rule** | Define which users are permitted a capability. | Separate authorization rule; never rely on ordinary frontend flags. |

Long-lived flags accumulate **technical debt**: sprawling conditional branches, untestable combinations, uncertainty over live paths. Flags need owners, rationale, review dates, cleanup plans, and testing across risky states.

### 8.4. Can Incomplete Code Merge While Keeping Mainline Healthy?

Incomplete **unexposed** implementation can merge if:

- Existing behavior paths remain unbroken.
- Code still builds and passes mandatory checks.
- New functionality is safely isolated.
- Schema/contract changes remain compatible with live versions.
- Clear plans exist for completion, testing, and flag cleanup.

However, **never call an unfinished feature a Done Increment** if usability and DoD requirements remain unmet. What merged is merely a safe technical integration step.

## 9. Branch by Abstraction: Big Changes via Small Integrations

### 9.1. The Problem When Replacing a Core Component

Suppose a team must replace a tuition-calculation library or overhaul registration storage. Doing it all on a multi-week branch makes integration painful. **Branch by abstraction** introduces a stable interface so **both old and new implementations** can coexist temporarily on mainline.

Typical steps:

1. Identify the contract to keep stable.
2. Introduce a fitting abstraction/interface backed by the old implementation.
3. Build the new implementation in small parts with equivalent tests.
4. Shift consumers under verified conditions and rollback plans.
5. Remove the old implementation and transitional abstraction once no longer needed.

~~~mermaid
flowchart TD
    A["Caller: Enrollment Service"] --> B["Stable enrollment storage interface"]
    B --> C["Old implementation"]
    B --> D["New implementation"]
    E["Controlled selection policy"] --> B
    C --> F["Contract and data tests"]
    D --> F
    F --> G["Migrate gradually, monitor, then clean up old code"]
~~~

This technique carries cost: abstractions add complexity and require equivalence verification. **Do not add abstractions for every small change**. Use it when the cost of a huge branch or abrupt swap exceeds transition costs.

### 9.2. Avoiding Two Sources of Truth

When old and new implementations coexist, decide:

- Which data store is the **source of truth**?
- If reading from both systems, how are discrepancies detected?
- If dual-writing, how are partial failures handled when one side succeeds and the other fails?
- Is switching reversible; is migrated data backward-compatible?
- When is evidence sufficient to retire the old path?

Never assume "having a flag" ensures safety. Data and external side effects may **not be reversible simply by flipping a toggle**.

## 10. CI with Database Changes and API Contracts

### 10.1. Why Do Schemas Complicate Frequent Merges?

If one PR switches code to a new column and immediately drops the old column, live instances or dependent services can crash. CI and short branches encourage incremental edits, which in distributed systems demand a **forward-compatible transition strategy**.

A common pattern is **expand–migrate–contract**:

1. **Expand:** add new structures/contracts without breaking older versions.
2. **Migrate:** update readers/writers or backfill data with consistency checks.
3. **Contract:** remove old structures only after all dependencies have moved and evidence confirms safety.

### 10.2. Example Changing a Status Column

Suppose the registration table has column **status_text** and the team wants a new structure **status_code**. A multi-step change:

~~~sql
-- Illustrative expand step for a suitable database engine.
-- Exact migration syntax and strategy must be verified against the real DB.
ALTER TABLE enrollment
ADD COLUMN status_code VARCHAR(32);
~~~

Subsequent steps might include:

- Ensure old application instances still run with the new column present.
- Update code to read/handle valid statuses during transition.
- Backfill old data in batches or a suitable repeatable mechanism with verification/recovery.
- Add compatibility checks across active versions.
- Monitor for missing or inconsistent data.
- Deprecate and drop **status_text** only once evidence shows nothing still relies on it.

This is not a complete migration plan. Depending on the database engine, adding/migrating columns affects locking, performance, indexes, rollback, and operational obligations. For real data, verify by risk and obtain proper approvals.

### 10.3. Changing APIs Compatibly

Instead of abruptly changing:

~~~json
{"success": true}
~~~

to:

~~~json
{"state": "CONFIRMED", "enrollmentId": "E123"}
~~~

and deleting the old field immediately, consider preserving old contracts temporarily or using versioning, **based on what current clients truly support**. Never assume every client ignores unknown fields or handles new enums.

**Contract tests** between services and clients catch mismatches early. When multiple teams consume an API, change notices, deprecation timelines, and compatibility tests are vital to keeping branches short without breaking the system.

## 11. End-to-End Scenario: CI for Course Enrollment

### 11.1. Context and Goal

A Scrum Team builds an online learning platform. Illustrative **Sprint Goal**:

> Pilot learners can self-enroll in an open free course, receive accurate confirmation, and never create duplicate registrations.

Product Backlog items:

- Learner views courses with available seats.
- Learner submits enrollment and sees success/failure status.
- System handles duplicate enrollments and last-seat contention.
- Support staff look up outcomes per permissions.

The team includes frontend, backend, testing, and integration support. If each specialty holds a separate branch all Sprint, huge edits collide at the end. The team decides to **keep branches short and integrate in small tested steps**.

### 11.2. Planning a Sequence of Small PRs

| Illustrative PR | Narrow Content | How to Keep Merge Safe |
| --- | --- | --- |
| **PR-01** | Add enrollment status data type and compatibility conversion tests. | Does not break live API; unit/contract checks. |
| **PR-02** | API returns enrollment status for the logged-in learner. | Verify permissions, response contract, and data. |
| **PR-03** | Handle enrollment creation with uniqueness constraints. | Integration tests, error states, and retry behavior. |
| **PR-04** | Concurrency control preventing exceeding capacity. | Contention test on suitable DB, verify rollback. |
| **PR-05** | UI calls API and displays confirmation. | Risk-based component/E2E tests; keep old path working until enabled. |
| **PR-06** | Enable flow for pilot users once conditions pass. | Verify integrated build, permissions, monitoring, and release policy. |

This sequence is merely one illustrative split. In reality, the team may pick a **smaller vertical slice** spanning frontend–API–DB right from the start, then broaden coverage. If PR-03 is unsafe without PR-04, the team must **re-slice or isolate behavior** before merging, not rely on a plan table to pretend PRs are independent.

### 11.3. Role of Tests at Each Step

| Scenario | Early Check | Check on Integrated Build |
| --- | --- | --- |
| Enrollment status | Unit/contract tests. | API returns statuses matching current client. |
| Duplicate enrollment | Test idempotency rules at module level. | Send repeated API requests against suitable real DB. |
| Last-seat contention | Test transaction conditions. | Two concurrent requests, assert capacity not exceeded. |
| Authorization | Unit/policy tests. | Call API as another learner and verify rejection. |
| Confirmation UI | Component tests. | Learner journey on integrated build. |

No single test type covers everything. Specifically, testing **two concurrent requests** requires environments and execution coordination capable of reproducing the risk; one happy-path unit test cannot prove data consistency.

### 11.4. A CI Incident During the Sprint

Suppose PR-04 merges into mainline after PR checks pass, yet another concurrently merged change causes mainline integration tests to fail. The team should:

1. **Make the red mainline visible** and identify which check failed.
2. Prioritize people with context and coordination ability to investigate; avoid piling on new PRs atop a broken mainline.
3. Reproduce on the integrated revision, separating product bugs, test data, and infra failures.
4. **Fix quickly or revert the offending change** using permitted safe workflows, never rewriting history carelessly.
5. Rerun mandatory checks and confirm mainline stability.
6. Add tests or merge safeguards to reduce recurrence.

If the error is **over-capacity registration**, disabling the test to turn the pipeline green is wrong. If caused by an unstable test environment, fix execution conditions and maintain transparent verification status.

### 11.5. Sprint End and Definition of Done

In Scrum, the **Definition of Done (DoD)** describes Increment quality state. Developers are accountable for adhering to DoD when creating Increments.

CI provides critical evidence, yet we must distinguish:

- **PR merged:** change entered the shared line.
- **CI green:** configured checks passed on the tested revision.
- **PBI Done / Increment meets DoD:** required quality and behavioral criteria verified.
- **Release:** software delivered to target users per policy.
- **Outcome:** learners actually self-enroll and need less support.

If the enrollment flow still fails concurrency checks, **never call enrollment a Done Increment** just because PRs merged and some jobs turned green. CI is a means to achieve DoD, not a substitute for all business, safety, and operational standards.

## 12. When Mainline Breaks: Prioritizing Flow Recovery

### 12.1. "Keep the Build Green" Is an Action Agreement

A perpetually red mainline prevents members from telling whether failures stem from their change or pre-existing faults. That spawns fix branches, reruns, and waiting.

Teams should establish a **working agreement**:

- When mandatory mainline checks fail, announce clearly and respond per severity.
- People with change context and supporters focus on rapid recovery.
- Have clear authority and process to **revert** or fix safely per policy.
- Do not claim success while mandatory checks remain failing.
- Once recovered, inspect root causes and improve pipelines, tests, or merge safeguards.

Not every minor glitch must freeze an entire organization. Response scale depends on **blast radius, check criticality, and risk**.

### 12.2. Cases to Distinguish

| Incident | Appropriate Handling |
| --- | --- |
| **Build fails to compile** | Prioritize fixing or reverting offending change; do not treat mainline as ready for further integration. |
| **Mandatory unit test fails** | Reproduce and fix; if test is wrong, fix test for verified cause. |
| **Integration test reports wrong data** | Keep quality gate enforced; investigate business logic and data. |
| **CI runner/tool outage** | Surface loss of verification capability, coordinate ops, follow emergency merge policy if any. |
| **Confirmed flaky test** | Investigate non-determinism, apply approved interim handling without skipping core safety. |
| **Vulnerability or leaked secret** | Trigger security response; revoke secrets, contain impact, preserve evidence if needed. |

**Note:** an unverified CI run due to infrastructure failure **differs** from a CI run that executed and passed. Never report green by interpreting "saw no error" when no checks ran.

### 12.3. Reverting Does Not Always Undo Data Effects

Code reverts fairly easily when changes are narrow. Yet **schema changes, written records, emitted messages, payments, or external state** cannot always be undone via git revert.

For high-consequence changes, release design and CI must account for:

- Old/new version compatibility.
- Data migration and rollback.
- Idempotency of repeated jobs.
- Mechanisms to pause or shrink blast radius.
- Monitoring and recovery verification.

Short branches are great for lowering risk, yet **do not replace a recovery strategy**.

## 13. Small Reviews, Fast Collaboration, and Decision Authority

### 13.1. Small PRs Improve Review Quality

A PR containing thousands of unrelated changed lines is harder to inspect than a focused PR with a clear goal and tests. Short branches encourage:

- Choosing one primary change responsibility.
- Separating behavior-preserving refactors from behavior changes when possible.
- Providing reproduction examples or acceptance criteria.
- Explaining API/schema impacts and compatibility plans.
- Linking test results and risk context.
- Using **draft PRs** early only when coordinating before ready to merge.

However, **small PRs do not mean chopping changes until context vanishes**. Balance smallness with independently verifiable completeness.

### 13.2. Reviews Are Knowledge-Sharing Opportunities

Reviewers should ask:

- What behavior or risk does this change serve?
- Does it break contracts or legacy data?
- Which boundary cases are worth testing?
- Are tests reliable and at the right layer?
- What needs monitoring upon deployment?

Avoid turning reviews into arbitrary approval gates lacking clear criteria. Reviewers need time, context, and proper authority; branches waiting days because a single person holds merge approval signals a need to fix **review policy**, not merely tell authors to "code faster."

### 13.3. Pair Programming and Early Testing

XP practices such as **pair programming, TDD, refactoring, and collective code ownership** help small changes maintain quality. Specifically:

- Pairing cuts feedback wait time on tricky parts.
- TDD clarifies behavior before coding when suited to context.
- Test-protected refactoring preserves the ability to slice PRs small.
- Shared understanding reduces reliance on a single expert.

Scrum does not mandate these techniques, yet Developers remain accountable for creating Increments meeting DoD.

## 14. How Does CI Relate to Scrum, Kanban, and XP?

| Perspective | Role of CI and Short-Lived Branches |
| --- | --- |
| **Scrum** | Enables Developers to create one or more Increments per Sprint; catches integration bugs before Sprint Review; protects Sprint Goal and DoD. |
| **Kanban** | Reduces integration/review wait times, caps unmerged branch WIP, and improves cycle time. |
| **XP** | CI is a core technical practice alongside TDD, refactoring, pairing, and small changes. |
| **Lean** | Reduces unintegrated code queues, rework, handoffs, and long feedback delays. |
| **Crystal** | Provides technical infrastructure supporting frequent delivery; controls scale with team size and defect criticality. |

### 14.1. A Scrum Team Can Integrate Multiple Times per Sprint

A Sprint is not a "two-week Git branch." In Scrum, a Sprint can produce multiple Increments, and Increments can be released before Sprint Review. Developers must be able to integrate and test frequently **during the Sprint**, not wait until the last day to merge.

A Sprint Goal can be met through many small PRs. **Count of merged PRs is not a measure of the Sprint Goal**, which speaks to product value and capability rather than Git state.

### 14.2. Kanban Exposes Integration Bottlenecks

Reference workflow:

~~~mermaid
flowchart LR
    A["Ready"] --> B["Developing"]
    B --> C["Review / CI"]
    C --> D["Integrated"]
    D --> E["Verify / Release per policy"]
    E --> F["Done"]
    C -. "Fix / rework" .-> B
    D -. "Red mainline" .-> C
~~~

Teams must define **Started/Finished** and transition rules, avoiding treating **Integrated** and **Done** as synonyms when verification or release requirements remain unmet. Items stalled in review/CI are still **WIP** if Started but not yet Finished.

### 14.3. Early Technical Feedback Still Requires User Feedback

CI only confirms whether checks **written and executed** pass. An enrollment flow may pass every test while learners still misunderstand the "enrolled" message.

Therefore, after integrating and meeting delivery standards, gather feedback **from users or relevant stakeholders** to verify value. CI reduces technical latency; it does not replace product-need validation.

## 15. Measuring the Effectiveness of CI and Short-Lived Branches

### 15.1. Useful Measures

| Measure | Reference Definition | Question |
| --- | --- | --- |
| **Branch age / branch lifetime** | Time from branch creation/work start to merge/close per convention. | Are branches lingering too long due to size or review waits? |
| **PR size** | Change scope, e.g., file count / diff size in context. | Are PRs narrow enough to review and verify? |
| **PR review waiting time** | Time from ready-for-review to feedback/merge per convention. | Is there a review bottleneck? |
| **CI feedback time** | Time from push/PR event to needed check results. | Is feedback early enough to support small changes? |
| **Mainline health** | Status and duration of mandatory mainline check failures. | Is the shared line reliable enough for ongoing integration? |
| **Change failure / post-integration bugs** | Count/rate of changes causing issues per agreed definition. | Are we speeding up by sacrificing quality? |
| **Work item age / cycle time** | How long items remain unfinished or take to finish in workflow. | Are items waiting excessively on review/CI/verification? |
| **Deployment lead time** | Time from chosen change milestone to deployment per convention. | How fast do changes reach target environments? |
| **Deployment frequency** | Cadence of software deployments per defined environment/scope. | Is capability to deliver software improving? |
| **User outcomes** | Learners self-enroll successfully, incident or support-ticket counts. | Does technical capability produce real value? |

Never use **commit counts, PR counts, or lines of code** to rank individuals. Someone fixing a subtle data bug may make fewer commits than someone editing copy while providing far greater protective value.

### 15.2. Example of Reading Branch Age

Suppose eight recent feature branches had merge ages (calendar days):

~~~text
0.5 ; 1 ; 1 ; 1.5 ; 2 ; 2 ; 3 ; 7
~~~

The **median** is the average of the two middle values:

\[
\frac{1.5 + 2}{2}=1.75\ \text{days}.
\]

One branch lasting **7 days** stands out from the rest; investigate why: oversized PR, external dependency, absent reviewer, slow pipeline, or an experiment needing extra time? **Do not assume the branch author performed poorly.**

For forecasting, inspect **distributions by work type**, sufficient data volume, and consistent milestone definitions. A good median does not eliminate the risk of a few huge outlier branches.

### 15.3. Balanced Metric Interpretation

Suppose a team cuts median review wait from 2 days to 0.5 days while post-deployment defects climb. That is **not an unqualified improvement**. Reviews may have turned superficial, tests may miss risks, or work mix may have shifted.

Conversely, more red CI runs may result from **adding tests that catch bugs prior to production**, not necessarily system degradation. Examine detection timing, severity, recovery time, and actual defects.

**Metrics serve flow and quality improvement**, not superficial reporting targets.

## 16. Common Anti-Patterns

| Anti-Pattern | Consequence | Adjustment |
| --- | --- | --- |
| **Having a pipeline yet merging at Sprint end** | Late integration errors, hard to build Increments. | Slice PRs small and integrate frequently. |
| **Thousand-line PRs with unrelated edits** | Hard/slow reviews, hard to locate bugs. | Split changes by intent and verification risk. |
| **Keeping separate branches for weeks to "stay safe"** | Mainline drift and painful large merges. | Use flags/abstractions and compatible changes when helpful. |
| **Testing branches without checking mainline** | Two green PRs can break each other after merge. | Verify integrated builds, merge queues, or mainline CI. |
| **Clicking rerun on flaky tests until green** | Erodes CI trust, masks real defects. | Investigate and fix flakiness responsibly. |
| **Disabling critical tests to make a merge deadline** | Quality drops, risks hit users. | Protect mandatory standards; update forecasts if needed. |
| **Calling green CI "feature Done"** | Lacks full behavioral/DoD proof. | Separate PR, integration, Increment, release, and outcome. |
| **Using feature flags instead of access control** | Users can call hidden APIs directly. | Enforce server-side authn/authz; flags only control rollout. |
| **Never cleaning up old flags** | Tangled conditional paths, hard to test/maintain. | Assign owners, review dates, and cleanup plans. |
| **Breaking-compatibility schema edits in one shot** | Live versions, dependent services, or rollouts crash. | Expand–migrate–contract and contract tests. |
| **Green PRs waiting days for approval** | Branch age and drift from main grow. | Improve review policy, backup reviewers, and flow. |
| **Mainline red yet everyone keeps pulling new work** | Unverifiable edits pile up, defect debt grows. | Prioritize restoring shared line per policy. |
| **Counting commits/PRs as individual performance** | Artificial splitting, dropped quality. | Measure flow, reliability, value, and usable outcomes. |
| **Integrating often without user feedback** | Quickly perfecting unneeded features. | Deliver valuable slices and test hypotheses. |
| **Assuming rollback is just git revert** | Leaves data and external side effects unhandled. | Design recovery strategies for schemas and side effects. |

## 17. Adoption Roadmap for Teams Starting CI

### Step 1 — Baseline Current State

Agree on how to measure branch lifetime, review wait time, pipeline duration, mainline status, and integration defects. Document baselines for later comparison. No huge dashboard is needed immediately; trustworthy data beats chart volume.

### Step 2 — Define Mainline and Protection Rules

Ensure the team knows what the shared line is, who can merge, which checks are mandatory, and how to fix or revert failures. For systems with sensitive data, maintain organizational permissions and controls.

### Step 3 — Make the Basic Pipeline Reliable

First build repeatable compilation and essential unit/integration tests. Address flakiness and test-data isolation. A hypothetical future perfect pipeline does not compensate for an unbuildable mainline today.

### Step 4 — Pick One Small Backlog Slice

Select a narrowly scoped valuable item. Align on acceptance criteria, risks requiring tests, and a plan to split into safe-to-merge steps.

### Step 5 — Trial Short Branches and Early Reviews

Keep PRs small, open reviews early, pair on cross-component changes, and integrate once criteria pass. For longer-horizon features, consider flags, abstractions, or compatible migrations rather than hoarding code on multi-week branches.

### Step 6 — Verify Mainline Post-Integration

Watch mainline checks, address errors quickly, and confirm behavior against the shared product. Maintain test evidence and known unverified gaps.

### Step 7 — Deliver Increment and Gather Feedback

Assemble small changes into a product capability meeting DoD and deliver per policy. Gather user/PO feedback to adapt the backlog.

### Step 8 — Improve Cadence and Quality

After a few cycles, inspect branch age, review waits, pipeline reliability, post-release bugs, and cycle time. Pick one clear bottleneck, run a small experiment, measure, and keep or adjust.

## 18. Practice Exercises

### Exercise 1 — Distinguishing Continuous Integration from Mere Test Automation

Three teams operate differently:

1. Team A runs unit tests on every commit on separate branches, merging only at month-end.
2. Team B routinely merges small changes daily, running automated builds and tests on the integrated build.
3. Team C merges daily without running checks; mainline frequently fails to compile.

**Question:** Which team is closer to effective CI? What are the other two missing?

**Hint:** **B** demonstrates both frequent integration and automated verification. A automates tests yet delays integration feedback; C merges frequently yet lacks mainline quality protection.

### Exercise 2 — Splitting a Large Branch into Safe Changes

A branch implementing "Learners self-cancel enrollment" is 12 days old and contains:

- Adding new database fields.
- Changing the enrollment API.
- Adding a cancel button on web.
- Integrating confirmation email sending.
- Changing capacity-update mechanics.

Propose splitting into **at least four PRs** integrable in sensible order. For each PR, state conditions preserving live compatibility. When are feature flags or branch by abstraction needed?

**Hint:** expand schema compatibly, introduce safe API contract, implement tested cancellation logic behind a flag, add UI, verify integrated flow, then enable. Never merge a PR that breaks builds or permissions just because follow-up PRs "are coming next."

### Exercise 3 — Green PRs Yet Red Mainline

Two PRs pass tests against the same old mainline. PR A updates the API response; PR B updates frontend to rely on the old shape. Both pass independently. After sequential merges, the shared build fails.

**Questions:**

1. Why could Git merge without conflicts while the product broke?
2. Which checks should run at merge/mainline points?
3. Which risk does a merge queue reduce?
4. How does the team handle red mainline without accumulating more bugs?

**Hint:** this is a **semantic/contract conflict**. Contract and integration checks on predicted merge results are needed; merge queues test PR combinations sequentially; prioritize restoring mainline and adding checks preventing recurrence.

### Exercise 4 — Does Green CI Mean Done?

An enrollment feature merged into main. Pipeline passed 90 unit tests, yet:

- No test covers two learners competing for the last seat.
- Permissions against viewing another person's registration were not checked.
- The UI currently displays mock data.
- DoD requires an end-to-end flow on the integrated build.

**Question:** Can the enrollment Increment be called Done? List missing evidence.

**Hint:** no. Concurrency, authorization, and real UI–API–data integration are required per DoD. Unit test count cannot substitute for missing risk checks.

### Exercise 5 — Feature Flags and Access Control

A team hides the "Cancel enrollment" button when the flag is off, yet the backend still lets anyone call the endpoint to cancel someone else's enrollment.

**Task:** Identify two thinking errors and propose a safer design.

**Hint:** frontend flags do not protect APIs; backend lacks authorization. Enforce server-side authn/authz, business constraints, and flag states properly; test unauthorized calls, not just hidden buttons.

### Exercise 6 — Risk-Based Pipeline Design

A Java team has these checks:

| Check | Illustrative Time | Characteristics |
| --- | ---: | --- |
| Compile + unit tests | 2 min | Relevant to most changes. |
| Contract tests | 4 min | Catches API compatibility errors. |
| Concurrent enrollment test on integration DB | 6 min | Critical to enrollment flow. |
| Full-system end-to-end | 25 min | Broad; some scenarios may overlap. |
| Deep security scan | 18 min | Required per change/deployment policy. |

**Question:** How to provide early feedback while protecting key risks? Which checks can run in parallel, and which are mandatory pre-merge or pre-release?

**Hint:** run compile/unit early, contract and critical data checks in parallel where environments allow; tier E2E and scans per policy; enforce required evidence ahead of corresponding decisions. Do not push all slow checks "post-release" when DoD/risk demands early verification.

### Exercise 7 — Measuring Long Branches Without Blame

Recent branch ages (days) match section 15: **0.5; 1; 1; 1.5; 2; 2; 3; 7**.

**Tasks:**

1. Calculate median branch age.
2. Give at least three hypotheses for why one branch lasted 7 days.
3. Propose one small improvement with clear measurement.
4. State one risk of forcing every branch to merge within two days.

**Hint:** median is **1.75 days**. Long branches may stem from slow reviews, schema/API dependencies, large PRs, or CI flakiness. Trial backup reviewers or smaller PRs while tracking wait times and defects. Forcing merges by day count can pressure members to drop tests and destabilize mainline.

### Exercise 8 — When Reverting Is Insufficient

A new version writes data in a new structure and sends confirmation emails to learners. Post-release, the team finds a bug and wants to revert the commit.

List:

- External effects a code revert cannot retract.
- Evidence to gather before recovery.
- Compatibility or compensating mechanisms potentially needed.
- How to adjust CI/release workflows to reduce similar risks.

**Hint:** persisted records, sent emails, side effects, and clients using the new API persist after a code revert. Requires schema strategy, rollback/remediation and authorized communication, migration testing, and post-release monitoring.

## 19. Checklist for Adopting CI and Short-Lived Branches

### Branching and Collaboration Conventions

- [ ] Team knows which **mainline/trunk** is the shared integration target.
- [ ] Feature branches stay narrow, prioritizing frequent integration.
- [ ] Clear merge, review, access-permission, and branch-protection policies exist.
- [ ] PRs are small enough to understand and verify, not split until non-functional.
- [ ] Large changes are split safely via flags, abstractions, or compatible contracts when appropriate.
- [ ] Changes are verified against the latest mainline or predicted merge build.
- [ ] Branches are not kept open long due to review/CI bottlenecks without addressing the bottleneck.

### Pipeline and Quality

- [ ] Automated builds are repeatable in suitable environments.
- [ ] Fast checks give early feedback; deep checks sit at proper risk gates.
- [ ] Critical tests use independent data with minimal random dependencies.
- [ ] Checks also run on mainline post-merge, not solely on isolated PRs.
- [ ] Failing tests are not bypassed via reruns or arbitrary disabling.
- [ ] Secrets, pipeline permissions, and external dependencies are managed safely.
- [ ] Team knows who addresses a red mainline and when to fix vs. revert.
- [ ] Green CI is never conflated with an Increment meeting full DoD.

### Delivery and Improvement

- [ ] API, data, and UI behaviors remain compatible across deployment steps.
- [ ] Plans exist for schema migrations, rollbacks, and side effects when needed.
- [ ] Feature flags have owners, enable criteria, and cleanup plans.
- [ ] Integrated builds are verified before claiming usability.
- [ ] Team collects user feedback following valuable Increments.
- [ ] Branch age, review waits, CI duration, mainline health, and post-release defects are tracked.
- [ ] Metrics drive system improvements rather than individual ranking.
- [ ] As integration frequency increases, quality and safety are preserved or improved.

This checklist is a discussion tool, not a replacement for the Scrum Team's **Definition of Done**, organizational quality rules, or industry/safety obligations. Teams can start with a few top bottlenecks and improve continuously.

## 20. Takeaways

**Continuous Integration** is the practice of **frequently bringing small changes into the shared codebase and automatically verifying the integrated build**. **Short-lived branches** reduce divergence between active versions, surfacing conflicts, contract bugs, and data mismatches earlier.

A green pipeline **does not prove by itself** that a feature meets all behaviors, safety, or user value. Teams must distinguish **commit, PR, merge, Increment, release, and outcome**, while upholding mandatory completion standards and controls.

Techniques like **feature flags, branch by abstraction, expand–migrate–contract, contract testing, small reviews, and merge queues** support early integration when products carry dependencies. Yet every technique requires clear boundaries, tests, and cleanup or recovery plans.

CI aligns well with Scrum, Kanban, XP, and Lean thinking by reducing **feedback latency and work in progress**. The goal is not generating high commit or PR counts, but **keeping the shared product reliable so the team can deliver small Increments, learn fast, and change safely**.

### Key Terms

| Term | Meaning |
| --- | --- |
| **Continuous Integration (CI)** | Frequent integration of changes into a shared development line, verified automatically. |
| **Mainline / trunk** | Primary development branch/line shared by the team. |
| **Short-lived branch** | Development branch existing briefly to bring a narrow change into the shared line. |
| **Trunk-based development** | Development style emphasizing frequent trunk integration via controlled commits or very short branches. |
| **Feature branch** | Temporary branch serving a product change or capability. |
| **Pull Request (PR)** | Proposal to review and integrate changes per source-control workflow. |
| **Build pipeline** | Automated job sequence creating/verifying software builds. |
| **Unit test** | Testing a small unit of logic in relative isolation. |
| **Integration test** | Testing collaboration across real components or services. |
| **Contract test** | Verifying communication agreements between API/service producers and consumers. |
| **Flaky test** | Test producing inconsistent outcomes under essentially equivalent conditions. |
| **Merge queue** | Mechanism ordering and verifying changes against the predicted integrated build before merge. |
| **Feature flag** | Mechanism toggling or scoping capabilities per rollout/experiment policy. |
| **Branch by abstraction** | Using a transitional abstraction layer to swap implementations via small integrated steps. |
| **Expand–migrate–contract** | Changing schemas/contracts via compatible expansion, migration, then retiring old structure. |
| **Idempotency** | Property ensuring repeated execution of a request causes no unintended duplicate side effects. |
| **Definition of Done (DoD)** | Commitment describing the Increment's required quality state in Scrum. |
| **Continuous Delivery** | Keeping software releasable via a defined, reliable process. |
| **Continuous Deployment** | Automatically deploying verified changes to production per policy. |
| **Branch age** | Duration a branch has existed or remained open per stated measurement rules. |
| **Cycle time** | Elapsed time from Started to Finished for a workflow item. |
| **Work in Progress (WIP)** | Items started but not yet finished. |
| **Increment** | Integrated, usable product addition meeting completion standards. |

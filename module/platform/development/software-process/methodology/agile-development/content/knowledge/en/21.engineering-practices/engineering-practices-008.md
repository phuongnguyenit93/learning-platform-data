# Build, Test, and Quality-Check Automation

A development team might finish coding the "Learner registers for a workshop" user story in just two days, yet wait several more days for others to build, test, review, and catch an authorization bug. When every small change must pass through multiple manual steps, feedback costs rise; the team tends to batch edits into huge releases and discover issues too late.

**Automating builds, tests, and quality checks** establishes a repeatable verification chain so the team learns early whether code compiles, verified behaviors still hold, and changes violate required standards. Paired with **Continuous Integration (CI)**, this forms the technical foundation enabling Agile to deliver software incrementally, get early feedback, and improve continuously.

However, **a green pipeline does not guarantee the product is safe or valuable**: tools only check what was configured, whereas user needs, design, unknown risks, and operational conditions still require human judgment. This lesson belongs to the **Engineering Practices** chapter of the **AGILE_DEVELOPMENT** module and connects directly to user stories, backlogs, Scrum, Kanban, and XP practices such as TDD, CI, and refactoring.

## 1. Learning Objectives

After studying this lesson, you can:

1. Distinguish **build automation, test automation, static analysis, quality gates, CI, and CD**.
2. Explain why early technical feedback reduces rework and supports delivering small Increments.
3. Design a build workflow with traceable inputs, tools, dependencies, and artifacts.
4. Select test layers suited to logic, integration, data, security, and user journeys.
5. Read an illustrative Java/Gradle pipeline, identifying which checks actually run versus which require explicit configuration.
6. Handle red builds, flaky tests, discovered vulnerabilities, or exposed secrets.
7. Propose risk-based quality gates without treating coverage as an absolute quality certification.
8. Design improvement experiments for pipeline speed and reliability, combined with evidence from real product usage.

## 2. What Problems Does Automation Solve for an Agile Team?

Software changes constantly: fixing defects, adding rules, refining UI, upgrading dependencies, and integrating providers. If a change's outcome is only verified at Sprint end, all subsequent work may rest on false assumptions.

Automation helps:

- **Catch bugs early:** An authorization test fails immediately on the relevant change.
- **Reduce repetitive steps:** The exact same compile and check steps run consistently.
- **Keep integration cadence:** Developers quickly learn whether changes conflict with shared code.
- **Clarify completion state:** A PBI skipping mandatory checks is not marked Done merely because code merged.
- **Cut wait times:** No need to wait for someone to remember running packaging commands or sending results manually.
- **Provide decision evidence:** Product Owner and Developers see what limitations an Increment still has.
- **Increase changeability:** With trustworthy tests, the team can refactor and respond to new needs more safely.

### 2.1. Late Feedback Expands Investigation Scope

Suppose a seat-reservation edit causes a duplicate-enrollment bug.

| When Detected | Likely Follow-Up Work |
| --- | --- |
| In local unit tests | Fix rule right near the recent edit |
| In pull-request CI | Identify commit, coordinate reviewer, fix and rerun |
| In end-of-Sprint integration testing | Investigate multiple changes, fix dependencies, and regression-test |
| Post-release | Remediate data, support users, handle incident, patch system |

This table illustrates **a common tendency**, not a fixed cost law. Early feedback's primary value is **shrinking the work built atop an undetected defect**.

## 3. Distinguishing Verification Activities

| Activity | Primary Question | Typical Output | Limitation |
| --- | --- | --- | --- |
| **Build automation** | Can it compile/package from defined inputs? | JAR, image, bundle, build log | Does not prove business logic is right |
| **Automated testing** | Do described behaviors still pass? | Pass/fail outcomes and test reports | Covers only tested cases |
| **Static analysis** | Do code and configs match rule-based bug/risk patterns? | Findings from linters or analyzers | Produces false positives and has detection limits |
| **Formatting** | Does code follow presentation conventions? | Format/lint results | Does not judge value or overall design |
| **Security/dependency checks** | Are there signs of vulnerabilities, secrets, or risky dependencies? | Findings list and severity levels | Does not certify zero vulnerabilities |
| **CI** | Are changes integrated frequently and verified early? | Check status tied to commit | Does not automatically release to production |
| **Quality gate** | Are criteria met to merge, produce artifacts, or release? | Pass/fail per policy | Does not replace expert judgment |
| **Continuous Delivery/Deployment** | How can qualified artifacts be delivered/deployed? | Release candidate or deployment | Does not exempt approvals, security, or ops |

**Do not claim "we have CI" solely because a server runs a nightly build.** CI also encompasses the habit of integrating small changes, reviewing results early, and reacting when the shared branch breaks.

### 3.1. Basic Feedback Flow

~~~mermaid
flowchart LR
    A["User story and small change"] --> B["Local checks"]
    B --> C["Commit / pull request"]
    C --> D["Build + tests + static checks"]
    D --> E{"Meets required conditions?"}
    E -->|"Not yet"| F["Diagnose failure, fix, and rerun"]
    F --> B
    E -->|"Yes"| G["Integrate into shared branch"]
    G --> H["Broader verification and artifact"]
    H --> I["Quality-compliant Increment"]
    I --> J["User and operational feedback"]
    J --> A
~~~

The diagram is an **illustrative model**. A team might run integration tests pre-merge, on the main branch, or in a pre-production environment depending on risk. What matters is knowing **which step guards which decision**, rather than copying a tool diagram verbatim.

## 4. Build Automation: Same Inputs, Traceable Results

A good build does not rely on "it works on my machine." The team must control inputs:

1. **Source code:** Specific commit/tag, without relying on untracked local files.
2. **Toolchain:** Compatible JDK, Gradle/Maven, compiler, and plugin versions.
3. **Dependencies:** Libraries and registries, update rules or version locking.
4. **Build configuration:** Influential parameters must be explicit; secrets stay out of the repo.
5. **Environment:** OS, architecture, time zone, locale when affecting outcomes.
6. **Artifact:** Name, version, hash, or identifier tracing back to code and the producing process.

**Repeatability** need not mean **bit-for-bit identical** in every project: timestamps or environment metadata can alter artifact bytes. If byte-level reproducible builds are required, control those variance sources.

### 4.1. Gradle Command Examples for a Java Project

~~~bash
# Clean build using Gradle Wrapper if configured in the project.
./gradlew --no-daemon clean build

# Run unit tests registered in the task graph.
./gradlew --no-daemon test

# Run verification tasks wired into the check lifecycle.
./gradlew --no-daemon check
~~~

In standard Gradle Java-plugin projects, **build** typically depends on **assemble** and **check**; **check** depends on **test**. Additional test suites or analyzer plugins **only run when properly configured and wired into tasks**. Thus do not blindly run all three commands back-to-back as if they were three independent layers without understanding the task graph.

These are **documentation examples**, not implying any particular repo already has the wrapper, plugins, or JDK ready. On Windows, **gradlew.bat** may be used per project configuration.

### 4.2. Dependency Management for Reliable Builds

- Pin or govern plugin and library versions per organizational policy.
- Avoid uncontrolled dynamic dependencies on critical build paths.
- Use trusted repositories and verify integrity when required.
- Evaluate dependency locking/verification rules when the stack supports them.
- Inspect external download scripts before executing.
- Never store credentials in source code, build logs, or artifacts.
- Recognize that caching boosts speed yet does not replace source verification.

### 4.3. Diagnosability Is Also Build Quality

When CI turns red, Developers need to know:

- Which commit and environment ran?
- Did the error come from compiler, dependency, test, tool, or infra?
- Which report and log show the primary failure?
- Can it be reproduced in an equivalent verification environment?
- Who will fix it or restore the shared branch to trust?

A pipeline showing only a red icon without context **increases wait times and degrades feedback value**.

## 5. Automated Testing: Not Every Test Has the Same Purpose

| Test Type | Risk to Check | Workshop Example | Note |
| --- | --- | --- | --- |
| **Unit test** | Rules within a code unit | Is learner eligible to join? | Fast, yet may mock real dependencies |
| **Component/service test** | Behavior of one component | Does service return accurate registration result? | Needs suitable fixtures |
| **Integration test** | Interaction among real components | Do two concurrent requests exceed capacity? | Requires data store and environment control |
| **Contract test** | Both sides share API interface understanding | Does notification service receive right payload? | Does not replace full-flow E2E |
| **End-to-end test** | User journey across layers | Sign in, enroll, view status | Slower, sensitive to UI/environment |
| **Performance/load test** | Response times and capacity under load | Burst registrations when class opens | Needs representative workload |
| **Security test** | Improper access, unsafe config, leaked data | B cannot view A's registration | No test covers all attacks |
| **Accessibility test** | Usability across diverse accessibility needs | Register button operable via keyboard | Needs supplementary manual evaluation |
| **Smoke test** | Can deployed build still perform basic actions? | Workshop status API still responds | Does not replace full regression |

### 5.1. Risk-Based Testing Strategy

Do not start with "how many tests must we have?". Determine:

1. Which behavior has the highest impact if wrong?
2. Could bugs emerge in logic, data transactions, permissions, integration, or UX?
3. Which test layer gives an **early, accurate, and trustworthy** signal?
4. Which scenarios need realistic environments or expert review?
5. Which parts cannot be automated yet and require supplementary verification policies?

For the last-seat registration rule, **unit tests with a mock repository cannot prove safe concurrent transactions**. The team must test against the real storage/transaction mechanism while reviewing design and data constraints.

## 6. Acceptance Test Example for the Workshop Registration Story

**User story:** As an eligible learner, I want to register for a workshop with seats remaining so I receive reliable confirmation.

~~~gherkin
Feature: Workshop registration

  Scenario: Successful registration when seats remain
    Given workshop W has one seat remaining
    And learner A is eligible
    When A registers for workshop W
    Then A's registration is confirmed
    And confirmed seats do not exceed capacity

  Scenario: Two requests compete for the last seat
    Given W has exactly one seat remaining
    And both A and B are eligible
    When A and B submit requests nearly concurrently
    Then the system confirms at most one new registration
    And each request receives a clear outcome

  Scenario: Protecting registration data
    Given A has a registration in workshop W
    When B requests to view A's registration
    Then the system denies unauthorized access
~~~

These Gherkin scenarios **are not self-executing tests** without step definitions, fixtures, system wiring, and CI triggers. Clarify who owns verifying each scenario and its test data.

### 6.1. Mapping Scenarios to Test Layers

| What to Verify | Fast Check | System Check |
| --- | --- | --- |
| Registration eligibility | Policy unit tests | API with real identity in test environment |
| Preventing duplicates | Sequential check logic | Data-store unique constraint and transactions |
| Preventing over-capacity | Capacity rule | Parallel request test against real storage mechanism |
| Viewing-permission control | Policy unit tests | Two real accounts calling endpoint |
| Status notifications | Mapping and message templates | Journey/accessibility testing |

**Concurrency testing must genuinely create nearly concurrent requests**, not just run two sequential steps. Even if a multi-threaded test passes repeatedly, it remains evidence under tested conditions; the team also needs data-consistency analysis and post-release observability.

## 7. TDD and the Red – Green – Refactor Cycle

**Test-Driven Development (TDD)** is commonly described in three steps:

1. **Red:** Write a test expressing desired behavior and see it fail for the right reason.
2. **Green:** Write just enough code to satisfy the behavior.
3. **Refactor:** Improve design while tests keep confirming behavior stays intact.

TDD delivers fast feedback and creates safer conditions for changing code. It also reinforces XP values: **communication via examples, simplicity in design, early feedback, courage to change, and respect for maintainers**.

### 7.1. Limits to Remember

- Green tests do not prove all requirements were understood correctly.
- Unit tests do not replace integration tests for real databases or APIs.
- Over-mocking can end up testing mock behavior rather than critical system behavior.
- Never write assertion-free tests merely to boost coverage.
- Updating tests when real requirements change is valid; editing tests to hide bugs is not.

## 8. Making the Test Suite Trustworthy

| Property | Rationale | Practical Example |
| --- | --- | --- |
| **Clear expectations** | On failure, immediately know which rule broke | Test name states behavior and expected outcome |
| **Independent** | Avoid execution-order dependencies | Isolated test data, proper cleanup or transactions |
| **Deterministic where possible** | Reduce random failures | Control clocks, random seeds, and environment |
| **Fast at the right layer** | Enables frequent runs | Unit tests do not boot the entire app unnecessarily |
| **Realistic where needed** | Catches dependency-communication defects | Integration tests with matching database |
| **Diagnosable** | Cuts debugging time | Clear expected/actual diffs, contextual logs |
| **No data leaks** | Avoids exposing sensitive data in logs/tests | Use synthetic data, mask secrets |
| **Maintained** | Prevents stale tests | Update fixtures and thresholds with real changes |

### 8.1. Async Tests Need Condition-Based Waiting

~~~text
Weak approach:
  Send async processing request
  Fixed sleep 5 seconds
  Assert result

Better approach:
  Send request
  Wait on observable condition with clear timeout
  If expired, report status and diagnostic info
~~~

Fixed sleeps easily create flakiness across fast vs. slow runners. **Condition polling with reasonable timeouts** is generally more reliable, though polling frequency must be bounded to avoid load spikes or masking an excessively slow system.

## 9. Flaky Tests: When Signals Lose Trust

A **flaky test** may alternate between pass and fail with unchanged inputs and expectations. Common causes:

- Flawed async synchronization, race conditions in tests or code.
- Shared data across parallel, unisolated test runs.
- Unstable networks, external services, or CI environments.
- Dependence on wall-clock time, time zones, locales, randomness, or run order.
- Resource constraints triggering timeouts.
- Inconsistent fixture setup/teardown.

### 9.1. Why Not Just Retry Until Green?

Rerunning can supply diagnostic info, yet **treating a post-retry pass as hiding the initial failure** erodes team trust in the pipeline. Worse, intermittent failures may expose real concurrency defects.

A pragmatic policy:

1. Record test name, failure rate, timing, and contextual logs.
2. Classify risk: product defect, test defect, or infra issue?
3. Assign an owner and remediation goal.
4. If temporary quarantine is unavoidable, document which evidence is lost and substitute checks.
5. Set a deadline to restore the test to the main check path.
6. Monitor flaky rates after fixing; do not judge from one green run.

**Never delete security or data-correctness tests simply because they spoil reports.**

## 10. Static Analysis and Code-Quality Checks

Not every issue requires running the application to detect. Static analysis and rule checks can catch:

- Syntax, type issues, or risky null scenarios.
- Unused variables, convoluted branches, code smells.
- Coding convention or module/layer architecture violations.
- Unsafe API usage patterns.
- Policy-deviating configurations or infrastructure as code.
- Committed tokens, access keys, or sensitive strings.

### 10.1. Example Tool Categories in Java Projects

| Check | Illustrative Tool | Value and Limitation |
| --- | --- | --- |
| **Formatting** | Java/Gradle formatter | Cuts style debates; does not ensure good design |
| **Style/lint** | Checkstyle | Enforces conventions; depends on ruleset |
| **Static bugs** | PMD, SpotBugs | Finds certain bug patterns; may yield false positives |
| **Architecture** | Module/class dependency tests | Protects intentional boundaries; requires clear policy |
| **SAST** | Stack-appropriate security scanner | Spots certain flaw patterns; cannot catch all attacks |
| **Secret scanning** | Git/CI-integrated scanner | Catches leaked credentials; does not replace secret management |

Tool names are **examples**, not mandates to install all of them. Plugins or tasks do not automatically run in Gradle until configured and wired into the verification lifecycle.

### 10.2. Handling Warnings by Risk

A warning may be a **true positive**, **false positive**, or need **further investigation**. Do not silence all warnings by disabling rules. When granting an exception, record:

1. Rationale and evidence.
2. Narrowest possible scope.
3. Authorized approver.
4. Review expiration date.
5. Mitigating controls if needed.

## 11. Security and Supply-Chain Checks in the Pipeline

A build can contain accurate business logic while still carrying risks from dependencies, configs, or overly permissive pipelines.

### 11.1. Controls That Can Be Added

- **Software Composition Analysis (SCA):** Checks dependencies for known vulnerabilities.
- **SAST:** Analyzes risky code patterns.
- **Secret scanning:** Detects credentials committed into the repository.
- **Container scanning:** If using images, inspects base images and packages.
- **Config/IaC scanning:** Catches improper network or permission policies.
- **Dependency licensing:** Checks license constraints where needed.
- **Behavioral security tests:** Authorization, injection, data exposure, critical logic flaws.
- **Expert assessment:** Handles risks scanners cannot fully comprehend.

### 11.2. A CVE Is Not a Number for Mechanical Action

When a scanner reports a CVE, ask:

1. Is the exact version in use genuinely affected?
2. Does the application reach the exploitable code path?
3. Is a safe patch or mitigation available?
4. Which artifact is released and who is impacted?
5. Who has authority to decide residual risk?
6. When is re-evaluation scheduled if it cannot be fixed immediately?

Do not ignore warnings merely because "we haven't been attacked yet," yet avoid blindly blocking all changes without evaluating applicability.

### 11.3. Securing CI Itself

- Grant **least privilege** to CI tokens.
- Never pass production secrets to jobs executing untrusted external PR code.
- Separate PR verification jobs from privileged deployment jobs.
- Control action/plugin versions; critical systems may pin verified commit SHAs.
- Never print secrets, real data, or tokens in test reports.
- Protect branches and release environments proportionally to risk.
- Trace artifacts and dependency provenance.

**A pipeline that runs security scans yet leaks deployment credentials remains an insecure pipeline.**

## 12. Quality Gates: Conditions to Proceed

A **quality gate** is the set of criteria required before an action such as merging, producing an artifact, or releasing.

| PR Gate Condition | Evidence | Reaction on Failure |
| --- | --- | --- |
| Build succeeds | Compiler and build tasks | Fix code or investigate infra |
| Mandatory tests pass | Pass/fail reports | Block merge until resolved per policy |
| Appropriate formatting/static checks pass | Tool reports | Fix or document justified exception |
| No leaked credentials | Secret scanner | Remediate secret, revoke if exposed |
| Unacceptable security findings handled | Analysis / risk acceptance | Fix or obtain authorized decision |
| Qualified/skilled reviewer approval | Review sign-off | Add technical or business review |
| Data items have suitable checks | Migration tests/plans | Add evidence, rollback plans as needed |

Not every heavy check must run on every PR. A project can separate **PR**, **artifact**, and **release** gates with distinct scopes. Policy must specify **which milestone needs which evidence**.

### 12.1. Do Not Turn Coverage into a Quality Certificate

A module with 95% line coverage can still miss key assertions, skip concurrency, or test the wrong requirement. Coverage shows code executed during tests; it **does not fully measure correctness**.

Coverage can help:

- Spot newly added code lacking verification.
- Reveal skipped error-handling branches.
- Pair with mutation testing or test-quality reviews where helpful.
- Track trends over time under consistent measurement.

Never use raw percentages as individual KPIs or substitutes for risk assessment.

### 12.2. Gates Need Exception Rules

A trustworthy gate answers:

- Which risk does it protect?
- When red, who can investigate?
- If infra fails, how is it handled?
- Who approves exceptions, with what evidence, and for how long?
- How are temporarily bypassed checks restored?
- When do we revisit rules that over-alert or miss defects?

**Controlled exceptions differ from turning off checks for convenience.**

## 13. Ordering Checks for Early Feedback

If a formatter takes seconds yet runs after a 40-minute test suite, the team hears about formatting errors far too late. A sensible ordering:

| Timing | Typically Appropriate Checks | Purpose |
| --- | --- | --- |
| **Local machine** | Formatter, fast lint, related unit tests | Fix while edits are fresh |
| **Pull request** | Compile, fast tests, static checks, suitable security checks | Catch common bugs before merge |
| **Shared branch/artifact** | Broader integration tests, artifact verification | Ensure deliverability |
| **Scheduled or pre-release** | Heavy end-to-end, performance, deep security reviews | Examine expensive/environment-heavy risks |
| **Post-deployment** | Smoke tests, health checks, monitoring | Catch environment drift and real impacts |

### 13.1. Parallel Execution Requires Isolation

Independent checks can run in parallel to save time, provided:

- Shared data does not cause cross-test interference.
- Runner limits and external dependencies are managed.
- Team knows which artifact was built and which checks verified it.
- **All mandatory checks** are aggregated, not just the first finishing job.
- Corrupt or unreliable caches do not hide discrepancies.

## 14. GitHub Actions Example with Java/Gradle

Illustrative workflow running on pull requests and pushes to the main branch:

~~~yaml
name: java-ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Build and verify configured checks
        run: ./gradlew --no-daemon clean build
~~~

**Assumptions:** The repository has Gradle Wrapper, uses an appropriate JDK, and has registered necessary build/test tasks. In standard Java projects, the build task runs assemble/check and test per the task graph; **integration tests, linters, or custom security scanners do not run automatically unless wired in**.

For real projects:

1. Verify action versions remain supported and apply SHA-pinning policy where needed.
2. Replace the illustrative JDK with the project's actual version.
3. Verify wrapper presence and executable permissions.
4. Add test/lint reporting without leaking secrets.
5. Confirm critical suites are included in the verification path.
6. Separate production deployment into workflows with appropriate permissions and approvals.

**Do not copy an example and assume the project now has security, concurrency, or performance tests.** Only actually configured tasks yield evidence.

### 14.1. Red Builds on the Shared Branch

A shared branch staying red hurts the whole team. A sound policy typically includes:

- Identify the offending change or infrastructure issue.
- Prioritize fixing or reverting the faulty change scope.
- Avoid piling on more unverified changes.
- Rerun necessary checks.
- Analyze why the issue slipped past the initial gate.

The goal is restoring **reliable integration capability**, not finding someone to blame for a red test.

## 15. CI Differs from Continuous Delivery and Continuous Deployment

| Concept | Focus | Example |
| --- | --- | --- |
| **Continuous Integration** | Small changes integrated and verified frequently | PR or commit triggers build/test |
| **Continuous Delivery** | Keeping artifacts releasable per policy | Verified artifact with release-approval process |
| **Continuous Deployment** | Qualified changes automatically deployed to production | Deployment and post-deploy checks without manual release trigger |

**CI does not automatically equal deploy**; Continuous Delivery does not mean dropping security/operational conditions.

### 15.1. Artifacts Must Trace to Exact Commits

Suppose the pipeline verified an artifact for commit A. If commit B follows, **verification results from A do not automatically apply to B**. When releasing, the team must know:

- Which source commit and dependency versions produced the artifact?
- Which checks ran against that code or artifact?
- Did any configuration change during deployment?
- Can artifact integrity be verified and rolled back to a prior version?

A pragmatic rule is **never accidentally deploy a different build from what was verified**, while allowing controlled environment-specific packaging steps when properly governed.

## 16. Automation Supports the Definition of Done

In Scrum, the **Definition of Done (DoD)** describes the quality state an Increment must satisfy. Automation supplies evidence for many conditions; Developers and the Scrum Team must still address areas requiring human judgment or extra verification.

| Completion Condition | Automated Evidence | Possible Supplement Needed |
| --- | --- | --- |
| Compilation/packaging | Build succeeds | Verify released artifact |
| Accurate business logic | Unit/component tests | Clarify requirements with Product Owner |
| Accurate data communication | Integration/contract tests | Design review, migration testing |
| Permissions and security | Appropriate security tests/SAST | Expert evaluation, threat modeling |
| Code quality | Format/lint/static analysis | Architectural code review |
| Operational readiness | Smoke tests, health checks | Recovery drills, runbook verification |
| Useful experience | Selected UI tests | User trials and accessibility reviews |

**A green pipeline does not automatically mark a PBI Done** if unverified DoD conditions remain. Conversely, builds turning red due to unclear infra issues must follow transparent policies rather than assuming failures are harmless.

## 17. How Do Scrum, Kanban, and XP Leverage Automation?

| Approach | What Value Does Automation Bring? | Practice |
| --- | --- | --- |
| **Scrum** | Creates DoD-compliant Increments within each Sprint and supplies Sprint Review evidence | Continuous build/test, no end-of-Sprint QA pileup |
| **Kanban** | Cuts verification wait times, highlights where work is blocked | Track work item age and review/test queue times |
| **XP** | Realizes Feedback, Simplicity, and Courage via TDD/CI/refactoring | Small tests, frequent integration, protected design edits |
| **Product Backlog** | Supplies risk and feasibility evidence for prioritization | API spikes and early tests before large scope commitments |

### Daily Scrum and Red Pipelines

Instead of asking everyone "how much code did you write yesterday?", Developers can inspect the Sprint Goal and ask:

> "Is any Increment blocked by tests or builds? Which item is closest to DoD? How should we coordinate today to finish instead of starting more?"

This uses Kanban and CI data for **empiricism and adaptation in Scrum**, not as a mandatory script for Daily Scrum.

## 18. Measuring Both Pipeline Speed and Reliability

| Metric | Meaning | What to Avoid |
| --- | --- | --- |
| **Pipeline duration** | Time from job start to result | Speeding up by dropping critical tests |
| **Runner wait time** | How long work queues for CI resources | Confusing queue wait with actual test time |
| **Failure rate by cause** | Code, test, dependency, infra failures | Reporting raw fail % without classification |
| **Flaky rate** | Unstable test results | Hiding failures when retries pass |
| **Build recovery time** | Time from red mainline to restored stability | Blaming individuals instead of fixing mechanisms |
| **Work item age / cycle time** | How long items wait in flow | Treating closed card counts as value |
| **Post-release defects** | Bugs escaping existing checks | Dismissing severe bugs because counts are small |
| **User outcomes** | Did the Increment solve a real need? | Treating green CI as proof of value created |

### 18.1. Example of Optimizing the Wrong Target

A pipeline drops from 24 minutes to 8 minutes by removing all integration tests. The team celebrates, yet duplicate-enrollment transaction bugs surface under concurrent learner sign-ups. This is **optimizing one metric while harming the product goal**.

Better improvements include:

1. Run fast checks first.
2. Split independent suites and run in parallel with isolation.
3. Trim proven-redundant tests.
4. Improve dependency caches/runners while guarding source integrity.
5. Keep high-risk tests at appropriate decision gates.
6. Read feedback time alongside escaped defects, WIP, and Increment quality.

## 19. End-to-End Scenario: Developing the Workshop Registration Flow

A Scrum Team has the Sprint Goal: **"Eligible learners can register for open workshops and receive reliable status."**

The team uses Java/Gradle, manages PRs, and uses a Kanban board to visualize work.

### 19.1. Current State

- Developers run different JDK versions; local and CI builds occasionally diverge.
- Many unit tests exist, mostly mocking repositories without testing concurrent transactions.
- Large PRs wait two to three days for review.
- One flaky test is routinely rerun until green.
- End-to-end testing piles up at Sprint end.
- Stories move to Done even with unverified authorization bugs.

### 19.2. Diagnosis Step

| Symptom | Hypothesis | Evidence to Collect |
| --- | --- | --- |
| Divergent builds | Inconsistent toolchain or dependencies | JDK, Gradle, plugin, and environment versions |
| Concurrency bugs escape | Missing tests at right layer | Transaction and constraint tests on real DB |
| Long PR waits | Excessive WIP or low review capacity | Queue time, work item age, PR size |
| Flakiness ignored | Unstable infra/test or product | Pass/fail history, logs, reproduction conditions |
| Done misrepresents quality | Unclear DoD or miswired gates | Completion rules and evidence per PBI |

### 19.3. Two-Sprint Improvement Experiment

**First Sprint:**

1. Standardize JDK and wrapper; establish repeatable builds.
2. Run build and unit tests on PRs.
3. Add integration tests for last-seat contention and permissions with isolated test data.
4. Agree on mandatory pre-merge gates.
5. Stop moving PBIs failing DoD to Done.
6. Measure queue time, WIP, and early-detected defects.

**Second Sprint:**

1. Fix flaky tests at their root cause.
2. Add useful static/dependency/security checks.
3. Trial cache or runner optimizations under trust policies.
4. Split PRs smaller and review early.
5. Observe post-release bugs, user feedback, and time from code to Increment.

### 19.4. Illustrative Evaluation

| Indicator | Before | After | How to Interpret |
| --- | ---: | ---: | --- |
| Basic CI duration | 25 min | 12 min | Faster if checks remain sufficiently thorough |
| Items waiting on review/test | 6 | 3 | May show reduced queues; observe across cycles |
| Recurring flaky tests | 4 | 1 | More trustworthy signal, still work to finish |
| Duplicate-enrollment bugs escaping to Sprint end | 3 | 0 in observed sample | Encouraging, not proof all bugs eliminated |
| Items reaching DoD | 3 | 5 | Potentially better; consider item size and quality |

**All numbers are hypothetical for analysis practice**, not guarantees CI produces matching gains in every team.

## 20. Tough Scenarios and Decision Boundaries

### 20.1. Checks Red Due to Infra While PR Is an Urgent Bugfix

Never auto-merge without evidence, yet do not wait indefinitely either. Identify root cause, risk level, compensating verification, and exception authority. **Any skipped check must be explicitly recorded**, with a follow-up completion plan.

### 20.2. Secret Committed and Then Deleted in the Next Commit

Removing it from current files **does not make the secret safe**: it likely remains in history and may have been copied. Per security procedures, **revoke/rotate credentials, assess blast radius**, and clean history or artifacts if required.

### 20.3. Scanner Flags Dependency CVE with No Patch Available

Analyze exploitability, impact, mitigations, owner, and review date. Do not disable the scanner permanently; nor make mechanical decisions from raw CVE scores without context.

### 20.4. Heavy Test Suite Causes Hours-Long PR Waits

Tier checks, improve isolation/parallelism, and schedule or run pre-release checks suitably; **do not drop tests protecting major risks**. If mandatory standards cannot be met, state limitations openly instead of pretending Done.

### 20.5. New Tool Floods Legacy Warnings

Prioritize high-risk vulnerabilities or new code, create a backlog for legacy debt, and align on exceptions. Never enable blocking on everything only to disable the whole tool because nobody can clear the backlog.

## 21. Step-by-Step Adoption Roadmap

### Step 1 — Define Core Behavior and Risks

Pick one truly valuable slice—e.g., "prevent over-capacity enrollment"—with clear acceptance and quality criteria.

### Step 2 — Standardize the Build

Use wrappers, governed tool versions, and dependency policies. Provide one clean build command easy to run on a fresh machine.

### Step 3 — Automate Fast Checks

Compile, unit tests, and appropriate lint/format; results feature clear logs and owners when red.

### Step 4 — Bind Verification to Pull Requests

Every change checks on the exact commit, with clear merge policy and workflow permissions.

### Step 5 — Add Risk-Based Tests

For data, permissions, and APIs, build integration/security tests at required layers using independent fixtures.

### Step 6 — Add Quality/Security Checks

Pick tools producing actionable signals, define triage rules and exception policies.

### Step 7 — Measure Feedback Latency

Track pipeline duration, runner queues, flakiness, review waits, escaped bugs, and Increment stability.

### Step 8 — Improve Empirically

Try small changes, compare before/after under consistent measurement, and adjust DoD and rules as risks evolve.

~~~mermaid
flowchart TD
    A["Select key risks and behaviors"] --> B["Design tests/checks"]
    B --> C["Automate inside integration flow"]
    C --> D["Analyze signals and deviations"]
    D --> E["Fix code, tests, environment, or policy"]
    E --> F["Verify Increment and user feedback"]
    F --> G["Review quality and feedback latency"]
    G --> A
~~~

## 22. Pipeline Design Checklist

This is a **learning template**, not a mandatory artifact of Scrum, Kanban, or XP.

~~~text
PIPELINE GOAL:
PRODUCT BEHAVIORS / RISKS TO PROTECT:
COMMIT / PR / BRANCH TYPES CHECKED:

BUILD:
[ ] Toolchain and dependencies governed
[ ] Repeatable build, artifacts traced to commits
[ ] Secrets kept out of source and logs

TEST:
[ ] Unit tests for critical logic
[ ] Integration/contract tests for real dependencies
[ ] Data, authorization, and critical error tests
[ ] Risk-based end-to-end/performance plans
[ ] Test failures emit actionable diagnostic reports
[ ] Flaky tests have owners and remediation deadlines

QUALITY/SECURITY:
[ ] Appropriate formatter/lint and static checks
[ ] Risk-based dependency/security checks
[ ] Coverage not treated as quality certification
[ ] Warnings and exceptions have rationale/owners
[ ] CI uses least privilege, no secret leaks

GATE/RELEASE:
[ ] Mandatory checks bound to exact commit
[ ] Rules exist for red builds and exception approvals
[ ] Released artifact matches verified build
[ ] Controlled deployment, monitoring, and recovery readiness
[ ] Done not judged solely by green icon

IMPROVEMENT:
- Largest wait point:
- Untested risk:
- Post-release defect:
- Next improvement hypothesis:
- Next review date:
~~~

Do not force every team member to sign off every line on every tiny PR. **Automate repetitive checks and choose controls proportional to risk**.

## 23. Case Study Exercise: Improving CI Before Launch

A team has three weeks to deliver a workshop feature. Illustrative data:

| Observation | Status |
| --- | --- |
| CI duration | 28 minutes; 14 minutes waiting on runners and downloading dependencies |
| Unit tests | 140 tests, mostly mocking repositories |
| Integration tests | Not automated; require starting database manually |
| Security | One hardcoded secret found in a test config file |
| Code quality | Formatter and analyzer run inconsistently |
| Flaky tests | 3 tests usually pass after retry |
| Review | Large PRs, waiting 2–3 days |
| Product | Last-seat contention bug only surfaced during late testing |

**Constraints:** Cannot waive authorization controls or seat accuracy. Runner budget is limited.

### Questions

1. Which items show a **slow pipeline**, and which show **missing critical evidence**?
2. Why did 140 passing unit tests and a green build not prove safe concurrent transactions?
3. Propose the top three priorities for the next Sprint and justify their order.
4. Why does deleting the secret from current files not finish resolving the incident?
5. How must the test database environment be set up so tests stay repeatable and isolated?
6. How can dependency/runner wait time be reduced without dropping source verification?
7. If an authorization test is flaky, may it be deleted to meet the release date?
8. Which gates belong on PRs, and which belong pre-release?
9. How do PRs waiting for review relate to WIP, work item age, and cycle time?
10. If CI duration drops yet product bugs climb, what should the team examine?
11. How do Sprint Goal and Definition of Done help prioritize automation?
12. Propose three indicators to evaluate improvement after two Sprints.

### Suggested Solution Direction

**First, protect user risks:** Revoke or rotate the secret per procedure, assess blast radius, and add integration tests for seat-booking transactions and permissions. **Second, build a reliable CI loop:** Standardize toolchain, test DB environment, and mandatory checks; fix flakiness at root causes. **Third, cut feedback latency:** Controlled caching, sensible runners, smaller PRs, early reviews, and parallel isolated tests.

PR gates need builds, critical tests, quality checks, and proper reviews; pre-release can add broader testing, operational controls, and open-risk sign-off. **Never use one green retry to erase the obligation to verify data or security bugs**.

## 24. Common Mistakes

| Mistake | Risk | Handling |
| --- | --- | --- |
| "Green build means business logic is right" | Missing behavior or data tests | Inspect check coverage and DoD |
| "High coverage is safe enough" | Ignores assertion quality and untested risks | Combine tests by risk |
| "Every test must run on every commit" | Feedback too slow, high cost | Tier checks at right milestones |
| "Slow test? Drop it" | Bugs slip past gates | Optimize or run at suitable points |
| "Retry flaky until green" | Hides real bugs | Triage and fix root causes |
| "Having workflow YAML means good CI" | Still batching large merges | Small changes and fail response |
| "CI replaces reviews" | Lacks design/value critique | Combine automation and people |
| "Static warning is always a bug" | Mishandling false positives | Evidence-based triage |
| "SAST finds every vulnerability" | Misses runtime and business flaws | Multi-layered controls |
| "Checks on commit A cover commit B" | Releasing unverified code | Trace checks/artifacts |
| "PR tests need production secrets" | Exposes sensitive data | Least privilege, isolation |
| "Speed up by dropping security scans" | Raises supply-chain risk | Optimize while retaining protection |
| "Testing belongs only to QA" | End-of-Sprint verification pileup | Developers jointly build DoD-compliant Increments |
| "Red build can wait until next Sprint" | Shared branch becomes untrustworthy | Prioritize recovery and learning |
| "Every legacy warning must block today" | Unworkable gate | New-code and high-risk roadmap |
| "CI/CD exempts production approvals" | Drops ops/legal duties | Clear decision authorities |
| "More tools equals more Agile" | Bloated, ownerless system | Pick tools by value |
| "Faster pipeline is always better" | May drop essential checks | Measure alongside quality and outcomes |

## 25. Takeaways and Self-Check

**Automating builds, tests, and quality checks turns technical feedback into a regular part of Agile development.** Repeatable builds help teams integrate; multi-layer tests catch behavioral deviations; static/security checks uncover added risks; quality gates protect merge and release decisions. **No green icon replaces business understanding, expert review, Increment quality, and user feedback.**

Self-check:

1. How does build automation differ from test automation and CI?
2. Why must tools, dependencies, and inputs be controlled for trustworthy builds?
3. In Gradle, how do build, check, and test tasks relate?
4. How do unit, integration, and end-to-end tests address different risks?
5. Why does mocking repositories fail to prove concurrent registrations won't exceed capacity?
6. How does TDD Red – Green – Refactor help teams modify code more safely?
7. What makes flaky tests dangerous? Why is retrying not a fix?
8. Why should line coverage never serve as a quality certificate?
9. How do PR quality gates differ from release conditions?
10. What risks remain when a secret in a commit is deleted in the next commit?
11. How do you handle a dependency CVE when no patch exists yet?
12. Why does CI need least privilege and separation from deployment workflows?
13. How must verified artifacts trace back to commits?
14. How do green pipelines and Definition of Done differ?
15. Which metrics indicate automation became both faster and more trustworthy?
16. How can Scrum, Kanban, and XP leverage automated feedback?

Before adding a tool or verification step, ask: **"Which risk needs early visibility, is the signal trustworthy enough to act on, who responds when it fails, and does this help the team deliver valuable Increments faster without trading off quality?"** Answering those questions turns automation into an engineering practice serving **early feedback, incremental delivery, and continuous improvement** in Agile.

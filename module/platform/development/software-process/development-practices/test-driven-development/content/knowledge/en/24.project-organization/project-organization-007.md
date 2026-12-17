# Keeping the Main Branch with a Trustworthy Test Suite

The *main branch* is the shared integration point for the development team. It is typically where reviewed and tested changes gather, ready for other branches to pull from, release, or deploy. If the main branch frequently fails to build, has tests that pass and fail erratically, or contains unverified changes, the entire team loses a stable baseline for coordination.

A trustworthy main branch requires two conditions: **every change entering the branch is verified against the exact version that will be integrated**, and **the test suite is stable enough that a green result carries real meaning**. This discipline directly supports Test-Driven Development (TDD). Developers can practice Red–Green–Refactor on working branches, then rely on CI and review to confirm changes do not break existing behavior before merging.

Keeping main green is more than toggling a "required checks" button. It is how you structure branches, control changes, manage test data, handle flaky tests, maintain reproducible builds, and respond quickly when the pipeline fails.

## What Does Having a Trustworthy Test Suite on Main Mean?

A trustworthy main branch typically meets these criteria:

- Source code at the latest commit builds using the project's standard process.
- Critical tests run on the exact commit or merge candidate entering main.
- Mandatory checks produce stable results and assertions capable of catching real defects.
- Changes are reviewed and have clear accountability.
- Test data, configuration, and dependencies are managed so results do not depend on individual machines.
- When tests fail, the team knows who handles it and how to restore main quickly.
- Incomplete features can be integrated safely using feature flags or equivalent mechanisms when appropriate.

"Green main" does not mean every test in the entire system must finish in a couple of minutes or every feature must already be turned on for users. It means the checks selected as integration criteria pass, while broader checks have clear schedules and handling mechanisms.

| Situation | Is main trustworthy? | Reason |
|---|---|---|
| Build and required tests pass on the integrated commit. | Yes, provided those checks have sufficient quality and stability. | Evidence exists for the integrated candidate. |
| PR was green, but main changed afterward and the merge result was not re-checked. | Not necessarily. | Old PR results do not prove the new code combination passes. |
| Tests turn red, and the team routinely clicks rerun until green. | No. | Results are unstable and defects may be masked. |
| One flaky test is temporarily quarantined with an owner and deadline, while other critical tests remain protected. | Sustainable temporarily, though confidence is reduced in that area. | The exception is visible and tracked, not treated as green evidence. |
| Tests are green, but assertions only check that the result is non-null. | Insufficient basis. | Tests may fail to catch significant deviations. |
| Main builds on one developer's machine but fails from a clean checkout in CI. | No. | The build process is not reproducible. |

## Why Protect the Main Branch?

Main typically serves as the baseline for many activities: cutting releases, deploying environments, branching new features, investigating bugs, and assessing project health. When main is unstable:

- New branches start from an already broken state.
- Developers struggle to distinguish failures caused by their own changes from pre-existing ones.
- CI generates false alarms, dulling attention to real defects.
- Releases stall waiting for unrelated integration failures to be fixed.
- The team wastes time bisecting offending commits and restoring environments.
- Tests get skipped or assertions get weakened just to merge quickly, steadily eroding quality.

A stable main branch shortens feedback loops. TDD helps develop behavior test-first; CI verifies those behaviors still hold when changes combine with the rest of the codebase.

## Basic Rules for Changes Entering Main

An integration policy should be simple, consistent, and automatable. Common rules include:

1. Never push directly to main in projects working via pull requests (PR) or merge requests (MR).
2. Every change goes through a scoped working branch and a PR describing the behavior.
3. CI must build and run required tests on the exact commit or merge candidate.
4. Required checks must pass before merging.
5. PRs require review per team rules, covering design, tests, and risks.
6. Incomplete changes must be kept in a safe state, such as hidden behind a feature flag.
7. Post-merge, main continues to be monitored; failures on main take priority for resolution.

These rules can be enforced via branch protection, rulesets, merge queues, or equivalent Git platform policies. Option names vary across GitHub, GitLab, Bitbucket, and internal systems, but the goal remains constant: merge only changes backed by appropriate evidence.

## Choosing Tests as Required Conditions

Not every test type is suited to be a required check on every PR. Choose based on feedback speed, stability, and the risk each test protects.

| Check group | Typical role in PR | Notes |
|---|---|---|
| Compile and build | Required | Catches compilation, dependency, and packaging errors. |
| Unit tests | Required | Fast, isolated, and protects business rules. |
| Component/service tests | Required when valuable and sufficiently stable | Verifies collaboration within a single component. |
| Critical integration tests | Required or run in merge queue | Protects real databases, messaging, adapters, or boundaries. |
| Static analysis and formatting | Usually required | Enforces conventions and catches certain errors pre-runtime. |
| Contract tests | Required when related contracts change | Detects incompatibilities between consumers and providers. |
| Full-system end-to-end | Can run selectively or in broader pipelines | Often slow and sensitive to environment and multiple services. |
| Deep stress, performance, and security scans | Usually in specialized pipelines or pre-release | Run by risk and schedule, though critical findings need clear blocking policies. |

One way to organize this is having a **fast gate** for quick feedback and **extended checks** for broader verification. The fast gate typically includes build, unit tests, static checks, and a core set of integration tests. Extended checks can run post-merge, on a schedule, or pre-release. If an extended check uncovers a failure that could make main unsafe, a clear workflow must exist to file an issue, halt release, or revert—never treat it as optional information.

Do not mark a test as required just because it exists. A slow, unstable test or one lacking meaningful assertions can clog integration without adding protection. Improve or reclassify tests under a transparent policy, without lowering quality standards just to keep pipelines green.

## Running Tests on the Exact Version Being Merged

A common mistake is CI verifying a commit on the PR branch while main advances while the PR awaits review. In that case, an old PR pass does not prove the new combination of PR and main will build or pass.

Example:

1. Branch `feature/A` is tested against main at commit `M1` and passes.
2. Another PR merges, moving main to `M2`.
3. `feature/A` remains green on its combination with `M1`, yet changes in `M2` may conflict or cause test failures.
4. Merging immediately without testing against `M2` can break main.

Ways to mitigate this risk:

- Require PR branches to be up to date with main before merging.
- Use a merge queue or merge train to verify queued merge candidates.
- Run required checks on the merge result or corresponding synthetic merge commit.
- When main changes, mark prior results as stale and require a re-run.

A merge queue is valuable when many PRs merge continuously. It builds a candidate combining current main and the queued PR, runs required checks on that candidate, and only then lands it onto main. This reduces cases where individual PRs are green in isolation yet the combined result fails.

## Configuring Branch Protection and Merge Rules

Branch protection or rulesets are Git platform mechanisms for enforcing policies on main. Typical settings include:

- Block direct pushes or restrict who is permitted to bypass.
- Require PRs/MRs to modify main.
- Require an appropriate number of approvals.
- Require designated status checks to pass.
- Require CI results to be up to date relative to the base branch.
- Block force pushes and deletion of the main branch.
- Optionally require code owner reviews for sensitive areas.
- Optionally require a merge queue or follow project commit-history conventions.

Not every project needs every option. For example, requiring two approvals for every minor edit can create unnecessary bottlenecks on small teams. Choose policies proportionate to risk, team size, and operational capacity.

### Example Policy for a Development Team

| Rule | Illustrative value | Purpose |
|---|---|---|
| Direct push | Disabled | Every change goes through review and CI. |
| PR approval | At least one independent reviewer | Adds another pair of eyes on behavior and design. |
| Required checks | `build`, `unit-tests`, `core-integration-tests`, `static-analysis` | Merge only when core checks pass. |
| Up-to-date check | Enabled or use merge queue | Verify against the latest main baseline. |
| Force push/delete | Disabled | Keep history and the integration point stable. |
| Code owner | Enabled for critical modules | Ensure people familiar with the area review changes. |
| Bypass | Restricted to a small admin group, logged | Handle emergencies in a controlled way. |

This is only a starting example. The team should agree on the list of required checks matching the real repository and ensure check names remain stable. If a job is renamed while the ruleset still requires the old name, PRs can get stuck even though the new pipeline passed.

## Organizing CI for Fast and Trustworthy Feedback

CI should trigger automatically on new commits to a PR, branch updates, and after merges. A basic pipeline might look like:

```mermaid
flowchart TD
    A[Push commit to working branch] --> B[Checkout exact commit]
    B --> C[Restore dependencies per lock/version]
    C --> D[Compile and check formatting]
    D --> E[Unit tests]
    E --> F[Core integration tests]
    F --> G[Static analysis and packaging]
    G --> H{All required checks pass?}
    H -->|No| I[Block merge, save logs, and notify owner]
    H -->|Yes| J[Review and merge candidate]
    J --> K[Re-verify on merge result if needed]
    K --> L[Merge into main]
    L --> M[Post-merge verification and monitoring]
```

Stages should report separate results so it is easy to tell whether a failure occurred in build, unit tests, integration tests, or static analysis. Avoid bundling everything into one long command without clear logs or reports.

### Build Command Example for a Java/Gradle Project

In projects using the Gradle Wrapper, the pipeline can run:

```bash
./gradlew clean check
```

`clean` ensures the build does not rely on stale outputs; `check` runs verification tasks bound to the project lifecycle, typically including tests and configured verification plugins. On Windows runners, `gradlew.bat clean check` can be used.

If the project separates fast and slow tests, separate tasks such as `test`, `integrationTest`, or `check` may exist. Confirm which tasks actually execute and which test reports are produced; do not assume `check` includes integration tests if the build has not wired that task in.

### Keeping Builds Reproducible

CI outcomes must depend on explicit commits and configuration, never hidden runner machine state. Key practices:

- Use wrappers and specified JDK versions.
- Pin or lock dependency versions; use dependency locking where appropriate.
- Never fetch uncontrolled artifacts from URLs whose contents change over time.
- Use managed versions of runner containers or images.
- Manage environment variables and secrets via CI mechanisms; never commit them to the repository.
- Pin locale, timezone, or time sources when tests need determinism.
- Never let tests rely on data pre-existing on the runner.
- Maintain the ability to re-run any commit from a clean checkout.

Caching speeds up runs, yet must never become a requirement for a correct build. If a build succeeds only when a stale artifact remains in the cache, the pipeline is not reproducible. Keep a clean execution path to catch missing dependencies or generated outputs.

## TDD on Working Branches and Integrating into Main

TDD usually takes place on short-lived branches instead of committing directly to main. Working branches let developers practice Red–Green–Refactor, commit meaningful steps, and open a PR once the change is ready for review.

A typical flow:

1. Update to latest main and create a working branch named after the ticket or behavior.
2. Write tests describing the new behavior or bug to fix.
3. Run tests and confirm Red because the behavior is missing or broken.
4. Write minimal implementation to reach Green.
5. Refactor, re-run tests, and keep assertions strong.
6. Run fast checks before pushing.
7. Push the branch and open a PR describing behavior, risks, and test evidence.
8. CI runs on the commit/candidate; reviewers inspect code and tests.
9. Address feedback with new commits so CI re-runs on the latest version.
10. Merge only when required checks and approvals are satisfied.
11. Confirm main stays green post-merge and monitor post-integration checks.

```mermaid
flowchart TD
    A[Main green] --> B[Create short-lived branch]
    B --> C[Red: write test for behavior]
    C --> D[Green: minimal implementation]
    D --> E[Refactor and run tests]
    E --> F[Push and open PR]
    F --> G[CI + review]
    G --> H{Errors or feedback?}
    H -->|Yes| I[Fix, add tests, and re-run]
    I --> G
    H -->|No| J[Verified merge candidate]
    J --> K[Main remains green]
```

A PR should be small enough for reviewers to grasp the change and for CI to respond rapidly. Oversized PRs make diagnosing red tests harder, increase merge conflicts, and prolong branch lifetimes.

## Integrating Incomplete Features Without Breaking Main

Sometimes a feature takes multiple PRs or weeks to complete. Keeping long-lived branches unmerged causes heavy conflicts and delays main from receiving other changes. One solution is integrating code incrementally while keeping unready behavior turned off.

Common techniques:

- **Feature flags:** toggle behavior via configuration; safe default for unselected users.
- **Branch by abstraction:** define a stable boundary and replace the implementation gradually in small steps.
- **Dark launching:** deploy processing logic without surfacing results or side effects to users yet.
- **Incremental schema changes:** evolve database schemas in backward-compatible steps before dropping old structures.
- **Backward-compatible APIs:** add fields or endpoints so existing clients keep working during transition periods.

Feature flags need an owner, a default value, observability, and a removal plan. Forgotten flags accumulate behavioral branches and increase testing cost. Tests should cover key flag states: disabled, enabled, and invalid configuration if applicable.

Never merge incomplete code if it breaks main's build, violates existing contracts, or triggers unintended side effects. Features may remain hidden, yet the integration baseline must stay safe.

## Keeping the Test Suite Fast Enough That the Team Does Not Avoid CI

If every change requires hours to learn whether tests pass, developers delay pushing, integrate less frequently, or skip local checks. That creates longer-lived branches and higher risk.

Ways to improve feedback times:

- Run fast unit tests first, core integration tests afterward.
- Split tests by module or independent groups to run in parallel when safe.
- Use small datasets and purposeful fixtures in unit tests.
- Avoid booting the entire system for a pure rule.
- Use test doubles at external boundaries for unit tests while preserving necessary integration tests.
- Re-run only affected test groups during active coding, then run the required suite before merging.
- Optimize slow tests based on measured timings without stripping valuable assertions just to save seconds.

Speed must never be traded by dropping checks that protect high risks. The goal is placing tests at the right level and eliminating needless overhead.

## Managing Flaky Tests Without Losing Trust in Main

Flaky tests pass and fail erratically on the same commit under nearly identical conditions. Causes may include wall-clock time, random numbers, shared state, execution order, concurrency, networking, or external services.

An unstable test inside a required gate forces two harmful choices if mishandled: blocking every PR despite valid code, or allowing merges after rerunning until green without knowing what failed.

The handling process should be:

1. Capture logs, seeds, test names, commits, timestamps, environments, and run orders from the failure.
2. Determine whether the test fails standalone, inside the suite, or only under parallel runs.
3. Find the source of nondeterminism: clock, random, shared state, resources, network, or race condition.
4. Fix the root cause and add reproducible regression tests.
5. Re-run under real CI conditions before restoring the test to the required gate.

If temporary quarantine is needed to unblock the pipeline, assign a tracking issue, an owner, a review date, and a separate execution lane so signals are not lost. Quarantined tests must never count as passing checks. Reruns can gather evidence, yet a single green rerun does not prove flakiness is fixed.

## When a Required Check Fails

A clear process keeps main from staying blocked too long and prevents the team from rushing past failures.

| Situation | Appropriate action |
|---|---|
| New test fails on PR | Block merge; PR author analyzes the assertion and fixes code or test per verified requirements. |
| Existing test fails after change | Identify the regression; update the test if the contract changed intentionally, or fix the implementation. |
| CI infrastructure failure | Record the runner/service error; re-verify in a clean environment; never alter expected values to force green. |
| Flaky test | Investigate, archive evidence, and follow temporary quarantine policy if needed. |
| A breaking change already merged into main | Halt further merges if needed; revert or apply an urgent fix proportionate to impact; re-run the required suite. |
| Build/dependency broken | Identify configuration or artifact-source change; restore stable versions if needed. |

When main breaks, prioritize restoring an integratable state. For small changes with obvious causes, fix immediately with a commit containing tests. For large changes or broad impact, reverting quickly restores main so investigation can happen on a separate branch. Avoid stacking more PRs onto a main branch already known to be untrustworthy.

## Role of Reviews and Ownership

CI does not replace code review. Tests can pass while a change still introduces unmaintainable design, missing security checks, backward incompatibility, or missed requirements.

Reviewers should inspect:

- Do tests describe behavior and independent expected outcomes?
- Are error paths, boundary cases, and critical side effects tested?
- Do any changes weaken assertions or skip existing tests?
- Do test doubles match real boundaries without mocking excessive internal details?
- Do tests depend on ordering, wall-clock time, or shared data?
- Are API, schema, or configuration changes compatible with consumers?
- Is there a way to disable or roll back the feature if issues arise post-merge?

Code owners or module maintainers help review changes in high-risk areas. However, ownership should not turn into a single person bottlenecking every PR. Teams can share knowledge through documentation, pairing, and multiple qualified reviewers.

## Measuring the Health of the Test Suite and Main Branch

Do not look solely at build pass rates. A suite can appear green because tests are undiscovered, assertions are weak, or many tests were disabled. Track quantitative metrics alongside qualitative reviews:

| Metric | What it shows | How to use |
|---|---|---|
| First-run required-check pass rate | Pipeline stability | Identify test groups or CI steps causing repeated failures |
| Flaky test rate | Noise level in test signals | Prioritize fixing high-frequency, high-impact unstable tests |
| Median and p95 CI duration | Typical and slow-tail feedback times | Locate bottlenecks and partition test groups |
| Time main stays red | Disruption to integration capability | Improve incident response and rollback workflows |
| Disabled/quarantined test count | Scope lacking verification evidence | Track owners, reasons, and remediation deadlines |
| PR rerun rate | Dependence on reruns | Separate environment issues from flaky tests |
| Time from PR open to merge | Length of integration feedback loop | Spot oversized PRs, queue delays, or review bottlenecks |

Metrics must not become isolated optimization targets. For example, slashing CI duration by deleting integration tests makes the pipeline faster at the expense of reliability. Read numbers alongside root causes, risk levels, and team feedback.

## Example Integration Policy for a Java Project Using TDD

Suppose a team maintains a Java service using Gradle, JUnit 5, and a database. A practical policy might look like:

| Stage | What runs | Conditions |
|---|---|---|
| Pre-push | Relevant unit tests and formatting | Developers run locally; errors must be fixed before opening a PR. |
| Every PR commit | Clean build, unit tests, static analysis | Required checks. |
| Merge candidate | Core repository and API integration tests | Required via merge queue. |
| Post-merge | Smoke tests on integration environment | Monitored; critical failures trigger rollback workflow. |
| Nightly | Full integration, contract, and long tests | Generates reports, files issues, and blocks release if agreed criteria fail. |
| Pre-release | Broad regression, risk-based security/performance | Release gate. |

For a fee-calculation rule change, the TDD flow could be:

1. Branch off green main.
2. Write JUnit tests verifying the fee at the threshold and immediately below it.
3. Confirm Red because the implementation does not yet support the new rule.
4. Write minimal code to achieve Green.
5. Refactor and run all related unit tests.
6. Open a PR describing behavior and verified cases.
7. CI runs a clean build, unit tests, and integration tests on the merge candidate.
8. Reviewers check assertions, design, and compatibility.
9. Merge when required checks pass and updated main stays green.

This workflow ensures test evidence travels with the change from coding through integration, rather than relying on "it works on my machine."

## When Are Merge Queues or Merge Trains Needed?

If PR volume is low and main changes infrequently, requiring branch updates and CI re-runs may suffice. When many PRs merge continuously, a merge queue reduces collisions between candidates.

Consider a merge queue when:

- Multiple PRs routinely wait to merge at the same time.
- Individual green PRs occasionally turn main red after combining.
- Manual branch updates consume too much time.
- The team needs to verify combinations across multiple queued PRs.
- The pipeline can stay fast enough to run on merge candidates.

A merge queue cannot fix flaky tests, non-reproducible builds, or weak assertions. It merely verifies code combinations in a controlled integration flow. If required checks are unreliable, the queue simply lines up unreliable results.

## Main Branch Protection Checklist

- [ ] Does main have branch protection or equivalent rules?
- [ ] Do regular changes go through PRs/MRs and reviews?
- [ ] Are required checks explicitly chosen, owned, and run on the exact commit/merge candidate?
- [ ] Does CI build from a clean checkout with controlled JDK, build-tool, and dependency versions?
- [ ] Are test data and resources isolated, free of individual machine state?
- [ ] Do unit tests and core integration tests respond within appropriate durations?
- [ ] Are flaky tests investigated, with owners and deadlines if quarantined?
- [ ] Are reruns or disabled tests avoided as long-term ways to hide failures?
- [ ] Are incomplete features hidden or integrated in a backward-compatible manner?
- [ ] Is main re-verified post-merge with a clear response workflow when red?
- [ ] Do reviewers inspect assertion quality, data, error paths, and maintainability?
- [ ] Are pipeline metrics used to improve quality rather than chasing raw numbers?

## Common Mistakes

- **Allowing direct pushes to main:** bypasses reviews and required checks. Protect the branch so every change goes through integration controls.
- **Running CI only against stale PR branches:** main may have changed before merge. Verify merge results or use a merge queue.
- **Enabling too many unstable required checks:** PRs get blocked by noisy signals. Improve tests and tier gates by risk.
- **Running too few tests just to keep pipelines fast:** integration defects slip onto main. Retain sufficient core protection and run broader checks at appropriate stages.
- **Rerunning until green:** hides flaky tests and corrupts evidence. Save logs and investigate root causes.
- **Disabling tests without owners:** loses protection with no one accountable for restoration. Use a time-bound quarantine process.
- **Relying on caches or local machines:** builds are not reproducible from clean checkouts. Pin environments and dependencies.
- **Merging half-finished features turned on:** users may encounter incomplete flows. Use feature flags or compatible incremental steps.
- **Treating reviews as a formality:** green CI does not catch every design or requirement flaw. Review both behavior and tests.
- **Having no workflow when main is red:** more changes pile onto a broken baseline. Prioritize restoring main before resuming merges.
- **Measuring success solely by green rate:** weak or skipped tests can still produce green builds. Evaluate assertion quality, behavioral coverage, and flakiness.

Keeping the main branch equipped with a trustworthy test suite is a shared team responsibility. TDD produces tests describing behavior during development; review and CI verify changes on the exact integrated version; branch protection keeps those rules consistent. When tests are stable, builds are reproducible, PRs are small in scope, and main is restored promptly on failures, the main branch becomes a reliable foundation for the whole team to keep building and shipping software.

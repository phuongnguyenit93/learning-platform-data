# Recording Outcomes and Defining Stop Conditions for Refactoring

> **Chapter:** Refactoring Workflow  
> **Focus:** A refactor is only complete when the team verifies that behavior to preserve still holds, structural goals have been met to the required degree, and remaining risks are documented. This lesson shows how to define acceptance criteria before editing, gather before/after evidence, check tests and metrics, record changes and impacts, set stop conditions, and decide whether to continue, roll back, or accept remaining work. The goal is concluding refactoring with a verifiable, handoff-ready decision rather than stretching indefinitely just to make code "prettier."

## Learning Objectives

After this lesson, you can:

1. Define expected outcomes of a refactor using **behavioral invariants**, structural outcomes, and acceptance criteria.
2. Record pre-change state as a basis for post-refactor comparison.
3. Verify using tests, dependency/call-site reviews, appropriate metrics, and operational evidence.
4. Distinguish **goal achieved**, **partially achieved**, **not achieved**, and **out-of-scope findings discovered**.
5. Set stop conditions based on goals, risk, cost, scope, and marginal benefit.
6. Choose to continue, stop intentionally, roll back, or create an owned follow-up.
7. Write a concise refactoring record so others understand what changed, evidence, trade-offs, and residual risks.

## 1. Why Record Outcomes and Stop Conditions?

Refactoring changes code structure to improve readability, testability, or modifiability while preserving required behavior. Looking only at a diff and seeing classes or methods split does not tell the team whether the goal was actually met.

A refactor might:

- Keep the happy path intact while dropping a rare error path.
- Reduce LOC while increasing dependencies and indirection.
- Split a class into several files while business rules remain copied in consumers.
- Make unit tests easier while integration behavior shifts.
- Meet the initial goal while exposing another issue beyond scope.
- Fail to finish safely because tests, contracts, or a migration plan are missing.

Therefore, before starting, define **what will prove the work succeeded**, and when to stop. Without criteria, refactoring easily drags on by intuition or stops prematurely right when code compiles.

## 2. Define Outcomes Before Editing

A strong refactoring goal states both the behavior and the structure to improve.

### 2.1. Behavioral invariants

A behavioral invariant is a property that must continue holding after refactoring, for example:

- Identical valid inputs yield identical business results.
- Validation, authorization, and error mapping preserve semantics.
- Side-effect ordering remains unchanged where required by contracts.
- Transactions, idempotency, and consistency are not weakened.
- Public APIs maintain committed compatibility.
- Required logging/auditing continues to be emitted.

Not every implementation detail needs preserving. Clarify explicitly what is contract and what may change.

### 2.2. Structural outcomes

Structural goals should be concrete, such as:

- Calculation policy has its own owner and does not read ORM models directly.
- Consumers depend on a capability-oriented interface rather than a concrete repository.
- Duplicated eligibility rules converge into a single source with a clear contract.
- Orchestration methods no longer contain serialization and provider-specific retries.
- Dependency direction across related modules has no cycles.

Avoid vague criteria like "cleaner code," "nicer architecture," or "lower complexity" without specifying where and why.

### 2.3. Sample acceptance criteria

| Group | Verifiable criterion |
| --- | --- |
| Behavior | Characterization tests for pre-refactor input/error cases all pass. |
| Contract | Public APIs and error codes remain unchanged outside approved changes. |
| Responsibility | Calculation is owned by `CompletionRateCalculator`; persistence lives in adapters. |
| Dependencies | Core does not import ORM/provider packages; no new cycles within scope. |
| Tests | Related unit/contract/integration tests pass. |
| Maintainability | A sample KPI update only requires editing the policy and its tests. |
| Operations | Critical logs/audits/metrics remain present with correlation. |
| Scope | No expansion into unrelated modules without a new decision. |

Criteria must fit the actual goal. Not every refactor requires performance metrics or deployment checks.

## 3. Record the Baseline Before Refactoring

You cannot evaluate "better" without knowing the initial state.

### 3.1. Technical baseline

Record what helps evaluate the goal:

- Files, classes, methods, and consumers in scope.
- Related call graphs or dependency directions.
- Existing tests, missing tests, and flaky tests.
- Complexity/duplication/churn if those motivated the refactor.
- Public APIs, schemas, event contracts, or persistence behaviors.
- Pre-change build/test commands and results.

You do not need to collect every metric in the repository. Choose evidence that answers the acceptance criteria.

### 3.2. Behavioral baseline

Characterization tests capture current outputs and side effects. In legacy code, they uncover actual behavior before moving logic.

However, existing behavior may be capturing a bug. Mark which cases are expected behavior and which are known bugs to address separately. Never accidentally turn a bug into a contract just because a snapshot captured it.

### 3.3. Risk baseline

Record known risks: untested rare branches, external dependencies lacking contracts, non-reversible migrations, concurrency assumptions, or data quality issues. After refactoring, you should know which risks decreased and which remain.

## 4. Running Example: Refactoring a Learning Progress Report Flow

Suppose `ReportModule` reads progress data, computes completion rates, builds CSVs, and sends emails. The refactoring goal is separating calculation policies from persistence, export, and notification.

### 4.1. Goal and scope

- Preserve the completion rate formula and rounding.
- Preserve behavior when there are zero required lessons.
- Preserve error semantics for course not found and unavailable data source.
- Move calculation into a pure, independently testable module.
- Move database/provider details into adapters.
- Do not change the public HTTP response schema this round.

### 4.2. Acceptance criteria

1. Pre-refactor characterization tests continue passing.
2. Calculator unit tests cover empty, normal, and boundary inputs.
3. Integration tests confirm repository mapping and email adapter contracts.
4. Core imports neither database drivers nor mail SDKs.
5. No duplicate formulas remain in in-scope consumers.
6. API responses, error codes, and audit events keep their semantics.

### 4.3. Baseline evidence

| Evidence | Before refactor |
| --- | --- |
| Calculation owner | Inside `ReportModule.build()`. |
| Persistence coupling | Module holds concrete repository. |
| Notification | Calls mail gateway directly. |
| Tests | One end-to-end integration test; no calculator unit tests. |
| Public API | `CourseProgressReport` response schema used by two consumers. |
| Known risk | Error mapping for timeouts and not-found not tested individually. |

These figures are illustrative examples; in real projects, record measured data.

## 5. Multi-Layer Post-Refactor Verification

One green test command does not prove every acceptance criterion was met. Apply appropriate verification layers.

### 5.1. Behavioral verification

- Run characterization/regression tests.
- Compare outputs against baseline for representative inputs and boundary cases.
- Verify error paths, authorization, and validation.
- Verify side-effect ordering and transaction behavior if applicable.
- Verify idempotency/retries if refactoring touched control flow.

### 5.2. Structural verification

- Inspect dependency graphs/import directions in scope.
- Check for concrete infrastructure types leaking into core.
- Check for remaining duplicate rules in relevant consumers.
- Check whether new classes/modules have clear responsibilities and contracts.
- Check whether new abstractions have real consumers or only forward calls.

### 5.3. Maintainability verification

Pick a representative change and check where edits land after refactoring. For example, does changing rounding policy still require editing serializers or email adapters? If unrelated areas still need edits, the boundary goal is not yet met.

Never measure maintainability solely by file count, LOC, or method count. A structure with more files can still be better when responsibilities and dependencies are clear.

### 5.4. Operational verification when needed

If refactoring affects runtime boundaries, check logs, metrics, traces, latency, error rates, resource usage, and rollout behavior. For purely internal changes, separate production observation may not be necessary.

## 6. Before and After Comparison

| Criterion | Before | After | Conclusion |
| --- | --- | --- | --- |
| Calculation ownership | Inside `ReportModule`. | `CompletionRateCalculator`. | Met if consumers invoke policy via contract. |
| Persistence dependency | Concrete repository in module. | `ProgressReader` port and SQL adapter. | Met if core imports no driver. |
| Formula duplication | Several consumers hold copies. | Single policy owner. | Met once confirmed no callers use old copy. |
| Behavior tests | Overall integration test. | Unit + contract + integration. | Met if stated branches are covered. |
| Public response | Old schema. | Old schema. | Unchanged per scope. |
| Error semantics | Some errors untested individually. | Typed mappings and tests. | Met only when cause/retryability match contract. |

Never write "complexity dropped 30%" without measurements using the same tool, version, and scope. When citing metrics, include tool, version, unit, and measured region.

## 7. Classifying Outcomes

Not every refactoring ends in a blanket PASS.

| Status | When to use | Next action |
| --- | --- | --- |
| **Completed** | In-scope acceptance criteria met and residual risks accepted. | Record outcomes, review, and close work item. |
| **Partially completed** | Some goals met, others unmet yet cleanly separable. | Record remaining items, owners, and follow-ups. |
| **Blocked** | Missing prerequisites like tests, permissions, contracts, or environments. | Record blocker and unblocking criteria. |
| **Rolled back** | Change introduced unacceptable regressions/risks. | Restore safe state, retain evidence, and design alternative. |
| **Stopped by decision** | Marginal benefit lower than cost/risk, or scope shifted. | Record rationale, mitigations, and revisit triggers. |

Never mark Completed just because a PR merged. Verify actual outcomes against committed criteria.

## 8. Stop Conditions: When Is Enough Enough?

Refactoring can continue indefinitely if the goal is "make everything cleaner." Set stop conditions upfront and revisit them as new evidence arrives.

### 8.1. Stop when acceptance criteria are met

Once behavior is protected, target structure is clear, right tests pass, and no new regressions exist, stop—even if out-of-scope improvement opportunities remain.

### 8.2. Stop when marginal benefit is low

Another round of Extract Method might merely rename things and add indirection without clarifying responsibilities. If additional gain is negligible, stop.

### 8.3. Stop when risk exceeds control

If advancing requires changing APIs, schemas, and many consumers without a migration or rollback plan, do not push forward just to finish an idealized diagram. Stop at a safe seam and plan separately.

### 8.4. Stop when new scope emerges

If refactoring one module exposes issues in payments, authentication, or data migrations outside scope, file separate issues. Expand the current effort only if owners evaluate and accept the impact.

### 8.5. Stop when evidence is insufficient

If reliable tests are absent and behavior is unclear, pause structural edits and create characterization tests or spikes to reduce uncertainty.

## 9. Deciding to Continue, Roll Back, or Hold a Partial State

### 9.1. Continue

Continue when acceptance criteria remain unmet, the next step is clearly scoped, verification exists, and risk stays within agreed limits.

### 9.2. Roll back

Roll back when a regression threatens contracts, data integrity, security, or operations and no safe in-scope fix exists. Keep tests/reproduction evidence so the error is not repeated.

Rollback must account for migrations and side effects. Reverting code does not undo written data or sent messages. You may need forward fixes, compensations, or verified restore plans.

### 9.3. Hold a partial state

You can keep a safe independent refactoring step and pause the rest if dependencies/contracts allow. Record clearly which modules migrated, which remain legacy, which adapters maintain compatibility, and who owns the next step.

Never leave two implementations running concurrently without explicit routing and ownership.

## 10. Residual Risks and Follow-Ups

Post-refactor, risks may remain:

- Tests do not cover a rare branch.
- An external consumer outside the repo still uses the old API.
- Compatibility adapters are temporary solutions.
- Metrics lack sufficient post-rollout data.
- Another module holds a duplicated rule out of scope.
- A migration is incomplete or requires consistency monitoring.

Every residual risk needs a description, impact, owner, and trigger. Do not file issues for every hypothetical worry; record only grounded risks requiring tracking.

### 10.1. Distinguish residual risk from scope creep

Residual risk is a remaining concern tied to decisions just made. Scope creep is expanding goals to new issues unnecessary for verifying current outcomes. Record both, yet keep only what is genuinely required inside this refactor.

## 11. Example: When Tests Pass Yet the Goal Is Unmet

Suppose the team extracts `CompletionRateCalculator` from `ReportModule`, and all unit tests pass. However, the dashboard still calculates a similar formula itself and the email service performs its own rounding.

You cannot conclude "duplicate policy has been eliminated." Calculator tests prove the calculator works; they do not prove every consumer uses it.

Needed actions:

1. Find callers and copies using code search/dependency graphs.
2. Verify whether the formulas share identical semantics.
3. If the same policy, migrate consumers step by step.
4. If semantics differ, give them distinct names/owners and document the rationale.
5. Run contract tests at each consumer.

Completion requires in-scope consumers depending on the right policy owner or having differences explained—not just unit tests on the calculator.

## 12. Example: Better Metrics Yet Behavior Regression

A method is split into four smaller functions, lowering complexity on the main method. However, a new function bypasses an authorization check when invoked directly from a background job.

Structural metrics improved while a behavioral invariant broke. The outcome is **not achieved**; restore authorization semantics, add tests across all entry points, and re-evaluate the boundary.

Never let pretty metrics compensate for behavioral regressions.

## 13. Example: Intentional Stop After a Small Seam

A legacy repository has many callers and lacks characterization tests. The team adds a `ProgressReader` facade, migrates new consumers to the facade, and leaves storage migration for later.

If the goal this round was preventing new coupling and creating a seam for future migration, you can stop once:

- New consumers import only `ProgressReader`.
- No new ORM imports appear outside adapters.
- Contract tests confirm semantics.
- Legacy callers are inventoried with owners.
- Follow-up migration has clear triggers/roadmaps.

This is a bounded yet complete result within scope. Do not claim all legacy coupling was removed.

## 14. Recording Changes and Evidence

A refactoring record can live in a PR description, issue, or engineering decision log per team convention.

~~~text
Refactoring:
Problem / smell:
Scope and callers:
Behavioral invariants:
Structural outcomes:
Baseline evidence:
Changes made:
Tests and commands:
Before/after comparison:
Acceptance criteria:
Result: COMPLETED | PARTIAL | BLOCKED | ROLLED_BACK | STOPPED
Residual risks:
Follow-up owner and issue:
Stop/rollback rationale:
Review date / trigger:
~~~

### 14.1. Recording reproducible test evidence

Record commands, required environments, and summary results. Example:

~~~text
Command: pnpm test --filter report-domain
Result: PASS (24 tests)
Command: pnpm test --filter report-adapters
Result: PASS (11 tests)
Command: pnpm lint
Result: PASS
Scope: report domain and adapter packages
Not run: full end-to-end suite (external mail sandbox unavailable)
~~~

These commands and counts are examples. Never report a test as PASS if it did not actually run; state clearly which tests did not run and why.

## 15. Outcome Review Checklist

### Behavior

- [ ] Do invariants and public contracts in scope still hold?
- [ ] Are happy paths, boundary cases, and key error paths tested?
- [ ] Do authorization, transactions, side effects, and idempotency preserve semantics?
- [ ] Were any unintended behavior changes avoided?

### Structure

- [ ] Are target responsibilities/ownership clear?
- [ ] Is dependency direction sound with no new cycles?
- [ ] Do in-scope consumers use the expected contract?
- [ ] Did we avoid creating forwarding-only abstractions or new policy duplicates?

### Evidence

- [ ] Were baseline and post-refactor outcomes compared?
- [ ] Are test commands/results reported accurately?
- [ ] Do metric comparisons use the same tool/version/scope?
- [ ] Are limitations and unexecuted tests clearly recorded?

### Completion

- [ ] Is each acceptance criterion checked off individually?
- [ ] Do residual risks have owners and triggers?
- [ ] Is out-of-scope work split into appropriate follow-ups?
- [ ] Does the continue/stop/rollback decision have rationale?
- [ ] Does the PR/decision record explain outcomes well enough for reviewers?

## 16. Reference Scenarios

### A — Unit tests pass, consumers unmigrated

The new calculator has good tests, yet two consumers still use copied formulas. The single-policy-owner goal is unmet; locate callers and migrate them or document differing semantics.

### B — Behavior intact, clearer boundaries

Tests and contracts stay intact; consumers call only ports; adapters own the ORM. If dependency-direction criteria are met, you can finish even if file count rose.

### C — LOC dropped, coupling rose

A large helper moved to `SharedUtils` and many modules import it. Do not declare success by LOC; evaluate ownership and dependencies.

### D — Complexity dropped, error semantics changed

Refactoring consolidated `catch` blocks and turned not-found into a generic 500. That is a contract regression; incomplete.

### E — Flaky test suite

One test is unstable due to an external service. Document that the test does not provide reliable evidence, replace it with stable contract/integration tests or log a blocker; never claim all behavior is verified.

### F — Migration already persisted data

Code revert does not restore data. Use forward fixes, compensation, or verified restore plans and confirm data integrity before closing.

### G — New scope discovered

Refactoring reports reveals the authentication module also has smells. File a follow-up with an owner; do not expand the current PR unless needed for acceptance criteria.

### H — Upcoming sunset lowers marginal benefit

The module will soon be replaced, acceptance criteria are met, and remaining tweaks do not meaningfully lower risk. Stop, document residual risks, and note sunset triggers.

### I — No rollback strategy

Refactoring changes schema and API simultaneously. Stop before production rollout until migration/compatibility and rollback plans exist.

### J — Public API has external consumers

Internal tests pass yet SDK consumers are unverified. Keep compatibility or record migration/versioning blockers before declaring completion.

### K — Incomparable metrics

Before used an older analyzer version, after used a newer version with different rules. Do not claim metrics improved/degraded; re-run baseline with the same version/scope or note the limitation.

### L — Scoped partial completion

An independent Extract Class step met responsibility criteria while service splitting is deferred. Mark the current part Completed if its acceptance criteria are independent; file a separate follow-up.

### M — Rare concurrency regression

Unit tests pass yet integration load tests reveal a race. Behavioral invariants failed; fix or roll back and add concurrency tests.

### N — Only style cleanup left

Acceptance criteria are met; a few variable names or formatting tweaks remain unrelated to the goal. Stop or make a small convention-driven cleanup; do not prolong refactoring.

### O — Accepted residual risk

An out-of-scope legacy consumer still uses the old adapter, with an assigned owner and migration date. You can close the current scope if compatibility is assured and risk is documented.

### P — No pre-edit evidence

No baseline/tests exist and old outputs at rare boundaries are unclear. Build characterization tests/spikes; you cannot conclude behavior preservation from code review alone.

### Q — Unsafe rollback

Side effects already emitted irreversible messages. Need reconciliation/compensation or forward fix; reverting code alone is insufficient.

### R — Further refactoring brings no benefit

Adding abstractions only lengthens call chains without cutting coupling or change impact. Stop due to diminishing returns and record rationale.

## 17. Self-Check Exercises

### Exercise 1 — Are passing tests enough?

Calculator unit tests pass, yet the dashboard still holds a copied formula. **Hint:** Single-policy-owner criterion unmet; check callers and semantics.

### Exercise 2 — Complexity down, behavior broken

Complexity dropped, yet authorization is skipped in background jobs. **Hint:** Behavioral regressions outweigh metrics; incomplete, must fix or roll back.

### Exercise 3 — LOC rose after refactoring

Code was split into policies and adapters with clear contracts. **Hint:** Higher LOC is not automatically failure; evaluate responsibilities, coupling, and testability.

### Exercise 4 — Tests not executed

External mail sandbox is unavailable. **Hint:** Record unexecuted tests, use suitable contract tests, and do not claim integration behavior was verified.

### Exercise 5 — Additional smell spotted

Inside a report PR, you notice auth module issues out of scope. **Hint:** Create a follow-up/owner; expand only if required to satisfy current criteria.

### Exercise 6 — Migration committed

Code revert cannot reverse data. **Hint:** Use verified forward fixes, compensations, or restores; verify integrity.

### Exercise 7 — No baseline

The team does not know legacy outputs at rare boundaries. **Hint:** Characterization tests/spikes before structural edits; cannot claim preservation yet.

### Exercise 8 — Endless refactoring

The team keeps renaming and extracting helpers even though goals are met. **Hint:** Use acceptance criteria and marginal benefit to stop.

### Exercise 9 — External API consumer

Internal tests pass yet SDK clients are unchecked. **Hint:** Verify compatibility/versioning or log a blocker before release.

### Exercise 10 — Legacy adapter still exists

One legacy consumer has not migrated, yet the adapter guarantees the contract with an owner and migration date. **Hint:** Can complete current scope if residual risk is recorded and no new consumers depend on the old implementation.

### Exercise 11 — Metric tool version changed

Post-refactor complexity is lower, yet the analyzer also changed its algorithm. **Hint:** Re-compare under the same version/rules/scope or refrain from metric conclusions.

### Exercise 12 — Flaky test

An integration test passes intermittently. **Hint:** Do not treat it as reliable evidence; stabilize the test or explicitly document blockers/limitations.

### Exercise 13 — Side effect already emitted

The queue already received the command before rollback. **Hint:** Reconcile consumer state, idempotency, and compensation; code revert does not recall messages.

### Exercise 14 — Partially completed scope

An independent Extract Class met criteria; service migration will happen later. **Hint:** Can close the independent step and create a clear follow-up.

### Exercise 15 — Remaining style issues

Acceptance criteria are met while a few variable names are suboptimal. **Hint:** Stop if unrelated to goal; handle cleanup separately per convention.

### Exercise 16 — Dependency direction unmet

Core still imports the SDK despite an interface existing. **Hint:** Structural outcome unmet; check contract placement and source dependency direction.

### Exercise 17 — Unowned residual risk

An out-of-scope caller has not migrated and has no owner. **Hint:** Do not mark system-wide Completed; assign an owner/trigger or mark partial/stopped appropriately.

### Exercise 18 — Further refactoring not worthwhile

Extra abstractions do not reduce coupling, test cost, or change impact. **Hint:** Stop under diminishing returns and record rationale.

## 18. Refactoring Completion Record Template

~~~text
Title / PR:
Module and scope:
Original smell / problem:
Intended outcomes:
Behavioral invariants:
Acceptance criteria:
Baseline evidence:
Changes made:
Tests / commands / results:
Before-after comparison:
Result: COMPLETED | PARTIAL | BLOCKED | ROLLED_BACK | STOPPED
Residual risks:
Out-of-scope findings:
Follow-up owner / issue:
Stop or rollback rationale:
Review date / revisit trigger:
~~~

### 18.1. Checklist before closing a refactoring effort

- [ ] Were behavior and structure goals clearly written from the start?
- [ ] Does the baseline have enough evidence for comparison?
- [ ] Was each acceptance criterion checked individually?
- [ ] Are test commands/results accurately recorded and reproducible?
- [ ] Were error paths, side effects, authorization, and compatibility verified where relevant?
- [ ] Were dependencies/call sites in scope verified?
- [ ] Do before/after metrics use the same tool/version/scope?
- [ ] Are regressions and verification limits clearly documented?
- [ ] Do residual risks have impact, owner, and triggers?
- [ ] Do out-of-scope follow-ups have issues/owners?
- [ ] Does the Completed/Partial/Blocked/Rolled back/Stopped status match the evidence?
- [ ] Can stop conditions and rollback rationale be explained to reviewers?

## 19. Key Takeaways

- **Define outcomes before editing:** behavioral invariants, structural outcomes, and acceptance criteria.
- **Record a baseline:** behaviors, tests, callers, dependencies, metrics, and related risks.
- **Verify across layers:** behavior, contracts, structure, tests, and operations when needed.
- **Compare before/after using identical scope and measurement.** LOC or file count alone never proves quality.
- **Classify outcomes honestly:** Completed, Partial, Blocked, Rolled back, or Stopped by decision.
- **Set stop conditions:** acceptance criteria met, low marginal benefit, unmanageable risk, new scope, or lacking evidence.
- **Rollbacks must account for side effects and data.** Reverting code does not undo migrations or published messages.
- **Document residual risks and follow-ups:** owner, impact, review date, and triggers.
- **Never stretch refactoring in pursuit of perfection.** Stop when goals are met and remaining tweaks are not worth current cost/risk.

Before closing a refactoring effort, ask: **"What evidence shows behavior to preserve still holds?", "Which structural goals were genuinely met?", "What risks remain and who will track them?", "What conditions tell us to continue or roll back?"** When the answers are clearly recorded, the team can wrap up transparently and keep evolving the system with shared understanding.

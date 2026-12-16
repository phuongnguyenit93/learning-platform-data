# Writing a Before-and-After Dossier Covering Signals, Hypotheses, Changes, and Evidence

> **Chapter:** Scenarios and Practice  
> **Focus:** Identifying a code smell is only the starting point. To know whether a refactoring solved the right problem, you must record observed signals, hypotheses about the cause, context, and baseline before editing; afterward, record exact changes, verification results, and limitations of the evidence. This lesson guides building reproducible dossiers, distinguishing observations from inferences, linking changes to hypotheses, comparing before and after under identical conditions, and drawing proportionate conclusions. Good dossiers help reviewers understand decisions, future teams evaluate effectiveness, and everyone avoid gut-feel refactorings.

## Learning Objectives

After this lesson, you will be able to:

1. Record smells using concrete signals from code, callers, change history, tests, and runtime.
2. Write falsifiable hypotheses stating expected causes and impacts if true.
3. Establish a pre-refactor baseline covering scope, behavior, dependencies, metrics, and related risks.
4. Write a change log tying each edit to a hypothesis and acceptance criteria.
5. Collect post-refactor evidence from tests, code search, dependency graphs, metrics, and operations when relevant.
6. Compare before and after without confusing correlation with causation or hiding limitations.
7. Produce a concise evidence dossier for reviews, handoffs, and decision tracking.

## 1. Why Do We Need a Before-and-After Dossier?

A PR may state "Extract Class to fix Large Class," yet reviewers still do not know:

- Is the class large because of many fields/methods, or because of multiple reasons to change?
- Which callers are impacted and which responsibilities are mixed?
- What hypothesis suggests splitting the class will lower change coupling?
- Which behaviors must remain intact?
- Which tests prove it?
- After the change, did dependencies actually decrease or just shift behind another facade?

Without a dossier, teams often rely on the diff as sole proof. A diff shows what changed in code; it does not by itself prove the original smell was real, the hypothesis was right, or the outcome improved.

A useful dossier connects four parts:

1. **Signal:** what was observed, with location and source.
2. **Hypothesis:** an explanation of the signal and a testable prediction.
3. **Change:** the action chosen to test the hypothesis.
4. **Evidence:** before/after results, including what passed, what did not, and limitations.

Do not turn every tiny refactor into a lengthy report. Keep dossier depth proportional to blast radius, uncertainty, cost, and risk.

## 2. Distinguishing Signals, Hypotheses, and Conclusions

| Element | Example | What Cannot Yet Be Concluded |
| --- | --- | --- |
| **Signal** | `ReportService` has 14 dependencies and 6 method groups covering export, email, and persistence. | Does not yet prove the class holds independent responsibilities. |
| **Hypothesis** | Export and notification change for different reasons than calculation; separating boundaries will reduce change coupling. | Unknown without checking PR history and callers. |
| **Conclusion** | After refactoring, rounding changes edit only the calculator and its tests; export/email remain untouched. | Conclusion holds only within observed scope and change samples. |

### 2.1. Signals Must Be Observable

Writing "code is hard to read" is an opinion. Writing "`buildReport()` has three database-failure branches, four CSV formatting branches, and calls the mail SDK directly; the last 5 PRs modified export independently of calculation" lets others verify it.

Signals can come from source code (method/class size, branches, fields, imports, dependencies), the call graph (callers, fan-in/fan-out, shared state), version control (churn, co-change, commit/PR history), tests (complex fixtures, heavy mocking, flakiness, missing branches), runtime (latency, error rates, resource usage, duplicate events), and team workflow (multiple owners coordinating on small edits).

Metrics are signals for selecting areas to inspect. Never use a single number as a design conclusion.

### 2.2. Hypotheses Must Be Falsifiable

A sound hypothesis states the suspected cause, observable consequences, a testable intervention, evidence that would support it, and evidence that would refute or revise it.

Example:

> Hypothesis: `ReportService` holds multiple responsibilities because calculation, persistence, and export change independently. If calculation is extracted into a pure policy and export into an adapter, rounding changes will no longer require editing persistence/export. The hypothesis is supported if a sample rounding change touches only the calculator and its tests while the output contract holds.

This hypothesis is refuted if callers still must update export, or calculation still depends on persistence.

## 3. Scoping the Dossier

Before collecting data, define affected modules/packages and files; the smell or problem under investigation; direct and indirect callers/consumers; behaviors/APIs/data contracts to preserve; the historical time window for churn analysis; and environments/test suites needed for verification.

Do not expand the dossier to the entire repository when the question concerns a single module. Conversely, do not restrict scope to one class when an API change affects external consumers.

### 3.1. Record Timestamp and Version

A baseline needs a commit SHA or branch, collection date, analyzer/test tool versions, and relevant configurations. Otherwise, later comparisons can diverge simply because code, tools, or scope shifted.

### 3.2. Choose a History Window with Reason

For example, inspect 3–6 months of PR history to spot co-change. That is only a reference window; annually released products or low-churn modules may need longer windows. Document why the window was chosen and which changes fall outside the dataset.

## 4. Pre-Refactor Dossier: Baseline

A good baseline captures current state well enough to test the hypothesis without trying to collect everything.

### 4.1. Structural Baseline

Record classes/methods and currently identified responsibilities; primary dependencies, concrete types, and shared state; callers and public APIs; relevant data/error flows; and regions commonly modified together.

| Component | Current State |
| --- | --- |
| `ReportService.build()` | Reads data, calculates rates, generates CSV, sends email. |
| Persistence | Calls concrete `ProgressRepository`. |
| Export | Calls `CsvFormatter` and writes files directly. |
| Notification | Calls `MailClient` directly. |
| Consumers | HTTP controller and scheduled job. |

### 4.2. Change-History Baseline

Do not just count commits. Read a sample of PRs to see which changes routinely cross responsibilities, which files co-change, which regressions stem from dependencies or duplicated policies, and whether editing one rule requires coordinating multiple owners.

Watch out for massive commits that skew numbers. Document sampling choices and history limits.

### 4.3. Behavioral Baseline

List outputs for normal and boundary inputs; empty/missing data semantics; validation, authorization, and error codes; side effects, transactions, and ordering; serialization/rounding/timezones; and public APIs and compatibility.

Where behavior is unclear, mark `UNKNOWN` and write characterization tests or run a spike before deep refactoring.

### 4.4. Metric Baseline

| Metric | Illustrative Baseline | Notes |
| --- | ---: | --- |
| `ReportService` dependencies | 9 | Constructor dependencies counted within defined scope. |
| Identified direct responsibilities | 4 | Classified by use case; requires qualitative review. |
| `build()` complexity | 17 | Record analyzer, version, and rule. |
| Sample PRs editing both export and calculation | 4/6 | Last 6 PRs sampled; not representative of all history. |

These figures are illustrative examples, not measurements from a real repository. In an actual dossier, record exact values, tools, scope, and measurement dates.

## 5. Formulating Strong Hypotheses

### 5.1. Hypothesis Formula

You can use this structure:

> Because **[suspected cause]**, when **[type of change]** happens, **[observed cost/impact]** occurs. If **[specific intervention]**, we predict **[observable outcome]** while preserving **[behavioral invariants]**.

### 5.2. Examples by Smell

| Smell | Hypothesis | How to Verify |
| --- | --- | --- |
| Long Method | Method mixes validation and persistence, forcing validation edits to touch persistence code. | Trace a change scenario and test both responsibilities independently. |
| Large Class | Class has two groups of reasons to change and two distinct consumer groups. | Inspect PR/co-change history, callers, and ownership. |
| Duplicate Code | Copies represent a single business policy and risk drifting apart. | Compare semantics, edit history, and contract tests. |
| Feature Envy | Method uses extensive data/behavior of another object and changes alongside it. | Inspect data access, callers, and change history. |
| Shotgun Surgery | One policy change forces edits across many files/modules. | Trace one change request across PRs and dependency graphs. |
| Primitive Obsession | Multiple callers duplicate validation for the same concept. | Locate duplicated validation and invalid inputs reaching domain logic. |

You do not have to refactor immediately just because a hypothesis is supported. You may still need evidence on cost/risk and option comparisons.

### 5.3. Rival Hypotheses

To counter confirmation bias, record at least one alternative explanation:

- The method is long because of generated/schema contract mapping, not mixed responsibilities.
- Similar code fragments carry different domain policies.
- Multiple files changed together because of a cross-cutting feature, not bad module boundaries.
- Tests need many mocks because the integration boundary genuinely has many dependencies, not poor class design.

A strong dossier records both supporting evidence and counter-evidence.

## 6. Change Plan Linked to the Hypothesis

Each change should link to a hypothesis or acceptance criterion. Avoid refactoring multiple unrelated things at once, which makes it impossible to tell which edit produced which effect.

| Step | Change | Hypothesis Tested | Behavior to Preserve |
| --- | --- | --- | --- |
| 1 | Add characterization tests. | Legacy behavior can be explicitly specified. | Output/error contracts. |
| 2 | Extract `CompletionRateCalculator`. | Calculation is independent of persistence. | Formulas and rounding. |
| 3 | Inject `ProgressReader` port. | Core needs no ORM knowledge. | Empty/not-found/error semantics. |
| 4 | Move export to an adapter. | Export is not calculation's responsibility. | CSV schema and encoding. |
| 5 | Run caller/contract tests. | Consumers stay insulated from new implementation. | Public API compatibility. |

### 6.1. Small Changes Clarify Attribution

If you change algorithms, APIs, schemas, and deployment topology at the same time, test failures become hard to diagnose. Break changes into independently verifiable steps whenever risk permits.

Do not split mechanically if doing so creates invalid intermediate states. Document dependencies between steps and safe stopping points.

## 7. Change Log: Record What Was Done, Not Just What Was Planned

The change log must match the actual diff:

| Item | What to Record |
| --- | --- |
| Commit/PR | Exact link or identifier. |
| Files/components | Components actually modified. |
| Structural change | Extract, Move, Replace, Introduce port/adapter, Remove duplicate. |
| Behavior change | Unchanged, or explicitly approved changes. |
| Compatibility | Adapters, versioning, or deprecations if any. |
| Tests | New tests, tests executed, and results. |
| Deviation | Differences from the initial plan and why. |
| Residual risk | Anything still unverified. |

Example:

~~~text
PR: refactor/report-calculation
Change: Extract CompletionRateCalculator from ReportService.
Change: Replace concrete repository dependency with ProgressReader port.
Behavior: Formula, rounding and response schema unchanged.
Tests added: calculator boundary tests and repository contract tests.
Deviation: Notification adapter not moved in this PR; no dependency on calculation extraction.
Residual risk: External scheduled consumer not covered by repository integration test.
~~~

Do not write "all responsibilities separated" if notification/export still live in the class. Describe only the scope actually completed.

## 8. Post-Refactor Evidence

Evidence should directly answer the hypothesis and acceptance criteria.

### 8.1. Test Evidence

Record which tests ran, their scope, results, and which tests did not run: unit tests for policies/value objects; contract tests for ports/adapters; integration tests for persistence/providers; regression tests for legacy behavior; concurrency/performance tests if runtime paths were touched.

Passing tests prove only the behaviors those tests actually cover. Do not extrapolate from one unit test to every caller.

### 8.2. Structural Evidence

Check whether core still imports infrastructure packages; which consumers migrated to the new contract; where duplicated logic remains in scope; whether dependency cycles were introduced; whether the new API burdens callers; and whether new abstractions own clear responsibilities/behaviors rather than merely forwarding calls.

You can use code search or dependency graphs, recording exact queries, scope, and tool limitations.

### 8.3. History Evidence

Over time, track subsequent similar changes: how many files does a policy update now touch; did cross-module co-change drop; how did PR review/cycle time shift; did related defects/rollbacks decline?

Right after merging, long-term metric data is usually unavailable. Mark `PENDING` and revisit after several change events or an appropriate cycle.

### 8.4. Runtime Evidence

If the change affects runtime behavior, compare latency, error rates, throughput, resource usage, cache freshness, and retries. Use identical environments/traffic profiles where possible; document differences if conditions do not match.

## 9. Before-and-After Comparison

| Criterion | Before | After | Evidence / Conclusion |
| --- | --- | --- | --- |
| Calculation ownership | Inside `ReportService`. | `CompletionRateCalculator`. | Code search and dependency review. |
| Database coupling | Concrete repository. | `ProgressReader` port. | Core import graph contains no ORM. |
| Export responsibility | Same class as calculation. | Separate adapter. | Call graph and tests. |
| Formula copies | Two copies in scope. | Single policy owner. | Search + consumer contract tests. |
| Behavior | Baseline output/error cases. | Equivalent outcomes. | Characterization/regression tests. |
| Change cost | Sample PRs touched many files. | Needs observation over next edits. | `PENDING`, insufficient data yet. |

Do not treat `PENDING` as failure or success. It simply indicates that time or future change events are needed to measure.

### 9.1. Use Identical Measurement Methods

Metric comparisons are only valid when keeping the same tool/version, rules/configuration, file scope, units/formulas, and environment/traffic profile for runtime metrics.

If the analyzer changed versions, re-run the baseline under the new version or note explicitly that direct comparison is invalid.

### 9.2. Do Not Equate Correlation with Causation

Smaller PRs after refactoring might stem from simpler features, a different team, or fewer changes overall. To conclude a refactoring lowered change cost, examine multiple similar change events and confounding factors.

## 10. Evaluating the Hypothesis: Supported, Rejected, or Inconclusive?

| Outcome | Meaning | How to Record |
| --- | --- | --- |
| **Supported** | Evidence matches predictions within scope. | State evidence and limitations. |
| **Rejected** | Evidence contradicts predictions. | State what refuted it and next adjustments. |
| **Inconclusive** | Lacking tests/data or noisy results. | State unknowns and plan to gather more evidence. |
| **Partially supported** | Some predictions held while others failed. | Break conclusions down per criterion. |

For instance, extracting the calculator enabled independent testing and removed ORM dependencies from core, yet callers still had to change because response mapping was unstable. The conclusion might be supported for dependency direction, inconclusive for caller stability.

Never force every dossier to end with "refactor succeeded." An early rejected hypothesis is still a valuable result if it prevents shipping a pointless abstraction.

## 11. Dossiers for Common Code Smells

### 11.1. Long Method

**Signals:** method mixes multiple stages, unrelated state/local variables, multiple branch groups.

**Hypothesis:** logic groups can change independently and can be extracted into meaningfully named operations.

**Baseline:** callers, branches, behavior, test coverage, complexity, and side effects.

**After change:** test each operation, verify orchestration, side-effect ordering, and readability of the call flow.

### 11.2. Large Class

**Signals:** many dependencies, method/field groups with distinct purposes, class changes for multiple requirement types.

**Hypothesis:** class holds multiple responsibility owners and can be split along change axes.

**Baseline:** co-change, fan-in/fan-out, callers, data ownership, and invariants.

**After change:** each class holds a clear responsibility, dependency direction is sound, and no new coordinator god object was created.

### 11.3. Duplicate Code

**Signals:** multiple blocks encoding the same business decision or transformation pipeline.

**Hypothesis:** copies must change together because they enforce the same policy.

**Baseline:** compare semantics, edit history, owners, and tests for each copy.

**After change:** one policy owner is used where appropriate; variants with distinct reasons remain separate and clearly named.

### 11.4. Feature Envy

**Signals:** method accesses many fields/operations of another object.

**Hypothesis:** behavior belongs on that data object or a better-matched domain collaborator.

**Baseline:** data access, invariants, callers, and transaction boundaries.

**After change:** behavior sits with the right owner; persistence/context dependencies are not pulled mechanically into values/entities.

### 11.5. Shotgun Surgery

**Signals:** one policy change requires editing multiple files/modules.

**Hypothesis:** policy is scattered or dependency boundaries fail to reflect ownership.

**Baseline:** PR history, co-change graph, duplicated policies, and consumer contracts.

**After change:** a representative change requires fewer edit sites while caller contracts and module ownership stay clear.

## 12. Mistakes When Writing Dossiers

| Mistake | Why It Misleads | Fix |
| --- | --- | --- |
| Listing "hard to read" as the only signal. | Cannot be verified. | State locations, behaviors, callers, and evidence. |
| Writing hypotheses as conclusions. | Introduces confirmation bias. | Use predictive framing and falsification criteria. |
| Recording metrics only post-refactor. | No baseline to compare against. | Measure beforehand with identical scope and tools. |
| Writing only "tests pass." | Unclear what tests cover. | List tests, covered behaviors, and gaps. |
| Ignoring external callers. | Risks breaking public contracts. | Check API/event consumers and deployments. |
| Writing change logs from plans. | Diverges from actual diffs. | Record real commits/files and deviations. |
| Concluding causation from one PR. | Too many confounding factors. | Sample similar changes and state uncertainty. |
| Omitting unresolved issues. | Later readers assume scope is complete. | Record residual risks, owners, and follow-ups. |
| Picking easy metrics over relevant ones. | Optimizes the wrong target. | Map every metric to a hypothesis/criterion. |
| Writing heavy dossiers for trivial edits. | Costs more than the evidence is worth. | Scale detail to risk and blast radius. |

## 13. Complete Dossier Example

### 13.1. Signals

- `EnrollmentPolicy` has three eligibility-checking implementations across API, worker, and admin.
- Four of the last six PRs edited at least two copies.
- One regression caused API and worker to return different results.
- Each implementation's tests use different fixtures and boundary cases.

### 13.2. Hypothesis

All three implementations express the same eligibility policy. A single shared owner with contract tests will reduce duplicate copies and prevent semantic drift across consumers.

The hypothesis is refuted if reading domain rules reveals admin has valid business exceptions or policies genuinely differ by actor/context.

### 13.3. Baseline

| Item | Value |
| --- | --- |
| Implementations | 3 |
| Sample PRs with co-change | 4/6 |
| Known regressions | 1 |
| Consumers | API, worker, admin |
| Behavior contract | Eligibility, capacity, enrollment window |
| Known gap | Error code when course is closed not yet standardized |

This is illustrative hypothetical data. Real dossiers must link to concrete PRs, incidents, and tests.

### 13.4. Changes

1. Write characterization tests for all three consumers.
2. Compare rules and align shared invariants alongside admin-specific exceptions.
3. Create `EnrollmentEligibilityPolicy`.
4. Migrate worker first, then API.
5. Keep admin-specific rules in the application layer while invoking the shared invariant.
6. Remove copied code after search confirms zero remaining callers.

### 13.5. Post-Refactor Evidence

- Contract tests for shared invariants pass.
- API and worker invoke the same policy.
- Admin exceptions have explicit names and separate tests.
- Code search within scope finds no remaining copies of the shared invariant.
- Too soon to measure post-refactor co-change; set review trigger after the next three policy changes.

### 13.6. Conclusion

The hypothesis is supported regarding ownership and duplication within scope. Long-term evidence of reduced change cost is not yet available; history metrics are marked `PENDING`. Error codes for closed courses are tracked as a separate owned follow-up.

## 14. Evidence Dossier Template

~~~text
Title:
Module / scope:
Date and baseline commit:
Tool versions/config:

SIGNALS
- Signal:
- Location/source:
- Caller/impact:
- Evidence link:

HYPOTHESIS
- Suspected cause:
- Predicted cost/risk:
- Proposed intervention:
- Expected observable outcome:
- Evidence that would reject it:
- Alternative explanation:

BASELINE
- Behavioral invariants:
- Callers/contracts:
- Dependencies/ownership:
- Tests and gaps:
- Metrics/history:
- Known risks:

CHANGE LOG
- Commit/PR:
- Components changed:
- Structural changes:
- Behavior/contract changes:
- Deviations:

AFTER EVIDENCE
- Tests/commands/results:
- Dependency/call-site checks:
- Metrics/runtime:
- Before/after comparison:
- Limitations:

CONCLUSION
- Hypothesis: SUPPORTED | REJECTED | INCONCLUSIVE | PARTIAL
- Acceptance criteria:
- Residual risks:
- Follow-up owner:
- Review trigger/date:
~~~

### 14.1. Pre-Completion Checklist

- [ ] Do signals cite location, source, and observable descriptions?
- [ ] Is the hypothesis testable and falsifiable?
- [ ] Is an alternative explanation included to reduce confirmation bias?
- [ ] Does the baseline record commit, scope, callers, behavior, and tool versions?
- [ ] Does the change log reflect actual diffs and PRs?
- [ ] Does every change tie back to a criterion or hypothesis?
- [ ] Do tests and commands record exact executed results?
- [ ] Do before/after comparisons use identical scope and measurement methods?
- [ ] Does the conclusion distinguish supported, rejected, and inconclusive?
- [ ] Are limitations and residual risks documented clearly?
- [ ] Do follow-ups have owners and triggers?

## 15. Practice Scenarios

### A — Long Method with No Change History

An analyzer flags a long method lacking PR history or tests. Record the signal, mark any multi-responsibility hypothesis as inconclusive, read callers, and add characterization tests before refactoring.

### B — Large Class with Many Fields Yet High Cohesion

A class has many fields, all protecting one aggregate invariant. Record the metric as a signal and look for change-axis evidence; do not conclude Large Class from field count alone.

### C — Duplicate Text Is Not Duplicate Policy

Two message-formatting snippets look alike, yet one belongs to email and the other to auditing. Compare semantics and ownership; document why they stay separate if they evolve independently.

### D — Shotgun Surgery Backed by Historical Evidence

An eligibility change forced edits across four modules across multiple PRs. Co-change and regressions support a scattered-policy hypothesis; baseline callers and contracts before consolidating.

### E — Feature Envy with Different Data Ownership

A method reads many entity fields while enforcing authorization based on request context. Do not mechanically Move Method; context and permissions likely belong in an application service.

### F — Metric Dropped Due to Tool Upgrade

Post-refactor complexity is lower, yet the analyzer version changed too. Do not claim improvement; re-run the baseline with the same version/config or mark inconclusive.

### G — Tests Pass While Callers Never Migrated

The new calculator has unit tests, yet two consumers still execute legacy copies. The single-owner hypothesis is not yet met; code search and contract tests must cover callers.

### H — Refactoring Created a Burdensome Abstraction

Dependencies dropped in one class, yet every caller now passes multiple flags. Record caller burden as counter-evidence against system-wide benefit; revisit the API design.

### I — Insufficient Runtime Evidence

A refactor added caching benchmarked only locally. Record local latency while marking production freshness and load as unverified.

### J — Approved Behavior Change

The team changed end dates from inclusive to exclusive per a business requirement. Document it as an intentional behavior change rather than claiming a behavior-preserving refactor.

### K — Regression on Error Paths

The happy path passes, yet timeouts get mapped to not-found. The behavior-preservation hypothesis is rejected; fix the mapping and add error contract tests.

### L — Baseline Contains a Known Bug

Characterization tests capture a legacy bug. Label expected behavior and known defects separately; do not treat bugs as mandatory invariants.

### M — PR History Skewed by a Giant Commit

One migration PR touched 80 files and spiked co-change metrics. Note the outlier and use comparable PR samples; never conclude from raw co-change counts.

### N — Developer Intuition Only

A developer says a module is "hard to change" without examples. Interview further, trace one change scenario, and observe edited files and review effort; keep the hypothesis awaiting context.

### O — Change Cost Cannot Be Measured Yet

The refactor just merged with no subsequent policy edits yet. Record current structural evidence and set a trigger after several change events; do not claim cycle time already dropped.

### P — Hypothesis Rejected

Splitting the class left callers still editing the same number of files because the new API contract leaked across consumers. Record rejected/partial and adjust the boundary; that is still valuable learning.

### Q — Scope Outside the Repository

Third-party SDK clients do not appear in code search. Mark external consumers unknown and verify versioned contracts/usage telemetry before deleting old APIs.

### R — Overly Heavy Dossier

An internal rename preserves behavior and dependencies and is covered by existing tests. Use a brief PR note instead of a full dossier; keep evidence proportional to risk.

## 16. Self-Check Exercises

### Exercise 1 — Signal or Hypothesis?

Is "Class has 30 methods" a signal or a hypothesis? **Hint:** An observable signal; "class holds multiple responsibilities" is the hypothesis to verify.

### Exercise 2 — Falsifiable Hypothesis

Write a hypothesis for three copies of eligibility logic. **Hint:** Predict that one policy owner reduces edit sites; state falsifying evidence such as policies genuinely differing by actor.

### Exercise 3 — Baseline

You plan to Extract Method without recording current behavior. **Hint:** List inputs, outputs, errors, side effects, and callers; add characterization tests.

### Exercise 4 — Mismatched Metric Conditions

Before used analyzer v1; after used analyzer v2. **Hint:** Do not compare directly; re-run baseline with identical tools/configs or record the limitation.

### Exercise 5 — Test Evidence

Calculator unit tests pass. **Hint:** That proves only the calculator on those test cases; it does not prove consumers migrated or API contracts held.

### Exercise 6 — Alternative Explanation

Multiple files change in one PR. **Hint:** Could be a cross-cutting feature; read reasons for changes before concluding broken boundaries.

### Exercise 7 — Change Log

The plan mentioned extracting an email adapter, yet the PR did not do it. **Hint:** Record the deviation and actual scope; do not describe plans as completed work.

### Exercise 8 — Causation

PRs became smaller after refactoring. **Hint:** Could be smaller features; inspect multiple comparable change events and note confounding factors.

### Exercise 9 — Inconclusive Hypothesis

No similar changes have happened since merge. **Hint:** Record structural evidence, set a review trigger, and leave change-cost outcomes pending.

### Exercise 10 — Feature Envy

A method uses many entity fields while depending on request context. **Hint:** Inspect context/invariant ownership before applying Move Method.

### Exercise 11 — Duplicate Code

Two blocks share syntax yet carry different business meanings. **Hint:** Compare policies/owners and change history; keeping them separate may be right.

### Exercise 12 — Behavior Change

Refactoring updates rounding per a new requirement. **Hint:** Document the approved behavior change separately; do not claim behavior preservation.

### Exercise 13 — External Callers

Code search finds no SDK consumers. **Hint:** Mark unknown and verify contracts/usage before making breaking changes.

### Exercise 14 — Baseline Bug

Old tests capture a bug. **Hint:** Tag the known defect; decide to fix separately rather than locking it in as an invariant.

### Exercise 15 — Change Attribution

A refactor simultaneously changes APIs, algorithms, and schemas. **Hint:** Attribution is obscured; split steps or explicitly note impacts cannot be isolated.

### Exercise 16 — Scope

A refactor uncovers an unrelated smell in another module. **Hint:** File a separate follow-up instead of expanding the current dossier unnecessarily.

### Exercise 17 — Minimal Dossier

Renaming a private method covered by tests. **Hint:** A short PR note suffices when risk and blast radius are low.

### Exercise 18 — Refuting Conclusion

After Extract Class, callers grew more complex and change coupling stayed flat. **Hint:** Record hypothesis rejected/partial and use that evidence to pick a better approach.

## 17. Key Takeaways

- **Signals are observable facts; hypotheses are explanations; conclusions require evidence.** Never substitute metrics or gut feelings for all three.
- **Hypotheses must be falsifiable.** State predictions, verification methods, and alternative explanations.
- **Baselines establish comparable conditions.** Record commit, scope, callers, behaviors, tests, tool/configs, and risks.
- **Change logs must reflect actual diffs.** Tie changes to hypotheses/acceptance criteria and note deviations.
- **Multi-layered evidence:** tests, code search, dependency graphs, history, and runtime when relevant.
- **Compare under identical conditions.** Different tool versions, scopes, rules, or environments invalidate direct metric comparisons.
- **Honest conclusions:** supported, rejected, inconclusive, or partially supported; state limitations and residual risks.
- **Never mistake correlation for causation.** Smaller PRs or lower metrics do not prove a refactor caused the improvement.
- **Scale dossiers to risk.** Small edits need short notes; broad changes need reproducible evidence.

Before finishing a refactoring, ask: **"What were the initial signals and their sources?", "What observable outcomes did the hypothesis predict?", "What changes were actually made?", "Which evidence supports or refutes the hypothesis, and what remains unknown?"**. Dossiers answering these questions make refactoring decisions reviewable, instructive, and verifiable over time.

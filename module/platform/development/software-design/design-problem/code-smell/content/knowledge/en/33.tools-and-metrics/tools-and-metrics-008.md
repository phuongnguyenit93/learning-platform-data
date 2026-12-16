# Tuning Rules and Handling Inappropriate Warnings With Justification

> **Chapter:** Tools and Metrics  
> **Focus:** Code smell analysis tools pinpoint areas worth reviewing, yet default rules do not fully grasp business context, architecture, and change history. A warning may point to a real risk, a false positive, or an accepted trade-off. This lesson guides tuning rules, thresholds, and severities based on evidence; classifying warnings; handling exceptions with narrow scope, rationale, and expiration dates; establishing baselines; and verifying that suppressions never mask real bugs. The goal is to make warnings **actionable, justifiable, and periodically reviewed**.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the limitations of static analysis, linters, complexity metrics, duplication detectors, and architecture rules.
2. Distinguish **true positive**, **false positive**, **accepted risk**, **needs context**, and **out-of-scope finding**.
3. Tune rules, thresholds, scope, severity, and confidence to match codebase context.
4. Handle inappropriate warnings via suppressions/waivers carrying **rationale, accountable owner, narrow scope, and review date**.
5. Establish baselines for legacy code, prevent new warnings, and avoid turning baselines into permanent exemptions.
6. Measure effectiveness through signal-to-noise, triage time, recurrence, and refactoring quality.
7. Write review notes explaining why a warning is kept, fixed, downgraded, reconfigured, or waived.

## 1. Why Do Rules Need Tuning?

Static analyzers can flag long methods, high complexity, classes with many responsibilities, duplicated code, or unusual dependencies. However, tools usually inspect only syntax, structure, call graphs, and partial config. They do not know on their own:

- Whether a long method models a state machine whose invariants are best read continuously, or mixes unrelated responsibilities.
- Whether two similar code blocks share one business rule or merely happen to share structure.
- Whether a multi-method class protects a single aggregate invariant or performs unrelated jobs.
- Whether a dependency forbidden in production is allowed inside adapters or test fixtures.
- Whether generated files should be measured for duplication/complexity like handwritten team source.

Enabling every strict rule repo-wide can yield hundreds of unmanageable warnings. Teams gradually ignore the dashboard, drowning out meaningful alerts too. Conversely, turning off rules because alerts feel noisy lets new code accumulate smells unchecked.

**Rule tuning** determines which signals are useful in your codebase and which contexts need exceptions. **Handling inappropriate warnings** records evidence-backed decisions so future readers understand why a finding did not trigger code changes at that time.

## 2. What Are Tools Actually Measuring?

| Tool / Rule Type | Typical Signal Measured | Cannot Conclude on Its Own |
| --- | --- | --- |
| Linter | Syntactic patterns, style, some potential bugs. | Whether domain design is sound. |
| Cyclomatic complexity | Estimated independent paths in control flow. | Whether the method is understandable in context. |
| Cognitive complexity | Difficulty based on nesting and reading flow. | Whether a long algorithm is necessarily a smell. |
| Method/class size | LOC, method count, field count. | Cohesion and reasons to change. |
| Duplication detector | Similar token/AST blocks. | Whether two blocks share business knowledge. |
| Dependency rules | Imports, package direction, cycles, forbidden dependencies. | Whether boundaries match the domain. |
| Security/static bug analyzer | Data flow, taint, API misuse, suspicious patterns. | Every runtime path or deployment configuration. |
| Change/churn metrics | Edit frequency, co-change, files touched. | Cause of edits without reading PRs/issues. |

### 2.1. Metrics Are Evidence, Not Verdicts

A 70-line method is not automatically a Long Method. A 25-method class is not automatically a Large Class. Complexity 18 does not automatically prove Extract Method is needed. Conversely, a 15-line method can still mix authorization, pricing, persistence, and notification.

Use metrics to **select where to inspect**, then check semantics, callers, tests, invariants, and change history.

### 2.2. Read the Rule Description Before Changing Config

For every rule, record the rule ID, tool version, pattern/AST/token checked, default threshold and unit, severity, include/exclude scope, false-positive caveats, and how suppressions surface in CI/IDE. Do not raise a threshold simply because one finding feels wrong; the rule might be right while code needs fixing, or scope might accidentally include generated/test code.

## 3. Classify Warnings Before Deciding

| Label | Meaning | Action |
| --- | --- | --- |
| **True positive** | The rule identifies a meaningful issue in context. | Fix, refactor, or create an owned work item. |
| **False positive** | The detector misfired due to analysis limits or unmodeled context. | Document rationale; adjust scope/rule or narrow suppression. |
| **Accepted risk** | Risk is real yet accepted for a concrete trade-off. | Record approver, rationale, mitigation, and review date. |
| **Needs context** | Insufficient info to conclude. | Read callers/tests/PRs or ask owner; do not suppress prematurely. |
| **Out of scope** | Finding lies in generated/vendor/test fixtures excluded from this rule by policy. | Adjust scope deliberately; retain other required checks. |
| **Duplicate finding** | Multiple alerts represent one root cause. | Group by root cause while keeping links to each location. |

**False positive differs from accepted risk.** A false positive means the tool erred in that instance. Accepted risk means the warning is valid, yet the team decides to defer fixing it for a documented reason. Never label a real yet inconvenient issue a false positive.

## 4. Workflow for Triaging a Warning

### Step 1 — Verify the Finding

Open the reported file and line, checking rule ID, tool version, commit, and execution config. Older findings may have vanished after refactoring or suffer shifted line mappings.

### Step 2 — Read Context

Read the enclosing method/class, callers, accessed data, tests, and boundaries. For responsibility smells, check who requests edits and which methods change together.

### Step 3 — Verify Risk

Ask: are there multiple independent reasons to change; do multiple consumers independently decide the same rule; does a small edit break unrelated tests; is complexity driven by business branching or necessary parsing; do tests guard invariants and error paths?

### Step 4 — Choose a Decision

1. Fix code because the finding is a true positive.
2. Adjust rule/threshold because generic defaults fail to match policy.
3. Adjust scope because files/paths belong to a different code category.
4. Suppress the specific finding with justification.
5. Accept risk with an expiration date and owner.
6. Request more context because evidence is insufficient.

### Step 5 — Verify Impact

Re-run the rule on the affected area; confirm the target finding is handled and other rules still run. Check CI to verify the suppression did not accidentally silence an entire category or repository.

## 5. Tuning Thresholds With Evidence

Thresholds are starting points for review, not laws of nature. Codebases differ by conventions, languages, frameworks, and maturity.

### 5.1. Complexity Threshold Example

Suppose a tool flags methods with cyclomatic complexity above 10. Several handlers switch across 12 event types where each branch is simple mapping, thoroughly tested, and governed by one protocol contract.

Do not automatically raise the repo-wide threshold to 20. Check whether flagged methods share that pattern; isolate the specific file group; compare against business methods with multi-branch decisions; configure a narrow scope or dedicated rule if needed; and monitor new findings and defect rates.

If a method holds multiple independent business policy branches, complexity signals a need to refactor even if the threshold was exceeded slightly.

### 5.2. Choosing Thresholds From Distributions and Capacity

Inspect metric histograms/percentiles to understand the baseline:

- Median shows the typical range.
- P90/P95 shows the distribution tail.
- New findings per week show review workload.
- Findings confirmed as true positives show signal quality.

Do not set a threshold merely so 90% of existing code passes. If legacy code already has poor metrics, a high threshold legitimizes the problem. Use baselines to manage old debt while keeping rules tight for new code.

### 5.3. Thresholds Require Rationale

Good configuration explains why a threshold was chosen, which scope it covers, whether the metric is per method/class/file/package, when to revisit it, and who owns the policy.

Example note: Rule `method-complexity` applies to production source. Threshold 12 was chosen after reviewing methods above 10 and confirming handler groups follow clean branch mapping; methods containing business decisions must still be reviewed by semantics. Re-evaluate after two sprints based on new findings and defect rates. This is an example, not a universal recommended threshold.

## 6. Tuning Severity and Confidence

Severity expresses impact if the finding is accurate; confidence expresses how likely the detector accurately matched the pattern. Do not conflate the two.

| Severity | Reference Meaning | Example |
| --- | --- | --- |
| Blocker/Critical | High risk; must be addressed before merge/release per policy. | Security-sensitive path with a confirmed defect. |
| High | Major impact or high regression risk. | Shared policy duplicated across critical flows. |
| Medium | Raises change cost; needs scheduling. | Class confirmed to hold multiple reasons to change. |
| Low/Info | Improvement hint; not necessarily blocking. | Slightly long yet cohesive, well-tested method. |

Do not elevate every code smell to Critical. When everything blocks, teams find ways to turn off rules. Nor does a frequent warning imply low severity; evaluate impact. Low-confidence findings need manual verification, not auto-suppression.

## 7. Scope: Production, Tests, Generated, and Vendor Code

| Scope | Usually Useful Rules | Notes |
| --- | --- | --- |
| Production source | Complexity, duplication, architecture, bugs/security. | Usually the primary scope. |
| Unit/integration tests | Assertion quality, flaky patterns, selective duplication. | Long test setup does not equal a production smell. |
| Generated code | Syntax/build/security as required. | Often excluded from maintainability metrics if never hand-edited. |
| Vendor/third-party | License/security/version scanning. | Not edited directly like internal source; update dependencies. |
| Migrations/scripts | Safety, idempotency, destructive-operation checks. | LOC/complexity may warrant different policies. |
| Examples/fixtures | Necessary correctness and security. | Prevent fixtures from skewing production metrics. |

Exclusion scopes must be specific. For example, excluding `src/generated/**` does not mean excluding every folder named `generated` if important handwritten source lives inside. Review glob patterns and resolved file lists.

## 8. False Positives: Handling Them Proportionally

### 8.1. When Is It Truly a False Positive?

- The tool fails to parse macros/generated syntax and reports nonexistent dependencies.
- A duplication detector groups two structurally identical blocks with independent domain semantics.
- A rule fails to recognize a framework annotation guaranteeing an invariant.
- Line mappings/source maps point to mismatched code.
- A production rule fires on a fixture excluded by policy.

### 8.2. When Is It Not a False Positive?

- The method is long, yet the team does not want to refactor.
- Current tests pass, yet critical branches lack tests.
- Code is hard to understand, yet no bug has occurred yet.
- Legacy code emits too many warnings.
- Refactoring feels too time-consuming this sprint.

Those may be accepted risks or deferred work, not false positives.

### 8.3. Fix Rule/Scope Before Adding Local Suppressions

If 200 generated files emit false positives due to misconfigured scope, fixing include/exclude once beats adding 200 suppressions. If only one special call site has a reason, a local suppression there is better.

## 9. Responsible Suppressions and Waivers

Suppression is the technical mechanism to silence a finding; a waiver is an accountable decision accepting risk. Do not treat them as the same thing.

### 9.1. Order of Preference

1. **Fix the code** if the finding is accurate and risk is significant.
2. **Fix the rule/scope** if general policy is misconfigured.
3. **Suppress narrowly** if the detector errs in a specific case.
4. **Waive with time limit** if risk is real yet deferral is justified.

### 9.2. What Makes a Good Suppression?

- Exact rule ID.
- Specific finding/location.
- Verifiable reason.
- Accountable person/team.
- Link to issue/PR/design note if available.
- Expiration or review date.
- Risk mitigation if the finding is an accepted risk.

Illustrative comment; exact suppression syntax depends on the tool:

~~~typescript
// analyzer-disable-next-line complexity
// Reason: maps variants from one versioned external protocol.
// Contract tests cover every known variant and unknown-event behavior.
// Owner: platform-integrations. Review: 2027-03-31.
function mapExternalEvent(event: ExternalEvent): InternalEvent {
  return mapKnownEvent(event);
}
~~~

### 9.3. Do Not Suppress Whole Files or Categories for One Finding

Prefer suppressing a single line/rule, a method/symbol, or excluding a clearly generated path. Disable an entire file only when the limitation genuinely applies file-wide and carries a review date. Never disable complexity/duplication rules globally because one method is inconvenient.

### 9.4. Waivers Are Not Permanent Exemptions

Waivers need review triggers: deadlines, owner changes, code edits, dependency updates, or rising risk. Expired waivers must enter a review queue rather than renewing indefinitely.

## 10. Baselines for Legacy Code

Long-lived codebases may accumulate many findings before improvement starts. If CI blocks every old finding, teams cannot merge small changes. If everything is ignored, new code keeps degrading.

### 10.1. Snapshot Baselines

A baseline captures existing findings at a commit/tool version: rule ID, file/symbol fingerprint, severity, first-seen commit/date, and owner if known. CI compares new findings against the baseline and requires addressing only new findings.

Baseline updates must be controlled; never absorb new findings automatically whenever files change.

### 10.2. Baselines Do Not Replace the Backlog

Old findings can still carry real risk. Assign owners/priorities to critical groups and tackle high-churn or frequently edited areas first.

### 10.3. Do Not Reset Baselines to Prettify Numbers

Regenerating the baseline whenever CI turns red turns new findings into "legacy" in a single commit. Baseline updates need review, recorded rationale, and preserved history.

## 11. Tuning Duplication Rules

Duplication detectors flag structurally matching snippets. Before applying Extract Function/Class, verify whether both blocks share **knowledge that must change together**.

| Finding | Interpretation | Potentially Appropriate Decision |
| --- | --- | --- |
| Two blocks both validate email syntax. | Likely shared invariant. | Owned shared validator. |
| Two modules both use literal `24` for different policies. | Matching value, different semantics. | Keep separate; name by domain. |
| Two adapters map the same vendor response. | Likely shared mapping. | Extract mapper if contracts share version. |
| Two test setups look alike. | Possible test helper. | Extract if readability improves. |
| Two similar `if`/`else` blocks decide different things. | Structural similarity, distinct domain meaning. | Do not merge solely because the detector flagged them. |

### 11.1. Tuning Minimum Block Size

If a detector flags tiny snippets like two lines of logging, a low threshold creates noise. Raising minimum block size helps, yet do not miss small duplicates of critical security/business rules. Pair specialized rules for risky patterns with a general detector for larger duplication.

### 11.2. AST/Tokens Do Not Replace Semantics

Text similarity suffers from formatting/identifier noise. AST-based detection spots structural similarity despite renamed variables, yet still lacks complete semantic understanding. Better tooling does not replace domain review.

## 12. Tuning Long Method, Large Class, and Complexity Rules

### 12.1. Long Method

Before changing LOC thresholds, check whether methods contain multiple independent phases, local variables and data groupings used together, meaningful Extract Function candidates, and callers/tests protecting behavior.

A long method holding a generated mapping list differs from one mixing validation, calculation, persistence, and notification.

### 12.2. Large Class

Do not set rules purely by method count. Combine field/dependency counts, churn, co-change, and responsibilities. A class whose many methods jointly protect one aggregate invariant can be cohesive; a small class with multiple reasons to change still carries a smell.

### 12.3. Complexity

Cyclomatic complexity helps estimate paths needing tests, yet branch count does not capture full reading difficulty. Cognitive complexity adds signals about nesting and flow. Read both alongside tests and domain branching.

### 12.4. Scope-Specific Rules

If framework handlers carry boilerplate repetition, exclude generated sections or apply a distinct threshold to adapters. Never wildcard-exclude every file named `*Handler*`; production business handlers still need checking.

## 13. Controlling Configuration Changes

Analyzer config is code and needs review.

### 13.1. Version Pinning

Pin tool/plugin versions in CI so the same commit never changes results because a developer machine auto-updated a plugin. When upgrading versions:

1. Read release notes.
2. Run against baseline and current branches.
3. Classify newly added or disappeared findings.
4. Adjust configuration with rationale.
5. Document tool version and baseline changes.

### 13.2. Review Config Like Source Code

Every config PR should state which rules changed; how scope/thresholds/severities shifted; which findings are affected; whether other rules were indirectly disabled; which false positives are resolved; which risks might now be missed; who reviewed it; and when to re-check.

### 13.3. Never Let Local and CI Diverge Without Explanation

IDEs can run local configs for fast feedback; CI is the enforcement source of truth. When environments differ, document why and ensure developers can run the exact CI rule set locally before pushing.

## 14. Measuring Alert Quality

Do not judge an analyzer solely by falling finding counts. A green dashboard can reflect better code, or disabled rules.

| Metric | Meaning | Caution When Interpreting |
| --- | --- | --- |
| **New findings** | New findings per commit/PR. | Normalize by LOC/change volume. |
| **Confirmed true-positive rate** | Share of reviewed findings confirmed valid. | Reviewers may classify inconsistently. |
| **False-positive rate** | Share of inappropriate findings. | Must define denominator explicitly. |
| **Time to triage** | Time from alert to decision. | Simple and complex findings differ. |
| **Time to resolve** | Time until fixed/waived/closed. | Do not count waivers as fixes. |
| **Suppression count/age** | Number of exceptions and how long they live. | Low count does not prove validity. |
| **Recurrence rate** | Smells returning after refactoring. | Root cause may remain unresolved. |
| **Signal-to-noise** | Share of alerts yielding useful action. | Requires review sampling. |
| **Rule coverage** | Scope actually analyzed. | Broad exclusions create fake improvements. |

### 14.1. Define Denominators Explicitly

\[
\text{FPR} = \frac{\text{False-positive findings reviewed}}{\text{All findings reviewed}} \times 100\%
\]

This ratio covers **reviewed findings**, not every finding emitted by the analyzer. Reviewing only easy alerts biases the sample.

### 14.2. Track Trends, Not Just Snapshots

Track per sprint/release: new findings, expired suppressions, rules with high false-positive rates, triage time, recurring smells, and change impact in high-churn modules.

Never rank teams or developers by finding counts. That encourages gaming rules or hiding problems.

## 15. End-to-End Example of Reviewing a Finding

Suppose the analyzer flags complexity > 12 in `ExternalEventMapper.map()`.

### 15.1. Inspection

- Finding sits in an event-provider integration adapter.
- The method switches over 14 event types.
- Each branch simply maps schema fields to an internal event type.
- Provider schemas generate types; mapping must cover all event variants.
- Contract tests test every event type and unknown events.
- Branches perform no business policy or side effects.

### 15.2. Classification

Calling it a false positive merely because the method is an adapter is unwarranted. The complexity metric accurately reflects real paths, though comprehension difficulty is low due to the flat switch and linear mapping.

It may qualify as **accepted risk** if reviewers confirm all branches belong to one contract mapping, tests cover every variant, the method contains no independent business decisions, and churn/bug history shows no maintenance trouble.

If branches grow frequently or mapping acquires policy logic, refactor into a handler map/registry or split mappings by event group.

### 15.3. Recording the Decision

~~~text
Rule: complexity
Finding: ExternalEventMapper.map
Decision: ACCEPTED_RISK
Reason: Flat mapping of one versioned external schema; no independent business decisions.
Evidence: Contract tests cover all known variants and unknown-event behavior.
Owner: platform-integrations
Review date: 2027-03-31
Trigger: New event variants or repeated mapping defects.
~~~

Review date and owner are illustrative. In real repositories, follow team conventions and link tests/issues/PRs.

## 16. Reference Scenarios

### A — Generated Code Flagged as Long Method

Auto-generated code has long methods matching a schema. If never hand-edited, exclude from maintainability rules while keeping build/security checks and tracking generator versions.

### B — Long Business Method Requesting Suppression

A method mixes eligibility, pricing, and email. This is a true positive needing refactoring or a work item; a busy sprint justifies deferral, not calling the finding wrong.

### C — Two Policies Both Using Literal 24

Reminder window and cancellation cutoff share the same number yet have different owners. Duplication detector flags it; verify semantics before merging.

### D — High Complexity From a Parser

A parser branches across grammar productions. That may be essential complexity; evaluate via grammar, test coverage, generated source, and edit frequency.

### E — High Complexity From Multiple Business Rules

A pricing method combines eligibility, discounts, tax, refunds, and notifications. Multiple change axes provide evidence for splitting; raising the threshold will not fix the root cause.

### F — Old Finding in Legacy Code

A baseline records pre-enforcement findings. Do not block every PR over old debt, yet preserve owners/priorities and prevent new findings.

### G — File-Wide Suppression

One method triggers a false positive, yet a directive silences the rule for the whole file. Narrow the suppression or refine scope.

### H — Unreviewed Rule Change

A threshold doubled and CI turned green, yet nobody knows how many findings were hidden. Require config diffs, before/after reports, and rationale.

### I — Critical Severity on Every Smell

The team ignores warnings because everything blocks merges. Assign severity by impact and confidence, reserving blockers for genuinely high risks.

### J — Framework-Induced False Positive

An analyzer misses a transaction-guarding annotation and reports a missing boundary. Verify framework semantics, update rules/plugins if supported, or apply a narrow tested suppression.

### K — Duplication From Copied Policy

Two services independently implement the same eligibility rule. This is knowledge duplication risking Shotgun Surgery; assign one owner and a shared contract.

### L — Structural Duplication With Different Semantics

Two workflows share shape, yet one handles payments and the other handles enrollments. Do not extract an abstraction solely for token similarity.

### M — Test Fixtures Causing Noise

Fixtures repeat setup data so tests stay self-contained. A shared helper is not mandatory; exclude duplication rules on fixtures or extract only when readability improves.

### N — Suppression Without a Review Date

A valid waiver lacks expiry. Add owner, review date, and trigger; if the reason no longer holds, remove the suppression and address the finding.

### O — Drop in Rule Coverage

Findings plunge after excluding `src/**`. That is not quality improvement; inspect file coverage and restore scope.

### P — Analyzer Version Upgrade

A newer tool flags extra findings due to rule changes. Run against the baseline, classify shifts, and roll out policy changes cleanly instead of mass-suppressing.

### Q — Confirmed Recurring False Positive

One rule repeatedly misfires on the same framework pattern. Tune rule config or pursue an upstream fix instead of keeping hundreds of inline suppressions forever.

### R — Closed Finding, Recurring Smell

A method was refactored via Extract Function, yet mixed responsibilities resurface in another class. Recurrence signals an unresolved root cause or boundary.

## 17. Self-Check Exercises

### Exercise 1 — True Positive or False Positive?

A long method mixes pricing, persistence, and email. **Hint:** True positive warranting refactoring review; a busy sprint justifies deferral, not dismissing the finding.

### Exercise 2 — Generated Source

A long method is produced by a generator. **Hint:** May be out of scope for maintainability rules if never hand-edited; keep other required checks intact.

### Exercise 3 — Same Structure, Different Policy

Two identical validation snippets apply to reminders and cancellations respectively. **Hint:** Verify semantics/ownership; do not merge by token similarity.

### Exercise 4 — Threshold Raised

CI findings drop after doubling the complexity threshold. **Hint:** Insufficient proof of better code; require before/after findings and rationale.

### Exercise 5 — Accepted Risk

An adapter contains a flat switch over a versioned schema with full variant tests. **Hint:** Can be accepted risk with evidence, owner, review date, and trigger.

### Exercise 6 — False Positive

A rule ignores a framework annotation and flags a missing transaction. **Hint:** Verify framework semantics; adjust rule or apply a narrow suppression with tests.

### Exercise 7 — File-Wide Suppression

Only one method misfired. **Hint:** Narrow the directive to the specific finding; never disable a category file-wide.

### Exercise 8 — Legacy Baseline

A repository has 500 old findings. **Hint:** Snapshot a baseline, block new findings, prioritize legacy debt by risk/churn; never clear baselines just to look good.

### Exercise 9 — False-Positive Rate

A team divides false positives by total emitted findings while only reviewing a subset. **Hint:** Denominator must be reviewed findings; note sampling bias.

### Exercise 10 — Severity

A medium smell is marked Critical to force the team to fix it. **Hint:** Severity reflects impact/confidence; use owners/deadlines instead of inflating severity.

### Exercise 11 — Rule Coverage

Findings drop after excluding all production source. **Hint:** Check coverage; the dashboard is green only because the analyzer skipped code that needs checking.

### Exercise 12 — Expired Suppression

A waiver passed its review date. **Hint:** Place it in the review queue and re-verify risk/owner; do not auto-renew.

### Exercise 13 — Duplicate Policy

Two services copied an eligibility rule and drifted in results. **Hint:** True positive; assign policy ownership and add contract tests.

### Exercise 14 — Tool Version Upgrade

A plugin update adds rules and reports 80 findings. **Hint:** Pin/diff versions, run against baseline, classify, and roll out cleanly.

### Exercise 15 — Recurring Finding

One method was refactored, yet the smell reappears in another service. **Hint:** Inspect root cause, ownership, and boundaries instead of merely closing old alerts.

### Exercise 16 — Local vs. CI Mismatch

The IDE reports nothing while CI fails. **Hint:** Compare tool versions, configs, and scopes; treat CI as truth and give developers a matching local command.

### Exercise 17 — Metrics Drop While Bugs Rise

Average complexity drops while defect rates climb. **Hint:** Never optimize metrics in isolation; inspect test changes, semantics, reviews, and incidents.

### Exercise 18 — Valid Suppression?

A developer adds `disable all` with no reason. **Hint:** Reject; require rule-specific scope, rationale, owner, and expiry, or fix the code.

## 18. Warning Disposition Note Template

~~~text
Rule ID:
Tool/version:
File/symbol:
Commit/PR:
Classification: TRUE_POSITIVE | FALSE_POSITIVE | ACCEPTED_RISK | NEEDS_CONTEXT | OUT_OF_SCOPE
Evidence:
Caller/domain context:
Decision: FIX | CONFIGURE | SUPPRESS | WAIVE | INVESTIGATE
Scope of exception:
Risk/impact:
Mitigation/tests:
Owner:
Issue/PR link:
Review date:
Expiry/trigger:
Verification command/result:
~~~

### 18.1. Checklist Before Approving a Suppression/Config PR

- [ ] Are rule ID and tool version identified?
- [ ] Was the finding verified at the exact commit/file/symbol?
- [ ] Have callers, tests, invariants, and change context been read?
- [ ] Is false positive distinguished from accepted risk?
- [ ] Do threshold/severity/scope changes have rationale and data?
- [ ] Does the suppression use the narrowest possible scope?
- [ ] Are owner, evidence link, review date, and expiry/trigger included?
- [ ] Does any baseline update avoid absorbing unintended new findings?
- [ ] Does CI still run necessary rules on production source?
- [ ] Were the target finding and neighboring rules verified after the change?
- [ ] Are dashboard metrics free of artificial gains from reduced coverage?

## 19. Remember

- **Tools surface signals; reviewers verify context.** Complexity, LOC, and duplication do not prove smells on their own.
- **Classify before acting:** true positive, false positive, accepted risk, needs context, and out-of-scope require different actions.
- **Tune thresholds with evidence:** metric distributions, workload, true-positive rates, churn, and defect history—never merely to turn CI green.
- **Severity reflects impact; confidence reflects detector certainty.** Do not mark every warning Critical.
- **Keep scope explicit:** production, tests, generated, vendor, migrations, and fixtures have different rule needs.
- **Keep suppressions narrow and justifiable:** rule ID, reason, evidence, owner, issue/link, review date, and expiry/trigger.
- **Baselines manage legacy debt, not exempt new code.** Baseline updates require review and preserved history.
- **Measure quality through signal-to-noise and real outcomes:** triage time, recurrence, suppression age, coverage, and defect trends.
- **Every config edit is a policy change.** Pin tool versions, review diffs, and confirm rules are not silently disabled.

Whenever a warning sparks debate, ask: **"What exactly did the tool measure?", "What evidence shows this is a false positive or accepted risk?", "What is the narrowest exception scope and who will review it?"** Justified decisions build team trust in useful alerts, address real risks, and sustain analysis quality over time.

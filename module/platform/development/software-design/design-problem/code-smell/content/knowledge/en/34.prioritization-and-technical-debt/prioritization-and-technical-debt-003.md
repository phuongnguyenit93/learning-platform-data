# Identifying Areas That Are Both Complex and Frequently Changed

A system has thousands of modules. Static analysis reports show several classes with high complexity, yet the team lacks time to refactor all of them. When cross-referencing Git history, the team notices a few modules that have both heavy branching/dependencies and appear in most bug fixes and feature changes. Those areas typically consume heavy review time, cause regressions, and drag along many related files.

This is how you locate **maintenance hotspots**: areas showing both hard-to-understand structure and frequent real-world changes. Complexity partly reflects difficulty of reading and testing; change frequency reflects how heavily the code is touched in practice. When both signals are high, you have reason to investigate further because the cost of a difficult design may be getting paid repeatedly.

This lesson belongs to the **Prioritization and Technical Debt** chapter of the Code Smell module. You will learn how to combine complexity with churn, understand the limits of hotspot metrics, read change history, identify root causes, and choose remediation order. The goal is finding the right areas worth investing in, rather than chasing a list of files with the largest numbers.

**A hotspot is a place to investigate first, not an automatic conclusion that you must refactor.** A complex yet stable module may not be urgent. A high-churn yet simple module may just be undergoing normal feature growth. Read context, callers, defects, and tests before deciding.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why complexity and change frequency complement each other.
2. Identify hotspots from change history and structural metrics.
3. Distinguish churn from feature development from churn caused by problematic design.
4. Read co-change, defect history, and blast radius to verify risk.
5. Prioritize hotspots by impact, likelihood, uncertainty, and remediation cost.
6. Choose a small, testable refactoring slice and re-measure.
7. Track technical debt by owner, rationale, and change trends.

## 1. What Is a Hotspot?

In a maintenance context, a hotspot is typically a file/module exhibiting both:

- **Relatively high complexity:** many branches, deep nesting, dependencies, responsibilities, or hard-to-follow logic.
- **Relatively high change frequency:** frequently appearing in commits, pull requests, bug fixes, or feature changes.

The idea is combining a structural signal with a change-history signal. Hard-to-understand code that rarely changes may incur little current cost. Simple code that changes constantly may not need refactoring. Code that is both hard to understand and frequently changed can force the team to pay the cost repeatedly.

### 1.1. Complexity and Churn Answer Two Different Questions

| Signal | Question | Example |
| --- | --- | --- |
| Complexity | How hard is the code to understand or how many test paths does it need? | Method with many branches and deep nesting |
| Change frequency/churn | How often is the code impacted? | File appearing in many commits |
| Defect history | Have changes here caused bugs before? | Reverts, hotfixes, or related bugs |
| Co-change | Which files usually have to change together? | A pricing change touches multiple modules |
| Ownership | Who understands and is accountable for it? | A file with no clear owner |

These signals cannot substitute for one another. High churn does not prove complexity; high complexity does not prove bug risk.

### 1.2. A Hotspot Is Not Synonymous with Long Method

A file may consist of many short methods while still bearing multiple reasons to change. A long method may be stable and have a clear contract. Hotspots narrow down where to look; afterward, diagnose specific smells such as Long Method, Large Class, Divergent Change, Shotgun Surgery, Feature Envy, or Duplicate Code.

## 2. Measuring Complexity and Change Frequency

### 2.1. Choosing Appropriate Complexity Metrics

You can use cyclomatic complexity, cognitive complexity, method length/LOC, dependency/import count, field/method count in a class, dependency cycles, or token/AST-based duplication.

Do not add everything into a single score if multiple metrics measure the same aspect. LOC, method length, and statement count can correlate strongly.

### 2.2. Measuring Change Frequency

A straightforward approach is counting commits touching a file within a defined window, such as 90 or 180 days. This can be extended with:

- number of PRs modifying the file;
- number of distinct days with commits;
- number of times the file appears in bug fixes/hotfixes;
- number of times the file changes alongside another module;
- number of distinct authors/teams editing the file;
- line churn (lines added/removed) if tooling supports it.

Pick a window representative of the product lifecycle. A newly written module may show high churn from initial development; a seasonal module may sit quiet for months yet surge during peak business periods.

### 2.3. Churn Has Multiple Definitions

| Measurement | Pros | Limitations |
| --- | --- | --- |
| Commit count | Easy to collect | Sensitive to commit-squashing/splitting habits |
| PR count | Reflects review units | One PR can touch many files |
| Line churn | Reflects edit volume | Formatting can inflate numbers sharply |
| Distinct change days | Smooths out bursts of tiny commits | Ignores change magnitude |

Document the exact definition on dashboards and keep it consistent when comparing.

## 3. Reading a Hotspot Map

A visual way is plotting complexity on one axis and change frequency on the other.

~~~mermaid
quadrantChart
  title Complexity and Change Frequency
  x-axis "Low Churn" --> "High Churn"
  y-axis "Low Complexity" --> "High Complexity"
  quadrant-1 "Hotspot: investigate first"
  quadrant-2 "Complex but stable"
  quadrant-3 "Stable, low complexity"
  quadrant-4 "Frequently changed but simple"
  "Checkout": [0.86, 0.88]
  "LegacyParser": [0.18, 0.83]
  "UiLabels": [0.78, 0.20]
  "StableMapper": [0.14, 0.18]
~~~

The chart uses illustrative data, not measurements from a real repository.

| Quadrant | Initial Interpretation | Potentially Suitable Action |
| --- | --- | --- |
| High complexity, high churn | Hotspot candidate | Investigate callers, defects, co-change, and tests |
| High complexity, low churn | Hard to understand yet rarely touched | Record; add docs/tests if risk is high |
| Low complexity, high churn | May be normal feature growth or scattered edits | Check churn causes and ownership |
| Low complexity, low churn | Little urgency signal | Monitor against baseline |

### 3.1. Do Not Pick Arbitrary Thresholds

You can use percentiles within the repository or compare against peer modules of the same kind. For example, complexity above the 90th percentile and churn above the 80th percentile can surface a candidate list. This is only a filter, not a universal standard.

If the entire repository has high churn, percentiles still select a subset without indicating absolute risk. If the repository is very small, percentiles can be unstable. Inspect the distribution, sample size, and module types.

### 3.2. Use Baselines Over Time

Compare the same module across periods: is complexity creeping up; did churn spike after adding a feature; are defects clustering; are dependencies/callers growing; is test runtime or flakiness worsening?

Tool version or ruleset changes can shift metrics even when code is unchanged; always record configuration changes.

## 4. Example Hotspot Scoring for Screening

A team can normalize metrics to percentiles or ranks to create a screening priority score. Illustrative example:

\[
H = C_n \times F_n
\]

Where `Cn` is normalized complexity from 0 to 1, and `Fn` is normalized change frequency from 0 to 1.

| Module | Cn | Fn | H |
| --- | ---: | ---: | ---: |
| Checkout | 0.90 | 0.85 | 0.765 |
| LegacyParser | 0.92 | 0.15 | 0.138 |
| UiLabels | 0.20 | 0.88 | 0.176 |
| StableMapper | 0.18 | 0.12 | 0.022 |

Checkout ranks first for investigation. However, H is not bug probability, not a quality grade, and should not automatically trigger refactoring. Multiplication can also undervalue a module with one extreme signal and one low signal.

### 4.1. When to Use Multiplication?

Multiplication emphasizes areas where both signals are high. When the goal is finding where complexity and churn converge, it helps build a shortlist.

### 4.2. Keep Raw Metrics Next to the Score

Always display raw complexity and churn alongside the composite score. Reviewers need to see whether a module scored high due to extreme complexity or extreme churn. A single score hides the cause.

Do not add hard-to-explain weights just to produce a scientific-looking number.

## 5. Verifying Hotspots Through Change History

Open several representative commits/PRs and read their diffs. Ask:

- What kinds of requests normally cause this module to change?
- Do changes stem from the same business reason?
- Does a bug fix frequently require editing multiple related files?
- Is a file edited only because another module's internal technical details changed?
- Is any code copied and gradually drifting?
- Do developers frequently have to add new tests just to understand old behavior?
- Are multiple teams editing it without a clear owner?

### 5.1. Distinguish Feature Churn from Design Churn

Churn can be high because the module is a focus of active development, business rules keep evolving, the module is a legitimate orchestration entry point, bugs recur from unclear coupling, rules are duplicated, or unstable APIs force caller edits.

Reading commit messages alone is insufficient. Inspect diff contents and changed tests to determine the root cause.

### 5.2. Co-Change and Shotgun Surgery

If changing one policy routinely forces edits across multiple modules, Shotgun Surgery or unclear boundaries may exist. Yet a legitimate cross-layer feature can also touch multiple modules.

Group co-changes by reason for change rather than merely counting files appearing together. A new feature needing UI, API, and database updates is normal; editing a tax formula in five places signals duplication worth investigating.

## 6. Combining Defect History and Test Evidence

A hotspot warrants higher attention when there are repeated bugs/hotfixes, post-change regressions, tests difficult to write due to heavy collaborator mocking, flaky tests, boundary integration failures, long review/debug cycles, or frequent rollbacks.

Defect density needs context. Bugs divided by LOC is only a rough ratio; it ignores severity, user reach, change count, and detectability. A critical security bug must never be downplayed due to a low ratio.

Low coverage can make a hotspot riskier, yet high coverage does not guarantee strong assertions. Combine branch/condition coverage, contract tests, integration tests, selective mutation testing, and review of expected values.

## 7. Distinguishing Hotspots from Specific Code Smells

| Smell | Evidence to Look For |
| --- | --- |
| Long Method | One method holds multiple steps/decisions splittable by meaning |
| Large Class | Multiple groups of fields/methods with different reasons to change |
| Divergent Change | One module edited for multiple independent types of requests |
| Shotgun Surgery | One kind of change forces edits across many modules |
| Duplicate Code | Same rule copied and requiring synchronized edits |
| Feature Envy | Method heavily accesses another object's data/behavior |
| Primitive Obsession | Primitive values hide units or invariants |
| Data Clumps | A group of parameters always travels together |
| Misplaced Behavior | Logic sits in the wrong owner or wrong layer |

A hotspot may exhibit multiple smells, so pick the primary cause to start. Avoid applying every refactoring technique at once.

## 8. Prioritizing Hotspots by Risk and Actionability

| Factor | Question |
| --- | --- |
| Business impact | If behavior is wrong, what is the consequence? |
| Likelihood | Is there recurring defect/change evidence? |
| Change frequency | Is the module edited often? |
| Complexity | How hard to understand or path-dense is the logic? |
| Blast radius | How many callers/modules are affected? |
| Testability | Can before–after behavior be protected? |
| Uncertainty | Are domain contracts and ownership clear? |
| Effort | Can it be fixed in small, rollback-safe steps? |
| Timing | Is a release or migration underway? |

Prioritize high when impact is large, defects recur, churn is high, boundaries are hard to test, and a clear risk-reduction path exists. Investigate when metrics are high yet the domain is not understood. Monitor when churn reflects healthy feature growth with clear behavior and solid tests. Accept deliberately when code is stable and refactoring cost exceeds benefit. Never manually refactor generated/vendor code; fix the generator or upstream instead.

Do not let a score dictate order automatically without reviewing impact and uncertainty.

## 9. Choosing a Small Refactoring Slice

After confirming a hotspot, avoid rewriting the whole module. Pick a provable change:

1. Duplicated policy: centralize the rule and migrate callers one by one.
2. Provider adapter leaking into a use case: introduce a port/adapter and test mapping.
3. Method with independent step groups: Extract Method along business concepts.
4. Class with two owners: Extract Class/Move Method aligned with data and reasons to change.
5. Dependency cycle: invert dependency via a port or split contract module.
6. API returning ambiguous sentinels: introduce an explicit result type with migration compatibility.

Write characterization tests for supported behavior, covering boundary inputs, errors, and side effects. If old bugs surface, separate bug fixes from refactoring in your plan and expected outcomes.

Each step should adjust one responsibility/boundary, preserve public contracts when the goal is refactoring, run relevant tests, inspect diffs/dependencies, and remain rollback-safe if behavior breaks.

## 10. Practical Example: Checkout Hotspot

Suppose a dashboard flags `CheckoutService` in the high-complexity/high-churn zone. It handles eligibility branches, discount calculation, payment provider calls, order persistence, and receipt sending. Over six months, the file appeared in many PRs; several bug fixes simultaneously touched `InvoiceService` and `SubscriptionService`.

### 10.1. Form Hypotheses

Possible issues include Divergent Change (pricing, provider, and notifications hitting one class), Shotgun Surgery (duplicated discount or eligibility formulas), Misplaced Behavior (provider mapping inside the use case), or test coupling forcing heavy mocking of internal methods.

These are hypotheses, not conclusions yet.

### 10.2. Verify

- Read diffs of representative PRs and categorize change reasons.
- Compare discount formulas across Checkout, Invoice, and Subscription.
- Check callers and owners for each policy.
- Run tests to see which contracts are already protected.
- Inspect side effects and failure windows across payment/save/receipt steps.

### 10.3. Small Plan

1. Centralize the discount policy if all three services truly share one rule.
2. Extract `PaymentPort`/adapter if SDK details leak into the use case.
3. Keep `PlaceOrder` as the coordinating workflow.
4. Shift tests from private helpers to pricing contracts and payment boundaries.
5. Re-measure dependencies and test stability.

If the three discount formulas differ by domain, do not merge them just for partial similarity. Keep separate policies or share only pure pieces with identical semantics.

## 11. Mistakes When Using Hotspot Metrics

- Picking the highest-scoring file and refactoring without reading context.
- Treating churn as proof of bad code.
- Treating high complexity as a bug.
- Adding correlated metrics as if they were independent.
- Using too short a time window or ignoring business cycles.
- Ignoring low-churn yet high-impact modules.
- Refactoring the entire hotspot in one pass.
- Expecting churn to drop immediately after refactoring.

## 12. Tracking Technical Debt with Ownership

| Field | Content |
| --- | --- |
| Hotspot | Specific module/symbol |
| Evidence | Metrics, churn, defects, co-change |
| Smell hypothesis | Suspected smell and rationale |
| Business impact | Consequence if kept as-is |
| Owner | Accountable team/individual |
| Next slice | Next small change |
| Test plan | Contracts and failure paths to protect |
| Decision | Fix now, schedule, monitor, accept |
| Review date | When to re-evaluate |

Technical debt should not just be a ticket saying "refactor CheckoutService." Tickets must describe the risk and a slice small enough to review.

Do not assume every debt must be repaid immediately. Some debt is accepted for current benefit, high refactoring cost, or upcoming replacement. Decisions need an owner, rationale, and review date.

## 13. Hotspot Diagnosis Checklist

- Which metric and rule version measured complexity?
- Are change frequency/churn clearly defined with a fixed time window?
- Was the module compared against peers of the same kind?
- Do both high signals align with defects, test difficulty, or co-change?
- Does churn come from active feature growth or cascading changes?
- Have callers, owners, and domain contracts been read?
- Has a specific code smell been confirmed?
- What are the blast radius and business impact?
- Do tests protect behavior before refactoring?
- Is the refactoring slice small, targeted at the root cause, and rollback-safe?
- Did post-refactoring metrics merely shift into a new class/module?
- Does the debt decision have an owner, rationale, and review date?

## 14. Case Exercises

### Case A — High Complexity, Low Churn

A parser has complexity 22 but has barely changed in two years. Its grammar is documented and thoroughly tested.

**Analysis direction:** This is a complex area worth noting, yet not necessarily urgent to refactor. Check impact if the grammar changes and consider supplemental docs/tests.

### Case B — Moderate Complexity, High Churn

A module has 8 branches yet appears in nearly every billing PR. Changes regularly touch several other services.

**Analysis direction:** Churn and co-change suggest coupling or scattered policy. Read diffs to distinguish legitimate cross-layer features from Shotgun Surgery.

### Case C — Both Complexity and Churn High

CheckoutService has 25 branches and regularly produces payment bugs after adding discounts.

**Analysis direction:** Prioritize investigation due to both signals plus defect evidence. Separate pricing/payment boundaries by contract, testing failure windows before editing.

### Case D — Generated Code

A generated file has hundreds of fields, high churn from generator reruns, and low complexity.

**Analysis direction:** Do not refactor auto-generated files. Inspect source schemas/generators and exclude formatting/regeneration churn from maintainability signals.

### Case E — Hotspot from Active Feature Growth

A new module under construction has very high churn, low complexity, clear tests, and focused ownership.

**Analysis direction:** Churn may be normal. Watch the trend and avoid creating debt tickets solely from commit counts.

### Case F — Rarely Changed Yet High-Risk Module

An authorization module has complexity 6 and low churn, yet one bug could grant unauthorized access.

**Analysis direction:** A low hotspot score does not mean low risk. Prioritize by impact/security and contract tests, not just complexity times churn.

### Case G — Rule Duplicated Across Places

The same fee formula is copied across Order, Invoice, and Subscription. Every fee change edits three files.

**Analysis direction:** Signals Shotgun Surgery. Verify semantics and ownership; centralize the policy if they truly share the same contract.

### Case H — Churn from Renaming

A file appears in many commits solely due to formatting, import sorting, and renaming.

**Analysis direction:** Commit count does not reflect behavior changes. Categorize churn by diff type and filter noise when computing hotspots.

### Case I — Complexity Drops While Coupling Rises

After refactoring, a method is split into helpers in a new class. Method complexity drops, yet every module must import the new class and a dependency cycle appears.

**Analysis direction:** Do not treat a lower metric as success. Inspect the dependency graph and overall complexity; adjust boundaries or revert to a simpler design.

### Case J — Lacking Tests for Safe Refactoring

A hotspot has heavy defect history yet no characterization tests.

**Analysis direction:** The first slice can be capturing current behavior and adding tests for contracts/failure paths. Reduce uncertainty before restructuring.

## Conclusion

Combining complexity with change frequency helps pinpoint code areas that are both hard to understand and frequently impacted. These are **hotspots worth investigating**, because design cost may be getting paid repeatedly across reviews, bug fixes, and feature work. Yet two metrics neither prove a code smell by themselves nor dictate refactoring.

Read baselines and diff history, combining defects, co-change, callers, ownership, and tests. Identify the concrete smell, assess impact and blast radius, and pick a small, verifiable refactoring slice. Track both metrics and real changeability; document clearly which debt is fixed, monitored, or accepted.

**Good prioritization is not refactoring the file with the biggest number. It is addressing the area where evidence shows design creates significant cost or risk, via a small change safe enough to prove its value.**

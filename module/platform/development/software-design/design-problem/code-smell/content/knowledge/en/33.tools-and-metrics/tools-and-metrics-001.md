# Using Static Analysis to Find Candidates for Review

A system maintenance team runs a static analysis tool and receives hundreds of warnings: long functions, high complexity, classes with many fields, duplicated code, and circular dependencies. This list helps narrow down the search space, but it does not automatically tell you which parts are genuinely code smells, which risks should be addressed first, or which refactoring is appropriate.

**Static analysis** inspects source code or a compiled model without executing the entire application. It provides measurable signals to identify candidates; reviewers still need to verify them using business context, callers, change history, and tests.

This lesson belongs to the **Tools and Metrics** chapter of the Code Smell module. You will learn how to read warnings, understand complexity, coupling, cohesion, duplication, size, and churn, choose thresholds based on context, handle false positives, prioritize risks, and verify refactorings.

**The goal is not to make the dashboard green by clearing warnings.** The goal is to find areas of code with high change cost or defect risk, understand the underlying cause, and decide whether to fix, monitor, accept, or tune the rule.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what static analysis can detect and what it cannot conclude about code smells.
2. Read a warning and trace from the rule to the method, class, module, and callers.
3. Interpret complexity, coupling, cohesion, duplication, size, and change churn.
4. Choose thresholds based on the baseline, code type, and consequences of change.
5. Classify false positives, accepted risk, technical debt, and true defects.
6. Combine static analysis with tests, commit history, defect data, and code review.
7. Prioritize refactoring by risk and verify results after changes.

## 1. What Can Static Analysis Do?

Depending on the language and configuration, tools can detect:

- syntax, type, nullability, and certain compile errors;
- unused variables, unreachable code, and suspicious conditional branches;
- resource disposal issues or certain dangerous data flows;
- overly large methods/classes or high branch counts;
- circular dependencies, coupling, and certain signs of low cohesion;
- code duplication by token, AST, or structure;
- naming, formatting, and coding conventions;
- certain security patterns such as tainted input reaching a dangerous sink;
- new warnings compared to a baseline.

Actual capabilities depend on the rule set, plugins, type information, framework, and source root configuration.

### 1.1. Static Analysis Does Not Understand Full Context on Its Own

A tool can flag a 90-line method without knowing whether it is a grammar-driven parser or a workflow mixing multiple responsibilities. It can report duplicate code for two similar blocks that belong to two separate policies with different owners and lifecycles.

Conversely, a code smell might trigger no warning at all: a short method that depends heavily on another object's data; a class with few lines but multiple reasons to change; a rule copied using different syntax; an API returning ambiguous sentinels; or a hierarchy tightly coupled through a factory.

**Tools find measurable signals; reviewers determine their meaning.**

### 1.2. Three Layers of Evidence

| Layer | Examples | Question |
| --- | --- | --- |
| Tool signal | High complexity, duplicate block, dependency cycle | Is there something worth inspecting? |
| In-code evidence | Multiple responsibilities, repeated caller logic, wrong-layer dependency | What is the design cause? |
| Behavioral evidence | Hard to test, recurring bugs, sprawling changes, production incidents | Does the risk have real-world impact? |

A single warning may be enough to open a review; refactoring requires stronger justification.

## 2. Workflow for Reading a Warning

~~~mermaid
flowchart TD
  A["Warning from static analysis"] --> B["Open rule and code location"]
  B --> C["Read method/class and callers"]
  C --> D["Form a smell hypothesis"]
  D --> E["Verify with tests, history, dependencies"]
  E --> F{"Real risk and clear fix?"}
  F -->|Yes| G["Prioritize a small refactoring"]
  F -->|Unclear| H["Document, ask for context, or monitor"]
  F -->|No| I["Justify false positive/accepted risk"]
  G --> J["Run tests and re-analyze"]
~~~

### 2.1. Verify the Rule

Read the rule description, examples, and trigger conditions. One Long Method warning might be based on line count; another rule might use statement count or cognitive complexity. Two tools using the same rule name may not measure the same thing.

Record the rule name/version, file/symbol/line, metric, threshold, status relative to the baseline, and whether the tool properly recognizes generated code, test code, and source mappings.

### 2.2. Read Code in Context

Open the entire method and the methods it calls. Inspect inputs/outputs, invariants, callers, data read/written, dependencies, side effects, and which contract existing tests protect. Do not draw conclusions from just a few lines around the warning location.

### 2.3. Form a Falsifiable Hypothesis

For example: `CheckoutCoordinator` has high cognitive complexity because it checks eligibility, calculates pricing, calls a provider, and transitions order state all in one place. The hypothesis is that policy and adapter are mixed together, meaning a provider change could affect pricing logic.

A good hypothesis can be tested against dependencies, edit history, boundary tests, and simulating a provider swap. "The method is 70 lines so we must Extract Method" is not yet a diagnosis.

## 3. Categories of Analysis Tools

| Category | Role | Examples |
| --- | --- | --- |
| Compiler/type checker | Types, nullability, and compile errors | TypeScript compiler, Kotlin compiler, javac |
| Linter | Style and suspicious patterns | ESLint, Ruff, Pylint, RuboCop |
| Static analyzer | Data flow, bug patterns, complexity, security | SonarQube, Semgrep, CodeQL |
| Duplication detector | Similar code blocks | PMD CPD, jscpd |
| Dependency analyzer | Import graphs and cycles | Madge, dependency-cruiser, ArchUnit |
| IDE inspection | Warnings while writing code | IntelliJ inspections, Visual Studio analyzers |
| Security scanner | Vulnerability patterns and dependency risks | CodeQL, Semgrep rules, SAST tools |

These are examples of tool categories, not rankings. Choose based on language, CI, integration capabilities, and rule reliability.

A linter does not replace a compiler. SAST focuses on security risks; code smells focus on understandability, changeability, and maintainability. There is overlap, but security findings must be handled according to security severity, not just maintainability score.

## 4. Complexity: Measuring Branches and Comprehension Burden

### 4.1. Cyclomatic Complexity

Cyclomatic complexity approximates the number of linearly independent paths in a control flow graph. A common formula is:

\[
M = E - N + 2P
\]

Where `E` is the number of edges, `N` is the number of nodes, and `P` is the number of connected components. For a single function, `P` is usually 1. Many tools approximate this as 1 plus the number of decision points such as `if`, `for`, `while`, `case`, and conditional operators; exact counting depends on the tool.

~~~typescript
function shippingFee(
  weight: number,
  express: boolean,
  remote: boolean
): number {
  if (weight <= 0) throw new Error("INVALID_WEIGHT");

  let fee = weight * 1000;
  if (express) fee += 20_000;
  if (remote) fee += 15_000;

  return fee;
}
~~~

The metric suggests checking input combinations and test paths. However, not every branch indicates bad design; real business rules can require branching.

### 4.2. Cognitive Complexity

Cognitive complexity attempts to estimate how hard it is to follow the reading flow, typically increasing with nesting and control-flow breaks. It is not an absolute objective measurement.

~~~typescript
function classify(value: number): string {
  if (value < 0) return "negative";
  if (value === 0) return "zero";
  return "positive";
}
~~~

~~~typescript
function classifyNested(
  value: number,
  enabled: boolean,
  strict: boolean
): string {
  if (enabled) {
    if (strict) {
      if (value < 0) return "negative";
      else if (value === 0) return "zero";
    }
  }
  return "other";
}
~~~

Nesting metrics can suggest guard clauses, extracting a policy, or clarifying conditions. However, you must verify semantics after making changes.

### 4.3. Do Not Fragment Pointlessly Just to Lower Metrics

Splitting every branch into a one-line method can reduce complexity in the original method while increasing indirection. A well-named function should represent a meaningful concept or decision. If the new method only forwards calls, extraction may not be worthwhile.

## 5. Size Metrics: LOC, Method Length, and Class Size

Common metrics include LOC, statement count, method/class count, field count, parameter count, branch count, and dependency/import count.

LOC is useful for finding outliers, but it does not directly measure complexity. A single line can contain a very complex expression; a long method might just be a data list or mapping table.

A 40-method class may be worth inspecting, though a generated DTO or schema mapping has a different profile. A 5-method class can still have multiple independent groups of responsibilities.

### 5.1. Thresholds Are Not Universal Laws

There is no single LOC, method length, or class size threshold that fits every language and codebase. Look at the current metric distribution, module type, and risk level; pick thresholds to spot outliers; review representative warnings; tune based on false-positive rate; and prevent new code from worsening the baseline before cleaning up all legacy code.

Thresholds that are too low create noise; thresholds that are too high miss hard-to-maintain areas.

## 6. Coupling and Cohesion

Coupling describes how much a module/class depends on other components. Signals can include dependency/import count, fan-in/fan-out, cross-layer dependencies, cycles, and external types exposed in public APIs.

A class with many dependencies is not necessarily bad if it is an application orchestrator with a clear responsibility. However, a domain policy depending directly on an HTTP client, ORM, and UI framework can indicate inverted dependency direction.

Cohesion describes how closely internal elements work together toward a related purpose. A class with multiple groups of methods/fields that share little data or have different reasons to change may have low cohesion. There is no single cohesion metric that all tools compute identically; inspect method groupings, field access, callers, and reasons to change.

~~~mermaid
flowchart LR
  A["Order"] --> B["Pricing"]
  B --> C["Customer"]
  C --> A
~~~

Dependency cycles need to be traced in reality. A cycle between domain and infrastructure can cause greater difficulty than a cycle in test utilities. A diagram is only a signal to inspect import/runtime dependencies and build/test impact.

## 7. Duplication: Similar Does Not Always Mean Same Meaning

Token- or AST-based duplication detectors can uncover copied validation, duplicated provider mappings, repeated business formulas, or nearly identical branches that have drifted apart.

However, two syntactically similar blocks can belong to two independent policies. Before applying Extract Method, ask: do they share the same invariant, do they have the same reason to change, do callers share the same contract/errors, do they share the same owner/lifecycle, and would parameterization make the abstraction harder to understand?

A business rule copied with different syntax may be missed by a detector. You need to search by domain terms, commit history, and behavior tests.

## 8. Churn and Defect History

A code area with moderate complexity that changes constantly and frequently causes bugs may warrant higher priority than a large method that is rarely edited.

Evidence can include the number of commits touching a file over a period, co-change frequency, related defects/reverts/hotfixes, teams frequently editing it, test failures, or review time if reliable data exists.

Churn does not prove a smell. A high-churn module may simply be where the product is evolving rapidly with a clear owner and solid tests; a low-churn module may be rarely touched yet dangerous to modify. Combine churn with complexity, dependencies, and defect history.

Co-change also requires reading diffs: two files changing together may reflect a legitimate cross-layer feature, not necessarily improper coupling.

## 9. Structured Warning Triage

| Field | Content |
| --- | --- |
| Rule/metric | Rule name and measurement |
| Location | Module, symbol, line |
| Baseline | Is it newly introduced? |
| Context | Callers, contract, domain owner |
| Evidence | Tests, churn, defects, dependencies |
| Hypothesis | Suspected smell/risk |
| Decision | Fix, monitor, accept, suppress |
| Rationale | Why the decision is sound |
| Verification | Tests/metrics to run after changes |

Result classifications:

- Confirmed issue: there is evidence that the code increases coupling, bug risk, or change cost.
- Needs investigation: the metric is high, but the context is not yet understood.
- Accepted risk: there is a reason to keep it as-is and an accountable owner accepts it.
- False positive: the rule does not apply accurately to this type of code.
- Out of scope: generated/vendor code or areas outside current ownership.

Do not label a warning a false positive just because it is inconvenient. Record the rationale so others can review it later.

### 9.1. Responsible Suppression

If suppressing a warning, record the reason, the narrowest possible scope, the owner, the condition for re-evaluation, and a tracking issue if needed. Avoid turning off an entire rule for the whole project just because a few warnings do not fit.

## 10. Thresholds, Baselines, and Quality Gates

Long-lived codebases can have thousands of warnings. Blocking builds over all unresolved legacy debt can render the pipeline unusable. One approach is to establish a reviewed baseline and prevent new or more severe warnings from being introduced.

A baseline is not a permanent license to ignore issues; it is a benchmark that can be gradually lowered.

A quality gate can check for new compile/type errors, severe security findings, new blocker/critical issues, test status, duplication/complexity in new code, and dependency rules. Do not use a single composite maintainability score as the sole condition.

Generated code, migration scripts, parsers, security boundaries, domain policies, and UI components have different profiles. Uniform thresholds can create noise. You can configure different scopes, but they must be reviewed; never exclude sensitive areas from security analysis just because metric targets are hard to meet.

## 11. Practical Example: From Warning to Refactoring

The analyzer reports that `CheckoutService.placeOrder` has cognitive complexity 24, 95 lines, 8 dependencies, and three branches calling payment providers; the method calculates discounts, writes to a repository, and builds emails. History shows the file frequently changes whenever a provider or promotion changes.

Do not conclude "complexity 24 means we must Extract Method." Read the method and group responsibilities: pricing policy, provider mapping, persistence, notification, and workflow. Inspect callers and tests to identify the contract.

A possible plan:

1. Protect expected pricing and failure behavior with tests.
2. Extract the pure pricing policy if the rules have a separate owner.
3. Extract a provider adapter if SDK details leak into the use case.
4. Keep the workflow inside the application service.
5. Extract notification only if the template/channel has an independent lifecycle.
6. Re-run static analysis and verify dependency direction.

After refactoring, do not only check whether `CheckoutService` complexity dropped. Check whether total complexity was simply shifted into a larger new class, whether cross-layer dependencies decreased, whether tests lock onto private methods, whether adding a provider only requires a new adapter, and whether changing discount policy avoids touching the payment adapter.

If metrics drop while coupling increases, it is not necessarily an improvement.

## 12. Using Tools in the IDE and CI

IDE inspections help developers see warnings close to the moment code is written. IDE and CI configurations should match to avoid inconsistent results.

Pull request analysis can show new warnings, before/after metrics, duplication, dependency violations, security findings, and coverage of changed code. Reviews should focus on new issues and immediate risks rather than turning every PR into an unrelated legacy cleanup campaign.

Scheduled analysis helps spot trends, cycles, and accumulating debt. Results need an owner and prioritization process; a dashboard without action becomes noise.

Tool versions, rule sets, exclusions, and thresholds should be version-controlled. When upgrading a tool, document rule changes to avoid comparing non-equivalent metrics.

## 13. Common Mistakes When Using Metrics

- Optimizing numbers instead of risk: reducing LOC/complexity does not automatically make code easier to maintain.
- Treating thresholds as design laws: a method exceeding 50 lines is not automatically a Long Method.
- Running an analyzer and batch-refactoring everything: changing many modules at once makes regressions hard to pinpoint.
- Suppressing warnings to turn the dashboard green: broad suppression hides problems.
- Measuring only production or only test code: the two types of code have different profiles.
- Confusing coverage with quality: high coverage does not guarantee strong assertions.
- Failing to update the baseline: a stale baseline can miss new rules or retain already-fixed issues.

## 14. Diagnostic Checklist

When receiving a static analysis warning:

- Are the rule and tool version clear?
- Are source roots and generated/vendor/test code classified properly?
- How is the metric computed?
- Is the warning new or pre-existing from the baseline?
- Have callers and the symbol's contract been read?
- Are there signs of independent responsibilities, coupling, or semantic duplication?
- Which tests protect the relevant behavior?
- Does churn/defect history add supporting evidence?
- Do false positives/accepted risks have a rationale and an owner?
- Does the refactoring address the root cause or only reduce the metric?
- Can we make small changes and verify before and after?
- Does re-analysis confirm the result without shifting debt elsewhere?

## 15. Case Studies

### Case A — Long Method That Is Stable

An analyzer flags a 120-line parser. The method implements a grammar sequentially, each branch corresponds to a production, and it has thorough tests.

**Analysis direction:** Read the grammar, contract, and tests. You may keep it as-is or split by production if that clarifies structure; high LOC alone is insufficient to conclude a smell.

### Case B — High Complexity Driven by Policies

An eligibility function has 18 branches based on customer type, region, and contract status.

**Analysis direction:** Check whether the policy axes have independent owners, whether branches repeat, and whether a decision table or Strategy fits. Write boundary tests for each rule before refactoring.

### Case C — Small Class With High Churn

A 60-line class is modified in nearly every billing PR and frequently introduces regressions.

**Analysis direction:** Churn and defect history are strong signals. Inspect groups of change reasons, callers, and dependencies; Divergent Change may exist despite small size.

### Case D — Duplicate Code Across Two Modules

A detector flags two identical blocks, but one applies refunds and the other handles chargebacks.

**Analysis direction:** Verify semantics, owners, and lifecycles. Syntactic similarity is not enough to justify Extract Method.

### Case E — Dependency Cycle Between Domain and Infrastructure

An analyzer reports that Domain imports an ORM repository and the ORM model imports a domain entity.

**Analysis direction:** Inspect dependency direction and serialization. Consider ports, mappers, or module contracts; test wiring and migrations.

### Case F — Nullability Warnings in Generated Code

The tool reports hundreds of warnings in auto-generated code.

**Analysis direction:** Verify the generated origin and generation pipeline. You may exclude the exact output folder from maintainability rules, without broadly excluding source inputs or security boundaries.

### Case G — Metric Drops, Tests Break

After Extract Method, complexity of the original method drops, but tests targeting private helpers fail; public behavior remains correct.

**Analysis direction:** Check whether assertions are coupled to implementation details. Replace with behavior tests if the contract has not changed; still run relevant tests to catch real bugs.

### Case H — Green Metrics, Production Bug

The dashboard shows zero warnings, yet a caller ignores not-found cases and sends emails missing names.

**Analysis direction:** Static analysis does not understand all semantics. Add explicit contracts/types, behavior tests, and caller reviews; a green dashboard does not certify quality.

### Case I — Threshold Too Low

A method-length rule reports thousands of issues, mostly mappers and generated DTOs.

**Analysis direction:** Evaluate the distribution, source sets, and false-positive rate. Adjust scope/thresholds with rationale; establish a reviewed baseline and prevent new issues in appropriate areas.

### Case J — Threshold Too High

No warnings appear, yet a 400-line orchestration method holds multiple policies and side effects.

**Analysis direction:** Detect smells through review, churn, test difficulty, and dependencies. The absence of metric warnings does not mean the absence of risk.

## Conclusion

Static analysis is a **screening and signal-measurement** tool, not a replacement for code review. Complexity, size, coupling, duplication, and churn help locate areas worth reading; context, callers, contracts, history, and tests determine whether there is a real problem.

Start from a specific warning, read the rule and code, form a testable hypothesis, and decide whether to fix, monitor, accept, or suppress with a rationale. Set thresholds according to baselines and code types; use CI to prevent new debt without turning metrics into vanity targets.

**A good refactoring reduces risk and improves controlled changeability. Metrics are only meaningful when the outcome is verified through actual behavior, dependencies, and maintenance cost.**

# Avoiding Using a Single Numeric Threshold to Automatically Decide Every Refactoring

A pipeline reports that every method with cyclomatic complexity greater than 10 must be refactored. The engineering team complies to turn the build green: a 14-branch parser gets split into tiny helpers, a critical 9-branch workflow stays untouched, and a low-complexity payment module with scattered retry logic and transaction state remains as-is. The dashboard looks better, yet real risk has not necessarily gone down.

This is the result of turning **metrics into automated decision rules**. A metric helps identify code worth inspecting, yet cannot replace context, contracts, impact severity, and engineering judgment. A threshold is a filter or guardrail; it neither proves a code smell exists nor prescribes which refactoring is right.

This lesson belongs to the **Tools and Metrics** chapter of the Code Smell module. You will learn how to interpret metrics in context, distinguish warning thresholds from mandatory gates, establish baselines, assess risk, prioritize candidates, and design human-in-the-loop review workflows. The goal is to avoid mechanical refactoring just to satisfy a number.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a single threshold cannot decide every refactoring.
2. Distinguish screening metrics, quality guardrails, and mandatory contracts.
3. Evaluate complexity, size, coupling, churn, and defect history in concrete context.
4. Use baselines and trends instead of looking only at a point-in-time value.
5. Prioritize candidates by risk, impact, verifiability, and change cost.
6. Document decisions to keep, monitor, or refactor with clear rationale.
7. Build quality gates that prevent new debt without turning metrics into vanity targets.

## 1. Metrics Are Signals, Not Verdicts

Metrics turn one aspect of code into a number. For example:

- Cyclomatic complexity 12 suggests many independent paths.
- Method length 85 lines suggests reading for responsibilities.
- High coupling suggests a change may ripple widely.
- 8% duplication suggests structurally similar blocks exist.
- High change churn suggests the module is modified frequently.

Yet those numbers do not tell you:

- Is the logic hard to understand in domain context?
- Are branches valid business cases?
- Do dependencies share a single reason to change?
- Do similar fragments share semantics?
- Is module churn high due to poor design or rapid product growth?
- Will refactoring lower risk or merely shift complexity elsewhere?

A grammar-driven parser with many branches can be clear and thoroughly tested. A short function can hide a cryptic expression or dangerous side effect. Metrics must trigger the next question, not end the diagnosis.

### 1.1. Three Distinct Uses of Metrics

| Role | Example | Meaning |
| --- | --- | --- |
| Signal / triage | Complexity exceeds repository percentile | Invite reviewer inspection |
| Guardrail | Prevent new code complexity from exceeding agreed limits without justification | Curb new debt |
| Mandatory contract | Zero critical security findings per policy | Owned compliance condition |

Do not treat a maintainability warning like a security policy violation. Certain conditions make sense as hard gates because their risk is well-defined; most maintainability metrics fit triage and review better.

### 1.2. Thresholds Are Not Definitions of Smells

If a team sets a 40-line method limit, a 41-line method is not automatically a Long Method. A 39-line method is not automatically good. Thresholds simply select candidates for inspection under a repository convention.

Likewise, complexity 8 does not prove the absence of Divergent Change; a class can face multiple independent change requests despite few branches.

## 2. Why Does the Same Metric Mean Different Things?

Compare three hypothetical components with similar complexity:

| Component | Metric | Context | Appropriate Question |
| --- | ---: | --- | --- |
| Grammar-driven parser | 14 | Branches correspond to documented productions | Can the grammar be expressed more clearly? Do tests cover productions? |
| Checkout workflow | 14 | Mixes eligibility, pricing, payment, and persistence | Do policies have independent owners? Are side effects clearly bounded? |
| State machine | 14 | State transitions are explicitly specified | Are diagrams and invariants easy to check? Are any transitions missing? |

The number is identical, yet appropriate actions differ: keep as-is, extract policies, model states more explicitly, or add tests. You cannot decide from the metric alone.

### 2.1. Domain Context

Code can be long because it expresses a complex, clearly structured domain rule. Conversely, short code can be hard to maintain if it uses vague names, unitless primitives, or reaches into another object's data.

Read domain names, invariants, callers, inputs, and observable outputs.

### 2.2. Lifecycle and Volatility

A rarely changed module may not warrant immediate refactoring despite high metrics if it is stable, well-tested, and cheap to change. A module edited frequently by independent request streams may deserve priority even before crossing a threshold.

Change history explains **why** code changes, not only **how often**.

### 2.3. Consequences of Failure

Complexity in a UI label formatter does not carry the same risk as complexity in billing logic. Consider potential data loss, invalid state, security impact, service outage, and affected user blast radius.

Metrics do not replace risk assessment.

## 3. Common Metrics and Interpretation Limits

| Metric | May Suggest | Cannot Prove on Its Own |
| --- | --- | --- |
| Cyclomatic complexity | Independent paths, branch testing needs | Code is hard to read or method must split |
| Cognitive complexity | Hard-to-follow control structures | Actual readers fail to understand the code |
| LOC / method length | Large area worth reading | Multiple responsibilities or Long Method |
| Class size / field count | Object may hold too much data | Low cohesion |
| Coupling / dependency count | Broad or cross-layer dependencies | Which dependencies are invalid |
| Cohesion metrics | Loosely related method/field groups | Where domain boundaries belong |
| Duplication percentage | Structurally similar code | Shared semantics and ownership |
| Churn | Frequently modified areas | Poor design is the cause |
| Defect density | Areas with bug history | Refactoring is the sole remedy |
| Test coverage | Code executed by tests | Strong assertions or correct behavior |

### 3.1. Reading Metrics in Groups

A complexity alert carries more weight alongside test difficulty, churn, and defect history. A heavily dependent class stands out more if dependencies cross layers, form cycles, and callers co-change frequently.

However, multiple correlated metrics do not constitute independent pieces of evidence. LOC, method length, and statement count can all reflect size. Do not add them up as three separate proofs.

## 4. Baselines and Distributions Instead of Single Numbers

Before setting a threshold, observe the repository:

- Complexity distribution by module category;
- Percentiles of method length;
- Counts of new vs. legacy warnings;
- Areas with high churn/defects;
- Differences across production, test, and generated code;
- Metrics over time across releases.

Hypothetical example: median complexity is 3, 90th percentile is 9, and parsers sit around 15. A new method at complexity 12 may be an outlier worth reviewing, yet should be compared against similar modules and contracts.

### 4.1. Baselines Are Reference Points, Not Goals

A baseline records the initial observed state. It does not make old warnings harmless. A team can:

- Prevent new warnings from rising;
- Prioritize critical/high-risk legacy areas;
- Gradually reduce debt by zone;
- Update baselines deliberately when rules/tools change.

Never raise baselines automatically just to pass a quality gate.

### 4.2. Percentiles Are Not Absolute Truth Either

Percentiles describe internal distribution, yet if the overall codebase is weak, a high percentile merely reflects the status quo. Pair internal percentiles with reasonable external benchmarks, engineering standards, and business impact.

### 4.3. Compare Like With Like

Compare parsers with parsers, domain services with domain services, test fixtures with test fixtures. Comparing a generated model against a use case leads to meaningless thresholds.

## 5. Assessing Risk Before Deciding to Refactor

A qualitative assessment framework can help:

| Factor | Question |
| --- | --- |
| Impact | If the code fails, how severe is the consequence? |
| Likelihood | Is there evidence of bugs or regression-prone edits? |
| Change frequency | How often is the module modified? |
| Blast radius | How many callers/modules are affected? |
| Testability | Can behavior be verified before and after changes? |
| Uncertainty | How well do we understand the domain contract and dependencies? |
| Refactoring cost | Can edits be made small, isolated, and reversible? |

These are discussion prompts, not mandatory arithmetic formulas.

### 5.1. Qualitative Prioritization Matrix Example

| Candidate | Impact | Evidence | Priority Direction |
| --- | --- | --- | --- |
| High-complexity parser, full tests, low churn | Medium | No recent defects | Monitor/review |
| Multi-branch payment workflow, recurring transaction bugs | High | Defects and hard-to-test side effects | Prioritize diagnosis |
| Generated DTO with many fields | Low | Auto-generated code | Do not refactor manually |
| Tax formula copied across modules | High | Single change edits multiple places | Prioritize consolidating policy |
| Long yet stable UI formatter | Low | No sprawling edits | Acceptable |

Do not assign numeric scores and sort mechanically without review. The matrix helps the team state assumptions and rationale clearly.

## 6. When Can Thresholds Act as Hard Gates?

Certain conditions warrant automated enforcement because they represent organizational contracts or unacceptable risks:

- Compile/type checks must pass;
- No forbidden-level security findings introduced per policy;
- No violations of published architectural dependency rules;
- Migrations must pass mandatory checks;
- New code must include tests for required behavior per project standards.

Even hard gates need owners, documentation, and an exception process. Maintainability thresholds such as LOC or complexity usually fit **review gates** better than absolute hard gates.

### 6.1. What Can Hard Gates Enforce?

For instance, CI can fail if a new module introduces a forbidden dependency cycle or new code introduces a critical security finding. Those are concrete contract conditions.

### 6.2. What Can Review Gates Do?

When a method exceeds a threshold, CI can annotate the PR, generate a report, or ask reviewers to confirm rationale. Reviewers decide whether to keep, split, or schedule work after reading context.

### 6.3. Exceptions Must Be Bounded

An exception should define narrow scope, rationale, owner, and a review date. Never let temporary exceptions turn into permanent rule disables.

## 7. Decision Workflow: Keep, Monitor, or Refactor

~~~mermaid
flowchart TD
  A["Metric exceeds threshold"] --> B["Verify rule and baseline"]
  B --> C["Read code, callers, and domain contract"]
  C --> D["Combine tests, churn, defects, and dependencies"]
  D --> E{"Proven design risk?"}
  E -->|Unclear| F["Monitor or gather more evidence"]
  E -->|No| G["Keep as-is, document rationale"]
  E -->|Yes| H{"Can refactor safely?"}
  H -->|Not yet| I["Add tests, reduce uncertainty"]
  H -->|Yes| J["Pick small change by root cause"]
  J --> K["Test, review, and re-measure"]
~~~

### 7.1. Keep With Rationale

You can keep code despite high metrics when:

- Structure clearly mirrors a domain contract;
- Tests protect critical branches;
- Edits are rare and owned;
- Refactoring would sacrifice directness or add indirection;
- Code is generated and fixing the generator source is the right path.

Document the rationale so others do not re-diagnose from scratch.

### 7.2. Monitor When Evidence Is Insufficient

If callers are unknown, tests are missing, or whether a branch is contractual is unclear, do not undertake a large refactoring solely for a threshold. Create an investigation task, add characterization tests, or observe change history.

### 7.3. Refactor When Root Cause and Verification Are Clear

Pick techniques matched to confirmed smells: Extract Method for distinct meaningful steps, Move Method for behavior belonging to another object, Extract Class for independent responsibilities, Replace Conditional with Polymorphism when variants genuinely share a contract, or extract adapters to isolate SDKs.

Never pick a technique solely because it lowers a metric fastest.

## 8. Measuring Before and After Refactoring

Re-measure not only the target metric, but also side-effect metrics:

- Complexity of the original and newly extracted methods;
- Total module complexity;
- Dependency count and dependency direction;
- Callers requiring edits;
- Whether duplication increased elsewhere;
- Test stability and runtime;
- Observability of behavior via public contracts;
- Post-deployment defects/regressions.

### 8.1. Avoid Shifting Metrics Around

Splitting a 100-line method into 10 helpers may leave total complexity, coupling, and cognitive load unchanged. The dashboard may turn greener if it tracks only method length, while design did not improve.

### 8.2. Evaluate Changeability

Test two scenarios:

1. Adding a new business variant.
2. Swapping a technical detail such as a database or provider.

If swapping a provider still forces editing domain policy, dependencies are not isolated. If adding a policy forces editing a swarm of unrelated modules, Shotgun Surgery likely remains.

### 8.3. Do Not Demand Every Metric Drop on Every Refactor

A refactoring may increase class count or dependency injections while clarifying boundaries and testability. Evaluate against concrete goals rather than forcing every number down simultaneously.

## 9. Example: Same Threshold, Three Decisions

Assume a rule flags complexity above 10.

### Case A — Parser

A parser has complexity 16. Branches match a documented grammar, tests cover every production, and no recent bugs occurred. Grammar updates are rare.

**Decision:** review structure and document rationale; keeping as-is is reasonable. Splitting by production to clarify grammar is a design choice, not an obligation forced by the number 16.

### Case B — Checkout

Checkout has complexity 13, mixing discount decisions, payment provider calls, database writes, and email sending. History shows swapping providers routinely breaks pricing tests.

**Decision:** prioritize investigating Divergent Change/Misplaced Behavior. Separate policies and adapters by owner, preserve workflow, and write contract tests first. Complexity was the initial signal; co-change and test difficulty confirmed the issue.

### Case C — State Machine

A state machine has complexity 18 from many specified states. Transitions are fully tested, named, and documented. However, a newly required transition was recently missed.

**Decision:** review the state model and transition coverage. Consider an explicit transition table or clearer state model. Complexity need not drop if the domain genuinely involves many states.

## 10. Integrating Into CI Without Turning Metrics Into a Game

A balanced pipeline can:

1. Run compiler, formatter, linter, and static analyzer.
2. Compare new warnings against the baseline.
3. Hard-fail on compile errors and published security/architecture policy violations.
4. Surface maintainability outliers in review reports.
5. Require rationale when accepting new threshold-exceeding warnings.
6. Track trends by module and owner.
7. Periodically review thresholds against false-positive rates and code types.

Never force developers to chop up code solely to pass a gate. If a gate generates constant false positives, fix the configuration and criteria instead of pushing people to game the tool.

## 11. Wrong Ways to Use Metrics

### 11.1. "Over Threshold Means Must Refactor"

Metrics prove neither smells nor refactoring benefit. Read code and identify root cause first.

### 11.2. "Under Threshold Means Safe"

A short class can still hold misplaced responsibilities, coupling, or unclear contracts. Metrics do not cover every smell.

### 11.3. "Lower Complexity Equals Success"

Complexity may simply have moved to another class or hidden behind forwarding layers. Measure the whole module and verifiability.

### 11.4. "Same Threshold for Every Module"

Parsers, generated DTOs, domain policies, UI, and migrations have different profiles. Thresholds require context and scope.

### 11.5. "Composite Score Tells the Whole Quality Story"

A maintainability score can mask a security flaw or critical contract risk. Inspect individual signals and consequences.

### 11.6. "Bigger Refactoring Pays Debt Faster"

Batch-refactoring without tests or domain understanding causes regressions. Pick a small area, protect behavior, and iterate.

### 11.7. "Zero Defects Means Zero Smells"

Changes may simply not have hit the fragile spot yet. Combine structure, ownership, callers, and testability.

## 12. Decision Checklist

Before requesting a refactoring because a metric crossed a threshold, ask:

- What does the rule measure, and does it target the right source/symbol?
- Is the metric a signal, review gate, or hard gate?
- Does the threshold have a baseline and rationale?
- Which module category does the code belong to, and can it be compared with appropriate peers?
- Is there evidence of multiple reasons to change, coupling, duplication, or test difficulty?
- What are the failure consequences and blast radius?
- Do tests protect the contract prior to refactoring?
- Is there a small, reversible refactoring targeting the root cause?
- Which metrics might legitimately increase from clearer design, such as class count?
- After the change, are behavior and dependencies better?
- If kept as-is, are rationale and owner recorded?
- If suppressed/exempted, are scope and expiration explicit?

An example pull-request comment could read:

> **Signal:** `CheckoutService` complexity exceeds our internal threshold.  
> **Context:** the method handles pricing, provider mapping, and persistence; history shows provider edits routinely break pricing tests.  
> **Hypothesis:** multiple reasons to change are co-located, coupling policy to adapter.  
> **Proposal:** protect contracts with tests, extract pricing policy and payment adapter; keep workflow in the use case.  
> **Verification:** test pricing/decline/persistence, inspect dependency direction, and re-measure the module.  
> **Decision:** refactor based on evidenced root cause and risk, not solely because a number crossed a threshold.

## Conclusion

Numeric thresholds are useful for screening, tracking trends, and setting guardrails. They do not define code smells, understand full domains, or choose refactorings for engineers. The same complexity score can represent a clean parser, a tangled workflow, or a faithful state machine.

Combine **metrics, baselines, callers, domain contracts, change history, defects, and tests**. Separate hard gates from review signals; prioritize by impact and evidence; keep code when rationale holds; and refactor incrementally once causes and verification are clear.

**Success is not keeping every module below a magic number. Success is the team understanding risk, making evidence-backed decisions, and improving changeability without breaking committed behavior.**

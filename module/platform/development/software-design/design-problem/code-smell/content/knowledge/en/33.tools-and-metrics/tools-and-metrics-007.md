# Separating Measured Signals From Design Quality Conclusions

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **measurement**, **signal**, **diagnostic hypothesis**, and **design conclusion**.
- Explain why a metric such as complexity, line count, coupling, coverage, churn, or duplication does not prove a code smell on its own.
- Read metrics in context: language, module type, code role, change history, business criticality, and deployment model.
- Combine static analysis, Git history, tests, profilers, and code review to verify a hypothesis.
- Distinguish **tool warning thresholds** from team-validated quality standards.
- Use baselines, trends, and peer comparisons instead of applying a single threshold across every class.
- Recognize cases where metrics are high yet design remains sound, and cases where metrics are low yet responsibilities or dependencies are misplaced.
- Build a repeatable diagnostic loop: pick a question, gather evidence, read context, test counter-evidence, make a decision, and re-measure.
- Choose the appropriate action: refactor, add tests, tune tooling, monitor further, or leave the design as-is.
- Present conclusions with confidence levels and explicitly identify missing evidence.

## 1. Why Separate Signals From Conclusions?

Code analysis tools can tell you that a method has high control-flow complexity, a class has many lines, a module has many dependencies, or a set of files frequently changes together. Those are **observable data points**. Data helps raise questions, yet does not automatically answer whether a design is good or bad.

Examples:

- A method with 35 branches might model a well-specified business decision table, have tests for every branch, and rarely change.
- A 12-line method can still be hard to understand if it reads global state, calls three external services, and silently mutates data.
- A class with 25 dependencies might be an intentional composition root.
- A class with 4 dependencies can still violate responsibility boundaries if it calculates fees, saves invoices, and sends emails.
- 95% coverage does not prove assertions are strong enough.
- 45% coverage does not automatically prove the rest needs refactoring; the module might mainly be thin adapters verified at integration boundaries.

**Measurements are signals to investigate, not verdicts on design.**

In the Code Smell topic, we need to spot risks around responsibility and maintainability. Thus, the question is not just "what is the score?" but also:

1. On which code and by what method was the metric measured?
2. Which specific risk does that metric reflect?
3. What context explains this value?
4. What independent evidence supports or refutes the hypothesis?
5. If we change the design, which risks decrease and which costs increase?

### 1.1. Four Layers of Thinking

| Layer | Meaning | Example |
| --- | --- | --- |
| **Measurement** | Value collected by a tool under a specific definition | Method has cyclomatic complexity of 18 |
| **Signal** | Notable indication when read in context | Method has many branches and frequently produces bugs |
| **Hypothesis** | Testable explanation | Method holds multiple rules with different reasons to change |
| **Conclusion** | Decision after reviewing evidence and counter-evidence | Extract authorization policy away from transaction persistence |

Do not jump straight from the first layer to the last. A tool reporting red is not enough to decide to split a class.

### 1.2. A Sound Conclusion Must Be Falsifiable

Hypothesis: "`CheckoutService` has too many responsibilities."

Potential supporting evidence:

- Groups of methods handle pricing, address validation, payments, and notifications.
- Those method groups change for distinct business requests.
- Tests must set up numerous unrelated collaborators.
- Pricing edits frequently break payment or email tests.
- Commit history shows behavioral groups changing independently.

Counter-evidence to examine:

- Is the service genuinely an application orchestrator designed to coordinate a use case?
- Do the methods share one reason to change at the use-case level?
- Do collaborators already serve as clean boundaries?
- Would splitting introduce extra forwarding layers or complicate transaction boundaries?

High line count alone makes for a weak hypothesis.

## 2. Common Types of Measurements

### 2.1. Size Measurements

- LOC: lines of code, typically distinguishing blank lines, comments, and executable lines.
- Counts of methods, fields, parameters, and nested types.
- Module/package size and file count.
- Lines changed per commit.

Size metrics are useful for locating areas to read, yet do not directly reflect comprehension difficulty. A long class may be an auto-generated mapping table; a short class may be a facade with sprawling coupling.

### 2.2. Complexity Measurements

- Cyclomatic complexity: linearly independent paths under the control-flow model.
- Cognitive complexity: difficulty following control flow and nesting per tool definition.
- Nesting depth: depth of nested blocks.
- Counts of conditional branches, switch cases, and exception paths.

These metrics highlight heavily branched methods, yet do not indicate whether branches share one responsibility. A parser or state machine may require many cleanly structured branches.

### 2.3. Coupling and Cohesion Measurements

- Fan-in: callers or components depending on an element.
- Fan-out: dependencies used by an element.
- Afferent coupling: components depending on a module.
- Efferent coupling: external modules a module depends on.
- Dependency cycles: cycles across modules/packages.
- Cohesion: how closely module elements serve one responsibility; usually requires structural and semantic evaluation, not a single number.

High fan-out can indicate a class knows too many collaborators. Yet at a composition root, high fan-out can be its natural role. High fan-in can signal a widely used stable abstraction, or a high-impact change bottleneck.

### 2.4. Duplication Measurements

- Similar lines or code blocks.
- Clones by token or syntax structure.
- Duplicate copies of predicates, formulas, or mappings.
- Multiple places independently defining the same rule.

Clone detection tools typically identify syntactic similarity. They do not know whether two fragments share business meaning. Two identically shaped calculations with different effective dates or bounded contexts may need to remain separate.

### 2.5. Change and History Measurements

- Churn: lines added, modified, and deleted over a window.
- Change frequency: how often a file or module changes.
- Co-change: files routinely appearing together in commits.
- Hotspots: areas combining high change activity with high complexity or risk.
- Defect history: bugs linked to files/modules over time.
- Ownership concentration: how heavily edits rely on a few individuals or groups.

Change history connects structure to maintenance experience. Still, large commits, merges, generated code, renames, and formatting sweeps can skew numbers.

### 2.6. Testing Measurements

- Test count and test discovery count.
- Line/branch coverage.
- Mutation score.
- Test runtime and feedback latency.
- Flaky rate.
- Proportion of tests needing heavy fixtures or external services.
- Time to diagnose failures.

High coverage does not prove good design; high test count does not prove meaningful assertions. A slow integration test may be essential to verify transactions or SQL.

### 2.7. Runtime and Operational Measurements

- CPU, memory, allocations, and garbage collection.
- Latency, throughput, and error rates.
- External service call counts.
- Database query counts and query duration.
- Lock contention, queue depth, and retries.
- Crashes, timeouts, and resource exhaustion.

Runtime metrics reflect execution behavior. They can reveal performance or operational risks, yet do not prove Long Method or Large Class. A long method might sit off the hot path; a short method might trigger N+1 queries.

## 3. Reading Metrics in Context

A value is meaningful only when you know where it was measured, under what conditions, and compared against what.

### 3.1. Language and Framework Context

The same metric can mean different things across:

- Java with heavy annotations, builders, or generated mappers.
- JavaScript/TypeScript with callbacks and composition functions.
- SQL procedures with extensive business branching.
- UI components managing numerous display states.
- Adapter/framework integrations with many overridden methods.

Do not compare a generated class directly against a handwritten domain service. Classify code type and role first.

### 3.2. Responsibility Context

An orchestration class may have many collaborators yet only one reason to change: changing the use-case workflow. A domain policy may have few dependencies yet hold many branches for business rules.

Ask:

- Is the class a domain model, application service, adapter, controller, or composition root?
- Which decisions does it own?
- Does it merely coordinate, or does it execute many rules itself?
- Who has authority to change its behavior?
- Do parts of the class change together?

### 3.3. Historical Context

A newly created class showing high churn during initial build-out is not necessarily a hotspot. A long-lived, rarely touched module may still harbor major risk if upcoming requirements target it.

Inspect:

- Is the time window long enough?
- Were there major releases or migrations during the window?
- Were files auto-generated or bulk-formatted?
- Did Git history preserve rename/copy tracking?
- Do commits bundle multiple features?

### 3.4. Business and Risk Context

A tax, authorization, or payment rule carries heavier consequences than an internal formatter. The same complexity score can warrant different priorities.

Prioritize investigation by combining:

- Impact if behavior fails.
- Likelihood of future change.
- Difficulty of catching defects.
- Propagation across dependencies.
- Test quality and rollback capability.

There is no need to refactor rarely changing, low-risk code simply because it crosses a tool's default threshold.

## 4. Tool Thresholds Are Not Universal Quality Standards

Static analyzers ship with default rules and thresholds. For example, a tool may flag methods exceeding a line count or complexity setting.

Those thresholds help establish consistency within a project, yet are not laws applying across every language, module, and code category.

### 4.1. Using Thresholds Properly

1. Check the exact metric definition.
2. Verify whether the rule ignores generated code or test fixtures.
3. Measure the repository baseline.
4. Pick thresholds aligned with module types and team capacity.
5. Use thresholds to trigger review or investigation.
6. Monitor false positives and tune rules.
7. Enforce build failures only once the team understands impact and has an exception process.

### 4.2. Do Not Use One Threshold for Every Class

Controllers, parsers, state machines, domain entities, DTOs, and test fixtures have different shapes. One shared LOC or method-count threshold produces false alarms.

Categorize rules by:

- Production code vs. test code.
- Generated code vs. handwritten code.
- Domain/application/infrastructure/presentation layers.
- Critical paths vs. non-critical paths.
- Legacy modules vs. new modules.

### 4.3. Baseline and Ratchet

In older codebases with many existing warnings, forcing the entire repository to pass new thresholds overnight wastes team time on noise.

One approach is **baseline + ratchet**:

- Record existing violations.
- Prevent new violations in modified code.
- Update the baseline whenever a hotspot gets refactored.
- Gradually raise quality across high-risk zones.
- Never turn the baseline into a permanent exemption list.

What matters is that rules have clear goals, owners, and periodic review.

## 5. Example: Same Complexity Score, Two Different Conclusions

Suppose two methods both have cyclomatic complexity 16.

| Characteristic | Method A: Parser | Method B: Checkout |
| --- | --- | --- |
| Role | Parses a grammar with explicit branches | Coordinates quoting, coupons, permissions, and payment |
| Branches | Tokens/productions per grammar | Multiple business conditions |
| Changes | Changes when grammar version changes | Changes for multiple independent requests |
| Tests | Tested against grammar rules and malformed inputs | Tests wire up many collaborators and states |
| Side effects | None | Calls external services and updates state |
| History | Few bugs, focused edits | High churn, bugs from missed branches |
| Hypothesis | Complexity likely reflects necessary parser structure | May be mixing multiple policies and workflows |
| Action | Keep; improve naming/grammar tests if needed | Deep read, map responsibilities, try extracting policies |

Do not conclude Method A is good solely from low churn, or Method B is bad solely from high churn. The columns guide investigation. Read code, tests, and callers before deciding.

## 6. Combining Tools Instead of Trusting One Dashboard

No single tool captures overall design quality. Combine complementary sources of evidence.

| Source | Observes Well | Cannot Answer Alone |
| --- | --- | --- |
| Static analysis | Complexity, duplication, dead code, dependency rules | Whether rules match business semantics |
| Git history | Churn, co-change, change frequency, authorship | Why files changed and whether edits were justified |
| Test reports | Pass/fail, runtime, discovery, coverage | Whether assertions are strong and tests are isolated |
| Mutation testing | Whether tests catch certain hypothetical faults | Whether all production failure modes are caught |
| Profiler/APM | Hot paths, latency, allocations, dependency calls | Whether a class has good cohesion |
| Architecture tests | Dependency direction, cycles, package access | Whether boundaries fit the domain |
| Code review | Semantics, responsibilities, readability, trade-offs | Whether reviewers have full context or data |
| Production incidents | Real-world impact and failure modes | Whether a single incident represents a trend |

### 6.1. Example Evidence Chain

Hypothesis: `InvoiceService` may be a Large Class.

1. Static analysis reports 900 lines and 28 methods.
2. Git history shows PDF, tax, and persistence methods change in separate PRs.
3. Test setup reveals tax tests must instantiate a PDF renderer.
4. Dependency graph shows reliance on database, template engine, and tax policy.
5. Code review confirms three behavioral groups with separate reasons to change.
6. An exploratory refactoring separating renderer and policy lets tax tests run standalone while keeping the invoice contract intact.

This combined evidence is far stronger than LOC alone. Still verify transactions, APIs, and callers to avoid splitting along the wrong boundary.

## 7. Reading Complexity Metrics

### 7.1. Cyclomatic Complexity

Cyclomatic complexity estimates linearly independent control-flow paths. For a simple method, it roughly equals decision points plus one; exact formulas depend on how the tool constructs its control-flow graph.

Example:

~~~java
int shippingFee(boolean express, boolean remoteArea) {
    if (express && remoteArea) {
        return 80_000;
    }
    if (express) {
        return 50_000;
    }
    if (remoteArea) {
        return 30_000;
    }
    return 15_000;
}
~~~

Even with multiple branches, rules can stay clear if the domain is small, naming is clear, and tests cover input combinations.

Check:

- Do branches represent distinct concepts?
- Do multiple branches repeat the same decision?
- Do branch interactions cause state combinations to explode?
- Do tests cover boundaries and important combinations?
- Should rules be expressed via a policy/table, or kept as explicit conditionals?

Do not split a method purely to reduce its complexity score. When branches belong to one decision, one clearly named method can be more readable than many tiny ones.

### 7.2. Cognitive Complexity

Cognitive complexity estimates reading difficulty, typically accounting for nesting and control-flow breaks. Two methods with identical cyclomatic complexity can have different cognitive complexity.

Example:

~~~java
if (active) {
    if (verified) {
        if (hasBalance) {
            approve();
        }
    }
}
~~~

Deep nesting forces readers to track multiple conditions simultaneously. Guard clauses can help if they clarify flow:

~~~java
if (!active) return;
if (!verified) return;
if (!hasBalance) return;

approve();
~~~

Yet guard clauses are not always better. If they fragment business flow or skip required cleanup, inspect actual control flow carefully.

### 7.3. Nesting Depth and Branch Count

High nesting depth is a readability signal. High branch count is a signal of many states. Read both alongside:

- Variable and method names.
- Whether conditions sit at the same abstraction level.
- Repeated predicates.
- Impossible invalid states.
- Whether polymorphism or a state machine fits.

### 7.4. When High Complexity Is Reasonable

- Parsers and compilers.
- Protocol decoders.
- Finite state machines.
- Standards-driven validation matrices.
- Adapters handling multiple external variants.
- Rule engines backed by controlled decision tables.

In these cases, the goal may be clarifying structure, naming rules, building test tables, or generating tests from specs rather than forcing branch counts down.

## 8. Reading Coupling, Fan-In, and Fan-Out

### 8.1. High Fan-Out

A service calls many dependencies. Check:

- Do dependencies belong to the same use case?
- Does the service orchestrate, or leak implementation details?
- Is a subset of dependencies used by only one slice of responsibilities?
- Can an application service or domain policy be separated?
- Would splitting complicate transactions and error handling?

A composition root or orchestrator can legitimately have high fan-out.

### 8.2. High Fan-In

Many modules depend on one class/module. This can indicate:

- A stable, valuable abstraction.
- A widely reused utility.
- A central module turning into a change bottleneck.
- A public contract with many consumers needing migration.

Read change history and contract stability before concluding.

### 8.3. Afferent/Efferent Coupling

Afferent coupling typically reflects components depending on a module; efferent coupling reflects external dependencies used by a module. These metrics support evaluating stability and boundaries.

However, many incoming dependencies are not inherently bad. A stable domain contract may serve many consumers. A module with few dependencies can still own the wrong responsibilities.

### 8.4. Dependency Cycles

Cycles across modules hinder controlled change and build ordering. This is a stronger structural signal than LOC because it shows a dependency graph without clear direction.

Check cycles at the right granularity:

- Package cycles can exist even when build modules stay separate.
- Module cycles can impede builds and releases.
- Some frameworks wire graphs at runtime without forming compile-time cycles.
- Test dependencies must not be conflated with production dependencies.

## 9. Reading Duplication and Clone Detection

Clone detection tools identify similar blocks. Once detected, verify semantics.

### 9.1. Three Types of Duplication

- **Same-rule duplication:** two places enforce one policy; edits must stay synchronized.
- **Syntactic similarity with different semantics:** similar syntax yet different bounded contexts, effective times, or invariants.
- **Intentional duplication:** repeated adapters, serialization, or mappings keeping boundaries independent.

### 9.2. Example

Two modules both contain:

~~~java
if (status == ACTIVE && expiresAt.isBefore(today)) {
    // ...
}
~~~

They might share an eligibility rule. Yet if one module handles subscriptions and the other handles licenses under different contracts, check whether the concepts share semantics and ownership.

### 9.3. Verify Before Extracting

- Do both fragments share input semantics?
- Do outputs carry the same meaning?
- Do they change for the same reason?
- Do they share a business owner?
- If one side changes, must the other change?
- Would merging create unwanted dependencies?

Do not merge merely because a tool flags a clone. Nor keep duplication purely to dodge a dependency if both blocks truly encode one easily diverging rule.

## 10. Reading Churn, Co-Change, and Hotspots

### 10.1. Churn

Churn is typically computed from lines added, modified, and deleted. High churn in a file can reflect:

- A rapidly evolving feature.
- A module holding volatile rules.
- Generated or reformatted files.
- Renamed/moved files not tracked by the tool.
- Mixed responsibilities causing disparate requests to hit the same file.

Break churn down by change category and time window.

### 10.2. Co-Change

Co-change identifies files frequently appearing in the same commit or change set. It signals practical coupling during development.

If every tax-policy edit hits checkout, invoice, and reporting, rules may be scattered. Yet if every public API change updates producer, consumer, and contract tests, co-change may be a normal consequence of the contract.

### 10.3. Hotspots

One way to prioritize investigation combines change frequency with complexity or defect history.

There is no single hotspot formula. A team can use a matrix:

| Churn | Complexity/Risk | Prioritization |
| --- | --- | --- |
| High | High | Prioritize deep reading and verification |
| High | Low | Check feature churn, generated code, or formatting sweeps |
| Low | High | Evaluate latent risk and upcoming planned edits |
| Low | Low | Usually monitor; no need to refactor solely on metrics |

### 10.4. Do Not Use Author Counts to Judge Individuals

Ownership concentration can uncover modules relying on a narrow group's tribal knowledge. Never use it to rank developers or blame individuals. It reflects collaboration structure and knowledge risk, not personal capability.

## 11. Reading Coverage and Mutation Score

### 11.1. Coverage

Line and branch coverage indicate which code executed in a run. They do not directly measure assertion quality.

A test can traverse both branches without checking outputs. A low-coverage method may be a thin adapter covered by integration tests.

Read coverage with these questions:

- Do tests assert important behavior?
- Which edge branches carry high consequences?
- Do tests verify side effects or persisted data?
- Was coverage measured at unit, integration, or full-suite level?
- Do generated files or out-of-scope code skew the denominator?

### 11.2. Mutation Testing

Mutation testing introduces small deliberate faults into code—flipping conditions, operators, or values. When tests fail to catch them, mutants survive.

Mutation score depends on:

- Types of mutants generated.
- Whether mutants are reachable/triggerable.
- Whether tests include proper assertions.
- Whether the tool filters equivalent mutants.
- Scope and run configuration.

Mutation score helps spot weak test areas, though it does not prove the system is bug-free.

### 11.3. High Coverage With Weak Tests

Example:

~~~java
@Test
void calculatesDiscount() {
    calculator.calculate(order);
}
~~~

The test executes code without asserting the outcome. Coverage increases without protecting behavior.

A more meaningful assertion:

~~~java
@Test
void appliesDiscountForEligibleCustomer() {
    Money result = calculator.calculate(orderForEligibleCustomer());

    assertEquals(Money.vnd(90_000), result);
}
~~~

Add boundary, non-eligible, and rounding tests according to business requirements.

## 12. Reading Runtime Metrics and Profilers

A dashboard may show high latency on an endpoint. That does not prove a long method caused it.

Investigate in order:

1. Identify endpoint/use case and latency percentiles (p50, p95, p99).
2. Check request volume, payload sizes, and concurrency.
3. Use traces to separate app, database, and external dependency time.
4. Use profilers or flame graphs to locate CPU/allocation hot paths.
5. Check query counts, N+1 patterns, lock contention, retries, and timeouts.
6. Inspect related code paths and reproduce with appropriate tests.
7. Only then optimize algorithms, queries, caching, or structure.

A short method can hit the database 100 times. A long method can run a linear loop blazingly fast. LOC and latency have no direct relationship.

### 12.1. Distinguishing Performance From Maintainability

A refactoring may improve cohesion without reducing latency. A caching optimization may reduce latency while increasing complexity and state.

State your goal explicitly:

- Reduce latency?
- Reduce edit points?
- Reduce coupling?
- Improve testability?
- Reduce defects from copied rules?

Never cite one metric to claim improvement toward a different goal.

## 13. Diagnostic Example: Dashboard Flags InvoiceService as a Hotspot

Suppose tooling reports over 90 days:

| Metric | Hypothetical Value |
| --- | ---: |
| LOC | 780 |
| Method count | 31 |
| Maximum cyclomatic complexity | 22 |
| Fan-out | 14 |
| Change frequency | 27 commits |
| Co-change with tax module | 18 change sets |
| Co-change with PDF module | 13 change sets |
| Branch coverage | 52% |
| Related production defects | 4 |

These numbers warrant investigation, yet are not conclusive. Workflow:

### 13.1. Validate the Data

- Does the file contain generated sections?
- Do the 27 commits include merges or format-only sweeps?
- Did the tool count nested classes and test code?
- Did co-change account for renames?
- Did the defects genuinely originate in this class or merely carry broad tags?

### 13.2. Read Code by Responsibility Group

Classify methods:

- Invoice creation.
- Tax calculation.
- PDF rendering.
- Data persistence.
- Notification sending.
- Invoice adjustments.

If these groups have distinct owners and reasons to change, the Large Class hypothesis strengthens. If the class is merely an application orchestrator delegating to focused collaborators, high LOC and fan-out may match its role.

### 13.3. Read Tests and Callers

- Do tax tests require a PDF renderer?
- Do PDF tests have to initialize a database?
- Do consumers invoke internal methods or access fields?
- Does a single transaction boundary span multiple behaviors?
- Would splitting the class alter transaction or error semantics?

### 13.4. Check Counter-Evidence

PDF rendering and invoice creation might co-update legitimately because the invoice snapshot contract changed. That explains part of the co-change. If tax policy changes frequently and independently from PDF layout, those two groups may warrant separate boundaries.

### 13.5. State a Conclusion With Confidence Level

Example reasonable conclusion:

> "There is moderate evidence that `InvoiceService` concentrates multiple responsibilities: tax, persistence, and PDF method groups change for separate reasons; tax tests must instantiate the renderer. Try extracting the tax policy on a small branch and verify the invoice contract, transactions, and tests. There is not yet sufficient evidence to split out the entire PDF workflow."

This conclusion is far more actionable than "LOC is 780 so split the class."

## 14. Using Static Analysis Properly

Static analysis helps surface:

- High complexity.
- Dead code and unreachable branches.
- Duplicated blocks.
- Dependency cycles.
- Unsafe API usage.
- Nullability or type inconsistencies.
- Security rule violations.
- Coding convention and maintainability warnings.

### 14.1. Configure Rules With Purpose

A good rule defines:

- Rule name and metric definition.
- Applicable scope.
- Severity level.
- How warnings are handled.
- Exception process.
- Rule owner.
- How false positives are reviewed.

Do not enable hundreds of rules and treat warning count as a quality metric. If the team does not understand or act on warnings, the dashboard turns into noise.

### 14.2. Baselines and Quality Gates

Quality gates can:

- Block severe new errors.
- Block new dependency cycles.
- Block coverage drops below an agreed baseline on critical modules.
- Require review for methods with sharp complexity increases.
- Require justification for suppressions.

Avoid gating on an arbitrary single metric. Rigid thresholds incentivize meaningless method splitting, interface bloat, or convoluted workarounds to flatter dashboards.

### 14.3. Suppressions Must Carry Justification

When ignoring a warning, record:

- Why the metric does not reflect risk in this case.
- Which code slice is exempted.
- Who accepts the trade-off.
- When it should be revisited.

Never use suppressions to hide uninvestigated warnings.

### 14.4. Choose Tools Based on Questions to Answer

For a Java project, tools can be paired by role:

| Tool / Category | Metrics or Evidence | Appropriate Question |
| --- | --- | --- |
| SonarQube/SonarLint | Rule violations, complexity, duplication, maintainability warnings | Which code areas need review under configured rules? |
| PMD, Checkstyle, SpotBugs | Bug patterns, conventions, potential static bugs, and structure | Are there specific violations or static bugs to fix? |
| JaCoCo | Line/branch coverage | Which code inside scope did tests execute? |
| PIT | Mutation testing | Do tests catch deliberate faulty edits? |
| ArchUnit | Package/module dependency rules | Does dependency direction respect defined boundaries? |
| Git history | Churn, co-change, change frequency | Which files change together and for which request types? |
| JFR/JDK Mission Control, async-profiler, or APM | CPU, allocations, latency, traces, dependency calls | Where are time or resources actually spent? |

You do not need to install every tool. Pick tools from questions and decisions you need to support. For example, if suspecting Shotgun Surgery, Git history and reading representative edits help more than adding a profiler. If an endpoint is slow, traces/profilers matter more than LOC.

### 14.5. Example of Collecting Change History With Git

These commands illustrate inspecting changes in a file or module; substitute paths from your repository:

~~~bash
# Edits and added/deleted line counts for one file over 90 days
git log --since="90 days ago" --numstat -- path/to/InvoiceService.java

# Commits and modified files for a module in that period
git log --since="90 days ago" --date=short --format="%h %ad %s" --name-only -- path/to/invoice

# Check whether a file was renamed while reading history
git log --follow --name-status -- path/to/InvoiceService.java
~~~

These commands return raw data, not hotspot conclusions. Before aggregating churn/co-change, strip or tag merge commits, format-only changes, generated files, and renames; read representative commits to understand why changes happened. If scripts or dashboards compute them, document filters and time windows so future runs remain comparable.

### 14.6. A Reproducible Metric Record

A concise report should record at least:

~~~text
Scope: invoice module, production source only
Revision: <commit SHA>
Window: 90 days ending <date>
Tools: analyzer/version, coverage tool/version, Git version
Rules: complexity profile, generated-code exclusions
Signals: LOC, max complexity, fan-out, churn, co-change, branch coverage
Context: invoice orchestration, tax policy, PDF adapter
Hypothesis: tax calculation and document rendering may have separate owners
Evidence to inspect: callers, test setup, representative commits, transaction boundary
Decision: pending code review; no refactor approved by metrics alone
~~~

Recording revision and configuration prevents comparing runs with mismatched scopes. `Hypothesis` is something to verify; never state it as fact merely because a dashboard raised an alert.

## 15. From Signals to Decisions: Action Matrix

| Evidence | Tentative Conclusion | Appropriate Action |
| --- | --- | --- |
| High LOC, low churn, good tests, clear responsibility | Likely large yet stable code | Keep and monitor |
| High complexity, critical branches lack tests | Unprotected behavioral risk | Add characterization/branch tests first |
| High fan-out, dependencies share one use case | Likely legitimate orchestrator | Inspect contracts and transactions |
| High fan-out, dependencies span multiple change axes | Likely responsibility violation | Try Extract Class/Move Method |
| Syntactic clone, different domain semantics | Shared rule not proven | Keep separate; document semantics |
| High co-change due to API contract | Fan-out may be legitimate | Protect contract/versioning |
| High co-change due to copied rule | Possible Shotgun Surgery | Identify owner and Extract Policy |
| Low adapter coverage, strong contract tests | Boundary evidence may suffice | Review test types before adding unit tests |
| High coverage yet mutants survive | Assertions may be weak | Add tests distinguishing behavior |
| High latency, profiler highlights DB queries | Persistence bottleneck | Optimize queries/indexes/batching |
| High latency, CPU hot path in algorithm | Computational bottleneck | Optimize algorithm and re-measure |
| Static warning in generated code | Likely false positive | Tune scope or justified suppression |

Decisions can be refactoring, adding tests, fixing tooling, runtime optimization, monitoring, or keeping as-is. "Do not refactor" is also a valid conclusion when evidence does not show sufficient risk.

## 16. Building Baselines and Tracking Trends

A metric snapshot only shows state at one point in time. Trends show how quality evolves.

### 16.1. Baseline

Record:

- Measured commit/version.
- Tool versions and configurations.
- File/module scope.
- Excluded code categories.
- Measurement timestamp.
- Metric values and definitions.

Never compare two runs if tools or scopes changed without documenting it.

### 16.2. Trends

Observe:

- Is hotspot complexity rising or falling?
- Is churn concentrating in specific modules?
- Did defects decline after refactoring?
- Did flaky test rates improve?
- Did fan-out for a change category shrink?
- Did mutation score improve on critical logic?

Avoid overly short windows when data is sparse. A quiet week with few commits cannot prove a module is stable.

### 16.3. Peer Comparisons

Compare modules playing similar roles, such as:

- Controllers with controllers.
- Domain policies with domain policies.
- Adapters with adapters.
- Test fixtures with test fixtures.

Do not compare a generated parser with an application service and judge which is better from LOC alone.

### 16.4. Re-Measuring After Refactoring

Before editing, record baseline metrics and the improvement hypothesis. Afterward:

- Run the same tools/configurations.
- Use the same scope or explicitly note scope changes.
- Verify behavior and contracts.
- Re-measure relevant metrics.
- Record new side effects or trade-offs.
- Do not declare success if LOC fell while dependency cycles or test complexity rose.

## 17. Common Pitfalls When Using Metrics

1. **"One high measurement proves a code smell."** It only creates an investigation signal.
2. **"Low LOC is always good."** Short code can hide side effects or vague naming.
3. **"Low complexity means easy to maintain."** Dependencies and semantics can still be complex.
4. **"Every class over 500 lines must be split."** Code type, responsibilities, and history decide.
5. **"100% coverage means zero bugs."** Coverage does not evaluate assertions or specifications.
6. **"Mutation score is the probability of being bug-free."** It only reflects a specific set of mutants and tests.
7. **"High churn means developers write bad code."** Churn can reflect an actively growing feature or a migration.
8. **"High co-change is always Shotgun Surgery."** A contract change may legitimately require updating multiple consumers.
9. **"High fan-out is always bad coupling."** Composition roots and orchestrators have distinct roles.
10. **"High fan-in is always good."** Popular modules can become change bottlenecks.
11. **"One summary dashboard is enough."** You still need to read source code, callers, tests, and history.
12. **"Profilers tell you which class needs refactoring."** Profilers show runtime cost; you must still analyze code paths.
13. **"Red warnings must be fixed immediately."** Consider severity, impact, and false positives.
14. **"The stricter the quality gate, the better."** Noisy gates cause teams to ignore warnings.
15. **"Suppressing warnings is cheating."** Exceptions with rationale and expiration dates can be appropriate.
16. **"Metrics rising after refactoring means the refactor failed."** Measurement scope may have changed or new abstractions shifted numbers; evaluate against the goal.
17. **"Metrics dropping proves good design."** Logic may merely have moved or become harder to read.
18. **"Generated code must meet the same thresholds as handwritten code."** Generated code needs separate scope and criteria.
19. **"One commit equals one business change."** A commit may bundle multiple tasks or only formatting.
20. **"Author count accurately measures bus factor."** It is a signal of concentrated knowledge; verify actual ownership.
21. **"Zero warnings means zero smells."** Tools only detect patterns that have been defined.
22. **"Optimizing every hotspot is justified."** A low-risk hotspot may not justify refactoring cost.
23. **"Universal numbers apply to every language."** Tools and semantics differ.
24. **"Splitting methods always reduces complexity in a good way."** Fragmentation can make control flow harder to follow.
25. **"Measuring more metrics yields more accurate conclusions."** Unrelated metrics can add noise and false confidence.
26. **"Having numbers makes it objective."** Definitions, scopes, and interpretations still involve human choices.
27. **"A warning threshold is a target to optimize."** Metrics get gamed once they become the sole goal.
28. **"Not refactoring means doing nothing."** Planned monitoring and documenting why code stays as-is are valid engineering decisions.

## 18. Practice Exercises

### Scenario A — Long Yet Stable Class

A class has 700 lines, 18 methods, few edits in two years, and contract tests covering main flows.

Questions:

1. Which measurements are merely signals?
2. How many reasons to change must you inspect in the class?
3. Do any method groups belong to different owners?
4. What do defect history and callers reveal?
5. With what evidence can you conclude to keep it as-is?

### Scenario B — Short Method With Many Bugs

A 14-line method calls 5 dependencies, reads global config, and updates two database tables.

Questions:

1. Why does low LOC not prove the method is easy to maintain?
2. Which dependencies must be measured or read?
3. Which tests verify transactions and side effects?
4. Can policy be separated from orchestration?
5. What risks arise if you only apply Extract Method?

### Scenario C — High Co-Change

Three modules regularly change together in PRs related to event schemas.

Questions:

1. Could this be legitimate fan-out?
2. Which change categories should commits be classified into?
3. Is there a duplicated business rule or merely contract consumers?
4. Which versioning and compatibility tests are needed?
5. What evidence would actually confirm Shotgun Surgery?

### Scenario D — High Coverage, Low Mutation Score

A module has 96% line coverage yet a 42% mutation score.

Questions:

1. Which assertions might be missing?
2. Are surviving mutants genuinely equivalent?
3. Are tests traversing branches without distinguishing outcomes?
4. Which logic should be prioritized for testing by risk?
5. What should you not infer from these two numbers?

### Scenario E — Slow Runtime With Low Complexity

An endpoint has high p95 latency while the main method has complexity 3.

Questions:

1. Which traces, query counts, and profilers must you inspect?
2. Are there N+1 queries, network timeouts, or lock contention?
3. Is this a code smell or a performance issue?
4. Which metrics confirm improvement?
5. Should you split classes solely to reduce latency?

### Scenario F — Static Analysis Reports Many Warnings

A legacy module has 300 complexity/duplication warnings; a new module has 3 warnings.

Questions:

1. Should you block builds across the entire repository immediately?
2. How do baselines and ratchets help?
3. How should generated code and test fixtures be scoped?
4. Which warnings tied to hotspots/defects should be prioritized?
5. Who owns rules and suppressions?

### Capstone Exercise — Evidence Evaluation Dossier

Choose a hypothetical class or module and fill in:

| Item | Content to Record |
| --- | --- |
| Design question | Specific risk to investigate |
| Measurement scope | Files/modules, commit, environment |
| Tools and versions | Static analyzer, Git queries, test runner, profiler |
| Metrics | LOC, complexity, coupling, churn, coverage, runtime... |
| Metric definitions | How each tool computes that value |
| Baseline | Prior values and measurement timestamp |
| Context | Module role, language, business domain, history |
| Signals | What stands out |
| Hypothesis | Suspected code smell or risk |
| Supporting evidence | Code, callers, tests, history, traces |
| Counter-evidence | What could explain the numbers without refactoring |
| Confidence level | Low, medium, or high; state why |
| Decision | Refactor, test, tooling, optimize, monitor, or keep |
| Re-measurement targets | Which metrics and behaviors should change |
| Trade-off risks | Coupling, abstraction, transactions, performance |
| Stopping criteria | Conditions to close the diagnosis |

Conclude with one of four statuses:

- **DESIGN RISK CONFIRMED:** multiple independent pieces of evidence and fitting context.
- **SIGNAL TO MONITOR:** indicators exist, yet insufficient to justify changing code.
- **MEASUREMENTS EXPLAINED BY CONTEXT:** high/low metrics, yet role and evidence show no significant risk.
- **INSUFFICIENT EVIDENCE:** a follow-up measurement or check is needed.

State one piece of evidence that would make you change your conclusion. If you cannot state what would falsify your hypothesis, you may be turning metrics into dogma.

## Remember

**Metrics help narrow down where to investigate; they do not replace understanding responsibilities, semantics, and code history.** Know how metrics are defined, measure the right scope, and compare against baselines and peer components. Then combine source code, callers, tests, Git history, and runtime traces to gather both supporting evidence and counter-evidence. A high measurement may be reasonable for a component's role; a low measurement can still conceal misplaced coupling or responsibilities. Refactor only once the hypothesis is verified and expected benefits are clear. **Do not optimize dashboards; reduce the maintenance risk that measurements help you see.**

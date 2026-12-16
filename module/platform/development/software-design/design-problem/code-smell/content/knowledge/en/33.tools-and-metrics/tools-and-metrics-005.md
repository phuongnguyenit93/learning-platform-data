# Observing Dependencies, Cohesion, and Change Concentration

A maintenance team works on an order system with more than a thousand files. During review, everyone agrees `CheckoutService` "looks complex," yet each person proposes a different spot to fix. The static analysis dashboard flags many functions with high complexity; the coverage report shows most modules already have tests. The team does not know where to start.

When cross-referencing Git history, they discover a cluster of files in checkout that simultaneously have high complexity, frequently change together, and have caused multiple regressions. A few other files have many lines yet remain nearly stable, rarely buggy, and rarely touched. To pinpoint where to investigate, the team must simultaneously observe **dependency coupling**, **internal module cohesion**, and **where changes concentrate over time**. Hotspots are not necessarily the longest files; they are usually where structural and historical signals jointly indicate risk.

Analysis tools and metrics help narrow down the investigation area. They do not automatically identify code smells, do not fully know business meaning, and cannot replace decisions made by people who understand the system. Exceeding a complexity threshold is **a signal to read code**; a duplicated line is **a clue to compare semantics**; high coverage is **information about test execution**, not a certificate of correct behavior.

This lesson belongs to the **Tools and Metrics** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to recognize **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, uncover risks in responsibility and maintainability, and verify with context, tests, and metrics before choosing a refactoring. This lesson focuses on **observing dependencies, cohesion, and change concentration**, using dependency metrics, cohesion signals, and Git history to locate areas worth investigating and verifying them with code, tests, and business context.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish metrics, tool findings, code smells, and refactoring decisions.
2. Select appropriate tool categories: static analysis, duplication detection, dependency analysis, Git history, test analysis, and runtime profiling.
3. Read metrics such as cyclomatic complexity, cognitive complexity, LOC, duplication, churn, co-change, fan-in/fan-out, cohesion, and test coverage.
4. Combine multiple signals to identify hotspots instead of ranking by a single number.
5. Use baselines, trends, and module scope to avoid applying thresholds mechanically.
6. Verify a finding using callers, domain context, tests, production evidence, and business owners.
7. Turn measurement findings into a small refactoring backed by a hypothesis, tests, and post-change evaluation criteria.

## 1. What Can Tools Measure, and What Can They Not?

An analysis tool typically sees only one slice of the system:

- **Static analyzer** reads source, AST, type information, or rule sets to flag suspicious structures.
- **Duplication detector** finds similar code fragments by tokens or syntax structure.
- **Dependency analyzer** builds import/call/package graphs to spot coupling, cycles, and dependency direction.
- **Git analytics** aggregates file edits, authors, commits, co-change, and churn.
- **Test tooling** reports which tests execute which code, and which mutations are caught or survive.
- **Runtime profiler/observability** shows how code executes under real load.

Different tools answer different questions. No single metric can confirm every smell.

| Data Source | Can Help Detect | Does Not Prove on Its Own |
| --- | --- | --- |
| Static analysis | Long functions, high branching, unreachable code, rule violations | Whether a method owns the wrong business responsibility |
| Duplication detector | Syntactically/token-similar code | Whether two blocks share semantics and should share an abstraction |
| Dependency graph | Coupling, cycles, fan-in/fan-out | Whether a dependency is bad in every context |
| Git history | Hotspots, churn, co-change | That a frequently changed file has bad design |
| Coverage | Code executed during tests | Whether assertions check the right outcomes |
| Mutation testing | Whether tests detect certain hypothetical edits | That the system has zero bugs |
| Profiler/trace | Hot paths, latency, and wait time | That hot code needs structural refactoring |
| Incident/defect data | Areas tied to real failures | Which code smell is the root cause |

**Metrics are signals, not verdicts.** A finding deserves priority when supported by evidence from multiple sources and tied to a real problem.

## 2. What Are Change Concentration and Hotspots?

A **hotspot** is an area of code with notable risk or maintenance cost. You can view hotspots across five dimensions:

1. **Complexity**: hard to follow, many branches, or extensive state.
2. **Cohesion**: whether methods/fields in a module serve a single responsibility or bundle multiple reasons to change.
3. **Dependency**: how many components a module depends on, and whether cycles or overly wide contracts exist.
4. **Change concentration**: whether edits cluster in certain files and which files tend to change together.
5. **Impact/evidence**: critical callers, bugs, incidents, rollbacks, hard-to-write tests, or recurring errors.

A high-complexity file that is stable, cohesive, and low-impact may not need immediate priority. A moderate-complexity module with low cohesion, broad dependencies, and constant co-change alongside its consumers may warrant earlier investigation.

### 2.1. Illustrative Hotspot Map

| Component | Complexity | Cohesion | Dependency | Churn/Co-Change | Recent Defects |
| --- | ---: | ---: | ---: | ---: | ---: |
| `CheckoutService` | High | Low | High fan-out | High | Many |
| `DateFormatter` | Low | High | High fan-in | High, low co-change | Few |
| `LegacyReportBuilder` | High | Medium | Low | Low | Few |
| `TaxPolicy` | Medium | High | High fan-in | Medium | Calculation bugs |
| `InvoicePresenter` | Low | Medium | Co-change with TaxPolicy | Low | Wrong displayed total |

This is hypothetical data. There is no universal ranking formula for every project. The table shows why **complexity, cohesion, dependencies, change concentration, and defects** must be combined.

### 2.2. Hotspots Are Not Synonymous With Code Smells

A hotspot is where to investigate first. A code smell is a design symptom needing verification. For example:

- A generated file with thousands of lines should not be refactored manually.
- An adapter with many branches because it maps multiple vendors may hold a legitimate responsibility.
- A tax function with many branches due to complex statutory rules; check whether branches can be expressed as clear policies.
- A low-churn module that serves as the entry point to a critical payment flow; high impact still makes it worth checking.

## 3. Tool Categories Worth Knowing

You do not need to install every tool. Choose based on the questions you need to answer and the repository's ecosystem.

| Category | Example Tools | Used For |
| --- | --- | --- |
| Static analysis / lint | ESLint, typescript-eslint, SonarQube, compiler diagnostics | Complexity, rule violations, dead code, maintainability findings |
| Duplication | jscpd, Sonar duplication analysis | Finding similar code blocks |
| Dependency architecture | dependency-cruiser, Nx module boundaries, Madge | Dependency graphs, cycles, import boundaries |
| Git history | git log, Code Maat, git-of-theseus | Churn, co-change, ownership, and hotspots |
| Coverage | Vitest coverage, Jest coverage, Istanbul/nyc | Statement/branch/function coverage |
| Mutation testing | Stryker Mutator | Evaluating whether tests catch faulty mutations |
| Runtime profiling | Node.js profiler, Chrome DevTools, clinic.js | CPU profiles, memory, and event-loop behavior |
| Observability | OpenTelemetry, tracing/metrics backends | Latency, error rates, dependency timing |

Tool names are examples only. Before adopting one, check the project's languages, build system, CI, licenses, integration fit, and operational cost.

### 3.1. Start With Existing Tools

A practical workflow can start with:

- The compiler and linter already run by CI.
- Coverage reports from the existing test suite.
- Git history over a representative time window.
- Search/import graphs for the modules under investigation.
- Existing incident or defect lists.

Add a new tool only when it answers an unanswered question. A complex dashboard does not automatically improve design.

## 4. Complexity: Cyclomatic and Cognitive Complexity

### 4.1. Cyclomatic Complexity

**Cyclomatic Complexity** estimates the number of linearly independent paths in control flow. A simple interpretation starts at 1 and adds decision points such as `if`, `case`, loops, and certain conditional operators depending on tool rules.

Example:

~~~typescript
function calculateFee(
  amount: number,
  isMember: boolean,
  region: "NORTH" | "SOUTH"
): number {
  let fee = 0;
  if (amount > 1_000_000) {
    fee = 0;
  } else {
    fee = 20_000;
  }
  if (isMember) {
    fee -= 5_000;
  }
  if (region === "SOUTH") {
    fee += 3_000;
  }
  return fee;
}
~~~

The function has multiple independent decision points. Cyclomatic Complexity helps estimate branches to keep in mind when testing, yet **does not directly measure domain comprehension difficulty**. A 15-case `switch` with simple cases can be easier to follow than three nested stateful conditions.

### 4.2. Cognitive Complexity

**Cognitive Complexity** aims to reflect how difficult code is for a reader to follow, typically increasing with nested control flow, breaks in linear flow, or complex conditional structures. Exact rules depend on the analyzer.

Compare:

~~~typescript
function canIssueA(invoice: Invoice, user: User): boolean {
  if (invoice.status === "DRAFT") {
    if (user.active) {
      if (user.permissions.includes("INVOICE_ISSUE")) {
        return invoice.totalVnd >= 0;
      }
    }
  }
  return false;
}
~~~

and:

~~~typescript
function canIssueB(invoice: Invoice, user: User): boolean {
  if (invoice.status !== "DRAFT") return false;
  if (!user.active) return false;
  if (!user.permissions.includes("INVOICE_ISSUE")) return false;
  return invoice.totalVnd >= 0;
}
~~~

Both functions may share equivalent logic while differing in nesting structure. Guard clauses make the reading flow more linear. Still, lowering Cognitive Complexity is not automatically right; verify **identical behavior, validation order, and error semantics**.

### 4.3. Read Metrics at the Right Level

Do not look solely at repository-wide average complexity. Inspect:

- Complexity by method/function.
- Complexity by class/module.
- Top findings affecting critical business flows.
- Trends across builds.
- Complexity combined with churn and defects.

A repository with a low average score can still hide a severe hotspot masked by thousands of trivial files.

## 5. LOC, Class Size, and Responsibility Count

**Lines of Code (LOC)** is commonly used to spot large files/classes, yet LOC only measures text size.

A long class might contain:

- Many small methods, each with a clear responsibility.
- A rarely changed mapping table or generated code block.
- Multiple reasons to change and unrelated dependencies.

Therefore, combine signals:

| Signal | May Suggest | Needs Verification |
| --- | --- | --- |
| High LOC | Large Class or overly broad module | Are there multiple reasons to change? |
| High method count | Many behaviors in one class | Are the methods cohesive? |
| High field count | Extensive state/knowledge | Do fields share a lifecycle? |
| High dependency count | Broad coupling | Can ports/adapters be separated? |
| High public method count | Wide API surface | How many contracts do consumers actually need? |
| Long method | Long Method | Are there distinct meaningful steps? |

### 5.1. Example of a Large Class That Is Not Necessarily Bad

A generated API client has 300 methods corresponding to endpoints. If auto-generated, free of domain policy, and clearly owned, it should not be hand-refactored just because method count is high.

A 120-line class that checks permissions, calculates charges, writes to the DB, sends emails, and builds reports can be far more concerning. **The number of responsibilities matters more than raw size.**

## 6. Duplication Detection: Similar Syntax Does Not Guarantee Same Rule

Duplication detectors find similar code using:

- Token sequences.
- ASTs or syntactic structures.
- Block similarity.
- Similarity after normalizing variable/literal names.

Example of two functions:

~~~typescript
function taxForInvoice(amount: number): number {
  return Math.round(amount * 0.1);
}

function taxForCreditNote(amount: number): number {
  return Math.round(amount * 0.1);
}
~~~

Both blocks look identical. Yet before extracting, ask:

- Do invoices and credit notes share the same tax policy?
- Does rounding have the same semantics?
- Do both operations share the same owner and lifecycle?
- When one policy changes, must both change together?

If they share a contract, extract a shared policy. If semantics differ despite matching current code, keep them separate or use an abstraction whose naming reflects the distinction.

### 6.1. False Positive Example

~~~typescript
function normalizeEmail(value: string): string {
  return value.trim().toLowerCase();
}

function normalizeCouponCode(value: string): string {
  return value.trim().toLowerCase();
}
~~~

The code is identical, yet emails and coupons may evolve different case-sensitivity rules in the future. When domain owners and contracts are independent, a bit of duplication can be a sound choice to preserve independent changeability.

### 6.2. Treat Duplication Findings as an Investigation List

For each duplicate cluster:

1. Read both fragments in caller context.
2. Compare inputs, outputs, exceptions, and side effects.
3. Check change history for co-change.
4. Identify owners and reasons to change.
5. Extract only when semantics are genuinely shared.

**Do not batch-refactor every finding from a duplication detector.**

## 7. Git Churn and Change Coupling

A frequently modified file may be a hotspot. Two files frequently modified together may share a hidden decision or be tightly coupled.

### 7.1. Churn

**Churn** measures the volume of change to a file over a period, counted via commits, edits, or lines added/deleted. Exact measurement varies by tool.

High churn can occur because:

- A module is under active feature development.
- A file acts as an integration point.
- Multiple business changes funnel into one class.
- Generated code or formatting produces large diffs.
- A file suffers repeated bugs/regressions.

Churn is a signal, not a verdict. Exclude generated files, vendored code, lockfiles, and bulk formatting commits.

### 7.2. Change Coupling / Co-Change

Two files exhibit **co-change** when they routinely appear in the same commit/PR. High co-change can suggest:

- A rule is dispersed across files.
- Two modules depend on each other through an unclear contract.
- A legitimate change request spans multiple boundaries.
- PRs habitually bundle unrelated tasks.

For instance, if every `TaxPolicy` edit forces editing `InvoicePresenter` to recalculate tax, that signal warrants investigation. However, updating both request and response DTOs whenever an API schema changes can be completely legitimate.

### 7.3. Read History by Requirement, Not Only by Commit

Select a set of issues/PRs of the same kind, such as:

- Adding a payment provider.
- Changing an invoice status.
- Adding a subscription plan.
- Adjusting a tax rule.

Then build a matrix:

| Requirement | Billing Service | Tax Policy | Invoice Presenter | Report | Tests |
| --- | --- | --- | --- | --- | --- |
| Change rate | Edited | Edited | Edited | Edited | Edited |
| Add category | Edited | Edited | Maybe | Maybe | Edited |
| Rename label | No | No | Edited | No | Edited |

If changing a rate always forces consumers to update their own formulas, rule duplication may exist. If adding a field to a report touches multiple files, that alone does not prove a smell.

## 8. Dependency Metrics: Fan-In, Fan-Out, and Cycles

### 8.1. Fan-In

**Fan-in** is the number of components depending on a module/class/function. High fan-in can indicate a central API or shared dependency.

Risks arise when:

- The API changes frequently.
- Consumers depend on internal details.
- Incompatible behavior affects many flows.
- Ownership or versioning is unclear.

High fan-in can also be desirable for a stable interface.

### 8.2. Fan-Out

**Fan-out** is the number of dependencies used by a module/class. High fan-out can make unit testing and changes harder because the module knows too many collaborators.

Check:

- Are some dependencies unused by most methods?
- Is one class orchestrating multiple domains?
- Can smaller ports be defined per use case?
- Are dependencies pointing in the wrong direction?

### 8.3. Circular Dependencies

Cycles between modules can obscure builds, tests, migrations, and ownership. However, inspect cycles at the **module/package** level, not just type-only imports erased by the compiler.

~~~mermaid
flowchart LR
  A["Order"] --> B["Billing"]
  B --> C["Notification"]
  C --> A
~~~

Example cycle: Order → Billing → Notification → Order. You may need events/ports or an orchestration layer with clear ownership. Avoid breaking cycles by dumping every interface into an unowned `common` package.

### 8.4. Cohesion: LCOM and Responsibility-Based Cohesion

**Cohesion** describes how closely the elements inside a module/class serve a single purpose. A cohesive class typically has methods collaborating on the same group of state or fulfilling one clearly nameable responsibility. Low cohesion appears when a class holds nearly independent method groups, each touching different fields and changing for different reasons.

Tools report metrics such as:

- **LCOM (Lack of Cohesion of Methods)**: a family of metrics estimating how little methods share fields/relationships. Multiple LCOM variants exist with differing formulas and polarity; read the exact definition for your tool.
- **TCC (Tight Class Cohesion)**: in some definitions, measures the proportion of method pairs directly connected via shared fields. High TCC can indicate methods tied to the same state, though it does not prove the class owns the right business responsibility.
- **Dependency-based module cohesion**: examines whether internal elements connect to deliver one capability or split into loosely related clusters.

For example, a `BillingManager` has `calculateTax`, `createInvoice`, `sendReminder`, and `buildRevenueReport`. If tax methods use `TaxRule`, invoice methods use `InvoiceRepository`, reminder methods use `Mailer`, and report methods use `ReportQuery`, disjoint field/dependency clusters suggest multiple responsibilities. Before splitting, read the workflow: an application service can coordinate multiple collaborators while serving one cohesive use case.

| Cohesion Signal | May Suggest | Needs Verification |
| --- | --- | --- |
| High LCOM per tool definition | Many methods do not share state | Do methods belong to multiple responsibilities, or are they pure functions? |
| Low TCC | Few direct links between methods | Should the module be split, or does the class simply expose functional APIs? |
| Multiple disjoint field/dependency clusters | One class contains several internal groups | Does each group have a distinct owner/reason to change? |
| Low cohesion plus clustered co-change | Method groups change for different requests | Can they be split by capability without breaking transactions/workflows? |

**Do not compare LCOM across tools as the same unit** if they use different variants. Cohesion metrics can flag a class worth reading, but cannot replace identifying responsibilities, invariants, and lifecycles.

### 8.5. Pairing Cohesion With Coupling

Cohesion and coupling should be read together:

- **High cohesion, reasonable coupling**: module has a clear responsibility and depends only on necessary contracts.
- **Low cohesion, high coupling**: strong candidate for investigation because the class/module both mixes concerns and knows too many collaborators.
- **High cohesion, high fan-in**: may be a stable capability used widely; high fan-in is not automatically a problem.
- **Low cohesion, low fan-in**: may be a rarely used module or legacy code; priority depends on impact and defect history.

Do not maximize cohesion by splitting every method into its own class. Overly tiny abstractions increase coupling and navigation cost.

## 9. Test Metrics: Coverage and Mutation Score

### 9.1. What Does Coverage Measure?

Coverage comes in several forms:

- **Statement coverage**: proportion of statements executed.
- **Branch coverage**: proportion of control-flow branches executed.
- **Function coverage**: proportion of functions invoked.
- **Line coverage**: proportion of lines executed.

Example function:

~~~typescript
function discount(amount: number, isMember: boolean): number {
  if (isMember) return amount * 0.9;
  return amount;
}
~~~

A test calling only `isMember = true` can produce high statement coverage while missing the false branch. Branch coverage helps expose this gap.

### 9.2. Coverage Does Not Prove Meaningful Assertions

~~~typescript
it("calls discount", () => {
  discount(100, true);
  expect(true).toBe(true);
});
~~~

The test executes the code without verifying the output. Coverage rises while behavioral protection does not.

### 9.3. Mutation Testing

Mutation testing introduces deliberate small source edits, such as:

- Changing `>` to `>=`.
- Changing `&&` to `||`.
- Altering a return value.
- Removing a validation check.
- Changing a constant or branch.

If tests still pass, that mutant **survived**; the test suite failed to catch a corresponding fault. Mutation score signals test strength, though mutation tools can generate equivalent mutants or mutations irrelevant to the contract.

### 9.4. Example

~~~typescript
function canRefund(amountVnd: number, captured: boolean): boolean {
  return captured && amountVnd > 0;
}
~~~

If a mutant changes `amountVnd > 0` to `amountVnd >= 0` and tests still pass, add a test for amount `0`. That is a meaningful boundary case when the contract requires refunds to exceed 0.

### 9.5. Do Not Demand Absolute Coverage Targets

A coverage threshold can serve as a guardrail, yet:

- Not every line carries equal risk.
- Generated code and thin adapters may need different strategies.
- Hard-to-write tests may indicate coupling, or simply a complex environment.
- High coverage does not replace contracts, integration tests, or production monitoring.

Prioritize tests for **critical logic, risky branches, and past regressions**.

## 10. Runtime Profiling: Finding Hot Code, Not Bad Code

Profilers and tracing pinpoint where resources are consumed:

- CPU time.
- Memory allocation/retention.
- Event-loop delay.
- Database query latency.
- External dependency latency.
- Request error rates and tail latency.

A function appearing prominently in a CPU profile may be a performance hotspot, not necessarily a code smell. If time is mostly spent waiting on network/DB, refactoring the method may not improve latency.

### 10.1. Distinguishing CPU Time From Wall-Clock Time

Example request taking 900 ms:

| Component | Time |
| --- | ---: |
| CPU processing | 40 ms |
| DB wait | 500 ms |
| External payment provider | 300 ms |
| Queue/scheduling/other | 60 ms |

Optimizing a method taking 15 ms of CPU cannot resolve the 800 ms spent waiting. Trace by spans and pinpoint the bottleneck first.

### 10.2. Performance Hotspots vs. Maintainability Hotspots

| Hotspot Type | Evidence | Goal |
| --- | --- | --- |
| Performance hotspot | High CPU/memory/latency | Runtime optimization |
| Maintainability hotspot | High complexity, churn, defects, and review pain | Structural refactoring |
| Reliability hotspot | Incidents, retries, timeouts, and error rates | Improve reliability |
| Security hotspot | Boundaries, authorization, and data exposure | Fix controls/security design |

One code area can fall into multiple categories, but state the goal explicitly. Never use structural refactoring to claim you fixed an unmeasured bottleneck.

## 11. Mapping Metrics to Specific Code Smells

| Code Smell | Tool/Metric Signals | Evidence to Read |
| --- | --- | --- |
| **Long Method** | LOC/function, Cognitive Complexity, branch count | Do sections have distinct purposes/abstractions? |
| **Large Class** | LOC/class, method/field count, dependency count, LCOM/TCC or dependency-based cohesion | Are there multiple reasons to change and responsibility groups? |
| **Duplicate Code** | Duplication percentage, repeated blocks | Are semantics, owners, and change history identical? |
| **Feature Envy** | Accesses to many fields/methods of another object, dependency patterns | Which object/module truly owns the decision? |
| **Shotgun Surgery** | Churn/co-change, number of files edited per change request | Are multiple edit points copies of one dispersed rule? |

Some tools offer rules approximating smells, yet **Feature Envy and Shotgun Surgery usually require context/history** that static analyzers cannot fully infer.

### 11.1. Long Method

Do not just pick the longest function. Look for functions that simultaneously:

- Have high complexity.
- Are edited often.
- Have frequent bugs or hard tests.
- Contain blocks describable with distinct business names.

An 80-line linear algorithm can be easy to read; a 25-line function with 6 nested conditions can be much harder.

### 11.2. Large Class

Combine LOC, dependency count, co-change, and ownership. If a class changes for invoice formatting, authorization, and payment retries, multiple responsibilities likely exist. If a class is large because it holds a stable data table/enum, splitting may be unnecessary.

### 11.3. Duplicate Code

Use detectors to find candidates, then compare behavior. Syntactically similar blocks can belong to distinct policies; syntactically different blocks can still repeat the same business decision.

### 11.4. Feature Envy

Static analysis can flag a method accessing many fields of a collaborator. Check whether the method:

- Reads data and makes decisions on behalf of that object.
- Merely forwards or maps data at a boundary.
- Enforces policy belonging to another aggregate.

Do not move methods mechanically if the method is legitimately an application service or adapter.

### 11.5. Shotgun Surgery

Use Git history and issues/PRs to spot changes to a single rule rippling across many files. Verify whether each file duplicates logic or is a boundary requiring updates. Diff file count alone is insufficient to conclude.

## 12. Practical Example: Choosing a Hotspot From Multiple Sources

Suppose a team has these findings:

| Finding | Static Analysis | Git History | Tests/Defects | Context |
| --- | --- | --- | --- | --- |
| `CheckoutService.calculateTotal` | High complexity | High churn | Recurring rounding bugs | Multiple policies in one method |
| `DateFormatter.format` | Low complexity | High churn | No defects | New locales added |
| `InvoicePresenter.render` | Moderate LOC | Co-change with TaxPolicy | Wrong displayed total | May be recalculating tax |
| `LegacyReportBuilder` | Very high LOC | Low churn | No recent defects | Generated/template mapping |

### 12.1. Selecting Where to Investigate

`CheckoutService.calculateTotal` and `InvoicePresenter.render` are two strong candidates to inspect together:

- One has high complexity and churn.
- One co-changes with `TaxPolicy` and previously displayed wrong totals.
- Both may be independently deciding money calculations.

There is no need to start with `LegacyReportBuilder` merely because it is longest.

### 12.2. Forming a Hypothesis

> Hypothesis: Tax and rounding rules are split between checkout and presenter. When policy changes, both must be edited; the presenter may be recalculating from non-snapshot data.

This hypothesis may be true or false. Read the code, callers, contracts, and invoice data to verify.

### 12.3. Verifying With Tests and History

- Find PRs changing tax rates and see which files changed together.
- Compare formulas between checkout and presenter.
- Construct edge-case inputs that produce diverging outputs.
- Check whether invoices persist tax amount/rate/policy version.
- Inspect whether the presenter reads a snapshot or invokes live policy.
- Write contract-protecting tests before changing structure.

If confirmed that the same rule was copied, extract `TaxPolicy`/`PriceSnapshot`. If the presenter should display stored values, switch it to reading the snapshot rather than recalculating.

## 13. Using Thresholds and Baselines Cautiously

Tools allow configuring thresholds, for example:

- Functions exceeding a Cognitive Complexity limit.
- Files exceeding a duplication percentage.
- Classes exceeding LOC or dependency counts.
- Branch coverage dropping below baseline.
- Modules introducing new cycles.

Thresholds only help when tailored to the language, framework, scale, and repository history.

### 13.1. Baseline First, Rather Than Repo-Wide Enforcement Immediately

If a legacy repository has hundreds of findings:

1. Record a baseline at a specific commit/version.
2. Prevent old findings from growing in new code.
3. Prioritize fixing hotspots with high defects/churn/impact.
4. Lower the baseline in targeted waves.
5. Periodically review rules/thresholds as architecture evolves.

A quality gate can enforce a **do not make it worse** rule first, then chip away at legacy debt. That prevents the team from refactoring en masse just to turn the pipeline green.

### 13.2. Trends Matter More Than Snapshots

A file with complexity 18 tells you little unless you know:

- Was it previously 30 or 5?
- Is it trending upward?
- Were corresponding tests added?
- Did defects drop after refactoring?
- Did the module add a new capability that legitimately increased complexity?

Track trends across releases to see whether design is improving or degrading.

### 13.3. Thresholds Are Not Universal Quality Standards

Do not declare that every method must stay under 10 branches, every class under 200 lines, or coverage at 100%. Thresholds can serve as internal warnings, provided they have **rationale, owned exceptions, and periodic reviews**.

## 14. Example Commands and Reading Output

The following commands are examples only for a TypeScript/JavaScript repository. Run only tools matching your project's actual package manager and scripts; do not copy commands verbatim if your project uses a different setup.

### 14.1. ESLint

~~~bash
npx eslint src --format stylish
~~~

Used to locate rule violations, complexity rules if enabled, unused code, and suspicious patterns. ESLint does not detect every smell automatically; rule sets must be configured and reviewed.

### 14.2. jscpd

~~~bash
npx jscpd src --min-lines 8 --min-tokens 60
~~~

Finds blocks meeting configured similarity. Check for false positives from generated code, fixtures, schemas, or code templates before creating refactoring tasks.

### 14.3. dependency-cruiser

~~~bash
npx depcruise src --output-type err
~~~

Requires a `dependency-cruiser` config file in the project. Detects cycles or violations of declared architecture rules; without config, the tool does not know intended boundaries.

### 14.4. Coverage

~~~bash
npx vitest run --coverage
~~~

Runs according to the repository's Vitest and coverage provider configuration. Read branch coverage and critical files, not only overall percentages.

### 14.5. Mutation Testing

~~~bash
npx stryker run
~~~

Runs per existing Stryker configuration. Mutation testing can be slow; start on a single critical module/hotspot rather than the whole repo when cost is high.

### 14.6. Basic Git Churn

~~~bash
git log --since="90 days ago" --name-only --pretty=format: -- src
~~~

Lists files appearing in the past 90 days of history. It does not compute exact churn, strip all noise, or separate formatting commits from business changes. Scripts or Git analytics tools can aggregate by file/PR.

### 14.7. Do Not Read Output as a To-Do List

For each finding:

- Open the source and callers.
- Check rule/tool version and config.
- Check generated/test/fixture files.
- Compare with baseline.
- Look for defect or change-coupling evidence.
- Record a decision: refactor, monitor, accept, or false positive.

## 15. Prioritizing Work: Impact × Evidence × Effort

When multiple hotspots exist, the team needs transparent prioritization. A qualitative table can help:

| Factor | Low | Medium | High |
| --- | --- | --- | --- |
| Impact | Internal, few callers | One business flow | Payment, identity, critical data |
| Evidence | One tool finding | Multiple metrics agree | Findings + real defects/incidents |
| Change frequency | Rare | Occasional | Frequent |
| Change risk | Easy rollback | Has consumers | Hard-to-recover data/contracts |
| Effort | Small | Moderate | Large/hard to decouple |

There is no need to sum into a fake precision score when data is noisy. Use the table to explain why the team picks one hotspot first. A small refactoring in a high-risk area can outweigh a large cleanup lacking evidence.

### 15.1. Separate Priority From Confidence

A high-impact issue with weak evidence may need **investigation first**, not immediate refactoring. A medium-impact issue with recurring defects and reproducing tests may be ready to fix.

Record separately:

- **Priority**: if true, how severe is the consequence?
- **Confidence**: how strong is the evidence for the hypothesis?
- **Effort**: how easily can the change be implemented and rolled back?

## 16. Choosing a Refactoring After Verification

| Verified Finding | Potentially Suitable Technique | Evidence to Preserve |
| --- | --- | --- |
| Method has clear multi-step business stages | Extract Method / Decompose Conditional | Old outputs and branches |
| Class has independent responsibility groups | Extract Class / Move Method | Each owner's contract |
| Two clones share identical semantics | Extract Function / Pull Up Method | Tests for both callers |
| Method heavily uses another object's data | Move Method or domain service | Invariants and dependency direction |
| One rule edited in many places | Encapsulate Policy / Move Method / Extract Module | Change-impact tests |
| Modules form a dependency cycle | Introduce Port/Adapter, dependency inversion | Architecture fitness tests |
| Tests miss small faults | Add behavior/contract/property tests | Mutation and regression evidence |

Do not choose a refactoring just because a metric drops. Extract Class can shrink the old class's LOC while introducing new coupling. Strategy can eliminate a `switch` while adding unnecessary abstraction. Every refactoring must state **the problem, goal, behavior to preserve, and how to re-measure**.

## 17. Pitfalls When Using Tools and Metrics

### Pitfall A — Optimizing for Scores

Splitting a method into many one-line functions just to cut complexity can make code harder to follow. Optimize for comprehension and clear responsibilities, not numbers.

### Pitfall B — Refactoring the Longest File

LOC does not measure risk. Generated code or declarative data can be long yet stable.

### Pitfall C — Extracting Every Duplication

Similar code does not imply shared semantics or ownership. Wrong extraction creates coupling and makes independent change harder.

### Pitfall D — Treating Coverage as Correctness

Coverage does not check whether assertions are meaningful. Add expected behavior, branch tests, and mutation evidence on hotspots.

### Pitfall E — Using Co-Change Without Reading PRs

A commit might contain formatting, renames, or bundled unrelated tasks. Inspect change requests and why files changed together.

### Pitfall F — Ignoring Generated/Vendor Code

Tools can emit floods of findings outside team-owned source. Configure explicit exclusions, without hiding files merely to flatter dashboards.

### Pitfall G — Same Thresholds for Every Module

Parsers, controllers, and domain policies have different characteristics. Thresholds should be contextual guardrails, not absolute laws.

### Pitfall H — Measuring Only Static Code, Ignoring Runtime

A low-complexity module can still be a DB or network bottleneck. Use profilers/traces when performance is the goal.

### Pitfall I — Measuring Only Runtime, Ignoring Maintainability

Fast code can still be brittle and constantly cause bugs. Performance profiles do not replace Git history and design review.

### Pitfall J — Running Mutation Testing Repo-Wide Too Soon

Mutation testing takes time. Start with risky hotspots and stable test suites, then expand.

### Pitfall K — Collapsing Metrics Into a Mystery Score

An opaque risk score that cannot explain why a module ranked high sparks debate. Keep dimensions separate and cite evidence.

### Pitfall L — Substituting Tool Findings for Domain Owners

Static analyzers do not know tax policies, permissions, or external contracts. Confirm semantics with business owners.

### Pitfall M — Lacking a Baseline

A fresh scan can produce hundreds of findings. Track trends and separate legacy debt from new regressions.

### Pitfall N — Overlooking False Negatives

Zero tool warnings does not mean zero smells. Feature Envy, Shotgun Surgery, and ownership issues often require reading context/history.

### Pitfall O — Failing to Re-Measure After Refactoring

Without comparing tests, churn, complexity, or defects after editing, the team cannot tell whether the refactoring resolved the hypothesis or merely moved code around.

## 18. Practice Reading Dashboards and Selecting Hotspots

For each scenario, state **(1) notable metrics, (2) missing evidence, (3) smell hypothesis, (4) tests/inspections needed, (5) next decision**.

### Scenario A — High Method Complexity With Zero Churn

A parser has high Cognitive Complexity, yet rarely changed in two years, has solid branch tests, and has zero incidents.

**Hint:** Put on a watchlist. Verify whether the parser is understandable and has a stable contract; no need to refactor solely for exceeding a threshold.

### Scenario B — Moderate Complexity, High Churn and Defects

A fee function has only 12 branches, yet changes frequently with recurring rounding bugs and many callers.

**Hint:** Prioritize investigation. Inspect policy duplication, callers, boundary test cases, and change request history.

### Scenario C — Duplication Detector Flags Two Similar Blocks

One block sits in Billing, the other in Analytics; same formula, yet one uses half-up rounding and the other uses half-even.

**Hint:** Do not extract immediately. Semantics differ; verify owners and contracts. You may share only primitives while keeping policies separate.

### Scenario D — 95% Coverage Yet Bugs Still Slip Through

A critical branch lacks access-control assertions; tests only assert that a response exists.

**Hint:** High coverage does not protect behavior. Add contract/authorization tests and consider mutation testing on permission conditions.

### Scenario E — Shared Package With Very High Fan-In

Many modules import a logging package with a stable API, zero co-change, and zero incidents.

**Hint:** High fan-in is normal for platform capabilities. Monitor compatibility; do not split the package just to lower fan-in.

### Scenario F — Two Modules Frequently Co-Change

Billing and `InvoicePresenter` are both edited whenever tax policy changes; the presenter recalculates tax on its own.

**Hint:** Suspect rule duplication/Shotgun Surgery. Check snapshots and migrate the presenter to reading stored results if the contract requires it.

### Scenario G — Large File From Generated Code

A 4,000-line file has high LOC, zero business churn, and is generated from OpenAPI.

**Hint:** Exclude from manual refactoring; verify generator/source schema and analyzer config.

### Scenario H — Small Method With Feature Envy

A 15-line method reads 12 fields of `Subscription` to decide renewal eligibility.

**Hint:** Small size does not rule out smells. Determine whether the decision belongs on `Subscription`, a domain policy, or an application service; test invariants before applying Move Method.

### Scenario I — Profiler Shows Database Takes 80% of Latency

An orchestration method has high complexity yet negligible CPU time.

**Hint:** Optimize queries/indexes/round trips first if latency is the goal; structural refactoring is a separate goal.

### Scenario J — Low Mutation Score on a Payment Hotspot

Several mutants altering amount/authorization conditions survive.

**Hint:** Add tests for amount boundaries, permissions, and idempotency; check whether surviving mutants are equivalent before concluding.

### Scenario K — High Churn Due to Formatting

A file appears in many commits, yet diffs only alter formatting/import ordering.

**Hint:** Filter noise or classify commits. Do not infer a business hotspot from raw churn.

### Scenario L — Complexity Drops While Class Coupling Rises

After Extract Class, the old method is shorter, yet the two new classes call each other back and forth with shared mutable state.

**Hint:** The refactoring may not be an improvement. Re-evaluate cohesion, dependency direction, and ownership; boundaries may need redesigning.

## 19. Template for Recording Hotspots and Refactoring Decisions

~~~text
Hotspot:
- Module/file/function:
- Owner:
- Business flow:

Signals:
- Cyclomatic/Cognitive Complexity:
- LOC/dependencies:
- Duplication:
- Churn/co-change window:
- Fan-in/fan-out/cycles:
- Coverage/branch/mutation:
- Runtime/incidents:

Context:
- Callers:
- Contract:
- Data/side effects:
- Known defects:

Hypothesis:
- Suspected smell:
- Why signals relate:
- Potential false positives:

Validation:
- Source inspection:
- Tests:
- Domain owner:
- Production evidence:

Decision:
- Refactor / Fix bug / Monitor / Accept:
- Technique:
- Behavior to preserve:
- Success criteria:

After:
- Metric trend:
- Test results:
- Defect/change coupling:
- Remaining risks:
~~~

Write **no data** when unmeasured. Never fill in estimates as measured metrics.

## 20. Practical Workflow and Final Checklist

### Practical Workflow

1. **Define the goal**: maintainability, reliability, performance, or security.
2. **Choose data sources** accordingly: static analysis, Git, tests, dependency graphs, or runtime traces.
3. **Establish baseline and scope**: exclude generated/vendor noise, fix the time window, and identify module owners.
4. **Locate hotspots using multiple signals**: complexity, churn, impact, and defects.
5. **Read code and callers** to test the smell hypothesis.
6. **Confirm semantics** with contracts, tests, production evidence, and domain owners.
7. **Select the smallest refactoring** addressing the verified root cause.
8. **Protect behavior** with appropriate characterization/contract/regression tests.
9. **Re-measure after editing**: behavior, complexity, coupling, test quality, and defects.
10. **Document the decision**: refactor, bugfix, monitor, or accepted risk.

### Checklist

- [ ] Do I know whether I am investigating a maintainability, performance, reliability, or security hotspot?
- [ ] Which tool/config/version produced the metrics, and over what time window?
- [ ] Is there a baseline with generated/vendor/formatting noise excluded?
- [ ] Am I combining complexity with churn, impact, and defects?
- [ ] Was the finding verified in source code and callers?
- [ ] Do duplicated segments share semantics, owner, and reason to change?
- [ ] Are fan-in/fan-out/co-change interpreted against real boundaries?
- [ ] Does coverage include meaningful assertions and critical branches?
- [ ] Are mutation findings tied to mutants relevant to the contract?
- [ ] Was a runtime bottleneck confirmed via traces/profiles rather than guesswork?
- [ ] Are any false positives/false negatives explicitly noted?
- [ ] Has the domain owner confirmed which behavior stays unchanged or changes?
- [ ] Does the chosen refactoring address the root cause rather than merely flattering metrics?
- [ ] Do tests protect outputs, errors, side effects, and compatibility?
- [ ] Can success criteria be re-measured after refactoring?
- [ ] Is the outcome recorded in a decision/review note so the team learns next time?

**Remember:** Tools and metrics help locate **what is worth investigating**, not automatically decide **what must be refactored**. Observe **dependencies, cohesion, and change concentration** alongside complexity, test evidence, runtime behavior, and defects to locate hotspots; then read source, callers, and contracts and confirm with owners. Thresholds are guardrails tied to your project's baseline, not universal laws. Refactor when backed by a hypothesis and evidence, protect behavior with tests, and re-measure to verify risk genuinely dropped rather than shifting elsewhere.

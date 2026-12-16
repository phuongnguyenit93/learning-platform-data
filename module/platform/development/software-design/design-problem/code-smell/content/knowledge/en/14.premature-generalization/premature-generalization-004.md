# Evaluating Comprehension and Maintenance Costs of Unneeded Capabilities

A system only needs to export daily revenue reports as CSV, yet the code already includes `IReportPlugin`, `AbstractReportExporter`, `ExporterFactory`, a registry, and configuration flags `enablePdf` and `enableSpreadsheet`. No customer has requested PDF or spreadsheets; those code paths have never run. Thinking they were "preparing for easy extensibility," the team now has to open multiple files, instantiate several objects, and test scenarios that never occur just to rename one CSV column.

This is a situation worth investigating for **Premature Generalization**: building abstractions and variation points for **unconfirmed needs**, forcing the system to pay costs today in exchange for future benefits that may never materialize. A sound evaluation is not "see an interface, delete it," but asking **what comprehension and maintenance costs are being incurred, what benefits are real, and whether deferring the abstraction would actually be harder**.

This lesson belongs to the **Premature Generalization** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module focuses on identifying code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verifying them with context, tests, and metrics, and choosing appropriate refactorings. In this lesson, learners evaluate the **present value of extensibility** and choose designs that are simple enough without breaking necessary boundaries.

## Learning Objectives

After this lesson, you will be able to:

1. Identify extensibility capabilities that are merely anticipated: unused interfaces, inheritance, factories, registries, hooks, configurations, and branches.
2. Analyze the **cognitive, change, testing, and operational costs** of unneeded abstractions.
3. Distinguish **premature generalization** from **genuinely required boundaries** such as payment adapters, storage ports, API versions, or published plugin mechanisms.
4. Use code, tests, consumers, change history, and contextual metrics to evaluate options to **keep, simplify, or defer**.
5. Simplify structures incrementally while preserving behavior, public contracts, access permissions, and side effects.

## 1. What Is Premature Generalization?

**Generalization** means capturing true commonalities across multiple cases in a shared model or abstraction. It can be very useful when multiple implementations already exist, shared rules are stable, and there is a clear boundary of change.

**Premature Generalization** occurs when generalization is performed **before there is sufficient evidence of demand and variation**. Because it is not yet known how future cases will actually differ, early abstractions often guess wrong: interfaces are defined too broadly, callbacks lack needed data, configurations contain incompatible flags, or class hierarchies fail to match the variants that arrive later.

For example, instead of solving "export revenue to CSV," the design tries to solve upfront "support all future report formats, data sources, and export mechanisms." That is **expanding the problem scope**, not necessarily improving the design.

### 1.1. Signs and Hypotheses

| Observation | Why Investigate? | What to Verify Before Concluding |
| --- | --- | --- |
| Interface with only one implementation | May just add a forwarding layer | Does the interface protect a real dependency boundary or public contract? |
| Abstract class with empty hooks | No behavior uses the extension point yet | Are the hooks a contract for external plugins or subclasses? |
| Factory always returning the same class | Instantiation might be unnecessarily wrapped | Is there scope, configuration, lifecycle, or swappability needed today? |
| Registry with one key, no runtime registration | Many setup steps to pick a fixed value | Are any consumers depending on the registry/API? |
| `enableX` flags always `false` | Forces reading and testing dead paths | Are the flags part of an upcoming rollout or deployment agreement? |
| Very complex template/generic types | Hard to see real inputs/outputs while reading code | Do multiple callers actually need this generality? |
| A call path traversing many forwarding classes | Increases navigation overhead when debugging | Does each layer hold validation, authorization, policy, or compatibility value? |

These are **diagnostic signals**, not a rule that "one implementation is bad." An interface at a payment boundary can remain crucial even with only one provider today. Conversely, a factory with three implementations that differ only in name and are no longer used can also be pure overhead.

### 1.2. YAGNI and the Limits of the Principle

**YAGNI — You Aren't Gonna Need It** reminds us to avoid building features when there is no demand. However, YAGNI **does not mean writing code only for one hardcoded input today** or ignoring all architectural requirements.

A boundary can be worth investing in immediately when:

- The system **already integrates** an external service whose vendor specifics must stay decoupled from business logic.
- **Multiple versions run concurrently** or an integration contract has been published.
- **Security, authorization, auditing, or transaction** requirements demand a control layer.
- A strategy for **substituting dependencies in tests** is actively used and genuinely reduces coupling.
- An expansion plan has a concrete **specification, owner, deadline, and consumers**, not merely an idea.

Thus, the question is not only "is it used right now?", but also **"what concrete benefit or obligation justifies the cost of this layer?"**

## 2. Comprehension Cost: What Work Does Each Abstraction Add for Readers?

A useful abstraction **hides irrelevant details** and provides a meaningful name and contract. A future-guessing abstraction can do the opposite: to understand a simple operation, a reader must trace through interfaces, base classes, factories, registries, configuration, and implementations.

### 2.1. Types of Cognitive Cost

| Cost | Sign in Daily Work | Verification Question |
| --- | --- | --- |
| **Locating behavior** | Opening five files just to find the real formula or formatter | Can a reader tell how to trace from API to implementation? |
| **Building a mental model** | Having to learn `strategy`, `provider`, `resolver`, `factory` just to invoke one rule | Do those concepts correspond to real business differences? |
| **Analyzing nonexistent branches** | Before editing, having to check whether PDF/XLSX/legacy adapters are enabled | Is there runtime or consumer evidence for those branches? |
| **Understanding configuration** | Output depends on registry keys and flags defined away from the call site | Is there a clear way to determine an environment's actual configuration? |
| **Understanding ownership** | Unclear whether to edit `Engine`, `Strategy`, or `Factory` | Does the abstraction clarify ownership or merely multiply names? |
| **Onboarding and review** | A PR adding a formatter requires explaining an internal plugin framework | Does it reduce comprehension time compared to a simple function/module? |

You cannot conclude solely from "number of files opened." A system separating domain from infrastructure may traverse several files **because the boundaries are real**. Compare **comprehension cost against the clarity and isolation each layer provides**.

### 2.2. A Useful Review Question

> If we delete this layer, will the reader lose **a genuinely important concept, constraint, or contract**, or merely a forwarding step?

If only a forwarding step is lost, it is a simplification candidate. If permission checks, JSON V1 translation, or transaction boundaries would be lost, that layer may be well worth keeping, even if its body is only a few lines long.

## 3. Maintenance Cost: Reserved Structures Must Still Be Kept in Sync

An "unused" extension point is rarely free. It can generate work whenever **data types, test approaches, configurations, API names, or build environments** change.

| Cost Category | Concrete Example | When Is Impact Clear? |
| --- | --- | --- |
| **Change propagation** | Changing `RevenueRow` ripples through `IExporter`, factory, registry, and mocks | A small edit forces updates in many places |
| **Test surface** | Having to construct fake registries and factories to test CSV | Testing one capability requires unrelated objects |
| **Invalid states** | API accepts `"pdf"` yet has no PDF renderer | Callers must handle errors for capabilities never supported |
| **Configuration drift** | Disabled flags linger across environments | Operators cannot tell which combinations are allowed |
| **Compatibility burden** | Exported interfaces/hooks are used by external clients | Cannot delete without assessing semver/migration |
| **Impact analysis and review** | Having to scan an entire hierarchy when modifying one formatter line | Increases risk of missing an implementation |
| **Documentation updates** | Plugin guides describe nonexistent formats | Docs and code easily drift out of sync with real capabilities |
| **Performance/resources** | Object allocation, registry lookups, reflection on hot paths | Becomes a risk only when measured or backed by real load data |

Cost is not just lines of code. **The crucial cost is how many places a demanded change must touch, how many boundaries must be understood, and how many behaviors must be proven unaffected.**

Do not claim every interface causes noticeable slowdowns. Most application abstractions have negligible runtime cost compared to I/O; when performance is decisive, **measure in context**, never use speculation to justify removing layers.

## 4. Before-Refactoring Example: One CSV Designed for Every Format

Assume the system has a single use case: **exporting daily revenue reports as CSV**. There is no requirement for PDF, XLSX, or external plugins. `dayIso` is already normalized to an ISO date and `totalVnd` is an integer VND validated at the input boundary; CSV escaping depending on data sources must be assessed separately when handling free-form text.

### 4.1. Contract Currently Needed

- Input: list of daily revenue rows.
- Output: CSV string with header line `day,total_vnd`.
- No I/O, no file writing, and no email sending.
- Row order preserves the input list order.
- Only `csv` format exists; **no caller needs `pdf` or `xlsx`**.

Data types:

~~~typescript
type RevenueRow = Readonly<{
  dayIso: string;
  totalVnd: number;
}>;

type ExportFormat = "csv" | "pdf" | "xlsx";

interface ReportExporter {
  readonly format: ExportFormat;
  render(rows: readonly RevenueRow[]): string;
}
~~~

### 4.2. Prematurely Generalized Structure

~~~typescript
class CsvExporter implements ReportExporter {
  readonly format = "csv";

  render(rows: readonly RevenueRow[]): string {
    const dataRows = rows.map(
      row => row.dayIso + "," + row.totalVnd
    );
    return ["day,total_vnd", ...dataRows].join("\n");
  }
}

class ReportExporterRegistry {
  private readonly exporters = new Map<ExportFormat, ReportExporter>();

  register(exporter: ReportExporter): void {
    this.exporters.set(exporter.format, exporter);
  }

  resolve(format: ExportFormat): ReportExporter {
    const exporter = this.exporters.get(format);
    if (!exporter) {
      throw new Error("Unsupported report format: " + format);
    }
    return exporter;
  }
}

class ReportExporterFactory {
  createRegistry(): ReportExporterRegistry {
    const registry = new ReportExporterRegistry();
    registry.register(new CsvExporter());
    return registry;
  }
}

class RevenueReportEngine {
  constructor(private readonly registry: ReportExporterRegistry) {}

  export(rows: readonly RevenueRow[], format: ExportFormat): string {
    return this.registry.resolve(format).render(rows);
  }
}

const registry = new ReportExporterFactory().createRegistry();
const engine = new RevenueReportEngine(registry);
const csv = engine.export([
  { dayIso: "2026-12-01", totalVnd: 200_000 }
], "csv");
~~~

The system forces reading or wiring `ReportExporter`, `CsvExporter`, `ReportExporterRegistry`, `ReportExporterFactory`, and `RevenueReportEngine` even though the user only requested a CSV string. `ExportFormat` even advertises two values that the runtime does not support.

**Conditional diagnosis:** If there truly are no consumers/plugins/variants, this is a candidate for **Premature Generalization**. If the registry accepts exporters registered at runtime by external modules, or the product has a published plugin contract, the assessment changes. Never delete based on class-count examples without checking context.

### 4.3. Layer-by-Layer Analysis: Costs and Actual Value

| Component | What Is It Doing? | Distinct Value Under Assumptions? | Added Cost |
| --- | --- | --- | --- |
| `ReportExporter` | Defines shared contract across formats | No second implementation or interface consumer yet | Extra type layer and edit site when signatures change |
| `CsvExporter` | Generates CSV string | Yes: this is the required behavior | Does not necessarily need to be a class |
| `ReportExporterRegistry` | Looks up exporter by format | Not yet: only one key is registered | Lookup, error path, setup, and speculative tests |
| `ReportExporterFactory` | Creates registry with CSV | Unclear; currently only one way to initialize | An object-wiring layer and dependency |
| `RevenueReportEngine` | Forwards calls to chosen exporter | Unclear: adds no policy/side effect | Extra navigation path |
| `ExportFormat` | Exposes `csv/pdf/xlsx` | CSV is real; PDF/XLSX are unsupported | Input state valid at type level yet fails at runtime |

Each class could make sense **in a different context**. Evaluation is not based on "which class has many lines," but on **the practical value each class brings to existing use cases and contracts**.

## 5. After Refactoring: Solving Exactly the Current Need

Once verified that the code is internal-only and the contract covers only CSV, a pure function can be kept:

~~~typescript
type RevenueRow = Readonly<{
  dayIso: string;
  totalVnd: number;
}>;

function renderRevenueCsv(
  rows: readonly RevenueRow[]
): string {
  const dataRows = rows.map(
    row => row.dayIso + "," + row.totalVnd
  );
  return ["day,total_vnd", ...dataRows].join("\n");
}

const csv = renderRevenueCsv([
  { dayIso: "2026-12-01", totalVnd: 200_000 }
]);
~~~

This version preserves **the exact formula and output of the previous CSV implementation**, while no longer promising two nonexistent formats. A newcomer only needs to open one function to understand how CSV is generated.

**Important point:** This does not mean every report must be exported through a single function. If there are currently access permissions, data sources, or side effects requiring orchestration, an **application service** can be kept; only the speculative format-selection machinery is a removal candidate. Avoid jumping from "delete the framework" to "cram SQL, formatting, and email sending into one function," which easily creates **Long Method** or **Large Class**.

### 5.1. Measuring the Effect After Simplification

| Comparison Question | Before (Example) | After (Example) |
| --- | --- | --- |
| To find where CSV headers are created, which components must be traversed? | Engine → Registry → Exporter | `renderRevenueCsv` function |
| What must CSV tests construct? | Registry, factory/engine, or exporter directly | Just pass an array of `RevenueRow` |
| Do callers see unsupported options? | `pdf`, `xlsx` remain in `ExportFormat` | Only the CSV function is exposed |
| Where do we edit to rename a CSV column? | `CsvExporter`, plus possibly related tests/mocks/configs | One function and its tests |
| Can PDF be added when a real need arises? | Can add an implementation to the registry | Can add a separate function/module, then generalize if both flows share enough |

This is a **qualitative comparison of the example**, not measurements from a real repository. Some systems would not gain these benefits if the factory is already part of a public SDK or the registry supports external plugins.

### 5.2. Keeping an "Open Path" Without Building a Whole Framework

You can place `renderRevenueCsv` inside a `reporting/export` module with a clear name and contract. When PDF becomes a real requirement, create `renderRevenuePdf` or a suitable adapter; afterward **compare both implementations** to identify real commonalities.

This option **defers commitment** without blocking extensibility. Separating modules by existing responsibilities is usually cheaper and carries fewer assumptions than designing a generic plugin system upfront.

## 6. Evaluating Cost: Using a Decision Model Instead of Gut Feeling

A simple approach is to express the **expected total cost** of both options. This is a thinking tool, **not an automated exact measurement formula**:

\[
C_{\text{keep abstraction}} =
C_{\text{read}} + C_{\text{change}} + C_{\text{test}} +
C_{\text{operate}} + C_{\text{compatibility}}
\]

\[
C_{\text{defer}} =
C_{\text{simple design today}} +
P(\text{extensibility needed}) \times
C_{\text{introduce abstraction later}}
\]

When a present need exists, include the benefits of the abstraction: vendor isolation, contract enforcement, managing active variants, and reducing multi-site edits. Do not plug in arbitrary probability numbers and treat the calculation as a scientific conclusion. The goal is to **make assumptions and overlooked costs explicit**.

### 6.1. Do Not Turn the Model into Pseudo-Precise Scores

A team can establish a **Low / Medium / High** scale for each factor:

| Factor | Qualitative Question | Evidence That Can Be Collected |
| --- | --- | --- |
| Current comprehension cost | Does finding the code that actually runs take many hops? | Review experience, call graphs, issue investigation time |
| Change cost | How many layers and mocks must a small edit update? | Recent diffs/PRs, changed files, missed-edit bugs |
| Test cost | Does testing a rule require lots of unrelated setup? | Test fixtures, setup duration, artificial coupling |
| Likelihood of needing extension | Are there requirements, a roadmap with an owner, clients, or SLAs? | Accepted tickets, contracts, real product demand |
| Cost of adding abstraction later | Would changing the API later cause a major migration? | Consumer count and stability of the current contract |
| Risk of breaking boundaries on removal | Would infrastructure, auth, or external schemas leak? | Dependency architecture, security reviews, consumer tests |

From there, make **conditional decisions**: keep an adapter because it protects API V1; remove a registry with no plugins; keep the reporting module with a pure CSV function; revisit strategy design when a second format arrives.

### 6.2. Illustrative Estimation Example, Not Real Measurement

Suppose across the last three PRs of **a hypothetical project**, every minor CSV edit forced reviewers to trace five components while the system had only one format. Switching to a pure function means reviewers open only one module and one test suite. That signals **current comprehension cost** outweighs the value created by the registry.

However, suppose simultaneously a contracted partner is scheduled to deliver a PDF exporter via a public plugin next quarter. In that case, removing the registry could incur **re-integration costs** and public API breakage larger than the cost of keeping it. The same technical structure can yield different decisions because **the evidence of need** differs.

## 7. Useful Metrics and Their Limitations

| Metric or Signal | What It Observes | Risk of Misinterpretation |
| --- | --- | --- |
| Interfaces / implementations ratio | Where generalization may exist with few variants | A single port for the current database can still be valuable |
| Ratio of forward-only methods | Are there many middle classes adding no behavior? | Compatibility adapters or facades may forward intentionally |
| Call depth / file-hop count | Cost of locating actual behavior | A long call path does not prove every layer is redundant |
| Unused feature-flag branches | Scope of software states to read and test | May belong to an ongoing rollout |
| Generic/config parameter count | Signature complexity and config combinations | Core library generics can serve thousands of callers |
| Test doubles needed per unit test | Coupling/setup cost of a small operation | Intentional integration tests need multiple dependencies |
| Code churn / co-change | Must layers change together for one edit? | API changes or migrations can legitimately span layers |
| Errors from misconfiguration or extension points | Real risk cost | Lack of recorded errors does not mean zero risk |
| Plugins/consumers used outside the repository | Value of contracts or extension points | Local search can miss external users |

**Do not apply mechanical thresholds** like "an interface with one implementation must be deleted" or "more than three layers is too deep." Use metrics to spot **hotspots**, then inspect each boundary's purpose and actual change demands.

### 7.1. Questions for Code Review or Developer Interviews

- When adding a CSV column, where do you have to make edits? Why?
- Do any callers send `format = "pdf"` or `"xlsx"`? If not, in which contract are they specified?
- Is the registry loaded from external plugins or selected per tenant at runtime?
- If the factory is removed, would any scope, dependency injection, or resource management be lost?
- Do any tests have to mock an entire reporting framework just to check a CSV header?
- If a second format arrives, which parts of the public API and existing data would need to change?

Evidence-backed answers are more reliable than speculation about "textbook architecture." If checking external consumers is disallowed or infeasible, explicitly record **insufficient data to delete**.

## 8. Small Extension Points That Provide Value Immediately

Deferring generalization does not mean lumping all code into an unchangeable monolith. You can keep **minimal boundaries aligned with real responsibilities**.

### 8.1. Separating Pure Calculation from I/O

~~~typescript
type RevenueRow = {
  dayIso: string;
  totalVnd: number;
};

interface RevenueReader {
  readDailyRevenue(month: string): Promise<RevenueRow[]>;
}

async function generateMonthlyRevenueCsv(
  month: string,
  reader: RevenueReader
): Promise<string> {
  const rows = await reader.readDailyRevenue(month);
  return renderRevenueCsv(rows);
}
~~~

`RevenueReader` may be worth existing **today** because it separates reading data from storage from rendering CSV, allowing policies to be tested at a clear boundary. Yet if the code runs in a tiny script with no need to swap storage, passing a concrete read function directly or splitting modules appropriately can also be reasonable.

Note: this snippet illustrates an **infrastructure port**, not a recommendation to create interfaces for every function. Deciding whether to keep an interface depends on architecture, test frequency, and actual need.

### 8.2. Keeping Public APIs Stable While Changing Internals

A client might be calling `GET /reports/revenue.csv?month=2026-12`. The system can switch the implementation from the registry to `renderRevenueCsv` while **preserving the HTTP route, Content-Type, encoding, column names, and error reporting**. Internal structure is simplified without requiring consumers to change.

If `RevenueReportEngine.export(rows, format)` is a **public SDK API** and callers already use `format = "csv"`, you cannot simply delete the method and claim behavior-preserving refactoring. You must keep a **compatibility adapter** or execute controlled deprecation/versioning.

### 8.3. Preparing Change Points via Naming and Modules, Not Speculative Config

A `renderRevenueCsv` function with clear inputs/outputs, no side effects, and boundary-data tests is a good starting point. If PDF later arrives, you can create `renderRevenuePdf`. Only when **two real lines of variation** are seen does the team decide whether they need a strategy, factory, plugin registry, or simply two separate functions.

This choice **preserves the ability to change**, unlike **building every imaginable kind of change upfront**.

## 9. When Is Premature Generalization Not the Right Diagnosis?

### 9.1. Interface Protecting an External Data Source

~~~typescript
interface PaymentGateway {
  charge(request: ChargeRequest): Promise<ChargeResult>;
}

class CheckoutService {
  constructor(private readonly gateway: PaymentGateway) {}

  async charge(request: ChargeRequest): Promise<ChargeResult> {
    return this.gateway.charge(request);
  }
}
~~~

In this abbreviated example, `ChargeRequest` and `ChargeResult` are hypothetical contracts. A port with **one active provider adapter** can still keep business logic free of SDK dependencies, isolate tests, and preserve dependency direction. Meanwhile, if `CheckoutService` merely forwards one method without holding a use case or other responsibility, it may merit investigation for **Middle Man**. Assess the two issues **separately**; do not delete the port merely because the service is thin.

### 9.2. Hooks or Registries That Are Part of a Plugin Contract

A framework may publish hooks even if the main repository has no subclasses yet. External plugins might use them. "No implementation found in the repo" does not prove "nobody uses it." Contract documentation, appropriate telemetry, consumer lists, and a migration plan are needed before deletion.

### 9.3. Configurations for Security, Operations, or Compliance

A flag not yet enabled in production may serve a **controlled rollout**, safe testing, or compliance requirements; a thin adapter may enforce permission checks, auditing, idempotent retries, or schema version translation. Line count alone cannot reflect the consequences of removing a boundary.

### 9.4. Existing Variants Living Elsewhere

In a multi-service architecture, the current repository may contain only one implementation while other consumers integrate through a stable contract. "Collapsing into one function" can increase coupling between teams or force services to deploy together. Evaluation must not stop at a single source folder when public boundaries are actually involved.

## 10. Distinguishing Premature Generalization from Related Smells

| Smell | Distinct Diagnostic Question | Relation to Premature Generalization |
| --- | --- | --- |
| **Speculative Generality** | Were extension points created for nonexistent variants? | Very close in meaning; Premature Generalization emphasizes the **timing and cost** of generalization |
| **Lazy Element** | Does a small component deliver enough value to exist? | A speculative factory can simultaneously be a Lazy Element |
| **Middle Man** | Does the class mainly forward to another object? | Multiple speculative layers can form redundant delegation chains |
| **Long Method** | Does one function carry too many steps, abstraction levels, or responsibilities? | Removing abstractions improperly by dumping everything into one function can create Long Method |
| **Large Class** | Does a class have multiple unrelated reasons to change? | Stuffing strategies into a giant "Manager" can produce a Large Class |
| **Duplicate Code** | Is the same business knowledge maintained in multiple places? | Fearing duplication too much can drive abstraction before knowing whether rules are truly the same |
| **Feature Envy** | Should behavior relying heavily on another object's data move to that owner? | Moving methods requires finding the owner, not just creating a shared interface |
| **Shotgun Surgery** | Does one change request force edits across many areas? | Wrong generalization can force signature edits across layers; yet proper policy separation can reduce edit sites |

For instance, two 10% discounts in two different departments **may look identical by coincidence**. Extracting a `UniversalDiscountStrategy` merely to "avoid Duplicate Code" can be premature generalization and create false coupling. Verify whether they share **the same rule source and reason to change**.

Conversely, a shared pricing-policy helper already used across three channels with the same version can be a necessary single source of truth, **not** premature generalization just because it uses an abstraction.

## 11. Verified Simplification Process

Do not delete registries, factories, or interfaces immediately upon seeing light usage. A safe change requires confirming ownership, APIs, data, and behavior first.

1. **Map the structure:** entry points, callers, interfaces, implementations, registries, hooks, flags, dependencies, and public exports.
2. **Verify demand:** find owners, current requirements, consumers, committed roadmaps, plugins, or deployments using each variant.
3. **Record current costs:** how many components a small edit must read/edit/test and why; cite numbers with sources if measured.
4. **Classify boundaries:** what is business logic, what is an adapter/contract to keep, and what is genuinely unused speculative machinery.
5. **Protect behavior before editing:** test outputs, errors, side-effect ordering, validation, permissions, serialization, API contracts, and required runtime paths.
6. **Simplify lower-risk parts first:** replace a single-implementation factory or remove dead configs once verified; keep adapters if legacy callers remain.
7. **Update call sites incrementally:** do not simultaneously alter public interfaces, serialization, and domain logic just to end up with fewer classes.
8. **Run relevant verification and read the diff:** tests, typecheck, build, and integration/consumer tests when external boundaries exist.
9. **Re-evaluate costs and coupling:** is the call path shorter? Do tests require less unrelated setup? Did we create a Long Method or miss a contract?
10. **Record rationale and revisit conditions:** if real variants emerge, when should a new abstraction be built?

If you discover buggy legacy behavior or an undeployed flag hiding a security flaw, handle the bug fix/mitigation **separately from structural refactoring** whenever feasible. Do not accidentally "change policy" inside a PR claiming only framework cleanup.

### 11.1. Choosing Techniques by Cost Type

| Finding | Potentially Suitable Technique | What to Protect |
| --- | --- | --- |
| Wrapper function calls a single expression and adds no clarity | **Inline Function** | Do not duplicate business rules or alter semantics |
| Thin class without invariants/contracts, used in one place | **Inline Class** | Do not shift responsibility to the wrong owner |
| Forwarding layer holding no boundary | **Remove Middle Man** | Do not expose DB/SDK or drop auth/cache/audit |
| Base class with unneeded hooks and only one subclass | **Collapse Hierarchy**, remove unused hooks | External plugins, protected/public APIs, and tested behavior |
| Factory always builds one implementation, no special lifecycle | Simplify wiring or instantiate directly | Scope, transactions, resource lifetimes |
| Flag/branch completely dead with no remaining consumers | **Remove Dead Code** after verification | Dynamic lookups, config, migration/rollback |
| Abstraction serving a released API | Keep **compatibility adapter**, with deprecation plan | Semver, serialization, consumer tests |

Do not bundle multiple steps into a hard-to-review PR just because all of them "clean up code." Each step should demonstrate **which cost decreased** and **which contracts remained unchanged**.

## 12. Before and After Testing: Structural Simplification Only

### 12.1. Testing CSV with Expected Outputs from the Contract

Vitest example, assuming `renderRevenueCsv` from section 5 is imported from the reporting module:

~~~typescript
import { describe, expect, it } from "vitest";

describe("renderRevenueCsv", () => {
  it("preserves header and row ordering", () => {
    const result = renderRevenueCsv([
      { dayIso: "2026-12-01", totalVnd: 200_000 },
      { dayIso: "2026-12-02", totalVnd: 350_000 }
    ]);

    expect(result).toBe(
      "day,total_vnd\n" +
      "2026-12-01,200000\n" +
      "2026-12-02,350000"
    );
  });

  it("outputs only the header when data is empty", () => {
    expect(renderRevenueCsv([])).toBe("day,total_vnd");
  });
});
~~~

Expectations are written as fixtures **independent of implementation**, not by calling the old engine to generate expected values. If you only compare `oldEngine.export(rows, "csv") === renderRevenueCsv(rows)`, both could share the same bug. Old-vs-new comparison tests are useful for migrations, yet **they do not replace contract fixtures**.

### 12.2. Testing When a Forwarding Class Is Removed

Suppose a wrapper calls `storage.save(document)` and returns an ID. Before removing the wrapper, check whether it translates exceptions into other types, attaches trace IDs, checks permissions, retries, or mutates data. If not, tests at the new call site should confirm **identical payload, single invocation, identical result, and error behavior**.

Simple fake example:

~~~typescript
import { expect, it, vi } from "vitest";

type Document = { content: string };
interface DocumentStorage {
  save(document: Document): Promise<string>;
}

async function publish(
  storage: DocumentStorage,
  document: Document
): Promise<string> {
  return storage.save(document);
}

it("preserves payload and saves exactly once", async () => {
  const save = vi.fn(async (_document: Document) => "doc-1");
  const storage: DocumentStorage = { save };
  const document = { content: "report" };

  expect(await publish(storage, document)).toBe("doc-1");
  expect(save).toHaveBeenCalledTimes(1);
  expect(save).toHaveBeenCalledWith(document);
});
~~~

This test illustrates **the contract of the post-refactoring operation**; `publish` is just a simple call site and does not automatically need to exist as a separate public class/function. If the old wrapper caught exceptions or managed transactions, deleting it does not preserve behavior and requires a different design.

### 12.3. What Else to Test Beyond Return Values?

| Contract | When Must It Be Checked? |
| --- | --- |
| **Public API and schema** | When renaming exported classes, routes, DTOs, or externally used configs |
| **Exceptions and error mapping** | When removing a wrapper capable of transforming errors |
| **Side effects and ordering** | When removing an orchestrator, middleware, or retry layer |
| **Authorization/audit** | When a thin layer performs permission checks or mandatory logging |
| **Lifecycle/DI scope** | When a factory creates objects per request, tenant, transaction, or resource |
| **Feature flag rollout** | When a disabled branch may be enabled in another environment/consumer |
| **Precision/rounding** | When replacing a pricing strategy with a pure function or changing data representation |

There is no reason to run every test suite for a pure formatter function; equally, running a single unit test is unsafe when removing a public plugin registry.

## 13. When Should Generalization Continue to Be Kept?

The following situations are **verifiable reasons**, not vague promises:

### 13.1. Two Existing Variants with Real Differences

A platform exports CSV for finance and PDF for customers, with distinct rules and dependencies. An orchestrator choosing output by format may be needed; however, two clearly named functions may also suffice. Variant count > 1 **makes abstraction worth considering**, not an automatic mandate for Strategy/Factory patterns.

### 13.2. A Public Plugin API Already Exists

Third-party partners have developed plugins against an interface the system committed to supporting. Even if the main repo holds only one `CsvExporter`, the interface has **real consumers**. Deleting it is a contract change, not internal code cleanup.

### 13.3. Future Change Cost Is Very High or Irreversible

A storage schema, event protocol, or data format exported to multiple organizations has a long lifecycle. If designed too rigidly, future migration can be very expensive. A minimal versioning boundary can be a sensible investment **right before release**; even then, there is no need to build dozens of unverified variants upfront.

### 13.4. Concrete Risk-Control Requirements Exist

Financial transactions or high-security systems may require adapters, transaction coordinators, audit boundaries, or centralized retry policies from the start. These are **real requirements**, not feature speculation.

### 13.5. Dependency Substitution Is Already Needed in Tests or Runtime

A `Clock`, `PaymentGateway`, or `OrderRepository` port can be useful if tests currently need to control time or swap infrastructure providers. Yet before wrapping every service in an interface, verify whether tests truly need substitution and whether the abstraction sits on the right boundary.

## 14. Practice Exercises: Weighing Costs, Benefits, and Certainty

For each scenario, answer three questions: **(1)** what is the current cost, **(2)** what evidence confirms an extensibility need, and **(3)** should it be kept, simplified, or deferred?

### Scenario A — CSV Export Registry for an Internal App

An accounting app only exports CSV. The registry enum has `csv`, `pdf`, `xlsx`; the latter two always throw errors. Every time a CSV column is added, registry and factory test mocks must be updated. There is no SDK or external consumer.

**Hint:** Strong Premature Generalization candidate. Configuration, invalid-state, and test costs are observable, while future variants deliver no value. Keep a pure CSV export function and remove internal API paths for unsupported formats after checking call sites and tests.

### Scenario B — One PaymentGateway Interface, One Provider

A payment use case depends on `PaymentGateway`. The sole adapter calls the vendor's SDK; unit tests use a fake gateway to verify errors and idempotency.

**Hint:** The interface protects a **real technical dependency**. A single implementation is not enough to conclude premature generalization; the port can be kept. Check separately whether the upper service layer contains logic or merely acts as a Middle Man.

### Scenario C — Planned Plugin Framework Without a Contract

A product group suggests having "hundreds of plugins in the future" without concrete demands, consumers, roadmap, or owners. Developers built an abstract class, plugin loader, multiple empty hooks, and a config system.

**Hint:** Lacks evidence of real variants; comprehension and maintenance costs have already appeared. Simplify the framework to current behaviors and keep simple module boundaries. You can record an architectural decision: revisit a plugin API when contracts/consumers are clear.

### Scenario D — Public SDK Used Externally

A library exposes `ReportExporterRegistry` to three external partners. The main repo has only one `CsvExporter`, yet partners register exporters through the SDK.

**Hint:** The registry has **used public value**. Do not delete it based on single-repo statistics. To change the architecture, you need versioning, deprecation, and consumer migration; it cannot be treated as a simple internal refactor.

### Scenario E — Multiple Configs for One Discount Rule

`PricingEngine` has 12 flags like `enableHolidayMode`, `useExperimentalRate`, `allowLegacyCoupons`; all default to false. Some flags are controlled by the release pipeline; nobody knows the origin of others.

**Hint:** Separate flags into **active rollouts** versus **speculative or forgotten code**. Do not remove flags before checking deployment environments; dead flags can be pruned after inspecting configs, telemetry, and rollback risks. The goal is reducing unnecessary state without breaking active recovery paths.

### Scenario F — Two Policies That Coincidentally Share a Formula

Marketing and finance both use a 500,000 VND threshold under two independent rules. The team plans to build `UniversalAmountThresholdStrategy` to avoid repeating `>= 500_000`.

**Hint:** Risk of premature generalization and wrong abstraction from **surface Duplicate Code**. Keep separate policies, names, and tests; share a technical mechanism only if the contract is genuinely shared.

### Scenario G — Empty Base Class Required by a Framework

A framework requires plugins to inherit from `BaseHandler` even though the class currently has no methods. The project must export handlers via hooks per the framework contract.

**Hint:** The base class may be an **integration obligation**, not speculative generality invented by the team. Do not remove it if doing so prevents the runtime from discovering plugins. You can check whether the framework version supports a simpler interface/structure, though that is an integration change requiring testing.

### Scenario H — A Class with Four Meaningful Steps

`CheckoutCoordinator` calls validate, calculate, reserve, save, and sendReceipt in sequence. It is only 30 lines long yet holds transaction boundaries, error classification, and use-case ordering.

**Hint:** Do not delete it just because it is a thin class. This can be an **orchestrator with a real responsibility**. If dependencies need simplification, preserve transaction/error semantics and avoid cramming everything into a Long Method.

## 15. Evidence-Based Decision Note Template

When reviewing a suspect abstraction, you can write a brief note:

~~~text
Topic: Should ReportExporterRegistry be kept?

Current state:
- Only supports CSV and has one actual exporter.
- Enum also exposes PDF/XLSX, though runtime does not support them.
- Every CSV edit must go through engine, registry, factory, and exporter.

Verified needs:
- No external consumers/plugins or requirements for a second format.
- No public API contracts depend on the registry.

Current costs:
- Multiple classes to read; test setup must instantiate registry/factory.
- Two formats accepted by type system yet unprocessable.

Hypothesis and plan:
- Replace with pure renderRevenueCsv(rows) in the reporting module.
- Preserve HTTP route and CSV shape if those contracts are published.
- Re-evaluate strategy/plugins only when a real second format arrives.

Verification:
- Test header, row ordering, empty data, and number formatting.
- Check call sites/imports/configs and consumer contracts.
- Review diff to ensure errors and side effects did not change.

Exit criteria:
- No remaining uses of speculative registry/hooks.
- No new coupling introduced between domain and infrastructure.
~~~

This note need not become a lengthy document on every PR. Its value lies in clarifying **whom the abstraction serves, which costs are reduced, and what conditions trigger revisiting the decision**, rather than merely saying "YAGNI, delete it."

## 16. Checklist for Evaluating Unneeded Capabilities

- [ ] Does the abstraction solve an **existing requirement** or merely a hypothetical scenario?
- [ ] Is there an **owner, consumer, contract, committed roadmap**, or compliance requirement for the extensibility?
- [ ] If I remove this layer, what **of value** do I lose: invariants, auth, transactions, ports, compatibility, or just a forwarding call?
- [ ] Did I estimate **comprehension cost** by tracing a real use case rather than counting classes?
- [ ] Do I have evidence of **modification cost**: diffs, test setup, configs, missed bugs, or update sites?
- [ ] Are there **flags, hooks, variants, factories, or error branches** with no real consumers?
- [ ] Are there observable present benefits from the abstraction, such as vendor isolation, API versioning, or test substitution?
- [ ] Have external-repo consumers, reflection, dynamic imports, and plugin contracts been checked where applicable?
- [ ] Does the simpler option preserve **the same return values, errors, side-effect order, and public contracts**?
- [ ] When inlining/collapsing, is there a risk of creating new **Long Method, Large Class, Duplicate Code, or coupling**?
- [ ] Have we considered the cost of **adding the abstraction later** if real demand arises?
- [ ] Does the decision state **assumptions and re-evaluation criteria** clearly?

**Key takeaway:** Premature generalization is not wrong because code has interfaces or multiple classes; it is concerning when **comprehension and maintenance costs arrive upfront while the benefits of extensibility remain unproven**. Measure existing impacts, gather evidence on consumers and real requirements, protect necessary architectural boundaries, and simplify to the appropriate level. Good design does not try to predict every future: it makes **current requirements clear and safe**, while leaving room to change when the future actually arrives.

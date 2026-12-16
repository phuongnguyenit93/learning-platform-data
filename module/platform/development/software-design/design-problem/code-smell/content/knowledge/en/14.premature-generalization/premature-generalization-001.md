# Identifying Speculative Generality

A team receives a very specific requirement: **export a list of orders to a CSV file**. However, worried that they might later need PDF, Excel, email sending, and multiple report templates, they create **IReportPlugin**, **AbstractReportExporter**, a plugin registration registry, a shared set of options, and branches for formats that do not yet exist. Months later, the product still only exports CSV. To rename a single column, developers have to navigate multiple layers, update a factory, or test hypothetical capabilities that have never been used.

This can be **Speculative Generality**: designing a generalized architecture for **future scenarios without sufficient current need or evidence**, making the existing software more complex than necessary. It is often accompanied by statements like "for future extensibility," "just in case we need multiple providers," or "in case we add more data types," without specifying **who needs it, when it is needed, or where the real differences lie**.

The goal of this lesson in the **Premature Generalization** chapter is not to oppose abstractions, interfaces, or extensibility. The goal is to **recognize when flexibility is designed for assumptions rather than verified requirements**, and to know how to choose a simple current solution while still protecting the boundaries that are truly needed. The approach is consistent with the Code Smell module: using context, tests, change history, and measurements as evidence rather than mechanically refactoring based on class count.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **Speculative Generality**, and distinguish it from useful abstraction, from **Duplicate Code**, and from an extension point with a real requirement.
2. Recognize the signs: interfaces/abstract classes without independent demand, unused parameters, future branches, single-branch hierarchies, empty plugin registries, and "reserved" hooks.
3. Evaluate the **navigation, testing, dependency, and change** costs of an overly generalized design.
4. Compare a TypeScript solution made complex by speculation with a direct design for a well-defined need.
5. Decide when to apply **Collapse Hierarchy**, **Inline Class/Function**, remove parameters, delete dead code, or keep an interface/adapter that has real value.
6. Simplify in a controlled way using tests and compatibility checks, without losing behavior, security, or necessary integration boundaries.

## 2. How Does "Generalization" Differ from "Premature Generalization"?

**Generalization** is representing the commonalities of multiple situations with a reusable contract or mechanism. It is useful when those situations **truly share the same rule or protocol** and differ along understood dimensions.

**Speculative generalization** appears when a design introduces dimensions of variation **without current justification**, for example:

- There is no second format yet, but there is already a format-based plugin system.
- There is no second provider yet, but there is already dynamic class loading, registration, and provider priority from config.
- There are no additional policy types yet, but an abstract base class with multiple empty methods has been created.
- There is no requirement to use multiple data sources yet, but a generic repository for every entity with dozens of filter options has been created.
- There are no behavioral variants yet, but the API already has **enableAdvancedMode**, **useFutureWorkflow**, and **customStrategy** flags.

You cannot conclude this solely from having **one implementation**. A single interface can still protect an important boundary between the domain and infrastructure. The question to ask is: **does this abstraction serve a known need, invariant, or boundary, or is it just a model of a future the team is guessing?**

### 2.1. Comparison with a Just-Enough Design

| Aspect | Design Based on Known Needs | Speculative Generality |
| --- | --- | --- |
| Motivation | Real contracts, existing differences, boundaries needing protection | Anticipating unverified variants |
| API | Expresses only valid and necessary behaviors | Many options, modes, hooks, and interfaces with no callers |
| Naming | Follows specific concepts or stable contracts | Broad names like **UniversalEngine**, **AbstractProcessorBase** |
| Testing | Protects existing use cases and system boundaries | Spends significant effort on states with no demand |
| Extensibility | When demand arises, based on observed differences | Tries to predict the axis of change and locks the design into assumptions |
| Risk | May require refactoring when real variants arrive | Carries immediate complexity cost, and can even be harder to adapt later |

The difference is not the number of classes, but **the relationship between the current structure and the actual problem to be solved**.

### 2.2. YAGNI Does Not Mean No Design

**YAGNI — You Aren't Gonna Need It** reminds us not to implement capabilities when there is no demand yet. However, YAGNI **does not mean** ignoring clear responsibilities, testability, data safety, transactions, dependency boundaries, or external contracts. A concrete function can still have a proper name, validated inputs, and good tests.

A **just-enough design** is one that meets current requirements and does not create unreasonable obstacles for justified changes. You do not need to prove the system will never be extended; you just need to avoid paying the cost for capabilities that are not yet needed.

## 3. Signs of Speculative Generality

### 3.1. An Interface or Abstract Class with Only One Implementation for an Unclear Future

~~~ts
interface UserNameFormatterStrategy {
  format(firstName: string, lastName: string): string;
}

class DefaultUserNameFormatter implements UserNameFormatterStrategy {
  format(firstName: string, lastName: string): string {
    return firstName + " " + lastName;
  }
}

class UserNameFormatterStrategyFactory {
  create(): UserNameFormatterStrategy {
    return new DefaultUserNameFormatter();
  }
}
~~~

If the product only needs to concatenate names, with no locales, no formatting variants, and no technical boundary, **strategy + factory** may offer no benefit yet over a clearly named function. However, if multiple locales or user-naming rules truly exist, the structure can be completely reasonable.

### 3.2. Parameters, Options, and Hooks with No Users

~~~ts
type ExportOptions = {
  format: "csv" | "pdf" | "xlsx";
  pageSize?: "A4" | "Letter";
  templateName?: string;
  password?: string;
  onBeforeRender?: () => void;
};
~~~

If the system only exports CSV, the fields for PDF, templates, and file protection have no actual behavior yet. Callers have to guess which combinations are accepted and which options are ignored. **A declared but unused option does not by itself prove a smell**; it is a signal to inspect contracts, release plans, and real consumers.

### 3.3. Single-Branch Hierarchies and Empty Overrides

When **AbstractOrderProcessor → StandardOrderProcessor** is the only child, and the base class has many **protected** methods while the subclass only calls **super** or returns default values, we need to ask what protocol the base class is clarifying. Otherwise, the hierarchy may exist only because "there might be more processors later."

If a framework requires a subclass or there is a public extension point used by third parties, that is a different story. You must verify the runtime contract and consumers before collapsing.

### 3.4. A Registry and Factory Managing a Single Capability

A registry has **register()**, **resolve()**, a plugin priority mechanism, and dynamic loading, yet only a single item is statically registered at startup. If there is no capability to add plugins at runtime or need to swap implementations, adding a registry layer may only lengthen the path from request to behavior.

### 3.5. Unreachable Code or Branches Never Selected

~~~ts
function renderReport(format: "csv" | "pdf"): string {
  if (format === "pdf") {
    throw new Error("PDF_NOT_SUPPORTED_YET");
  }
  return "order_id,total_cents";
}
~~~

An unsupported branch can be necessary when an API contract **has already been signed** and must return a clear error for a valid schema value. However, if **PDF is not yet an accepted value**, adding it to the type misleads callers into believing the API supports a nonexistent capability.

### 3.6. A Chain of Forwarding Classes Longer Than the Actual Behavior

A request goes through **Controller → ExportFacade → ExportManager → ExportFactory → CsvPlugin → CSV formatter** while the middle layers merely pass parameters along. If each layer does not encapsulate an important responsibility or contract, the reading flow can become fragmented. You should not delete API, authorization, or adapter layers just because a diagram has many boxes; you need to distinguish **reasonable depth** from **depth caused by assumed extensibility**.

## 4. Running Example: Order CSV Export Feature

### 4.1. Actual Requirements in the Example

Suppose the product has agreed on one requirement:

1. Allow exporting order rows containing **orderId** and **totalCents** to CSV.
2. Columns in the order **order_id,total_cents**.
3. **orderId** in the example domain is a system ID formatted as **ORD-** followed by six digits or uppercase letters; **totalCents** is a non-negative safe integer.
4. The file uses UTF-8 characters, lines end with **CRLF**; how the file is saved and named belongs to the transport/interface layer.
5. There is no requirement yet for PDF, XLSX, customer-registered plugins, or file encryption.

These rules are **assumptions for the example**, not a universal export format for every product. Inputs will be validated before generating CSV; using IDs with a restricted character set also eliminates the need to escape delimiter characters within the ID field itself in this example. For free-form text data, CSV must escape commas, quotes, and newlines; when opened in spreadsheets, formula injection from untrusted data must also be considered.

### 4.2. The Prematurely Generalized Version

The team designs all anticipated extension points upfront:

~~~ts
type OrderReportRow = Readonly<{
  orderId: string;
  totalCents: number;
}>;

type ReportFormat = "csv" | "pdf" | "xlsx";

type ReportOptions = Readonly<{
  format: ReportFormat;
  pageSize?: "A4" | "Letter";
  templateName?: string;
  encryptionPassword?: string;
}>;

interface ReportPlugin {
  readonly format: ReportFormat;
  render(
    rows: readonly OrderReportRow[],
    options: ReportOptions
  ): string | Uint8Array;
}

class CsvReportPlugin implements ReportPlugin {
  readonly format = "csv" as const;

  render(rows: readonly OrderReportRow[]): string {
    const lines = ["order_id,total_cents"];
    for (const row of rows) {
      if (
        !/^ORD-[A-Z0-9]{6}$/.test(row.orderId) ||
        !Number.isSafeInteger(row.totalCents) ||
        row.totalCents < 0
      ) {
        throw new Error("INVALID_REPORT_ROW");
      }
      lines.push(row.orderId + "," + String(row.totalCents));
    }
    return lines.join("\r\n");
  }
}

class ReportRegistry {
  private readonly plugins = new Map<ReportFormat, ReportPlugin>();

  register(plugin: ReportPlugin): void {
    this.plugins.set(plugin.format, plugin);
  }

  render(
    rows: readonly OrderReportRow[],
    options: ReportOptions
  ): string | Uint8Array {
    const plugin = this.plugins.get(options.format);
    if (!plugin) throw new Error("UNSUPPORTED_REPORT_FORMAT");
    return plugin.render(rows, options);
  }
}

const reportRegistry = new ReportRegistry();
reportRegistry.register(new CsvReportPlugin());

function exportOrders(
  rows: readonly OrderReportRow[],
  options: ReportOptions
): string | Uint8Array {
  return reportRegistry.render(rows, options);
}
~~~

The code runs for CSV, but contains many **future assumptions**:

| Component | Current Value | Cost Paid Upfront for the Future |
| --- | --- | --- |
| **ReportFormat** | Only **csv** is used | **pdf** and **xlsx** can be treated as valid values even though unimplemented |
| **ReportOptions** | Only needs to select CSV format | **pageSize**, **templateName**, and **encryptionPassword** have no semantics in CSV |
| **ReportPlugin** | A single implementation | A contract for multiple plugins, including the **string/Uint8Array** return type discrepancy |
| **ReportRegistry** | Static registration of one plugin | A registration and lookup mechanism solving no real need |
| **exportOrders** | Forwards parameters | Callers must know about the registry and a broad return type |

The **render()** method of **CsvReportPlugin** does not need to use **ReportOptions**; TypeScript allows a method to accept fewer parameters when implementing an interface in this example, yet the mismatch also shows that the options do not belong to CSV's responsibility. If the application has stricter lint rules or interface standards, unused parameters might be written with an underscore; that **does not turn an unneeded option into a useful responsibility**.

**ReportRegistry** could also allow replacing an existing plugin by re-registering the same format, even though there is no hot-swap requirement in this example. Choosing how plugins are replaced, handling registration conflicts, or initialization order become technical questions created by the architecture itself.

### 4.3. Path of a Simple Call

~~~mermaid
flowchart LR
    A["Export orders"] --> B["exportOrders"]
    B --> C["ReportRegistry"]
    C --> D["CsvReportPlugin"]
    D --> E["CSV text"]
    C -. "Hypothetical PDF/XLSX" .-> F["No plugin yet"]
~~~

Each step can be explained in OOP terms, yet a maintainer who wants to rename the **total_cents** column has to find which class actually owns the format. If the registry and plugin do not carry a necessary contract, those layers lengthen the path without improving the current experience.

## 5. Just-Enough Version for Current Requirements

A direct solution can be a CSV export function with clear inputs and outputs:

~~~ts
type OrderReportRow = Readonly<{
  orderId: string;
  totalCents: number;
}>;

function exportOrdersCsv(
  rows: readonly OrderReportRow[]
): string {
  const lines = ["order_id,total_cents"];

  for (const row of rows) {
    if (
      !/^ORD-[A-Z0-9]{6}$/.test(row.orderId) ||
      !Number.isSafeInteger(row.totalCents) ||
      row.totalCents < 0
    ) {
      throw new Error("INVALID_REPORT_ROW");
    }
    lines.push(row.orderId + "," + String(row.totalCents));
  }

  return lines.join("\r\n");
}

const csv = exportOrdersCsv([
  { orderId: "ORD-A1B2C3", totalCents: 12_500 },
  { orderId: "ORD-D4E5F6", totalCents: 0 }
]);
~~~

In this version:

- The **function name** states the exact format and data type.
- The **signature** returns **string**, not forcing consumers to handle **string or Uint8Array** when only CSV exists.
- **No fake format values**, unsupported PDF/XLSX options, or unneeded registry.
- **Input data rules** are still checked; simplifying does not mean dropping validation.
- When a new format requirement arrives, the team can inspect the **real** differences and then decide whether a shared abstraction is needed.

Note: the definitions of **OrderReportRow** and the corresponding functions in sections 4 and 5 are **two independent versions for comparison**; you should not paste two identically named type aliases into the same file. The **render()** method in the plugin version also uses the same CSV rules so the comparison focuses on structure rather than changing business results.

### 5.1. "Simple" Does Not Mean Lacking Safety Checks

The function above only accepts **strictly formatted IDs** and non-negative cent amounts. For real reports with customer names, notes, or user-provided data, proper CSV escaping is required and the risk of **CSV formula injection** when the file is opened in a spreadsheet application must be assessed. Do not copy the string concatenation above for arbitrary data.

Writing CSV as a string may not suit reports with millions of rows; if requirements for streaming, memory, and size limits **currently exist**, you must design for those requirements. Do not ignore proven needs just to apply YAGNI.

### 5.2. When PDF Is Actually Requested

When PDF export is needed, the two formats may differ in many respects: page layout, fonts, byte encoding, streaming, metadata, error handling, and file naming. The team will then have data to choose:

1. Two separate functions **exportOrdersCsv** and **exportOrdersPdf**, if the differences are large and the number of consumers is small.
2. An **ExportOrderReport** use case orchestrating two adapters for **truly supported formats**.
3. A shared interface/strategy, if multiple formats have a stable enough output contract to unify without a pile of flags.

There is no obligation to return to the exact registry model from section 4. **Adding a real variant does not prove the original speculative design was optimal**; sometimes the real differences make that abstraction unsuitable.

## 6. Why Can Speculative Design Hinder the Future?

It sounds paradoxical: the goal is easy extensibility, yet in practice premature generalization can make extending **harder**. The reason is that the structure is already locked into an unverified variation model.

### 6.1. Guessing the Wrong Axis of Change

The team assumes the **file format** will vary, so they build **ReportPlugin** by format. Yet the actual future requirements might be:

- CSV needs to run on large datasets via streaming.
- Some report types require column-level authorization.
- Customers want scheduled exports and a download link after the job finishes.
- Files need to be encrypted and stored in temporary storage instead of returned directly.

These changes concern **volume, permissions, processing workflows, or infrastructure**, not just format. An interface **render(rows): string | Uint8Array** that forces the entire result to be built in memory can become a barrier to streaming. The team then has to replace the very abstraction built to "future-proof" the system.

### 6.2. Every Caller Must Accept an Overly Broad Contract

An API taking **ReportOptions** with many optional fields forces callers to know **which combinations are supported**, which fields are ignored, and what errors can occur. When only CSV is exported, most combinations are meaningless. The more invalid states that can be represented, the more validation and documentation are needed to prevent misuse.

### 6.3. Adding Layers Increases Reading Cost

A small change request may have to pass through a factory, registry, abstract class, and implementation. An increased number of files or navigation steps does not automatically cause bugs, but it is a real cost if each layer fails to establish a useful contract or reduce coupling. **A useful abstraction must save cognitive effort or change cost compared to not having it.**

### 6.4. Unused Parts Still Have a Cost

Unused code may still require:

- Type-checking/testing and updates when libraries are upgraded.
- Reading and reviewing security, dependencies, and error handling.
- Documentation for options, modes, and extension points.
- Compatibility protection if the API has been exposed externally.
- Review effort when modifying shared structures.

**Cost does not mean every unused piece of code must be deleted.** Sometimes a capability is an already-published future contract. However, parts with no consumers and no clear technical rationale are strong candidates for investigation.

## 7. Other Common Examples

### 7.1. A Generic Repository for Every Entity

~~~ts
interface GenericRepository<T, TId, TFilter> {
  findById(id: TId): Promise<T | null>;
  findAll(filter?: TFilter): Promise<T[]>;
  save(item: T): Promise<void>;
  delete(id: TId): Promise<void>;
  upsert(item: T): Promise<void>;
}
~~~

If there is currently only a flow to read an Order by ID, an **OrderReader.findById()** contract may be more suitable. **GenericRepository** can force entities that do not allow deletion, have no arbitrary search, or require custom transactions to implement meaningless methods.

However, a persistence infrastructure with many entities and genuinely uniform CRUD can benefit from a generic interface. You must distinguish **technical infrastructure APIs** from **business contracts**.

### 7.2. "For Later" Configuration in the Domain

~~~ts
type PricingOptions = {
  useExperimentalTaxEngine?: boolean;
  futureDiscountStrategy?: string;
  allowAlternativeRounding?: boolean;
};
~~~

If those three options are not yet permitted in the product, putting them into the signature can mislead callers into thinking all modes are valid. When a real requirement appears, the team can create a **PricingPolicy** named after the rule instead of forcing callers to pass hard-to-control flags.

### 7.3. A Plugin Framework Inside a Closed Application

A module registers handlers by string key and loads modules dynamically, yet every plugin is bundled with the application, there is no alternative configuration, and there are no external consumers. If done merely to avoid a direct call, the plugin mechanism may be overengineering.

Conversely, a system with **real third-party developed plugins**, requiring permission control, versioning, and sandboxing, has a registry/plugin interface as a core capability rather than premature generalization.

### 7.4. An Event Bus Just to Call One Synchronous Handler

If **placeOrder()** publishes an internal event and the single handler immediately calls a function in the same process—with no need for transaction separation, auditing, or asynchrony—the call path can be harder to observe than a direct call. However, events may be necessary if multiple independent consumers, eventual consistency boundaries, or retries actually exist. Do not replace an event with a direct call without verifying **ordering, errors, and reliability**.

## 8. Distinguishing from Nearby Code Smells

| Concept | Core Focus | How to Distinguish |
| --- | --- | --- |
| **Speculative Generality** | Building capabilities for variants without evidence | "Does this capability serve an existing requirement or a guessed future?" |
| **Duplicate Code** | The same snippet or knowledge represented in multiple places | "Do the duplicates truly share the same reason to change?" |
| **Premature DRY / Wrong Abstraction** | Merging existing cases that **do not share semantics** | "Are existing callers forced to share a wrong abstraction?" |
| **Middle Man / Lazy Class** | A class carrying little responsibility, mainly forwarding calls | "Would removing it lose a contract, invariant, or boundary?" |
| **Large Class** | A class with multiple responsibilities or reasons to change | "Which decisions have been lumped into an uncohesive place?" |
| **Long Method** | A function too long or complex for its purpose | "Are there independent steps worth extracting, or would splitting fragment the flow?" |

**Common mistake:** seeing an interface with one implementation and immediately concluding **Speculative Generality**. Having an interface is a structural matter; to identify a smell you must look at **purpose, contract, consumers, and known risks**. Similarly, two classes with similar names may cause Duplicate Code, but that does not automatically mean premature generalization.

### 8.1. Causal Relationships Are Only Hypotheses

Premature generalization **can** lead to **Large Class** when an engine supports too many modes, **Long Method** when branch-selection logic grows ever longer, **Feature Envy** when a generic helper inspects concrete objects deeply, and **Shotgun Surgery** when changing one requirement forces updates to interface/registry/factory/implementation simultaneously. However, you cannot assume all of these happen in every case; verify against actual code and changes.

## 9. When Is an Extension Point Justified to Keep?

A small abstraction can still be necessary right from the start. Common justified cases include:

### 9.1. Domain–Infrastructure Boundary

~~~ts
type CaptureRequest = Readonly<{
  orderId: string;
  amountCents: number;
}>;

type CaptureResult = Readonly<{
  providerReference: string;
}>;

interface PaymentGateway {
  capture(request: CaptureRequest): Promise<CaptureResult>;
}

class CheckoutService {
  constructor(private readonly gateway: PaymentGateway) {}

  async capturePayment(request: CaptureRequest): Promise<CaptureResult> {
    return this.gateway.capture(request);
  }
}
~~~

Even with **only one payment provider**, the **PaymentGateway** interface can be useful because it shields the domain/application from the vendor SDK, protocol, errors, and integration testing. It serves an **existing technical boundary**, not necessarily an assumption that "there will be ten providers later."

Note: an interface **does not by itself handle idempotency, security, or distributed transactions**; those requirements must be designed into the payment flow separately. Do not create an interface solely to make test doubles easier to write: also examine actual dependencies and suitable testing approaches.

### 9.2. Committed Multi-Tenant, Locale, or Protocol Requirements

If the product already supports Vietnamese and English with different display rules, a locale strategy is a real requirement. If the roadmap has a contractual commitment and integration with a second API shipping in the same release, preparing a boundary can be reasonable even if the second implementation is not finished yet. **The level of evidence and timing of use** matter more than whether the variant is already in production.

### 9.3. Safety, Compliance, and Operational Constraints May Require Preparation

A single interface or adapter remains useful if it helps control secrets, access permissions, auditing, transactions, retries, timeouts, or failure recovery. Those responsibilities are current needs. Do not remove an important boundary just to achieve a lower class count.

### 9.4. A Public Framework That Is Actually the Product

If the team's product **itself is an SDK/plugin platform**, extension points are a primary requirement. Extensibility has known consumers or public contracts, requiring versioning and compatibility tests. That is not the same situation as an application that only exports internal CSVs.

## 10. Gathering Evidence Before Concluding

Investigate a suspect abstraction with the following questions:

1. **Who is actually using it?** Are there runtime consumers, public APIs, contract tests, or external plugins?
2. **What was the original requirement?** Was it approved with a release timeline, or just an idea in a meeting?
3. **What variants exist today?** Do they differ in behavior, data, and responsibilities, or only in naming?
4. **What would be lost if removed?** Dependency boundaries, invariants, permissions, transactions, retries, protocols, or contracts?
5. **What does change history say?** Are flags/hooks used or added only "just in case"? Must a small change touch multiple layers?
6. **Where does real extensibility lie?** A new provider, new format, streaming, or permissions? Does the current structure match the axis of change that actually appeared?
7. **What are the migration risks?** Do external consumers depend on the old schema, interface, or configuration?
8. **Do the simplification benefits outweigh the costs?** Would it touch stable code, areas lacking tests, or risky integrations?

### 10.1. Metrics to Use as Signals

| Signal | Helps Answer | Limitations |
| --- | --- | --- |
| Number of real implementations of an interface | Does an axis of variation already exist? | A single implementation can still form a useful boundary |
| Number of methods or options with no callers | Are there "reserved" capabilities? | Could be a public API used by external consumers |
| Call depth and number of forwarding layers | Is navigation overhead to core behavior high? | Each layer might protect a real responsibility |
| Number of mode/strategy branches | Does the generic API allow invalid states? | A real dispatcher may legitimately need many branches |
| Commit history adding hooks/flags | Which requirement did the demand come from? | Commits do not always record context |
| Files that frequently change together | Does a small change spread across classes due to structure? | Multi-file edits can be valid for external protocols |
| Review time and regression bugs | Does the abstraction make changes costlier? | Influenced by experience and requirement difficulty |
| Testing and operational effort | Must unused states/branches be maintained? | Fallback tests can be a legitimate contractual duty |

**There are no universal thresholds** such as "an interface with one implementation must be deleted," "over three layers is overengineering," or "no callers means dead code." Metrics must be placed alongside contracts, history, and design rationale.

## 11. Process for Reducing Excess Generalization Without Changing Behavior

### Step 1. Pick a Concrete Maintenance Task

For example: "Rename a CSV column" or "Add validation for valid total cents." Trace the path from the use case to where actual processing occurs, and note the parts that do not help solve the task.

### Step 2. Verify Contracts and Users

Search for plugin registrations, reflection/dynamic loading, dependency injection, configuration, public APIs, and external consumers. A single implementation in the repo does not guarantee **no users exist via a public extension point**.

### Step 3. Write Characterization Tests for Accepted Behavior

Record outputs, errors, side effects, and call order. If the code lacks tests, write characterization tests through the API in use, not just registry internals. For CSV, test column contents, ordering, CRLF, empty data, and invalid rows.

### Step 4. Identify What to Keep vs. What Only Serves Assumptions

Keep currency validation, access control, data limits, and committed API interfaces. Consider removing **ReportRegistry**, unused **ReportOptions**, and unsupported formats if they are not external contracts.

### Step 5. Refactor Incrementally

- **Inline Class/Inline Function** for forwarding layers with no responsibility.
- **Collapse Hierarchy** if a single-branch hierarchy exists only for a speculative future.
- **Remove Parameter** when a parameter is unused and not part of a required public contract.
- **Remove Dead Code** for branches/hooks genuinely without consumers.
- **Rename Method** to **exportOrdersCsv** if a specific name expresses the behavior accurately.
- **Keep the adapter/port** if it isolates an existing infrastructure dependency.

Do not apply every technique like a checklist. Choose the **smallest change sufficient to improve the boundary**, avoiding a PR that deletes half an architecture while simultaneously altering business policy.

### Step 6. Migrate Callers and Handle Compatibility

If **exportOrders(rows, {format: "csv"})** is a public API, replacing it directly with **exportOrdersCsv(rows)** can break clients. You can keep a temporary forwarding facade for the old version, announce deprecation, and migrate consumers one by one. Remove code only when there is evidence it is no longer needed or a versioning plan has been executed.

### Step 7. Read the Diff, Test, and Re-measure

Run type-checking, unit tests, and relevant integration/contract tests. Re-measure the task from step 1: are there fewer places to understand now? Are important boundaries intact? Are errors and edge-case data preserved? If simplification increased infrastructure coupling or dropped safety checks, reconsider.

## 12. Before/After Verification Test Example for CSV Functionality

For the simplified **exportOrdersCsv** function, an illustrative test:

~~~ts
import assert from "node:assert/strict";

assert.equal(
  exportOrdersCsv([
    { orderId: "ORD-A1B2C3", totalCents: 12_500 },
    { orderId: "ORD-D4E5F6", totalCents: 0 }
  ]),
  "order_id,total_cents\r\n" +
  "ORD-A1B2C3,12500\r\n" +
  "ORD-D4E5F6,0"
);

assert.equal(exportOrdersCsv([]), "order_id,total_cents");

assert.throws(
  () => exportOrdersCsv([
    { orderId: "INVALID", totalCents: 1_000 }
  ]),
  /INVALID_REPORT_ROW/
);

assert.throws(
  () => exportOrdersCsv([
    { orderId: "ORD-A1B2C3", totalCents: -10 }
  ]),
  /INVALID_REPORT_ROW/
);
~~~

This test protects several observable behaviors, not full system compatibility. In a real application, you must verify download encoding, HTTP headers, UTF-8 BOM if required by contract, filename, export permissions, personal data handling, and infrastructure errors.

**Important note:** do not alter the CSV algorithm or change report formatting rules at the same time simply because you are removing the registry. If simplification needs to switch from string to streaming for large files, that is a **separate contract and execution change** that must be explicitly specified and verified.

## 13. Relation to Other Code Smells and Remediation Direction

| Code Smell | What Can Speculative Generality Create or Hide? | Verify Before Acting |
| --- | --- | --- |
| **Long Method** | A "generic" dispatcher with many branches for hypothetical formats/strategies | Which branches are real needs, and which have never been called? |
| **Large Class** | **UniversalProcessor** accumulating options and methods for imagined futures | Which reasons to change actually exist for this class today? |
| **Duplicate Code** | Trying to build a shared framework before multiple cases exist, or duplicating rules to avoid the framework | Do the copies belong to the same knowledge or only look syntactically similar? |
| **Feature Envy** | A generic helper needing to inspect deep data of multiple domains to handle every exception | Which object/policy actually owns the behavior? |
| **Shotgun Surgery** | Changing one case forces updating interface, base class, registry, factory, config, and implementation | Are there layers that merely forward, or are multi-file edits due to a valid external contract? |

**Example:** if renaming a CSV column requires editing the **ReportPlugin** interface, an unused registry, three reserved option types, and the formatter, that is a signal of a structure propagating change. However, updating tests, API serializers, and documentation together **is not automatically** Shotgun Surgery; some co-updates are normal responsibilities of a protocol change.

### 13.1. Combining with Timely DRY

Premature generalization differs from **wrongly merging existing rules**. With Speculative Generality, many variants have never been implemented; with a **wrong abstraction caused by premature DRY**, multiple real snippets are merged because they look similar in form despite differing in meaning. Both mistakes can appear together: a framework is built for hypothetical cases, and then every real case is forced into that framework.

The common direction remains **finding the right knowledge and decision owner**, though concrete actions differ. Sometimes hooks should be removed, sometimes policies should be separated, and sometimes an adapter should be kept because the boundary already provides value.

## 14. Misconceptions to Avoid

**"An interface with only one implementation is a smell."** Not necessarily. It could be a port for a payment gateway or an important security boundary. Examine purpose and consumers before removing it.

**"YAGNI means no tests or validation are needed."** False. Current requirements still must be implemented accurately, safely, and maintainably. Not writing unneeded capabilities is completely different from skipping necessary checks.

**"A design without plugin support cannot be extended."** Incorrect. A function with a clear responsibility can still be refactored into multiple strategies when real variants arrive. Evaluate the cost of changing when evidence exists.

**"Since we already wrote generic code, we should keep it so it isn't wasted."** This is the sunk-cost trap. If there are no consumers/contracts requiring it and the structure is slowing down changes, it can be removed in a verified way.

**"Whenever an option is unused, delete it immediately."** Do not. It might be a contract with an external SDK, a committed upcoming feature, or a configuration used via reflection/runtime invisible to static reference search.

**"If there is one unnecessary factory class, delete all interfaces and adapters."** Not necessarily. The factory may be redundant while the interface is a good boundary; choose the smallest change by responsibility.

**"Wait until three implementations exist before designing an abstraction."** There is no universal threshold. Two real variants may already suffice to show commonalities; a single interface can still have a present design justification. Base decisions on differences and contracts, not counts.

## 15. Analysis Exercises and Suggested Solutions

### Exercise 1. Should a "Reserved" Factory Be Kept?

~~~ts
interface LabelGenerator {
  makeLabel(orderId: string): string;
}

class StandardLabelGenerator implements LabelGenerator {
  makeLabel(orderId: string): string {
    return "ORDER-" + orderId;
  }
}

class LabelGeneratorFactory {
  create(): LabelGenerator {
    return new StandardLabelGenerator();
  }
}
~~~

**Hint:** If there is only one fixed label format, no provider boundary, and no upcoming variant, the factory may just add a forwarding layer. A **makeOrderLabel** function with a clear contract may suffice. If labels vary by locale, customer, or genuinely supported plugins, keeping strategy/factory can be reasonable. Check call sites, requirements, and tests first.

### Exercise 2. An Interface with One Implementation That Is Still Needed?

A system uses **PaymentGateway** to isolate the payment gateway SDK from the domain. Currently there is only one provider, with an adapter of about ten lines.

**Hint:** Insufficient basis to label it Speculative Generality. This may be a dependency boundary and integration-testing seam that currently provides value. Merging the SDK into the domain increases coupling and provider-change risk. Evaluate contracts, error handling, idempotency, and responsibilities before deciding.

### Exercise 3. From One CSV Requirement to Many Hypothetical Formats

The team creates **exportReport(format, pageSize, templateName, password)** even though only CSV was delivered and PDF/XLSX throw unsupported errors.

**Hint:** Separate the **existing** requirement (CSV export) from assumptions; identify which consumers actually pass the reserved parameters. If they are not part of a public contract, consider an **exportOrdersCsv** API accepting only the needed data. Keep content and format tests, and protect compatibility if the old API is already used externally.

### Exercise 4. When an Unexpected Requirement Arrives Along a Different Axis

After creating plugins by file format, the team receives a requirement to export CSV for one million rows via streaming and run it as a background job.

**Hint:** The **render(rows): string | Uint8Array** interface may be unsuitable because it forces building the full result in memory. The contract needs to be redefined around streaming, access permissions, runtime duration, errors, and storage. This demonstrates that anticipating formats does not guarantee the system is flexible for real requirements.

### Exercise 5. What Bug Could Deleting a Layer Cause?

A **ReportFacade** only calls **ReportService**, but the facade attaches audit logs and checks customer-data export permissions via middleware.

**Hint:** Do not delete it just because the method body is short. The boundary carries security and audit responsibilities; removing it requires an equivalent design and tests for access control, audit counts, and errors. Renaming to clarify responsibility may be needed rather than Inline Class.

### Exercise 6. What Needs Testing Before Collapse Hierarchy?

An **AbstractDiscountProcessor** has one subclass **DefaultDiscountProcessor**; the subclass overrides no logic. Many use cases instantiate the subclass via a DI container.

**Hint:** Check DI contracts, constructors, lifecycle, public references, reflection, and output tests; consider dropping the base class if it owns no invariant or boundary. It can become a concrete class with a compatibility adapter if needed. Do not change discount rates or policy logic in the same refactoring step.

### Exercise 7. Identifying via Real Changes

Across the last three releases, every PR adding an option to **UniversalExporter** served only CSV; PDF/XLSX still had no requirements and no consumers. Every PR had to edit types, the registry, factory, and plugin.

**Hint:** This is evidence worth investigating for Speculative Generality: the speculative parts widen the scope of modifications. Verify there are no dynamic/external consumers or binding contracts forcing it to stay, then try simplifying the API with tests to see if reading effort and layer count decrease. History shows **change propagation**, though it is not yet safe to delete without checking boundaries.

## 16. Decision Checklist

Before adding or removing an extension point, ask:

1. **What demand currently exists?** Are there user stories, consumers, contracts, or operational evidence?
2. **What are the real variants?** How many cases exist, and along what dimension do they differ?
3. **Who owns the rule?** Is the source of truth in domain, application, or infrastructure?
4. **What does the abstraction protect today?** Invariants, dependencies, protocols, safety, or just a prediction?
5. **If removed, what behavior changes?** Results, errors, ordering, side effects, API, transactions, security?
6. **If kept, what must be maintained?** Unused hooks, config, branches, tests, registry, and integrations?
7. **Is there a simpler option?** A clearly named function, small interface, single adapter, or moving logic to its owner?
8. **Are there tests and evidence to verify the decision?** Compare on real changes rather than guessing by intuition.

If the answer is "we built it because we **might** need it in the future" and no current contract or protected boundary is found, treat it as a **Speculative Generality hypothesis** to investigate. If demand and evidence are strong enough, keeping even a very small abstraction can still be justified.

## 17. Summary

**Speculative Generality** is generalizing **before sufficiently understanding real variants or changes**, forcing the software to carry interfaces, hierarchies, options, registries, or hooks that do not serve a clear need. It incurs reading, testing, and coupling costs and can sometimes make future expansion harder by guessing the wrong axis of change.

Start from **current requirements, responsibilities, and real contracts**, not from the fear of "what if we need this later." When real variants arrive, use them to identify commonalities and choose a fitting abstraction. When encountering excessive speculative structures, verify consumers and behavior, protect with tests, and consider **Inline Class, Collapse Hierarchy, Remove Parameter**, or deleting valueless code. At the same time, **keep boundaries that isolate infrastructure, protect invariants, ensure security, and preserve compatibility**.

A maintainable design is not the one with the most extension points, but one that is **clear enough to solve the current problem and simple enough to adjust when the real future arrives**.

# Control Coupling via Flags and Processing Directives

It is normal for a function to receive parameters so it knows what data to process. However, if a parameter is passed primarily to instruct the receiving component on which processing branch, algorithm, or internal action to choose, that relationship can create **control coupling**.

For example, the call `sendNotification(message, true)` does not explain what `true` describes. If it means "send urgently," the caller has to understand an internal processing rule of the notification service. When the service changes how it classifies priority levels or dispatches messages, callers may have to change accordingly. Loose-coupling design needs to clarify who owns the decision and limit how much code must know about that decision.

## 1. What Is Control Coupling?

Control coupling occurs when one component passes a value to another component whose meaning is to control the receiver's behavior. The receiver interprets that value and selects how to execute, usually via conditionals or branching.

For example:

~~~ts
renderReport(report, "PDF");
sendNotification(message, true);
processOrder(order, 2);
~~~

In these calls, the second or third parameter may be a directive:

- `"PDF"` instructs which report export method to choose.
- `true` instructs selecting a sending mode.
- `2` may represent a pre-agreed action or workflow.

The key point does not lie in the parameter's data type. A string, number, boolean, or enum can all act as control data. You need to look at **the meaning of the value and how the receiver uses it**.

Distinguish between two groups of parameters:

| Parameter Group | Meaning | Example |
|---|---|---|
| Data parameter | Supplies information the operation needs to process | `calculateTotal(items)`, where `items` is the list of items |
| Control parameter | Directs which behavior or processing branch the receiver must choose | `exportReport(report, "PDF")`, where the format determines the export algorithm |

A parameter can carry both data and control meaning depending on context. For example, `locale` may be business data stored with a profile, yet also act as a directive selecting output formatting. Therefore, classification should not be based solely on parameter name or type.

## 2. Common Manifestations

### Boolean Flags

Boolean flags are the most common form:

~~~ts
function sendNotification(message: string, urgent: boolean) {
  if (urgent) {
    // Select priority channel and process under urgent policy.
  } else {
    // Use normal sending workflow.
  }
}

sendNotification("Server needs inspection", true);
~~~

Someone reading the call site cannot easily tell what `true` means without opening the function definition or checking documentation. When modes such as scheduled delivery, acknowledged delivery, or fallback channel are added, the function may accumulate more flags. Callers have to understand how to combine them.

Switching to an object with named fields makes the call easier to read:

~~~ts
sendNotification(message, { urgent: true });
~~~

This style improves expression of intent, yet by itself does not eliminate control coupling. If the receiver still uses the flag to choose among multiple implementation branches that the caller must understand, the dependency relationship remains.

### Mode Codes or Conventional Values

A function may accept a number, string, or enum to choose how to process:

~~~ts
type ExportFormat = "pdf" | "csv" | "json";

function exportReport(report: Report, format: ExportFormat) {
  switch (format) {
    case "pdf":
      // Export PDF.
      break;
    case "csv":
      // Export CSV.
      break;
    case "json":
      // Export JSON.
      break;
  }
}
~~~

Enums or union types are better than magic numbers like `1`, `2`, `3`, because they clarify the valid set of values and help tooling catch errors. Even so, if the caller must know all internal branches to decide which value to pass, it can still be control coupling.

### Command Codes or Action Directives

A generic API sometimes accepts an action code and performs multiple operations:

~~~ts
type AccountAction = "lock" | "unlock" | "archive";

function updateAccount(account: Account, action: AccountAction) {
  switch (action) {
    case "lock":
      // Lock account.
      break;
    case "unlock":
      // Unlock account.
      break;
    case "archive":
      // Archive account.
      break;
  }
}
~~~

The caller must know the action codes the function supports. When adding a new action, multiple places creating and passing that code may need updates. If each action has its own rules, permissions, or lifecycle, a single function taking a generic command code can obscure important differences.

### Multiple Coordinated Flags

Multiple booleans create state combinations. For example, two flags `urgent` and `silent` produce four combinations; if only some combinations are valid, the function must validate and report errors itself. As the number of flags grows, the number of combinations grows rapidly, making the contract hard to understand and test.

~~~ts
sendNotification(message, {
  urgent: true,
  silent: true,
  retry: false
});
~~~

If a combination makes no business sense, the API should prevent representing it or turn the choice into a named concept with clear rules.

## 3. Why Control Coupling Can Hurt Maintainability

The issue is not that every conditional branch is bad. The issue is that the caller has to know too much about how the receiver organizes behavior.

**Decisions become scattered.** Multiple callers choose modes based on their own understanding. When policy changes, each site may need updating and can easily apply rules inconsistently.

**Implementation details leak across the boundary.** Publicly exposing flags such as `useFastPath`, `skipCache`, or `retryInternally` can force callers to know about internal optimizations or mechanisms. When the implementation changes, the contract is dragged along.

**Call-site meaning is unclear.** Positional boolean values often fail to express intent. Arbitrary numeric or string command codes are also prone to typos or mispassing.

**State combinations are hard to control.** Multiple independent flags can produce invalid, contradictory, or undefined combinations.

**Testing and extension are costly.** Adding a mode requires reviewing branches, combinations, and callers. If callers also decide policy themselves, the consistency of those decisions must be tested too.

**Responsibilities are hard to separate.** Callers may know too deeply how the receiver processes work; the receiver must support many options without clarity on which belong to business policy and which are merely technical details.

A practical warning sign is when a reader must open the receiving function's code just to understand the meaning of a call. That is a signal to review the contract and where the decision is placed.

## 4. Example: From Control Flags to Processing Strategies

Suppose an application needs to export reports in multiple formats. The initial version uses a function that accepts a format and selects the export method itself:

~~~ts
type Report = {
  title: string;
  rows: Array<Record<string, string | number>>;
};

type ExportFormat = "pdf" | "csv";

class ReportService {
  async export(report: Report, format: ExportFormat): Promise<Uint8Array> {
    if (format === "pdf") {
      return this.exportPdf(report);
    }

    return this.exportCsv(report);
  }

  private async exportPdf(report: Report): Promise<Uint8Array> {
    // Details for generating PDF document.
    return new Uint8Array();
  }

  private async exportCsv(report: Report): Promise<Uint8Array> {
    // Details for converting data to CSV.
    return new Uint8Array();
  }
}
~~~

This design can be acceptable if two formats are a small, stable choice belonging appropriately to **ReportService**. But when each format requires its own libraries, configuration, error handling, and lifecycle, the service class both coordinates reports and must know every export algorithm. Callers must also know which formats this class supports.

The algorithms can be moved behind a strategy contract:

~~~ts
interface ReportExporter {
  export(report: Report): Promise<Uint8Array>;
}

class PdfReportExporter implements ReportExporter {
  async export(report: Report): Promise<Uint8Array> {
    // Details for generating PDF document.
    return new Uint8Array();
  }
}

class CsvReportExporter implements ReportExporter {
  async export(report: Report): Promise<Uint8Array> {
    // Details for converting data to CSV.
    return new Uint8Array();
  }
}

class ReportService {
  constructor(private readonly exporter: ReportExporter) {}

  export(report: Report): Promise<Uint8Array> {
    return this.exporter.export(report);
  }
}
~~~

At the application assembly point, the initializer chooses the appropriate implementation and injects it into the service:

~~~ts
const exporter: ReportExporter = new PdfReportExporter();
const reportService = new ReportService(exporter);

const file = await reportService.export(monthlyReport);
~~~

**ReportService** knows only the report export contract. It does not need to inspect formats or know PDF and CSV libraries. To use CSV, the application provides **CsvReportExporter**. A strategy can be replaced with a fake object in tests without modifying the service.

In a real application, a format request may come from an HTTP request. The controller or application layer can validate the input value and map it to a registered strategy. That mapping belongs at the request-ingestion boundary; business components should not each parse format strings and instantiate exporters themselves.

For example, a strategy selector can accept a format value from an external request:

~~~ts
class ReportExporterRegistry {
  constructor(
    private readonly exporters: Record<ExportFormat, ReportExporter>
  ) {}

  get(format: ExportFormat): ReportExporter {
    return this.exporters[format];
  }
}

const registry = new ReportExporterRegistry({
  pdf: new PdfReportExporter(),
  csv: new CsvReportExporter()
});

const selectedExporter = registry.get(requestedFormat);
const reportService = new ReportService(selectedExporter);
~~~

In this example, choosing a format still exists because it is a user requirement. What changed is that the decision is handled at the proper boundary, while the business service depends on the strategy contract. If the format is not an option the user is allowed to decide, the request-handling layer can pick the policy itself based on context instead of accepting an arbitrary directive.

## 5. Alternative Design Approaches

There is no single replacement for every flag. Choose based on the nature of the decision, number of behaviors, and where rule ownership resides.

### Separate Operations When Behaviors Differ Clearly

If there are two stable, easy-to-understand cases, two separate methods can express intent better than a boolean:

~~~ts
reportService.exportSummary(report);
reportService.exportDetailed(report);
~~~

This fits when the two operations are two distinct, meaningful public capabilities. However, avoid creating dozens of methods just to replace every minor option. If the difference is merely simple configuration, a named options object may be easier to maintain.

### Use Strategy or Polymorphism When Algorithms Are Interchangeable

When multiple algorithms fulfill the same goal through a shared contract, Strategy allows supplying the right algorithm from the outside. Users of the contract do not need to know concrete classes.

This is useful when each strategy can evolve, be tested, or be swapped independently. It comes with the cost of adding interfaces, implementation classes, and dependency wiring. If there is only one small, rarely changing branch, a new abstraction may make the code harder to follow than the benefit it provides.

### Encapsulate Policy in a Named Object

A policy object can express a group of related rules:

~~~ts
interface RetryPolicy {
  shouldRetry(attempt: number, error: Error): boolean;
}

class BoundedRetryPolicy implements RetryPolicy {
  constructor(private readonly maxAttempts: number) {}

  shouldRetry(attempt: number, error: Error): boolean {
    return attempt < this.maxAttempts;
  }
}
~~~

The component performing the work depends on **RetryPolicy**. The configurator can choose an appropriate policy. That way, decision logic is consolidated in one place and can be tested independently. A policy should represent a stable, meaningful concept; avoid creating an interface just to wrap a simple boolean.

### Use Command When a Request Is an Independent Action

If a request can be queued, recorded, retried, or processed later, it can be represented as a command object:

~~~ts
type ArchiveAccountCommand = {
  accountId: string;
  requestedBy: string;
  reason: string;
};

interface CommandHandler<TCommand> {
  handle(command: TCommand): Promise<void>;
}
~~~

A Command describes an intent with clear data and semantics. The handler is responsible for executing the command. This is helpful for workflows with their own lifecycle, but unnecessary for ordinary function calls. If a command object merely carries a flag like `{ enabled: true }`, adding an abstraction layer may create no value.

### Use an Options Object for Simple Configuration

An options object avoids long positional parameter lists and names choices clearly:

~~~ts
type RenderOptions = {
  includePageNumbers?: boolean;
  pageSize?: "A4" | "Letter";
};

renderDocument(document, {
  includePageNumbers: true,
  pageSize: "A4"
});
~~~

This fits when fields are genuinely public configuration and can be combined validly. Establish clear defaults, validate values, and prevent contradictory combinations. Changing positional booleans into an object does not automatically eliminate control coupling; it only improves expressiveness and contract management.

## 6. Deciding Where to Place Decisions

When encountering a flag or directive, ask who has sufficient information and responsibility to make the decision.

- If the decision is a business rule, place it in the component that owns that rule.
- If the decision depends on application configuration or deployment environment, place it in the configuration layer or application composition point.
- If the decision comes from a valid user choice, validate it at the request-intake boundary and map it to supported behavior.
- If the decision selects an interchangeable algorithm, consider Strategy or an equivalent abstraction.
- If the decision is an operation with its own lifecycle, consider Command and handler.

The caller should not always lose the ability to choose. A library API may need to expose multiple modes because that is the purpose of the API. In that case, publish choices as an intentional contract, use meaningful names, constrain valid values, and document behavior. Avoid letting callers control details only the implementing component should know.

A directive must also never replace authorization checks. For example, passing `isAdmin: true` from a UI is not proof that a user has admin rights. The component performing the operation must verify identity and permissions from a trusted context before allowing the action.

## 7. Testing Contracts with Flags and Directives

Tests need to verify the public meaning of each mode and the boundaries of the contract.

1. **Test each valid option:** verify that every mode produces the promised behavior and result.
2. **Test invalid values:** verify that unknown, missing, or unsupported inputs are handled clearly.
3. **Test combinations:** if there are multiple options, verify valid combinations and ensure invalid combinations are rejected or follow deterministic rules.
4. **Test defaults:** verify behavior when the caller omits options.
5. **Test boundaries:** verify that the intake layer maps external requests to the right strategy or policy.
6. **Contract-test strategies:** verify that all alternative implementations fulfill the same promises for inputs, outputs, and errors.

For example, when **ReportService** receives **ReportExporter**, unit tests can pass a fake exporter to confirm the service forwards the report properly and returns the exporter's result. Separate tests for each exporter verify that PDF or CSV content is generated properly. The two kinds of tests protect two different parts of responsibility.

Avoid locking tests to whether the internals use `if`, `switch`, or a particular concrete class. What needs to be tested is the behavior promised by the public contract. If the implementation changes while behavior remains correct, consumer tests generally should not need to change.

## 8. Process for Reviewing a Control Parameter

When encountering a function that accepts a flag or mode code, you can review it using these steps:

1. **Read the parameter's meaning:** does it describe data to process or instruct which way to process?
2. **Trace branches in the receiver:** what behaviors does the value control, and does it expose internal details?
3. **Find decision ownership:** is the caller genuinely responsible for choosing that behavior?
4. **Assess stability:** are the choices a durable part of the public contract?
5. **Check combinations:** do flags create contradictory or hard-to-explain states?
6. **Choose an expression:** keep a named parameter, split operations, or use Strategy, policy, or Command depending on need.
7. **Test the boundary:** verify options, defaults, errors, and alternative implementations against the contract.

The following table helps guide an initial decision:

| Situation | Design Direction to Consider |
|---|---|
| A small, stable option meaningful to callers | Keep a named parameter or options object with clear documentation |
| Two clearly distinct public operations that rarely change | Split into separate methods |
| Multiple algorithms serving one goal | Strategy or polymorphism through a contract |
| Decision rule needing independent configuration and testing | Injected policy object |
| Action needing queuing, logging, or retrying | Command and handler |
| Flag controlling implementation details callers do not need to know | Move decision into the implementation owner or proper assembly layer |

## Conclusion

Control coupling appears when a caller passes a flag, mode code, or directive for a receiver to choose a processing branch. This design is sometimes appropriate for a small, stable contract, but becomes hard to maintain when it exposes internal details, scatters policies, or creates many state combinations. Identify who owns the decision, express choices through meaningful contracts, and apply separate methods, Strategy, policy objects, Dependency Injection, or Command when they solve the right problem. Testing at boundaries helps ensure parties collaborate according to promised behavior when implementations change.

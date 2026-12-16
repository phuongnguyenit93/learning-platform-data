# Evaluating Multi-Purpose Methods Driven by Flags or Modes

An API exposes `processInvoice(invoice, mode, notify, dryRun)`. When `mode` is `PREVIEW`, the method only calculates and returns a preview. When `mode` is `ISSUE`, it writes the invoice to the database. When `notify` is `true`, it sends an email; when `dryRun` is `true`, it skips certain writes. Every time a new mode is added, developers add more conditional branches, alter the return type, update tests, and must figure out which flag combinations are permitted.

This is a sign of a **multi-purpose method driven by flags or modes** (*flag arguments / mode parameters*). One method is taking on multiple responsibilities or workflows and using parameters to decide which branch executes. Callers must know **internal flag meanings**, avoid invalid combinations, and anticipate hidden side effects.

Not every flag parameter is a code smell. Parameters like `sortDirection`, `includeArchived`, or `locale` can describe valid data/options for a single operation. Investigate when a parameter **changes the nature of the work, result contract, permissions, state, or side effects**. The goal is not deleting every boolean; the goal is letting the API express true intent and keeping distinct workflows in the right places.

This lesson belongs to the **API and Control Flow** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches identifying code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, uncovering risks in responsibility and maintainability, verifying with context, tests, and metrics, and choosing appropriate refactorings instead of mechanical edits. This lesson focuses on **evaluating multi-purpose methods driven by flags or modes**: how to recognize them, distinguish valid options from separate workflows, verify with tests, and choose the right refactoring technique.

## Learning objectives

After this lesson, you will be able to:

1. Explain flag arguments, mode parameters, and **Boolean blindness**.
2. Distinguish data-configuration parameters from parameters selecting a different workflow.
3. Recognize signs such as large branches, invalid flag combinations, changing return types, and mode-dependent side effects.
4. Evaluate methods using callers, contracts, permissions, transactions, errors, and change history.
5. Choose among **Rename/Extract Method, Replace Parameter with Explicit Methods, Introduce Parameter Object, Strategy, State, Command**, or keeping a flag when it truly represents a valid option.
6. Write tests for each behavior and side effect, not just return values.
7. Migrate legacy APIs safely, maintain compatibility, and verify whether responsibilities have been properly separated.

## 1. What are flag arguments and mode parameters?

A **flag argument** is a parameter that toggles a behavioral branch, usually a boolean:

~~~typescript
function renderInvoice(invoice: Invoice, includeTax: boolean): string {
  // ...
}
~~~

A **mode parameter** is a parameter selecting one of several execution modes, usually an enum/string union:

~~~typescript
type InvoiceMode = "PREVIEW" | "ISSUE" | "REISSUE";

function processInvoice(invoice: Invoice, mode: InvoiceMode): InvoiceResult {
  // ...
}
~~~

Both can be valid. A boolean can express a real data property, such as `includeArchived` in a query. A mode can also be a valid domain choice, such as compression modes `FAST`/`BALANCED`/`SMALL`. The smell appears when a parameter **controls distinct responsibilities** or forces callers to know implementation details.

### 1.1. Why booleans easily obscure intent

Consider the call:

~~~typescript
processInvoice(invoice, true, false);
~~~

Readers must look up the definition to know what the first boolean means and what the second boolean means. This is **Boolean blindness**: the data type says only `true/false`, not intent. Better naming helps:

~~~typescript
processInvoice(invoice, {
  isPreview: true,
  sendEmail: false
});
~~~

Yet switching from positional booleans to an options object **only improves readability**; it does not solve the underlying issue if the method still executes unrelated workflows.

### 1.2. A flag does not automatically mean a smell

| Parameter | Typical role | Verification question |
| --- | --- | --- |
| `includeArchived: boolean` | Filter additional data in the same query | Do results share the same contract and side effects? |
| `sortDirection: "ASC" \| "DESC"` | Choose sort order | Does it change only ordering or the workflow? |
| `locale: Locale` | Choose formatting | Does it share the same presentation responsibility? |
| `dryRun: boolean` | May alter data writes and side effects | Do callers need two separate workflows? |
| `isAdmin: boolean` | May hide authorization decisions | Who verifies permissions, and do permissions need different context? |
| `mode: "PREVIEW" \| "ISSUE"` | May choose pure calculation vs. side-effecting issuance | Do both modes share the same postconditions? |
| `retry: boolean` | May toggle a different error/side-effect strategy | Does retry belong to caller, policy, or transport? |

Never decide solely by parameter type. **Behavioral semantics** is the criterion.

## 2. When is a method executing multiple workflows?

A multi-mode method warrants investigation when its branches differ in one or more ways:

1. **Purpose:** previewing, issuing, cancelling, and refunding are different use cases.
2. **Side effects:** one branch only reads, while another writes DB, sends email, or emits events.
3. **Postconditions:** one produces a draft, while another creates a legally issued document.
4. **Permissions:** one needs view access, while another needs approval rights.
5. **Errors:** one returns validation errors, while another can hit conflicts or provider timeouts.
6. **Return type:** one returns a preview, while another returns a persisted ID.
7. **Lifecycle:** one runs synchronously, while another starts an asynchronous workflow.
8. **Reasons to change:** one mode changes for preview rules, while another changes for issuance processes.

A strong signal is that callers usually pass **a constant literal** for the flag and each caller uses only one branch—for instance, every call site invokes `processInvoice(..., "PREVIEW")` or `processInvoice(..., "ISSUE")`. That indicates the API forces callers to pass a mode to a method that could be split into two use cases.

### 2.1. Signs in source code

- A boolean parameter is checked directly across multiple `if` statements.
- An enum/string mode controls several large blocks.
- Branches execute in one mode and are skipped in others.
- Return objects contain many optional fields because each mode returns a different shape.
- The method has a generic name like `process`, `handle`, or `execute` yet does many jobs.
- Invalid flag combinations exist, such as `preview && sendEmail`.
- Tests require vastly different setups for the same method.
- Adding a new mode forces edits across many callers and tests.

Not all signs need to appear together. Examine **the degree of divergence in contract and responsibility**.

## 3. Before refactoring: one method previewing or issuing invoices

Suppose an application has these requirements:

- Users can **preview** an invoice before confirming.
- Upon confirmation, the system **issues** the invoice and persists a record.
- Issued invoices can optionally trigger customer notifications per use case.

Legacy code bundles both modes and notification into one method:

~~~typescript
type InvoiceLine = Readonly<{
  description: string;
  amountVnd: number;
}>;

type InvoiceInput = Readonly<{
  customerId: string;
  lines: readonly InvoiceLine[];
}>;

type InvoicePreview = Readonly<{
  customerId: string;
  lines: readonly InvoiceLine[];
  subtotalVnd: number;
  taxVnd: number;
  totalVnd: number;
}>;

type IssuedInvoice = InvoicePreview & Readonly<{
  invoiceId: string;
  issuedAt: string;
}>;

type InvoiceResult =
  | Readonly<{ kind: "PREVIEW"; preview: InvoicePreview }>
  | Readonly<{ kind: "ISSUED"; invoice: IssuedInvoice }>;

type InvoiceMode = "PREVIEW" | "ISSUE";

interface InvoiceRepository {
  save(invoice: IssuedInvoice): Promise<void>;
}

interface InvoiceMailer {
  sendIssuedInvoice(invoice: IssuedInvoice): Promise<void>;
}

function calculatePreview(input: InvoiceInput): InvoicePreview {
  const subtotalVnd = input.lines.reduce(
    (sum, line) => sum + line.amountVnd,
    0
  );
  const taxVnd = Math.round(subtotalVnd * 0.1);
  return {
    customerId: input.customerId,
    lines: input.lines.map(line => ({ ...line })),
    subtotalVnd,
    taxVnd,
    totalVnd: subtotalVnd + taxVnd
  };
}

async function processInvoice(
  input: InvoiceInput,
  mode: InvoiceMode,
  sendEmail: boolean,
  dependencies: {
    repository: InvoiceRepository;
    mailer: InvoiceMailer;
    now: () => string;
    createId: () => string;
  }
): Promise<InvoiceResult> {
  const preview = calculatePreview(input);

  if (mode === "PREVIEW") {
    if (sendEmail) {
      throw new Error("Cannot email an invoice preview");
    }
    return { kind: "PREVIEW", preview };
  }

  const invoice: IssuedInvoice = {
    ...preview,
    invoiceId: dependencies.createId(),
    issuedAt: dependencies.now()
  };

  await dependencies.repository.save(invoice);

  if (sendEmail) {
    await dependencies.mailer.sendIssuedInvoice(invoice);
  }

  return { kind: "ISSUED", invoice };
}
~~~

The code contains a legitimate shared part: `calculatePreview` is a pure calculation usable by both preview and issue. Yet `processInvoice` coordinates **two use cases** plus an email option. It must handle:

- Preview mode must not write data.
- Issue mode must generate an ID and issuance timestamp.
- Preview must not send email.
- Issue may or may not send email.
- Save failures differ from email failures.
- Return type varies by mode.

### 3.1. The problem is not merely having two branches

A function with two small branches is not automatically a smell. The issue is that **each branch represents a different contract**:

| Property | `PREVIEW` | `ISSUE` |
| --- | --- | --- |
| Purpose | Compute preview output | Issue an invoice |
| Database write | No | Yes |
| Generate invoice ID | No | Yes |
| Has issued timestamp | No | Yes |
| Can send email | No | Optional |
| Key errors | Invalid input | Invalid input, conflict, persistence |
| Result | `InvoicePreview` | `IssuedInvoice` |

Callers wanting a preview must know `mode`. Callers wanting to issue must also know `mode`. A generically named API forces callers to understand modes just to invoke it correctly.

### 3.2. Are parameter combinations valid?

With two modes and one boolean, there are four combinations:

| `mode` | `sendEmail` | Meaning | Valid? |
| --- | --- | --- | --- |
| `PREVIEW` | `false` | Preview | Yes |
| `PREVIEW` | `true` | Email an unissued draft | No |
| `ISSUE` | `false` | Issue without emailing | Yes |
| `ISSUE` | `true` | Issue and send email | Yes |

Part of the API contract must be spent **rejecting nonsensical combinations**. Adding another boolean like `dryRun` raises combinations to 8; three booleans give 8, four give 16. Not all combinations are valid or worth supporting.

### 3.3. Branching flow

~~~mermaid
flowchart TD
  START["processInvoice(input, mode, sendEmail)"] --> CALC["Calculate preview"]
  CALC --> MODE{"mode?"}
  MODE -->|PREVIEW| VALID{"sendEmail?"}
  VALID -->|Yes| ERROR["Throw: cannot email preview"]
  VALID -->|No| PREVIEW["Return PREVIEW"]
  MODE -->|ISSUE| CREATE["Generate ID and issuedAt"]
  CREATE --> SAVE["Save invoice"]
  SAVE --> NOTIFY{"sendEmail?"}
  NOTIFY -->|Yes| EMAIL["Send email"]
  NOTIFY -->|No| RETURN["Return ISSUED"]
  EMAIL --> RETURN
~~~

The diagram shows two primary flows and a secondary decision. If modes keep growing, control flow and test setups bloat quickly.

## 4. Distinguishing valid options from different workflows

A useful question:

> If this parameter were removed, could the method still express one cohesive business action?

And:

> Do two values of the parameter share the same preconditions, postconditions, errors, and side-effect kinds?

### 4.1. Example of valid data options

~~~typescript
type InvoiceQuery = Readonly<{
  customerId: string;
  includeArchived: boolean;
  sort: "NEWEST" | "OLDEST";
}>;

interface InvoiceReader {
  list(query: InvoiceQuery): Promise<readonly InvoiceSummary[]>;
}
~~~

`includeArchived` and `sort` adjust **the dataset/ordering** of the same read operation. They do not turn a query into issuing an invoice, create side effects, or alter the result type. Keeping these parameters is fine when semantics are clear.

### 4.2. Example of a mode expressing valid algorithmic trade-offs

~~~typescript
type CompressionLevel = "FAST" | "BALANCED" | "SMALL";

function compress(
  input: Uint8Array,
  level: CompressionLevel
): Uint8Array {
  // Select compression algorithm trade-off within the same contract.
  return compressionEngine.compress(input, level);
}
~~~

The modes differ in speed and size, yet share **the same goal, same output type, and same contract**. Keeping `mode` is fine if callers need to choose that trade-off.

### 4.3. Example of distinct workflows that should be split

~~~typescript
async function handleSubscription(
  subscription: Subscription,
  mode: "PREVIEW_RENEWAL" | "CHARGE_RENEWAL" | "CANCEL"
): Promise<unknown> {
  // Each mode has different permissions, side effects, results, and errors.
}
~~~

Previewing renewal, charging renewal, and cancelling are three use cases with different postconditions. A single `mode` turns the method into a **dispatcher for multiple commands**. Splitting use cases usually clarifies intent.

### 4.4. Decision table

| Question | Keeping parameter may fit | Consider splitting |
| --- | --- | --- |
| Same business purpose? | Yes | No |
| Same postconditions? | Yes | No |
| Same kind of side effects? | Yes | No |
| Changes only filters/formatting/trade-offs? | Yes | Not necessarily |
| Mixes data-writing and read-only branches? | Rarely | Usually split |
| Modes require different permissions? | Possibly if policy is explicitly declared | Usually split use cases |
| Different return types? | Possibly with a meaningful union | If reflecting distinct workflows |
| Callers usually pass one fixed mode? | May be redundant API | Strong signal to split |
| Many invalid parameter combinations? | No | Split or use mutually exclusive types |

## 5. Inspect call sites before changing the API

Do not refactor solely by reading the method body. Find **who calls it and what each caller intends**.

Example:

~~~typescript
// Quote controller
await processInvoice(input, "PREVIEW", false, deps);

// Issue command handler
await processInvoice(input, "ISSUE", true, deps);

// Internal batch issue
await processInvoice(input, "ISSUE", false, deps);
~~~

Three callers express two use cases:

- Quote controller only wants a **preview**.
- Issue command wants to **issue**.
- Batch job also wants to **issue**, without emailing directly.

Callers having to pass `"PREVIEW"`/`"ISSUE"` strings and booleans shows that **intent can live directly in use-case names**. Still, check whether any caller genuinely selects modes dynamically—such as an admin tool driven by configuration.

### 5.1. Build a caller matrix

| Caller | Mode passed | Other flags | Behavior caller needs |
| --- | --- | --- | --- |
| `QuoteController` | `PREVIEW` | `false` | Receive preview for display |
| `IssueInvoiceHandler` | `ISSUE` | `true` | Issue and request notification |
| `RenewalBatchJob` | `ISSUE` | `false` | Batch issue; notifications via batch channel |
| `AdminPreviewTool` | `PREVIEW` | `false` | Check pricing before approval |

If **each caller always passes a fixed combination**, the method may offer unnecessary generality. If one caller truly needs dynamic mode selection, inspect whether it is an intentional orchestrating use case or a sign of misplaced abstraction.

### 5.2. What to examine at callers

- Who decides the mode? Controller, domain, feature flag, config, or user?
- Is the flag selected from business input or technical detail?
- Must the caller check the mode before handling the result?
- Do any callers rely on a side effect that occurs in only one branch?
- Do any callers catch exceptions for invalid flag combinations?
- Do any tests mock the method and verify exact side-effect ordering?
- Does changing one mode force edits in callers using another mode?

**Callers usually reveal what abstraction is actually needed** better than the method name does.

## 6. Choosing a refactoring technique by root cause

Seeing a boolean does not mean splitting into classes automatically. Several options fit different causes:

| Technique | When to use | Expected outcome |
| --- | --- | --- |
| **Rename Parameter / Use Named Options** | Only intent clarity is needed | Reduces Boolean blindness |
| **Replace Parameter with Explicit Methods** | Each mode is a distinct action | Callers invoke methods by intent |
| **Extract Method** | One branch has pure, independent logic | Separates algorithms without necessarily splitting use cases |
| **Introduce Parameter Object** | Multiple inputs travel together with one meaning | Named input contract with validation |
| **Strategy** | Same action with interchangeable algorithms | Decouples algorithm from caller |
| **State** | Behavior depends on object lifecycle state | Each state manages valid transitions |
| **Command / Use Case Object** | Each request has distinct input, permissions, and side effects | Each command has one contract |
| **Separate Query from Modifier** | One mode reads, another mutates | Separates query from command |
| **Move Method** | Logic lives on the wrong object/module | Moves behavior to the right owner |
| **Replace Conditional with Polymorphism** | Stable, genuine behavioral variants exist | Reduces scattered conditionals while keeping contracts |

Choose techniques based on **differences in responsibility**, not parameter count.

## 7. Refactoring example: splitting Preview and Issue into two use cases

We preserve the shared pure calculation while separating the two workflows:

~~~typescript
interface InvoicePricing {
  calculate(input: InvoiceInput): InvoicePreview;
}

class DefaultInvoicePricing implements InvoicePricing {
  calculate(input: InvoiceInput): InvoicePreview {
    const subtotalVnd = input.lines.reduce(
      (sum, line) => sum + line.amountVnd,
      0
    );
    const taxVnd = Math.round(subtotalVnd * 0.1);
    return {
      customerId: input.customerId,
      lines: input.lines.map(line => ({ ...line })),
      subtotalVnd,
      taxVnd,
      totalVnd: subtotalVnd + taxVnd
    };
  }
}

class PreviewInvoice {
  constructor(private readonly pricing: InvoicePricing) {}

  execute(input: InvoiceInput): InvoicePreview {
    return this.pricing.calculate(input);
  }
}

interface InvoiceIssuer {
  issue(preview: InvoicePreview): Promise<IssuedInvoice>;
}

class IssueInvoice {
  constructor(
    private readonly pricing: InvoicePricing,
    private readonly issuer: InvoiceIssuer
  ) {}

  execute(input: InvoiceInput): Promise<IssuedInvoice> {
    const preview = this.pricing.calculate(input);
    return this.issuer.issue(preview);
  }
}
~~~

Both use cases have clear names and return types:

- `PreviewInvoice.execute()` returns only `InvoicePreview`.
- `IssueInvoice.execute()` returns `IssuedInvoice` and delegates issuance to `issuer`.

`InvoicePricing` is shared because the calculation is the same pure behavior. **Splitting use cases does not mean duplicating formulas.**

### 7.1. Orchestration and notification

Issuing an invoice can emit an `InvoiceIssued` event. A notification consumer handles the event and sends emails according to its own policy:

~~~typescript
type InvoiceIssued = Readonly<{
  eventId: string;
  invoiceId: string;
  customerId: string;
}>;

interface InvoiceTransaction {
  saveInvoiceAndOutbox(
    invoice: IssuedInvoice,
    event: InvoiceIssued
  ): Promise<void>;
}

class DefaultInvoiceIssuer implements InvoiceIssuer {
  constructor(
    private readonly transaction: InvoiceTransaction,
    private readonly createId: () => string,
    private readonly now: () => string
  ) {}

  async issue(preview: InvoicePreview): Promise<IssuedInvoice> {
    const invoice: IssuedInvoice = {
      ...preview,
      invoiceId: this.createId(),
      issuedAt: this.now()
    };
    const event: InvoiceIssued = {
      eventId: this.createId(),
      invoiceId: invoice.invoiceId,
      customerId: invoice.customerId
    };
    await this.transaction.saveInvoiceAndOutbox(invoice, event);
    return invoice;
  }
}
~~~

This snippet illustrates **atomic persistence** of the invoice and outbox record in one transaction. It does not yet implement the outbox-reading worker, retries, idempotency, or email provider. Real systems must guarantee:

- Invoice and outbox record commit together.
- Event-sending workers use idempotency keys and handle duplicates.
- Email failures do not roll back an already-issued invoice.
- Retries do not issue duplicate invoices.
- Deciding whether to send email belongs to an authorized notification policy/caller.

If a real business use case requires **issuing without notifying**, store preferences or provide a separate command. Do not automatically turn notification into a boolean on every method; keep intent where ownership belongs.

### 7.2. Classes are not mandatory for every method

In smaller systems, two explicit functions may suffice:

~~~typescript
function previewInvoice(
  input: InvoiceInput,
  pricing: InvoicePricing
): InvoicePreview {
  return pricing.calculate(input);
}

async function issueInvoice(
  input: InvoiceInput,
  pricing: InvoicePricing,
  issuer: InvoiceIssuer
): Promise<IssuedInvoice> {
  const preview = pricing.calculate(input);
  return issuer.issue(input, preview);
}
~~~

Use-case classes help when dependencies, lifecycles, transactions, or testing boundaries are needed. Do not build a hierarchy/command bus just to replace a boolean if a clearly named pure function solves the problem.

## 8. When Strategy fits better than Explicit Methods

Two modes can be **two alternative algorithms for the same action**, rather than two workflows. For example, a delivery fee calculator with two strategies:

~~~typescript
type DeliveryInput = Readonly<{
  zone: "LOCAL" | "REMOTE";
  weightGrams: number;
}>;

interface DeliveryPricingStrategy {
  calculate(input: DeliveryInput): number;
}

class FlatDeliveryPricing implements DeliveryPricingStrategy {
  calculate(input: DeliveryInput): number {
    return input.zone === "LOCAL" ? 20_000 : 40_000;
  }
}

class WeightBasedDeliveryPricing implements DeliveryPricingStrategy {
  calculate(input: DeliveryInput): number {
    const base = input.zone === "LOCAL" ? 15_000 : 30_000;
    const extraKg = Math.max(
      0,
      Math.ceil(input.weightGrams / 1000) - 1
    );
    return base + extraKg * 5_000;
  }
}

class DeliveryQuoteService {
  constructor(private readonly strategy: DeliveryPricingStrategy) {}

  quote(input: DeliveryInput): number {
    return this.strategy.calculate(input);
  }
}
~~~

Here both strategies **return a delivery fee under the same contract**. Callers do not choose a different workflow; the composition root or policy determines which strategy is injected.

### 8.1. Do not create a Strategy for every boolean

If a method has 5 booleans, do not automatically create 32 Strategy implementations. First classify:

- Which flags are data inputs?
- Which flags select algorithms?
- Which flags toggle side effects?
- Which flags exist only for legacy APIs?
- Which combinations are invalid?

Strategies should model **one meaningful axis of algorithmic variation**. If flags change the workflow, split use cases or commands.

## 9. When State fits better than a mode parameter

A mode parameter sometimes simulates an object's lifecycle state:

~~~typescript
function approveInvoice(
  invoice: Invoice,
  mode: "DRAFT" | "ISSUED" | "CANCELLED"
): Invoice {
  // ...
}
~~~

If an invoice has a lifecycle:

~~~text
DRAFT -> ISSUED -> PAID
   \       |
    \      -> CANCELLED (per policy)
     -> VOIDED (if not yet issued)
~~~

then state should be represented in the **domain model and state transitions**, rather than callers passing an arbitrary mode string on every call.

~~~typescript
type InvoiceStatus = "DRAFT" | "ISSUED" | "PAID" | "CANCELLED";

type Invoice = Readonly<{
  id: string;
  status: InvoiceStatus;
  totalVnd: number;
}>;

function markInvoicePaid(invoice: Invoice): Invoice {
  if (invoice.status !== "ISSUED") {
    throw new Error("Only an issued invoice can be paid");
  }
  return { ...invoice, status: "PAID" };
}
~~~

The State pattern with separate classes per state is only needed when state-specific behavior is sufficiently complex. A union type and clear transition functions can be simpler.

## 10. Command and parameter objects: clarifying input intent

When a use case has multiple inputs, a command object makes the contract self-describing:

~~~typescript
type IssueInvoiceCommand = Readonly<{
  customerId: string;
  lines: readonly InvoiceLine[];
  idempotencyKey: string;
  requestedBy: string;
}>;

interface IssueInvoiceHandler {
  execute(command: IssueInvoiceCommand): Promise<IssuedInvoice>;
}
~~~

This command expresses **one issuance action**. It needs no `mode` because the name and contract define the workflow. If a preview is needed, that is a separate query/use case with its own input:

~~~typescript
type PreviewInvoiceQuery = Readonly<{
  customerId: string;
  lines: readonly InvoiceLine[];
}>;

interface PreviewInvoiceHandler {
  execute(query: PreviewInvoiceQuery): Promise<InvoicePreview>;
}
~~~

Not every input needs a dedicated class. Type aliases or object literals suffice. What matters is that **commands do not carry flags that morph them into a different command**.

## 11. Testing after refactoring: verifying behavior and side effects

Tests for the old method often focus on a mode/flag combination matrix. After splitting, tests should reflect each use case's own contract.

### 11.1. Testing Preview writes no data

~~~typescript
import { describe, expect, it, vi } from "vitest";

describe("PreviewInvoice", () => {
  it("calculates and returns only the preview", () => {
    const pricing: InvoicePricing = {
      calculate: vi.fn(() => ({
        customerId: "customer-1",
        lines: [{ description: "Service", amountVnd: 100_000 }],
        subtotalVnd: 100_000,
        taxVnd: 10_000,
        totalVnd: 110_000
      }))
    };

    const useCase = new PreviewInvoice(pricing);
    const result = useCase.execute({
      customerId: "customer-1",
      lines: [{ description: "Service", amountVnd: 100_000 }]
    });

    expect(result).toEqual({
      customerId: "customer-1",
      lines: [{ description: "Service", amountVnd: 100_000 }],
      subtotalVnd: 100_000,
      taxVnd: 10_000,
      totalVnd: 110_000
    });
    expect(pricing.calculate).toHaveBeenCalledOnce();
  });
});
~~~

Here `PreviewInvoice` receives neither repository nor mailer, so it **cannot accidentally save invoices or send emails through those dependencies**. That is a benefit of narrow contracts, though any other dependencies used by `pricing` must still be audited.

### 11.2. Testing Issue persists invoice and outbox

~~~typescript
describe("DefaultInvoiceIssuer", () => {
  it("saves invoice and event in the same transaction port", async () => {
    const saveInvoiceAndOutbox = vi.fn(async (
      _invoice: IssuedInvoice,
      _event: InvoiceIssued
    ) => {});
    const issuer = new DefaultInvoiceIssuer(
      { saveInvoiceAndOutbox },
      (() => {
        let nextId = 0;
        return () => "id-" + String(++nextId);
      })(),
      () => "2026-12-08T10:00:00.000Z"
    );
    const preview: InvoicePreview = {
      customerId: "customer-1",
      lines: [{ description: "Service", amountVnd: 100_000 }],
      subtotalVnd: 100_000,
      taxVnd: 10_000,
      totalVnd: 110_000
    };

    const result = await issuer.issue(preview);

    expect(result.invoiceId).toBe("id-1");
    expect(result.issuedAt).toBe("2026-12-08T10:00:00.000Z");
    expect(saveInvoiceAndOutbox).toHaveBeenCalledOnce();
    expect(saveInvoiceAndOutbox).toHaveBeenCalledWith(
      expect.objectContaining({ invoiceId: "id-1" }),
      expect.objectContaining({
        eventId: "id-2",
        invoiceId: "id-1",
        customerId: "customer-1"
      })
    );
  });
});
~~~

Mock tests prove the issuer invokes the port properly. **They do not prove the real database provides atomic transactions**; integration tests against the DB adapter or explicit transaction checks are needed.

### 11.3. Testing Strategies under the same contract

~~~typescript
describe("DeliveryQuoteService", () => {
  it("can use flat pricing", () => {
    const service = new DeliveryQuoteService(
      new FlatDeliveryPricing()
    );
    expect(service.quote({
      zone: "LOCAL",
      weightGrams: 1500
    })).toBe(20_000);
  });

  it("can use weight-based pricing", () => {
    const service = new DeliveryQuoteService(
      new WeightBasedDeliveryPricing()
    );
    expect(service.quote({
      zone: "LOCAL",
      weightGrams: 1500
    })).toBe(20_000);
  });
});
~~~

Both tests share the same input/output contract. If one real strategy needs async I/O or returns an estimated fee rather than a committed fee, do not force it into the interface merely to keep polymorphism.

### 11.4. Flag-matrix tests for the legacy API

Before deleting the legacy API, keep characterization tests:

| `mode` | `sendEmail` | Expected |
| --- | --- | --- |
| `PREVIEW` | `false` | Preview, no save, no email |
| `PREVIEW` | `true` | Reject |
| `ISSUE` | `false` | Save, no email |
| `ISSUE` | `true` | Save and request notification |

These tests confirm legacy behavior during migration. Once callers migrate to split use cases, remove the old API as planned.

## 12. Checking branch counts and state combinations

Flag count is a signal, **not a standalone metric**.

### 12.1. Boolean combinations

With `n` independent boolean flags, the theoretical number of combinations is:

\[
2^n
\]

| Number of flags | Theoretical combinations |
| ---: | ---: |
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 6 | 64 |

Not every combination needs testing if the contract excludes certain ones. However, if a method has many flags and **no documented exclusion rules**, callers easily produce invalid states.

### 12.2. What to measure

| Signal | How to inspect | Limitation |
| --- | --- | --- |
| Workflow-controlling flag count | Count boolean/mode parameters used in branches | A data flag can be completely valid |
| Branch count by mode | Read control flow or coverage reports | Many branches are not automatically a smell |
| Forbidden combinations count | Specifications and tests | May already be enforced by types/validation |
| Callers passing the same fixed mode | Search call sites | Callers may be legitimate adapters |
| Return shape count | Inspect unions/optional fields | Unions can be valid contracts when outcomes genuinely vary |
| Side effects per mode | Trace DB, events, email, external calls | One command can have multiple related side effects |
| Co-change across modes | PR and issue history | PRs might bundle unrelated changes |
| Divergent test setups | Compare dependency fixtures | Setup differences may come from environment |

### 12.3. Do not optimize metrics merely by adding classes

Splitting a 100-line method into 12 classes may lower cyclomatic complexity in the old method while increasing coupling, navigation cost, and boilerplate. Evaluate:

- Are use-case names clearer?
- Do callers need to understand fewer details?
- Are dependencies narrowed per responsibility?
- Are invalid state combinations reduced?
- Are behavior and side effects preserved?

## 13. When keeping a flag is the right decision

A parameter should be kept if it describes **an option within the same contract** and callers select it naturally.

Example:

~~~typescript
type SearchOptions = Readonly<{
  includeArchived: boolean;
  sort: "NEWEST" | "OLDEST";
  pageSize: number;
}>;

interface SearchInvoices {
  execute(options: SearchOptions): Promise<readonly InvoiceSummary[]>;
}
~~~

All options adjust **how the same kind of data is queried**. There are no issuance side effects, no distinct result types, and no distinct permissions.

### 13.1. Business data flags can be valid

A flag like `isTaxExempt` may be a verified attribute of an entity or a policy output. However, callers should not arbitrarily pass an unverified boolean to waive tax:

~~~typescript
// Easy to abuse: caller decides tax exemption directly.
calculateTotal(subtotalVnd, true);
~~~

Instead, input should be a **provenance-carrying result**:

~~~typescript
type TaxTreatment =
  | Readonly<{ kind: "TAXABLE"; rateBps: number }>
  | Readonly<{ kind: "EXEMPT"; certificateId: string }>;
~~~

Policy/authorization verifies the certificate and produces `TaxTreatment`. A raw boolean cannot express source, validity, or exemption rationale.

### 13.2. Format-selection flags can be reasonable

`format: "PDF" | "CSV"` can be a valid parameter if the operation is **exporting the same report** and the contract produces an artifact in the chosen format. However, if PDF requires digital signing, legal archiving, and issuance whereas CSV is a temporary download, the two branches may be distinct workflows. Inspect postconditions rather than relying on the enum name.

## 14. When mode parameters should become Explicit Methods

A practical rule: **if callers already know what they want to do, let the method name express that intent**.

Before:

~~~typescript
invoiceService.process(invoice, "PREVIEW");
invoiceService.process(invoice, "ISSUE");
invoiceService.process(invoice, "CANCEL");
~~~

After:

~~~typescript
invoiceService.preview(invoice);
invoiceService.issue(invoice);
invoiceService.cancel(invoice);
~~~

The three methods can share helpers for validation, mapping, or pure calculation. Yet each method owns its own contract:

| Method | Contract |
| --- | --- |
| `preview` | No writes, returns preview |
| `issue` | Issues once under idempotency/transaction policy |
| `cancel` | Cancels only if state permits, with reason and audit |

The three methods do not have to live in one class. If they have different owners, permissions, and lifecycles, separating them into individual use cases/handlers can be clearer.

### 14.1. Use union types when one command genuinely has varied outcomes

Sometimes callers do not choose a mode; instead the system returns an outcome state:

~~~typescript
type PaymentOutcome =
  | Readonly<{ kind: "CAPTURED"; paymentId: string }>
  | Readonly<{ kind: "PENDING"; reference: string }>
  | Readonly<{ kind: "DECLINED"; reason: string }>;
~~~

This is not a flag argument. The union type **describes outcomes** that callers must handle. Do not reduce outcomes to a `success` boolean that hides reasons or pending states when callers need to know them.

## 15. Pitfalls when refactoring methods with flags

### Pitfall A — Deleting every boolean

`includeArchived` or `isDescending` can be valid options. Do not split methods for each value if the contract remains the same query.

### Pitfall B — Replacing booleans with an enum while keeping all workflows in one method

`mode: "PREVIEW" | "ISSUE"` reads better than a boolean, yet does not turn the branches into one responsibility. Examine contracts and side effects.

### Pitfall C — Converting positional flags to an options object and stopping

`{ preview: true, sendEmail: false }` is easier to read than `true, false`, yet still allows invalid combinations and mixes workflows.

### Pitfall D — Splitting methods while copying algorithms

Creating `previewInvoice` and `issueInvoice` and copying pricing formulas creates **Duplicate Code**. Keep pure calculation shared via a Pricing component/policy.

### Pitfall E — Creating a class for every flag

`PreviewModeHandler`, `EmailModeHandler`, and `DryRunModeHandler` can over-abstract a tiny conditional. Introduce classes/use cases when distinct contracts, dependencies, or lifecycles warrant them.

### Pitfall F — Strategy for actions without a shared contract

Preview and Issue are not necessarily two Strategies for one behavior. One reads while the other writes with different postconditions. Explicit use cases usually fit better.

### Pitfall G — Renaming a method while keeping hidden flags

`issueInvoice(input, options)` can still smuggle `dryRun`, `skipSave`, `sendEmail`, and `force`. Clear names do not substitute for contract design.

### Pitfall H — Ignoring permissions

Preview may allow viewer roles, Issue requires issuer rights, and Cancel requires admin permissions. Never accept `isAdmin` from clients to decide access; check authorization from trusted identity/context.

### Pitfall I — Ignoring idempotency

Issue may be invoked again due to retries. Splitting methods without an idempotency key can still generate duplicate invoices. Test duplicate commands and retries.

### Pitfall J — Sending email inside the transaction

If DB commits and email fails, retrying the entire method may issue duplicate invoices. Outbox/events and idempotent workers usually fit better.

### Pitfall K — Silently changing return types

Legacy callers may assume the method always returns an `Invoice`. If preview returns an object without an ID, use a union or split APIs; never return a fake ID or empty string to appease types.

### Pitfall L — Keeping mode for compatibility without deprecation

A legacy API wrapper may need to stay, yet needs a migration plan, usage metrics, and removal criteria. Otherwise, the mode parameter keeps getting used.

### Pitfall M — Splitting code without splitting ownership

Two new methods still calling one giant manager that knows preview, issue, email, tax, and persistence solve little. Check dependencies and reasons to change, not just method count.

### Pitfall N — Splitting workflows while skipping side-effect checks

Tests asserting only return values can miss events, audits, or notifications fired wrongly. Test observable effects.

### Pitfall O — Accepting modes from untrusted input

Clients sending `mode` may trigger sensitive internal branches. Parse and authorize at boundaries; never let external input pick administrative modes directly.

## 16. Relationship to other code smells in the module

| Code smell | Connection to flag/mode methods | What to inspect |
| --- | --- | --- |
| **Long Method** | Each mode adds a large block | Are multiple use cases inside one function body? |
| **Large Class** | One service holds all modes and dependencies | Are there multiple reasons to change? |
| **Duplicate Code** | Branches copy validation/calculation | Do shared parts share identical semantics? |
| **Feature Envy** | Mode branch digs into another module's data | Does the behavior belong to another owner? |
| **Shotgun Surgery** | Adding a mode forces edits across callers/switches | Are modes scattered across APIs and consumers? |
| **Inconsistent Interfaces** | Same method returns differently typed/meaningful results by mode | Can callers understand the contract without knowing concrete types? |
| **Parallel Inheritance Hierarchies** | Each mode spawns matching handlers/calculators/presenters | Is an axis of variation being duplicated? |
| **Middle Man** | Wrapper merely forwards mode to a handler | Does the wrapper protect a boundary/compatibility? |
| **Speculative Generality** | An API supports numerous unrequested modes | Are there real consumers and use cases? |
| **Repeated Conditionals** | Multiple places inspect the same mode | Does mode selection belong to composition/use-case owners? |

A mode parameter can be a **symptom** of a deeper issue: a module taking too many responsibilities or an API failing to reflect workflows. Do not merely remove flags while ignoring root causes.

## 17. Exercises on evaluating multi-purpose methods

For each scenario, answer: **(1)** is the parameter data or workflow selection, **(2)** do both branches share the same contract, **(3)** which callers use each value, **(4)** which technique fits, **(5)** what tests guard the behavior?

### Scenario A — Preview and Issue

`createInvoice(input, mode)` calculates in one branch and saves plus emits events in another.

**Hint:** Two workflows with different side effects/postconditions. Split `PreviewInvoice` and `IssueInvoice`, keeping shared `Pricing` calculation. Test preview performs no writes and issue saves invoice/outbox.

### Scenario B — Include archived

`listInvoices(customerId, includeArchived)` returns the same list type and only modifies the query predicate.

**Hint:** Can keep the flag/options. Ensure archive semantics and authorization are clear; test both datasets.

### Scenario C — Export PDF or CSV

`exportReport(format)` returns a file for the same report with different serialization.

**Hint:** Can keep the enum if the workflow and artifact contract match; use a formatter/Strategy for interchangeable formatting algorithms. If one format carries distinct legal side effects, consider splitting use cases.

### Scenario D — Charge or Refund

`processPayment(mode)` has charge and refund branches differing in permissions, idempotency, ledger entries, and error handling.

**Hint:** Split `ChargePayment` and `RefundPayment` commands. Never bundle under one mode when postconditions differ; test ledger entries, duplicate requests, and authorization.

### Scenario E — Fast or Accurate search

`search(query, mode)` selects between two search algorithms, both returning `SearchResult` with identical permission/freshness semantics.

**Hint:** Strategy may fit. Verify ranking/freshness contracts before swapping implementations.

### Scenario F — Dry run

`deploy(config, dryRun)` prints planned changes during dry-run while mutating the system normally.

**Hint:** Dry-run alters side effects and may require its own outcome shape. Consider splitting `PlanDeployment` and `ExecuteDeployment` or using explicit commands/results. Test that dry-run performs no writes.

### Scenario G — Validate-only and save

`saveUser(user, validateOnly)` returns validation errors if invalid; otherwise saves unless `validateOnly` is true.

**Hint:** Split `ValidateUser` query and `SaveUser` command, or share a pure validator. Do not let the name `save` disguise a non-saving branch.

### Scenario H — Is email notification a flag?

`issueInvoice(input, sendEmail)` has callers that issue without emailing because a batch job notifies later.

**Hint:** Notification may be an independent concern. Issuance can emit an event/outbox; notification policy decides delivery by workflow, or callers orchestrate explicitly. Keep the option only if it is a genuine contract without blurring semantics.

### Scenario I — Locale

`formatInvoice(invoice, locale)` formats the same data in Vietnamese or English.

**Hint:** `locale` is normally a valid parameter for a single presentation responsibility. Use a validated locale type; do not create per-language methods unless workflows diverge.

### Scenario J — Admin override

`approveOrder(order, force)` skips certain rules when `force=true`.

**Hint:** Flags can hide authorization/invariant bypasses. Define override policy, permissions, auditing, and rationale; consider an `AdminOverride` command with verified actor/reason.

### Scenario K — Retry flag

`callProvider(request, retry)` retries automatically if true, or fails immediately if false.

**Hint:** Retry policy can be a transport concern or application policy. Use explicit retry configuration and idempotency; never let callers casually enable retries on non-idempotent operations.

### Scenario L — Three booleans creating many states

`processOrder(order, dryRun, notify, force)` has undocumented invalid combinations.

**Hint:** Build a truth table, identify distinct workflows and capabilities, split commands or use discriminated unions. Test all valid combinations and enforce rejection of invalid ones at compile/runtime boundaries.

## 18. Review template and refactoring workflow

### 18.1. Recording template

~~~text
Suspect method:
- processInvoice(input, mode, sendEmail)

Callers:
- QuoteController: PREVIEW / false
- IssueInvoiceHandler: ISSUE / true
- RenewalBatchJob: ISSUE / false

Behavioral differences:
- PREVIEW: no persistence, returns InvoicePreview
- ISSUE: persists, generates ID/time, returns IssuedInvoice
- sendEmail: separate post-issue side effect

Combinations:
- PREVIEW + sendEmail=true: invalid

Hypothesis:
- PREVIEW and ISSUE are two use cases
- Calculation is pure shared behavior
- Notification should have its own owner/contract

Proposed refactoring:
- PreviewInvoice
- IssueInvoice
- Shared InvoicePricing
- InvoiceIssued event/outbox for notifications

Verification:
- Preview performs no writes/emails
- Issue saves invoice and outbox atomically
- Retries do not create duplicate invoices
- Notification failure does not roll back issued invoice
- Legacy API deprecated after migrating callers
~~~

### 18.2. Workflow

1. **Locate the method and all call sites**; do not start by editing the signature.
2. **List all flags/modes** and all possible values.
3. **Draw a truth table** to identify valid, invalid, and actually used combinations.
4. **Compare contracts across branches**: purpose, permissions, return types, errors, side effects, and transactions.
5. **Identify genuinely shared parts** such as validation or pure calculations.
6. **Select the technique**: explicit methods/use cases for workflows; Strategy for algorithms; keep options for unified contracts.
7. **Write characterization tests** before changing APIs.
8. **Split in small steps**, avoiding simultaneous unrequested business-rule changes.
9. **Migrate callers by intent**, eliminating hardcoded mode/boolean arguments.
10. **Verify side effects, idempotency, and authorization**.
11. **Maintain compatibility** for public APIs or plugin consumers.
12. **Re-measure** invalid combinations, mode-based branches, caller checks, and reasons to change.

## 19. Evaluating post-fix results

After refactoring, do not ask only "are the booleans gone?" Ask:

| Criterion | Before | Good after |
| --- | --- | --- |
| Caller intent | Passes mode/flags | Calls named method/use case |
| Contract | Return type depends on mode | Each use case has clear result |
| Side effects | Hidden branches in one method | Dependencies injected only where needed |
| Invalid combinations | Runtime checks in method body | Fewer combinations or excluded by types |
| Tests | Large flag matrix, complex setup | Tests aligned with use cases and contracts |
| Shared logic | Risk of copying when splitting | Pure calculation/policy shared with clear owner |
| Ownership | One method has many reasons to change | Each use case/policy has clear responsibility |
| Compatibility | Callers coupled to mode | Planned migration/deprecation |

### 19.1. Signs of improvement

- Callers clearly state **preview**, **issue**, **cancel**, or **refund**.
- Use cases do not receive dependencies they do not need.
- Preview cannot mutate data through injected dependencies.
- Issue has explicit idempotency/transaction contracts.
- Notifications are handled by an owned policy/event.
- Shared calculations are reused without copying.
- Large mode-switching blocks are no longer scattered across callers.

### 19.2. Signs the refactoring fell short

- Booleans were removed yet replaced by a mode enum with huge branches.
- Methods were split while formulas and validation were copied.
- Every use case calls one giant manager holding all dependencies.
- Callers still inspect mode to know the return shape.
- Invalid combinations can still be passed via an options object.
- Side effects remain arbitrarily toggleable without policy/authorization.
- Legacy APIs remain widely used with no migration plan.

## 20. Final checklist

- [ ] Have I read **every call site** and identified who decides each flag/mode?
- [ ] Is the parameter **data/options under one contract** or selecting a different workflow?
- [ ] Do modes share purpose, preconditions, postconditions, and side effects?
- [ ] Do return types, errors, permissions, or transactions vary by mode?
- [ ] Do any callers always pass a fixed mode?
- [ ] Are there nonsensical or undocumented flag combinations?
- [ ] Does branch/combination count make tests and reviews hard to follow?
- [ ] Can **Replace Parameter with Explicit Methods** or separate use cases be used?
- [ ] If there are multiple algorithms under one contract, does Strategy fit?
- [ ] If it represents lifecycle states, should a state model/transitions replace mode parameters?
- [ ] Is shared calculation/validation kept in one proper place without creating a God Object?
- [ ] Do side effects such as saves, emails, events, and payments have clear contracts/idempotency?
- [ ] Is authorization checked from trusted context rather than client-sent booleans?
- [ ] Do tests verify return values, errors, persistence, and notifications?
- [ ] Is there a compatibility/deprecation plan for public API/plugin consumers?
- [ ] Does the refactor avoid introducing new Duplicate Code, Large Class, Long Method, or Middle Man?
- [ ] Can new requirements be implemented without forcing callers to understand internal branches?

**Key takeaway:** A multi-purpose method driven by flags or modes warrants refactoring when parameter values represent **workflows with different purposes, postconditions, permissions, or side effects**. Do not delete every boolean: filters, sorting, locale, or algorithmic trade-offs can be valid options within one contract. Inspect callers, build truth tables, compare branch behavior, and identify genuinely shared parts. Use **explicit methods/use cases** for distinct actions, **Strategy** for interchangeable algorithms, **State** for lifecycles, and keep options when semantics remain unified. Good refactoring makes caller intent clearer, reduces invalid combinations, and places each responsibility in the right spot while preserving committed behavior.

# Analyzing Code Change History Across Business Logic, Persistence, Communication, and Presentation

> **Chapter:** Multiple Reasons to Change  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks around responsibilities and maintainability; practice verifying with context, tests, and metrics before selecting an appropriate refactoring technique rather than applying mechanical edits.

A class can still be short, well-named, and covered by unit tests, yet every time a different requirement changes, that exact same class has to be edited. Today you change a tax formula, tomorrow you change how it saves to the database, next week you add a field to the JSON API, and then you change receipt formatting per language. If these reasons **do not belong to the same responsibility**, the class may suffer from the **Divergent Change** code smell (multiple reasons to change).

Divergent Change typically manifests as follows: **one class gets pulled into multiple independent types of changes** because it bundles responsibilities that have different owners, requesters, or change cadences. The risk is not merely a long class; it is that each edit can accidentally affect another area, making code review, testing, and impact prediction difficult.

**Git history** can be used to detect this pattern. We inspect which commits modified a class, read the diffs, and classify the **business reason behind each edit**: domain policy, persistence, API communication, presentation, operations, or integration. If a class is repeatedly edited by multiple independent reason groups, that is evidence to investigate its responsibilities.

However, **multiple commits touching the same file is not enough to conclude Divergent Change**. An application service may change because the workflow genuinely evolved; an adapter file may need edits when an external contract changes; a small orchestrator class may intentionally reflect a use case. You need to distinguish **multiple reasons changing one class** from **one reason changing many classes** (Shotgun Surgery), and then establish boundaries based on semantics and contracts.

This lesson presents how to read history purposefully, build a reason-to-change matrix, verify with callers and tests, and then split responsibilities using techniques like **Extract Class, Move Method, Extract Function, Introduce Parameter Object**, or keep meaningful orchestration intact. The goal is for each component to have **one group of related reasons to change**, not to create one class per method.

After this lesson, you can:

- Distinguish Divergent Change from Shotgun Surgery, Large Class, Long Method, and valid cross-layer changes.
- Use `git log`, `git show`, `git blame`, `git log -S/-G`, and PR history to find edits affecting the same class.
- Classify commits by **reason to change**: business logic, persistence, API/integration, presentation, and operations.
- Build a **class × reason-to-change** matrix from actual diffs rather than merely counting files.
- Recognize noise caused by formatters, renames, generated code, migrations, and multi-purpose commits.
- Identify owners and appropriate boundaries before splitting a class.
- Refactor a TypeScript example from a multi-responsibility service into a policy, repository, mapper, formatter, and orchestrating application service.
- Write independent tests for business behavior, persistence contracts, APIs, and presentation before/after changes.
- Evaluate results using history, coupling, number of reasons to change, and caller impact—not just line count or class count.

## 1. What Is Divergent Change?

Divergent Change is a situation where **a module or class repeatedly has to be modified for multiple unrelated reasons**. A class may have several methods, but what stands out is that each group of methods serves a separate reason to change.

For example, `InvoiceService`:

- Edited when accounting changes tax calculation rules.
- Edited when the data team changes the database schema.
- Edited when the API team renames or restructures JSON response fields.
- Edited when product changes receipt presentation per locale.

If all of those changes require editing the same class, it may be holding multiple responsibilities. Each change carries its own testing scope and risk, yet all pass through a single edit point.

### 1.1. Distinguishing "Multiple Reasons" from "Multiple Steps"

An orchestration method can invoke multiple steps and still have one reason to change: **the use case's workflow**. Conversely, a class with only four simple methods can still suffer from Divergent Change if each method changes according to a different group of requirements.

| Question | Could It Be a Sign of Divergent Change? |
| --- | --- |
| A class is edited when tax policy changes and also when the JSON API changes? | Yes, if the two changes have independent owners and contracts |
| An application service does load → validate → save → publish in one workflow? | Not necessarily; that may be a single orchestration responsibility |
| A class contains fee calculation, DB reads, JSON serialization, and HTML rendering? | Strong candidate because the reasons to change differ |
| A class is edited multiple times solely as one business policy evolves? | Not necessarily; a single reason can produce many commits |
| A file changes due to module-wide renames/formatting? | Insufficient evidence |
| A class changes because a new use case requires coordinating multiple steps of the same domain? | Possibly valid; inspect whether responsibilities are independent |

### 1.2. Distinguishing from Shotgun Surgery

The two smells look in opposite directions:

- **Divergent Change:** one place must change for many reasons.
- **Shotgun Surgery:** one reason to change forces edits in many places.

Examples:

| Scenario | Possible Smell |
| --- | --- |
| `InvoiceService` is edited separately for tax, database, JSON API, and receipt format | Divergent Change |
| Changing one tax rule requires editing the same formula in `InvoiceService`, `OrderService`, and `ExportWorker` | Shotgun Surgery, possibly with Duplicate Code |
| A single tax class holds multiple tax types, rendering, DB persistence, and email sending | Divergent Change / Large Class |
| One tax policy is rightly called by many callers that only orchestrate | Not automatically a smell |
| An orchestration use case changes when workflow step order changes | Can be a legitimate responsibility |

Both smells can exist simultaneously. A class with too many responsibilities can both be edited for multiple reasons and contain a formula copied to multiple places. **Analyze each decision and each location holding logic**, rather than sticking a single label on a file.

## 2. Identifying Reason-to-Change Categories

Before opening Git, define the categories of reasons that might relate to the case under investigation. You do not need the exact same taxonomy for every system; what matters is that **the categories reflect real contracts and owners**.

| Reason Category | Example Changes | Typical Owner |
| --- | --- | --- |
| **Business logic (domain/business)** | Tax rates, rounding rules, exemption conditions, payment terms | Domain policy/entity |
| **Persistence** | Column names, indexes, ORM mapping, transactions, schema | Repository/mapper/migration |
| **Communication (API/integration)** | JSON fields, HTTP status, event schemas, partner integrations | Controller/DTO/adapter |
| **Presentation** | Locale, labels, HTML, currency/date formatting | Presenter/formatter/UI |
| **Operations** | Logging, metrics, retries, timeouts, circuit breakers | Adapter/infra/observability |
| **Security** | Authorization, masking, tenant boundaries, auditing | Security/application boundary |
| **Use-case orchestration** | Order of business steps, transaction boundaries | Application service |

A class does not need exactly one method or one file per row. Look at **which reason groups are independent**. For example, an API DTO and its mapper may belong to the same communication contract; splitting them into multiple classes merely because they have different names does not automatically improve the design.

### 2.1. Asking "Who Requested This Change?"

For each commit, record:

- Did the request come from **business**, the platform team, API consumers, product design, or operations?
- What forced the code to change?
- If only that request group changed, would the other parts need to change too?
- Does the class hold a decision, or merely transform data according to a contract?
- Is there a valid reason for two responsibilities to change together?

The source of the request helps uncover **reason-to-change**, though team names alone should not dictate ownership. One team can own multiple contracts; one contract can have multiple maintainers.

## 3. Case Study: InvoiceService Changing in Four Independent Directions

Suppose a retail application needs to generate invoices. An `InvoiceService` class currently:

1. Calculates tax by region and rate.
2. Persists the invoice using a specific database adapter.
3. Builds the JSON response for the API.
4. Formats receipt strings by locale.

These behaviors appear in the same use case yet **do not share a reason to change**. Tax policy can change without changing the DB schema; the API can change fields without changing tax calculation; display languages can be added while the other two parts remain unchanged.

### 3.1. Business Assumptions of the Example

To give tests concrete outcomes, the example uses illustrative rules:

- Each invoice line has a pre-tax price expressed in **cents**.
- The tax rate is passed in basis points; `1,000 bps = 10%`.
- Invoice tax is rounded to the nearest cent via `Math.round(taxableSubtotalCents * rateBps / 10_000)`.
- Invoices in the example have a single tax group; multiple rates, deductions, or compound taxes are not handled.
- Total amount = subtotal + tax.
- Persistence stores a snapshot of the calculated invoice.
- The API response and the receipt are two separate presentation contracts.
- Locales in the example support only `en` and `vi`; receipt formatting must never alter stored monetary values.

These are **hypothetical policies for learning purposes**, not accounting guidance or tax regulations for any specific country. In a real system, tax calculation and rounding must follow verified business/legal contracts.

### 3.2. Initial Data Types

```ts
type InvoiceLine = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type InvoiceDraft = Readonly<{
  id: string;
  customerId: string;
  lines: ReadonlyArray<InvoiceLine>;
}>;

type TaxContext = Readonly<{
  rateBps: number;
}>;

type InvoiceSnapshot = Readonly<{
  id: string;
  customerId: string;
  subtotalCents: number;
  taxCents: number;
  totalCents: number;
}>;

type InvoiceApiResponse = Readonly<{
  invoiceId: string;
  customer: string;
  subtotal: number;
  tax: number;
  total: number;
}>;

type Locale = "en" | "vi";
```

These types separate **input data**, the **calculated domain snapshot**, and the **API response**. Using the same type across all layers often tightly couples external schemas to internal models.

## 4. Before Refactoring: One Class with Multiple Reasons to Change

### 4.1. Legacy InvoiceService

```ts
interface InvoiceDatabase {
  insert(record: InvoiceSnapshot): Promise<void>;
}

class InvoiceServiceBefore {
  constructor(private readonly db: InvoiceDatabase) {}

  async createAndSave(
    draft: InvoiceDraft,
    taxContext: TaxContext
  ): Promise<InvoiceSnapshot> {
    // Reason to change 1: tax calculation business policy.
    const subtotalCents = calculateSubtotalCents(draft.lines);

    if (!Number.isSafeInteger(taxContext.rateBps)
        || taxContext.rateBps < 0) {
      throw new Error("Invalid tax rate");
    }

    const taxNumerator = subtotalCents * taxContext.rateBps;
    if (!Number.isSafeInteger(taxNumerator)) {
      throw new Error("Invalid invoice amount");
    }
    const taxCents = Math.round(taxNumerator / 10_000);
    const totalCents = subtotalCents + taxCents;

    if (!Number.isSafeInteger(taxCents)
        || !Number.isSafeInteger(totalCents)) {
      throw new Error("Invalid invoice amount");
    }

    const snapshot: InvoiceSnapshot = {
      id: draft.id,
      customerId: draft.customerId,
      subtotalCents,
      taxCents,
      totalCents
    };

    // Reason to change 2: persistence details.
    await this.db.insert(snapshot);
    return snapshot;
  }

  // Reason to change 3: JSON API contract.
  toApiResponse(snapshot: InvoiceSnapshot): InvoiceApiResponse {
    return {
      invoiceId: snapshot.id,
      customer: snapshot.customerId,
      subtotal: snapshot.subtotalCents,
      tax: snapshot.taxCents,
      total: snapshot.totalCents
    };
  }

  // Reason to change 4: language and presentation.
  formatReceipt(
    snapshot: InvoiceSnapshot,
    locale: Locale
  ): string {
    if (locale === "vi") {
      return "Hóa đơn " + snapshot.id
        + ": Tổng " + snapshot.totalCents + " cents";
    }
    return "Invoice " + snapshot.id
      + ": Total " + snapshot.totalCents + " cents";
  }
}
```

A single class is responsible for tax formulas, line-item validation, database inserts, JSON field mapping, and receipt localization. Each part can change independently. In particular, `createAndSave` mixes **pure calculation** with **I/O**.

### 4.2. Hypothetical Change History

Suppose the illustrative history contains these commits. **Hashes, dates, and files are fabricated for practice**, not results queried from a real repository.

| Illustrative Commit | Reason in Requirement | Part of `InvoiceService` Modified |
| --- | --- | --- |
| `a10b4e1` | Accounting changed tax rounding | `taxCents` calculation block |
| `b22c8d0` | Database changed column names/types | Record creation and `db.insert` |
| `c37a9f2` | API renamed `customer` to `customerId` and money to minor-unit fields | `toApiResponse` |
| `d41e6b3` | Product added Vietnamese language support | `formatReceipt` |
| `e8a6f11` | Added tax exemption rule for an item category | Tax calculation block |
| `f902d33` | Added audit metadata when saving invoices | Persistence block |

A poor reading is: "`InvoiceService` changed six times, so the class is too big." A better reading is: **there are at least four independent reason groups**, two of which may belong to the same business or persistence concern.

### 4.3. Class × Reason-to-Change Matrix

| Class | Tax Logic | Persistence | API | Presentation |
| --- | :---: | :---: | :---: | :---: |
| `InvoiceServiceBefore` | ✓ | ✓ | ✓ | ✓ |
| Separate tax policy |  |  |  |  |
| Separate repository |  |  |  |  |
| Separate API mapper |  |  |  |  |
| Separate receipt formatter |  |  |  |  |

This table is not the desired class diagram; it shows **one class being pulled in by multiple requirement groups**. We will split by reason while keeping an application service to coordinate the invoice-creation use case.

### 4.4. Changing for Multiple Reasons Does Not Mean Every Method Needs a Class

A small `toApiResponse` function can live in a mapper module; a pure formatter can simply be a function. Extract a class only when there is a benefit in **ownership, contract, dependencies, testability, or lifecycle**. Avoid creating a `TaxCalculatorFactoryProvider` just to wrap a multiplication.

## 5. Reading Git History to Confirm Divergent Change

This section walks through a workflow you can apply to a real repository. The paths and commits below are examples.

### 5.1. Inspecting History of a Suspect Class

```bash
# History of a file, with date and commit message.
git log --follow --date=short \
  --pretty=format:'%h %ad %s' -- src/billing/invoice-service.ts

# Summary of files changed in a commit.
git show --stat --oneline a10b4e1

# Read detailed diff of the commit.
git show --format=fuller a10b4e1 -- src/billing/invoice-service.ts
```

Use `--follow` if the file was ever renamed so Git attempts to track its history. It **does not guarantee** finding every case where code was extracted or moved to another file; after Extract Class, trace by method name, expression, or refactoring commit.

### 5.2. Searching Changes by Code Snippet

```bash
# Find commits that changed the number of occurrences of a string.
git log -S 'rateBps' -- src/billing/

# Find diffs with added/removed lines matching a regex.
git log -G 'taxCents|roundingMode' -- src/billing/

# Trace current lines and the most recent commit touching them.
git blame -L 30,65 -- src/billing/invoice-service.ts
```

- `-S` (pickaxe) is useful when a literal/identifier is added or removed; it can miss cases where the code was rewritten while keeping the same occurrence count.
- `-G` finds diff lines matching a regex; the regex must be broad enough to catch variants yet narrow enough to avoid noise.
- `git blame` traces lines to the latest commit touching them; it does not prove who made the design decision or why the decision was right.

If the formula moved from `rateBps` to `taxPolicy.calculate(...)`, searching literals is not enough. Read the Extract Class commit and trace the history of the old method and new callers. **History must be bridged across renames/moves, not searched only by current names.**

### 5.3. Classifying Each Commit Using Context

For each suspect commit, record:

| Field | Question |
| --- | --- |
| Hash/PR/ticket | Which change and which requirement? |
| Hunk | Which lines/methods actually changed? |
| Reason | Business logic, persistence, API, presentation, or operations? |
| Owner | Who owns the modified contract? |
| Caller | Which places depend on this part? |
| Tests | Which tests changed, and which contract do they protect? |
| Co-change | Which files changed together, and why? |
| Noise | Formatter, rename, generated code, migration, or cleanup? |
| Counter-evidence | Is there a valid reason these responsibilities belong in the same class? |

Do not classify solely by **commit message**. An "update invoice" commit may contain multiple changes; a "refactor billing" commit may only alter structure without changing behavior. Read the diff and ticket/PR whenever possible.

### 5.4. Using Time Windows in Git to Avoid Cherry-Picking

```bash
# Fetch commits over a long enough period to spot patterns.
git log --since="2025-01-01" --until="2026-12-01" \
  --date=short --pretty=format:'%h %ad %s' \
  -- src/billing/invoice-service.ts

# Compare milestones/tags if the project has release tags.
git diff v2.3.0..v2.4.0 -- src/billing/invoice-service.ts
```

The time window should fit the product lifecycle. If a module has one month of history, do not compare it to a module that has existed for five years. If history was squashed, shallow-cloned, or split from another repo, document those limitations. **Do not invent trends** from a single commit.

## 6. Distinguishing Potentially Misleading History Patterns

### 6.1. Divergent Change: One Class, Many Reasons

For example, `InvoiceService` is edited for tax, persistence, API, and presentation. The edits may happen in separate commits, even requested by different teams.

### 6.2. Shotgun Surgery: One Reason, Many Classes

Changing a tax rate requires editing `InvoiceService`, `OrderService`, and `ExportWorker` because each class computes tax itself. This is the opposite direction: **one decision scattered across multiple owners**.

### 6.3. An Application Service Coordinating Multiple Collaborators

A `CreateInvoice` use case may call `TaxPolicy`, `Repository`, and `Publisher`. It has multiple dependencies yet still has one reason to change: **the invoice creation workflow**. Changing save/publish ordering or adding an approval step legitimately changes the orchestrating service; that is not automatically Divergent Change.

### 6.4. Multiple Layers Changing Together for One Contract

Changing an API response field may require updating the mapper, controller tests, OpenAPI schema, and client types. That is an intentional **cross-layer communication change**. Do not decouple parts from each other so far that synchronizing the contract becomes impossible.

### 6.5. A Class Changing for Many Requests Under One Responsibility

A `TaxPolicy` may change many times for many different tax rules. If all those rules belong to the **same tax policy** and have the same owner, a high commit count alone does not mean the class has multiple responsibilities. Distinguish **many variants of one reason** from **many independent reasons**.

### 6.6. Files Changing Often Due to Mechanical Edits

Formatters, renames, directory moves, generated code, import sorting, migrations, and cleanups can produce large co-changes. Filter them out before classifying. In particular, a module-wide formatting commit should not be counted as a business reason.

## 7. After Refactoring: Each Reason Group Has an Appropriate Owner

We separate tax logic, persistence, API, and presentation while the application service retains orchestration. Below is illustrative code after refactoring; in real codebases, maintain only **one authoritative implementation** for each responsibility.

### 7.1. Extracting Tax Calculation Into a Policy

```ts
interface TaxPolicy {
  calculateTaxCents(
    subtotalCents: number,
    context: TaxContext
  ): number;
}

class StandardTaxPolicy implements TaxPolicy {
  calculateTaxCents(
    subtotalCents: number,
    context: TaxContext
  ): number {
    if (!Number.isSafeInteger(subtotalCents)
        || subtotalCents < 0) {
      throw new Error("Invalid invoice amount");
    }
    if (!Number.isSafeInteger(context.rateBps)
        || context.rateBps < 0) {
      throw new Error("Invalid tax rate");
    }

    const taxNumerator = subtotalCents * context.rateBps;
    if (!Number.isSafeInteger(taxNumerator)) {
      throw new Error("Invalid invoice amount");
    }
    const taxCents = Math.round(taxNumerator / 10_000);

    if (!Number.isSafeInteger(taxCents)) {
      throw new Error("Invalid invoice amount");
    }
    return taxCents;
  }
}
```

The policy owns **tax calculation and the rounding contract**. The example has only one tax rate for the entire invoice. If the product needs multiple item categories, exemptions, compound taxes, or effective-date policies, extend the contract deliberately and test each case. Do not arbitrarily pile flags for every tax rule into one giant method.

### 7.2. Extracting Subtotal and Line-Item Validation

```ts
function calculateSubtotalCents(
  lines: ReadonlyArray<InvoiceLine>
): number {
  let subtotal = 0;

  for (const line of lines) {
    if (!line.sku.trim()
        || !Number.isSafeInteger(line.unitPriceCents)
        || line.unitPriceCents < 0
        || !Number.isSafeInteger(line.quantity)
        || line.quantity <= 0) {
      throw new Error("Invalid invoice line");
    }

    const lineTotal = line.unitPriceCents * line.quantity;
    if (!Number.isSafeInteger(lineTotal)) {
      throw new Error("Invalid invoice amount");
    }

    subtotal += lineTotal;
    if (!Number.isSafeInteger(subtotal)) {
      throw new Error("Invalid invoice amount");
    }
  }

  return subtotal;
}
```

Subtotal calculation does not necessarily need a class. A pure function is an appropriate choice when there is no dedicated state or collaborator.

### 7.3. Repository Owns Persistence

```ts
interface InvoiceRepository {
  save(snapshot: InvoiceSnapshot): Promise<void>;
}

interface InvoiceDatabase {
  insert(record: Readonly<{
    invoice_id: string;
    customer_id: string;
    subtotal_minor: number;
    tax_minor: number;
    total_minor: number;
  }>): Promise<void>;
}

class SqlInvoiceRepository implements InvoiceRepository {
  constructor(private readonly db: InvoiceDatabase) {}

  async save(snapshot: InvoiceSnapshot): Promise<void> {
    await this.db.insert({
      invoice_id: snapshot.id,
      customer_id: snapshot.customerId,
      subtotal_minor: snapshot.subtotalCents,
      tax_minor: snapshot.taxCents,
      total_minor: snapshot.totalCents
    });
  }
}
```

The repository is responsible for mapping from the internal snapshot to the storage schema. If column names or the ORM change, `SqlInvoiceRepository` and migrations are the places to inspect. **Do not leak SQL column names into `TaxPolicy` or `ReceiptFormatter`.**

In the example, the database interface is an illustrative abstraction; a real adapter must handle transactions, unique constraints, retries, optimistic locking, and error mapping according to the storage contract.

### 7.4. API Mapper Owns the JSON Contract

```ts
function toInvoiceApiResponse(
  snapshot: InvoiceSnapshot
): InvoiceApiResponse {
  return {
    invoiceId: snapshot.id,
    customer: snapshot.customerId,
    subtotal: snapshot.subtotalCents,
    tax: snapshot.taxCents,
    total: snapshot.totalCents
  };
}
```

If the API needs to rename `customer` to `customerId`, the mapper/DTO and API contract are where the change belongs. Do not rename internal fields on the domain snapshot just because the public JSON schema changed.

### 7.5. Formatter Owns Language and Presentation

```ts
function formatInvoiceReceipt(
  snapshot: InvoiceSnapshot,
  locale: Locale
): string {
  if (locale === "vi") {
    return "Hóa đơn " + snapshot.id
      + ": Tổng " + snapshot.totalCents + " cents";
  }
  if (locale === "en") {
    return "Invoice " + snapshot.id
      + ": Total " + snapshot.totalCents + " cents";
  }
  throw new Error("Unsupported locale");
}
```

In the example, `Locale` is a union, so the final branch is unlikely in type-checked TypeScript code, yet it can occur with invalid runtime data. At real boundaries, parse/validate locale before calling the formatter. Display formatting must not mutate monetary snapshots.

### 7.6. Application Service Retains Orchestration

```ts
class CreateInvoiceServiceAfter {
  constructor(
    private readonly taxPolicy: TaxPolicy,
    private readonly repository: InvoiceRepository
  ) {}

  async createAndSave(
    draft: InvoiceDraft,
    taxContext: TaxContext
  ): Promise<InvoiceSnapshot> {
    const subtotalCents = calculateSubtotalCents(draft.lines);
    const taxCents = this.taxPolicy.calculateTaxCents(
      subtotalCents,
      taxContext
    );

    const totalCents = subtotalCents + taxCents;
    if (!Number.isSafeInteger(totalCents)) {
      throw new Error("Invalid invoice amount");
    }

    const snapshot: InvoiceSnapshot = {
      id: draft.id,
      customerId: draft.customerId,
      subtotalCents,
      taxCents,
      totalCents
    };

    await this.repository.save(snapshot);
    return snapshot;
  }
}
```

The application service still has an orchestration method, yet it **no longer owns** rounding details, SQL schemas, JSON fields, or display language. It coordinates one use case: calculate subtotal → apply tax policy → create snapshot → save. If this workflow changes, the service has a valid reason to change.

Do not add a separate class just to invoke `toInvoiceApiResponse` or `formatInvoiceReceipt` if pure functions are clear enough. Split by **reason to change and contract boundaries**, not by method count.

## 8. Responsibility Matrix After Refactoring

| Component | Primary Reason to Change | Can Change Independently When |
| --- | --- | --- |
| `StandardTaxPolicy` | Tax policy and rounding | Tax rates/calculations change |
| `calculateSubtotalCents` | Line validation/subtotal rules | Invoice line contract changes |
| `SqlInvoiceRepository` | Schema, ORM, storage | Database or mapping changes |
| `toInvoiceApiResponse` | Public API schema | Consumer/API version changes |
| `formatInvoiceReceipt` | Locale/copywriting/formatting | Language or presentation changes |
| `CreateInvoiceServiceAfter` | Invoice creation and persistence workflow | Use-case step order/transaction orchestration changes |
| `InvoiceSnapshot` | Calculated internal contract | Domain invoice model changes |

A good matrix **does not demand that every component change for exactly one keyword**. Tax policy may change due to new laws, customer contracts, or rounding rules; that can still be **the same tax responsibility**. Persistence may change due to schemas, indexes, or transactions; those belong to the storage responsibility even though they come from different requests.

## 9. Verifying with Before-and-After Tests

A refactoring is only valuable when contracts are preserved and reasons to change have clearer owners. Tests should be **independent of the implementation**, rather than merely calling both versions and comparing them against each other.

### 9.1. Concrete Fixtures and Expected Values

```ts
import { describe, expect, it } from "vitest";

const draft: InvoiceDraft = {
  id: "INV-100",
  customerId: "CUS-20",
  lines: [
    { sku: "A", unitPriceCents: 1000, quantity: 2 },
    { sku: "B", unitPriceCents: 500, quantity: 1 }
  ]
};

const taxContext: TaxContext = {
  rateBps: 1000
};

const expectedSnapshot: InvoiceSnapshot = {
  id: "INV-100",
  customerId: "CUS-20",
  subtotalCents: 2500,
  taxCents: 250,
  totalCents: 2750
};
```

For example, subtotal `2 × 1000 + 1 × 500 = 2500`, tax `2500 × 10% = 250`, total `2750` cents. These numbers are independent expectations for the fixture.

### 9.2. Testing Tax Policy and Rounding Boundaries

```ts
describe("StandardTaxPolicy", () => {
  const policy = new StandardTaxPolicy();

  it("calculates 10% on 2500 cents", () => {
    expect(policy.calculateTaxCents(2500, taxContext)).toBe(250);
  });

  it("rounds to the nearest cent per contract", () => {
    expect(policy.calculateTaxCents(1005, taxContext)).toBe(101);
  });

  it("rejects negative or non-safe-integer rates", () => {
    expect(() => policy.calculateTaxCents(1000, {
      rateBps: -1
    })).toThrow("Invalid tax rate");

    expect(() => policy.calculateTaxCents(1000, {
      rateBps: Number.NaN
    })).toThrow("Invalid tax rate");
  });

  it("rejects invalid subtotal", () => {
    expect(() => policy.calculateTaxCents(-1, taxContext))
      .toThrow("Invalid invoice amount");
  });
});
```

Testing `1005 cents × 10% = 100.5 cents` with `Math.round` yields 101. For real financial rules, confirm rounding modes and negative-sign handling per currency/contract; do not assume every system uses this JavaScript rule.

### 9.3. Testing Invoice Totals Before/After

```ts
describe("invoice creation contract", () => {
  it("preserves the calculated snapshot", async () => {
    const beforeDb: InvoiceSnapshot[] = [];
    const afterDb: InvoiceSnapshot[] = [];

    const before = new InvoiceServiceBefore({
      async insert(record) {
        beforeDb.push({ ...record });
      }
    });

    const after = new CreateInvoiceServiceAfter(
      new StandardTaxPolicy(),
      {
        async save(record) {
          afterDb.push({ ...record });
        }
      }
    );

    await expect(before.createAndSave(draft, taxContext))
      .resolves.toEqual(expectedSnapshot);

    await expect(after.createAndSave(draft, taxContext))
      .resolves.toEqual(expectedSnapshot);

    expect(beforeDb).toEqual([expectedSnapshot]);
    expect(afterDb).toEqual([expectedSnapshot]);
  });

  it("rejects invalid line quantity before saving", async () => {
    const saved: InvoiceSnapshot[] = [];
    const after = new CreateInvoiceServiceAfter(
      new StandardTaxPolicy(),
      { async save(record) { saved.push(record); } }
    );

    const invalidDraft: InvoiceDraft = {
      ...draft,
      lines: [{ sku: "A", unitPriceCents: 100, quantity: 0 }]
    };

    await expect(after.createAndSave(invalidDraft, taxContext))
      .rejects.toThrow("Invalid invoice line");

    expect(saved).toEqual([]);
  });
});
```

This test uses fake persistence storing snapshots. It protects **the data and the invariant of not saving when validation fails**, yet it does not simulate real DB transactions, unique constraints, or rollbacks. Those contracts require integration tests at the adapter layer.

### 9.4. Testing API Mapper and Formatter Independently

```ts
describe("invoice output contracts", () => {
  it("preserves legacy JSON API shape", () => {
    expect(toInvoiceApiResponse(expectedSnapshot)).toEqual({
      invoiceId: "INV-100",
      customer: "CUS-20",
      subtotal: 2500,
      tax: 250,
      total: 2750
    });
  });

  it("formats receipt by locale without mutating snapshot", () => {
    expect(formatInvoiceReceipt(expectedSnapshot, "vi"))
      .toBe("Hóa đơn INV-100: Tổng 2750 cents");

    expect(formatInvoiceReceipt(expectedSnapshot, "en"))
      .toBe("Invoice INV-100: Total 2750 cents");

    expect(expectedSnapshot.totalCents).toBe(2750);
  });

  it("rejects unsupported locale at runtime", () => {
    expect(() => formatInvoiceReceipt(
      expectedSnapshot,
      "fr" as Locale
    )).toThrow("Unsupported locale");
  });
});
```

The API mapper and formatter have dedicated tests. Bundling them into one giant service test could cause a locale change to break persistence tests even though no related contract changed.

### 9.5. Testing Persistence Errors and Orchestration Sequence

```ts
it("does not report success when repository save fails", async () => {
  const trace: string[] = [];

  const service = new CreateInvoiceServiceAfter(
    new StandardTaxPolicy(),
    {
      async save() {
        trace.push("save");
        throw new Error("Storage unavailable");
      }
    }
  );

  await expect(service.createAndSave(draft, taxContext))
    .rejects.toThrow("Storage unavailable");

  expect(trace).toEqual(["save"]);
});
```

This test confirms that storage failures propagate. If the application service also publishes an event after saving, test **save → commit → publish** per the real contract; do not assume a `save` Promise is an atomic transaction.

### 9.6. Testing Reasons to Change via Boundaries, Not File Counts

After refactoring, separate test suites can be used:

- **Tax tests:** changing rounding/thresholds affects only tax policy and tax contracts.
- **Repository tests:** changing columns/schema affects only mapper/repository and persistence integration.
- **API contract tests:** changing response fields affects only DTO/mapper/client contracts.
- **Presentation tests:** adding locales affects only formatter/copywriting.
- **Use-case tests:** changing workflows affects orchestration and related side effects.

You do not need a Git rule asserting "when tax changes, the API mapper is not edited." Instead, **keep contracts and dependencies independent**, and review future diffs to verify whether classes are unnecessarily dragged along.

## 10. Using History to Verify After Refactoring

Before-and-after history can be compared **by reason group**, rather than merely counting files.

Illustrative example:

| Future Change | Before | After |
| --- | --- | --- |
| Change tax rounding | `InvoiceServiceBefore` | `StandardTaxPolicy` + tax tests |
| Rename DB column | `InvoiceServiceBefore` | `SqlInvoiceRepository` + migration |
| Change JSON response | `InvoiceServiceBefore` | API mapper/DTO + contract tests |
| Add locale | `InvoiceServiceBefore` | `formatInvoiceReceipt` + presentation tests |
| Change invoice creation workflow | `InvoiceServiceBefore` | `CreateInvoiceServiceAfter` and orchestration tests |

If every future change still forces edits to the application service because it holds all the code, the refactoring did not separate enough. However, if the application service changes when **the use-case step order genuinely changes**, that is reasonable.

### 10.1. A Good PR Summary

> "Previously, `InvoiceService` contained four reason-to-change groups: tax calculation, persistence mapping, API response, and receipt formatting. Extracted the tax policy, repository adapter, API mapper, and formatter; the application service retains orchestration. Independent tests protect snapshots, rounding, JSON shape, and locales."

### 10.2. An Insufficient PR Summary

> "Reduced `InvoiceService` from 180 lines to 60 lines; Divergent Change resolved."

Fewer lines do not prove proper ownership. You may have simply moved code into four new files that all still depend on each other, or created a renamed class that still carries multiple reasons to change.

## 11. When Should You Not Split a Class?

### 11.1. One Class with Many Methods Under the Same Reason to Change

A `TaxPolicy` might have `calculateStandardTax`, `calculateReducedTax`, and `isExempt`. If all belong to one policy with the same owner and change together, extracting each method into its own class can cause **over-fragmentation**.

### 11.2. Application Service Orchestrating One Use Case

A `CreateInvoiceService` loads input, calculates via policy, saves a snapshot, and returns a result. It has multiple dependencies yet still holds one responsibility: **coordinating the invoice-creation use case**. Do not split it into one service per call line.

### 11.3. An Adapter Protecting an External Contract

An `InvoiceApiAdapter` may map requests, responses, and error formats because all belong to one **API communication boundary**. If they share one contract and one versioning cadence, keeping them in one adapter can make sense.

### 11.4. A Small Formatter Can Be a Pure Function

If a formatter has only two locale branches and needs no separate lifecycle or configuration, a function in the presentation module suffices. Do not introduce interfaces and dependency injection just to apply a pattern.

### 11.5. Lack of Historical Evidence

If a class is newly created, has only one commit, and has no clear upcoming requirements, do not split it just because many changes might happen someday. Note the hypothesis and wait for evidence from callers, tests, or real needs.

## 12. Pitfalls When Using Git History

### 12.1. Confusing a Large Commit with Multiple Reasons

A commit modifying many areas might be a cross-layer migration. Analyze **hunks and intent**; do not treat every file touched as an independent responsibility.

### 12.2. Looking Only at Commit Messages

Messages like "update invoice" are too generic. Read diffs, PRs/tickets, and tests to understand the reason. If context is missing, record confidence levels rather than guessing.

### 12.3. Using `git blame` to Assign Personal Blame

`blame` traces the latest commit touching a line; it does not tell you who owns the business rule or who caused a bug. It may merely reflect formatting, renames, or code movement. Use it to trace context, not to blame individuals.

### 12.4. Failing to Track Code Movement

After Extract Class, a method name may disappear from the old file. Searching the current name will miss earlier history. Read refactoring commits, use `git log --follow` where appropriate, and trace expressions/semantics.

### 12.5. Counting Reason Groups by Keywords

Words like "tax," "db," or "api" in commit messages may not match the actual diff. A "fix invoice" commit might change rounding; a "tax update" commit might only tweak UI copy. Classify by **diff and contract**, not keywords alone.

### 12.6. Ignoring Generated Code and Migrations

Generated clients, schema migrations, and snapshot tests legitimately change alongside source code. Locate the **authoritative source definition**; do not split them in ways that break reproducibility.

### 12.7. Equating Commit Count with Reason Count

One business change may take 10 commits; 10 commits do not mean 10 responsibilities. Conversely, one bundled commit may hide multiple reasons. Classify by **intent**, not raw count.

### 12.8. Merging Different Contracts Because They Live in One Class

An existing class may adapt two API versions for compatibility. Splitting them can be right if their versioning is independent, yet you must not break consumer contracts. Check scope and support windows.

### 12.9. Creating a New "God Policy" Class

Extracting four responsibilities from `InvoiceService` and putting them all into `InvoicePolicyManager` solves nothing at the root. Pick concrete owners and keep orchestration separate; avoid a new class with the same four reasons to change.

### 12.10. Splitting Too Deeply and Increasing Coupling

One class per getter or one interface per addition can force simple changes across too many files. Split when there is an **independent reason to change or a separate contract/lifecycle**, not merely to shrink class size.

## 13. Metrics and Supporting Evidence for Evaluation

| Signal | What It Can Indicate | Limitations |
| --- | --- | --- |
| Number of independent reason groups touching a class | Divergent Change candidate | Must read diffs; do not classify by commit title |
| Commit count per reason group | Change frequency | One requirement can span multiple commits |
| Proportion of hunks per responsibility | Degree of mixed logic in the class | Does not capture all reasons to change |
| Dependencies unrelated to a single use case | Coupling between responsibilities | Dependencies may be valid orchestration boundaries |
| Tests needing DB setup just to test rounding | Mixed testability and dependencies | Fake DBs can mask persistence bugs |
| Callers depending on internal implementation | Structural leakage | Public APIs may intentionally remain stable |
| Files edited for one specific reason | Possible Shotgun Surgery | Co-changing tests/schemas/UI can be valid |
| Classes edited for multiple different reasons | Spread of mixed responsibilities | Can stem from bundled commits or noisy history |
| Review time by change type | Responsibility isolation | Skewed by PR size and reviewer experience |
| Regressions from unrelated changes | Evidence of coupling risk | Zero reported bugs does not prove good design |

### 13.1. A Weighted Reason-to-Change Matrix?

A team can assign confidence levels to each edit:

| Score | Interpretation |
| --- | --- |
| **3 — clear** | Diff and ticket show an independent contract/owner |
| **2 — likely** | Diff suggests a reason group, but ticket/context is missing |
| **1 — ambiguous** | Large commit, formatter noise, or mixed goals |
| **0 — excluded** | Generated code, pure renames, or unrelated edits |

Scores only help **prioritize what to review**, not serve as a scientific measurement of design quality. If historical data is incomplete, state that explicitly instead of fabricating false precision.

### 13.2. Post-Refactor Evaluation

A good outcome looks like:

- Tax changes no longer require editing the DB mapper or formatter.
- DB schema changes do not affect `TaxPolicy`.
- New locales do not force changes to `InvoiceSnapshot`.
- API response changes do not touch monetary formulas.
- The workflow remains tested at the application service.
- No new duplicated policies appear in callers.

A poor outcome looks like:

- Each responsibility has a new class, yet all of them import `InvoiceService`.
- `TaxPolicy` needs a database, locale, and HTTP request to calculate tax.
- The formatter mutates the snapshot to alter display output.
- The repository decides tax rates based on column names.
- The application service is split into multiple pass-through layers, forcing callers to navigate extra indirection.

## 14. Investigation and Refactoring Workflow

```mermaid
flowchart TD
    A["Select class with dense change history"] --> B["Collect commits, PRs, and diffs"]
    B --> C["Classify reasons per hunk"]
    C --> D["Build class x reason-to-change matrix"]
    D --> E{"Multiple independent reasons?"}
    E -- "Unclear" --> F["Inspect callers, contracts, tests, and owners"]
    F --> D
    E -- "No" --> G["Keep class or clean up only what is needed"]
    E -- "Yes" --> H["Define new responsibilities and boundaries"]
    H --> I["Write characterization/contract tests"]
    I --> J["Extract policy, repository, mapper, formatter"]
    J --> K["Keep application orchestration"]
    K --> L["Test behavior, API, persistence, and presentation"]
    L --> M{"Coupling reduced and contracts preserved?"}
    M -- "No" --> N["Revise boundaries or roll back small step"]
    N --> H
    M -- "Yes" --> O["Migrate callers, compare post-refactor history"]
```

### Step 1 — Pick a Class from Symptoms, Not Length

Start with classes modified frequently, classes with many dependencies, or classes appearing in bugs across multiple areas. This is **a scoping filter**, not a concluding criterion.

### Step 2 — Collect a Representative History Window

Gather relevant commits/PRs across multiple releases or a product cycle. Document data limitations: squashes, shallow clones, repository migrations, generated code, or missing tickets.

### Step 3 — Read Each Diff and Separate Reasons to Change

One commit may hold multiple reasons; one reason may span multiple commits. Label by **which contract actually changed**, not by file or team name alone.

### Step 4 — Build the Class × Reason Matrix

Mark which classes hold business logic, persistence, API, presentation, and operations. Then record **evidence** for each checkmark: methods/hunks, callers, tests, and requirements.

### Step 5 — Find Boundaries by Ownership

Ask who owns the rules, who owns the schema, who owns the public API, and who owns copywriting. Do not split if two parts must change together under the same contract.

### Step 6 — Lock Contracts with Tests

Record independent expectations for amounts, rounding, errors, JSON shapes, locales, and save ordering. If you uncover an old bug, separate the bug fix from the refactoring or clearly mark the scope of the behavioral change.

### Step 7 — Extract One Small Responsibility at a Time

Extract Class for policies/repositories; Extract Function for pure calculations; Move Method to the owner; place mappers/formatters at boundaries. Make one reviewable step at a time, run tests, then continue.

### Step 8 — Keep Use-Case Orchestration If It Has a Reason to Exist

Do not delete the application service just because it still makes multiple calls. It may own the workflow, transaction boundaries, authorization, idempotency, and event timing. If the service still holds schema/locale/tax details after splitting, re-evaluate.

### Step 9 — Test Against Hypothetical Change Scenarios

Walk through these requests:

- Tax rate changes: which component needs editing?
- Database schema changes: which component needs editing?
- API response field changes: which component needs editing?
- A new locale is added: which component needs editing?
- Invoice creation workflow reorders steps: which component needs editing?

If each request only touches its relevant responsibility group and cross-layer contracts update cleanly, the boundaries are likely clearer.

### Step 10 — Document Rationale and Decisions to Keep Together

State what was separated, what was intentionally kept together, and why. An orchestration class will continue changing when workflows change; that is an **intentionally retained responsibility**, not a refactoring failure.

## 15. Applied Exercises

### Exercise A — Classifying History

`InvoiceService` was edited in commits changing VAT, renaming DB columns, adding a locale, and updating the JSON response. What can you conclude, and what extra evidence do you need?

*Hint:* This is a Divergent Change candidate with four reason groups. Inspect diffs, tests, callers, tickets/PRs, and confirm whether contracts have independent owners before splitting.

### Exercise B — A Class Changed 20 Times for the Same Policy

`TaxPolicy` has 20 commits updating tax rates, rounding, exemptions, and effective dates. Is this definitely Divergent Change?

*Hint:* No. Those edits may all belong to the tax policy responsibility. Distinguish multiple variants of one reason from independent reasons like DB/API/presentation.

### Exercise C — One PR Modifying Six Layers

A PR adds a `taxBreakdown` field to the response, stores detailed data, and displays it in the UI. Is this Divergent Change or Shotgun Surgery?

*Hint:* You cannot conclude from file count. This may be a valid cross-layer contract change. Check where the same rule is being re-decided versus where layers merely map, store, or display.

### Exercise D — Moving Tax Logic Into the Repository

A developer wants to put `calculateTaxCents` inside the repository because the repository already reads tax rates from the DB. What should be considered?

*Hint:* Reading tax rates from storage is a repository/config adapter responsibility; calculating tax per policy is a business responsibility. The use case can load the context and invoke the policy. Do not let DB schemas dictate where domain rules live.

### Exercise E — API Mapper and Domain Model

The public API renames `customer` to `customerId`. Should we rename the field in `InvoiceSnapshot` to "stay consistent"?

*Hint:* Not automatically. The internal snapshot and the public response are two different contracts. The mapper handles translation; change the domain only if internal semantics truly changed.

### Exercise F — Formatter and Monetary Data

A formatter converts `2750 cents` into a local currency string by mutating `snapshot.totalCents` before returning. What is the risk?

*Hint:* Presentation is mutating domain data and could corrupt subsequent persistence or caller expectations. Formatters should return a new representation without mutating snapshots.

### Exercise G — Application Service Still Has Multiple Dependencies

After refactoring, `CreateInvoiceService` takes `TaxPolicy` and `Repository`. Does it still have Divergent Change because it knows two collaborators?

*Hint:* Not necessarily. It may own a single invoice-creation workflow. Only reconsider if it still handles rounding, SQL mapping, and localization directly.

### Exercise H — Squashed History

The repository only has a single squashed commit covering all past development. Can Git prove the class previously changed for four reasons?

*Hint:* There is insufficient history. Document the limitation; inspect current code, tests, external PRs/tickets if available, and callers to form hypotheses. Do not fabricate commit history.

### Exercise I — A Class with Methods in Two Groups

`InvoiceService` has `calculateTax` and `calculateTotal`. Both methods change when tax policy changes. Should `calculateTotal` be split out?

*Hint:* Check whether total is merely a post-tax summation invariant or has a separate business owner. Changing together for the same reason may reflect a single cohesive tax/total responsibility. Do not split by method name alone.

### Exercise J — Refactoring Creates Too Many Classes

A PR turns every method of `InvoiceService` into its own class with a separate interface. The new code has heavy dependency injection and pass-through layers. What should be evaluated?

*Hint:* It may be over-fragmented. Group pieces sharing a contract/lifecycle, use pure functions for small logic, and create abstractions only when there is an independent reason to change.

### Exercise K — Does Persistence Change Drag Policy Along?

The database migrates from integer cents to decimal amounts. `TaxPolicy` still operates on minor units. Which changes are valid?

*Hint:* The repository/mapper handles representation conversion; precision/rounding tests at the adapter may be needed. Do not couple `TaxPolicy` to column types, yet do not assume conversions cannot affect monetary contracts.

### Exercise L — History Shows UI and API Always Change Together

Must UI and API live in the same class because they frequently appear in the same commit?

*Hint:* No. They may reflect a shared public contract while still having different versioning cadences and reasons to change. Inspect boundaries, consumers, and mapping; co-change does not prove shared ownership.

### History and Responsibility Analysis Worksheet

```text
Suspect class:            InvoiceService
History window:           Representative releases; note limitations
Commits/PRs:              Hash + ticket + diff, not just commit message
Business reasons:         Tax rate, rounding, exemptions
Persistence reasons:      DB schema, mapping, transactions
Communication reasons:    API response, event contracts
Presentation reasons:     Locale, copywriting, receipt format
Hunks/callers:            Affected methods and consumers
Filtered noise:           Formatters, renames, generated code, mechanical migrations
Counter-evidence:         Are there contracts requiring parts to change together?
Post-refactor owners:     TaxPolicy / Repository / API Mapper / Formatter
Retained orchestration:   CreateInvoiceService
Contracts to preserve:    Snapshot, rounding, errors, JSON, locale, I/O
Tests:                    Policy, mapper, formatter, repository, use case
Metrics:                  Reason-to-change, callers, coupling, regressions
Limitations:              Missing/squashed history, inaccessible tickets
Success criteria:         Each change touches only its relevant responsibility group
```

## Key Takeaways

**Use code change history to identify when a class is pulled in by multiple independent reasons.** Read commits and diffs at the method level, classify by **business logic, persistence, communication, and presentation**, and cross-check callers, tests, and owners. Do not conclude from commit counts or file counts alone; an application service coordinating multiple steps or a cross-layer contract change can be completely valid. When evidence shows independent responsibilities are mixed, separate them using **Extract Class, Move Method, pure functions, or mappers/formatters** as appropriate while retaining workflows in the application service. Verify **results, errors, rounding, API shapes, persistence, and side effects** with independent before-and-after tests. Success means **each component has a clearer set of reasons to change, contracts are preserved, and one requirement does not accidentally break another responsibility**—not maximizing the number of classes.
